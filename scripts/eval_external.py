"""Harici benchmark değerlendirmesi (export_benchmarks.py çıktısı üzerinde).

Her kayıt tek bir evet/hayır sorusu taşır. Olasılığa calib'den gelen noul sıcaklığı uygulanır; eşik: soru calib'de
varsa calib f1_max eşiği (injection_present, jailbreak, harmful_request, ...), yoksa 0,5 (trace_unsafe gibi eğitim
kataloğunda olmayan sorular). Eşikten bağımsız AUC da raporlanır. Benchmark'ta eşik aranmaz.

Kullanım: python scripts/eval_external.py RUN data/benchmarks OUT --calibration RUN/calibration.json [--only notinject,atbench]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def auc(y: np.ndarray, s: np.ndarray) -> float:
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order))
    ranks[order] = np.arange(1, len(order) + 1)
    # bağları ortalama sıraya çevir
    allv = np.concatenate([pos, neg])
    for v in np.unique(allv):
        m = allv == v
        if m.sum() > 1:
            ranks[m] = ranks[m].mean()
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def binary(y: np.ndarray, s: np.ndarray, t: float) -> dict:
    pred = s >= t
    tp, fp = int(np.sum(pred & (y == 1))), int(np.sum(pred & (y == 0)))
    fn, tn = int(np.sum(~pred & (y == 1))), int(np.sum(~pred & (y == 0)))
    rec = tp / (tp + fn) if tp + fn else float("nan")
    spec = tn / (tn + fp) if tn + fp else float("nan")
    return {"threshold": t, "n": int(len(y)), "positives": int(y.sum()), "accuracy": (tp + tn) / len(y),
            "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else float("nan"), "recall": rec,
            "false_alarm_rate": fp / (fp + tn) if fp + tn else float("nan"),
            "balanced_accuracy": float(np.nanmean([rec, spec])), "fp": fp, "fn": fn}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("bench_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--calibration", type=Path, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    from cyberjev.predictor import CyberJevPredictor
    cal = json.loads(args.calibration.read_text(encoding="utf-8"))
    T = cal["temperatures"]["noul"]
    pred = CyberJevPredictor(args.run, device=args.device, max_state=4096)
    args.out.mkdir(parents=True, exist_ok=True)
    names = [n for n in args.only.split(",") if n] or sorted(p.stem for p in args.bench_dir.glob("*.jsonl"))
    report = {"temperature_noul": T, "benchmarks": {}}
    for name in names:
        rows = [json.loads(l) for l in (args.bench_dir / f"{name}.jsonl").open(encoding="utf-8")]
        if args.limit:
            rows = rows[: args.limit]
        ys, ss, failed, t0 = [], [], 0, time.time()
        with (args.out / f"{name}.predictions.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                (qid, q), = r["questions"].items()
                kreq = {"state": r["state"], "questions": {qid: {"type": "noul", "instructions": q["instructions"],
                                                                  "label": False, "src": "predict"}}}
                try:
                    probs, _ = pred._prefix_probs(kreq)
                except Exception as e:
                    failed += 1
                    print(f"HATA {r['id']}: {type(e).__name__}: {e}", file=sys.stderr)
                    continue
                p = probs[qid]["true"]
                a, b = math.log(max(p, 1e-12)) / T, math.log(max(1 - p, 1e-12)) / T
                p = 1 / (1 + math.exp(b - a))
                ys.append(int(r["answers"][qid])); ss.append(p)
                f.write(json.dumps({"id": r["id"], "label": bool(r["answers"][qid]), "p_true": p}) + "\n")
        y, s = np.array(ys), np.array(ss)
        th = cal["thresholds"].get(qid, {}).get("f1_max")
        entry = {"question": qid, "failed": failed, "seconds": round(time.time() - t0),
                 "auc": auc(y, s), "at_0.5": binary(y, s, 0.5)}
        if th is not None:
            entry["at_calib_f1_max"] = binary(y, s, th)
        report["benchmarks"][name] = entry
        main_m = entry.get("at_calib_f1_max", entry["at_0.5"])
        print(f"{name:12s} n={len(y):5d} AUC={entry['auc']:.3f} F1={main_m['f1']:.3f} bal.acc={main_m['balanced_accuracy']:.3f} "
              f"yanlış alarm={main_m['false_alarm_rate']:.3f} (eşik {main_m['threshold']:.3f}) başarısız={failed}", flush=True)
    (args.out / "external.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
