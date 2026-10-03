#!/usr/bin/env bash
# Faz 2 orkestrasyonunun yerel uçtan uca testi (oyuncak veri, 0.8B, az adım). WSL'de çalışır.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"
export RUNS_DIR=/root/runs/plan-toy DRIVE_DIR=/tmp/fake_drive/MyDrive/cyber_jev/runs SYNC_MINUTES=1
rm -rf "$RUNS_DIR" /tmp/fake_drive && mkdir -p /tmp/fake_drive/MyDrive
python scripts/build_runs.py data/toy/toy_plan.jsonl data/runs_toy > /dev/null
EXTRA="--base Qwen/Qwen3.5-0.8B-Base --max_steps 20 --batch 1 --accum 2 --save_every_minutes 0 --save_every_steps 10"
echo "== 1. çalıştırma =="
python scripts/colab/run_plan.py data/runs_toy/plan.json --only base50,lodo_B --extra "$EXTRA" 2>&1 \
  | grep -E "^\[|f1/macroF1|kayıt,|Error|HATA" | grep -v "Loading"
echo "== LODO raporu =="
python scripts/lodo_report.py "$RUNS_DIR"
echo "== Drive yedeği =="
ls "$DRIVE_DIR" "$DRIVE_DIR/base50"
echo "== 2. çalıştırma: yerel koşu silindi, Drive'dan geri yükleyip atlamalı =="
rm -rf "$RUNS_DIR/base50"
python scripts/colab/run_plan.py data/runs_toy/plan.json --only base50 --extra "$EXTRA" 2>&1 | grep -E "^\["
