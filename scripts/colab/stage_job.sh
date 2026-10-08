#!/usr/bin/env bash
# Kurulu bir VM'de planın verilen aşamalarını sırayla yürütür (kurulum yoksa önce kurar).
# Kullanım: PLAN=data/runs_pilot/plan.json bash /content/cyber_jev/scripts/colab/stage_job.sh "p1" ["EK EĞİTİM ARGÜMANLARI"]
# PLAN verilmezse data/runs/plan.json (Faz 2 aşamaları).
set -uo pipefail
REPO=/content/cyber_jev
STAGES=$1; EXTRA=${2:-}
PLAN=${PLAN:-data/runs/plan.json}
[ -x /content/venv/bin/python ] || bash "$REPO/scripts/colab_bootstrap.sh" || exit 1
source /content/venv/bin/activate
export HF_HUB_DOWNLOAD_TIMEOUT=600 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd "$REPO"
for st in $STAGES; do
  echo "== aşama $st ($PLAN) =="
  python scripts/colab/run_plan.py "$PLAN" --stage "$st" --extra "$EXTRA" || { echo "AŞAMA $st HATA VERDİ"; exit 1; }
done
echo "== AŞAMALAR BİTTİ: $STAGES =="
