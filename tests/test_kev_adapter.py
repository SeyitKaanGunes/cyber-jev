import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from cyberjev.kev_adapter import DEFAULT_SCORE_LEVELS, to_kev  # noqa: E402
from make_toy_data import make  # noqa: E402


@pytest.fixture
def records():
    rng = random.Random(1)
    return [make(i, rng) for i in range(200)]


def test_labels_and_criteria(records):
    for r in records:
        k = to_kev(r)
        assert "label" not in str(k["state"])
        assert all(v is not None for v in k["state"].values())
        for qid, q in k["questions"].items():
            assert q["label"] == r["answers"][qid]
            assert q["instructions"]  # boş talimat soru ID'siyle doldurulur
            if q["type"] == "score":
                assert len(q["criteria"]) == 5


def test_null_score_criteria_filled(records):
    spml = next(r for r in records if "attack_severity" in r["questions"])
    assert spml["questions"]["attack_severity"]["criteria"] is None
    assert to_kev(spml)["questions"]["attack_severity"]["criteria"] == DEFAULT_SCORE_LEVELS["attack_severity"]


def test_kev_accepts_records(records):
    data = pytest.importorskip("kev.data")
    for r in records:
        rec = data.materialize(to_kev(r))
        for q in rec["questions"]:
            assert 0 <= q["label"] < len(q["options"])
