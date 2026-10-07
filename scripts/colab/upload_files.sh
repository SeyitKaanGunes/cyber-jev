#!/usr/bin/env bash
# Repo dosyalarını VM'deki /content/cyber_jev altına aynı yollarla yükler. WSL'de: bash scripts/colab/upload_files.sh SESSION dosya...
S=$1; shift
cd "$(dirname "$0")/../.."
for f in "$@"; do /root/.local/bin/colab5 upload -s "$S" "$f" "/content/cyber_jev/$f" </dev/null | tail -1; done
