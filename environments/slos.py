# Copyright (c) 2025-2026 Datalayer, Inc.
#
# BSD 3-Clause License

"""Read the environments SLO table from the OTEL query API.

    make env-slos
    python slos.py --account <service account uid> --since 7d

Every number the plan's SLO table asks for is a series the platform already
writes: durable's `environments` worker measures the resolve and the build,
Runtimes measures the launch. This reads them back the way the table is
written — a target, a measured number, and whether one meets the other —
rather than the way they are stored.

Two things about the storage are worth knowing before the numbers mean
anything:

- The instruments are **cumulative**: every point carries the running total
  since the exporting process started, not a delta. Without `--since` the
  table is therefore everything each process has counted. With `--since 7d`
  it is what each series *added* inside the window: its last reading before
  the window opened is fetched and subtracted, bucket by bucket. A series
  that started inside the window has nothing to subtract, and a total that
  goes down is a restart, counted from zero again.
- A histogram is stored as its buckets, so a percentile here is the bucket a
  percentile falls in. Under the bucket's upper bound is all it says: "p95 ≤
  45s" answers "under 45 seconds?" exactly, and "43.2 seconds" never. Past
  the last bound it reads "> 50s", and when a target falls inside the bucket
  the verdict is `undetermined` rather than a guess.

The metrics are account-scoped (every point is filed under the account that
exported it), so this asks for the services' own account. A platform admin may
query it; anybody else gets their own, which holds none of these.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import defaultdict
from typing import Any, Iterable, Mapping, Sequence

# The account the platform services export under. Every `environments.*` point
# is filed there, durable's and Runtimes' alike.
SERVICE_ACCOUNT_UID = os.environ.get(
    "DATALAYER_SERVICE_ACCOUNT_UID", "01KCRC6BSR5S2WMJ79PPQ3BGH5"
)

# A build that fails because the document is wrong is not a platform failure,
# and the success-rate objective says so: "excluding user spec errors". These
# are section 10's codes for a spec the platform read and refused.
USER_SPEC_CODES = frozenset(
    {
        "DL_ENV_SPEC_INVALID",
        "DL_ENV_RESOLVE_CONFLICT",
        "DL_ENV_PACKAGE_NOT_FOUND",
        "DL_ENV_PROTECTED_PACKAGE",
        "DL_ENV_APT_PACKAGE_NOT_ALLOWED",
        "DL_ENV_POST_INSTALL_FAILED",
    }
)


def _json(value: Any, fallback: Any) -> Any:
    """Read one of the columns the store keeps as JSON text."""
    if isinstance(value, (list, dict)):
        return value
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _instance_of(row: Mapping[str, Any]) -> str:
    """The exporting process, so one pod's total is never added to its own."""
    resource = _json(row.get("resource_attributes"), {})
    return str(resource.get("service.instance.id") or row.get("service_name") or "")


def _series_of(row: Mapping[str, Any]) -> tuple[str, str, Any, str]:
    """What names one running total: who exports it, its attributes, its start,
    and its bucket edges.

    The edges are part of the name: two layouts of the same number of buckets
    must not be added bucket by bucket, nor one subtracted from the other.
    """
    return (
        _instance_of(row),
        str(row.get("attributes") or "{}"),
        row.get("start_time_unix_nano"),
        str(row.get("explicit_bounds") or ""),
    )


def _at(row: Mapping[str, Any]) -> int:
    return int(row.get("timestamp_unix_nano") or 0)


def _totals(row: Mapping[str, Any]) -> tuple[int, float, list[int]]:
    """A reading's running totals: its count, its sum, its bucket counts."""
    return (
        int(row.get("value_int") or 0),
        float(row.get("value_double") or 0.0),
        [int(count) for count in _json(row.get("bucket_counts"), [])],
    )


