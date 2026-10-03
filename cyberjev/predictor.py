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
    def __init__(self, run: str, device: str = "cuda", max_state: int = 4096, temperature: float | None = None):
        """run: Kev checkpoint klasörü veya HF Hub kimliği. temperature=None: checkpoint'teki kalibre sıcaklık."""
        from kev.checkpoint import LoadOptions
        from kev.model import training_context
        from kev.predictors import LocalPredictor

        opts = LoadOptions(temperature=temperature) if temperature is not None else LoadOptions()
        self._predict = LocalPredictor(run, device, opts=opts, context=training_context(max_state))

    def predict(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for req in requests:
            pred = self._predict(kev_request(req["state"], req["questions"]))
            out.append({
                "id": req["id"],
                "answers": {qid: {"probabilities": p} for qid, p in pred["probabilities"].items()},
                "latency_ms": pred["latency_ms"],
            })
        return out
