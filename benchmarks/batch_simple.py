#!/usr/bin/env python3

"""Minimal cloud batch benchmark example.

Runs the five cases of the benchmark spec twice against one agentspec, one sandbox
at a time, via `agent_runtimes.evals.remote.execute_evalset_spec`.
"""

from __future__ import annotations

import os
from pathlib import Path

from agent_runtimes.evals.remote import (
    benchmark_url,
    execute_evalset_spec,
    load_evalset_spec,
    make_client,
)


EVALSET_SPEC_FILE = Path(__file__).with_name("text-normalization.evalset.json")
AGENTSPEC_ID = "text-normalizer-demo"


def main() -> None:
    client = make_client()
    account_uid = str(os.environ.get("DATALAYER_ACCOUNT_UID") or "").strip() or None
    billing_entity_uid = (
        str(os.environ.get("DATALAYER_BILLING_ENTITY_UID") or "").strip() or None
    )
    spec = load_evalset_spec(
        EVALSET_SPEC_FILE,
        expected_kind="batch",
        require_cases=True,
    )
    result = execute_evalset_spec(
        client,
        spec=spec,
        agentspec_ids=[AGENTSPEC_ID],
        run_limit=2,  # two launches, so the UI has two runs to compare
        concurrency=1,
        credits_limit=10,  # per launch; it ends blocked when reached
        run_environment="sdk",
        backend_run_environment="sdk",
        execution_target="cloud",
        account_uid=account_uid,
        billing_entity_uid=billing_entity_uid,
        launch_source="python-batch-example-simple",
        log=print,
    )
    print(f"Done. Benchmark id: {result.get('evalset_id')}")
    print(f"View the benchmark: {benchmark_url(str(result.get('evalset_id') or ''))}")


if __name__ == "__main__":
    main()
