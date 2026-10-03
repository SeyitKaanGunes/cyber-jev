"""Dallandırma kabul testi (uçtan uca): aynı state'e sorular birlikte (tek batch) ve tek tek sorulduğunda olasılık farkı ≤ tol.

fp32 backbone ile eğitilmiş checkpoint gerekir; bf16 backbone'da fark bf16 gürültüsünden 2e-2'ye kadar çıkar.

Bizim tahminci zincirini (kev_request -> CyberJevPredictor -> Kev LocalPredictor) eğitilmiş bir checkpoint üzerinde çalıştırır.
Kullanım: python scripts/isolation_check.py RUN DATA.jsonl [--n 20] [--max-state 4096] [--tol 1e-4]
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys

# fla'nın Triton kernelleri CUDA'da varsayılan olarak TF32 çarpım yapıyor (4B'de fark 4e-4); IEEE fp32 ile 1e-5 altı.
os.environ.setdefault("TRITON_F32_DEFAULT", "ieee")
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records  # noqa: E402
from cyberjev.predictor import CyberJevPredictor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("data")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--max-state", type=int, default=4096)
    ap.add_argument("--tol", type=float, default=1e-4)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--fp32", action="store_true", help="backbone'u fp32 yükle (bf16 gürültüsünü ayırmak için)")
    args = ap.parse_args()

    multi = [r for r in iter_records(args.data) if len(r["questions"]) >= 2]
    records = list(itertools.islice(multi, args.n))
    if not records:
        raise SystemExit("en az 2 sorulu kayıt yok")
    pred = CyberJevPredictor(args.run, device=args.device, max_state=args.max_state, fp32=args.fp32)

    worst, worst_at, n_questions, latency = 0.0, None, 0, []
    for r in records:
        req = {"id": r["id"], "state": r["state"], "questions": r["questions"]}
        together = pred.predict([req], per_question=False)[0]
        latency.append(together["latency_ms"])
        for qid, q in r["questions"].items():
            alone = pred.predict([{**req, "questions": {qid: q}}], per_question=False)[0]
            pa, pb = together["answers"][qid]["probabilities"], alone["answers"][qid]["probabilities"]
            d = max(abs(pa[k] - pb[k]) for k in pa)
            n_questions += 1
            if d > worst:
                worst, worst_at = d, (r["id"], qid)
    result = {"records": len(records), "questions": n_questions, "max_abs_prob_diff": worst, "worst": worst_at,
              "tol": args.tol, "fp32": args.fp32, "passed": worst <= args.tol,
              "median_latency_ms_together": sorted(latency)[len(latency) // 2]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
