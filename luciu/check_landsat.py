"""Independent check: the same lakes measured with Landsat 8/9 (other satellites, other processing, 30 m)."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import time

import numpy as np
import pandas as pd
import pystac_client
import rasterio
import rasterio.warp
from rasterio.vrt import WarpedVRT

from . import config as c
from .lakes import european_lakes
from .measure import GDAL, Lake, open_image
from .water import UNKNOWN, WATER, mndwi

QA_BAD = 0b11111  # fill, dilated cloud, cirrus, cloud, shadow
PIXEL = 30


def _read(item, lake):
    out = []
    with rasterio.Env(**GDAL):
        for band in ("green", "swir16", "qa_pixel"):
            with open_image(item.assets[band].href) as d, \
                    WarpedVRT(d, crs=f"EPSG:{lake.epsg}", transform=lake.transform, width=lake.w, height=lake.h) as v:
                out.append(v.read(1))
    g, s, qa = out
    scale = lambda x: np.clip(x * 0.0000275 - 0.2, 0, None)
    wet = mndwi(scale(g), scale(s)) > 0
    labels = wet.astype("uint8") * WATER
    shadow_only = ((qa & 0b1111) == 0) & ((qa & 0b10000) > 0) & wet
    labels[((qa & QA_BAD) > 0) & ~shadow_only] = UNKNOWN
    labels[g == 0] = UNKNOWN
    return labels


def measure(job):
    hid, shape, others, epsg = job
    try:
        lake = Lake(hid, shape, others, dict(epsg=epsg, bounds=(0, 0, 0, 0)), PIXEL)
        lon, lat = rasterio.warp.transform(epsg, 4326, [shape.representative_point().x], [shape.representative_point().y])
        api = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
        looks = []
        for year in c.YEARS:
            items = list(api.search(collections=["landsat-c2-l2"], datetime=f"{year}-07-01/{year}-09-30",
                                    intersects=dict(type="Point", coordinates=[lon[0], lat[0]]),
                                    query={"eo:cloud_cover": {"lt": 60}, "platform": {"in": ["landsat-8", "landsat-9"]}}).items())
            items.sort(key=lambda i: i.properties["eo:cloud_cover"])
            looks += [(year, i) for i in items[:7]]
        with ThreadPoolExecutor(6) as pool:
            for (year, item), labels in zip(looks, pool.map(lambda x: _read(x[1], lake), looks)):
                lake.add(labels, year, item.datetime.strftime("%Y%m%d"))
        return lake.yearly()[0]
    except Exception as e:
        print(f"{hid}: {type(e).__name__} {str(e)[:100]}", flush=True)
        return []


def run(ids, out):
    lakes = european_lakes()
    chosen = lakes[lakes.hylak_id.isin(ids)]
    jobs = []
    for r in chosen.itertuples():
        x = r.geometry.centroid.x
        epsg = 32600 + int((x + 180) // 6) + 1
        l, b, rr, t = r.geometry.bounds
        near = lakes.cx[l - .01:rr + .01, b - .01:t + .01].to_crs(epsg)
        others = list(near[near.hylak_id != r.hylak_id].geometry)
        jobs.append((r.hylak_id, near[near.hylak_id == r.hylak_id].geometry.iloc[0], others, epsg))
    t0 = time.time()
    with ProcessPoolExecutor(5) as pool:
        rows = [r for part in pool.map(measure, jobs) for r in part]
    pd.DataFrame(rows, columns=["hylak_id", "year", "area_ha", "clear_looks", "unknown"]).to_parquet(out)
    print(f"{len(chosen)} lakes in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ids", help="comma separated ids or a text file with one id per line")
    p.add_argument("out")
    a = p.parse_args()
    ids = open(a.ids).read().split() if a.ids.endswith(".txt") else a.ids.split(",")
    run([int(i) for i in ids], a.out)
