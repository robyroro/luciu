"""Retries, caches and interrupted runs must never change a number silently."""
from types import SimpleNamespace

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from shapely.geometry import box

from luciu import config as c, measure as m, scenes
from luciu.water import UNKNOWN, WATER

GRID = dict(epsg=32635, bounds=(500000, 4990200, 609800, 5100000))


def lake(hid=1, x=540000, years=(2020,)):
    return m.Lake(hid, box(x, 5040000, x + 1000, 5041000), [], GRID, years=years)


def full(k, value=WATER):
    return np.full((k.h, k.w), value, "uint8")


class Band:
    """An image whose reads fail at chosen moments."""
    crs = rasterio.CRS.from_epsg(32635)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def test_a_retry_never_repeats_or_shifts_lakes(monkeypatch):
    lakes = [lake(1), lake(2, 550000), lake(3, 560000)]
    reads = []

    def window(band, k):
        reads.append(k.id)
        if len(reads) == 5:  # the second lake of the first attempt breaks
            raise rasterio.errors.RasterioIOError("dropped connection")
        return np.full((k.h, k.w), 1000 * k.id, "uint16")
    monkeypatch.setattr(m, "open_image", lambda href, tries=4: Band())
    monkeypatch.setattr(m, "_window", window)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    item = SimpleNamespace(scl="", swir="", green="", baseline="02.12")
    got = list(m.read_labels(item, lakes))
    assert [k.id for k, _ in got] == [1, 2, 3]


def test_the_same_look_counts_once():
    k = lake()
    for _ in range(2):
        k.add(full(k), 2020, "20200701T1")
    assert k.clear.max() == 1 and len(k.dates) == 1


def test_counters_do_not_wrap_around():
    k = lake()
    for i in range(300):
        k.add(full(k), 2020, f"look{i}")
    rows, maps = k.yearly()
    assert k.clear.max() == 300
    assert rows[0][2] == pytest.approx(k.zone.sum() * k.pixel_ha)


def test_hidden_pixels_are_remembered_as_hidden():
    k = lake()
    seen = full(k)
    seen[:, :10] = UNKNOWN
    k.add(seen, 2020, "a")
    k.yearly()
    assert (k.hidden[0] == ((seen == UNKNOWN) & k.zone)).all() and k.hidden.any()


def plan(monkeypatch, tmp_path, measured):
    monkeypatch.setattr(c, "CACHE", tmp_path)
    lakes = gpd.GeoDataFrame(dict(hylak_id=[7]), geometry=[box(540000, 5040000, 541000, 5041000)], crs=32635).to_crs(4326)
    frame = gpd.GeoSeries([box(*GRID["bounds"])], crs=32635).to_crs(4326).iloc[0]

    def find(boxes, years, months, max_cloud):
        measured.append(max_cloud)
        return pd.DataFrame([dict(id="x", tile="T", look="20200701T1", year=2020, month=7, cloud=1, geometry=frame, visual="",
                                  green="", swir="", scl="", baseline="02.12")])
    monkeypatch.setattr(m, "find", find)
    monkeypatch.setattr(m, "tile_grids", lambda items: {"T": GRID})
    monkeypatch.setattr(m, "ProcessPoolExecutor", m.ThreadPoolExecutor)
    monkeypatch.setattr(m, "read_labels", lambda item, lakes, tries=3: [(k, np.where(k.core, 1, 0).astype("uint8")) for k in lakes])
    return lakes


def test_changed_settings_are_not_answered_from_the_cache(monkeypatch, tmp_path):
    measured = []
    lakes = plan(monkeypatch, tmp_path, measured)
    assert m.run("t", lakes, 70, neighbours=lakes) == []
    assert m.run("t", lakes, 70, neighbours=lakes) == []
    assert measured == [70]
    with pytest.raises(m.StaleCache, match="max_cloud"):
        m.run("t", lakes, 50, neighbours=lakes)
    moved = lakes.assign(geometry=lakes.translate(0.001))
    with pytest.raises(m.StaleCache, match="lakes"):
        m.run("t", moved, 70, neighbours=lakes)


def test_a_cache_without_a_manifest_must_be_adopted(monkeypatch, tmp_path):
    lakes = plan(monkeypatch, tmp_path, [])
    m.run("t", lakes, 70, neighbours=lakes)
    (tmp_path / "t" / "manifest.json").unlink()
    with pytest.raises(m.StaleCache, match="adopt"):
        m.run("t", lakes, 70, neighbours=lakes)
    assert m.run("t", lakes, 70, neighbours=lakes, adopt=True) == []


def test_an_interrupted_write_leaves_the_old_file(tmp_path):
    from luciu.store import atomic
    path = tmp_path / "a.txt"
    path.write_text("old")
    with pytest.raises(RuntimeError):
        with atomic(path) as t:
            t.write_text("half")
            raise RuntimeError("power cut")
    assert path.read_text() == "old" and list(tmp_path.iterdir()) == [path]


def test_no_images_is_an_empty_table_not_a_crash(monkeypatch):
    monkeypatch.setattr(scenes, "_month", lambda *a: [])
    assert scenes.find([[0, 0, 1, 1]], [2016], [1], 50).empty


def test_a_bad_request_is_not_repeated(monkeypatch):
    calls = []

    class Session:
        def post(self, *a, **k):
            calls.append(1)
            return SimpleNamespace(ok=False, status_code=400, headers={}, text="bad box")
    monkeypatch.setattr(scenes.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="400"):
        scenes._post(Session(), {"datetime": "x"})
    assert len(calls) == 1


def test_ground_nobody_saw_is_not_lost_water():
    from luciu.explain import changed_area
    water = np.zeros((11, 1, 3), bool)
    water[:3] = True              # wet in the first summers
    hidden = np.zeros_like(water)
    hidden[-3:, 0, 0] = True      # clouds over the first pixel in the last summers
    assert changed_area(water, hidden, "shrinking").tolist() == [[False, True, True]]
    assert not changed_area(water, hidden, "growing").any()


def test_signed_addresses_stay_out_of_the_logs():
    from luciu.store import brief
    assert brief(OSError("'/vsicurl/https://a.net/b.tif?st=2025&sig=SECRET' not found")) == "OSError: '/vsicurl/https://a.net/b.tif not found"
