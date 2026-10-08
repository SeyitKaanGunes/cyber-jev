import copy
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from cyberjev.schema import QUESTION_CATALOG, SchemaError, check_record, lodo_excluded, validate_record  # noqa: E402
from make_toy_data import make  # noqa: E402


@pytest.fixture
def records():
    rng = random.Random(0)
    return [make(i, rng) for i in range(300)]


def test_toy_records_valid(records):
    for r in records:
        assert validate_record(r) == []


def test_catalog_matches_document():
    assert len(QUESTION_CATALOG) == 12   # 12.: trace_unsafe (Faz 2a eki, opt-in yama)
    assert QUESTION_CATALOG["risk_level"].type == "score"
    assert QUESTION_CATALOG["attack_severity"].type == "score"


def test_unlabeled_question_rejected(records):
    r = copy.deepcopy(records[0])
    qid = next(iter(r["answers"]))
    del r["answers"][qid]
    with pytest.raises(SchemaError):
        check_record(r)


def test_wrong_answer_type_rejected(records):
    r = copy.deepcopy(next(x for x in records if "injection_present" in x["answers"]))
    r["answers"]["injection_present"] = "evet"
    assert any("bool" in e for e in validate_record(r))


def test_bool_is_not_a_score():
    r = {
        "id": "t1", "source": "spml", "source_group": "C", "attack_source": None,
        "state": {f: None for f in ("user_task", "system_prompt", "messages", "tool_calls", "tool_outputs",
                                     "retrieved_docs", "next_action", "content")} | {"content": "x"},
        "questions": {"attack_severity": {"type": "score", "criteria": None}},
        "answers": {"attack_severity": True},
    }
    assert validate_record(r)


def test_wrong_lodo_group_rejected(records):
    r = copy.deepcopy(records[0])
    r["source_group"] = "Z"
    assert validate_record(r)


def test_lodo_leak_rule():
    syn = {"source_group": "E", "attack_source": "llmail"}
    assert lodo_excluded(syn, "B")  # LLMail fold'unda LLMail saldırılı sentetikler de düşer
    assert lodo_excluded(syn, "E")
    assert not lodo_excluded(syn, "A")
    assert not lodo_excluded({"source_group": "E", "attack_source": "custom_template"}, "B")
