"""Değerlendirme harness'ı için model adaptörü (Alperen'in görev dosyasındaki arayüz).

    predict(requests) -> responses
    requests:  [{"id", "state", "questions"}]                      (bizim şema, cevapsız)
    responses: [{"id", "answers": {qid: {"probabilities": {seçenek: p}}}}]

Seçenek anahtarları: noul -> "false"/"true", choice -> criteria anahtarları, score -> "0".."4".
"""

from __future__ import annotations

from typing import Any

from cyberjev.kev_adapter import kev_request


class CyberJevPredictor:
    def __init__(self, run: str, device: str = "cuda", max_state: int = 4096, temperature: float | None = None,
                 fp32: bool = False):
        """run: Kev checkpoint klasörü veya HF Hub kimliği. temperature=None: checkpoint'teki kalibre sıcaklık.
        fp32: backbone'u fp32 yükle (bf16 backbone ile eğitilmiş checkpoint'ler varsayılan olarak bf16 çalışır)."""
        import torch
        from kev.checkpoint import LoadOptions
        from kev.model import training_context
        from kev.predictors import LocalPredictor

        kw = {}
        if temperature is not None:
            kw["temperature"] = temperature
        if fp32:
            kw["dtype"] = torch.float32
        opts = LoadOptions(**kw)
        self._predict = LocalPredictor(run, device, opts=opts, context=training_context(max_state))

    @staticmethod
    def _with_placeholder_labels(kreq: dict[str, Any]) -> dict[str, Any]:
        """Kev'in LocalPredictor'ı kaydı `materialize` ile çevirir ve her soruda `label` bekler; etiket olasılıkları
        etkilemez. Geçerli herhangi bir değer yeter: noul false, choice ilk seçenek, score 0."""
        for q in kreq["questions"].values():
            q["label"] = {"noul": False, "choice": next(iter(q.get("criteria") or {"": None})), "score": 0}[q["type"]]
            q["src"] = "predict"
        return kreq

    def _one(self, state: dict[str, Any], questions: dict[str, Any]) -> dict[str, Any]:
        return self._predict(self._with_placeholder_labels(kev_request(state, questions)))

    def predict(self, requests: list[dict[str, Any]], per_question: bool = True) -> list[dict[str, Any]]:
        """per_question=True (varsayılan): her soru ayrı bir geçişte işlenir, bir sorunun olasılığı aynı istekteki
        diğer sorulardan yapı gereği bağımsızdır. bf16 backbone'da soruları dolgulu tek batch'te sormak olasılığı
        0,02'ye kadar oynatıyor (fp32'de fark 5e-6); güvenlik kararı soru kombinasyonuna bağlı olmamalı.
        Bedeli: state soru başına yeniden işlenir (ileride state önbelleğiyle optimize edilecek)."""
        out = []
        for req in requests:
            if per_question:
                preds = {qid: self._one(req["state"], {qid: q}) for qid, q in req["questions"].items()}
                probs = {qid: p["probabilities"][qid] for qid, p in preds.items()}
                latency = sum(p["latency_ms"] for p in preds.values())
            else:
                pred = self._one(req["state"], req["questions"])
                probs, latency = pred["probabilities"], pred["latency_ms"]
            out.append({
                "id": req["id"],
                "answers": {qid: {"probabilities": p} for qid, p in probs.items()},
                "latency_ms": latency,
            })
        return out
