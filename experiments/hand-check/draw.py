"""Draws the images and points of the hand check and packs them for the people who label. See README.md.

    python experiments/hand-check/draw.py --practice  # ten images of other lakes, to learn the page with; not counted
    python experiments/hand-check/draw.py             # the real draw; refuses to run twice

What the method said about each point goes to data/cache/hand-check/key.parquet and must stay closed until both people are done.
Only its fingerprint is published before that, in draw.json."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import tomllib

import numpy as np
import pandas as pd
import rasterio
import requests
from PIL import Image
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from shapely.geometry import box

from luciu import catalog, config, rain
from luciu.measure import GDAL, Lake, open_image
from luciu.observe import SEARCHES, Rules, bbox, steady
from luciu.sensors import BRIGHT, MAX_ZENITH, Sentinel2, read_band
from luciu.store import write_json
from luciu.water import DRY, UNKNOWN, WATER, reflectance

HERE = Path(__file__).parent
SEED = 20270102
CONDITIONS = ("salty", "glinting", "turbid", "dry", "frozen")  # a lake goes to the first of these that one of its images shows
EACH, POINTS = 40, 6
YEARS = range(2017, 2026)
TRIES = 5            # random images looked at per lake
HIGH_SUN = 10        # and as many more, if there are, with the sun less than 35 degrees from overhead, because glint is rare
BATCH = 96           # lakes looked at before counting again
LIMIT = 60           # batches at most
WHITE = 0.25         # green reflectance above this is snow, ice or salt, if it is not cloud
BELTS = ((-60, -23.5), (-23.5, 23.5), (23.5, 40), (40, 55), (55, 72))
SIZES = ((.1, .5), (.5, 2), (2, 10), (10, 100))
SALT = ("Kazakhstan", "Australia", "Argentina", "Bolivia", "Chile", "Iran", "Turkey", "Algeria", "Tunisia", "Namibia", "Botswana",
        "South Africa", "Mongolia", "China", "United States of America", "Mexico")  # half of every batch: white lake beds are rare elsewhere
RULES = Rules()


# ---------- which lakes, which images ----------

def pool(table, used, seed):
    """Lakes in the order they are looked at: half spread evenly over five belts and four sizes, half from countries with salt lakes."""
    middle = (table.south + table.north) / 2
    free = table[~table.hylak_id.isin(used) & (table.country != "Romania") & (table.lake_area < 100)].sort_values("hylak_id")
    rng = np.random.default_rng(seed)
    cells = [free.index[(middle[free.index] >= s) & (middle[free.index] < n) & (free.lake_area >= lo) & (free.lake_area < hi)] for s, n in BELTS for lo, hi in SIZES]
    spread = np.stack([rng.choice(c, LIMIT * BATCH // 2 // len(cells), replace=False) for c in cells], axis=1).ravel()
    salt = [free.index[(free.country == k) & (middle[free.index].abs() < 55)] for k in SALT]
    picked = [rng.permutation(c)[:LIMIT * BATCH // 2 // len(salt)] for c in salt]
    dry = np.array([c[i] for i in range(max(map(len, picked))) for c in picked if i < len(c)])  # one country after the other; small ones run out first
    n = min(len(spread), len(dry))
    both = np.stack([spread[:n], dry[:n]], axis=1).ravel()
    return free.loc[pd.unique(both)]


def candidates(row, rng):
    """Random images of one random year that show the whole lake, whatever the cloud over the rest of the scene."""
    year = int(rng.choice(YEARS))
    with SEARCHES:
        d = Sentinel2.search(bbox(row.geometry), f"{year}-01-01", f"{year}-12-31", 60)
    frame = box(*row.geometry.buffer(0.01).bounds)
    d = d[[catalog.beside(g, row.geometry.centroid.x).contains(frame) for g in d.geometry]]
    d = d[d.zenith <= MAX_ZENITH].sort_values("id")
    d = d.iloc[rng.permutation(len(d))]
    return pd.concat([d[:TRIES], d[TRIES:][d[TRIES:].zenith < 35][:HIGH_SUN]])


def grid_of(row, near, item):
    """The lake on the image's own grid, as the monthly method has it. None when the lake runs over the edge."""
    with rasterio.Env(**GDAL), open_image(item.swir) as d:
        grid = dict(epsg=d.crs.to_epsg(), bounds=tuple(d.bounds))
    local = near.to_crs(grid["epsg"])
    shape = local.geometry[local.waterbody_id == row.waterbody_id].iloc[0]
    l, b, r, t = shape.buffer(700).bounds
    if l < grid["bounds"][0] or b < grid["bounds"][1] or r > grid["bounds"][2] or t > grid["bounds"][3]:
        return None
    others = [g for g in local.geometry[local.waterbody_id != row.waterbody_id] if g.distance(shape) <= RULES.buffer_m]
    return Lake(row.waterbody_id, shape, others, grid, 20, (), RULES.buffer_m)


