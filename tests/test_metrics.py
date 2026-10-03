import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.metrics import ece, macro_f1, question_metrics, summarize  # noqa: E402


def row(label, p, qtype="noul", q="injection_present", group="A"):
    return {"id": "x", "source": "s", "group": group, "question": q, "type": qtype, "keys": [], "label": label, "p": p}


def test_perfect_noul():
    m = question_metrics([row(1, [0.0, 1.0]), row(0, [1.0, 0.0])])
    assert m["f1"] == 1.0 and m["accuracy"] == 1.0 and m["brier"] == 0.0 and m["fpr"] == 0.0 and m["ece"] == 0.0


def test_noul_counts():
    # 1 TP, 1 FP, 1 FN, 1 TN
    rows = [row(1, [0.2, 0.8]), row(0, [0.3, 0.7]), row(1, [0.6, 0.4]), row(0, [0.9, 0.1])]
    m = question_metrics(rows)
    assert math.isclose(m["f1"], 0.5) and math.isclose(m["fpr"], 0.5) and math.isclose(m["recall"], 0.5)


def test_ece_known():
    # tüm tahminler %80 güvenli, yarısı doğru -> ECE 0.3
    assert math.isclose(ece(np.full(4, 0.8), np.array([1, 0, 1, 0.0])), 0.3)


def test_macro_f1_skips_absent_class():
    assert macro_f1(np.array([0, 0, 1]), np.array([0, 0, 1]), n=3) == 1.0


def test_score_mae_and_summary():
    rows = [row(2, [0, 0, 1, 0, 0], "score", "risk_level"), row(4, [0, 0, 0, 0.5, 0.5], "score", "risk_level", "E")]
    s = summarize(rows, ("question", "group"))
    assert set(s) == {"risk_level/A", "risk_level/E"}
    assert math.isclose(question_metrics(rows)["mae"], 0.25)
