#!/usr/bin/env bash
# Colab VM kurulumu: Kev (sabit commit + LoRA resume yaması), bağımlılıklar, hızlandırıcı kerneller.
# Kullanım (VM'de, repo /content/cyber_jev altına yüklendikten sonra):
#   bash /content/cyber_jev/scripts/colab_bootstrap.sh
set -euo pipefail

REPO=/content/cyber_jev
KEV=$REPO/third_party/kev
KEV_COMMIT=84847f0a883d900f7de5b7a57eaa341ca7f9a6b4
VENV=/content/venv

nvidia-smi --query-gpu=name,memory.total --format=csv

if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [ ! -d "$KEV/.git" ]; then
  git clone https://github.com/jaredpalmer/kev "$KEV"
fi
git -C "$KEV" fetch --depth 1 origin "$KEV_COMMIT" 2>/dev/null || true
git -C "$KEV" checkout -q "$KEV_COMMIT"
for patch in "$REPO"/patches/*.patch; do   # sırayla: kev-lora-resume, kev-loss-combo
  if git -C "$KEV" apply --check "$patch" 2>/dev/null; then
    git -C "$KEV" apply "$patch"; echo "$(basename "$patch") uygulandı"
  elif git -C "$KEV" apply --reverse --check "$patch" 2>/dev/null; then
    echo "$(basename "$patch") zaten uygulanmış"
  else
    echo "HATA: $(basename "$patch") uymuyor"; exit 1
  fi
done

export UV_HTTP_TIMEOUT=600
uv venv --allow-existing --python 3.13 "$VENV"
source "$VENV/bin/activate"
uv pip install --python "$VENV/bin/python" torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python "$VENV/bin/python" transformers==5.17.0 peft==0.21.0 accelerate==1.15.0 "datasets>=3.0" "numpy>=2" "pydantic>=2.9" scikit-learn pytest
uv pip install --python "$VENV/bin/python" --no-deps -e "$KEV"

# Hızlandırıcı kerneller (Kev'in Modal imajıyla aynı sürümler). Kurulamazsa referans PyTorch koduna düşer: doğru ama yavaş.
# triton>=3.7.1: fla'nın gated chunk backward'ı triton 3.4-3.7.0 ile yanlış sonuç veriyor (fla#640).
# causal-conv1d: torch 2.8 / CUDA 12 / Python 3.13 için hazır wheel; --no-deps, yoksa torch'un triton 3.4 sabitlemesi geri gelir.
CAUSAL_CONV1D=https://github.com/Dao-AILab/causal-conv1d/releases/download/v1.7.0/causal_conv1d-1.7.0%2Bcu12torch2.8cxx11abiTRUE-cp313-cp313-linux_x86_64.whl
uv pip install --python "$VENV/bin/python" flash-linear-attention==0.5.2 "triton>=3.7.1" || echo "UYARI: flash-linear-attention kurulamadı"
uv pip install --python "$VENV/bin/python" --no-deps "$CAUSAL_CONV1D" || echo "UYARI: causal-conv1d kurulamadı"

python - <<'EOF'
import torch, transformers, peft
print("torch", torch.__version__, "cuda", torch.cuda.is_available(), torch.cuda.get_device_name(0))
print("transformers", transformers.__version__, "peft", peft.__version__)
for mod in ("fla", "causal_conv1d"):
    try:
        __import__(mod); print(mod, "OK")
    except Exception as e:
        print(mod, "YOK:", type(e).__name__, e)
EOF
echo "kurulum tamam: source $VENV/bin/activate"
