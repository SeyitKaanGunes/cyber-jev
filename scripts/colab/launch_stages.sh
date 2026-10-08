#!/usr/bin/env bash
# WSL'de: bash scripts/colab/launch_stages.sh SESSION TGZ "AŞAMALAR" LOG [PLAN] [EK_ARGÜMANLAR]
# TGZ'yi VM'ye yükler, açar (kod + veri), MCPHunt'ı değerlendirme dışına alır, stage_job.sh'ı arka planda başlatır.
# PLAN verilmezse data/runs/plan.json ve Faz 2 hız ayarı; pilot için PLAN=data/runs_pilot/plan.json ve ek argüman yok
# (pilot tarifi plan.json'da, core_ext'in training_config.json'ıyla doğrulanmış).
set -euo pipefail
S=$1; TGZ=$2; STAGES=$3; LOG=${4:-/content/stages.log}; PLAN=${5:-data/runs/plan.json}
if [ "$PLAN" = "data/runs/plan.json" ]; then
  CFG=${6:-"--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768"}
else
  CFG=${6:-}
fi
cd "$(dirname "$0")/../.."
C=/root/.local/bin/colab5
if [ "$TGZ" != "-" ]; then   # "-": paket zaten VM'de (scripts/colab/upload_big.sh ile parça parça)
  $C upload -s "$S" "$TGZ" /content/cyberjev.tgz </dev/null | tail -1
fi
$C exec -s "$S" -f scripts/colab/start_job.py --timeout 300 --env UNPACK=1 \
  --env "JOB=mkdir -p /content/bench_excluded && mv -f /content/cyber_jev/data/benchmarks/mcphunt.jsonl /content/bench_excluded/ 2>/dev/null; PLAN=$PLAN bash /content/cyber_jev/scripts/colab/stage_job.sh '$STAGES' '$CFG'" \
  --env "LOG=$LOG" </dev/null | tail -1
