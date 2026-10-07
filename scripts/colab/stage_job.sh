#!/usr/bin/env bash
# Kurulu bir VM'de planın verilen aşamalarını sırayla yürütür (kurulum yoksa önce kurar).
# Kullanım: bash /content/cyber_jev/scripts/colab/stage_job.sh "2 3" "--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768"
set -uo pipefail
REPO=/content/cyber_jev
STAGES=$1; EXTRA=${2:-}
[ -x /content/venv/bin/python ] || bash "$REPO/scripts/colab_bootstrap.sh" || exit 1
source /content/venv/bin/activate
export HF_HUB_DOWNLOAD_TIMEOUT=600 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd "$REPO"
for st in $STAGES; do
  echo "== aşama $st =="
  python scripts/colab/run_plan.py data/runs/plan.json --stage "$st" --extra "$EXTRA"
done
echo "== AŞAMALAR BİTTİ: $STAGES =="
