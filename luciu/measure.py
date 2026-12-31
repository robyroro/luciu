"""Reads the images and measures every lake, one map tile at a time.

Finished tiles are kept in data/cache, so an interrupted run continues where it stopped. The folder's manifest.json
records the settings; a run with other settings refuses to reuse it.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from math import ceil, floor
from threading import Lock
import time

import numpy as np
import pandas as pd
import planetary_computer
import rasterio
from scipy import ndimage
from rasterio.features import rasterize
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window
from shapely import union_all
from shapely.geometry import box
from shapely.strtree import STRtree

from . import catalog, config as c
from .lakes import HYDROLAKES, country_lakes, european_lakes
from .scenes import find
from .store import Job, StaleCache, atomic, outlines_digest
from .water import UNKNOWN, WATER, classify, lake_water, reflectance

GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
            GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_MULTIPLEX="YES", GDAL_HTTP_VERSION="2",
            GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_CONNECTTIMEOUT="15", GDAL_CACHEMAX=256,
            VSI_CACHE="TRUE", VSI_CACHE_SIZE="2000000", GDAL_INGESTED_BYTES_AT_OPEN="32768")
PROCESSES, THREADS = 5, 8
METHOD = "s2-summer-1"   # the published yearly method; changing how pixels are judged needs a new name
SOURCE = "sentinel-2-l2a, Microsoft Planetary Computer"


def open_image(href, tries=4):
    for i in range(tries):
        try:
            return rasterio.open(planetary_computer.sign(href))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


# ---------- planning ----------

def search_boxes(lakes, size=3):
    b = lakes.geometry.bounds
    cells = set()
    for r in b.itertuples():
        for x in range(floor(r.minx / size), floor(r.maxx / size) + 1):
            for y in range(floor(r.miny / size), floor(r.maxy / size) + 1):
                cells.add((x, y))
    cells = {((x * size + 180) % 360 - 180, y * size) for x, y in cells}  # outlines past the 180th meridian come back round
    return [[x, max(y, -90), min(x + size, 180), min(y + size, 90)] for x, y in sorted(cells)]


def tile_grids(items):
    def grid(row):
        with rasterio.Env(**GDAL), open_image(row.swir) as d:
            return row.tile, dict(epsg=d.crs.to_epsg(), bounds=tuple(d.bounds))
    with ThreadPoolExecutor(16) as pool:
        return dict(pool.map(grid, items.drop_duplicates("tile").itertuples()))


def assign_tiles(lakes, grids):
    """Home tile of each lake: the one holding it with most room to spare.
    Lakes larger than any single tile get every tile they touch."""
    by_zone = {}
    for name, g in grids.items():
        by_zone.setdefault(g["epsg"], []).append(name)
    best = [(-np.inf, None)] * len(lakes)
    touch = [[] for _ in range(len(lakes))]
    for epsg, names in by_zone.items():
        b = lakes.geometry.to_crs(epsg).bounds.to_numpy()
        for name in names:
            l, btm, r, t = grids[name]["bounds"]
            room = np.minimum.reduce([b[:, 0] - l, b[:, 1] - btm, r - b[:, 2], t - b[:, 3]]) - c.BUFFER
            w = np.minimum(b[:, 2], r) - np.maximum(b[:, 0], l)
            h = np.minimum(b[:, 3], t) - np.maximum(b[:, 1], btm)
            for i in np.flatnonzero((w > 0) & (h > 0)):
                touch[i].append((w[i] * h[i], name))
                if room[i] > best[i][0]:
                    best[i] = (room[i], name)
    home, tiles = [], []
    for (room, name), t in zip(best, touch):
        if room >= 0:
            home.append(name), tiles.append([name])
        else:
            t = [n for _, n in sorted(t, reverse=True)]
            home.append(t[0] if t else None), tiles.append(t)
    return home, tiles


def choose_looks(lakes, items):
    """The clearest images per lake and month, among those that show the whole lake."""
    out = []
    everywhere = {k: g for k, g in items.groupby("tile")}
    for lake in lakes.itertuples():
        if not lake.home:
            continue
        zone = box(*lake.geometry.bounds)
        groups = everywhere
        if zone.bounds[2] > 180:  # across the 180th meridian: bring the image outlines to the same side
            groups = {t: everywhere[t].assign(geometry=[catalog.beside(f, 180) for f in everywhere[t].geometry]) for t in lake.tiles}
        if len(lake.tiles) == 1:
            g = groups[lake.home]
            g = g[[f.contains(zone) for f in g.geometry]]
            looks = g[["year", "month", "look", "cloud"]]
        else:
            g = pd.concat([groups[t] for t in lake.tiles])
            rows = []
            for (y, m, look), k in g.groupby(["year", "month", "look"]):
                seen = union_all(k.geometry.to_list())
                if seen.intersection(lake.geometry).area >= 0.98 * lake.geometry.area:
                    rows.append((y, m, look, k.cloud.mean()))
            looks = pd.DataFrame(rows, columns=["year", "month", "look", "cloud"])
        looks = looks.sort_values("cloud").groupby(["year", "month"]).head(c.LOOKS_PER_MONTH)
        out += [(lake.hylak_id, l.year, l.look) for l in looks.itertuples()]
    return pd.DataFrame(out, columns=["hylak_id", "year", "look"])


# ---------- reading ----------

def pixel_for(shape):
    """20 m for almost every lake; coarser for the few giants, which would not fit in memory."""
    l, b, r, t = shape.bounds
    cells = (r - l) * (t - b) / c.PIXEL ** 2
    return c.PIXEL if cells < 3e6 else 2 * c.PIXEL if cells < 12e6 else 4 * c.PIXEL


class Lake:
    """Pixel grid, masks and running totals of one lake."""

    def __init__(self, hid, shape, others, grid, pixel=c.PIXEL, years=c.YEARS, buffer=c.BUFFER):
        left, bottom, right, top = shape.buffer(buffer).bounds
        gl, _, _, gt = grid["bounds"]
        p = self.pixel = pixel
        self.pixel_ha = p * p / 10_000
        self.x0, self.y1 = gl + floor((left - gl) / p) * p, gt - floor((gt - top) / p) * p
        self.w, self.h = ceil((right - self.x0) / p), ceil((self.y1 - bottom) / p)
        self.epsg, self.id = grid["epsg"], hid
        self.transform = rasterio.Affine(p, 0, self.x0, 0, -p, self.y1)
        size = (self.h, self.w)
        self.core = rasterize([shape], size, transform=self.transform).astype(bool)
        self.zone = rasterize([shape.buffer(buffer)], size, transform=self.transform).astype(bool)
        rim = self.zone & ~ndimage.binary_erosion(self.zone)
        if others:
            self.zone &= ~rasterize(others, size, transform=self.transform).astype(bool) | self.core
        self.rim = rim & self.zone  # water here may go on beyond what is counted
        self.years = list(years)
        n = len(self.years)
        self.wet, self.clear = np.zeros((n, *size), "uint8"), np.zeros((n, *size), "uint8")
        self.lock, self.dates, self.added = Lock(), [], set()
        self.hidden = None  # filled by yearly(): pixels no clear image ever showed

    def add(self, labels, year, look):
        """Count one look. Adding the same look again changes nothing."""
        seen = labels != UNKNOWN
        i = self.years.index(year)
        hidden = 1 - seen[self.zone].mean()
        area = np.nan
        if hidden <= c.MAX_UNKNOWN:
            area = lake_water(labels, self.zone, self.core).sum() * self.pixel_ha
        with self.lock:
            if (year, look) in self.added:
                return
            self.added.add((year, look))
            if self.clear.dtype == np.uint8 and len(self.added) > 255:  # 8 bits are enough for a few looks, not for hundreds
                self.wet, self.clear = self.wet.astype("uint32"), self.clear.astype("uint32")
            self.wet[i] += labels == WATER
            self.clear[i] += seen
            self.dates.append((self.id, year, look[:8], round(float(hidden), 4), area))

    def yearly(self):
        rows, maps = [], []
        self.hidden = (self.clear == 0) & self.zone
        for i, year in enumerate(self.years):
            clear, wet = self.clear[i], self.wet[i]
            m = np.where(2 * wet.astype("uint32") >= np.maximum(clear, 1), WATER, 0).astype("uint8")
            m[clear == 0] = UNKNOWN
            lake = lake_water(m, self.zone, self.core)
            unknown = float((clear[self.zone] == 0).mean())
            rows.append((self.id, year, lake.sum() * self.pixel_ha, float(np.median(clear[self.zone])), round(unknown, 4)))
            maps.append(lake)
        return rows, np.array(maps)


def _window(band, lake):
    """Lake-sized read, with blank pixels where the lake runs off the image."""
    p, scale = lake.pixel, lake.pixel / band.res[0]
    col, row = round((lake.x0 - band.bounds.left) / p), round((band.bounds.top - lake.y1) / p)
    n_col, n_row = int(band.width / scale), int(band.height / scale)
    c0, r0 = max(col, 0), max(row, 0)
    c1, r1 = min(col + lake.w, n_col), min(row + lake.h, n_row)
    out = np.zeros((lake.h, lake.w), band.dtypes[0])
    if c1 > c0 and r1 > r0:
        win = Window(c0 * scale, r0 * scale, (c1 - c0) * scale, (r1 - r0) * scale)
        part = band.read(1, window=win, out_shape=(r1 - r0, c1 - c0))
        out[r0 - row:r1 - row, c0 - col:c1 - col] = part
    return out


def _warped(band, lake):
    with WarpedVRT(band, crs=f"EPSG:{lake.epsg}", transform=lake.transform, width=lake.w, height=lake.h, nodata=0) as v:
        return v.read(1)


def read_labels(item, lakes, tries=3):
    """[(lake, labels)] in the order asked for. All or nothing: a retry starts from an empty list."""
    for attempt in range(tries):
        out = []
        try:
            with rasterio.Env(**GDAL), open_image(item.scl) as scl, open_image(item.swir) as swir, \
                    open_image(item.green) as green:
                for lake in lakes:
                    if scl.crs.to_epsg() == lake.epsg:
                        s, w, g = _window(scl, lake), _window(swir, lake), _window(green, lake)
                    else:
                        s, w, g = _warped(scl, lake), _warped(swir, lake), _warped(green, lake)
                    s = np.where((w == 0) | (g == 0), 0, s)
                    out.append((lake, classify(reflectance(g, item.baseline), reflectance(w, item.baseline), s)))
            return out
        except rasterio.errors.RasterioError:
            if attempt == tries - 1:
                raise
            time.sleep(2 ** attempt)


def _process_item(item, jobs):
    """jobs: list of (lake, year, look). Results are added only once the whole image was read."""
    done = list(read_labels(item, [j[0] for j in jobs]))
    for (got, labels), (lake, year, look) in zip(done, jobs, strict=True):
        if got is not lake:
            raise RuntimeError(f"image {look}: labels of lake {got.id} offered to lake {lake.id}")
        lake.add(labels, year, look)


def _process_mosaic(lake, year, look, items):
    full = np.full((lake.h, lake.w), UNKNOWN, "uint8")
    for item in items:
        [(_, labels)] = read_labels(item, [lake])
        full = np.where(full == UNKNOWN, labels, full)
    lake.add(full, year, look)


def measure_tile(tag, tile, lakes, looks, items, grid, neighbours):
    folder = c.CACHE / tag
    target = folder / f"{tile}.parquet"
    if target.exists():
        return tile, 0, 0
    folder.mkdir(parents=True, exist_ok=True)
    local = lakes.to_crs(grid["epsg"])
    near = neighbours.to_crs(grid["epsg"])
    tree = STRtree(near.geometry.values)
    objs = {}
    for r in local.itertuples():
        idx = tree.query(r.geometry.buffer(c.BUFFER))
        others = [near.geometry.iloc[i] for i in idx if near.hylak_id.iloc[i] != r.hylak_id]
        objs[r.hylak_id] = Lake(r.hylak_id, r.geometry, others, grid, pixel_for(r.geometry))
    single = set(lakes[lakes.tiles.map(len) == 1].hylak_id)
    by_look = {k: list(g.itertuples()) for k, g in items.groupby("look")}
    home_item = {i.look: i for i in items[items.tile == tile].itertuples()}
    calls = []
    for look, g in looks[looks.hylak_id.isin(single)].groupby("look"):
        calls.append((_process_item, home_item[look], [(objs[r.hylak_id], r.year, look) for r in g.itertuples()]))
    for r in looks[~looks.hylak_id.isin(single)].itertuples():
        wanted = set(lakes.set_index("hylak_id").tiles[r.hylak_id])
        calls.append((_process_mosaic, objs[r.hylak_id], r.year, r.look, [i for i in by_look[r.look] if i.tile in wanted]))
    failed = 0
    with ThreadPoolExecutor(THREADS) as pool:
        for f in as_completed([pool.submit(*k) for k in calls]):
            try:
                f.result()
            except Exception as e:
                failed += 1
                print(f"  {tile}: skipped one image ({type(e).__name__}: {str(e)[:90]})", flush=True)
    if calls and failed > 0.1 * len(calls):
        raise RuntimeError(f"{tile}: {failed} of {len(calls)} images failed")
    rows, dates, maps = [], [], {}
    for hid, o in objs.items():
        r, m = o.yearly()
        rows += r
        dates += o.dates
        maps[f"m{hid}"] = np.packbits(m)
        if o.hidden.any():
            maps[f"u{hid}"] = np.packbits(o.hidden)
        maps[f"g{hid}"] = np.array([*m.shape, o.epsg, o.x0, o.y1, o.pixel], float)
    with atomic(folder / f"{tile}.npz") as t:
        np.savez_compressed(t, **maps)
    with atomic(folder / f"{tile}.dates.parquet") as t:
        pd.DataFrame(dates, columns=["hylak_id", "year", "date", "hidden", "area_ha"]).to_parquet(t)
    with atomic(target) as t:  # last: its presence means the tile is done
        pd.DataFrame(rows, columns=["hylak_id", "year", "area_ha", "clear_looks", "unknown"]).to_parquet(t)
    return tile, len(calls), failed


def settings(lakes, max_cloud):
    """Everything that changes the numbers. Two runs may share a cache only if all of this is equal."""
    return dict(method=METHOD, source=SOURCE, outlines=HYDROLAKES, lakes=outlines_digest(lakes), years=list(c.YEARS), months=list(c.MONTHS),
                looks_per_month=c.LOOKS_PER_MONTH, max_cloud=max_cloud, pixel_m=c.PIXEL, buffer_m=c.BUFFER, max_unknown=c.MAX_UNKNOWN)


def run(tag, lakes, max_cloud=c.MAX_TILE_CLOUD, neighbours=None, adopt=False):
    t0 = time.time()
    folder = c.CACHE / tag
    job = Job(folder, settings(lakes, max_cloud), adopt)
    plan = folder / "items.pkl"
    if plan.exists():
        items = pd.read_pickle(plan)
    else:
        items = find(search_boxes(lakes), c.YEARS, c.MONTHS, max_cloud)
        with atomic(plan) as t:
            items.to_pickle(t)
    grid_file = folder / "grids.pkl"
    if grid_file.exists():
        grids = pd.read_pickle(grid_file)
    else:
        grids = tile_grids(items)
        with atomic(grid_file) as t:
            pd.to_pickle(grids, t)
    lakes = lakes.copy()
    lakes["home"], lakes["tiles"] = assign_tiles(lakes, grids)
    looks = choose_looks(lakes, items)
    print(f"{tag}: {len(lakes)} lakes, {len(items)} images listed, {len(looks)} lake looks, "
          f"{lakes.home.nunique()} tiles, planned in {time.time() - t0:.0f}s", flush=True)
    everything = european_lakes() if neighbours is None else neighbours
    jobs = []
    for tile, g in lakes.groupby("home"):
        used = {t for ts in g.tiles for t in ts}
        wanted = looks[looks.hylak_id.isin(g.hylak_id)]
        it = items[items.tile.isin(used) & items.look.isin(wanted.look)].drop(columns=["geometry", "visual"])
        l, b, r, t = g.total_bounds
        jobs.append((tag, tile, g, wanted, it, grids[tile], everything.cx[l - .05:r + .05, b - .05:t + .05]))
    jobs.sort(key=lambda j: -len(j[3]))
    with ProcessPoolExecutor(PROCESSES) as pool:
        futures = {pool.submit(measure_tile, *j): j[1] for j in jobs}
        for n, f in enumerate(as_completed(futures), 1):
            try:
                tile, calls, failed = f.result()
                if calls or tile not in job.data["tasks"]:  # a tile found in the cache keeps its first report
                    job.task(tile, status="done", images=calls, unreadable=failed)
                print(f"[{n}/{len(jobs)}] {tile} {calls} images, {failed} failed, {time.time() - t0:.0f}s", flush=True)
            except Exception as e:
                job.task(futures[f], status="failed", error=f"{type(e).__name__}: {e}"[:300])
                print(f"[{n}/{len(jobs)}] {futures[f]} FAILED {e}", flush=True)
    bad = job.finish()
    print(f"done in {time.time() - t0:.0f}s, {len(bad)} tiles failed {bad}", flush=True)
    return bad


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("countries", help="two-letter EU codes, or country names as in HydroLAKES, e.g. RO or ES,PT,FR or Kenya")
    p.add_argument("--min-km2", type=float, default=0.1)
    p.add_argument("--ids", help="comma separated HydroLAKES ids, for a quick trial")
    p.add_argument("--tag")
    p.add_argument("--max-cloud", type=int, default=c.MAX_TILE_CLOUD)
    p.add_argument("--adopt", action="store_true", help="accept a cache folder from before 0.2, which does not record its settings")
    a = p.parse_args()
    wanted = a.countries.split(",")
    europe = all(k in c.EU for k in wanted)
    lakes = pd.concat([country_lakes(k, a.min_km2) for k in wanted]) if europe else catalog.select(countries=wanted, min_km2=a.min_km2)
    lakes = lakes.reset_index(drop=True)
    if a.ids:
        lakes = lakes[lakes.hylak_id.isin([int(i) for i in a.ids.split(",")])].reset_index(drop=True)
    raise SystemExit(bool(run(a.tag or a.countries, lakes, a.max_cloud, None if europe else catalog.around(lakes), a.adopt)))


if __name__ == "__main__":
    main()
