#!/usr/bin/env bash
# 4B duman testini Colab'da (seyitkaan5, colab5) başlatır. WSL'de çalışır.
#   bash scripts/colab/launch_smoke4b.sh start   -> paketle, G4 oturumu aç, yükle, işi arka planda başlat
#   bash scripts/colab/launch_smoke4b.sh poll    -> durum + log sonu
#   bash scripts/colab/launch_smoke4b.sh fetch   -> sonuçları results/smoke-4b/ altına indir
#   bash scripts/colab/launch_smoke4b.sh stop    -> oturumu kapat (kredi harcamayı durdurur)
set -euo pipefail
cd "$(dirname "$0")/../.."
COLAB=/root/.local/bin/colab5
S=smoke4b
LOG=/content/smoke.log

case "${1:-}" in
  start)
    git config --global --add safe.directory "$(pwd)" 2>/dev/null || true
    bash scripts/colab/pack.sh data/kev/toy_long.jsonl data/toy/toy_long.jsonl
    $COLAB new -s "$S" --gpu G4 </dev/null
    $COLAB upload -s "$S" /tmp/cyberjev.tgz /content/cyberjev.tgz </dev/null
    $COLAB exec -s "$S" -f scripts/colab/start_job.py --timeout 300 \
      --env "JOB=bash /content/cyber_jev/scripts/colab_4b_smoke.sh 40" --env "LOG=$LOG" </dev/null
    ;;
  poll)
    $COLAB exec -s "$S" -f scripts/colab/poll_job.py --timeout 120 --env "LOG=$LOG" --env "TAIL=${2:-25}" </dev/null
    ;;
  fetch)
    mkdir -p results/smoke-4b
    $COLAB download -s "$S" "$LOG" results/smoke-4b/smoke.log </dev/null
    for f in training_metrics.json training_config.json; do
      $COLAB download -s "$S" "/content/runs/smoke-4b/$f" "results/smoke-4b/$f" </dev/null || true
    done
    ;;
  stop)
    $COLAB stop -s "$S" </dev/null
    $COLAB sessions </dev/null
    ;;
  *) echo "kullanım: $0 start|poll|fetch|stop"; exit 2 ;;
esac
