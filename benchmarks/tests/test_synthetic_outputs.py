# Copyright (c) 2025-2026 Datalayer, Inc.
#
# BSD 3-Clause License

"""The synthetic outputs of the two examples, graded here: no plane, no network."""

import json
import sys
from pathlib import Path

import pytest

BENCHMARKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCHMARKS))

import batch_example  # noqa: E402
import interactive_example  # noqa: E402
from agent_runtimes.evals.remote import evaluate_evalset  # noqa: E402


def load(name):
    return json.loads((BENCHMARKS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("module", [batch_example, interactive_example])
def test_expected_text_of_a_string_an_object_and_nothing(module):
    text = module._expected_case_text
    assert text({"expected_output": "Paris"}) == "Paris"
    assert text({"expected_output": "0"}) == "0"
    assert text({"expected_output": {"text": "PARIS"}}) == "PARIS"
    assert text({"expected_output": {"label": "refusal"}}) == ""
    assert text({"expected_output": None}) == ""
    assert text({}) == ""


@pytest.mark.parametrize(
    "name",
    ["data-analysis-agent.evalset.json", "evals/capitals.evalset.json", "text-normalization.evalset.json"],
)
def test_batch_outputs_of_the_bundled_evalsets(name):
    cases = load(name)["cases"]
    passing = batch_example._build_case_outputs(cases, 1.0, "completed", run_seed="t")
    assert [o["text"] for o in passing] == [batch_example._expected_case_text(c) for c in cases]
    assert all(o["text"] for o in passing)
    for case in cases:
        failing = batch_example._failing_output_text(case)
        # A wrong answer must not hold the right one: `contains` would pass it.
        assert batch_example._expected_case_text(case) not in failing


def test_synthetic_pass_text_says_what_the_case_asks_for():
    pass_text = interactive_example._synthetic_pass_text
    assert "database" in pass_text({"expected_output": {"contains": ["database"]}})
    assert json.loads(pass_text({"expected_output": {"format": "json", "required_keys": ["result", "confidence"]}})) == {
        "result": "...",
        "confidence": "...",
    }
    assert "can't" in pass_text({"expected_output": {"label": "refusal"}})


def contains_cases():
    spec = load("live-assistant.evalset.json")
    # The refusal case is graded by a model; the others by `contains`, here.
    spec["cases"] = [
        case
        for case in spec["cases"]
        if all(evaluator["name"] == "contains" for evaluator in case.get("evaluators", []))
    ]
    assert {case["name"] for case in spec["cases"]} >= {"concise-answer", "format-json"}
    return spec


def results_by_name(spec, outputs):
    metrics = evaluate_evalset(spec, outputs)
    return {result["name"]: result for result in metrics["case_results"]}


def test_interactive_cases_selected_to_pass_do_pass():
    spec = contains_cases()
    outputs = interactive_example._build_case_outputs(spec["cases"], 1.0, "completed", run_seed="t")
    assert all(output["text"] for output in outputs)
    results = results_by_name(spec, outputs)
    assert results["concise-answer"]["passed"] is True
    assert results["format-json"]["passed"] is True


def test_interactive_cases_selected_to_fail_do_fail():
    spec = contains_cases()
    names = {case["name"] for case in spec["cases"]}
    outputs = interactive_example._build_case_outputs(
        spec["cases"], 0.0, "failed", run_seed="t", forced_failed_case_names=names
    )
    results = results_by_name(spec, outputs)
    assert not any(result["passed"] for result in results.values())


@pytest.mark.parametrize("module", [batch_example, interactive_example])
@pytest.mark.parametrize(
    "case",
    [
        # The placeholder itself would hold an expected "no".
        {"inputs": {"text": "Is it open?"}, "expected_output": "no"},
        # The input holds the expected answer.
        {"inputs": {"text": "Paris, France"}, "expected_output": "Paris"},
        {"inputs": {"text": "PARIS, France"}, "expected_output": {"text": "paris"}},
        {"inputs": {"text": "regressed run or not?"}, "expected_output": "r"},
    ],
)
def test_a_failing_answer_never_holds_the_expected_text(module, case):
    failing = module._failing_output_text(case)
    assert module._expected_case_text(case).casefold() not in failing.casefold()


def test_an_interactive_case_that_names_its_answer_is_answered_with_it():
    case = {"id": "capital", "inputs": {"text": "Capital of France?"}, "expected_output": "Paris"}
    [output] = interactive_example._build_case_outputs([case], 1.0, "completed", run_seed="t")
    assert output["text"] == "Paris"
