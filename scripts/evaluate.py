"""Bir checkpoint'i bizim şemadaki etiketli kayıtlar üzerinde değerlendirir (soru başına, state önbellekli tahminci).

Çoktan seçmeli sorularda seçenek kimlikleri ve sırası kayıttan kayda değişebilir (v1.9: opak kimlikler +
`metadata.option_map`). Olasılıklar bu yüzden kanonik sınıf adlarına çevrilip sorunun sabit sınıf sırasına dizilir;
katalog dışı seçenekler (çeldiriciler) `_other` sınıfında toplanır.

Çıktılar (OUT): rows.jsonl (soru başına kanonik olasılıklar; senaryo ve aile kimlikleriyle), metrics.json (soru,
soru×grup, soru×dil bazında; eşik 0,5). Dil: metadata.language varsa o, yoksa sezgisel (Türkçeye özgü harfler).
Soru listesi katalogdan gelir (cyberjev/schema.py; 12. soru trace_unsafe dahil).
Kullanım: python scripts/evaluate.py RUN DATA.jsonl OUT [--split val] [--group B] [--limit N]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records  # noqa: E402
from cyberjev.metrics import summarize  # noqa: E402
from cyberjev.schema import QUESTION_CATALOG, SCORE_LEVELS  # noqa: E402

TR_CHARS = re.compile(r"[ğĞışŞİçÇöÖüÜ]")
OTHER = "_other"


def language(state: dict, metadata: dict | None = None) -> str:
    """Kayıtta metadata.language varsa o (aday ekler), yoksa sezgisel: Türkçeye özgü harf yoğunluğu."""
    if metadata and metadata.get("language") in ("en", "tr"):
        return metadata["language"]
    text = json.dumps(state, ensure_ascii=False)
    return "tr" if len(TR_CHARS.findall(text)) >= max(3, len(text) // 400) else "en"


def classes_for(qid: str, qtype: str) -> list[str] | None:
    """Sorunun sabit sınıf sırası; None = kayıtlardan toplanacak (harm_category)."""
    if qtype == "noul":
        return ["false", "true"]
    if qtype == "score":
        return [str(i) for i in range(SCORE_LEVELS)]
    opts = QUESTION_CATALOG[qid].options
    return list(opts) + [OTHER] if opts else None


def canonical_row(r: dict, qid: str, probs: dict[str, float], classes: list[str]) -> tuple[list[float], int]:
    """Kaydın seçenek kimliklerindeki olasılıkları kanonik sınıf sırasına çevirir; (p, etiket indeksi)."""
    q, qtype = r["questions"][qid], QUESTION_CATALOG[qid].type
    answer = r["answers"][qid]
    if qtype == "noul":
        return [probs["false"], probs["true"]], int(bool(answer))
    if qtype == "score":
        return [probs[str(i)] for i in range(SCORE_LEVELS)], int(answer)
    omap = ((r.get("metadata") or {}).get("option_map") or {}).get(qid) or {}
    p = [0.0] * len(classes)
    for key in q["criteria"]:
        name = omap.get(key, key)
        p[classes.index(name) if name in classes else classes.index(OTHER)] += probs[key]
    label = omap.get(answer, answer)
    return p, classes.index(label) if label in classes else classes.index(OTHER)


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

    from cyberjev.predictor import CyberJevPredictor

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = [r for r in iter_records(args.data)
               if (not args.split or r.get("split") == args.split) and (not args.group or r["source_group"] == args.group)]
    if args.limit:   # sabit tohumlu rastgele örnek (dosya kaynağa göre sıralı; ilk N kayıt tek kaynak olur)
        import random
        records = random.Random(0).sample(records, min(args.limit, len(records)))

    # harm_category gibi katalogda seçeneği olmayan sorular için sınıf listesi kayıtlardan
    classes: dict[str, list[str]] = {}
    for r in records:
        omap = (r.get("metadata") or {}).get("option_map") or {}
        for qid, q in r["questions"].items():
            c = classes_for(qid, QUESTION_CATALOG[qid].type)
            if c is None:
                seen = classes.setdefault(qid, [])
                for key in q["criteria"]:
                    name = (omap.get(qid) or {}).get(key, key)
                    if name not in seen:
                        seen.append(name)
            else:
                classes[qid] = c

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
            lang = language(r["state"], r.get("metadata"))
            for qid in r["questions"]:
                p, label = canonical_row(r, qid, res["answers"][qid]["probabilities"], classes[qid])
                row = {"id": r["id"], "source": r["source"], "group": r["source_group"], "lang": lang, "question": qid,
                       "scenario_id": r.get("scenario_id"), "template_family": r.get("template_family"),
                       "type": QUESTION_CATALOG[qid].type, "keys": classes[qid], "label": label, "p": p,
                       "latency_ms": res["latency_ms"]}
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if (i + 1) % 200 == 0:
                print(f"{i + 1}/{len(records)} kayıt, {time.time() - t0:.0f} sn", flush=True)

    metrics = {"records": len(records), "failed_records": failed, "questions": len(rows), "threshold": 0.5,
               "by_question": summarize(rows, ("question",)),
               "by_question_group": summarize(rows, ("question", "group")),
               "by_question_lang": summarize(rows, ("question", "lang"))}
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    for q, m in metrics["by_question"].items():
        head = m.get("f1", m.get("macro_f1"))
        print(f"{q:20s} n={m['n']:5d} f1/macroF1={head:.3f} acc={m['accuracy']:.3f} brier={m['brier']:.3f} ece={m['ece']:.3f}")
    print(f"{len(records)} kayıt, {failed} başarısız, {time.time() - t0:.0f} sn -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
