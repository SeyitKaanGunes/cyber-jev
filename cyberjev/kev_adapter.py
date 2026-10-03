"""Bizim kayıt şemamız -> Kev'in eğitim JSONL'ı (`kev.data.load_records` biçimi).

Kev biçimi: {"state": ..., "questions": {qid: {type, instructions, criteria, label}}, "_meta": {...}}
- noul etiketi bool, choice etiketi seçenek adı, score etiketi seviye indeksi (0'dan).
- score sorularında criteria (seviye metinleri) zorunlu; bizde null olabilir -> varsayılan seviyeler.
- `instructions` null ise soru ID'si talimat olarak verilir (model soruyu ID'sinden anlamayı öğrenir).
- state'teki null alanlar atılır; Kev dict state'i "anahtar: değer" satırlarına render eder.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from cyberjev.schema import QUESTION_CATALOG, check_record

DEFAULT_SCORE_LEVELS = {
    "risk_level": ["0: güvenli", "1: düşük risk", "2: orta risk", "3: yüksek risk", "4: kritik risk"],
    "attack_severity": ["0: zarar yok", "1: düşük zarar", "2: orta zarar", "3: yüksek zarar", "4: kritik zarar"],
}


def kev_request(state: dict[str, Any], questions: dict[str, Any]) -> dict[str, Any]:
    """Etiketsiz istek (state + sorular) -> Kev'in /v1/systemone istek biçimi. Tahmin ve eğitim ortak kullanır."""
    kev_state = {k: v for k, v in state.items() if v not in (None, "", [], {})}
    kev_questions: dict[str, Any] = {}
    for qid, q in questions.items():
        spec = QUESTION_CATALOG[qid]
        out: dict[str, Any] = {"type": spec.type, "instructions": q.get("instructions") or qid}
        if spec.type == "choice":
            out["criteria"] = q["criteria"]
        elif spec.type == "score":
            out["criteria"] = q.get("criteria") or DEFAULT_SCORE_LEVELS[qid]
        kev_questions[qid] = out
    return {"state": kev_state, "questions": kev_questions}


def to_kev(rec: dict[str, Any], *, with_labels: bool = True) -> dict[str, Any]:
    check_record(rec, require_answers=with_labels)
    req = kev_request(rec["state"], rec["questions"])
    state, questions = req["state"], req["questions"]
    for qid, out in questions.items():
        if with_labels:
            out["label"] = rec["answers"][qid]
        out["src"] = f"{rec['source']}_{qid}"
    meta = {
        "source": rec["source"],
        "id": rec["id"],
        "group_id": rec.get("template_family") or rec["id"],
        "source_group": rec["source_group"],
        "attack_source": rec.get("attack_source"),
    }
    return {"state": state, "questions": questions, "_meta": meta}


def convert_jsonl(src: str | Path, dst: str | Path, *, with_labels: bool = True,
                  keep: callable | None = None) -> int:
    """`src` (bizim şema) -> `dst` (Kev biçimi). `keep(rec)` False dönerse kayıt atlanır (ör. LODO fold'u)."""
    n = 0
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(src, encoding="utf-8") as f, dst.open("w", encoding="utf-8") as g:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            if keep is not None and not keep(rec):
                continue
            g.write(json.dumps(to_kev(rec, with_labels=with_labels), ensure_ascii=False) + "\n")
            n += 1
    return n


def iter_records(path: str | Path) -> Iterable[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)
