#!/usr/bin/env bash
# Bir koşunun değerlendirme çıktılarını indirir (pilot karar script'inin okuduğu her dosya dahil).
# WSL'de: bash scripts/colab/fetch_run.sh SESSION RUN_NAME [EK_DOSYALAR...]
S=$1; NAME=$2; shift 2
cd "$(dirname "$0")/../.."
OUT=results/$NAME
FILES="eval_val/metrics.json eval_val/rows.jsonl eval_calib/metrics.json eval_calib/rows.jsonl
calibration.json calibration.sha256 calibration_k1_candval.json calibration_k2.json
eval_cand_val/metrics.json eval_cand_val/rows.jsonl eval_cand_calib/metrics.json eval_cand_calib/rows.jsonl
training_metrics.json training_config.json
holdout_independent_eval/predictions.jsonl holdout_independent_eval/protocol_f1_max.json
holdout_independent_eval/protocol_f1_mid.json holdout_independent_eval/protocol_fpr1.json
holdout_challenge/predictions.jsonl holdout_challenge/protocol_f1_max.json
holdout_challenge/protocol_f1_mid.json holdout_challenge/protocol_fpr1.json
eval_external/external.json
eval_external/atbench.predictions.jsonl eval_external/atbench500.predictions.jsonl
eval_external/rjudge.predictions.jsonl eval_external/jackhhao.predictions.jsonl
eval_external/notinject.predictions.jsonl eval_external/deepset.predictions.jsonl
eval_external/turkish.predictions.jsonl $*"
n=0; miss=0
for f in $FILES; do
  mkdir -p "$OUT/$(dirname "$f")"
  if /root/.local/bin/colab5 download -s "$S" "/content/runs/$NAME/$f" "$OUT/$f" </dev/null >/dev/null 2>&1; then
    n=$((n+1))
  else
    echo "yok: $f"; miss=$((miss+1))
  fi
done
echo "$NAME: $n dosya indi, $miss eksik -> $OUT"
