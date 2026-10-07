#!/usr/bin/env bash
# WSL'de: bash scripts/colab/launch_stages.sh SESSION TGZ "AŞAMALAR" LOG
# TGZ'yi VM'ye yükler, açar (kod + veri), MCPHunt'ı değerlendirme dışına alır, stage_job.sh'ı arka planda başlatır.
set -euo pipefail
S=$1; TGZ=$2; STAGES=$3; LOG=${4:-/content/stages.log}
CFG="--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768"
cd "$(dirname "$0")/../.."
C=/root/.local/bin/colab5
$C upload -s "$S" "$TGZ" /content/cyberjev.tgz </dev/null | tail -1
$C exec -s "$S" -f scripts/colab/start_job.py --timeout 300 --env UNPACK=1 \
  --env "JOB=mkdir -p /content/bench_excluded && mv -f /content/cyber_jev/data/benchmarks/mcphunt.jsonl /content/bench_excluded/ 2>/dev/null; bash /content/cyber_jev/scripts/colab/stage_job.sh '$STAGES' '$CFG'" \
  --env "LOG=$LOG" </dev/null | tail -1
