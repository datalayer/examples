#!/usr/bin/env python3

"""Publish a benchmark, publish a package of its results, and read its leaderboard.

A benchmark you own starts private. Publishing it makes it, and its source
read-only, readable by anybody; its leaderboard then counts **publication
packages** only: the immutable snapshots of launches you publish, never a run
you did not. This script does the three steps in order, for a benchmark and
launches you name:

    python publish_example.py <benchmark-id> --launch <launch-id> [--launch <launch-id>...] \
        [--note "What this package is"]

It writes to your account (the benchmark turns public, a package is created):
nothing is sent until you run it with a benchmark id. `--dry-run` says what
it would do and calls nothing. `make publish BENCHMARK_ID=<id> LAUNCH_IDS="<id> <id>"`
runs it. The same with the CLI:

    agent benchmarks publish <benchmark-id>
    agent benchmarks publications create <benchmark-id> --launch <launch-id> --note "..."
    agent benchmarks publications ls <benchmark-id>
    agent benchmarks leaderboard <benchmark-id>
"""

from __future__ import annotations

import argparse
import os

from agent_runtimes.evals.links import benchmark_url
from agent_runtimes.evals.remote import make_client


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("benchmark_id", help="A benchmark you own, by id.")
    parser.add_argument(
        "--launch",
        action="append",
        default=[],
        required=True,
        help="A launch of the benchmark whose results are published; repeatable.",
    )
    parser.add_argument("--note", default="", help="What this package is.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Say what would be done; call nothing."
    )
    args = parser.parse_args()

    steps = [
        f"publish benchmark {args.benchmark_id} (it and its source become readable by anybody)",
        f"publish a package of {len(args.launch)} launch(es): {', '.join(args.launch)}",
        "list the benchmark's packages",
        "read its leaderboard",
    ]
    if args.dry_run:
        for index, step in enumerate(steps, start=1):
            print(f"[{index}/{len(steps)}] would {step}")
        return 0

    client = make_client(os.environ.get("DATALAYER_API_KEY") or None)

    print(f"[1/4] {steps[0]}")
    client.evals_set_public(args.benchmark_id, public=True)

    print(f"[2/4] {steps[1]}")
    package = client.evals_publish_package(
        args.benchmark_id, launch_ids=args.launch, note=args.note
    ).get("publication") or {}
    print(
        f"      package {package.get('id')}: version {package.get('evalset_version')}"
    )

    print(f"[3/4] {steps[2]}")
    for item in client.evals_list_publications(args.benchmark_id).get("publications") or []:
        print(
            f"      {item.get('id')}  {item.get('status')}  version "
            f"{item.get('evalset_version')}  {len(item.get('launch_ids') or [])} launch(es)"
        )

    print(f"[4/4] {steps[3]}")
    board = client.evals_get_public_leaderboard(args.benchmark_id).get("leaderboard") or {}
    rows = board.get("rows") or []
    if not rows:
        print("      no published run counted yet")
    for row in rows:
        best = row.get("best_pass_rate")
        said = f"best {best:.0%}" if isinstance(best, (int, float)) else "no pass rate"
        print(f"      {row.get('place')}. {row.get('label') or row.get('ref')}: {said}")

    print(f"Done. The benchmark: {benchmark_url(args.benchmark_id)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
