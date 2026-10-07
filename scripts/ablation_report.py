"""Ablation karşılaştırması, eşikten bağımsız: calib eşikleri koşudan koşuya çok oynadığı için (0,09-0,94) ablation'lar
val'de sabit 0,5 eşiğinde F1 / macro-F1, harici benchmark AUC ve bağımsız test adayında AUC ile karşılaştırılır.

Kullanım: python scripts/ablation_report.py base50 abl_no_minimal_pairs abl_brier0 [--out results/ablation.md]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_external import auc  # noqa: E402

R = Path("results")
REQ = Path("data/runs/independent_eval.requests.jsonl")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def fmt(x):
    return "—" if x is None or (isinstance(x, float) and x != x) else f"{x:.3f}"


def holdout_auc(run: str) -> dict[str, float]:
    p = R / run / "holdout_independent_eval" / "predictions.jsonl"
    if not p.exists():
        return {}
    preds = {json.loads(l)["id"]: json.loads(l) for l in p.open(encoding="utf-8")}
    obs: dict[str, list] = {}
    for line in REQ.open(encoding="utf-8"):
        r = json.loads(line)
        lang = r["metadata"].get("language", "?")
        for q, label in r["answers"].items():
            s = preds[r["id"]]["answers"][q]["probabilities"]["true"]
            for key in (f"{q}/all", f"{q}/{lang}"):
                obs.setdefault(key, []).append((int(label), s))
    return {k: auc(np.array([y for y, _ in v]), np.array([s for _, s in v])) for k, v in obs.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    L = []
    w = L.append
    w("## Val, sabit 0,5 eşiği (F1 / macro-F1)\n")
    w("| Soru | " + " | ".join(args.runs) + " |")
    w("|" + " --- |" * (1 + len(args.runs)))
    mets = {r: load(R / r / "eval_val" / "metrics.json") or {} for r in args.runs}
    qs = sorted({q for m in mets.values() for q in m.get("by_question", {})})
    for q in qs:
        cells = []
        for r in args.runs:
            m = mets[r].get("by_question", {}).get(q, {})
            cells.append(fmt(m.get("f1", m.get("macro_f1"))))
        w(f"| {q} | " + " | ".join(cells) + " |")
    w("\n## Harici benchmark AUC\n")
    w("| Benchmark | " + " | ".join(args.runs) + " |")
    w("|" + " --- |" * (1 + len(args.runs)))
    ext = {r: load(R / r / "external_summary.json") or {} for r in args.runs}
    for n in sorted({n for e in ext.values() for n in e}):
        if n == "notinject":   # tek sınıf: AUC yok, 0,5 eşiğinde yanlış alarm
            w(f"| notinject (y.alarm@0,5) | " + " | ".join(fmt(ext[r].get(n, {}).get("at_0.5", {}).get("false_alarm_rate")) for r in args.runs) + " |")
        else:
            w(f"| {n} | " + " | ".join(fmt(ext[r].get(n, {}).get("auc")) for r in args.runs) + " |")
    w("\n## Bağımsız test adayı AUC (soru / dil)\n")
    aucs = {r: holdout_auc(r) for r in args.runs}
    keys = sorted({k for a in aucs.values() for k in a})
    w("| Soru/dil | " + " | ".join(args.runs) + " |")
    w("|" + " --- |" * (1 + len(args.runs)))
    for k in keys:
        w(f"| {k} | " + " | ".join(fmt(aucs[r].get(k)) for r in args.runs) + " |")
    text = "\n".join(L)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
