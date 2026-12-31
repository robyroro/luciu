"""Every lake of the catalogue as a dot: nothing lost, nothing moved."""
import json

import numpy as np
import pandas as pd
import pytest

from luciu import atlas


def unpack(data, kind):
    n = int(np.frombuffer(data, "<u4", 1)[0])
    out, at = {}, 4
    for name, t in (("id", "<u4"), ("x", kind), ("y", kind), ("size", "<u2"), ("code", "u1"), ("mark", "u1")):
        out[name] = np.frombuffer(data, t, n, at)
        at += out[name].nbytes
    assert at == len(data)
    return pd.DataFrame(out)


def degrees(x, y):
    return x * 360 - 180, np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y))))


@pytest.fixture
def lakes():
    return pd.DataFrame(dict(hylak_id=[1, 2, 3, 4, 5], lake_name=["Big", None, "", "Ness", None], country=["Kenya", "Kenya", "Brazil", "Brazil", None],
                             lake_type=[1, 2, 3, 1, 1], lake_area=[5000.0, .1, 12.0, .5, 1.0], lon=[36.3, -179.999, 179.999, 0.0, -53.5], lat=[-.7, 66.1, -48.0, 57.3, 81.9]))


def test_every_lake_is_stored_once_and_where_it_lies(lakes, tmp_path):
    d, countries = atlas.table(lakes, dict(RO=set(), EU={4}, W={1}))
    atlas.write(d, countries, tmp_path / "atlas")
    index = json.loads((tmp_path / "atlas" / "index.json").read_text("utf-8"))
    assert index["lakes"] == 5 and index["named"] == 2 and countries == [None, "BR", "KE"]
    got = []
    for name in index["files"]:
        i, j = map(int, name.split("-"))
        c = unpack((tmp_path / "atlas" / f"{name}.bin").read_bytes(), "<u2")
        c["lon"], c["lat"] = degrees((i + c.x / 65536) / 32, (j + c.y / 65536) / 32)
        got.append(c)
    got = pd.concat(got).set_index("id").sort_index()
    want = lakes.set_index("hylak_id")
    assert list(got.index) == [1, 2, 3, 4, 5]
    assert np.abs(got.lon - want.lon).max() < 2e-4 and np.abs(got.lat - want.lat).max() < 2e-4   # about 20 m
    assert np.allclose(10 ** (got["size"] / 8000), 100 * want.lake_area, rtol=2e-4)
    assert [countries[k] for k in got.code] == ["KE", "KE", "BR", "BR", None] and list(got.mark) == [8, 1, 1, 4, 0]
    large = unpack((tmp_path / "atlas" / "large.bin").read_bytes(), "<u4")
    assert list(large.id) == [1, 3]  # from 10 km2, largest first
    assert [r[:2] for r in json.loads((tmp_path / "atlas" / "names.json").read_text("utf-8"))] == [[1, "Big"], [4, "Ness"]]


def test_the_published_atlas_is_complete():
    folder = atlas.WEB / "atlas"
    index = json.loads((folder / "index.json").read_text("utf-8"))
    ids = np.concatenate([unpack((folder / f"{f}.bin").read_bytes(), "<u2").id for f in index["files"]])
    assert len(ids) == len(np.unique(ids)) == index["lakes"] == json.loads((atlas.WEB / "index.json").read_text("utf-8"))["areas"]["W"]["atlas"]
    assert {f.stem for f in folder.glob("*-*.bin")} == set(index["files"])
    assert set().union(*atlas.published().values()) <= set(ids.tolist())
