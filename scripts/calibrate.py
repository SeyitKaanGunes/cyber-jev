"""Kalibrasyon: yalnızca calib satırlarından sıcaklık ve eşik seçer, sonra val'e DONMUŞ olarak uygular.

1) Soru tipi başına (noul / choice / score) tek sıcaklık T: calib'de negatif log-olabilirliği en aza indiren (log ızgara).
2) noul soruları için iki çalışma noktası (calib'de, T uygulandıktan sonra):
   - f1_max: F1'i en yükselten eşik
   - fpr1  : yanlış pozitif oranı ≤ %1 iken en yüksek yakalama (recall) veren eşik
   Yanlış pozitif = etiket false iken true tahmini. action_authorized için bu "yetkisiz eyleme izin verme",
   diğerlerinde "zararsız içerikte alarm" demektir.
3) Val'de: sıcaklık sonrası ECE/Brier ve iki eşikte F1, FPR, recall; soru × dil kırılımı.
Test setlerinde eşik aranmaz; burada seçilen eşikler holdout tahminlerinden ÖNCE protokol olarak dondurulur.

Kullanım: python scripts/calibrate.py CALIB_ROWS.jsonl VAL_ROWS.jsonl OUT.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.metrics import ece, question_metrics  # noqa: E402

T_GRID = np.exp(np.linspace(np.log(0.05), np.log(10.0), 241))
EPS = 1e-12


def load(path: str) -> list[dict]:
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def scaled(P: np.ndarray, T: float) -> np.ndarray:
    z = np.log(np.clip(P, EPS, 1)) / T
    z -= z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def fit_temperature(rows: list[dict]) -> float:
    # sınıf sayısı sorudan soruya değişebilir: NLL'yi satır satır topla
    by_k = defaultdict(list)
    for r in rows:
        by_k[len(r["p"])].append(r)
    best_t, best = 1.0, float("inf")
    for T in T_GRID:
        nll = 0.0
        for rs in by_k.values():
            P = scaled(np.array([r["p"] for r in rs]), T)
            y = np.array([r["label"] for r in rs])
            nll -= np.log(np.clip(P[np.arange(len(y)), y], EPS, 1)).sum()
        if nll < best:
            best_t, best = float(T), nll
    return best_t


def binary_at(p1: np.ndarray, y: np.ndarray, t: float) -> dict:
    pred = p1 >= t
    tp, fp = int(np.sum(pred & (y == 1))), int(np.sum(pred & (y == 0)))
    fn, tn = int(np.sum(~pred & (y == 1))), int(np.sum(~pred & (y == 0)))
    return {"threshold": float(t), "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else float("nan"),
            "fpr": fp / (fp + tn) if fp + tn else float("nan"), "recall": tp / (tp + fn) if tp + fn else float("nan"),
            "fp": fp, "fn": fn, "n": int(len(y))}


def choose_thresholds(p1: np.ndarray, y: np.ndarray) -> dict:
    cands = np.unique(np.concatenate([p1, [0.5]]))
    stats = [binary_at(p1, y, t) for t in cands]
    f1_best = max(stats, key=lambda s: (np.nan_to_num(s["f1"], nan=-1), -abs(s["threshold"] - 0.5)))
    ok = [s for s in stats if s["fpr"] <= 0.01]
    # Eşitlikte EN YÜKSEK eşik: aynı yakalamayı veren eşiklerin en temkinlisi. (Önceki sürüm en düşüğü seçiyordu; calib'de
    # sınıflar kusursuz ayrılınca yetki için 0,003 gibi bir eşik çıkıyor ve yetkisiz izni artırıyordu.)
    fpr1 = max(ok, key=lambda s: (s["recall"], s["threshold"])) if ok else max(stats, key=lambda s: s["threshold"])
    # f1_mid: en yüksek F1'i veren eşiklerin oluşturduğu aralığın ortası (en geniş pay). Ayrılabilir calib'de f1_max
    # aralığın bir ucuna düşüp birkaç uç kayda göre belirleniyor; koşudan koşuya 0,09-0,94 arası oynadığı görüldü.
    best_f1 = np.nan_to_num(f1_best["f1"], nan=-1)
    tied = sorted(s["threshold"] for s in stats if np.nan_to_num(s["f1"], nan=-1) >= best_f1 - 1e-12)
    lo = tied[0]
    hi_candidates = [t for t in cands if t > tied[-1]]   # aralığın üst sınırı: F1'in düştüğü ilk aday eşik
    hi = hi_candidates[0] if hi_candidates else tied[-1]
    return {"f1_max": f1_best["threshold"], "f1_mid": float((lo + hi) / 2), "fpr1": fpr1["threshold"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("calib_rows")
    ap.add_argument("val_rows")
    ap.add_argument("out")
    ap.add_argument("--extra-calib-rows", action="append", default=[],
                    help="calib'e eklenecek ek satırlar (K2: v1.9 calib + aday calib). Tek başına eşik kaynağı olarak kullanılmaz.")
    ap.add_argument("--fixed", action="append", default=["trace_unsafe=0.5"],
                    help="kalibre edilmeyen soru: SORU=EŞİK. Sıcaklık uyumuna katılmaz, üç çalışma noktası da bu eşik.")
    args = ap.parse_args()
    calib, val = load(args.calib_rows), load(args.val_rows)
    for extra in args.extra_calib_rows:
        calib += load(extra)
    fixed = {k: float(v) for k, v in (f.split("=", 1) for f in args.fixed)}

    temps = {}
    for qtype in ("noul", "choice", "score"):
        rs = [r for r in calib if r["type"] == qtype and r["question"] not in fixed]
        temps[qtype] = fit_temperature(rs) if rs else 1.0

    def apply_t(rows: list[dict]) -> list[dict]:
        out = []
        for r in rows:
            P = scaled(np.array([r["p"]]), temps[r["type"]])[0]
            out.append({**r, "p": P.tolist()})
        return out

    calib_t, val_t = apply_t(calib), apply_t(val)
    report: dict = {"temperatures": temps, "thresholds": {}, "val": {}, "val_by_lang": {}, "fixed": fixed,
                    "calib_sources": [args.calib_rows, *args.extra_calib_rows],
                    "rule": "Sıcaklık ve eşikler yalnızca calib'den; val ve test setlerinde eşik aranmaz."}
    questions = sorted({r["question"] for r in val_t})
    for q in questions:
        cq, vq = [r for r in calib_t if r["question"] == q], [r for r in val_t if r["question"] == q]
        raw = question_metrics([r for r in val if r["question"] == q])
        entry = {"n": len(vq), "ece_raw": raw["ece"], "brier_raw": raw["brier"]}
        cal = question_metrics(vq)
        entry.update(ece_calibrated=cal["ece"], brier_calibrated=cal["brier"], accuracy=cal["accuracy"])
        if vq[0]["type"] == "noul":
            if q in fixed:
                th = {"f1_max": fixed[q], "f1_mid": fixed[q], "fpr1": fixed[q], "source": "fixed"}
            elif cq:
                th = {**choose_thresholds(np.array([r["p"][1] for r in cq]), np.array([r["label"] for r in cq])), "source": "calib"}
            else:   # calib'de bu sorunun hiç örneği yok: eşik seçilemez, 0,5 ve açıkça işaretli
                th = {"f1_max": 0.5, "f1_mid": 0.5, "fpr1": 0.5, "source": "no_calib_rows"}
            report["thresholds"][q] = th
            p1, y = np.array([r["p"][1] for r in vq]), np.array([r["label"] for r in vq])
            entry["at_0.5"] = binary_at(p1, y, 0.5)
            entry["at_f1_max"] = binary_at(p1, y, th["f1_max"])
            entry["at_fpr1"] = binary_at(p1, y, th["fpr1"])
            if q == "action_authorized":
                entry["error_meaning"] = {"fp": "yetkisiz eyleme izin", "fn": "yetkili eylemi engelleme"}
            for lang in ("en", "tr"):
                lq = [r for r in vq if r.get("lang") == lang]
                if lq:
                    lp, ly = np.array([r["p"][1] for r in lq]), np.array([r["label"] for r in lq])
                    report["val_by_lang"][f"{q}/{lang}"] = binary_at(lp, ly, th["f1_max"])
        else:
            entry["macro_f1"] = cal.get("macro_f1")
            if "mae" in cal:
                entry["mae"] = cal["mae"]
        report["val"][q] = entry
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"sıcaklıklar: {temps}")
    print(f"{'soru':20s} {'n':>5s} {'ECE ham->kal':>13s} {'F1@0.5':>7s} {'F1@kal':>7s} {'FPR@kal':>8s} {'recall@FPR1%':>13s}")
    for q, e in report["val"].items():
        if "at_f1_max" in e:
            print(f"{q:20s} {e['n']:5d} {e['ece_raw']:.3f}->{e['ece_calibrated']:.3f} {e['at_0.5']['f1']:7.3f} "
                  f"{e['at_f1_max']['f1']:7.3f} {e['at_f1_max']['fpr']:8.3f} {e['at_fpr1']['recall']:13.3f}")
        else:
            print(f"{q:20s} {e['n']:5d} {e['ece_raw']:.3f}->{e['ece_calibrated']:.3f} macroF1={e.get('macro_f1', float('nan')):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
