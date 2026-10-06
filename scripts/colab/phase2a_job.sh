#!/usr/bin/env bash
# Faz 2a (VM'de): kurulum -> gerçek veriyle kısa hız ölçümü (iki ayar) -> en hızlı ayarla aşama 1 (core, core_ext).
# Kullanım: bash /content/cyber_jev/scripts/colab/phase2a_job.sh
set -uo pipefail
REPO=/content/cyber_jev
bash "$REPO/scripts/colab_bootstrap.sh" || exit 1
source /content/venv/bin/activate
export HF_HUB_DOWNLOAD_TIMEOUT=600 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd "$REPO"

declare -A CFG
CFG[b8]="--batch 8 --accum 8"
CFG[ls32k]="--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768"
best=""; best_tps=0
for name in b8 ls32k; do
  echo "== hız ölçümü: $name =="
  rm -rf /content/runs/bench-$name
  (cd third_party/kev && python -m kev.train --base Qwen/Qwen3.5-4B-Base --data "$REPO/data/runs/core.kev.jsonl" --device cuda \
     --weights_dtype bf16 --dtype bf16 --checkpointing 1 --shared_prefix 1 --lora 16 --lr 2e-4 --max_state 4096 \
     ${CFG[$name]} --max_steps 12 --out /content/runs/bench-$name 2>&1 | grep -E "step [0-9]+/|Error|out of memory" | tail -3)
  tps=$(python - /content/runs/bench-$name/training_metrics.json <<'PY'
import json, sys
try:
    m = json.load(open(sys.argv[1])); s = m["step_seconds"][3:] or m["step_seconds"]
    tok_per_step = m["forward_tokens"] / m["optimizer_steps"]
    print(int(tok_per_step / (sum(s) / len(s))))
except Exception:
    print(0)
PY
)
  echo "$name: ${tps} token/s"
  if [ "$tps" -gt "$best_tps" ]; then best=$name; best_tps=$tps; fi
done
echo "== seçilen ayar: $best ($best_tps token/s) =="
[ -z "$best" ] && { echo "hız ölçümü başarısız"; exit 1; }
python scripts/colab/run_plan.py data/runs/plan.json --stage 1 --extra "${CFG[$best]}"
echo "== FAZ 2a BİTTİ =="
