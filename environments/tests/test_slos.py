# Copyright (c) 2025-2026 Datalayer, Inc.
#
# BSD 3-Clause License

"""slos.py's arithmetic, on readings written by hand: no plane, no network."""

import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import slos  # noqa: E402

SINCE = 1_000


def histogram(counts, bounds, at=SINCE + 10, start=SINCE + 1, total=0.0, instance="pod-a", **attrs):
    return {
        "timestamp_unix_nano": at,
        "start_time_unix_nano": start,
        "resource_attributes": json.dumps({"service.instance.id": instance}),
        "attributes": json.dumps(attrs),
        "value_int": sum(counts),
        "value_double": total,
        "bucket_counts": json.dumps(counts),
        "explicit_bounds": json.dumps(bounds),
    }


def counter(value, at=SINCE + 10, start=SINCE + 1, instance="pod-a", **attrs):
    return {
        "timestamp_unix_nano": at,
        "start_time_unix_nano": start,
        "resource_attributes": json.dumps({"service.instance.id": instance}),
        "attributes": json.dumps(attrs),
        "value_int": value,
        "value_double": None,
    }


# ---- percentile ---------------------------------------------------------------


def test_percentile_is_the_bucket_the_quantile_falls_in():
    point = histogram([0, 6, 3, 1], [5, 10, 45])
    assert slos.percentile([point], 0.50) == (5, 10, 10)
    assert slos.percentile([point], 0.95) == (45, math.inf, 10)


def test_percentile_past_the_last_bound_is_unbounded():
    bucket = slos.percentile([histogram([0, 0, 4], [25, 50])], 0.95)
    assert bucket == (50, math.inf, 4)
    assert slos.reading("p95", bucket) == "p95 > 50s"
    assert slos.verdict(bucket, 45) == slos.MISSED
    # Over 50s says nothing about ten minutes.
    assert slos.verdict(bucket, 600) == slos.UNDETERMINED


def test_percentile_of_a_histogram_without_bounds():
    bucket = slos.percentile([histogram([7], [])], 0.99)
    assert bucket == (-math.inf, math.inf, 7)
    assert slos.reading("p99", bucket) == "p99 unknown (no bucket bounds)"
    assert slos.verdict(bucket, 0.1) == slos.UNDETERMINED


def test_percentile_without_observations_is_no_data():
    for points in ([], [histogram([0, 0], [5])]):
        bucket = slos.percentile(points, 0.5)
        assert bucket[2] == 0
        assert slos.verdict(bucket, 10) == slos.NO_DATA


def test_a_target_inside_the_bucket_is_undetermined():
    # Everything under 5s: under 100 ms or not, these bounds cannot say.
    bucket = slos.percentile([histogram([0, 100, 0], [0, 5])], 0.99)
    assert bucket == (0, 5, 100)
    assert slos.verdict(bucket, 0.1) == slos.UNDETERMINED


def test_both_targets_of_a_row():
    assert slos.both(slos.MET, slos.MET) == slos.MET
    assert slos.both(slos.MET, slos.UNDETERMINED) == slos.UNDETERMINED
    assert slos.both(slos.UNDETERMINED, slos.MISSED) == slos.MISSED
    assert slos.both(slos.NO_DATA, slos.NO_DATA) == slos.NO_DATA


# ---- the artifact resolution row ----------------------------------------------


class Fixed:
    """An Otel that answers from a dict of points, for read_slos."""

    def __init__(self, points):
        self._points = points

    def points(self, name, **filters):
        return [{**p, "attrs": json.loads(p["attributes"])} for p in self._points.get(name, [])]


def artifact_row(point):
    rows = slos.read_slos(Fixed({"environments.artifact.resolution": [point]}))
    return next(row for row in rows if row["metric"].startswith("Artifact resolution"))


BOUNDS_MS = [0.005, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 1]


def test_p99_verdict_is_not_the_mean():
    # 98 resolutions at 1 ms and two at 500 ms: a mean of 11 ms, a p99 of 500 ms.
    row = artifact_row(histogram([98, 0, 0, 0, 0, 0, 2, 0, 0], BOUNDS_MS, total=98 * 0.001 + 2 * 0.5))
    assert "mean 11.0ms" in row["measured"]
    assert "p99 ≤ 0.5s" in row["measured"]
    assert row["verdict"] == slos.MISSED