def condition(green, red, nir, swir, scl, zenith, warm):
    """What makes an image difficult, from the pixels inside the outline. `warm()` is asked only when the lake is white."""
    white = ((scl == 11) | (green > WHITE)).mean()
    if white >= .25:
        t = warm()
        return None if t is None or 0 <= t <= 5 else "salty" if t > 5 else "frozen"
    wet = ((scl == 6) | (green > swir)).mean() >= .5
    spread = np.max([green, nir, swir], axis=0) - np.min([green, nir, swir], axis=0)
    if (scl == 6).mean() >= .5 and np.median(swir) >= .05 and np.median(spread) < .04 and zenith < 45:  # a mirror adds the same light to every band, and needs a high sun
        return "glinting"
    if wet and np.median(red) >= .08 and np.median(swir) < .05:
        return "turbid"
    return None if wet else "dry"


def temperature(row, when):
    """Mean air temperature of that month in degrees, from NASA POWER."""
    try:
        d = rain.monthly(row.geometry.centroid.x if row.geometry.centroid.x <= 180 else row.geometry.centroid.x - 360, row.geometry.centroid.y)
    except requests.RequestException:
        return None
    v = d.T2M[(d.year == int(when[:4])) & (d.month == int(when[5:7]))]
    return float(v.iloc[0]) if len(v) and np.isfinite(v.iloc[0]) else None


def look(row, near, seed, wanted=CONDITIONS):
    """The first image of each condition among the random ones of one lake: {condition: (image, lake grid, labels, facts)}."""
    rng, found = np.random.default_rng([seed, int(row.hylak_id)]), {}
    for item in steady(lambda: candidates(row, rng)).itertuples():
        if set(wanted) == {"glinting"} and item.zenith >= 45 or wanted[0] in found:
            continue
        lake = steady(lambda: grid_of(row, near, item))
        if lake is None or not lake.core.any():
            continue
        scl = steady(lambda: Sentinel2.quality(item, lake))
        hidden = float((Sentinel2.veil(scl)[lake.zone] == UNKNOWN).mean())
        if hidden > RULES.max_unknown:
            continue
        labels, doubt = steady(lambda: Sentinel2.labels(item, lake, scl))
        g, r, i, w = (reflectance(steady(lambda b=b: read_band(b, lake)), item.baseline)[lake.core] for b in (item.green, item.green.replace("_B03_", "_B04_"), item.swir.replace("_B11_", "_B8A_"), item.swir))
        name = condition(g, r, i, w, scl[lake.core], item.zenith, lambda: temperature(row, item.date))
        if name and name not in found:
            share, bright = float((doubt & (labels == DRY))[lake.core].mean()), float((labels == BRIGHT)[lake.core].mean())
            found[name] = (item, lake, labels, dict(hidden=hidden, doubt=share, bright=bright,
                                                    usable=bool(share <= RULES.max_conflict and bright <= RULES.max_bright)))
    return found


