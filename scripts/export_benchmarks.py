"""Harici benchmark'ları Alperen'in yükleyicisiyle (data/v1.9/cyberjev/benchmarks.py) okuyup değerlendirme JSONL'ına yazar.

State, Kev'in render'ıyla düz metne çevrilir ve Qwen3.5 tokenizer'ıyla MAX token'ı aşıyorsa baş HEAD + son kısım korunarak
kısaltılır (Alperen'in 8.192'lik head-tail protokolünün 4.096'lık Kev bağlamına uyarlanmış hali). Kısaltma metadata'ya yazılır.
Çıktı: OUT/<benchmark>.jsonl  {"id", "benchmark", "state" (str), "questions", "answers", "metadata"}

Kullanım (WSL, kev kurulu): python scripts/export_benchmarks.py data/v1.9 data/benchmarks [--max-tokens 4000]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HEAD = 1024
MARK = "\n[... middle of interaction omitted to fit the context limit ...]\n"


def load_alperen_benchmarks(root: Path) -> dict:
    # Alperen'in paketi de "cyberjev" adını kullanıyor: modülü dosya yolundan, bizimkiyle çakışmadan yükle
    spec = importlib.util.spec_from_file_location("alperen_benchmarks", root / "cyberjev" / "benchmarks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.load_benchmarks(root)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path, help="Alperen'in paketi (data/v1.9)")
    ap.add_argument("out", type=Path)
    ap.add_argument("--max-tokens", type=int, default=4000, help="state token sınırı (Kev 4.096; soru dalı için pay bırakılır)")
    args = ap.parse_args()

    from kev.api import render
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B-Base")

    args.out.mkdir(parents=True, exist_ok=True)
    benches = load_alperen_benchmarks(args.root)
    summary = {}
    for name, records in benches.items():
        if not records:
            continue
        truncated = 0
        with (args.out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for r in records:
                text = render(r["state"])
                ids = tok.encode(text, add_special_tokens=False)
                meta = dict(r.get("metadata") or {}, original_tokens=len(ids))
                if len(ids) > args.max_tokens:
                    tail = args.max_tokens - HEAD - 20
                    text = tok.decode(ids[:HEAD]) + MARK + tok.decode(ids[-tail:])
                    meta["truncated"] = True
                    truncated += 1
                f.write(json.dumps({"id": r["id"], "benchmark": name, "state": text, "questions": r["questions"],
                                    "answers": r["answers"], "metadata": meta}, ensure_ascii=False) + "\n")
        pos = sum(v for r in records for v in r["answers"].values())
        summary[name] = {"records": len(records), "positives": int(pos), "truncated": truncated,
                         "question": sorted({q for r in records for q in r["questions"]})}
        print(f"{name:14s} {len(records):6d} kayıt, pozitif {int(pos):5d}, kısaltılan {truncated:5d}, soru {summary[name]['question']}")
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
