import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from luciu import anywhere, measure as m


def test_shrinking_square_is_measured(monkeypatch):
    """A 1 km square lake loses one 20 m column of water a year; the last look of each month is all cloud."""
    grid = {"T": dict(epsg=32635, bounds=(500000, 4990200, 609800, 5100000))}
    lake = gpd.GeoDataFrame(geometry=[box(540000, 5040000, 541000, 5041000)], crs=32635, index=["mine"])
    frame = gpd.GeoSeries([box(*grid["T"]["bounds"])], crs=32635).to_crs(4326).iloc[0]
    items = pd.DataFrame([dict(tile="T", look=f"{y}{mo:02d}{d:02d}T1", year=y, month=mo, cloud=d, geometry=frame)
                          for y in range(2016, 2026) for mo in (7, 8, 9) for d in (1, 2, 3, 4)])

    def labels(item, lakes, tries=3):
        for k in lakes:
            out = np.where(k.core, 1, 0).astype("uint8")
            first = np.flatnonzero(k.core.any(axis=0))[0]
            out[:, first:first + item.year - 2016] = 0
            yield k, np.full_like(out, 255) if item.cloud == 3 else out

    monkeypatch.setattr(anywhere, "find", lambda *a: items)
    monkeypatch.setattr(anywhere, "tile_grids", lambda i: grid)
    monkeypatch.setattr(m, "read_labels", labels)
    summary, areas, shores = anywhere.measure(lake, range(2016, 2026))
    assert np.allclose(areas.loc["mine"], [100 - 2 * i for i in range(10)])
    assert summary.verdict["mine"] == "shrinking"
    assert len(shores) == 10 and shores[0]["shape"] == "mine"


def test_too_few_years_give_no_verdict(monkeypatch):
    assert anywhere._span("2018-2020") == [2018, 2019, 2020]
    assert anywhere._span("7") == [7]
