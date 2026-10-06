#!/usr/bin/env bash
# Değerlendirme zincirinin yerel testi (gerçek v1.9 val/calib'den küçük örnek, küçük checkpoint). WSL'de.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"
RUN=${1:-/root/runs/toy-08b-fp32}
OUT=/root/runs/evalchain-test
rm -rf "$OUT" && mkdir -p "$OUT"
python scripts/evaluate.py "$RUN" data/runs/val.jsonl "$OUT/eval_val" --limit 250 2>&1 | grep -v -E "Loading|falling back" | tail -14
python scripts/evaluate.py "$RUN" data/runs/calib.jsonl "$OUT/eval_calib" --limit 250 2>&1 | grep -v -E "Loading|falling back" | tail -2
python scripts/calibrate.py "$OUT/eval_calib/rows.jsonl" "$OUT/eval_val/rows.jsonl" "$OUT/calibration.json"
python scripts/holdout_predict.py "$RUN" "$OUT/calibration.json" data/runs/independent_eval.requests.jsonl "$OUT/holdout_independent_eval" --name test 2>&1 | grep -v -E "Loading|falling back" | tail -2
echo "== protokolü tekrar yazma denemesi (reddetmeli) =="
python scripts/holdout_predict.py "$RUN" "$OUT/calibration.json" data/runs/independent_eval.requests.jsonl "$OUT/holdout_independent_eval" --name test 2>&1 | tail -1 || true
