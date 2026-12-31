"""Summer water area of any lake, anywhere: give an outline or a box, get one number per year.

    luciu lake.geojson
    luciu --box 27.28 45.24 27.40 45.33 --csv areas.csv --shores shores.geojson
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from . import config as c
from .analyse import analyse
from .catalog import tidy
from .export import outline
from .measure import (Lake, _process_item, _process_mosaic, assign_tiles, choose_looks, pixel_for, search_boxes,
                      tile_grids)
from .scenes import find


def measure(shapes, years=c.YEARS, months=c.MONTHS, max_cloud=c.MAX_TILE_CLOUD, threads=16, say=lambda s: None):
    """shapes: a GeoDataFrame of water outlines in any projection.

    Returns (summary, areas, shores): one row per shape with its trend, a table of hectares per shape and year,
    and the yearly shorelines. Rows keep the index of `shapes`."""
    lakes = gpd.GeoDataFrame(dict(hylak_id=range(len(shapes))), geometry=tidy(shapes).geometry.values, crs=4326)
    years = list(years)
    say(f"searching images for {len(lakes)} shape(s), {years[0]}-{years[-1]}")
    items = find(search_boxes(lakes, 1), years, months, max_cloud)
    if items.empty:
        raise RuntimeError("no usable images for these shapes")
    grids = tile_grids(items)
    lakes["home"], lakes["tiles"] = assign_tiles(lakes, grids)
    looks = choose_looks(lakes, items)
    if looks.empty:
        raise RuntimeError("no usable images for these shapes")

    objs = {}
    for home, group in lakes[lakes.home.notna()].groupby("home"):
        local = lakes.to_crs(grids[home]["epsg"])
        for i in group.hylak_id:
            near = local.geometry[local.intersects(local.geometry[i].buffer(c.BUFFER)) & (local.hylak_id != i)]
            objs[i] = Lake(i, local.geometry[i], list(near), grids[home], pixel_for(local.geometry[i]), years)

    by_place = {(k.tile, k.look): k for k in items.itertuples()}
    single, calls = {}, []
    for r in looks.itertuples():
        lake = lakes.loc[r.hylak_id]
        if len(lake.tiles) == 1:
            single.setdefault((lake.home, r.look), []).append((objs[r.hylak_id], r.year, r.look))
        else:
            parts = [by_place[t, r.look] for t in lake.tiles if (t, r.look) in by_place]
            calls.append((_process_mosaic, objs[r.hylak_id], r.year, r.look, parts))
    calls += [(_process_item, by_place[k], jobs) for k, jobs in single.items()]
    failed = 0
    with ThreadPoolExecutor(threads) as pool:
        for n, f in enumerate(as_completed([pool.submit(*k) for k in calls]), 1):
            try:
                f.result()
            except Exception as e:
                failed += 1
                say(f"skipped one image ({type(e).__name__})")
            if n % 25 == 0 or n == len(calls):
                say(f"read {n} of {len(calls)} images")
    if failed > 0.1 * len(calls):
        raise RuntimeError(f"{failed} of {len(calls)} images could not be read; try again later")

    rows, dates, shores = [], [], []
    for i, o in objs.items():
        r, maps = o.yearly()
        rows += r
        dates += o.dates
        for y, m in zip(years, maps):
            shores.append(dict(shape=shapes.index[i], year=y, geometry=outline(m, o.epsg, o.x0, o.y1, o.pixel, 10)))
    yearly = pd.DataFrame(rows, columns=["hylak_id", "year", "area_ha", "clear_looks", "unknown"])
    dates = pd.DataFrame(dates, columns=["hylak_id", "year", "date", "hidden", "area_ha"])
    full, areas = analyse(lakes, yearly, dates, years)
    summary = pd.DataFrame(dict(
        verdict=full.verdict, usual_ha=full.usual, change_pct_per_decade=full.change, change_low95=full.low,
        change_high95=full.high, p_value=full.p, smallest_ha=full.min_date_ha, smallest_on=full.min_date))
    summary.index = shapes.index
    areas = areas.reindex(range(len(shapes)))
    areas.index = shapes.index
    return summary, areas, shores


def _span(text):
    a, _, b = text.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main(argv=None):
    p = argparse.ArgumentParser(prog="luciu", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("file", nargs="?", help="outlines: GeoJSON, shapefile, GeoPackage")
    what.add_argument("--box", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"), help="count all water in this box, in degrees")
    p.add_argument("--years", type=_span, default=list(c.YEARS), help="default 2016-2026")
    p.add_argument("--months", type=_span, default=list(c.MONTHS), help="default 7-9; use 1-3 south of the equator")
    p.add_argument("--csv", help="write the areas here")
    p.add_argument("--shores", help="write the shoreline of every year here, as GeoJSON")
    a = p.parse_args(argv)
    shapes = gpd.read_file(a.file) if a.file else gpd.GeoDataFrame(geometry=[box(*a.box)], crs=4326)
    if shapes.crs is None:
        shapes = shapes.set_crs(4326)
    south = shapes.to_crs(4326).geometry.bounds.maxy.max() < 0
    if south and a.months == list(c.MONTHS):
        print("note: July to September is winter here; --months 1-3 measures the summer", file=sys.stderr)
    summary, areas, shores = measure(shapes, a.years, a.months, say=lambda s: print(s, file=sys.stderr, flush=True))
    for i in shapes.index:
        s = summary.loc[i]
        print(f"\nshape {i}" + (f": {s.verdict}, {s.change_pct_per_decade:+.1f}% per decade "
                                f"(95% interval {s.change_low95:+.1f} to {s.change_high95:+.1f})" if isinstance(s.verdict, str)
                                else ": too little open water or too few clear summers for a trend"))
        for y, v in areas.loc[i].items():
            print(f"  {y}  " + ("no clear images" if np.isnan(v) else f"{v:,.1f} ha"))
    if a.csv:
        summary.join(areas.round(2).add_prefix("ha_")).round(3).to_csv(a.csv, index_label="shape")
    if a.shores:
        with open(a.shores, "w", encoding="utf-8") as f:
            json.dump(dict(type="FeatureCollection", features=[
                dict(type="Feature", geometry=s["geometry"], properties=dict(shape=str(s["shape"]), year=s["year"])) for s in shores]), f)


if __name__ == "__main__":
    main()
