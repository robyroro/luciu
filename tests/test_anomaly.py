import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from luciu import anomaly as an, observations as obs
from test_monthly import row

STEADY = [100, 102, 98, 101, 99, 103, 97, 100]


def test_low_high_normal():
    assert an.judge(STEADY, 40, 100)["status"] == an.LOW
    assert an.judge(STEADY, 160, 100)["status"] == an.HIGH
    assert an.judge(STEADY, 99, 100)["status"] == an.NORMAL
    assert an.judge(STEADY, 0.0, 100)["status"] == an.LOW  # a dry lake is evidence, not a gap


def test_too_little_to_compare_with():
    assert an.judge(STEADY[:5], 0, 100)["status"] == an.UNKNOWN
    assert an.judge(STEADY[:5] + [np.nan] * 5, 0, 100)["status"] == an.UNKNOWN
    assert an.judge(STEADY, np.nan, 100)["status"] == an.UNKNOWN


def test_a_constant_lake_does_not_explode():
    r = an.judge([100.0] * 8, 99.0, 100)
    assert np.isfinite(r["z"]) and r["status"] == an.NORMAL


def test_a_few_pixels_in_a_dry_lake_are_not_an_event():
    """A 400 ha salt lake that usually holds 1 ha: 3 ha is three times as much, and still nothing two satellites agree on."""
    history = [1.0, 0.9, 1.1, 0.8, 1.0, 1.2, 1.0]
    assert an.judge(history, 3.0, 1.1)["status"] == an.HIGH
    assert an.judge(history, 3.0, 1.1, 400)["status"] == an.NORMAL
    assert an.judge(history, 80.0, 1.1, 400)["status"] == an.HIGH


def test_a_lake_that_was_always_dry_can_fill():
    assert an.judge([0.0] * 7, 90.0, 0.0)["status"] == an.UNKNOWN  # how large is it? nobody said
    r = an.judge([0.0] * 7, 90.0, 0.0, 400)
    assert r["status"] == an.HIGH and np.isfinite(r["z"]) and np.isnan(r["difference_pct"])
    assert an.judge([0.0] * 7, 0.0, 0.0, 400)["status"] == an.NORMAL


def test_the_outline_changes_nothing_for_a_lake_that_fills_it():
    for value in (40, 88, 92, 99, 160):
        a, b = an.judge(STEADY, value, 100), an.judge(STEADY, value, 100, 105)
        assert a["status"] == b["status"] and a["z"] == b["z"]


def test_measurable_but_seen_before_is_normal():
    assert an.judge([100, 101, 99, 100, 100, 60, 101, 99], 65, 100)["status"] == an.NORMAL


def test_false_alarms_stay_near_what_is_promised():
    rng = np.random.default_rng(3)
    x = 100 + 20 * rng.normal(size=(3000, 9))
    odd = [an.judge(r[:-1], r[-1], 100)["status"] != an.NORMAL for r in x]
    assert 0.02 < np.mean(odd) < 0.06


def test_july_is_compared_with_july():
    """The lake is half empty every December. That is a season, not an anomaly."""
    rng = np.random.default_rng(0)
    rows = [row(f"{y}-{m:02d}", float({7: 100, 12: 50}[m] + rng.normal())) for y in range(2016, 2027) for m in (7, 12)]
    s = an.score(obs.table(rows))
    assert set(s.status[s.earlier_years >= 6]) == {an.NORMAL}
    assert (s.status[s.earlier_years < 6] == an.UNKNOWN).all()


def test_later_data_never_change_an_earlier_verdict():
    rng = np.random.default_rng(1)
    rows = [row(f"{y}-07", float(100 + 5 * rng.normal())) for y in range(2016, 2027)]
    a, b = an.score(obs.table(rows[:-2])), an.score(obs.table(rows))
    assert a.z.equals(b.z[:len(a)]) and a.status.equals(b.status[:len(a)])


def test_rows_of_unusual_months():
    L, H, N, U = an.LOW, an.HIGH, an.NORMAL, an.UNKNOWN
    months = [f"2024-{m:02d}" for m in range(1, 9)]
    assert an.runs(months, [L, L, U, L, N, L, H, H]) == [1, 2, 0, 3, 0, 1, 1, 2]
    assert an.runs(months[:5], [L, U, U, L, L]) == [1, 0, 0, 1, 2]  # two blind months: no longer the same event


def test_a_single_look_is_never_evidence():
    """Naivasha, February 2016: thin haze hid a quarter of the lake from the only image of the month."""
    rows = [row(f"{y}-07", 100.0) for y in range(2016, 2024)] + [row("2024-07", 60.0, obs.SINGLE)]
    assert an.score(obs.table(rows)).status.iloc[-1] == an.UNKNOWN


def test_mixed_methods_are_refused():
    with pytest.raises(ValueError, match="different ways"):
        an.score(obs.table([row("2020-07"), dict(row("2021-07"), method_version="other")]))


def test_the_command_works_without_the_lake_catalogue(tmp_path):
    """Someone who downloads the published table has no HydroLAKES files."""
    obs.write(obs.table([row(f"{y}-07", 100.0 + y % 3) for y in range(2016, 2025)]), tmp_path / "in.parquet")
    r = subprocess.run([sys.executable, "-m", "luciu.anomaly", str(tmp_path / "in.parquet"), str(tmp_path / "out.csv")], capture_output=True, text=True,
                       env={**os.environ, "LUCIU_HOME": str(tmp_path), "PYTHONPATH": str(Path(an.__file__).parents[1])}, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "not known here" in r.stderr and len(pd.read_csv(tmp_path / "out.csv")) == 9
