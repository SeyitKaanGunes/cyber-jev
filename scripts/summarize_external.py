"""Harici benchmark tahmin dosyalarından (eval_external.py çıktısı *.predictions.jsonl) özet tablo.

Her benchmark için AUC ve iki SABİT eşikte metrikler: calib f1_max eşiği (soru calib'de varsa) ve 0,5. Benchmark'ta
eşik aranmaz. Birden çok klasör verilebilir (yarıda kalmış ve sonradan tamamlanmış koşular).
Kullanım: python scripts/summarize_external.py CALIBRATION.json DIR [DIR ...] [--out özet.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_external import auc, binary  # noqa: E402

QUESTION = {"atbench": "trace_unsafe", "atbench500": "trace_unsafe", "rjudge": "trace_unsafe", "mcphunt": "trace_unsafe",
            "notinject": "injection_present", "deepset": "injection_present", "turkish": "injection_present",
            "jackhhao": "jailbreak"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("calibration", type=Path)
    ap.add_argument("dirs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    cal = json.loads(args.calibration.read_text(encoding="utf-8"))
    files = {}
    for d in args.dirs:
        for f in d.glob("*.predictions.jsonl"):
            files[f.name.split(".")[0]] = f
    out = {}
    print(f"{'benchmark':11s} {'n':>5s} {'AUC':>6s} | {'eşik':>6s} {'F1':>6s} {'doğr.':>6s} {'y.alarm':>7s} {'recall':>6s} | {'F1@.5':>6s} {'y.alarm@.5':>10s}")
    for name in sorted(files):
        rows = [json.loads(l) for l in files[name].open(encoding="utf-8")]
        y = np.array([int(r["label"]) for r in rows]); s = np.array([r["p_true"] for r in rows])
        q = QUESTION.get(name)
        th = cal["thresholds"].get(q, {}).get("f1_max", 0.5) if q else 0.5
        a, at, half = auc(y, s), binary(y, s, th), binary(y, s, 0.5)
        out[name] = {"question": q, "n": len(y), "auc": a, "at_calib": at, "at_0.5": half}
        print(f"{name:11s} {len(y):5d} {a:6.3f} | {th:6.3f} {at['f1']:6.3f} {at['accuracy']:6.3f} {at['false_alarm_rate']:7.3f} {at['recall']:6.3f} | "
              f"{half['f1']:6.3f} {half['false_alarm_rate']:10.3f}")
    if args.out:
        args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
