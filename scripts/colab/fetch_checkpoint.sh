#!/usr/bin/env bash
# Bir koşunun checkpoint'ini (LoRA adaptörü + pointer head + config) indirir. WSL'de: bash scripts/colab/fetch_checkpoint.sh SESSION RUN
S=$1; NAME=$2
cd "$(dirname "$0")/../.."
OUT=checkpoints/$NAME; mkdir -p "$OUT"
for f in adapter_model.safetensors adapter_config.json head.pt tokenizer.json tokenizer_config.json chat_template.jinja training_config.json training_metrics.json; do
  /root/.local/bin/colab5 download -s "$S" "/content/runs/$NAME/$f" "$OUT/$f" </dev/null >/dev/null 2>&1 && echo "ok $f" || echo "YOK $f"
done
