"""JSONL dosyalarını kayıt şemasına göre denetler.

Kullanım: python scripts/validate_jsonl.py data/processed/*.jsonl [--no-answers]
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.schema import validate_record  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--no-answers", action="store_true", help="değerlendirme kayıtları: answers zorunlu değil")
    ap.add_argument("--max-errors", type=int, default=20)
    args = ap.parse_args()

    total = bad = 0
    ids: set[str] = set()
    per_source: collections.Counter[str] = collections.Counter()
    shown = 0
    for path in args.paths:
        with open(path, encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                if not line.strip():
                    continue
                total += 1
                rec = json.loads(line)
                errs = validate_record(rec, require_answers=not args.no_answers)
                if rec.get("id") in ids:
                    errs.append("id: tekrar ediyor")
                ids.add(rec.get("id"))
                per_source[str(rec.get("source"))] += 1
                if errs:
                    bad += 1
                    if shown < args.max_errors:
                        print(f"{path}:{lineno} {rec.get('id')}: " + "; ".join(errs))
                        shown += 1
    print(f"\n{total} kayıt, {bad} hatalı. Kaynaklar: {dict(per_source)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
