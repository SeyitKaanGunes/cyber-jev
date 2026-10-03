#!/usr/bin/env bash
# LoRA resume yamasının testi: kesintisiz koşu ile STOP. adımda durdurulup --resume 1 ile devam ettirilen koşu
# aynı adaptör + head ağırlıklarına varmalı.
# Kullanım: bash scripts/test_resume.sh [BASE] [DATA] [OUT_ROOT]
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${1:-Qwen/Qwen3.5-0.8B-Base}"
DATA="${2:-$REPO/data/kev/toy_train.jsonl}"
OUT="${3:-/root/runs/resume-test}"
STEPS=20
STOP=10

ARGS=(--base "$BASE" --data "$DATA" --device cuda --weights_dtype bf16 --dtype bf16 --checkpointing 1
      --shared_prefix 1 --batch 1 --accum 4 --lora 16 --lr 1e-4 --max_steps "$STEPS" --max_state 2048 --seed 3)

rm -rf "$OUT"
mkdir -p "$OUT"
cd "$REPO/third_party/kev"

echo "== kesintisiz ($STEPS adım) =="
python -m kev.train "${ARGS[@]}" --out "$OUT/full" 2>&1 | grep -E "step [0-9]+/|saved|Error" || true

echo "== $STOP. adımda durdur =="
python -m kev.train "${ARGS[@]}" --save_every_steps 5 --stop_after "$STOP" --out "$OUT/split" 2>&1 | grep -E "step [0-9]+/|stopped|Error" || true
ls "$OUT/split/resume"

echo "== devam =="
python -m kev.train "${ARGS[@]}" --save_every_steps 5 --resume 1 --out "$OUT/split" 2>&1 | grep -E "resumed|step [0-9]+/|saved|Error" || true

cd "$REPO"
python scripts/compare_runs.py "$OUT/full" "$OUT/split" --tol 1e-3
