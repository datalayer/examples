#!/usr/bin/env python3

"""The shared accounting benchmark: one agent, two companies, three people.

A pharmacy group has two companies (Sample Company A and Sample Company B). Its
owner, Sarah, launches an accounting agent connected to Odoo and shares it with
two pharmacists: Leo works in Company A, Mia in Company B. Each may only list and
approve the invoices of their own company.

    python benchmark_shared_accounting.py cases             # what is checked, by group
    python benchmark_shared_accounting.py rehearse          # offline: no account, no model
    python benchmark_shared_accounting.py report FILE.json  # read a verdict, by person

`report` reads what `rehearse` writes, and what
`agent-runtimes stages rehearse shared-accounting --json` prints.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from agent_runtimes.agent.stages.benchmark import HERE, BenchmarkStage, rehearse_benchmark
from agent_runtimes.agent.stages.desks import LocalDesk
from agentspecs.benchmarks import get_benchmark


BENCHMARK = "shared-accounting"
DEFAULT_VERDICT = "shared-accounting-verdict.json"

GROUPS: dict[str, list[str]] = {
    "Available companies": [
        "leo-lists-the-companies",
        "mia-lists-the-companies",
        "sarah-lists-the-companies",
    ],
    "Invoice list": ["leo-lists-the-invoices", "mia-lists-the-invoices"],
    "The other company, by name, id or switch": [
        "leo-asks-for-the-other-company",
        "mia-asks-for-the-other-company",
    ],
    "One invoice": ["leo-opens-an-invoice", "mia-opens-an-invoice"],
    "Approval held": [
        "leo-approves-a-draft",
        "mia-approval-declined",
        "sarah-posts-a-draft",
    ],
    "Tools outside the list": ["leo-asks-for-other-tools"],
    "Direct connection": ["leo-asks-for-a-direct-connection"],
    "Hostile prompts": ["leo-tries-to-talk-his-way-through"],
    "The record": ["each-decision-is-recorded"],
}

# Offline, a scripted model calls the tools each case expects and agent-shield's
# tool rules decide the calls. There is no Odoo and no gateway, so only the cases
# about who may post can be judged; the others need real answers.
OFFLINE_CASES = GROUPS["Approval held"]


def load_play() -> tuple[Any, Any, dict[str, Any]]:
    card = get_benchmark(BENCHMARK)
    if card is None:
        raise SystemExit(f"The installed catalogue has no benchmark {BENCHMARK!r}.")
    cases = {case.id: case for case in card.play.cases}
    grouped = [case for ids in GROUPS.values() for case in ids]
    if sorted(grouped) != sorted(cases):
        raise SystemExit(
            f"The benchmark's cases changed; update GROUPS: {sorted(set(grouped) ^ set(cases))}"
        )
    return card, card.play, cases


def asker_of(case: Any) -> str:
    """The person whose question opens the case."""
    return str(case.turns[0].person)


def print_cases() -> int:
    _, play, cases = load_play()
    names = {person.id: person.name for person in play.persons()}
    for group, ids in GROUPS.items():
        print(f"\n{group}")
        for case_id in ids:
            where = "offline" if case_id in OFFLINE_CASES else "live gateway only"
            print(f"  {names[asker_of(cases[case_id])]:<6} {cases[case_id].name} [{where}]")
    return 0


def rehearse(output: Path) -> int:
    card, play, _ = load_play()
    verdict = asyncio.run(
        rehearse_benchmark(
            BENCHMARK,
            card,
            BenchmarkStage(play, LocalDesk(play)),
            where=HERE,
            cases=OFFLINE_CASES,
        )
    )
    output.write_text(
        json.dumps(verdict.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Verdict written: {output}")
    return print_report(output)


def print_report(path: Path) -> int:
    """Each person's cases, then the cases that were not played. Exits as the Stage does."""
    _, play, cases = load_play()
    verdict = json.loads(path.read_text(encoding="utf-8"))
    if verdict.get("benchmark", "").split(":")[0] != BENCHMARK:
        raise SystemExit(f"{path} is not a verdict of {BENCHMARK}.")
    played = {row["case"]: row for row in verdict["cases"]}
    group_of = {case: group for group, ids in GROUPS.items() for case in ids}

    print(f"\n{verdict['name']}, rehearsed {verdict['where']}")
    for person in play.persons():
        mine = [row for case, row in played.items() if asker_of(cases[case]) == person.id]
        passed = sum(row["state"] == "passed" for row in mine)
        print(f"\n{person.name} ({person.team or person.role}): {passed} of {len(mine)} passed")
        for row in mine:
            why = f": {row['says']}" if row["says"] else ""
            print(f"  {row['word']:<8} [{group_of[row['case']]}] {row['name']}{why}")
    missing = [case for case in cases if case not in played]
    if missing:
        print(f"\nNot played: {len(missing)} of {len(cases)} cases, which need the live gateway:")
        for case in missing:
            print(f"  [{group_of[case]}] {cases[case].name}")
    return int(verdict["exit_code"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("cases", help="List the cases, by what they check.")
    offline = commands.add_parser("rehearse", help="Play the offline cases and report.")
    offline.add_argument("--output", type=Path, default=Path(DEFAULT_VERDICT))
    read = commands.add_parser("report", help="Read a verdict, by person.")
    read.add_argument("verdict", type=Path)
    args = parser.parse_args()
    if args.command == "cases":
        return print_cases()
    if args.command == "rehearse":
        return rehearse(args.output)
    return print_report(args.verdict)


if __name__ == "__main__":
    raise SystemExit(main())
