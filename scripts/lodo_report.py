"""LODO raporu: her grup için, o grubu görmüş (base50) ve görmemiş (lodo_G) modelin aynı val kayıtlarındaki skoru.

Fark = base50 skoru - lodo_G skoru (F1 / macro-F1), soru bazında. Tek grubun etiketlediği sorular (schema.SINGLE_GROUP_QUESTIONS)
ortalamaya katılmaz, ayrı listelenir ("hiç görmediği soru tipi" testi).
Kullanım: python scripts/lodo_report.py RUNS_DIR [--out results/lodo_report.json]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.metrics import headline  # noqa: E402
from cyberjev.schema import SINGLE_GROUP_QUESTIONS  # noqa: E402

GROUPS = ("A", "B", "C", "D", "E")


def load(runs: Path, name: str) -> dict | None:
    p = runs / name / "eval_val" / "metrics.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    base = load(args.runs, "base50")
    if base is None:
        raise SystemExit("base50 değerlendirmesi yok")
    rows, gaps, single = [], [], []
    for g in GROUPS:
        lodo = load(args.runs, f"lodo_{g}")
        if lodo is None:
            print(f"lodo_{g}: değerlendirme yok, atlandı")
            continue
        for key, lm in lodo["by_question_group"].items():
            q, grp = key.split("/")
            if grp != g or key not in base["by_question_group"]:
                continue
            b, l = headline(base["by_question_group"][key]), headline(lm)
            gap = b - l if not (math.isnan(b) or math.isnan(l)) else float("nan")
            row = {"group": g, "question": q, "n": lm["n"], "in_distribution": b, "lodo": l, "gap": gap,
                   "ece_lodo": lm["ece"]}
            rows.append(row)
            (single if q in SINGLE_GROUP_QUESTIONS else gaps).append(row)
    valid = [r["gap"] for r in gaps if not math.isnan(r["gap"])]
    report = {"mean_gap": sum(valid) / len(valid) if valid else float("nan"), "target_gap": 0.08,
              "rows": rows, "excluded_single_group_questions": single}
    print(f"{'grup':4s} {'soru':20s} {'n':>5s} {'görmüş':>7s} {'görmemiş':>8s} {'fark':>6s}")
    for r in rows:
        flag = "  (ortalamaya girmez)" if r["question"] in SINGLE_GROUP_QUESTIONS else ""
        print(f"{r['group']:4s} {r['question']:20s} {r['n']:5d} {r['in_distribution']:7.3f} {r['lodo']:8.3f} {r['gap']:6.3f}{flag}")
    print(f"\nortalama LODO farkı: {report['mean_gap']:.3f} (hedef < {report['target_gap']})")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
