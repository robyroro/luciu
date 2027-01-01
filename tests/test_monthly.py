from datetime import date
import json
from types import SimpleNamespace

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from shapely.geometry import box

from luciu import observations as obs, observe as o, sensors
from luciu.measure import Lake
from luciu.sensors import BRIGHT, Sentinel2
from luciu.water import DRY, UNKNOWN, WATER

GRID = dict(epsg=32635, bounds=(500000, 4990200, 609800, 5100000))
METRES = box(540000, 5040000, 541000, 5041000)
OUTLINE = gpd.GeoSeries([METRES], crs=32635).to_crs(4326).iloc[0]
FRAME = OUTLINE.buffer(0.5)
RULES = o.Rules()


class Fake:
    """Images described by one word each: what the lake looked like that day."""
    name, method, cells, collection, pixel = "sentinel-2", "test-1", "sentinel-2", "none", 20
    ties = (WATER,)
    days, reads, broken = [], [], set()

    @classmethod
    def search(cls, box_, start, end, max_cloud):
        rows = [dict(id=f"{d}{t}", date=d, look=d, tile=t, cloud=cl, zenith=z, state=s, geometry=g) for d, t, cl, z, s, g in cls.days
                if start <= d <= end and cl < max_cloud]
        return pd.DataFrame(rows, columns=["id", "date", "look", "tile", "cloud", "zenith", "state", "geometry"])

    @classmethod
    def quality(cls, item, lake):
        cls.reads.append(item.id)
        if item.id in cls.broken:
            raise rasterio.errors.RasterioIOError("gone")
        return item.state

    @staticmethod
    def picture(state, lake):
        out = np.where(lake.core, WATER, DRY).astype("uint8")
        if state == "cloud":
            out[:] = UNKNOWN
        elif state in ("dry", "glint"):
            out[:] = DRY
        elif state == "ice":
            out[lake.core] = BRIGHT
        elif state == "half":
            out[:, out.shape[1] // 2:] = DRY
        elif state == "low":    # the last fifth has fallen dry
            out[:, np.flatnonzero(lake.core.any(axis=0))[-10]:] = DRY
        elif state == "left":   # this tile ends in the middle of the lake
            out[:, out.shape[1] // 2:] = UNKNOWN
        elif state == "right":
            out[:, :out.shape[1] // 2] = UNKNOWN
        return out

    veil = classmethod(lambda cls, state: np.where(cls.picture(state, cls.lake) == UNKNOWN, UNKNOWN, DRY))
    labels = classmethod(lambda cls, item, lake, q: (cls.picture(q, lake), lake.core & (q in ("water", "half", "glint"))))


@pytest.fixture
def lake(monkeypatch):
    k = Lake("hydrolakes:1", METRES, [], GRID, 20, ())
    Fake.lake, Fake.days, Fake.reads, Fake.broken = k, [], [], set()
    monkeypatch.setitem(o.SENSORS, "sentinel-2", Fake)
    monkeypatch.setattr(o, "place", lambda *a: (k, ["A", "B"]))
    return k


def day(d, state, tile="A", cloud=10, zenith=40):
    return (d, tile, cloud, zenith, state, FRAME)


def july(lake, *states, **kw):
    Fake.days = [day(f"2020-07-{i + 1:02d}", s, cloud=i, **kw) for i, s in enumerate(states)]
    return o.observe_month(lake, OUTLINE, Fake.search(None, "2020-07-01", "2020-07-31", 100), Fake, RULES)


def test_dry_cloudy_frozen_and_unseen_are_four_different_things(lake):
    dry, cloudy, ice, nothing = july(lake, "dry", "dry"), july(lake, "cloud", "cloud"), july(lake, "ice", "ice"), july(lake)
    assert dry["open_water_area_ha"] == 0 and dry["quality_status"] == obs.GOOD
    for r, status in ((cloudy, obs.HIDDEN), (ice, obs.BRIGHT), (nothing, obs.NO_IMAGE)):
        assert r["quality_status"] == status and "open_water_area_ha" not in r
    assert ice["bright_fraction"] == 1


def test_the_lake_decides_which_images_are_clear_not_the_scene(lake):
    r = july(lake, "cloud", "cloud", "water", "water", "water", "water")
    assert r["open_water_area_ha"] == 100 and r["valid_observation_count"] == 3
    assert r["observation_dates"] == ["2020-07-03", "2020-07-04", "2020-07-05"]
    assert "2020-07-06A" not in Fake.reads  # enough clear looks: no more downloads


def test_low_sun_is_not_measured(lake):
    assert july(lake, "water", "water", zenith=80)["quality_status"] == obs.NO_IMAGE


def test_one_look_is_marked_and_the_spread_is_kept(lake):
    assert july(lake, "water")["quality_status"] == obs.SINGLE
    r = july(lake, "water", "low", "water")
    assert r["open_water_area_ha"] == 100 and r["smallest_look_ha"] == pytest.approx(80, abs=1) and r["largest_look_ha"] == 100


class FakeHalf(Fake):
    method = cells = "test-5"
    ties = sensors.METHODS[5]["sentinel-2"].ties


def test_method_5_counts_a_pixel_seen_wet_once_and_dry_once_as_half(lake):
    items = lambda *s: pd.DataFrame([dict(zip(("date", "tile", "cloud", "zenith", "state", "geometry"), day(f"2020-07-0{i + 1}", k, cloud=i)), id=str(i), look=str(i)) for i, k in enumerate(s)])
    area = lambda sensor, *s: o.observe_month(lake, OUTLINE, items(*s), sensor, RULES)["open_water_area_ha"]
    assert area(Fake, "water", "low") == 100 and area(FakeHalf, "water", "low") == pytest.approx(90, abs=.5)
    for same in (("water",), ("low",), ("water", "water"), ("low", "low"), ("water", "low", "water"), ("low", "low", "water"), ("dry", "dry")):
        assert area(Fake, *same) == area(FakeHalf, *same)  # nothing undecided: both methods agree


def test_the_majority_rule_on_random_looks():
    rng = np.random.default_rng(5)
    for n in (1, 2, 3, 4):
        stack = rng.choice([UNKNOWN, BRIGHT, DRY, WATER], (n, 60, 60), p=[.15, .05, .4, .4])
        clear, wet = np.isin(stack, (DRY, WATER)).sum(axis=0), (stack == WATER).sum(axis=0)
        high, low = o.majority(stack)[0], o.majority(stack, DRY)[0]
        assert ((high == WATER) == ((clear > 0) & (wet / np.maximum(clear, 1) >= .5))).all()   # method 4, as published
        assert ((low == WATER) == ((clear > 0) & (wet / np.maximum(clear, 1) > .5))).all()
        assert ((high == UNKNOWN) == (clear == 0)).all() and ((low == UNKNOWN) == (clear == 0)).all()


def test_two_whole_looks_never_give_more_than_the_larger_one(lake):
    """The fault of method 4: two different mistakes added up."""
    a, b = (np.where(lake.core, WATER, DRY).astype("uint8") for _ in "ab")
    cols = np.flatnonzero(lake.core.any(axis=0))
    a[:, cols[:8]], b[:, cols[-8:]] = DRY, DRY
    size = lambda *ties: np.mean([o.lake_water(o.majority([a, b], t)[0], lake.zone, lake.core) for t in ties], axis=0).sum()
    larger = max(o.lake_water(k, lake.zone, lake.core).sum() for k in (a, b))
    assert size(*Fake.ties) > larger >= size(*FakeHalf.ties)


def test_two_methods_share_a_folder_without_touching_each_other(lake, tmp_path, monkeypatch):
    monkeypatch.setitem(o.METHODS[5], "sentinel-2", FakeHalf)
    Fake.days = [day("2020-07-01", "water"), day("2020-07-02", "low")]
    four = go(tmp_path, [2020])
    five = go(tmp_path, [2020], method=5)
    assert four.open_water_area_ha[0] == 100 and five.open_water_area_ha[0] < 95 and set(five.method_version) == {"test-5"}
    n = len(Fake.reads)
    pd.testing.assert_frame_equal(four, go(tmp_path, [2020]))
    assert len(Fake.reads) == n  # the first method's months are still there


def test_method_4_is_still_the_one_used_unless_asked():
    assert o.CURRENT == 4 and [sensors.SENSORS[k].method for k in ("sentinel-2", "landsat-8-9")] == ["s2-month-4", "landsat-month-4"]
    for name, new in sensors.METHODS[5].items():
        old = sensors.SENSORS[name]
        assert new.method != old.method and new.cells != old.cells and issubclass(new, old) and new.labels is old.labels and new.veil is old.veil


def test_two_tiles_make_one_look(lake):
    Fake.days = [day("2020-07-01", "left", "A"), day("2020-07-01", "right", "B")]
    r = o.observe_month(lake, OUTLINE, Fake.search(None, "2020-07-01", "2020-07-31", 100), Fake, RULES)
    assert r["open_water_area_ha"] == 100 and r["median_clear_looks"] == 1 and len(r["scene_ids"]) == 2


def go(folder, years, today="2021-06-01", rules=RULES, **kw):
    L = gpd.GeoDataFrame(dict(waterbody_id=["hydrolakes:1"], hylak_id=[1]), geometry=[OUTLINE], crs=4326)
    return o.run(folder, L, L, years, [7], rules=rules, threads=2, today=date.fromisoformat(today), say=lambda s: None, **kw)


def test_a_second_run_reads_nothing_and_new_years_are_added(lake, tmp_path):
    Fake.days = [day(f"{y}-07-0{i}", "water") for y in (2019, 2020) for i in (1, 2)]
    assert len(go(tmp_path, [2019])) == 1
    n = len(Fake.reads)
    go(tmp_path, [2019])
    assert len(Fake.reads) == n
    assert go(tmp_path, [2019, 2020]).observation_period.tolist() == ["2019-07", "2020-07"]
    assert len(Fake.reads) == 2 * n


def test_an_outline_of_your_own_needs_no_hydrolakes_number(lake):
    mine = gpd.GeoDataFrame(dict(waterbody_id=["outline:a"], outline_source=["mine"]), geometry=[box(20, 50, 20.01, 50.01)], crs=4326)
    moved = mine.set_geometry([box(20, 50, 20.01, 50.02)], crs=4326)
    mark = lambda g: o.mark_of(next(g.itertuples()), g, sensors.SENSORS["sentinel-2"], RULES)
    assert mark(mine) == mark(mine) != mark(moved)


def test_other_rules_are_measured_again(lake, tmp_path):
    Fake.days = [day(f"2020-07-0{i}", "water") for i in (1, 2, 3)]
    a, b = go(tmp_path, [2020]), go(tmp_path, [2020], rules=o.Rules(looks=1))
    assert (a.valid_observation_count[0], b.valid_observation_count[0]) == (3, 1)
    assert a.settings[0] != b.settings[0]


def test_a_month_that_is_not_over_is_not_reported(lake, tmp_path):
    Fake.days = [day("2020-07-01", "water"), day("2020-07-02", "water")]
    assert go(tmp_path, [2020], today="2020-08-03").empty
    assert len(go(tmp_path, [2020], today="2020-08-09")) == 1


def test_a_failed_month_is_said_and_tried_again(lake, tmp_path, monkeypatch):
    monkeypatch.setattr(o.time, "sleep", lambda s: None)
    Fake.days, Fake.broken = [day("2020-07-01", "water"), day("2020-07-02", "water")], {"2020-07-02A"}
    d = go(tmp_path, [2020])
    manifest = tmp_path / "runs" / Fake.method / "manifest.json"
    assert d.quality_status.tolist() == [obs.FAILED] and np.isnan(d.open_water_area_ha[0])
    assert json.loads(manifest.read_text())["status"] == "incomplete"
    Fake.broken = set()
    assert go(tmp_path, [2020]).quality_status.tolist() == [obs.GOOD]
    assert json.loads(manifest.read_text())["status"] == "complete"


def test_ice_looks_like_water_to_the_index_but_is_set_apart(lake, monkeypatch):
    bands = dict(green=6000, swir=400)
    monkeypatch.setattr(sensors, "read_band", lambda href, k: np.full((k.h, k.w), bands[href], "uint16"))
    item = SimpleNamespace(green="green", swir="swir", baseline="02.12")
    assert (Sentinel2.labels(item, lake, np.full((lake.h, lake.w), 11))[0] == BRIGHT).all()
    assert (Sentinel2.labels(item, lake, np.full((lake.h, lake.w), 6))[0] == WATER).all()


# ---------- the table ----------

def row(period="2020-07", area=1.0, status=obs.GOOD, body="hydrolakes:1", **kw):
    y, m = int(period[:4]), int(period[5:])
    return dict(obs.month(y, m), waterbody_id=body, sensor="sentinel-2", open_water_area_ha=area, quality_status=status, method_version="m",
                settings="s", outline_source="h", valid_observation_count=2, candidate_count=3, processing_timestamp="t",
                scene_ids=["a", "b"], observation_dates=["2020-07-01"], **kw)


def test_zero_and_missing_survive_a_round_trip(tmp_path):
    d = obs.table([row(area=0.0), row("2020-08", np.nan, obs.HIDDEN)])
    for name in ("a.parquet", "a.csv"):
        obs.write(d, tmp_path / name)
        back = obs.read(tmp_path / name)
        assert back.open_water_area_ha[0] == 0 and np.isnan(back.open_water_area_ha[1])
        assert back.scene_ids[0] == ["a", "b"] and back.observation_period.tolist() == ["2020-07", "2020-08"]


@pytest.mark.parametrize("bad", [row(area=5.0, status=obs.HIDDEN), row(area=np.nan), row(area=-1.0), row(status="fine")])
def test_contradictions_are_refused(bad):
    with pytest.raises(ValueError):
        obs.table([bad])


def test_the_same_month_twice_is_refused():
    with pytest.raises(ValueError, match="twice"):
        obs.table([row(), row()])


def test_a_year_needs_every_season():
    year = [row(f"2020-{m:02d}", float(m)) for m in range(1, 13)]
    assert obs.aggregate(obs.table(year), "year").open_water_area_ha[0] == 6.5
    no_winter = [r if i not in (0, 1) else row(f"2020-{i + 1:02d}", np.nan, obs.BRIGHT) for i, r in enumerate(year)]
    short = obs.aggregate(obs.table(no_winter), "year")
    assert np.isnan(short.open_water_area_ha[0]) and short.quality_status[0] == obs.FEW


def test_december_belongs_to_the_next_winter():
    s = obs.aggregate(obs.table([row("2019-12", 1.0), row("2020-01", 2.0), row("2020-02", np.nan, obs.HIDDEN)]), "season")
    assert s.observation_period.tolist() == ["2020-DJF"] and s.open_water_area_ha[0] == 1.5 and s.data_coverage[0] == pytest.approx(2 / 3)


def test_months_of_two_methods_are_not_averaged():
    with pytest.raises(ValueError, match="different ways"):
        obs.aggregate(obs.table([row("2020-01"), dict(row("2020-02"), method_version="other")]), "season")


def test_seasons_turn_around_at_the_equator():
    assert [obs.local_season(1, lat) for lat in (60, -35, 5)] == ["winter", "summer", "tropical"]
    assert obs.local_season(7, -35) == "winter" and obs.local_season(12, -35) == "summer" and obs.local_season(4, -35) == "autumn"


def test_published_summers_fit_the_same_table():
    d = obs.from_summers(pd.DataFrame(dict(hylak_id=[5], usual_ha=[9.0], ha_2016=[0.0], ha_2017=[np.nan])))
    assert d.observation_period.tolist() == ["2016-07/2016-09", "2017-07/2017-09"]
    assert d.open_water_area_ha[0] == 0 and d.quality_status[1] == obs.HIDDEN


def test_a_lake_that_outgrows_its_outline_is_flagged(lake):
    small = Lake("x", METRES, [], GRID, 20, (), 120)
    wide = Lake("x", METRES, [], GRID, 20, (), 400)
    assert wide.zone.sum() > small.zone.sum()
    Fake.picture, keep = staticmethod(lambda s, k: np.full((k.h, k.w), WATER, "uint8")), Fake.__dict__["picture"]
    try:
        assert july(lake, "water", "water")["rim_water_fraction"] == 1
    finally:
        Fake.picture = keep
    assert july(lake, "water", "water")["rim_water_fraction"] == 0


def test_a_damaged_file_costs_one_look_not_the_month(lake, monkeypatch):
    good = Fake.quality.__func__

    def quality(cls, item, k):
        if item.id == "2020-07-01A":
            raise sensors.Damaged(item.id)
        return good(cls, item, k)
    monkeypatch.setattr(Fake, "quality", classmethod(quality))
    r = july(lake, "water", "water", "water")
    assert r["open_water_area_ha"] == 100 and r["valid_observation_count"] == 2


def test_old_and_new_catalogue_entries_name_the_same_tile():
    from luciu.scenes import tile_of
    assert tile_of({"properties": {"s2:mgrs_tile": "37MBV"}}) == tile_of({"properties": {"grid:code": "MGRS-37MBV"}}) == "37MBV"


def test_a_mirror_of_the_sun_is_not_a_dry_lake(lake):
    """South Sudan, March 2022: the sun stood high, all bands read about 0.10, and the index called a full lake dry."""
    r = july(lake, "glint", "glint", "glint", "water", "water")
    assert r["open_water_area_ha"] == 100 and r["doubtful_looks"] == 3 and r["quality_status"] == obs.GOOD
    only = july(lake, "glint", "glint")
    assert only["quality_status"] == obs.CONFLICT and "open_water_area_ha" not in only
    assert july(lake, "dry", "dry")["open_water_area_ha"] == 0  # both agree that it is dry


def test_black_water_is_not_dry_ground(lake, monkeypatch):
    """South Sudan, November 2023: green 0.013 and short-wave infrared 0.023, "unclassified" to ESA. The index saw 6 ha, Landsat 742."""
    def doubtful(green, swir, scl):
        bands = dict(green=green, swir=swir)
        monkeypatch.setattr(sensors, "read_band", lambda href, k: np.full((k.h, k.w), bands[href], "uint16"))
        labels, doubt = Sentinel2.labels(SimpleNamespace(green="green", swir="swir", baseline="02.12"), lake, np.full((lake.h, lake.w), scl))
        assert (labels == DRY).all()
        return doubt.all()
    assert doubtful(130, 230, 7) and doubtful(1000, 1050, 6)     # nearly black; called water by ESA
    assert not doubtful(900, 2600, 5) and not doubtful(500, 1800, 4)  # bare soil; plants
    # Lake Nuntasi, 29 September and 19 October 2020, and a desert lake in January 2023: really dry, though ESA calls them water
    assert not doubtful(1070, 1960, 6) and not doubtful(690, 1470, 6) and not doubtful(1750, 2200, 6)


def test_looks_that_contradict_each_other_make_no_month(lake):
    r = july(lake, "water", "dry", "dry")
    assert r["quality_status"] == obs.CONFLICT and "open_water_area_ha" not in r and r["look_disagreement_fraction"] > 0.25
