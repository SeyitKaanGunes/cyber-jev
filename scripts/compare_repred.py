"""Protokol §0: R0 yeniden tahmini ile arşiv arasındaki en büyük olasılık farkı (max |Δp|).

Aynı checkpoint, aynı veri; fark yalnız ortam/kod değişikliğinden gelir. max |Δp| ≥ 1e-3 ise yeni değerler esas alınır
(karar script'i zaten core_ext_r0'ı kullanır); bu rapor yalnız belgeleme içindir.
Kullanım: python scripts/compare_repred.py core_ext core_ext_r0
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pilot_decision import fast_auc  # noqa: E402

R = Path("results")


def ext(run: str, b: str) -> dict:
    for sub in ("eval_external", "eval_external2"):
        p = R / run / sub / f"{b}.predictions.jsonl"
        if p.exists():
            return {(r := json.loads(l))["id"]: (r["p_true"], r["label"]) for l in p.open(encoding="utf-8")}
    return {}


def auc(pairs: list) -> float:
    y = [int(l) for _, l in pairs]
    return fast_auc(np.array(y), np.array([p for p, _ in pairs])) if 0 < sum(y) < len(y) else float("nan")


def hold(run: str, name: str) -> dict:
    p = R / run / f"holdout_{name}" / "predictions.jsonl"
    if not p.exists():
        return {}
    out = {}
    for l in p.open(encoding="utf-8"):
        r = json.loads(l)
        for q, a in r["answers"].items():
            out[(r["id"], q)] = a["probabilities"]["true"]
    return out


def rows(run: str, sub: str) -> dict:
    p = R / run / sub / "rows.jsonl"
    if not p.exists():
        return {}
    return {((r := json.loads(l))["id"], r["question"]): r["p"] for l in p.open(encoding="utf-8")}


def main() -> int:
    a, b = sys.argv[1], sys.argv[2]
    report, aucs = {}, {}
    for bench in ("atbench", "atbench500", "rjudge", "jackhhao", "notinject", "deepset", "turkish"):
        x, y = ext(a, bench), ext(b, bench)
        common = sorted(set(x) & set(y))
        if common:
            report[f"external/{bench}"] = (max(abs(x[k][0] - y[k][0]) for k in common), len(common))
            aucs[bench] = (auc([x[k] for k in common]), auc([y[k] for k in common]))
    for name in ("independent_eval", "challenge"):
        x, y = hold(a, name), hold(b, name)
        common = set(x) & set(y)
        if common:
            report[f"holdout/{name}"] = (max(abs(x[k] - y[k]) for k in common), len(common))
    for sub in ("eval_val", "eval_calib"):
        x, y = rows(a, sub), rows(b, sub)
        common = set(x) & set(y)
        if common:
            report[sub] = (max(max(abs(u - v) for u, v in zip(x[k], y[k])) for k in common), len(common))
    worst = max((v[0] for v in report.values()), default=float("nan"))
    for k, (d, n) in report.items():
        print(f"{k:28s} n={n:5d} max|Δp|={d:.2e}")
    for k, (u, v) in aucs.items():
        print(f"AUC {k:12s} {a} {u:.4f}  {b} {v:.4f}  Δ {v - u:+.4f}")
    print(f"en büyük fark: {worst:.2e} -> {'yeni değerler esas (≥1e-3)' if worst >= 1e-3 else 'arşivle uyumlu (<1e-3)'}")
    (R / b / "repred_vs_archive.json").write_text(json.dumps({k: {"max_abs_dp": d, "n": n} for k, (d, n) in report.items()}
                                                             | {"worst": worst, "auc": {k: {a: u, b: v} for k, (u, v) in aucs.items()}},
                                                             indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
