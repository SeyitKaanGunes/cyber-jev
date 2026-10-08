#!/usr/bin/env bash
# Büyük paketi 45 MB parçalar halinde yükler (Colab yükleme arayüzü ~100 MB üstünü 500 ile reddediyor), VM'de birleştirir. (Var olmayan alt klasöre yükleme de 500 veriyor: parçalar doğrudan /content altına.)
# WSL'de: bash scripts/colab/upload_big.sh SESSION TGZ
set -euo pipefail
S=$1; TGZ=$2
cd "$(dirname "$0")/../.."
C=/root/.local/bin/colab5
tmp=$(mktemp -d); split -b 45M -d "$TGZ" "$tmp/part_"
sha=$(sha256sum "$TGZ" | cut -d' ' -f1)
for p in "$tmp"/part_*; do
  $C upload -s "$S" "$p" "/content/$(basename "$p")" </dev/null | tail -1
done
$C exec -s "$S" -f scripts/colab/join_parts.py --timeout 300 --env "SHA=$sha" </dev/null | tail -1
rm -rf "$tmp"
