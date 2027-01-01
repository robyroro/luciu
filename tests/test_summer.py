"""The second summer method, on made-up images, and its trend test, on made-up series."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from shapely.geometry import box

from luciu import config as c, persistence as per, sensors, summer
from luciu.measure import Lake
from luciu.sensors import BRIGHT
from luciu.trends import mann_kendall_p
from luciu.water import DRY, UNKNOWN, WATER

GRID = dict(epsg=32635, bounds=(500000, 4990200, 609800, 5100000))
Y = tuple(range(2016, 2027))


@pytest.fixture
def lake():
    return Lake(1, box(540000, 5040000, 541000, 5041000), [], GRID, 20, (), 120)


def picture(lake, kind):
    out = np.where(lake.core, WATER, DRY).astype("uint8")
    half = out.shape[1] // 2
    if kind == "half":
        out[:, half:] = DRY
    elif kind == "cloud half":
        out[:, half:] = UNKNOWN
    elif kind == "white":
        out[lake.core] = BRIGHT
    return out


def test_images_are_ranked_by_what_they_hide_over_the_lake():
    assert summer.order([(0.3, 1.0, "a"), (0.0, 70.0, "b"), (0.0, 20.0, "c"), (0.6, 0.0, "d")]) == ["c", "b", "a"]


def test_a_summer_needs_two_looks_and_white_ground_gives_no_area(lake):
    one, _ = summer.summer(lake, [picture(lake, "full")])
    two, water = summer.summer(lake, [picture(lake, "full"), picture(lake, "full")])
    assert one["quality_status"] == "single_look" and two["quality_status"] == "good" and two["area_ha"] == 100 and water.sum() == 2500
    assert summer.summer(lake, [picture(lake, "half")] * 2 + [picture(lake, "full")])[0]["area_ha"] == 50
    white, none = summer.summer(lake, [picture(lake, "white")] * 3)
    assert white["quality_status"] == "snow_ice_or_salt" and np.isnan(white["area_ha"]) and none is None
    assert summer.summer(lake, [picture(lake, "cloud half")] * 3)[0]["quality_status"] == "insufficient_coverage"
    assert summer.summer(lake, [])[0]["quality_status"] == "insufficient_coverage"


def test_a_tile_is_measured_with_the_clearest_looks_and_glint_is_replaced(lake, tmp_path, monkeypatch):
    """July 2020 has seven images. The scene with least cloud hides the lake; one of the clear ones mirrors the sun."""
    import geopandas as gpd
    sky = {"1": (5, "cloud"), "2": (60, "clear"), "3": (30, "glint"), "4": (40, "clear"), "5": (50, "low"), "6": (70, "low"), "7": (75, "low")}
    opened = []

    def read(hrefs, lakes):
        out = []
        for href in hrefs:
            band, n = href.split("/")
            kind = sky[n][1]
            opened.append(href)
            row = []
            for k in lakes:
                wet = k.core.copy()
                if kind == "low":
                    wet[:, wet.shape[1] // 2:] = False
                glint = kind == "glint"
                row.append({"scl": np.where(kind == "cloud", 9, np.where(wet, 6, 5)), "green": np.where(wet, 2100 if glint else 1600, 2000),
                            "swir": np.where(wet, 2150 if glint else 1100, 4000)}[band].astype("uint16"))
            out.append(row)
        return out
    monkeypatch.setattr(summer, "read", read)
    monkeypatch.setattr(c, "CACHE", tmp_path)
    (tmp_path / "t").mkdir()
    items = pd.DataFrame([dict(id=n, look=f"2020070{n}T0", tile="A", year=2020, month=7, cloud=v[0], baseline="05.00", quality=f"scl/{n}", green=f"green/{n}", swir=f"swir/{n}") for n, v in sky.items()])
    L = gpd.GeoDataFrame(dict(hylak_id=[1], tiles=[["A"]]), geometry=[box(540000, 5040000, 541000, 5041000)], crs=32635)
    summer.measure_tile("t", "A", L, items, GRID, L)
    d = pd.read_parquet(tmp_path / "t" / "A.parquet").set_index("year")
    assert len(d) == 11 and d.area_ha[2020] == 100 and d.quality_status[2020] == "good" and d.doubtful[2020] == 1 and d.looks_in_months[2020] == "3-0-0"
    assert d.scenes[2020].split() == ["20200704T0", "20200705T0", "20200702T0"]
    assert sorted(k for k in opened if k.startswith("green")) == ["green/2", "green/3", "green/4", "green/5"]  # nothing is read in vain
    assert d.quality_status[2019] == "insufficient_coverage" and d.area_ha.notna().sum() == 1


def test_the_split_rule_is_the_monthly_one(lake, monkeypatch):
    rng = np.random.default_rng(0)
    g, w = (rng.integers(0, 6000, lake.zone.shape).astype("uint16") for _ in "ab")
    scl = rng.integers(0, 12, lake.zone.shape).astype("uint8")
    monkeypatch.setattr(sensors, "read_band", lambda href, _: dict(g=g, w=w)[href])
    a = sensors.Sentinel2.labels(SimpleNamespace(green="g", swir="w", baseline="05.09"), lake, scl)
    b = sensors.Sentinel2.judge(g, w, "05.09", scl)
    assert all((x == y).all() for x, y in zip(a, b))


# ---------- trend ----------

def ar(r, n, k, rng):
    e = rng.standard_normal((k, n))
    for i in range(1, n):
        e[:, i] = r * e[:, i - 1] + np.sqrt(1 - r * r) * e[:, i]
    return e


def test_without_correlation_it_is_mann_kendall_and_sens_interval():
    rng = np.random.default_rng(2)
    for x in rng.normal(size=(20, 11)) + .15 * np.arange(11):
        slope, low, high, p = per.test(Y, x, (0.0,))
        s = stats.theilslopes(x, Y, .95)
        assert slope == pytest.approx(s[0]) and p == pytest.approx(mann_kendall_p(x), abs=.02)
        assert low <= s[2] + .03 and high >= s[3] - .03 and abs(low - s[2]) < .12 and abs(high - s[3]) < .12


def test_false_alarms_stay_at_five_percent_where_mann_kendall_gives_many_more():
    rng, mix = np.random.default_rng(3), tuple(np.linspace(0, .8, 40).round(3))
    x = np.concatenate([ar(r, 11, 60, rng) for r in mix])
    got = np.array([per.test(Y, v, mix) for v in x])
    assert .035 < (got[:, 3] <= .05).mean() < .065 and np.mean([mann_kendall_p(v) <= .05 for v in x]) > .12
    inside = (got[:, 1] <= 0) & (got[:, 2] >= 0)
    assert ((got[:, 3] <= .05) == ~inside).mean() > .999      # the interval and the p-value never contradict each other


def test_gaps_ties_and_steady_loss():
    mix = (0.0, .3, .6)
    assert per.test((2016, 2018, 2019, 2020, 2021, 2023, 2024, 2026), [5.0] * 8, mix)[3] == 1
    slope, low, high, p = per.test(Y, 100 - 2.0 * np.arange(11), mix)
    assert slope == low == high == -2 and p < .01


def test_the_correlation_of_neighbours_is_found_again():
    rng, t = np.random.default_rng(4), np.arange(1985, 2016)
    for r in (0, .3, .6):
        got = [per.unbias(per.lag1(x, t), 31) for x in ar(r, 31, 600, rng) + .05 * t]
        assert np.mean(got) == pytest.approx(max(r, .06), abs=.05)
    assert np.isnan(per.lag1(np.ones(31), t)) and np.isnan(per.lag1(np.arange(10.), np.arange(10)))
