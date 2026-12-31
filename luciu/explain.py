"""What replaced the water? Checks whether the lost area is bare or green in the latest summer."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import shapely

from . import config as c
from .measure import GDAL, _window, open_image
from .water import reflectance

GREEN = 0.35  # NDVI above this is living plants


class Maps:
    """Yearly water maps saved by the measuring step."""

    def __init__(self, tag):
        self.tag, self.files, self.where = tag, {}, {}
        for f in sorted((c.CACHE / tag).glob("*.npz")):
            z = np.load(f)
            self.files[f.stem] = z
            for k in z.files:
                if k[0] == "g":
                    self.where[int(k[1:])] = f.stem

    def get(self, hid):
        z = self.files[self.where[hid]]
        n, h, w, epsg, x0, y1, pixel = z[f"g{hid}"]
        n, h, w = int(n), int(h), int(w)
        m = np.unpackbits(z[f"m{hid}"])[:n * h * w].reshape(n, h, w).astype(bool)
        return m, int(epsg), x0, y1, int(pixel)

    def hidden(self, hid):
        """Pixels no clear image showed, per summer. Runs from before 0.2 did not record them: then all False."""
        z = self.files[self.where[hid]]
        n, h, w = map(int, z[f"g{hid}"][:3])
        if f"u{hid}" not in z.files:
            return np.zeros((n, h, w), bool)
        return np.unpackbits(z[f"u{hid}"])[:n * h * w].reshape(n, h, w).astype(bool)


def changed_area(water, hidden, verdict):
    """Pixels that turned dry (or wet) between the first and the last three summers.
    A pixel nobody saw is not dry, so both ends need two summers in which it was seen."""
    early, late = water[:3].sum(0) >= 2, water[-3:].sum(0) >= 2
    seen = ((~hidden[:3]).sum(0) >= 2) & ((~hidden[-3:]).sum(0) >= 2)
    return (early & ~late if verdict == "shrinking" else late & ~early) & seen


class Frame:
    def __init__(self, shape, epsg, x0, y1, pixel):
        (self.h, self.w), self.epsg, self.x0, self.y1, self.pixel = shape, epsg, x0, y1, pixel


def best_scenes(tag, items, homes, spots):
    """The clearest image of each lake and summer, preferring mid-August."""
    dates = pd.concat([pd.read_parquet(f) for f in sorted((c.CACHE / tag).glob("*.dates.parquet"))])
    dates["home"] = dates.hylak_id.map(homes)
    day = pd.to_datetime(dates.date)
    dates["off"] = (day - pd.to_datetime(dates.year.astype(str) + "-08-20")).dt.days.abs()
    dates["score"] = dates.hidden * 1000 + dates.off / 10
    best = dates.sort_values("score").groupby(["hylak_id", "year"]).head(1)
    it = items.assign(date=items.look.str[:8])
    cols = ["tile", "date", "id", "green", "baseline", "geometry"]
    both = best.merge(it[cols], left_on=["home", "date"], right_on=["tile", "date"])
    # two satellites can pass on the same day, one of them seeing only a corner of the tile
    seen = shapely.contains(both.geometry.to_numpy(), both.hylak_id.map(spots).to_numpy())
    return both[seen].drop_duplicates(["hylak_id", "year"]).drop(columns="geometry")


def ndvi(row, frame):
    with rasterio.Env(**GDAL):
        bands = []
        for b in ("B04", "B08"):
            with open_image(row.green.replace("_B03_", f"_{b}_")) as d:
                bands.append(reflectance(_window(d, frame), row.baseline))
    red, nir = bands
    return (nir - red) / np.maximum(nir + red, 1e-3)


def changed_ground(maps, scenes, results, workers=12):
    """Share of the changed area that is green: lost pixels now, or gained pixels at the start."""
    want = results[results.valid & results.verdict.isin(["shrinking", "growing"])]
    last = {k: g.sort_values("year") for k, g in scenes.groupby("hylak_id")}

    def one(r):
        m, *place = maps.get(r.hylak_id)
        area = changed_area(m, maps.hidden(r.hylak_id), r.verdict)
        if area.sum() < 5 or r.hylak_id not in last:
            return r.hylak_id, np.nan
        g = last[r.hylak_id]
        row = next(g.iloc[[-1 if r.verdict == "shrinking" else 0]].itertuples())
        try:
            v = ndvi(row, Frame(m.shape[1:], *place))
        except Exception:
            return r.hylak_id, np.nan
        return r.hylak_id, float((v[area] > GREEN).mean())

    with ThreadPoolExecutor(workers) as pool:
        return dict(pool.map(one, want.itertuples()))
