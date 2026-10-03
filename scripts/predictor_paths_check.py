"""Tahminci yollarının doğrulaması:

1) Değişmezlik: "prefix" yolunda bir soru, tek başına ve diğer sorularla birlikte sorulduğunda BİREBİR aynı olasılığı
   vermeli (fark 0). Yapı gereği; bu test sunumdaki yolun gerçekten bu olduğunu doğrular.
2) Doğruluk: "prefix" ile "recompute" (state soru başına yeniden) aynı olasılığı vermeli (≤ tol; fp32 + IEEE kernel).
3) Hız: iki yolun gecikmesi.
Kullanım: python scripts/predictor_paths_check.py RUN DATA.jsonl [--n 10] [--tol 1e-4]
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("TRITON_F32_DEFAULT", "ieee")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records  # noqa: E402
from cyberjev.predictor import CyberJevPredictor  # noqa: E402


def maxdiff(a: dict, b: dict) -> float:
    return max(abs(a[k] - b[k]) for k in a)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("data")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--max-state", type=int, default=4096)
    ap.add_argument("--tol", type=float, default=1e-4)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    records = list(itertools.islice((r for r in iter_records(args.data) if len(r["questions"]) >= 2), args.n))
    pred = CyberJevPredictor(args.run, device=args.device, max_state=args.max_state)
    inv = acc = 0.0
    lat = {"prefix": 0.0, "recompute": 0.0}
    nq = 0
    for r in records:
        req = {"id": r["id"], "state": r["state"], "questions": r["questions"]}
        full = pred.predict([req], mode="prefix")[0]
        rec = pred.predict([req], mode="recompute")[0]
        lat["prefix"] += full["latency_ms"]
        lat["recompute"] += rec["latency_ms"]
        for qid, q in r["questions"].items():
            alone = pred.predict([{**req, "questions": {qid: q}}], mode="prefix")[0]
            inv = max(inv, maxdiff(full["answers"][qid]["probabilities"], alone["answers"][qid]["probabilities"]))
            acc = max(acc, maxdiff(full["answers"][qid]["probabilities"], rec["answers"][qid]["probabilities"]))
            nq += 1
    result = {
        "records": len(records), "questions": nq,
        "invariance_max_diff": inv, "invariance_passed": inv == 0.0,
        "prefix_vs_recompute_max_diff": acc, "accuracy_passed": acc <= args.tol,
        "latency_ms_total": {k: round(v) for k, v in lat.items()},
        "speedup": round(lat["recompute"] / max(lat["prefix"], 1e-9), 2),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["invariance_passed"] and result["accuracy_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
