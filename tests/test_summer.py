"""The second summer method, on made-up images, and its trend test, on made-up series."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from shapely.geometry import box

from luciu import config as c, persistence as per, ranges, sensors, summer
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


# ---------- method 3 ----------

def table(*rows):
    return pd.DataFrame([list(map(float, r)) for r in rows], index=range(1, len(rows) + 1), columns=Y)


def test_plants_are_no_mirror_but_glint_and_black_water_stay_in_doubt():
    def left(green, swir, nir):
        g, w, n = (np.full((2, 2), v) for v in (green, swir, nir))
        return not summer.not_a_mirror(np.ones((2, 2), bool), g, w, n).any()
    assert left(.073, .083, .090) and left(.114, .125, .097) and left(.013, .023, .050)   # two kinds of glint, black water
    assert not left(.044, .055, .090) and not left(.062, .070, .109)                      # fish ponds near Bucharest


@pytest.mark.parametrize("kind, nir, looks, refused", [("plants", 3600, "3-0-0", 0), ("glint", 2150, "0-0-0", 4)])
def test_method_3_keeps_images_with_plants_and_gives_a_range_when_only_glint_is_left(lake, tmp_path, monkeypatch, kind, nir, looks, refused):
    """Four clear images in which a fifth of the lake is flat in green and short-wave infrared and called water by ESA."""
    import geopandas as gpd
    strip = lake.core.copy()
    strip[:, np.flatnonzero(strip.any(axis=0))[10:]] = False

    def read(hrefs, lakes):
        wet = [k.core & ~strip for k in lakes]
        value = {"scl": lambda w: np.where(lake.core, 6, 5), "green_B11_": lambda w: np.where(w, 1600, np.where(strip, 2000, 2000)),
                 "swir_B11_": lambda w: np.where(w, 1100, np.where(strip, 2100, 4000)), "swir_B8A_": lambda w: np.full(w.shape, nir)}
        return [[value[h.split("/")[0]](w).astype("uint16") for w in wet] for h in hrefs]
    monkeypatch.setattr(summer, "read", read)
    monkeypatch.setattr(c, "CACHE", tmp_path)
    (tmp_path / "t").mkdir()
    items = pd.DataFrame([dict(id=n, look=f"2020070{n}T0", tile="A", year=2020, month=7, cloud=1.0, baseline="05.00", quality=f"scl/{n}", green=f"green_B11_/{n}", swir=f"swir_B11_/{n}") for n in "1234"])
    L = gpd.GeoDataFrame(dict(hylak_id=[1], tiles=[["A"]]), geometry=[box(540000, 5040000, 541000, 5041000)], crs=32635)
    summer.measure_tile("t", "A", L, items, GRID, L, methods=(2, 3))
    alone = tmp_path / "alone"
    alone.mkdir()
    summer.measure_tile("alone", "A", L, items, GRID, L, methods=(3,))     # method 3 by itself gives the same
    both, one = (pd.read_parquet(tmp_path / k / "A.parquet") for k in ("t", "alone"))
    pd.testing.assert_frame_equal(both[both.method == "s2-summer-3"].reset_index(drop=True), one)
    d = pd.read_parquet(tmp_path / "t" / "A.parquet").query("year == 2020").set_index("method")
    two, three = d.loc["s2-summer-2"], d.loc["s2-summer-3"]
    assert two.looks_in_months == "0-0-0" and two.doubtful == 4 and two.quality_status == "conflicting_evidence" and np.isnan(two.area_low)
    assert three.looks_in_months == looks and three.doubtful == refused
    if kind == "plants":
        assert three.area_ha == three.area_low == three.area_high == 80
    else:
        assert np.isnan(three.area_ha) and (three.area_low, three.area_high) == (80, 100)


def test_an_odd_image_stays_refused_at_a_lake_that_is_usually_clear(lake, tmp_path, monkeypatch):
    """Ten clear images and one with the spectrum of plants over a fifth of the lake: haze or a bloom, not a bank."""
    import geopandas as gpd
    strip = lake.core.copy()
    strip[:, np.flatnonzero(strip.any(axis=0))[10:]] = False

    def read(hrefs, lakes):
        out = []
        for h in hrefs:
            band, n = h.split("/")
            wet = lake.core & ~strip if n == "02" else lake.core
            out.append([{"scl": np.where(lake.core, 6, 5), "green_B11_": np.where(wet, 1600, 2000), "swir_B11_": np.where(wet, 1100, np.where(lake.core, 2100, 4000)),
                         "swir_B8A_": np.full(wet.shape, 3600)}[band].astype("uint16") for _ in lakes])
        return out
    monkeypatch.setattr(summer, "read", read)
    monkeypatch.setattr(c, "CACHE", tmp_path)
    (tmp_path / "t").mkdir()
    days = [(7, "01"), (7, "02"), (7, "03"), (7, "04"), (8, "05"), (8, "06"), (8, "07"), (9, "08"), (9, "09"), (9, "10")]
    items = pd.DataFrame([dict(id=n, look=f"20200{m}{n}T0", tile="A", year=2020, month=m, cloud=1.0, baseline="05.00", quality=f"scl/{n}", green=f"green_B11_/{n}", swir=f"swir_B11_/{n}") for m, n in days])
    L = gpd.GeoDataFrame(dict(hylak_id=[1], tiles=[["A"]]), geometry=[box(540000, 5040000, 541000, 5041000)], crs=32635)
    summer.measure_tile("t", "A", L, items, GRID, L, methods=(2, 3))
    d = pd.read_parquet(tmp_path / "t" / "A.parquet").query("year == 2020")
    assert list(d.doubtful) == [1, 1] and list(d.area_ha) == [100, 100] and "20200702T0" not in " ".join(d.scenes)


def test_white_ground_gives_a_range_and_cloud_does_not(lake):
    half = picture(lake, "full")
    half[:, half.shape[1] // 2:][lake.core[:, half.shape[1] // 2:]] = BRIGHT
    assert summer.extremes(lake, [half] * 3) == (50, 100)
    assert summer.extremes(lake, [picture(lake, "cloud half")] * 3) is None and summer.extremes(lake, [half]) is None and summer.extremes(lake, []) is None


def test_a_lake_that_dried_after_two_summers_is_counted_and_a_flood_is_not():
    dried, flood, lake_ = [32, 32] + [0] * 9, [138] + [0] * 10, [50, 49, 51, 50, 48, 50, 52, 50, 49, 50, 51]
    assert [ranges.usual_size(x) for x in (dried, flood)] == [32, 0] and ranges.usual_size(lake_) == np.percentile(lake_, 80)
    t = table(dried, flood, lake_)
    d = ranges.verdicts(t, t, (0.0, .3, .6))
    assert d.verdict.to_dict() == {1: "uncertain", 2: "no verdict", 3: "stable"} and d.dry_now.to_dict() == {1: True, 2: False, 3: False}


def test_a_verdict_must_hold_at_both_ends():
    fall = [100, 96, 92, 88, 84, 80, 76, 72, 68, 64, 60]
    t = table(fall, fall)
    low, high = t.copy(), t.copy()
    high.loc[1, 2017] = 97                                    # a small range changes nothing
    high.loc[2, [2023, 2024, 2025, 2026]] = 100               # here the lake may have recovered
    d = ranges.verdicts(low, high, (0.0, .3))
    assert d.verdict.to_dict() == {1: "shrinking", 2: "uncertain"} and d.as_range.to_dict() == {1: 1, 2: 4}
    with pytest.raises(ValueError):
        ranges.verdicts(high, low, (0.0,))