def test_p99_verdict_met_when_the_bucket_is_under_the_target():
    row = artifact_row(histogram([100, 0, 0, 0, 0, 0, 0, 0, 0], BOUNDS_MS, total=0.1))
    assert row["verdict"] == slos.MET


def test_p99_verdict_undetermined_on_coarse_bounds_whatever_the_mean():
    row = artifact_row(histogram([0, 100, 0], [0, 5], total=0.1))
    assert "mean 1.0ms" in row["measured"]
    assert row["verdict"] == slos.UNDETERMINED


# ---- the window ---------------------------------------------------------------


def only(points):
    assert len(points) == 1
    return points[0]


def test_baseline_is_subtracted_bucket_by_bucket():
    before = [histogram([5, 1, 0], [10, 45], at=SINCE - 5, start=1, total=40.0)]
    rows = [
        histogram([6, 1, 0], [10, 45], at=SINCE + 5, start=1, total=44.0),
        histogram([7, 3, 1], [10, 45], at=SINCE + 9, start=1, total=160.0),
    ]
    point = only(slos.window_points(rows, before, SINCE))
    assert point["bucket_counts"] == [2, 2, 1]
    assert point["value_int"] == 5
    assert point["value_double"] == pytest.approx(120.0)
    assert point["floored"] is False
    # The lifetime's p50 is under 10s; the window's is not.
    assert slos.percentile(rows[-1:], 0.5)[:2] == (-math.inf, 10)
    assert slos.percentile([point], 0.5)[:2] == (10, 45)


def test_a_series_started_inside_the_window_has_no_baseline():
    rows = [counter(3, at=SINCE + 5, start=SINCE + 2), counter(8, at=SINCE + 9, start=SINCE + 2)]
    point = only(slos.window_points(rows, [], SINCE))
    assert point["value_int"] == 8
    assert point["floored"] is False


def test_a_counter_reset_is_counted_from_zero_again():
    before = [counter(100, at=SINCE - 5, start=1)]
    rows = [
        counter(110, at=SINCE + 2, start=1),  # +10
        counter(4, at=SINCE + 4, start=1),  # reset, then 4
        counter(9, at=SINCE + 6, start=1),  # +5
    ]
    point = only(slos.window_points(rows, before, SINCE))
    assert point["value_int"] == 19


def test_a_histogram_reset_is_counted_from_zero_again():
    before = [histogram([50, 5], [10], at=SINCE - 5, start=1, total=500.0)]
    rows = [histogram([2, 1], [10], at=SINCE + 4, start=1, total=30.0)]
    point = only(slos.window_points(rows, before, SINCE))
    assert point["bucket_counts"] == [2, 1]
    assert point["value_double"] == pytest.approx(30.0)


def test_an_older_series_without_a_baseline_is_floored_and_says_so():
    rows = [counter(40, at=SINCE + 2, start=1), counter(47, at=SINCE + 8, start=1)]
    point = only(slos.window_points(rows, [], SINCE))
    assert point["value_int"] == 7  # not its lifetime's 47
    assert point["floored"] is True


def test_without_a_window_a_series_is_its_whole_life():
    rows = [counter(40, at=5, start=1), counter(47, at=9, start=1)]
    point = only(slos.window_points(rows))
    assert point["value_int"] == 47
    assert point["floored"] is False


def test_series_are_kept_apart_by_instance_attributes_and_start():
    before = [counter(10, at=SINCE - 1, start=1, status="succeeded")]
    rows = [
        counter(12, start=1, status="succeeded"),
        counter(3, start=SINCE + 1, status="failed"),
        counter(5, start=SINCE + 1, instance="pod-b", status="succeeded"),
    ]
    points = slos.window_points(rows, before, SINCE)
    assert slos.counts_by(points, "status") == {("succeeded",): 7, ("failed",): 3}


# ---- the query API, through a client that answers from memory ------------------


class Client:
    base_url = "http://plane.test"

    def __init__(self, rows):
        self._rows = sorted(rows, key=lambda row: row["timestamp_unix_nano"])
        self.asked = []

    def _get(self, path, params):
        self.asked.append(dict(params))
        rows = [
            row
            for row in self._rows
            if row["timestamp_unix_nano"] >= params.get("start", -math.inf)
            and row["timestamp_unix_nano"] <= params.get("end", math.inf)
        ]
        return {"data": rows[: params["limit"]]}


