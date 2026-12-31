"""The blind check stays what it was when it was written down."""
import importlib.util
from pathlib import Path
import tomllib

import numpy as np
import pandas as pd
import pytest

from luciu import observe

HERE = Path(__file__).parents[1] / "experiments"


def script(path):
    spec = importlib.util.spec_from_file_location(path.stem + "_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_drawn_lakes_and_rules_have_not_been_touched():
    blind, pilot = (tomllib.loads((HERE / k / f"{k}.toml").read_text("utf-8")) for k in ("blind", "pilot"))
    lakes = pd.DataFrame(blind["lake"])
    assert len(lakes) == lakes.id.nunique() == 100 and (lakes.groupby(["belt", "size"]).size() == 5).all()
    assert not set(lakes.id) & {k["id"] for k in pilot["lake"]} and not lakes.label.str.contains("Romania|nan,").any()
    assert blind["rules"] == pilot["rules"] and observe.Rules(**blind["rules"]) == observe.Rules()
    assert blind["registered"]["methods"] == ["s2-month-4", "landsat-month-4"]


def test_a_draw_repeats_itself_and_takes_each_country_once():
    draw, rng = script(HERE / "blind" / "draw.py"), np.random.default_rng(1)
    n = 40_000
    lat = rng.uniform(-59, 71, n)
    table = pd.DataFrame(dict(hylak_id=np.arange(n), south=lat, north=lat, lake_area=10 ** rng.uniform(-1, 2, n), country=rng.choice([*"ABCDEFG", "Romania"], n)))
    a, b = draw.draw(table, used=[]), draw.draw(table.sample(frac=1, random_state=3), used=[])
    assert list(a.hylak_id) == list(b.hylak_id) and len(a) == 100 and "Romania" not in set(a.country)
    assert not a.duplicated(["belt", "size", "country"]).any()
    assert not set(a.hylak_id) & set(draw.draw(table, used=list(a.hylak_id)).hylak_id)


def test_the_comparison_refuses_another_method_and_survives_a_lake_without_water():
    landsat = script(HERE / "validation" / "landsat.py")
    table = lambda m: pd.DataFrame(dict(method_version=[m]))
    asked = dict(registered=dict(methods=["a", "b"]))
    landsat.registered(asked, table("a"), table("b"))
    landsat.registered({}, table("anything"))
    with pytest.raises(SystemExit):
        landsat.registered(asked, table("a"), table("c"))
    got = landsat.share(pd.DataFrame(dict(s2=[1.0, 0.0, 9.0], landsat=[0.0, 0.0, 10.0], usual=[0.0, 0.0, 10.0])))
    assert got.isna().tolist() == [True, True, False] and got[2] == -10
