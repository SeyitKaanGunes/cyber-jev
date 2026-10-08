"""Bağımsız test adayı / doğal negatif kontrolü için tahmin: eşikler TAHMİNDEN ÖNCE protokol olarak dondurulur.

1) calibration.json'daki (yalnızca calib'den seçilmiş) eşiklerle iki protokol yazar: <out>/protocol_f1_max.json ve
   <out>/protocol_fpr1.json. Protokol, istek dosyasının SHA-256'sını ve sıcaklıkları içerir; tahmin sonrası değiştirilmez.
2) Sonra tahmin üretir: <out>/predictions.jsonl, Alperen'in skorlayıcısının biçiminde
   {"id", "request_sha256", "answers": {q: {"probabilities": {"false", "true"}}}} (sıcaklık uygulanmış).
Skorlama ayrı adımda: data/v1.9/scripts/score_v19_holdout.py --predictions ... --protocol ... (eşik aramaz).

Kullanım: python scripts/holdout_predict.py RUN CALIBRATION.json REQUESTS.jsonl OUT_DIR --name v19-indep
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def request_hash(row: dict) -> str:
    # Alperen'in cyberjev/heldout_scoring.py request_hash'i ile birebir aynı
    return hashlib.sha256(json.dumps({k: row[k] for k in ("state", "questions")}, ensure_ascii=False).encode()).hexdigest()


def temper(p_true: float, T: float) -> float:
    eps = 1e-12
    a, b = math.log(max(p_true, eps)) / T, math.log(max(1 - p_true, eps)) / T
    m = max(a, b)
    return math.exp(a - m) / (math.exp(a - m) + math.exp(b - m))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("calibration")
    ap.add_argument("requests")
    ap.add_argument("out")
    ap.add_argument("--name", required=True)
    ap.add_argument("--max-state", type=int, default=4096)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cal = json.loads(Path(args.calibration).read_text(encoding="utf-8"))
    req_bytes = Path(args.requests).read_bytes()
    rows = [json.loads(l) for l in req_bytes.decode("utf-8").splitlines() if l.strip()]
    questions = sorted({q for r in rows for q in r["questions"]})
    missing = [q for q in questions if q not in cal["thresholds"]]
    if missing:
        raise SystemExit(f"calib eşiği olmayan sorular: {missing}")
    T = cal["temperatures"]["noul"]

    for point in [pt for pt in ("f1_max", "f1_mid", "fpr1") if all(pt in cal["thresholds"][q] for q in questions)]:
        proto = out / f"protocol_{point}.json"
        content = {
            "version": f"{args.name}-{point}",
            "frozen_before_any_task_predictions": True,
            "dataset_sha256": hashlib.sha256(req_bytes).hexdigest(),
            "reference_model": str(args.run),
            "threshold_source": f"calib split, {point} çalışma noktası (scripts/calibrate.py); test üzerinde eşik aranmadı",
            "temperature_noul": T,
            "thresholds": {q: cal["thresholds"][q][point] for q in questions},
            "no_population_risk_certification": True,
            "human_gold": False,
        }
        if proto.exists():   # yarıda kalan adım yeniden çalışabilsin: protokol değişmediyse olduğu gibi kalır
            old = json.loads(proto.read_text(encoding="utf-8"))
            if any(old.get(k) != content[k] for k in ("dataset_sha256", "temperature_noul", "thresholds", "reference_model")):
                raise SystemExit(f"{proto} mevcut kalibrasyondan farklı: protokol bir kez dondurulur, üzerine yazılmaz")
            continue
        proto.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")

    from cyberjev.predictor import CyberJevPredictor
    pred = CyberJevPredictor(args.run, device=args.device, max_state=args.max_state)
    tmp, final = out / "predictions.jsonl.tmp", out / "predictions.jsonl"
    written = 0
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            res = pred.predict([{"id": r["id"], "state": r["state"], "questions": r["questions"]}])[0]
            answers = {}
            for q, a in res["answers"].items():
                pt = temper(a["probabilities"]["true"], T)
                answers[q] = {"probabilities": {"false": 1 - pt, "true": pt}}
            f.write(json.dumps({"id": r["id"], "request_sha256": request_hash(r), "answers": answers}) + "\n")
            written += 1
    if written != len(rows):
        raise SystemExit(f"eksik tahmin: {written}/{len(rows)}")
    os.replace(tmp, final)   # predictions.jsonl yalnız tamamlanınca görünür (run_plan bunu 'bitti' işareti sayar)
    print(f"{len(rows)} istek -> {final}; protokoller: {sorted(p.name for p in out.glob('protocol_*'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
