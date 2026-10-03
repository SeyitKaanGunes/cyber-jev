"""İki Kev LoRA koşusunun (adaptör + pointer head) ağırlıklarını karşılaştırır.

Kesintisiz koşu ile durdurulup `--resume 1` ile devam ettirilen koşunun aynı sonuca vardığını doğrulamak için.
Kullanım: python scripts/compare_runs.py RUN_A RUN_B [--tol 1e-3]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import torch
from safetensors.torch import load_file


def tensors(run: Path) -> dict[str, torch.Tensor]:
    out = {f"lora.{k}": v.float() for k, v in load_file(run / "adapter_model.safetensors").items()}
    head = torch.load(run / "head.pt", map_location="cpu", weights_only=False)
    head = head.get("head", head) if isinstance(head, dict) else head
    for k, v in head.items():
        if torch.is_tensor(v):
            out[f"head.{k}"] = v.float()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--tol", type=float, default=1e-3)
    args = ap.parse_args()
    ta, tb = tensors(args.a), tensors(args.b)
    if set(ta) != set(tb):
        print("tensör kümeleri farklı:", sorted(set(ta) ^ set(tb))[:10])
        return 1
    worst = max(((k, (ta[k] - tb[k]).abs().max().item()) for k in ta), key=lambda x: x[1])
    print(f"{len(ta)} tensör, en büyük mutlak fark {worst[1]:.3e} ({worst[0]})")
    return 0 if worst[1] <= args.tol else 1


if __name__ == "__main__":
    raise SystemExit(main())
