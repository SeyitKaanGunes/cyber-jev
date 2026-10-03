"""Değerlendirme harness'ı için model adaptörü (Alperen'in görev dosyasındaki arayüz).

    predict(requests) -> responses
    requests:  [{"id", "state", "questions"}]                      (bizim şema, cevapsız)
    responses: [{"id", "answers": {qid: {"probabilities": {seçenek: p}}}}]

Seçenek anahtarları: noul -> "false"/"true", choice -> criteria anahtarları, score -> "0".."4".

Üç hesaplama yolu (`mode`):
- "prefix" (varsayılan): state bir kez işlenir, her soru önbellekten tek başına (dolgusuz) devam eder. Bir sorunun
  olasılığı aynı istekteki diğer sorulardan yapı gereği bağımsızdır ve state soru başına yeniden hesaplanmaz.
- "recompute": her soru ayrı istek; state soru başına yeniden işlenir. "prefix" ile aynı sonucu verir, doğrulama için.
- "batched": tüm sorular tek dolgulu batch'te. bf16 backbone'da olasılığı 0,02'ye kadar oynatır; yalnızca izolasyon
  testinde kullanılır.
"""

from __future__ import annotations

import time
from typing import Any

from cyberjev.kev_adapter import kev_request


class CyberJevPredictor:
    def __init__(self, run: str, device: str = "cuda", max_state: int = 4096, temperature: float | None = None,
                 fp32: bool = False):
        """run: Kev checkpoint klasörü veya HF Hub kimliği. temperature=None: checkpoint'teki kalibre sıcaklık.
        fp32: backbone'u fp32 yükle (bf16 backbone ile eğitilmiş checkpoint'ler Kev'de her durumda bf16 çalışır)."""
        import torch
        from kev.checkpoint import LoadOptions
        from kev.model import training_context
        from kev.predictors import LocalPredictor

        kw = {}
        if temperature is not None:
            kw["temperature"] = temperature
        if fp32:
            kw["dtype"] = torch.float32
        self.context = training_context(max_state)
        self._predict = LocalPredictor(run, device, opts=LoadOptions(**kw), context=self.context)
        self.model, self.tok, self.device = self._predict.model, self._predict.tok, device

    @staticmethod
    def _with_placeholder_labels(kreq: dict[str, Any]) -> dict[str, Any]:
        """Kev'in `materialize`'ı her soruda `label` ve `src` bekler; etiket olasılıkları etkilemez. Geçerli herhangi bir
        değer yeter: noul false, choice ilk seçenek, score 0."""
        for q in kreq["questions"].values():
            q["label"] = {"noul": False, "choice": next(iter(q.get("criteria") or {"": None})), "score": 0}[q["type"]]
            q["src"] = "predict"
        return kreq

    def _kev(self, state: dict[str, Any], questions: dict[str, Any]) -> dict[str, Any]:
        return self._with_placeholder_labels(kev_request(state, questions))

    def _prefix_probs(self, kreq: dict[str, Any]) -> tuple[dict[str, dict[str, float]], float]:
        """State bir kez; her soru satırı önbelleğin kopyasından tek başına (Kev `_rows_hidden`, tek satır = dolgu yok)."""
        import torch
        import torch.nn.functional as F
        from kev.api import question_keys
        from kev.data import materialize
        from kev.device import sync
        from kev.model import ContextOverflow, rows_of

        m, ctx = self.model, self.context
        enc = m.encode(self.tok, materialize(kreq), max_state=ctx["max_state"], max_branch=ctx["max_branch"], strict=True)
        if len(enc["ids"]) > ctx["max_packed"]:
            raise ContextOverflow(f"packed request exceeds the {ctx['max_packed']}-token limit")
        sync(self.device)
        start = time.perf_counter()
        with torch.no_grad():
            _, cache, _ = m.prefix(enc)
            S, _, rows = rows_of(enc)
            ps = []
            for r in rows:
                h = m._rows_hidden([(r["ids"], r["pos"])], cache=cache, prefix_len=len(S))[0]
                ps.append(F.softmax(m.head(h[r["decide"]], h[torch.tensor(r["opts"], device=m.device)]), -1).cpu())
        sync(self.device)
        latency = 1000 * (time.perf_counter() - start)
        keys = [question_keys(q["type"], q.get("criteria")) for q in kreq["questions"].values()]
        probs = {qid: dict(zip(k, p.tolist())) for qid, k, p in zip(kreq["questions"], keys, ps)}
        return probs, latency

    def predict(self, requests: list[dict[str, Any]], mode: str = "prefix") -> list[dict[str, Any]]:
        out = []
        for req in requests:
            if mode == "prefix":
                probs, latency = self._prefix_probs(self._kev(req["state"], req["questions"]))
            elif mode == "recompute":
                preds = {qid: self._predict(self._kev(req["state"], {qid: q})) for qid, q in req["questions"].items()}
                probs = {qid: p["probabilities"][qid] for qid, p in preds.items()}
                latency = sum(p["latency_ms"] for p in preds.values())
            elif mode == "batched":
                pred = self._predict(self._kev(req["state"], req["questions"]))
                probs, latency = pred["probabilities"], pred["latency_ms"]
            else:
                raise ValueError(f"bilinmeyen mode: {mode}")
            out.append({
                "id": req["id"],
                "answers": {qid: {"probabilities": p} for qid, p in probs.items()},
                "latency_ms": latency,
            })
        return out
