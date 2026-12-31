"""Names looked up lake by lake: what counts as the lake's own name, and what may be published under which licence."""
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from shapely.geometry import box

from test_blind import script

HERE = Path(__file__).parents[1] / "experiments" / "names"
c = script(HERE / "choose.py")
LAKE = SimpleNamespace(c="PT", geometry=box(0, 0, 1, 1))
WORLD = SimpleNamespace(c="W", geometry=box(0, 0, 1, 1))
WATER = dict(natural="water")


def test_words_that_name_no_lake():
    assert all(map(c.empty, ["Iaz", "VI. tó", "V.-tó", "Balta 3", "Lacul Mare", "Staw", "Barajul 2", "Lago"]))
    assert not any(map(c.empty, ["Iazul Dracului", "Lac de Montpezat", "Vrkoč", "Lacul Vârșolț", "Pogoria 3"]))


def test_the_water_wins_over_its_surroundings():
    points = {1: (8, dict(name="Iberia", natural="peninsula")), 2: (7, dict(WATER, name="Albufeira do Caia")), 3: (8, dict(name="Caia", water="river", natural="water"))}
    assert c.choose(LAKE, points, None, [], [])[:2] == ("Albufeira do Caia", "area")
    assert c.choose(LAKE, {3: points[3]}, None, [], [])[:2] == ("Caia", "river")
    assert c.choose(LAKE, {1: points[1]}, None, [], []) is None
    assert c.choose(LAKE, {4: (6, dict(WATER, name="Acumularea Cîndești", water="river"))}, None, [], [])[1] == "area"


def test_a_reservoir_is_not_called_after_its_river(monkeypatch):
    monkeypatch.setattr(c, "places", lambda code: pd.DataFrame(dict(name=["Drăgășani", "Olt"], lat=[.5, .5], lon=[.5, .5])))
    dam = pd.Series(dict(GDW_ID=5, RES_NAME=None, DAM_NAME="Dragasani", RIVER="Olt"))
    lake = SimpleNamespace(c="RO", geometry=LAKE.geometry)
    assert c.choose(lake, {1: (8, dict(WATER, name="Olt", water="reservoir"))}, dam, [], [], {"olt"}) == ("Drăgășani", "dam", "gdw:5")
    # but a lake that shares its river's name keeps it
    assert c.choose(lake, {1: (8, dict(WATER, name="Olt", water="lake"))}, dam, [], [], {"olt"})[1] == "area"


def test_part_of_a_lake_does_not_name_the_whole():
    small = {1: (2, dict(WATER, name="Golful Mic și Verde"))}
    assert c.choose(LAKE, small, None, [], []) is None
    corner = dict(name="Duży Hel", what="water", inside=True, touches=True)
    assert c.choose(LAKE, {}, None, [], [dict(corner, ref="osm:way/1")]) is None
    assert c.choose(LAKE, {}, None, [], [dict(corner, ref="osm:node/1")])[1] == "label"
    ponds = {k: (2, dict(WATER, name=n)) for k, n in enumerate(["Kanclerz", "Krakowski", "Kasztelan", "Artur"])}
    name, rule, _ = c.choose(LAKE, ponds, None, [], [])
    assert rule == "parts" and name.count(" / ") == 3 and name.endswith("…")


def test_world_lakes_take_nothing_from_openstreetmap():
    """They are published under CC BY, which OpenStreetMap's licence does not allow."""
    points = {1: (8, dict(WATER, name="Represa do Cajuru"))}
    near = [dict(name="Cajuru", ref="osm:way/1", what="water", inside=True, touches=True)]
    assert c.choose(WORLD, points, None, [], near) is None
    assert c.choose(WORLD, points, None, [("Lake Ohakuri", "Q1801028")], near) == ("Lake Ohakuri", "wikidata", "wikidata:Q1801028")


def test_every_published_name_says_where_it_comes_from():
    d = pd.read_csv(HERE / "found.csv")
    assert d.hylak_id.is_unique and d.name.str.strip().eq(d.name).all() and d.name.str.len().gt(1).all()
    assert d.source.str.match(r"(osm:(node/|way/|relation/)?\d+|gdw:\d+|wikidata:Q\d+)$").all()
    assert not d[d.country == "W"].source.str.startswith("osm").any() and not d.name.map(c.empty).any()


def test_new_names_change_nothing_else(tmp_path, monkeypatch):
    from luciu import names
    monkeypatch.setattr(names, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(names, "OUT", tmp_path)
    (tmp_path / "cache" / "web").mkdir(parents=True)
    (tmp_path / "results").mkdir()
    page, sheet, full = tmp_path / "cache/web/RO.json", tmp_path / "results/RO.csv", tmp_path / "cache/result_RO.parquet"
    page.write_text('[{"id":1,"n":null,"a":[1.50]},{"id":2,"n":"Vechi","a":[2.0]},{"id":3,"n":null,"a":[]}]', "utf-8")
    sheet.write_text("hylak_id,name,usual_ha,p\n1,,1.50,NA\n2,Vechi,2.0,\n3,,7,0.1\n", "utf-8")
    pd.DataFrame(dict(hylak_id=[1, 2, 3], name=[None, "Vechi", None], usual=[1.5, 2, 7])).to_parquet(full)
    assert names.refresh("RO", {1: "Nou, cu virgulă", 2: "Altul"}) == 1
    assert sheet.read_text("utf-8").splitlines() == ["hylak_id,name,usual_ha,p", '1,"Nou, cu virgulă",1.50,NA', "2,Vechi,2.0,", "3,,7,0.1"]
    assert '"n":"Vechi"' in page.read_text("utf-8") and '"id":3,"n":null' in page.read_text("utf-8")
    assert pd.read_parquet(full).name.fillna("").tolist() == ["Nou, cu virgulă", "Vechi", ""]
    assert names.refresh("RO", {1: "Nou, cu virgulă"}) == 0  # running it again does nothing
