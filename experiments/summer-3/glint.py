"""Pixels in doubt at the pilot lakes of other continents, where sun glint and black water were first found. Development, not a test.

    python experiments/summer-3/glint.py"""
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from shapely.strtree import STRtree  # noqa: F401  (loads shapely before the threads start)

from luciu import catalog, config as c, summer
from luciu.measure import Lake, tile_grids
from luciu.sensors import Sentinel2
from luciu.water import reflectance

HERE, MONTHS = Path(__file__).parent, 6


def main():
    o = pd.read_csv(c.ROOT / "web" / "data" / "world" / "observations-sentinel-2.csv")
    o = o[o.doubtful_looks > 0].sort_values(["waterbody_id", "observation_period"])
    picks = o.groupby("waterbody_id", group_keys=False).apply(lambda g: g.iloc[np.unique(np.linspace(0, len(g) - 1, MONTHS).astype(int))].assign(key=g.name))
    ids = [int(k.split(":")[1]) for k in picks.key.unique()]
    lakes = catalog.select(ids=ids).set_index("hylak_id")

    def one(job):
        h, period = job
        y, m = map(int, period.split("-"))
        outline = lakes.geometry[h]
        try:
            items = Sentinel2.search(list(outline.bounds), f"{period}-01", f"{period}-{monthrange(y, m)[1]}", 60)
            items = items[[g.contains(outline) for g in items.geometry]].sort_values("cloud").drop_duplicates("look").head(6)
            if items.empty:
                return []
            grids, out = tile_grids(items), []
            for i in items.itertuples():
                grid = grids[i.tile]
                lake = Lake(h, lakes.loc[[h]].to_crs(grid["epsg"]).geometry.iloc[0], [], grid, c.PIXEL, (), c.BUFFER)
                q, g, w, n = (x[0] for x in summer.read([i.quality, i.green, i.swir, i.swir.replace("_B11_", "_B8A_")], [lake]))
                labels, d = Sentinel2.judge(g, w, i.baseline, q)
                green, swir, nir = (reflectance(x, i.baseline) for x in (g, w, n))
                d &= lake.core
                if d.sum() / lake.core.sum() > .10:
                    out.append(dict(hylak_id=h, look=i.look, zenith=round(i.zenith), share=d.sum() / lake.core.sum(), green=np.median(green[d]), nir=np.median(nir[d]), swir=np.median(swir[d]),
                                    black=float(((green < .03) & (swir < .05))[d].mean()), **{f"left_{t}": float((d & (nir <= green + t)).sum() / lake.core.sum()) for t in (0, .01, .02, .03)}))
            return out
        except Exception as e:
            print(h, period, type(e).__name__, str(e)[:100])
            return []
    with ThreadPoolExecutor(3) as pool:          # the catalogue allows three searches at a time
        return pd.DataFrame([x for part in pool.map(one, list(zip([int(k.split(":")[1]) for k in picks.key], picks.observation_period))) for x in part])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    d = main().round(4)
    d.to_csv(HERE / "glint.csv", index=False, lineterminator="\n")
    pd.set_option("display.width", 200), pd.set_option("display.max_rows", 200)
    print(d.to_string())
