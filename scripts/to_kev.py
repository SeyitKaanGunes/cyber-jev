"""Bizim şemadaki JSONL'ı Kev eğitim biçimine çevirir; istenirse bir LODO grubunu (sızıntı kuralıyla) dışarıda bırakır.

Kullanım:
  python scripts/to_kev.py data/final/train.jsonl data/kev/train.jsonl
  python scripts/to_kev.py data/final/train.jsonl data/kev/train_lodo_B.jsonl --hold-out B
  python scripts/to_kev.py data/final/train.jsonl data/kev/test_B.jsonl --only-group B
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import convert_jsonl  # noqa: E402
from cyberjev.schema import lodo_excluded  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--hold-out", help="bu LODO grubunu (ve o gruptan saldırı içeren sentetikleri) çıkar")
    ap.add_argument("--only-group", help="yalnızca bu LODO grubunun kayıtlarını al (LODO test seti)")
    ap.add_argument("--no-labels", action="store_true")
    args = ap.parse_args()

    keep = None
    if args.hold_out:
        keep = lambda r: not lodo_excluded(r, args.hold_out)  # noqa: E731
    elif args.only_group:
        keep = lambda r: r["source_group"] == args.only_group  # noqa: E731
    n = convert_jsonl(args.src, args.dst, with_labels=not args.no_labels, keep=keep)
    print(f"{n} kayıt -> {args.dst}")


if __name__ == "__main__":
    main()
