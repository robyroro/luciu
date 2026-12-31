"""Writes the open data tables and everything the web map needs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import shutil

import numpy as np
import pandas as pd
import rasterio.features
import shapely
from pyproj import Transformer
from rasterio import Affine
from shapely.geometry import shape

from . import config as c
from .analyse import run as analyse_country
from .lakes import country_lakes, european_lakes
from .explain import Maps, best_scenes, changed_ground
from .measure import assign_tiles
from .store import write_json

WEB = c.ROOT / "web" / "data"


@lru_cache
def to_degrees(epsg):
    return Transformer.from_crs(epsg, 4326, always_xy=True)


def outline(mask, epsg, x0, y1, p, tolerance):
    """Water map to a small polygon in degrees."""
    polys = [shape(g) for g, v in rasterio.features.shapes(mask.astype("uint8"), mask, 8, Affine(p, 0, x0, 0, -p, y1)) if v]
    if not polys:
        return None
    biggest = max(g.area for g in polys)
    kept = shapely.union_all([g for g in polys if g.area >= max(2000, biggest / 2000)] or polys)
    g = kept.buffer(0).simplify(tolerance)
    g = kept if g.is_empty else g
    g = shapely.transform(g, lambda xy: np.column_stack(to_degrees(epsg).transform(xy[:, 0], xy[:, 1])))
    digits = 5
    parts = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and not q.is_empty]
    return dict(type="MultiPolygon", coordinates=[
        [[[round(x, digits), round(y, digits)] for x, y in r.coords] for r in (q.exterior, *q.interiors)] for q in parts])


def pack(g):
    """Store an outline as steps between corners, in units of 0.00001 degrees: a third of the size."""
    if g is None:
        return None
    out = []
    for polygon in g["coordinates"]:
        rings = []
        for ring in polygon:
            k = np.rint(np.array(ring) * 1e5).astype(int)
            rings.append(np.vstack([k[:1], np.diff(k, axis=0)]).ravel().tolist())
        out.append(rings)
    return out


_maps = None


def _start(tag):
    global _maps
    _maps = Maps(tag)


def _lake_file(job):
    hid, box, pics, usual, past, detail, folder, known = job
    m, *place = _maps.get(hid)
    side = 100 * usual ** 0.5
    tolerance = min(max(side / detail, 10), 150)
    # a shoreline that hardly moved is stored once; later summers point back to it by position
    rings, kept = [], []
    for i, k in enumerate(m):
        if not known[i]:  # too few clear images: no area, so no shoreline either
            rings.append(None)
            continue
        twin = next((j for j in reversed(kept) if np.logical_xor(m[j], k).sum() <= 0.015 * max(m[j].sum(), 1)), None)
        if twin is not None:
            rings.append(twin)
            continue
        kept.append(i)
        rings.append(pack(outline(k, *place, tolerance)))
    write_json(folder / f"{hid}.json", dict(box=box, rings=rings, pics=pics, past=past), separators=(",", ":"))


def num(x, d=1):
    return None if x is None or pd.isna(x) else round(float(x), d)


def history():
    """Areas since 1985 from Landsat, for the lakes where they were measured."""
    files = sorted(c.CACHE.glob("history_*.parquet"))
    if not files:
        return {}
    h = pd.concat(map(pd.read_parquet, files)).drop_duplicates(["hylak_id", "year"])
    h.loc[(h.unknown > 0.05) | (h.clear_looks < 2), "area_ha"] = np.nan
    t = h.pivot(index="hylak_id", columns="year", values="area_ha")
    return {hid: [num(v) for v in r] for hid, r in t.iterrows()}


def record_low(series, recent=5):
    """Year of the lowest area since 1985, if it falls in the last summers and beats the earlier ones by 5%."""
    old, new = [v for v in series[:-len(c.YEARS)] if v is not None], [v for v in series[-recent:] if v is not None]
    if len(old) < 20 or not new or min(new) >= 0.95 * min(v for v in series[:-recent] if v is not None):
        return None
    return c.YEARS[-1] - recent + 1 + [v if v is not None else np.inf for v in series[-recent:]].index(min(new))


def export(code, tag, min_km2):
    full, table = analyse_country(code, tag, min_km2)
    items = pd.read_pickle(c.CACHE / tag / "items.pkl")
    grids = pd.read_pickle(c.CACHE / tag / "grids.pkl")
    homes = dict(zip(full.hylak_id, assign_tiles(full, grids)[0]))
    maps = Maps(tag)
    points = full.geometry.representative_point()
    scenes = best_scenes(tag, items, homes, dict(zip(full.hylak_id, points)))
    ground = changed_ground(maps, scenes, full)
    full["green_share"] = full.hylak_id.map(ground)

    shapes = WEB / "lakes"
    shapes.mkdir(parents=True, exist_ok=True)
    pictures = {k: dict(zip(g.year, g.id)) for k, g in scenes.groupby("hylak_id")}
    lakes, jobs, past = [], [], history()
    for r, pt in zip(full.itertuples(), points):
        if not r.valid:
            continue
        years = [num(v) for v in table.loc[r.hylak_id]]
        lakes.append(dict(
            id=r.hylak_id, c=code, n=r.name if isinstance(r.name, str) else None, near=r.near,
            x=round(pt.x, 4), y=round(pt.y, 4), k=r.kind, a=years, v=r.verdict, ch=num(r.change), lo=num(r.low), hi=num(r.high),
            u=num(r.usual), f=num(r.first), l=num(r.last), md=r.min_date if isinstance(r.min_date, str) else None,
            ma=num(r.min_date_ha), dry=list(map(int, r.dry_years)), g=num(r.green_share, 2),
            rec=record_low(past[r.hylak_id]) if r.hylak_id in past else None))
        jobs.append((r.hylak_id, [round(v, 4) for v in r.geometry.bounds],
                     [pictures.get(r.hylak_id, {}).get(y) for y in c.YEARS], r.usual, past.get(r.hylak_id), 120 if min_km2 < 1 or r.verdict in ("shrinking", "growing") else 60, shapes,
                     [v is not None for v in years]))
    with ProcessPoolExecutor(6, initializer=_start, initargs=(tag,)) as pool:
        list(pool.map(_lake_file, jobs, chunksize=8))
    (c.CACHE / "web").mkdir(exist_ok=True)
    (c.CACHE / "web" / f"{code}.json").write_text(json.dumps(lakes, ensure_ascii=False, separators=(",", ":")), "utf-8")

    out = c.OUT / "results"
    out.mkdir(exist_ok=True)
    v = full[full.valid]
    names = dict(hylak_id="hylak_id", name="name", near="nearest_settlement", kind="managed_as", usual="usual_ha",
                 first="mean_2016_2018_ha", last="mean_2024_2026_ha", change="change_pct_per_decade", low="change_low95",
                 high="change_high95", p="p_value", q="q_value", verdict="verdict", green_share="green_share_of_changed_area",
                 min_date="smallest_on", min_date_ha="smallest_ha")
    csv = v[list(names)].rename(columns=names).assign(country=code, lon=points.x.round(5), lat=points.y.round(5))
    csv.join(table.round(2).add_prefix("ha_"), on="hylak_id").round(3).sort_values("hylak_id").to_csv(
        out / f"{code}.csv", index=False, encoding="utf-8")
    full.to_parquet(c.CACHE / f"result_{code}.parquet")
    print(code, len(full), "outlines,", len(v), "measured,", v.verdict.value_counts().to_dict(), flush=True)


GROUPS = {"east": "BG,HR,GR,CY,EE,LV,LT", "central": "DE,AT,CZ,PL,SK,SI,HU,DK,IT,MT", "west": "ES,PT,FR,IE,BE,NL,LU", "north": "SE,FI"}


def join_eu(min_km2=1.0):
    """The EU map: every country's lakes over 1 km², Romania's included."""
    big = set(european_lakes().query("lake_area >= @min_km2").hylak_id)
    lakes, tables = [], []
    for code in c.EU:
        path = c.CACHE / "web" / f"{code}.json"
        if path.exists():
            lakes += [k for k in json.loads(path.read_text("utf-8")) if k["id"] in big]
            t = pd.read_csv(c.OUT / "results" / f"{code}.csv")
            tables.append(t[t.hylak_id.isin(big)])
    (WEB / "EU.json").write_text(json.dumps(lakes, ensure_ascii=False, separators=(",", ":")), "utf-8")
    pd.concat(tables).to_csv(WEB / "EU.csv", index=False, encoding="utf-8")
    print("EU", len(lakes), "lakes in", len(tables), "countries")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("what", help="RO, a group (east, central, west, north), or EU to join everything")
    a = p.parse_args()
    if a.what == "EU":
        join_eu()
    elif a.what in GROUPS:
        for country in GROUPS[a.what].split(","):
            if len(country_lakes(country, 1)):
                export(country, a.what, 1)
    else:
        export(a.what, a.what, 0.1)
        shutil.copy(c.CACHE / "web" / f"{a.what}.json", WEB)
        shutil.copy(c.OUT / "results" / f"{a.what}.csv", WEB)