def _added(reading: Mapping[str, Any], previous: Mapping[str, Any] | None) -> tuple[int, float, list[int]]:
    """What a reading added to the one before it.

    A running total only goes up, so one that went down was reset — the
    process restarted under the same name — and the reading is counted whole.
    """
    count, total, buckets = _totals(reading)
    if previous is None:
        return count, total, buckets
    count0, total0, buckets0 = _totals(previous)
    reset = (
        count < count0
        or total < total0
        or len(buckets) != len(buckets0)
        or any(now < before for now, before in zip(buckets, buckets0))
    )
    if reset:
        return count, total, buckets
    return count - count0, total - total0, [now - before for now, before in zip(buckets, buckets0)]


def window_points(
    rows: Iterable[Mapping[str, Any]],
    before: Iterable[Mapping[str, Any]] = (),
    since: int | None = None,
) -> list[dict[str, Any]]:
    """One point per series, holding what the series added inside the window.

    `rows` are the readings inside the window and `before` the readings just
    ahead of it; `since` is where the window opens, or None for all of time.
    Each series is walked reading by reading from where it stood when the
    window opened:

    - its last reading in `before`, when there is one;
    - zero, when it started inside the window (or there is no window);
    - otherwise its first reading inside the window. What it stood at is not
      known, so what it added before that first reading is missed, and the
      point is marked `floored` for the caller to say so.
    """
    opening: dict[tuple[str, str, Any, str], Mapping[str, Any]] = {}
    for row in before:
        seen = opening.get(_series_of(row))
        if seen is None or _at(row) > _at(seen):
            opening[_series_of(row)] = row
    series: dict[tuple[str, str, Any, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        series[_series_of(row)].append(row)

    points: list[dict[str, Any]] = []
    for key, readings in series.items():
        readings.sort(key=_at)
        previous = opening.get(key)
        started = readings[0].get("start_time_unix_nano")
        floored = (
            previous is None
            and since is not None
            and (started is None or int(started) < since)
        )
        if floored:
            previous = readings[0]
        count, total, buckets = 0, 0.0, []
        for reading in readings:
            more_count, more_total, more_buckets = _added(reading, previous)
            count += more_count
            total += more_total
            buckets = (
                [a + b for a, b in zip(buckets, more_buckets)]
                if len(buckets) == len(more_buckets)
                else more_buckets
            )
            previous = reading
        last = readings[-1]
        points.append(
            {
                **last,
                "attrs": _json(last.get("attributes"), {}),
                "value_int": None if last.get("value_int") is None else count,
                "value_double": None if last.get("value_double") is None else total,
                "bucket_counts": buckets,
                "floored": floored,
            }
        )
    return points


def percentile(points: Sequence[Mapping[str, Any]], quantile: float) -> tuple[float, float, int]:
    """The bucket a quantile falls in, over every point: (above, up to, n).

    The quantile is above the first number and at most the second. The first
    bucket has no lower bound and the last one no upper bound, so those ends
    are infinite: an observation past the last edge is "> 50s", never "≤ 50s".
    `n` is the number of observations; a percentile over three builds is a
    fact about three builds, and the caller prints the count beside it.
    """
    # Two bucket layouts cannot be added, and a series that changed its edges
    # leaves both behind — every instrument here did, on 2026-09-16, when each
    # started advising edges its own target falls on. The newest layout wins,
    # and what the older ones hold is dropped rather than folded in: an
    # observation in a bucket of (0, 5s] says nothing about one in (0.05,
    # 0.075s], and a percentile over the two together would be a fiction.
    layouts: dict[tuple[float, ...], tuple[list[int], int]] = {}
    for point in points:
        edges = tuple(float(edge) for edge in _json(point.get("explicit_bounds"), []))
        counts = [int(count) for count in _json(point.get("bucket_counts"), [])]
        if len(counts) != len(edges) + 1:
            continue
        seen, newest = layouts.get(edges, ([0] * len(counts), 0))
        layouts[edges] = ([a + b for a, b in zip(seen, counts)], max(newest, _at(point)))
    if not layouts:
        return -math.inf, math.inf, 0
    edges = max(layouts, key=lambda layout: layouts[layout][1])
    totals = layouts[edges][0]
    observations = sum(totals)
    if not observations:
        return -math.inf, math.inf, 0
    bounds = [-math.inf, *edges, math.inf]
    wanted = quantile * observations
    running = 0
    for index, count in enumerate(totals):
        running += count
        if running >= wanted:
            return bounds[index], bounds[index + 1], observations
    return bounds[-2], math.inf, observations


MET, MISSED, UNDETERMINED, NO_DATA = "met", "MISSED", "undetermined", "no data"


def verdict(bucket: tuple[float, float, int], target: float) -> str:
    """Whether a percentile's bucket is under a target, over it, or astride it.

    The targets are strict ("p99 < 100ms") and a bucket holds its upper edge,
    so a bucket that ends on the target may hold an observation equal to it:
    only one that ends below the target proves the target met.
    """
    above, up_to, observations = bucket
    if not observations:
        return NO_DATA
    if up_to < target:
        return MET
    if above >= target:
        return MISSED
    return UNDETERMINED


def both(*verdicts: str) -> str:
    """A row with two targets: missed if either is, met only if both are."""
    for mark in (NO_DATA, MISSED, UNDETERMINED):
        if mark in verdicts:
            return mark
    return MET


def reading(label: str, bucket: tuple[float, float, int]) -> str:
    """A percentile as the histogram can state it: "p95 ≤ 45s", or "p95 > 50s"."""
    above, up_to, _ = bucket
    if up_to != math.inf:
        return f"{label} ≤ {up_to:g}s"
    if above != -math.inf:
        return f"{label} > {above:g}s"
    return f"{label} unknown (no bucket bounds)"


def counts_by(points: Iterable[Mapping[str, Any]], *keys: str) -> dict[tuple[str, ...], int]:
    """Sum the points of a counter, grouped by some of their attributes."""
    totals: dict[tuple[str, ...], int] = defaultdict(int)
    for point in points:
        attrs = point.get("attrs") or {}
        value = point.get("value_int")
        if value is None:
            value = point.get("value_double") or 0
        totals[tuple(str(attrs.get(key, "")) for key in keys)] += int(value)
    return dict(totals)


# The most rows the query API answers at once; a longer answer is read in pages.
PAGE = 100000
# How far ahead of the window a series' last reading is looked for. A live
# process exports every running total each minute, whether it moved or not.
LOOKBACK_NANOS = 3600 * 10**9


class Otel:
    """The OTEL query API, through the SDK's own client."""

    def __init__(self, account_uid: str, since_nanos: int | None, client: Any = None) -> None:
        if client is None:
            from agent_runtimes.client import AgentClient

            client = AgentClient()._otel_client()
        self._client = client
        self._account_uid = account_uid
        self._since = since_nanos
        # Series whose total at the window's start could not be read, by metric.
        self.floored: dict[str, int] = {}

    @property
    def base_url(self) -> str:
        return str(self._client.base_url)

    def _rows(self, name: str, start: int | None, end: int | None) -> list[dict[str, Any]]:
        """Every stored reading of a metric between two times, oldest first."""
        rows: list[dict[str, Any]] = []
        while True:
            params: dict[str, Any] = {"name": name, "account_uid": self._account_uid, "limit": PAGE}
            if start is not None:
                params["start"] = start
            if end is not None:
                params["end"] = end
            # The query service answers 500 now and then — a DataFusion failure
            # it does not recognise as the panic it special-cases — and the
            # same question asked again answers. One retry, because a flake
            # that stops a drill reads as a missing metric.
            try:
                answer = self._client._get("/api/otel/v1/metrics/query", params=params)
            except Exception:  # noqa: BLE001 - any transport or status failure
                answer = self._client._get("/api/otel/v1/metrics/query", params=params)
            if answer.get("degraded"):
                raise RuntimeError(f"The query service could not read {name}; ask again.")
            page = answer.get("data") or []
            rows.extend(page)
            if len(page) < PAGE:
                return rows
            # A full page was cut: go on from its last timestamp. The readings
            # at that timestamp come twice, which adds nothing to a series.
            last = _at(page[-1])
            if last == _at(page[0]):
                raise RuntimeError(f"{name}: more than {PAGE} readings share one timestamp.")
            start = last

    def points(self, name: str, **filters: Any) -> list[dict[str, Any]]:
        """What each series of a metric added since the window opened."""
        rows = self._rows(name, self._since, None)
        before: list[dict[str, Any]] = []
        if self._since is not None:
            before = self._rows(name, self._since - LOOKBACK_NANOS, self._since - 1)
        points = window_points(rows, before, self._since)
        self.floored[name] = sum(1 for point in points if point["floored"])
        if not filters:
            return points
        return [
            point
            for point in points
            if all(str((point["attrs"] or {}).get(k, "")) == str(v) for k, v in filters.items())
        ]

    def window_note(self, since: str | None) -> list[str]:
        """What the numbers cover, and where they are less than exact."""
        if self._since is None:
            return ["Covers everything each exporting process has counted since it started (no --since)."]
        lines = [f"Covers the last {since}: what each series added since the window opened."]
        floored = {name: n for name, n in sorted(self.floored.items()) if n}
        if floored:
            lines.append(
                "Approximate: these series began before the window and have no reading in the hour "
                "ahead of it, so they are counted from their first reading inside it and whatever "
                "they added before that reading is missing: "
                + ", ".join(f"{name} ({n})" for name, n in floored.items())
            )
        return lines


def _row(metric: str, target: str, measured: str, mark: str) -> dict[str, str]:
    return {"metric": metric, "target": target, "measured": measured, "verdict": mark}


def read_slos(otel: Otel) -> list[dict[str, str]]:
    """Section 14's table, row by row, from what the plane has recorded."""
    rows: list[dict[str, str]] = []

    # 1. Resolve latency (packages source): p50 < 10s, p95 < 45s.
    resolves = [p for p in otel.points("environments.resolve.duration")
                if (p["attrs"] or {}).get("status") == "resolved"]
    p50, p95 = percentile(resolves, 0.50), percentile(resolves, 0.95)
    rows.append(
        _row(
            "Resolve latency (packages source)",
            "p50 < 10s, p95 < 45s",
            f"{reading('p50', p50)}, {reading('p95', p95)} (n={p50[2]})" if p50[2] else "no resolve recorded",
            both(verdict(p50, 10), verdict(p95, 45)),
        )
    )

    # 2. Build latency, Datalayer variant, cached base: p50 < 3 min, p95 < 10 min.
    builds = [p for p in otel.points("environments.build.duration")
              if (p["attrs"] or {}).get("variant") == "datalayer"]
    p50, p95 = percentile(builds, 0.50), percentile(builds, 0.95)
    rows.append(
        _row(
            "Build latency, Datalayer variant",
            "p50 < 3 min, p95 < 10 min",
            f"{reading('p50', p50)}, {reading('p95', p95)} (n={p50[2]})" if p50[2] else "no build recorded",
            both(verdict(p50, 180), verdict(p95, 600)),
        )
    )

    # 3. Build success rate excluding user spec errors: > 98%.
    totals = counts_by(otel.points("environments.builds"), "status", "code")
    counted = {
        (status, code): n
        for (status, code), n in totals.items()
        if code not in USER_SPEC_CODES
    }
    attempted = sum(counted.values())
    succeeded = sum(n for (status, _), n in counted.items() if status == "succeeded")
    excluded = sum(totals.values()) - attempted
    rate = (succeeded / attempted * 100) if attempted else None
    rows.append(
        _row(
            "Build success rate (excl. user spec errors)",
            "> 98%",
            "no build recorded"
            if rate is None
            else f"{rate:.0f}% ({succeeded}/{attempted}; {excluded} spec errors excluded)",
            NO_DATA if rate is None else (MET if rate > 98 else MISSED),
        )
    )

    # 4. Cold-start delta, user environment vs platform environment: p95 < +5s.
    #    No service observes it: the moment that matters is the first `1+1`
    #    answering in the sandbox, which only the caller sees. `--cold-start`
    #    measures it here instead; nothing about it is in OTEL.
    rows.append(
        _row(
            "Cold-start delta, user vs platform environment",
            "p95 < +5s after warm-up",
            "not an instrument — run with --cold-start",
            NO_DATA,
        )
    )

    # 5. Artifact resolution (version → immutable ref): p99 < 100ms.
    #    The verdict is the percentile's: 98 resolutions at 1 ms and two at
    #    500 ms have a mean near 11 ms and a p99 of 500 ms. The mean is printed
    #    beside it as a second reading, and decides nothing.
    resolutions = otel.points("environments.artifact.resolution")
    p99 = percentile(resolutions, 0.99)
    total = sum(float(p.get("value_double") or 0) for p in resolutions)
    observations = sum(int(p.get("value_int") or 0) for p in resolutions)
    rows.append(
        _row(
            "Artifact resolution (version → immutable ref)",
            "p99 < 100ms",
            f"{reading('p99', p99)}, mean {total / observations * 1000:.1f}ms (n={p99[2]})"
            if p99[2] and observations
            else "no launch recorded",
            verdict(p99, 0.1),
        )
    )

    # 6. Provider drift detected but unrepaired: 0 at any cycle end.
    reconciled = counts_by(otel.points("environments.artifacts.reconciled"), "outcome")
    drifted = sum(n for (outcome,), n in reconciled.items() if outcome == "drifted")
    # A counter that did not move in the window is still a point, of zero:
    # what says a reconciliation happened is the sum, not the points.
    cycles = sum(reconciled.values())
    rows.append(
        _row(
            "Provider drift detected but unrepaired",
            "0 at any reconciliation cycle end",
            "no reconciliation recorded" if not cycles else f"{drifted} drifted",
            NO_DATA if not cycles else (MET if drifted == 0 else MISSED),
        )
    )
    return rows


def extra_series(otel: Otel) -> list[str]:
    """The rest of the list, which has no target but is tracked."""
    lines: list[str] = []
    lookups = counts_by(otel.points("environments.cache.lookups"), "hit")
    hits = sum(n for (hit,), n in lookups.items() if hit == "true")
    looked = sum(lookups.values())
    if looked:
        lines.append(f"cache hit rate: {hits}/{looked}")
    waits = otel.points("environments.build.queue_wait")
    p95 = percentile(waits, 0.95)
    if p95[2]:
        lines.append(f"queue latency: {reading('p95', p95)} (n={p95[2]})")
    retries = counts_by(otel.points("environments.build.retries"), "variant")
    if retries:
        lines.append("retries: " + ", ".join(f"{v or '?'}={n}" for (v,), n in retries.items()))
    failures = {
        code: n
        for (status, code), n in counts_by(
            otel.points("environments.builds"), "status", "code"
        ).items()
        if status == "failed" and code
    }
    if failures:
        lines.append("failures by code: " + ", ".join(f"{c}={n}" for c, n in sorted(failures.items())))
    sizes = otel.points("environments.artifact.bytes")
    observed = sum(int(p.get("value_int") or 0) for p in sizes)
    if observed:
        total = sum(float(p.get("value_double") or 0) for p in sizes)
        lines.append(f"artifact size: mean {total / observed / 1e9:.2f} GB (n={observed})")
    refusals = counts_by(otel.points("environments.launch.refusals"), "code")
    if refusals:
        lines.append("launch refusals: " + ", ".join(f"{c or '?'}={n}" for (c,), n in refusals.items()))
    collected = counts_by(otel.points("environments.artifacts.collected"), "outcome")
    if collected:
        lines.append("artifacts collected: " + ", ".join(f"{o or '?'}={n}" for (o,), n in collected.items()))
    return lines


def measure_cold_start(environment: str, platform_environment: str, runs: int) -> list[str]:
    """Time a launch to its first `1+1`, for a user and a platform environment.

    Section 14's only row no instrument can answer. The moment it is about — a
    sandbox that will run code — is not a moment any service sees: Runtimes
    has answered and the pod is still pulling. So it is measured from here,
    the way the person waiting experiences it, and the delta is what the row
    asks for: a user environment against a platform one, same size class, same
    plane, back to back.
    """
    import time

    from agent_runtimes.client import AgentClient

    client = AgentClient()
    lines: list[str] = []
    taken: dict[str, list[float]] = {}
    for name in (platform_environment, environment):
        deltas: list[float] = []
        for _ in range(runs):
            began = time.monotonic()
            runtime = client.create_runtime(environment=name, time_reservation=5)
            try:
                # `create_runtime` answers as soon as the record exists; the
                # pod may still be pulling. `start()` is what waits for a
                # kernel, and running code is what proves there is one.
                runtime.start()
                runtime.execute("1+1")
                deltas.append(time.monotonic() - began)
            finally:
                try:
                    runtime.stop()
                except Exception:  # noqa: BLE001 - a stop that fails is not a measurement
                    pass
        taken[name] = deltas
        lines.append(f"{name}: " + ", ".join(f"{d:.1f}s" for d in deltas))
    warm = {name: min(deltas) for name, deltas in taken.items() if deltas}
    if len(warm) == 2:
        delta = warm[environment] - warm[platform_environment]
        lines.append(
            f"delta (warmest of each): {delta:+.1f}s against a target of < +5s"
        )
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--account", default=SERVICE_ACCOUNT_UID, help="the account the services export under")
    parser.add_argument("--since", default=None, help="only what was added in the last days, as e.g. 7d")
    parser.add_argument("--json", action="store_true", help="the table as JSON")
    parser.add_argument("--cold-start", action="store_true", help="also measure the cold-start delta, which launches sandboxes")
    parser.add_argument("--environment", default=os.environ.get("ENVIRONMENT", ""), help="the user environment to time")
    parser.add_argument("--platform-environment", default="ai-agents-env", help="the platform environment to time it against")
    parser.add_argument("--runs", type=int, default=3, help="how many launches each, for --cold-start")
    args = parser.parse_args(argv)

    since_nanos = None
    if args.since:
        import time

        days = float(str(args.since).rstrip("dD"))
        since_nanos = int((time.time() - days * 86400) * 1e9)

    otel = Otel(args.account, since_nanos)
    rows = read_slos(otel)

    if args.cold_start:
        if not args.environment:
            print("Set --environment (or ENVIRONMENT) to the user environment to time.", file=sys.stderr)
            return 2
        for line in measure_cold_start(args.environment, args.platform_environment, args.runs):
            print("  " + line)
        return 0

    if args.json:
        print(json.dumps({"window": otel.window_note(args.since), "rows": rows}, indent=2))
        return 0

    print(f"Section 14 SLOs, from {otel.base_url}, account {args.account}\n")
    widths = [max(len(row[key]) for row in rows) for key in ("metric", "target", "measured")]
    header = ("Metric", "Target", "Measured", "")
    print("  ".join(h.ljust(w) for h, w in zip(header, widths + [0])).rstrip())
    print("  ".join("-" * w for w in widths + [7]))
    for row in rows:
        print(
            "  ".join(
                [
                    row["metric"].ljust(widths[0]),
                    row["target"].ljust(widths[1]),
                    row["measured"].ljust(widths[2]),
                    row["verdict"],
                ]
            )
        )
    if any(row["verdict"] == UNDETERMINED for row in rows):
        print("\nundetermined: the target falls inside the percentile's bucket, so the histogram cannot say which side it is on.")
    extra = extra_series(otel)
    print()
    for line in otel.window_note(args.since):
        print(line)
    if extra:
        print("\nAlso tracked (no target):")
        for line in extra:
            print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
