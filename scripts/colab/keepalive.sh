#!/usr/bin/env bash
# Colab CLI oturumunu canlı tutar: her 8 dakikada bir küçük bir exec (çekirdek boşta kalınca VM geri alınabiliyor).
# Kullanım (WSL): bash scripts/colab/keepalive.sh SESSION [DAKIKA_SINIRI]
S=$1; LIMIT=${2:-115}
cd "$(dirname "$0")/../.."
end=$(( $(date +%s) + LIMIT * 60 ))
while [ "$(date +%s)" -lt "$end" ]; do
  /root/.local/bin/colab5 exec -s "$S" -f scripts/colab/ping.py --timeout 60 </dev/null 2>&1 | tail -1
  sleep 480
done
