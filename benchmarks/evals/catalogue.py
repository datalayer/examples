#!/usr/bin/env python3

"""The evals of the catalogue, and a benchmark graded with them on this machine.

An *eval* is one comparison of the catalogue (``contains``, ``equals``,
``llm-judge``…); a *benchmark* is a suite of cases that names the evals it is
graded with. This script needs no account and calls no service:

    python catalogue.py ls                  # every eval, and whether it runs
    python catalogue.py show contains       # one eval
    python catalogue.py evaluate            # grade outputs.json against capitals.evalset.json

The same with the CLI: ``agent benchmarks evals ls``,
``agent benchmarks evals show contains`` and
``agent benchmarks evals evaluate capitals.evalset.json --outputs outputs.json``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent_runtimes.evals.remote import evaluate_evalset, load_evalset_spec
from agent_runtimes.specs.evals import list_eval_specs


HERE = Path(__file__).parent


def list_evals() -> None:
    """Print every eval of the catalogue: its id, its category, whether the runner executes it."""
    for spec in list_eval_specs():
        runs = "runs" if spec.executable else "listed, not executed"
        print(f"{spec.id:<28} {spec.category:<18} {runs}")


def show_eval(eval_id: str) -> None:
    """Print one eval of the catalogue as JSON."""
    for spec in list_eval_specs():
        if spec.id == eval_id:
            print(json.dumps(spec.model_dump(), indent=2))
            return
    raise SystemExit(f"No eval {eval_id!r} in the catalogue: `python catalogue.py ls` lists them.")


def evaluate(spec_file: Path, outputs_file: Path) -> int:
    """Grade the outputs against the benchmark spec; 0 when every case passed, 1 otherwise.

    An eval the runner cannot execute is an error that names it, before
    anything is graded: a case is never passed by an eval that did not run.
    """
    spec = load_evalset_spec(spec_file, require_cases=True)
    payload = json.loads(outputs_file.read_text(encoding="utf-8"))
    outputs = payload["outputs"] if isinstance(payload, dict) else payload
    metrics = evaluate_evalset(spec, outputs)
    for case in metrics["case_results"]:
        verdict = "pass" if case["passed"] else "FAIL"
        print(f"{verdict}  {case['name']:<10} {case['explanation']}")
    for result in metrics["evaluator_results"]:
        print(f"{result['scope']:<8} {result['name']}: {result['summary']}")
    print(f"Pass rate: {metrics['pass_rate']:.0%} ({metrics['passed']} of {metrics['total_cases']})")
    return 0 if metrics["failed"] == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ls", help="List the evals of the catalogue.")
    show = commands.add_parser("show", help="Show one eval.")
    show.add_argument("eval_id")
    graded = commands.add_parser("evaluate", help="Grade outputs against a benchmark spec.")
    graded.add_argument("spec", nargs="?", type=Path, default=HERE / "capitals.evalset.json")
    graded.add_argument("--outputs", type=Path, default=HERE / "outputs.json")
    args = parser.parse_args()
    if args.command == "ls":
        list_evals()
        return 0
    if args.command == "show":
        show_eval(args.eval_id)
        return 0
    return evaluate(args.spec, args.outputs)


if __name__ == "__main__":
    raise SystemExit(main())
