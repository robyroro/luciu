import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import MultiPolygon, Point, Polygon, box

from luciu import catalog, config as c, lakes as source
from luciu.measure import search_boxes


@pytest.fixture
def world(monkeypatch, tmp_path):
    """Five lakes in a file laid out like HydroLAKES."""
    rows = [(1, "Shared", "Kenya", "Africa", 1, 2.0, 5, box(34, -1, 34.1, -0.9)),
            (2, None, "Fiji", "Oceania", 2, 50.0, 5, box(179.9, -17, 180, -16.9)),
            (3, None, "Fiji", "Oceania", 1, 0.2, 5, box(-180, -17, -179.95, -16.9)),
            (4, None, "Romania", "Europe", 3, 9.0, 5, box(27, 45, 27.1, 45.1)),
            (5, None, "Romania", "Europe", 1, 0.5, 5, box(27.101, 45, 27.2, 45.1))]
    d = gpd.GeoDataFrame([r[:-1] for r in rows], columns=catalog.FIELDS, geometry=[r[-1] for r in rows], crs=4326)
    d.to_file(tmp_path / "hl.shp")
    monkeypatch.setattr(source, "SHP", tmp_path / "hl.shp")
    monkeypatch.setattr(c, "CACHE", tmp_path / "cache")


def ids(**f):
    return catalog.select(**f).hylak_id.tolist()


def test_filters_combine(world):
    assert ids(countries=["RO"]) == ids(countries=["romania"]) == [4, 5]
    assert ids(continents=["Europe"], min_km2=1) == [4]
    assert ids(max_km2=1) == [3, 5]
    assert ids(kinds=["reservoir"]) == [2]
    assert ids(ids=[5, 1]) == [1, 5]
    assert catalog.select(ids=[4]).waterbody_id[0] == "hydrolakes:4"


def test_bounds_across_the_180th_meridian(world):
    assert ids(bounds=(179, -18, -179, -16)) == [2, 3]
    assert ids(bounds=(20, 40, 30, 50)) == [4, 5]
    with pytest.raises(ValueError, match="west, south"):
        ids(bounds=(20, 50, 30, 40))


def test_wrong_names_are_errors_with_a_hint(world):
    with pytest.raises(ValueError, match="Kenya"):
        ids(countries=["Kenia"])
    with pytest.raises(ValueError, match="99"):
        ids(ids=[99])


def test_neighbours_are_found(world):
    assert catalog.around(catalog.select(ids=[4])).hylak_id.tolist() == [4, 5]


def test_outline_across_the_meridian_stays_in_one_piece():
    cut = MultiPolygon([box(179.9, 0, 180, 0.1), box(-180, 0, -179.9, 0.1)])
    g = catalog.tidy(gpd.GeoDataFrame(geometry=[cut], crs=4326)).geometry[0]
    assert g.bounds == pytest.approx((179.9, 0, 180.1, 0.1))
    assert catalog.beside(cut, 180).bounds == pytest.approx((179.9, 0, 180.1, 0.1))
    assert catalog.beside(box(-179.9, 0, -179.8, 1), 179.9).bounds == pytest.approx((180.1, 0, 180.2, 1))
    area = gpd.GeoSeries([g], crs=4326).to_crs(32601).area[0]
    assert area == pytest.approx(0.2 * 0.1 * 111_320 * 110_574, rel=0.01)
    boxes = search_boxes(gpd.GeoDataFrame(geometry=[g], crs=4326), 1)
    assert sorted(b[0] for b in boxes) == [-180, 179] and all(b[2] <= 180 for b in boxes)


def test_bad_outlines_are_refused_or_repaired():
    def tidy(g, crs=4326):
        return catalog.tidy(gpd.GeoDataFrame(geometry=[g], crs=crs)).geometry[0]
    bow = Polygon([(0, 0), (1, 1), (1, 0), (0, 1)])
    assert tidy(bow).is_valid and tidy(bow).area == pytest.approx(0.5)
    with pytest.raises(ValueError, match="polygon"):
        tidy(Point(0, 0))
    with pytest.raises(ValueError, match="empty"):
        tidy(Polygon())
    with pytest.raises(ValueError, match="globe"):
        tidy(box(540000, 5040000, 541000, 5041000))
    with pytest.raises(ValueError, match="no coordinate system"):
        tidy(box(0, 0, 1, 1), None)


def test_own_outlines_keep_their_id():
    a, b = box(0, 0, 1, 1), Polygon([(1, 1), (1, 0), (0, 0), (0, 1)])
    assert catalog.own_id(a) == catalog.own_id(b) != catalog.own_id(box(0, 0, 1, 2))


def test_images_are_found_on_both_sides_of_the_meridian():
    import pandas as pd
    from luciu.measure import choose_looks
    lakes = gpd.GeoDataFrame(dict(hylak_id=[1, 2], home=["A", "A"], tiles=[["A"], ["A"]]),
                             geometry=[box(179.9, 0, 180.1, 0.1), box(-179.5, 0, -179.4, 0.1)], crs=4326)
    frame = MultiPolygon([box(179.5, -1, 180, 1), box(-180, -1, -179, 1)])
    items = pd.DataFrame([dict(tile="A", look="x", year=2020, month=1, cloud=0, geometry=frame)])
    assert choose_looks(lakes, items).hylak_id.tolist() == [1, 2]
