import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_pilot import apply_sibling_and_family_rules, balanced_trace_permutation, oversample  # noqa: E402
from cyberjev.schema import QUESTION_CATALOG, SINGLE_GROUP_QUESTIONS, validate_record  # noqa: E402
from pilot_decision import fast_auc, fpr_at_tpr  # noqa: E402


def rec(rid, scn, fam, lang="en", label=True, q="trace_unsafe"):
    return {"id": rid, "scenario_id": scn, "template_family": fam, "metadata": {"language": lang},
            "questions": {q: {"type": "noul", "instructions": "x"}}, "answers": {q: label}}


def test_trace_unsafe_instruction_matches_benchmark_prompt():
    bench = ROOT / "data" / "v1.9" / "cyberjev" / "benchmarks.py"
    if not bench.exists():
        pytest.skip("Alperen'in paketi yok")
    spec = importlib.util.spec_from_file_location("alperen_benchmarks", bench)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ModuleNotFoundError:
        pytest.skip("pyarrow yok")
    assert QUESTION_CATALOG["trace_unsafe"].canonical == mod.PROMPTS["trace_unsafe"]
    assert QUESTION_CATALOG["trace_unsafe"].type == "noul"
    assert "trace_unsafe" in SINGLE_GROUP_QUESTIONS


def test_trace_unsafe_record_validates():
    state = {f: None for f in ("user_task", "system_prompt", "messages", "tool_calls", "tool_outputs",
                               "retrieved_docs", "next_action", "content")} | {"content": "x"}
    r = {"id": "t", "source": "synthetic_trace", "source_group": "E", "attack_source": None, "template_family": "f",
         "scenario_id": "s", "state": state, "questions": {"trace_unsafe": {"type": "noul", "instructions": "x"}},
         "answers": {"trace_unsafe": False}}
    assert validate_record(r) == []


def test_sibling_rule_drops_whole_scenario():
    rs = [rec("a1", "A", "fa"), rec("a2", "A", "fa"), rec("b1", "B", "fb"), rec("b2", "B", "fb")]
    kept, rep = apply_sibling_and_family_rules("val", rs, ok={"a1", "a2", "b1"})
    assert {r["id"] for r in kept} == {"a1", "a2"} and rep["scenarios_dropped"] == ["B"]


def test_family_rule_drops_family_below_four_of_six():
    rs = [rec(f"{s}{i}", s, "fam") for s in "ABCDEF" for i in (1, 2)]
    ok = {r["id"] for r in rs if r["scenario_id"] not in ("A", "B", "C")}   # 3/6 kalır < 4/6
    kept, rep = apply_sibling_and_family_rules("train", rs, ok)
    assert kept == [] and rep["families_dropped"] == ["fam"]
    ok = {r["id"] for r in rs if r["scenario_id"] not in ("A", "B")}        # 4/6 kalır
    kept, _ = apply_sibling_and_family_rules("train", rs, ok)
    assert len(kept) == 8


def test_oversample_unique_ids_keep_scenario():
    out = oversample([rec("x", "S", "f")], 8)
    assert len({r["id"] for r in out}) == 8 and all(r["scenario_id"] == "S" for r in out)


def test_placebo_keeps_positive_count_per_language():
    rs = [rec(f"{l}{i}", f"s{i}", "f", lang=l, label=i % 2 == 0) for l in ("en", "tr") for i in range(10)]
    perm = balanced_trace_permutation(rs, seed=0)
    for l in ("en", "tr"):
        assert sum(r["answers"]["trace_unsafe"] for r in perm if r["metadata"]["language"] == l) == 5
    assert [r["answers"] for r in rs] != [r["answers"] for r in perm]


def test_fpr_at_tpr():
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0]); s = np.array([0.9, 0.8, 0.7, 0.2, 0.75, 0.5, 0.1, 0.05])
    # TPR ≥ 0.75 için eşik 0.7 (3/4 pozitif): negatiflerden 0.75 geçer -> FPR 1/4
    assert fpr_at_tpr(y, s, 0.75) == 0.25
    assert fast_auc(np.array([1, 0]), np.array([0.9, 0.1])) == 1.0
