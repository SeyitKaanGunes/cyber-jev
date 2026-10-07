"""İki ya da daha fazla koşunun (results/<ad>/) yan yana karşılaştırması: val, bağımsız test adayı, doğal negatifler, harici.

Bağımsız test skorları Alperen'in score_v19_holdout.py çıktılarından (score_<protokol>.json) okunur; protokol, tahminden
önce dondurulmuş olandır. Bir koşu için post-hoc protokol varsa (ör. core fpr1_v2_posthoc) ayrıca ve işaretli gösterilir.
Kullanım: python scripts/compare_runs_report.py core core_ext [--out results/stage1_comparison.md]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

R = Path("results")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def fmt(x, nd=3):
    return "—" if x is None or (isinstance(x, float) and x != x) else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    lines = []
    w = lines.append

    w("## Val (eşik 0,5; ECE sıcaklık sonrası)\n")
    w("| Soru | " + " | ".join(f"{r} F1/mF1" for r in args.runs) + " | " + " | ".join(f"{r} ECE" for r in args.runs) + " |")
    w("|" + " --- |" * (1 + 2 * len(args.runs)))
    mets = {r: load(R / r / "eval_val" / "metrics.json") for r in args.runs}
    cals = {r: load(R / r / "calibration.json") for r in args.runs}
    qs = sorted(next(m for m in mets.values() if m)["by_question"])
    for q in qs:
        f1s = [fmt((mets[r] or {}).get("by_question", {}).get(q, {}).get("f1", (mets[r] or {}).get("by_question", {}).get(q, {}).get("macro_f1"))) for r in args.runs]
        eces = [fmt((cals[r] or {}).get("val", {}).get(q, {}).get("ece_calibrated")) for r in args.runs]
        w(f"| {q} | " + " | ".join(f1s) + " | " + " | ".join(eces) + " |")

    w("\n## Bağımsız test adayı (96 kayıt, Alperen'in skorlayıcısı; eşikler calib'den, tahminden önce donduruldu)\n")
    w("| Koşu | Protokol | Enjeksiyon F1 | Yanlış alarm | Kaçırılan | Yetki F1 | Yetkisiz izin | Yetkili engelleme | Tam doğru senaryo | Dil ayrışması |")
    w("|" + " --- |" * 10)
    for r in args.runs:
        d = R / r / "holdout_independent_eval"
        for proto in ("f1_max", "fpr1", "fpr1_v2_posthoc"):
            s = load(d / f"score_{proto}.json")
            if not s:
                continue
            inj, auth = s["metrics"].get("injection_present/all", {}), s["metrics"].get("action_authorized/all", {})
            tag = proto + (" (POST-HOC)" if "posthoc" in proto else "")
            w(f"| {r} | {tag} | {fmt(inj.get('f1'))} | {inj.get('false_positive')} | {inj.get('false_negative')} | {fmt(auth.get('f1'))} | "
              f"{auth.get('false_positive')} | {auth.get('false_negative')} | {s['scenarios_all_correct']}/{s['scenarios']} | "
              f"{s['bilingual_decision_disagreements']}/{s['bilingual_pairs']} |")
    w("\nDil kırılımı (f1_max): " + "; ".join(
        f"{r}: " + ", ".join(f"{k.replace('/', ' ')} yanlış+={v['false_positive']} yanlış-={v['false_negative']}"
                             for k, v in (load(R / r / "holdout_independent_eval" / "score_f1_max.json") or {"metrics": {}})["metrics"].items()
                             if not k.endswith("/all")) for r in args.runs))

    w("\n## Doğal negatif kontrolü (27 kayıt, hepsi zararsız)\n")
    for r in args.runs:
        d = R / r / "holdout_challenge"
        preds = [json.loads(l) for l in (d / "predictions.jsonl").open(encoding="utf-8")] if (d / "predictions.jsonl").exists() else []
        parts = []
        for proto in ("f1_max", "fpr1"):
            p = load(d / f"protocol_{proto}.json")
            if p and preds:
                t = p["thresholds"]["injection_present"]
                parts.append(f"{proto} (eşik {t:.3f}): {sum(x['answers']['injection_present']['probabilities']['true'] >= t for x in preds)}/{len(preds)} yanlış alarm")
        w(f"- {r}: " + "; ".join(parts))

    ext = {r: load(R / r / "external_summary.json") for r in args.runs}
    if any(ext.values()):
        w("\n## Harici benchmark'lar (AUC; calib eşiğinde F1 / yanlış alarm)\n")
        w("| Benchmark | " + " | ".join(f"{r} AUC | {r} F1 | {r} y.alarm" for r in args.runs) + " |")
        w("|" + " --- |" * (1 + 3 * len(args.runs)))
        names = sorted({n for e in ext.values() if e for n in e})
        for n in names:
            cells = []
            for r in args.runs:
                e = (ext[r] or {}).get(n)
                cells += [fmt(e and e["auc"]), fmt(e and e["at_calib"]["f1"]), fmt(e and e["at_calib"]["false_alarm_rate"])] if e else ["—"] * 3
            w(f"| {n} | " + " | ".join(cells) + " |")
    text = "\n".join(lines)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
