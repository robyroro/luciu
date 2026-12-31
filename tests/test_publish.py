"""What the map is given: every month in its place, reasons kept, nothing invented."""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from luciu import anomaly, observations as obs, publish
from test_monthly import row


def experiment():
    lakes = gpd.GeoDataFrame([dict(hylak_id=1, waterbody_id="hydrolakes:1", lake_name=None, country="Turkey", continent="Asia", kind="lake", lake_area=1.0,
                                   geometry=box(30, 38, 30.1, 38.1))], crs=4326)
    rows = [row(f"{y}-07", 100.0 + y % 3) for y in range(2016, 2023)] + [row("2023-07", 20.0), row("2023-08", np.nan, obs.HIDDEN), row("2023-09", 0.0, obs.SINGLE)]
    return lakes, obs.table(rows)


def test_each_month_has_its_place_and_its_reason():
    lakes, months = experiment()
    w = publish.world(lakes, {1: dict(name="Test")}, months, anomaly.score(months), months.iloc[:0])
    k = w["lakes"][0]
    assert (w["first"], w["last"]) == ("2016-07", "2023-09") and len(k["a"]) == len(k["q"]) == len(k["e"]) == len(k["pics"]) == 87
    assert k["a"][-3:] == [20.0, None, 0.0] and k["q"][-3:] == "gc1" and k["e"][-3:] == "l--"  # 0 is an area, a hidden month is not
    assert k["c"] == "TR" and k["n"] == "Test" and k["v"] == "odd" and k["ls"] == [None] * 87 and k["yr"][-1] is None
    json.dumps(w, allow_nan=False)


def test_the_index_reads_years_from_the_files(tmp_path):
    pd.DataFrame(dict(hylak_id=[1], ha_2016=[1.0], ha_2027=[2.0])).to_csv(tmp_path / "RO.csv", index=False)
    assert publish.site_index(tmp_path)["RO"]["years"] == [2016, 2027]
    assert set(json.loads((tmp_path / "index.json").read_text())["areas"]) == {"RO"}


def test_country_codes_are_unique():
    codes = [v for v in publish.iso2().values() if v]
    assert len(publish.iso2()) == 183 and len(set(codes)) == len(codes) and publish.iso2()["Kenya"] == "KE"


@pytest.mark.skipif(not (publish.WEB / "index.json").exists(), reason="the website is not part of the package")
def test_published_page_and_its_index_agree():
    """The committed files, as the browser will read them."""
    site = json.loads((publish.WEB / "index.json").read_text("utf-8"))
    assert site["schema"] == publish.SITE
    for name, a in site["areas"].items():
        rows = json.loads((publish.WEB / a["rows"]).read_text("utf-8"))
        years = a["years"][1] - a["years"][0] + 1
        assert all((publish.WEB / f).exists() for f in a["files"])
        if a["period"] == "summer":
            assert len(rows) == a["lakes"] and all(len(k["a"]) == years for k in rows)
        else:
            for k in rows["lakes"]:
                assert len(k["a"]) == len(k["q"]) == len(k["e"]) == len(k["m"]) == len(k["ls"]) == len(k["pics"])
                assert all((v is not None) == (q in "g1") for v, q in zip(k["a"], k["q"])) and len(k["yr"]) == years
