"""What are the pixels that s2-summer-2 cannot judge? Reads two more bands for Romanian lakes already looked at. Nothing here is a test.

    python experiments/summer-3/spectra.py"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from shapely.strtree import STRtree

from luciu import config as c, summer
from luciu.measure import Lake, assign_tiles
from luciu.sensors import BRIGHT, Sentinel2
from luciu.water import DRY, WATER, reflectance

HERE = Path(__file__).parent
LOOKS = 12


def lakes_to_see(s):
    t = s.groupby("hylak_id")[["doubtful", "looks"]].sum()
    worst = (t.doubtful / (t.doubtful + t.looks)).nlargest(24).index
    white = s.groupby("hylak_id").bright.max().nlargest(3).index
    calm = [1299, 14204, 171404]      # ordinary lakes and Nuntasi, which dries
    return list(dict.fromkeys([*worst, *white, *[i for i in calm if i in t.index]]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    s = pd.read_csv(HERE.parent / "summer-2" / "summers.csv")
    lakes = summer.published("RO")
    items, grids = pd.read_pickle(c.CACHE / "summer2_RO" / "plan.pkl")
    lakes["home"], lakes["tiles"] = assign_tiles(lakes, grids)
    lakes = lakes[lakes.hylak_id.isin(lakes_to_see(s))]
    jobs = []
    for r in lakes.itertuples():
        grid = grids[r.home]
        shape = lakes[lakes.hylak_id == r.hylak_id].to_crs(grid["epsg"]).geometry.iloc[0]
        lake = Lake(r.hylak_id, shape, [], grid, c.PIXEL, (), c.BUFFER)
        mine = items[(items.tile == r.home) & (items.cloud < 20)].sort_values("look")
        for i in mine.iloc[np.linspace(0, len(mine) - 1, LOOKS).astype(int)].itertuples():
            jobs.append((lake, i))

    def one(job):
        lake, i = job
        try:
            hrefs = [i.quality, i.green, i.swir, i.swir.replace("_B11_", "_B8A_"), i.green.replace("_B03_", "_B04_"), i.swir.replace("_B11_", "_B12_")]
            q, g, w, n, r, w2 = (x[0] for x in summer.read(hrefs, [lake]))
        except Exception as e:
            return [dict(hylak_id=lake.id, look=i.look, kind=f"error {type(e).__name__}", n=0)]
        labels, doubt = Sentinel2.judge(g, w, i.baseline, q)
        green, swir, nir, red, swir2 = (reflectance(x, i.baseline) for x in (g, w, n, r, w2))
        black = doubt & (green < .03) & (swir < .05)
        kinds = {"doubt, called water": doubt & ~black & (q == 6), "doubt, black": black, "white": labels == BRIGHT, "water": (labels == WATER), "dry": (labels == DRY) & ~doubt}
        flat, size = doubt & ~black & lake.core, lake.core.sum()
        out = [dict(hylak_id=lake.id, look=i.look, kind="whole image", n=int(size), share=float((doubt & lake.core).sum() / size),
                    **{f"left_{t}": float((black & lake.core).sum() + (flat & (nir <= green + t)).sum()) / size for t in (.01, .02, .03)})]
        for k, m in kinds.items():
            m = m & lake.core
            if m.sum():
                out.append(dict(hylak_id=lake.id, look=i.look, kind=k, n=int(m.sum()), share=m.sum() / lake.core.sum(), zenith=getattr(i, "zenith", np.nan), called_water=float((q[m] == 6).mean()),
                                **{b: float(np.median(x[m])) for b, x in (("green", green), ("red", red), ("nir", nir), ("swir", swir), ("swir2", swir2))}, green_over_nir=float((green[m] > nir[m]).mean())))
        return out
    with ThreadPoolExecutor(24) as pool:
        d = pd.DataFrame([x for part in pool.map(one, jobs) for x in part])
    d.round(4).to_csv(HERE / "spectra.csv", index=False, lineterminator="\n")
    return d


if __name__ == "__main__":
    d = main()
    w = pd.read_csv(c.ROOT / "web" / "data" / "RO.csv").set_index("hylak_id")
    pd.set_option("display.width", 220), pd.set_option("display.max_rows", 300)
    print(d.kind.value_counts().to_dict())
    k = ["share", "green", "red", "nir", "swir", "swir2", "green_over_nir"]
    print(d.groupby("kind")[k].median().round(3).to_string())
    t = d[d.kind.isin(["doubt, called water", "doubt, black", "white"]) & (d.share > .05)]
    g = t.groupby(["hylak_id", "kind"])
    print(g[k].median().round(3).assign(looks=g.size()).join(w[["name", "usual_ha"]]).to_string())
