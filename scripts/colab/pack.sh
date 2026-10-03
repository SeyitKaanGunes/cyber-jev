#!/usr/bin/env bash
# Repo'nun commit'lenmiş hali + verilen veri dosyaları -> /tmp/cyberjev.tgz (Colab'a yüklemek için)
# Kullanım (WSL'de, repo kökünde): bash scripts/colab/pack.sh data/kev/toy_long.jsonl data/toy/toy_long.jsonl
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
git archive HEAD | tar x -C "$tmp"
for f in "$@"; do mkdir -p "$tmp/$(dirname "$f")"; cp "$f" "$tmp/$f"; done
tar czf /tmp/cyberjev.tgz -C "$tmp" .
rm -rf "$tmp"
ls -la /tmp/cyberjev.tgz
