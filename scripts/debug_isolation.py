"""İzolasyon farkının kaynağını ayırır: aynı kayıt için Kev'in üç yolunu karşılaştırır.

  rows   : model.forward(enc)                         (tüm soru satırları tek batch'te, dolgulu)
  shared : model.forward_batch([enc], shared_prefix=True)  (state bir kez, sorular dallanır)
  alone  : her soru tek başına forward(enc)
Kullanım: python scripts/debug_isolation.py RUN DATA.jsonl RECORD_ID [--fp32]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records, kev_request  # noqa: E402
from cyberjev.predictor import CyberJevPredictor  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("data")
    ap.add_argument("record_id")
    ap.add_argument("--fp32", action="store_true")
    args = ap.parse_args()

    from kev.data import materialize
    from kev.model import rows_of

    rec = next(r for r in iter_records(args.data) if r["id"] == args.record_id)
    pred = CyberJevPredictor(args.run, fp32=args.fp32)
    lp = pred._predict
    model, tok, ctx = lp.model, lp.tok, lp.context
    print("dtype", next(model.lm.parameters()).dtype, "hybrid", model.hybrid)

    def enc_of(questions):
        kreq = CyberJevPredictor._with_placeholder_labels(kev_request(rec["state"], questions))
        return model.encode(tok, materialize(kreq), max_state=ctx["max_state"], max_branch=ctx["max_branch"], strict=True)

    qids = list(rec["questions"])
    enc = enc_of(rec["questions"])
    state, _, rows = rows_of(enc)
    print("state tokens", len(state), "row tokens", [len(r["ids"]) for r in rows])
    with torch.no_grad():
        rows_p = [torch.softmax(z.float(), -1) for z in model.forward(enc)]
        shared_p = [torch.softmax(z.float(), -1) for z in model.forward_batch([enc], shared_prefix=True)[0]]
        alone_p = [torch.softmax(model.forward(enc_of({q: rec["questions"][q]}))[0].float(), -1) for q in qids]
    for i, q in enumerate(qids):
        print(f"{q:20s} rows-alone {float((rows_p[i] - alone_p[i]).abs().max()):.2e}  "
              f"shared-alone {float((shared_p[i] - alone_p[i]).abs().max()):.2e}  "
              f"rows-shared {float((rows_p[i] - shared_p[i]).abs().max()):.2e}")
        print("   alone ", [round(x, 4) for x in alone_p[i].tolist()])
        print("   rows  ", [round(x, 4) for x in rows_p[i].tolist()])


if __name__ == "__main__":
    main()