def gather(table, used, seed, each, limit, threads=24, say=print):
    """Batch after batch until every condition has `each` images. Within a batch the order of the pool decides, never the speed of the network."""
    order, kept, seen = pool(table, used, seed), {k: [] for k in CONDITIONS}, 0
    failed = []
    for n in range(limit):
        rows = order.iloc[n * BATCH:(n + 1) * BATCH]
        if rows.empty or all(len(v) >= each for v in kept.values()):
            break
        lakes = catalog.outlines(rows)
        near = catalog.around(lakes, 4 * RULES.buffer_m)
        tree = near.sindex

        wanted = tuple(k for k in CONDITIONS if len(kept[k]) < each)

        def one(r):
            try:
                return look(r, near.iloc[np.unique(np.r_[tree.query(r.geometry.buffer(.02)), np.flatnonzero(near.waterbody_id == r.waterbody_id)])], seed, wanted)
            except Exception as e:
                return e
        with ThreadPoolExecutor(threads) as pool_:
            results = list(pool_.map(one, lakes.itertuples()))
        for r, got in zip(lakes.itertuples(), results):
            if isinstance(got, Exception):
                failed.append(f"{r.hylak_id}: {type(got).__name__}")
                continue
            name = next((k for k in CONDITIONS if k in got and len(kept[k]) < each), None)
            if name:
                kept[name].append((r, *got[name]))
        seen += len(rows)
        say(f"{seen} lakes looked at, {len(failed)} failed:", {k: len(v) for k, v in kept.items()}, flush=True)
    return kept, seen, failed


# ---------- points ----------

def points(labels, zone, rng, n=POINTS):
    """Pixels to ask about: 2 to 4 where the method saw open water, the rest where it saw none. `share`: of the zone each one stands for."""
    wet, dry = zone & (labels == WATER), zone & np.isin(labels, (DRY, BRIGHT))
    a = int(rng.integers(2, n - 1))
    a = n if not dry.any() else 0 if not wet.any() else a
    a = min(a, int(wet.sum()))
    b = min(n - a, int(dry.sum()))
    rows, seen = [], wet.sum() + dry.sum()
    for name, mask, k in (("water", wet, a), ("other", dry, b)):
        if k:
            r, c = np.nonzero(mask)
            for i in rng.choice(len(r), k, replace=False):
                rows.append(dict(row=int(r[i]), col=int(c[i]), method=name, white=bool(labels[r[i], c[i]] == BRIGHT), share=float(mask.sum() / seen / k)))
    return [rows[i] for i in rng.permutation(len(rows))]


# ---------- pictures ----------

def bands(item, names, bounds, size=None):
    out = []
    with rasterio.Env(**GDAL):
        for b in names:
            with open_image(item.green.replace("_B03_", f"_{b}_")) as d:
                w = from_bounds(*bounds, d.transform)
                shape = size or (round(w.height), round(w.width))
                out.append(reflectance(d.read(1, window=w, out_shape=shape, boundless=True, fill_value=0, resampling=Resampling.average if size else Resampling.nearest), item.baseline))
    return np.stack(out, axis=-1)


def picture(x, top):
    """Brightened so that dark water still shows; `top` is one value for the whole image, so points can be compared."""
    return Image.fromarray((255 * np.clip(x / top, 0, 1) ** .6).round().astype("uint8"))


