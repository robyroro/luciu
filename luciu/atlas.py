"""Every lake in HydroLAKES as a dot for the web map, whether Luciu has measured it or not.

    python -m luciu.atlas        # writes web/data/atlas/, about a minute

This is the catalogue, not a measurement: where a lake lies, how large it was drawn (from images of around 2000 to 2010), its country and, if
HydroLAKES has one, its name. The world is cut into the 1,024 squares of map zoom 5, one file each, so a page loads only what it shows.
`large.bin` holds the lakes of at least LARGE km2 for views of whole continents, `names.json` those with a name, for the search box.

A file is a count n and then six columns, little-endian: id (n x uint32), x and y inside the square (n x uint16 each, 65536 to a side; in
large.bin inside the whole world, uint32 each), size (uint16, 8000 x log10 of hectares), country (uint8, position in index.json), flags (uint8:
1 a reservoir or controlled lake, 2 in the table of Romania, 4 in that of the EU, 8 measured monthly). Largest lake first."""
import json
import shutil

import numpy as np
import pandas as pd
import pyogrio

from . import catalog, config as c
from . import lakes as source
from .publish import WEB, iso2
from .store import now, write_json

SCHEMA, ZOOM, LARGE, SIDE = "luciu-atlas/1", 5, 10, 65536
RESERVOIR, IN_TABLE = 1, dict(RO=2, EU=4, W=8)


def mercator(lon, lat):
    """Position on the square web map, 0 to 1 from the west and from the north."""
    s = np.sin(np.radians(np.clip(lat, -85.05, 85.05)))
    return np.clip((np.asarray(lon) + 180) % 360 / 360, 0, 1 - 1e-12), np.clip(.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi), 0, 1 - 1e-12)


def pack(d, x, y, kind):
    """One file: `d` with hylak_id, size, code and mark, and its positions as whole numbers of type `kind`."""
    return b"".join([np.uint32(len(d)).tobytes(), d.hylak_id.to_numpy("<u4").tobytes(), np.asarray(x, kind).tobytes(), np.asarray(y, kind).tobytes(),
                     d["size"].to_numpy("<u2").tobytes(), d.code.to_numpy("u1").tobytes(), d["mark"].to_numpy("u1").tobytes()])


def middles(step=100_000):
    """A point inside every lake, in the order of the file."""
    n = pyogrio.read_info(source.SHP)["features"]
    parts = [pyogrio.read_dataframe(source.SHP, columns=["Hylak_id"], skip_features=k, max_features=step) for k in range(0, n, step)]
    return pd.concat(pd.DataFrame(dict(hylak_id=g.Hylak_id, lon=(p := g.geometry.representative_point()).x, lat=p.y)) for g in parts)


def table(lakes, measured):
    """`lakes`: rows of catalog.index() with lon and lat. `measured`: ids in each published table."""
    countries = sorted(set(lakes.country.dropna()))
    if len(countries) > 255:
        raise ValueError("more countries than one byte can tell apart")
    flags = np.where(lakes.lake_type > 1, RESERVOIR, 0)
    for k, ids in measured.items():
        flags = flags + np.where(lakes.hylak_id.isin(ids), IN_TABLE[k], 0)
    d = lakes.assign(code=lakes.country.map({n: i + 1 for i, n in enumerate(countries)}).fillna(0).astype(int), mark=flags,
                     size=np.rint(8000 * np.log10(100 * lakes.lake_area)).clip(0, 65535).astype(int))
    return d.sort_values(["lake_area", "hylak_id"], ascending=[False, True]), [None] + [iso2().get(n) or None for n in countries]


def write(d, countries, folder):
    new = folder.with_name(folder.name + ".new")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    x, y = mercator(d.lon, d.lat)
    big = (d.lake_area >= LARGE).to_numpy()
    (new / "large.bin").write_bytes(pack(d[big], x[big] * 2 ** 32, y[big] * 2 ** 32, "<u4"))
    n = 2 ** ZOOM
    for (i, j), rows in d.assign(i=(x * n).astype(int), j=(y * n).astype(int), px=x * n % 1 * SIDE, py=y * n % 1 * SIDE).groupby(["i", "j"], sort=False):
        (new / f"{i}-{j}.bin").write_bytes(pack(rows, rows.px, rows.py, "<u2"))
    named = d[d.lake_name.fillna("") != ""]
    write_json(new / "names.json", [[int(r.hylak_id), r.lake_name, round(r.lon, 4), round(r.lat, 4), round(100 * r.lake_area), int(r.code)] for r in named.itertuples()],
               separators=(",", ":"))
    write_json(new / "index.json", dict(schema=SCHEMA, created=now(), source="HydroLAKES 1.0, Messager et al. 2016, CC BY 4.0", lakes=len(d), named=len(named),
                                        zoom=ZOOM, large_km2=LARGE, countries=countries, files=sorted(f.stem for f in new.glob("*-*.bin"))), separators=(",", ":"))
    shutil.rmtree(folder, ignore_errors=True)
    new.rename(folder)


def published(web=WEB):
    got = {k: {r["id"] for r in json.loads((web / f"{k}.json").read_text("utf-8"))} for k in ("RO", "EU")}
    return {**got, "W": {r["id"] for r in json.loads((web / "world.json").read_text("utf-8"))["lakes"]}}


if __name__ == "__main__":
    d, countries = table(catalog.index().merge(middles(), on="hylak_id", validate="one_to_one"), published())
    write(d, countries, WEB / "atlas")
    size = sum(f.stat().st_size for f in (WEB / "atlas").iterdir())
    print(f"{len(d):,} lakes, {len(list((WEB / 'atlas').iterdir()))} files, {size / 1e6:.1f} MB")
