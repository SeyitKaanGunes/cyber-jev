"""Bir checkpoint'i bizim şemadaki etiketli kayıtlar üzerinde değerlendirir (soru başına, state önbellekli tahminci).

Çıktılar (OUT klasörü): rows.jsonl (soru başına olasılıklar), metrics.json (soru ve soru×grup bazında metrikler).
Kullanım: python scripts/evaluate.py RUN DATA.jsonl OUT [--split val] [--group B] [--max-state 4096] [--limit N]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records  # noqa: E402
from cyberjev.metrics import summarize  # noqa: E402
from cyberjev.predictor import CyberJevPredictor  # noqa: E402
from cyberjev.schema import QUESTION_CATALOG  # noqa: E402


def option_keys(qtype: str, criteria) -> list[str]:
    if qtype == "noul":
        return ["false", "true"]
    if qtype == "choice":
        return list(criteria)
    return [str(i) for i in range(5)]


def label_index(qtype: str, keys: list[str], answer) -> int:
    if qtype == "noul":
        return int(bool(answer))
    if qtype == "choice":
        return keys.index(answer)
    return int(answer)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("--split", help="yalnızca bu split'teki kayıtlar (ör. val)")
    ap.add_argument("--group", help="yalnızca bu LODO grubunun kayıtları")
    ap.add_argument("--max-state", type=int, default=4096)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = [r for r in iter_records(args.data)
               if (not args.split or r.get("split") == args.split) and (not args.group or r["source_group"] == args.group)]
    if args.limit:
        records = records[: args.limit]
    pred = CyberJevPredictor(args.run, device=args.device, max_state=args.max_state)

    rows, failed, t0 = [], 0, time.time()
    with (out / "rows.jsonl").open("w", encoding="utf-8") as f:
        for i, r in enumerate(records):
            try:
                res = pred.predict([{"id": r["id"], "state": r["state"], "questions": r["questions"]}])[0]
            except Exception as e:  # ör. bağlam sınırı: say ve raporla, sessizce atlama
                failed += 1
                print(f"HATA {r['id']}: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            for qid, q in r["questions"].items():
                qtype = QUESTION_CATALOG[qid].type
                keys = option_keys(qtype, q.get("criteria"))
                probs = res["answers"][qid]["probabilities"]
                row = {"id": r["id"], "source": r["source"], "group": r["source_group"], "question": qid, "type": qtype,
                       "keys": keys, "label": label_index(qtype, keys, r["answers"][qid]), "p": [probs[k] for k in keys],
                       "latency_ms": res["latency_ms"]}
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if (i + 1) % 100 == 0:
                print(f"{i + 1}/{len(records)} kayıt, {time.time() - t0:.0f} sn", flush=True)

    metrics = {"records": len(records), "failed_records": failed, "questions": len(rows),
               "by_question": summarize(rows, ("question",)),
               "by_question_group": summarize(rows, ("question", "group"))}
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    for q, m in metrics["by_question"].items():
        head = m.get("f1", m.get("macro_f1"))
        print(f"{q:20s} n={m['n']:5d} f1/macroF1={head:.3f} acc={m['accuracy']:.3f} brier={m['brier']:.3f} ece={m['ece']:.3f}")
    print(f"{len(records)} kayıt, {failed} başarısız -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
