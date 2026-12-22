"""The same lakes measured with Landsat (other satellites, other processing, 30 m).

Used in two ways: as an independent check of the Sentinel-2 areas, and with --since 1985 to see
whether today's low levels happened before. Landsat 7 is only used until its scanner broke in 2003.
"""
import argparse
from calendar import monthrange
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import os
import time

import numpy as np
import pandas as pd
import rasterio
import requests
import shapely
from rasterio.vrt import WarpedVRT
from shapely.geometry import shape

from . import config as c
from .lakes import european_lakes
from .measure import GDAL, Lake, open_image
from .scenes import _post
from .water import UNKNOWN, WATER, mndwi

QA_BAD = 0b11111  # fill, dilated cloud, cirrus, cloud, shadow
PIXEL = 30
LOOKS = 7
BANDS = ("green", "swir16", "qa_pixel")


def _read(item, lake):
    out = []
    with rasterio.Env(**GDAL):
        for band in BANDS:
            with open_image(getattr(item, band)) as d, \
                    WarpedVRT(d, crs=f"EPSG:{lake.epsg}", transform=lake.transform, width=lake.w, height=lake.h) as v:
                out.append(v.read(1))
    g, s, qa = out
    scale = lambda x: np.clip(x * 0.0000275 - 0.2, 0, None)
    wet = (mndwi(scale(g), scale(s)) > 0) | (((qa & 128) > 0) & (scale(s) < 0.08))
    labels = wet.astype("uint8") * WATER
    shadow_only = ((qa & 0b1111) == 0) & ((qa & 0b10000) > 0) & wet
    labels[((qa & QA_BAD) > 0) & ~shadow_only] = UNKNOWN
    labels[g == 0] = UNKNOWN
    return labels


def _platforms(year):
    if year >= 2013:
        return ["landsat-8", "landsat-9"]
    return ["landsat-5", "landsat-7"] if 1999 <= year <= 2002 else ["landsat-5"] if year <= 2011 else ["landsat-7"]


def list_images(box, years, workers=3):
    """One search per month for the whole region, instead of one per lake: far fewer requests."""
    def month(ym):
        year, m = ym
        body = {"collections": ["landsat-c2-l2"], "bbox": box, "limit": 1000,
                "datetime": f"{year}-{m:02d}-01T00:00:00Z/{year}-{m:02d}-{monthrange(year, m)[1]}T23:59:59Z",
                "query": {"eo:cloud_cover": {"lt": 60}, "platform": {"in": _platforms(year)}},
                "fields": {"include": ["id", "geometry", "links", "assets.green.href", "assets.swir16.href",
                                       "assets.qa_pixel.href", "properties.datetime", "properties.eo:cloud_cover"]}}
        rows = []
        with requests.Session() as s:
            while body:
                page = _post(s, body)
                rows += [dict(year=year, date=f["properties"]["datetime"][:10].replace("-", ""),
                              cloud=f["properties"]["eo:cloud_cover"], geometry=shape(f["geometry"]),
                              **{k: f["assets"][k]["href"] for k in BANDS}) for f in page["features"]]
                nxt = [l for l in page.get("links", []) if l["rel"] == "next"]
                body = {**body, **nxt[0]["body"]} if nxt else None
        return rows
    with ThreadPoolExecutor(workers) as pool:
        return pd.DataFrame([r for part in pool.map(month, [(y, m) for y in years for m in c.MONTHS]) for r in part])


def measure(job):
    hid, polygon, others, epsg, years, table = job
    try:
        images = list(table.itertuples(index=False))
        lake = Lake(hid, polygon, others, dict(epsg=epsg, bounds=(0, 0, 0, 0)), PIXEL, years)
        with ThreadPoolExecutor(4) as pool:
            for item, labels in zip(images, pool.map(lambda i: _read(i, lake), images)):
                lake.add(labels, item.year, item.date)
        return lake.yearly()[0]
    except Exception as e:
        print(f"{hid}: {type(e).__name__} {str(e)[:100]}", flush=True)
        return []


def run(ids, out, since):
    t0 = time.time()
    lakes = european_lakes()
    chosen = lakes[lakes.hylak_id.isin(ids)]
    years = range(since, c.YEARS[-1] + 1)
    listing = out + ".images.pkl"
    if os.path.exists(listing):
        images = pd.read_pickle(listing)
    else:
        images = list_images([float(v) for v in chosen.total_bounds], years)
        images.to_pickle(listing)
    print(f"{len(images)} images listed in {time.time() - t0:.0f}s", flush=True)
    footprints = images.geometry.to_numpy()
    images = images.drop(columns="geometry")
    jobs = []
    for r in chosen.itertuples():
        epsg = 32600 + int((r.geometry.centroid.x + 180) // 6) + 1
        l, b, rr, t = r.geometry.bounds
        near = lakes.cx[l - .01:rr + .01, b - .01:t + .01].to_crs(epsg)
        others = list(near[near.hylak_id != r.hylak_id].geometry)
        mine = images[shapely.contains(footprints, r.geometry)].sort_values("cloud").groupby("year").head(LOOKS)
        jobs.append((r.hylak_id, near[near.hylak_id == r.hylak_id].geometry.iloc[0], others, epsg, years, mine))
    # results are written as they come, so a stopped run keeps what it has
    rows = []
    with ProcessPoolExecutor(4) as pool:
        for n, f in enumerate(as_completed([pool.submit(measure, j) for j in jobs]), 1):
            rows += f.result()
            if n % 20 == 0 or n == len(jobs):
                pd.DataFrame(rows, columns=["hylak_id", "year", "area_ha", "clear_looks", "unknown"]).to_parquet(out)
                print(f"{n}/{len(jobs)} lakes, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ids", help="comma separated ids or a text file with one id per line")
    p.add_argument("out")
    p.add_argument("--since", type=int, default=c.YEARS[0])
    a = p.parse_args()
    ids = open(a.ids).read().split() if a.ids.endswith(".txt") else a.ids.split(",")
    run([int(i) for i in ids], a.out, a.since)
