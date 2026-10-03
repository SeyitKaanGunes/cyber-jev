#!/usr/bin/env bash
# Colab'da 4B duman testi + throughput ölçümü (gerçek veri gelmeden, uzun oyuncak veriyle).
#  1) kurulum (colab_bootstrap.sh)  2) 4B kısa eğitim (ara checkpoint dahil)
#  3) izolasyon kabul testi  4) throughput ve bütçe tahmini
# Kullanım (VM'de): bash /content/cyber_jev/scripts/colab_4b_smoke.sh [STEPS]
set -euo pipefail

REPO=/content/cyber_jev
STEPS="${1:-40}"
BASE=Qwen/Qwen3.5-4B-Base
RUN=/content/runs/smoke-4b
DATA=$REPO/data/kev/toy_long.jsonl
CU_PER_HOUR="${CU_PER_HOUR:-8.7}"

bash "$REPO/scripts/colab_bootstrap.sh"
source /content/venv/bin/activate
export HF_HUB_DOWNLOAD_TIMEOUT=600

cd "$REPO/third_party/kev"
rm -rf "$RUN"
python -m kev.train --base "$BASE" --data "$DATA" --device cuda --weights_dtype fp32 --dtype bf16 --checkpointing 1 \
  --shared_prefix 1 --batch 4 --accum 2 --lora 16 --lr 5e-5 --max_steps "$STEPS" --max_state 4096 --brier_w 0.5 \
  --save_every_steps 20 --out "$RUN" 2>&1 | grep -v -E "Loading weights" | tail -20

cd "$REPO"
python scripts/isolation_check.py "$RUN" data/toy/toy_long.jsonl --n 10 --max-state 4096 2>&1 | grep -v "Loading weights" | tail -12

python - "$RUN" "$CU_PER_HOUR" <<'EOF'
import json, sys
run, cu = sys.argv[1], float(sys.argv[2])
m = json.load(open(f"{run}/training_metrics.json"))
steps = m["step_seconds"]
warm = steps[len(steps) // 4:] or steps          # ilk adımlar derleme/ısınma içerir
sec_per_step = sum(warm) / len(warm)
tok_per_s = m["forward_tokens"] / m["wall_seconds"]
print(json.dumps({
    "peak_gpu_gb": round(m["peak_device_bytes"] / 2**30, 1),
    "records_seen": m["records_seen"], "forward_tokens": m["forward_tokens"],
    "wall_seconds": round(m["wall_seconds"], 1), "sec_per_step_warm": round(sec_per_step, 2),
    "tokens_per_second": round(tok_per_s),
}, indent=2))
for label, tokens in (("30M token (1 epoch, alt sınır)", 30e6), ("75M token (1 epoch, üst sınır)", 75e6)):
    hours = tokens / tok_per_s / 3600
    print(f"4B {label}: ~{hours:.1f} saat, ~{hours * cu:.0f} kredi ({cu} kredi/saat)")
EOF
