#!/usr/bin/env bash
# colab_4b_smoke.sh'tan sonra, aynı VM'de: (1) fla kernellerini IEEE fp32'de tutarak izolasyon kontrolü,
# (2) farklı ayarlarla 4B throughput karşılaştırması. Kullanım: bash scripts/colab_4b_bench.sh
set -uo pipefail
REPO=/content/cyber_jev
source /content/venv/bin/activate
cd "$REPO"

echo "== izolasyon (TRITON_F32_DEFAULT=ieee) =="
TRITON_F32_DEFAULT=ieee python scripts/isolation_check.py /content/runs/smoke-4b data/toy/toy_long.jsonl --n 10 --max-state 4096 2>&1 | tail -13

bench() {   # name, extra args
  local name=$1; shift
  echo "== throughput: $name =="
  (cd third_party/kev && python -m kev.train --base Qwen/Qwen3.5-4B-Base --data ../../data/kev/toy_long.jsonl --device cuda \
     --dtype bf16 --checkpointing 1 --shared_prefix 1 --lora 16 --lr 5e-5 --max_steps 20 --max_state 4096 --brier_w 0.5 \
     "$@" --out "/content/runs/bench-$name" 2>&1 | grep -E "step [0-9]+/|Error|memory" | tail -3)
  python - "/content/runs/bench-$name/training_metrics.json" "$name" <<'EOF'
import json, sys
m = json.load(open(sys.argv[1])); s = m["step_seconds"]; warm = s[len(s) // 4:]
recs = m["records_seen"] / m["optimizer_steps"]; tok = m["forward_tokens"] / m["records_seen"]
print(f"{sys.argv[2]}: {recs * tok / (sum(warm) / len(warm)):.0f} token/s (ısınma sonrası), "
      f"tepe bellek {m['peak_device_bytes'] / 2**30:.1f} GB")
EOF
}
bench fp32w-b8 --weights_dtype fp32 --batch 8 --accum 1
bench bf16w-b8 --weights_dtype bf16 --batch 8 --accum 1
bench bf16w-b16 --weights_dtype bf16 --batch 16 --accum 1
echo "== bitti =="