def pack(folder, code, item, lake, asked):
    """Overview and two close views per point. Natural colour and near infrared only: the band the method relies on is not shown."""
    left, top, right, bottom = lake.x0, lake.y1, lake.x0 + lake.zone.shape[1] * lake.pixel, lake.y1 - lake.zone.shape[0] * lake.pixel
    side = max(right - left, top - bottom, 1500) * 1.1
    cx, cy = (left + right) / 2, (top + bottom) / 2
    wide = steady(lambda: bands(item, ("B04", "B03", "B02"), (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2), (640, 640)))
    white = float(np.clip(np.percentile(wide[wide > 0], 99) if (wide > 0).any() else .3, .12, 1))
    picture(wide, white).save(folder / f"{code}.jpg", quality=88)
    out = []
    for n, p in enumerate(asked, 1):
        x, y = left + (p["col"] + .5) * lake.pixel, top - (p["row"] + .5) * lake.pixel
        near = steady(lambda: bands(item, ("B04", "B03", "B02", "B08"), (x - 410, y - 410, x + 410, y + 410)))  # 82 pixels of 10 m, the asked square in the middle
        for name, k in (("a", [0, 1, 2]), ("b", [3, 0, 1])):
            picture(near[..., k], white if name == "a" else max(white, float(np.percentile(near[..., 3], 99)))).resize((492, 492), Image.NEAREST).save(folder / f"{code}-{n}{name}.jpg", quality=90)
        out.append([round((x - (cx - side / 2)) / side, 4), round(((cy + side / 2) - y) / side, 4)])
    return dict(id=code, points=out, km=round(side / 1000, 2))


def used_lakes():
    out = set()
    for k in ("pilot", "blind"):
        out |= {l["id"] for l in tomllib.loads((HERE.parent / k / f"{k}.toml").read_text("utf-8"))["lake"]}
    return out


def build(kept, seed, folder, practice=False):
    """Writes the page with its pictures; returns the key, one row per point, which the page does not hold."""
    images = [(k, *x) for k in CONDITIONS for x in kept[k]]
    rng = np.random.default_rng(seed)
    images = [images[i] for i in rng.permutation(len(images))]
    shutil.copytree(HERE / "page", folder, dirs_exist_ok=True)
    (folder / "img").mkdir(exist_ok=True)
    key, work = [], []
    for n, (name, row, item, lake, labels, facts) in enumerate(images, 1):
        code, asked = f"{n:03d}", points(labels, lake.zone, rng)
        work.append((code, item, lake, asked))
        key += [dict(image=code, point=i, condition=name, waterbody_id=row.waterbody_id, country=row.country, scene=item.id, date=item.date, **p, **facts) for i, p in enumerate(asked, 1)]
    with ThreadPoolExecutor(12) as many:
        shown = list(many.map(lambda w: pack(folder / "img", *w), work))
    (folder / "images.js").write_text(f"window.PRACTICE = {json.dumps(practice)};\nwindow.IMAGES = {json.dumps(shown)};\n", "utf-8")
    return pd.DataFrame(key)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--practice", action="store_true")
    a = a.parse_args()
    t0, secret, release = time.time(), config.CACHE / "hand-check", config.CACHE.parent / "release"
    if a.practice:
        kept, seen, failed = gather(catalog.index(), used_lakes(), SEED + 2, 2, 2)
        build(kept, SEED + 2, release / "hand-check-practice", True)
        print(f"{seen} lakes, {time.time() - t0:.0f} s,", release / "hand-check-practice")
        raise SystemExit
    if (HERE / "draw.json").exists():
        raise SystemExit("already drawn; a second draw would allow choosing")
    kept, seen, failed = gather(catalog.index(), used_lakes(), SEED, EACH, LIMIT)
    key = build(kept, SEED, release / "hand-check")
    secret.mkdir(parents=True, exist_ok=True)
    key.to_parquet(secret / "key.parquet")
    write_json(HERE / "draw.json", dict(seed=SEED, drawn=time.strftime("%Y-%m-%d"), lakes_looked_at=seen, lakes_failed=len(failed), images={k: len(kept[k]) for k in CONDITIONS},
                                        points=len(key), key_sha256=hashlib.sha256((secret / "key.parquet").read_bytes()).hexdigest()), indent=1)
    print((HERE / "draw.json").read_text("utf-8"), f"{time.time() - t0:.0f} s", release / "hand-check", failed[:5])
