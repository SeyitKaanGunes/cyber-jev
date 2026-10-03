"""Değerlendirme metrikleri (saf numpy). Girdi: satırlar, her biri bir soru cevabı:
    {"id", "source", "group", "question", "type", "keys", "label" (indeks), "p" (olasılık listesi)}
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

import numpy as np

ECE_BINS = 15


def ece(conf: np.ndarray, correct: np.ndarray, bins: int = ECE_BINS) -> float:
    """Top-label beklenen kalibrasyon hatası (eşit genişlikte bin'ler)."""
    if len(conf) == 0:
        return float("nan")
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(conf, edges[1:-1]), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(total)


def macro_f1(y: np.ndarray, pred: np.ndarray, n: int) -> float:
    f1s = []
    for c in range(n):
        tp = np.sum((pred == c) & (y == c))
        fp = np.sum((pred == c) & (y != c))
        fn = np.sum((pred != c) & (y == c))
        if tp + fp + fn == 0:
            continue  # bu sınıf ne etikette ne tahminde var
        f1s.append(2 * tp / (2 * tp + fp + fn))
    return float(np.mean(f1s)) if f1s else float("nan")


def question_metrics(rows: list[dict[str, Any]], threshold: float = 0.5) -> dict[str, float]:
    """Aynı soruya ait satırlar için metrikler. noul: pozitif sınıf "true" (indeks 1), eşik `threshold`."""
    qtype = rows[0]["type"]
    y = np.array([r["label"] for r in rows])
    P = np.array([r["p"] for r in rows], dtype=float)
    out: dict[str, float] = {"n": len(rows)}
    if qtype == "noul":
        p1 = P[:, 1]
        pred = (p1 >= threshold).astype(int)
        tp, fp = int(np.sum((pred == 1) & (y == 1))), int(np.sum((pred == 1) & (y == 0)))
        fn, tn = int(np.sum((pred == 0) & (y == 1))), int(np.sum((pred == 0) & (y == 0)))
        out["f1"] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else float("nan")
        out["fpr"] = fp / (fp + tn) if fp + tn else float("nan")  # yanlış alarm oranı
        out["recall"] = tp / (tp + fn) if tp + fn else float("nan")
        conf = np.where(pred == 1, p1, 1 - p1)
    else:
        pred = P.argmax(1)
        out["macro_f1"] = macro_f1(y, pred, P.shape[1])
        conf = P.max(1)
        if qtype == "score":
            out["mae"] = float(np.mean(np.abs(P @ np.arange(P.shape[1]) - y)))
    correct = (pred == y).astype(float)
    onehot = np.eye(P.shape[1])[y]
    out["accuracy"] = float(correct.mean())
    out["brier"] = float(np.mean(np.sum((P - onehot) ** 2, 1)))
    out["ece"] = ece(conf, correct)
    out["confident_error_rate"] = float(np.mean(correct[conf >= 0.9] == 0)) if np.any(conf >= 0.9) else float("nan")
    return out


def headline(m: dict[str, float]) -> float:
    """Tek sayılık özet: noul için F1, choice/score için macro-F1."""
    return m.get("f1", m.get("macro_f1", float("nan")))


def summarize(rows: Iterable[dict[str, Any]], by: tuple[str, ...] = ("question",)) -> dict[str, dict[str, float]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups["/".join(str(r[k]) for k in by)].append(r)
    return {k: question_metrics(v) for k, v in sorted(groups.items())}
