"""Landsat 5 and 7 as earlier years, on made-up lakes with a known answer."""
import importlib.util
from pathlib import Path

import pandas as pd

from luciu import sensors

path = Path(__file__).parents[1] / "experiments" / "landsat-history" / "older.py"
spec = importlib.util.spec_from_file_location("older", path)
older = importlib.util.module_from_spec(spec)
spec.loader.exec_module(older)


def table(years, area, months=("09",), status="good"):
    return pd.DataFrame([dict(waterbody_id="a", observation_period=f"{y}-{m}", open_water_area_ha=area, quality_status=status) for y in years for m in months])


def test_each_landsat_asks_only_for_its_own_satellites_and_keeps_its_own_cells(monkeypatch):
    asked = []
    monkeypatch.setattr(sensors, "pages", lambda body: asked.append(body["query"]["platform"]["in"]) or iter(()))
    three = [sensors.SENSORS[k] for k in ("landsat-8-9", "landsat-7", "landsat-5")]
    for s in three:
        assert s.search([0, 0, 1, 1], "2005-01-01", "2005-01-31", 80).empty
    assert asked == [["landsat-8", "landsat-9"], ["landsat-7"], ["landsat-5"]]
    assert len({s.cells for s in three}) == len({s.method for s in three}) == 3 and sensors.Landsat.method == "landsat-month-4"


def test_the_first_good_satellite_supplies_the_year_and_bad_months_never_do():
    got = older.first_good({"sentinel-2": table([2016], 1.0), "landsat-8-9": table([2015, 2016], 2.0), "landsat-7": table([2014, 2015], 3.0),
                            "landsat-5": pd.concat([table([2010, 2014], 4.0), table([2011], 4.0, status="single_look")])})
    assert dict(zip(got.year, got.source)) == {2016: "sentinel-2", 2015: "landsat-8-9", 2014: "landsat-7", 2010: "landsat-5"}


def test_a_link_measures_the_difference_in_limits_and_only_in_its_years():
    months = [f"{m:02d}" for m in range(1, 13)]
    d = older.link(older.good(table(range(2010, 2022), 1000.0, months)), older.good(table(range(1999, 2022), 980.0, months)), {"a": 1000.0}, (2013, 2021))
    assert len(d) == 9 * 12 and set(d.e.round(6)) == {0.2}
    t = older.lakes_of(d, ["a", "b"]).set_index("waterbody_id")
    assert t.verdict.to_dict() == {"a": "agrees", "b": "not known"} and t.months["b"] == 0


def test_older_years_give_a_verdict_that_was_missing_and_are_not_judged():
    s2 = table(range(2016, 2021), 1000.0)
    s2.loc[4, "open_water_area_ha"] = 20.0
    few = older.judge({"sentinel-2": s2}, {"a": 1000.0})
    more = older.judge({"sentinel-2": s2, "landsat-7": table([2001, 2002], 990.0)}, {"a": 1000.0})
    assert len(few) == len(more) == 5 and few.status.iloc[-1] == "insufficient_evidence"
    assert more.status.iloc[-1] == "unusually_low" and more.landsat_7.iloc[-1] == 2
    got = older.compare(more, few)
    assert got["judged_before"] == 0 and older.compare(more, more)["still_unusual"] == 1


def test_with_landsat_8_alone_the_earlier_result_comes_out_again():
    import json
    obs, here = older.obs, path.parent
    s2, recent = (obs.read(older.PILOT / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    l8 = obs.read(here / "results" / "observations-landsat-8-9.parquet")
    lakes = set(l8.waterbody_id)
    outlines = pd.read_csv(older.PILOT / "anomalies.csv").groupby("waterbody_id").outline_ha.max().to_dict()
    d = older.judge({"sentinel-2": s2[s2.waterbody_id.isin(lakes)], "landsat-8-9": pd.concat([recent[recent.waterbody_id.isin(lakes)], l8])}, outlines)
    before = json.loads((here / "borrowed.json").read_text("utf-8"))
    assert (d.status != "insufficient_evidence").sum() == before["judged_already"] + sum(before["newly_judged"].values())