def test_points_asks_for_the_window_and_for_the_hour_before_it():
    since = 2 * slos.LOOKBACK_NANOS
    client = Client(
        [
            counter(100, at=since - 50, start=1),
            counter(130, at=since + 50, start=1),
        ]
    )
    otel = slos.Otel("account", since, client=client)
    assert only(otel.points("environments.builds"))["value_int"] == 30
    assert [(q.get("start"), q.get("end")) for q in client.asked] == [
        (since, None),
        (since - slos.LOOKBACK_NANOS, since - 1),
    ]
    assert otel.window_note("7d") == ["Covers the last 7d: what each series added since the window opened."]


def test_the_note_names_what_is_approximate():
    since = 2 * slos.LOOKBACK_NANOS
    client = Client([counter(100, at=since + 10, start=1), counter(130, at=since + 50, start=1)])
    otel = slos.Otel("account", since, client=client)
    assert only(otel.points("environments.builds"))["value_int"] == 30
    note = otel.window_note("7d")
    assert len(note) == 2
    assert note[1].startswith("Approximate:") and "environments.builds (1)" in note[1]


def test_without_since_the_note_says_lifetime():
    otel = slos.Otel("account", None, client=Client([counter(47, at=9, start=1)]))
    assert only(otel.points("environments.builds"))["value_int"] == 47
    assert otel.window_note(None) == [
        "Covers everything each exporting process has counted since it started (no --since)."
    ]


def test_a_cut_answer_is_read_in_pages(monkeypatch):
    monkeypatch.setattr(slos, "PAGE", 3)
    client = Client([counter(value, at=10 + value, start=1) for value in range(1, 9)])
    otel = slos.Otel("account", None, client=client)
    assert only(otel.points("environments.builds"))["value_int"] == 8
    assert len(client.asked) > 1


def test_a_degraded_answer_is_not_read_as_no_data():
    class Degraded(Client):
        def _get(self, path, params):
            return {"data": [], "degraded": True}

    with pytest.raises(RuntimeError):
        slos.Otel("account", None, client=Degraded([])).points("environments.builds")


# ---- after the second review ------------------------------------------------------


def test_a_bucket_that_ends_on_the_target_does_not_prove_a_strict_target_met():
    # 100 resolutions in the bucket that ends at 100ms: any may be 100ms itself.
    on_the_edge = slos.percentile([histogram([0, 0, 0, 0, 100, 0, 0, 0, 0], BOUNDS_MS)], 0.99)
    assert on_the_edge == (0.075, 0.1, 100)
    assert slos.verdict(on_the_edge, 0.1) == slos.UNDETERMINED
    below = slos.percentile([histogram([0, 0, 0, 100, 0, 0, 0, 0, 0], BOUNDS_MS)], 0.99)
    assert slos.verdict(below, 0.1) == slos.MET


def test_two_layouts_of_the_same_length_are_two_series():
    # Same exporter, attributes and start; the edges changed between readings.
    before = [histogram([4, 0], [10], at=SINCE - 5, start=1)]
    rows = [histogram([4, 1], [10], at=SINCE + 2, start=1), histogram([0, 3], [100], at=SINCE + 6, start=1)]
    points = slos.window_points(rows, before, SINCE)
    by_edges = {point["explicit_bounds"]: point["bucket_counts"] for point in points}
    # Never [4, 4] under the newer edges: each layout keeps its own counts.
    assert by_edges[json.dumps([10])] == [0, 1]
    assert json.dumps([100]) in by_edges
    assert len(points) == 2


def test_a_reconciliation_counter_that_did_not_move_is_no_data():
    def drift_row(points):
        rows = slos.read_slos(Fixed({"environments.artifacts.reconciled": points}))
        return next(row for row in rows if row["metric"].startswith("Provider drift"))

    still = only(
        slos.window_points(
            [counter(7, at=SINCE + 3, start=1, outcome="drifted")],
            [counter(7, at=SINCE - 3, start=1, outcome="drifted")],
            SINCE,
        )
    )
    assert still["value_int"] == 0
    assert drift_row([still])["verdict"] == slos.NO_DATA
    clean = only(slos.window_points([counter(2, at=SINCE + 3, start=SINCE + 1, outcome="clean")], [], SINCE))
    assert drift_row([clean])["verdict"] == slos.MET
