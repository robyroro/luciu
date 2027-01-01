"""Measures the drawn lakes with methods 2 and 3 from the same images, and with Landsat.

    python experiments/summer-3/measure.py sentinel
    python experiments/summer-3/measure.py landsat"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import sys
import time

import pandas as pd
import shapely

from luciu import catalog, check_landsat as ls, config as c, summer

HERE, TAG = Path(__file__).parent, "summer3_check"
# Romanian outlines the published table leaves out although two summers held over 1 ha; seen before, so they are no test
DRIED = [171165, 1349929, 1352128, 1352134, 1352364, 1352381, 1352734, 1352819, 1359237, 1359470, 1360532, 1360752, 1360869, 1361104]


def landsat(lakes, out):
    """check_landsat.run, region by region and for any country."""
    t0, near, jobs = time.time(), catalog.around(lakes), []
    for region, g in lakes.groupby("region"):
        images = ls.list_images([float(v) for v in g.total_bounds], c.YEARS)
        prints = images.geometry.to_numpy()
        images = images.drop(columns="geometry")
        for r in g.itertuples():
            epsg = 32600 + int((r.geometry.centroid.x + 180) // 6) + 1
            l, b, rr, t = r.geometry.bounds
            others = near.cx[l - .01:rr + .01, b - .01:t + .01]
            mine = images[shapely.contains(prints, r.geometry)].sort_values("cloud").groupby("year").head(ls.LOOKS)
            jobs.append((r.hylak_id, lakes[lakes.hylak_id == r.hylak_id].to_crs(epsg).geometry.iloc[0], list(others[others.hylak_id != r.hylak_id].to_crs(epsg).geometry), epsg, c.YEARS, mine))
        print(region, len(images), "images listed", f"{time.time() - t0:.0f}s", flush=True)
    rows = []
    with ProcessPoolExecutor(4) as pool:
        for n, f in enumerate(as_completed([pool.submit(ls.measure, j) for j in jobs]), 1):
            rows += f.result()
            if n % 20 == 0 or n == len(jobs):
                pd.DataFrame(rows, columns=["hylak_id", "year", "area_ha", "clear_looks", "unknown"]).to_parquet(out)
                print(f"{n}/{len(jobs)} lakes, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    drawn = pd.read_csv(HERE / "lakes.csv")[["hylak_id", "region"]]
    if sys.argv[1] == "sentinel":
        lakes = catalog.select(ids=list(drawn.hylak_id))
        raise SystemExit(bool(summer.run(TAG, lakes, neighbours=catalog.around(lakes), methods=(2, 3))))
    drawn = pd.concat([drawn, pd.DataFrame(dict(hylak_id=DRIED, region="romania"))])
    landsat(catalog.select(ids=list(drawn.hylak_id)).merge(drawn, on="hylak_id"), c.CACHE / "summer3_landsat.parquet")
