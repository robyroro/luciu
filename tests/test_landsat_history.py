"""Rules for borrowing Landsat years, on made-up lakes with a known answer."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

path = Path(__file__).parents[1] / "experiments" / "landsat-history" / "run.py"
spec = importlib.util.spec_from_file_location("landsat_history", path)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def lake(name, difference, area=1000.0, seed=0, noise=5.0):
    """Five years of a steady lake; Landsat sees `difference` hectares less."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame([(y, f"{m:02d}") for y in range(2021, 2026) for m in range(1, 13)], columns=["year", "month"])
    d["s"] = area + rng.normal(0, noise, len(d))
    d["l"] = d.s - difference + rng.normal(0, noise, len(d))
    d = d.assign(waterbody_id=name, experiment="x", usual=area, outline=area, observation_period=d.year.astype(str) + "-" + d.month)
    d["limit"] = run.limit(d.usual, d.outline)
    return d.assign(e=(d.s - d.l) / d.limit)


def test_the_limit_is_the_one_the_anomaly_rule_uses():
    assert run.limit(1000.0, 1000.0) == 100 and run.limit(10.0, 1000.0) == 50 and run.limit(0.0, 400.0) == 20
    for change, status in ((99.0, "normal"), (101.0, "unusually_high")):
        assert run.anomaly.judge([1000.0] * 6, 1000 + change, 1000.0, 1000.0)["status"] == status


def test_lakes_are_sorted_by_offset_and_scatter():
    years = np.repeat([2021, 2022, 2023], 10)
    calm = np.tile([-.1, .1], 15)
    assert run.verdict(calm, years) == run.AGREES
    assert run.verdict(calm + .5, years) == run.CONSTANT
    assert run.verdict(np.tile([-2, 2], 15), years) == run.DISAGREES
    assert run.verdict(np.where(np.arange(30) < 3, 3, calm), years) == run.AGREES      # 3 of 30 beyond the limit
    assert run.verdict(np.where(np.arange(30) < 4, 3, calm), years) == run.DISAGREES   # 4 of 30
    assert run.verdict(calm[:11], years[:11]) == run.FEW and run.verdict(calm, np.repeat([2021, 2022], 15)) == run.FEW


def test_a_large_constant_difference_changes_verdicts_and_a_small_one_does_not():
    same, off = run.swapped(run.swap(lake("a", 0))), run.swapped(run.swap(lake("b", 300)))
    assert same["months"] == 60 and same["same_pct"] == 100 and same["unusual_with_landsat"] == 0
    assert off["unusual_with_sentinel_2"] == 0 and off["unusual_with_landsat"] == 60 and off["extra_points"] == 100


def test_calendar_months_without_all_years_are_left_out_of_the_swap():
    d = lake("a", 0)
    assert len(run.swap(d[~((d.year == 2022) & (d.month == "03"))])) == 55


def test_a_jump_between_satellites_is_seen_and_the_year_between_is_ignored():
    h = pd.DataFrame(100.0, index=range(20), columns=range(2000, 2020))
    h.loc[:, 2013:] = 110.0
    h.loc[:, 2012] = 1.0
    assert run.step(h, 2013)["median_pct"] == 9.09 and run.step(h, 2008)["median_pct"] == 0


spec_b = importlib.util.spec_from_file_location("borrowed", path.with_name("borrowed.py"))
borrowed = importlib.util.module_from_spec(spec_b)
spec_b.loader.exec_module(borrowed)


def test_without_landsat_the_published_verdicts_come_out_again():
    s2, published = pd.read_parquet(borrowed.PILOT / "observations-sentinel-2.parquet"), pd.read_csv(borrowed.PILOT / "anomalies.csv")
    d = borrowed.judge(s2, s2[:0], published.groupby("waterbody_id").outline_ha.max().to_dict())
    d = d.merge(published, on=["waterbody_id", "observation_period"], suffixes=("", "_p"))
    assert len(d) == 1344 and (d.status == d.status_p).all() and (d.borrowed_years == 0).all() and (d.status != "insufficient_evidence").sum() == 392


def test_landsat_only_fills_what_sentinel_2_lacks_and_only_from_earlier_years():
    def table(years, area):
        return pd.DataFrame([dict(waterbody_id="a", observation_period=f"{y}-09", open_water_area_ha=area, quality_status="good") for y in years])
    s2, landsat = table(range(2016, 2021), 1000.0), table([2013, 2014, 2016, 2021], 500.0)
    s2.loc[4, "open_water_area_ha"] = 20.0
    d = borrowed.judge(s2, landsat, {"a": 1000.0}).set_index("observation_period")
    assert d.borrowed_years.tolist() == [2] * 5 and d.earlier_years.tolist() == [2, 3, 4, 5, 6]
    assert d.status["2020-09"] == "unusually_low" and d.status["2019-09"] == "insufficient_evidence"


def test_the_nine_lakes_are_measured_like_the_pilot():
    import tomllib
    here, pilot = (tomllib.loads(p.read_text("utf-8")) for p in (path.with_name("landsat-history.toml"), path.parents[1] / "pilot" / "pilot.toml"))
    agree = pd.read_csv(path.with_name("lakes.csv")).query("experiment == 'pilot' and verdict == 'agrees'").waterbody_id
    assert here["rules"] == pilot["rules"] and {f"hydrolakes:{k['id']}" for k in here["lake"]} == set(agree)
    wide = lambda e: {k["id"]: k["buffer_m"] for k in e["lake"] if "buffer_m" in k}
    assert wide(here) == wide(pilot)
