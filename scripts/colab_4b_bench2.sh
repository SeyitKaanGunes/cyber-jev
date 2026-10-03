#!/usr/bin/env bash
# colab_4b_bench.sh'ın devamı: gradient checkpointing kapalı ölçüm.
set -uo pipefail
while pgrep -f colab_4b_bench.sh >/dev/null; do sleep 10; done   # önceki ölçüm bitsin
source /content/venv/bin/activate
cd /content/cyber_jev
sed -n '/^bench()/,/^}/p' scripts/colab_4b_bench.sh > /tmp/bench_fn.sh
sed -i 's/--checkpointing 1 //' /tmp/bench_fn.sh
source /tmp/bench_fn.sh
bench bf16w-b8-nockpt --weights_dtype bf16 --batch 8 --accum 1 --checkpointing 0
bench bf16w-b16-nockpt --weights_dtype bf16 --batch 16 --accum 1 --checkpointing 0
echo "== bitti =="
