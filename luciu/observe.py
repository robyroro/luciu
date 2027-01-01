"""Open water of chosen lakes month by month, resumable and extendable.

    python -m luciu.observe experiments/pilot/pilot.toml --estimate     # what it would cost
    python -m luciu.observe experiments/pilot/pilot.toml                # measure; run again to continue or to add new months

How a month is measured: the images are taken in order of cloud over the scene, but judged by what is hidden over the lake
itself, until three clear ones are found. The water index can take a full lake for dry ground when the water mirrors the sun or is
nearly black. So a look is not used when more than a tenth of the lake is "dry" to the index but darker than dry ground ever is, or
water to the provider's own classification with the flat spectrum of a mirror. Then the yearly method's rule applies: water is what was water in at least half of the
clear looks, connected to the known lake. (Method 5, `method = 5` in the experiment file, counts exactly half as half.) A month is left empty when more than 5% of the lake was never seen, when it was white
with snow, ice or salt, or when its clear looks contradict each other over more than a quarter of the lake."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
import json
from pathlib import Path
from threading import Lock, Semaphore
import time
import tomllib

import numpy as np
import pandas as pd
import rasterio
import shapely

from . import catalog, config as c
from . import observations as obs
from .lakes import HYDROLAKES
from .measure import Lake, assign_tiles, pixel_for, tile_grids
from .sensors import BRIGHT, CURRENT, MAX_ZENITH, METHODS, SENSORS, Damaged
from .store import Job, brief, fingerprint, now, outlines_digest, write_json
from .water import DRY, UNKNOWN, WATER, lake_water

LATENCY = 7               # days after the end of a month before its images are expected to be complete
SEARCHES = Semaphore(3)   # the catalogue is shared; never more than three questions at once


@dataclass(frozen=True)
class Rules:
    """Everything that changes a monthly number, besides the method itself."""
    looks: int = 3            # clear images wanted per month
    candidates: int = 6       # images inspected at most
    max_cloud: float = 80     # % of the whole scene
    max_unknown: float = c.MAX_UNKNOWN
    max_bright: float = 0.05     # share of the outline that is white: snow, ice or salt
    max_conflict: float = 0.10   # share of the known outline the index calls dry against other evidence, in one look
    max_disagreement: float = 0.25  # share of the known outline that is water in one look of the month and dry in another
    max_zenith: float = MAX_ZENITH
    buffer_m: int = c.BUFFER


# ---------- one month ----------

def majority(stack, tie=WATER):
    """(water map, clear looks per pixel, white pixels) from labels of several looks. `tie`: what a pixel is that was water in exactly half."""
    stack = np.asarray(stack)
    clear = ((stack != UNKNOWN) & (stack != BRIGHT)).sum(axis=0)
    wet, white = (stack == WATER).sum(axis=0), (stack == BRIGHT).sum(axis=0)
    out = np.where(2 * wet > clear, WATER, np.where(2 * wet == clear, tie, DRY)).astype("uint8")
    out[clear == 0] = UNKNOWN
    return out, clear, white > clear


def patch(parts):
    """One pass over several image tiles becomes one picture; the first tile that saw a pixel wins."""
    out = parts[0]
    for p in parts[1:]:
        out = np.where(out == UNKNOWN, p, out)
    return out


def looks_of(items, outline, rules):
    """Passes that show the lake, clearest scene first: [(look, [images])]."""
    out = []
    for look, g in items[~(items.zenith > rules.max_zenith)].groupby("look"):
        frames = [catalog.beside(f, outline.centroid.x) for f in g.geometry]
        seen = shapely.union_all(frames).intersection(outline).area
        if seen >= 0.98 * outline.area:
            out.append((g.cloud.mean(), look, list(g.itertuples())))
    return [(look, g) for _, look, g in sorted(out, key=lambda x: x[:2])]


def observe_month(lake, outline, items, sensor, rules):
    """Measured fields of one month. `items`: this month's images of the tiles the lake lies on."""
    looks = looks_of(items, outline, rules)
    base = dict(candidate_count=len(looks), scene_ids=[], observation_dates=[], valid_observation_count=0, median_clear_looks=0.0,
                unknown_pixel_fraction=1.0, data_coverage=0.0, doubtful_looks=0)
    if not looks:
        return dict(base, quality_status=obs.NO_IMAGE)
    best, stack, conflicts, partly = [], [], [], []

    def use(parts, raw):
        """Read the bands and keep the look, unless the two ways of seeing water contradict each other."""
        seen = [sensor.labels(i, lake, q) for i, q in zip(parts, raw)]
        labels = patch([s for s, _ in seen])
        inside = lake.core if lake.core.any() else lake.zone  # not the rim: a shaded slope is as dark as black water
        share = float((np.any([a for _, a in seen], axis=0) & (labels == DRY))[inside].mean())
        if share > rules.max_conflict:
            base["doubtful_looks"] += 1
        else:
            best.append(parts), stack.append(labels), conflicts.append(share)

    for n, (_, parts) in enumerate(looks[:rules.candidates]):
        try:
            raw = [sensor.quality(i, lake) for i in parts]
            hidden = (patch([sensor.veil(q) for q in raw])[lake.zone] == UNKNOWN).mean()
            if hidden <= rules.max_unknown:
                use(parts, raw)
            elif hidden < 0.5:
                partly.append((hidden, n, parts, raw))
        except Damaged:
            continue
        if len(best) == rules.looks:
            break
    for _, _, parts, raw in sorted(partly, key=lambda k: k[:2]):  # gaps in one image may be filled by another
        if len(best) == rules.looks:
            break
        try:
            use(parts, raw)
        except Damaged:
            continue
    if not best:
        return dict(base, quality_status=obs.CONFLICT if base["doubtful_looks"] else obs.HIDDEN)
    _, clear, white = majority(stack)
    areas = [lake_water(k, lake.zone, lake.core).sum() * lake.pixel_ha for k in stack
             if np.isin(k[lake.zone], (UNKNOWN, BRIGHT)).mean() <= rules.max_unknown]
    unknown, bright = float((clear[lake.zone] == 0).mean()), float(white[lake.core].mean()) if lake.core.any() else 0.0
    typical = float(np.median(clear[lake.zone]))
    torn = float((np.any([k == WATER for k in stack], axis=0) & np.any([k == DRY for k in stack], axis=0))[lake.core].mean()) if lake.core.any() else 0.0
    out = dict(base, scene_ids=[i.id for parts in best for i in parts], observation_dates=sorted({parts[0].date for parts in best}),
               valid_observation_count=len(areas), median_clear_looks=typical, unknown_pixel_fraction=round(unknown, 4),
               data_coverage=round(1 - unknown, 4), bright_fraction=round(bright, 4),
               conflict_fraction=round(max(conflicts), 4), look_disagreement_fraction=round(torn, 4))
    if bright > rules.max_bright:
        return dict(out, quality_status=obs.BRIGHT)
    if unknown > rules.max_unknown:
        return dict(out, quality_status=obs.HIDDEN)
    if torn > rules.max_disagreement:
        return dict(out, quality_status=obs.CONFLICT)
    counted = np.mean([lake_water(majority(stack, t)[0], lake.zone, lake.core) for t in sensor.ties], axis=0)
    return dict(out, open_water_area_ha=round(float(counted.sum() * lake.pixel_ha), 4),
                rim_water_fraction=round(float(counted[lake.rim].mean()), 4) if lake.rim.any() else np.nan,
                smallest_look_ha=min(areas, default=np.nan), largest_look_ha=max(areas, default=np.nan),
                quality_status=obs.GOOD if typical >= 2 else obs.SINGLE)


# ---------- many lakes, many months ----------

def steady(work, tries=3):
    """Repeat after a dropped connection; whatever the failed try had gathered is thrown away."""
    for i in range(tries):
        try:
            return work()
        except rasterio.errors.RasterioError:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def over(year, m, today):
    return date(year + m // 12, m % 12 + 1, 1) + timedelta(days=LATENCY) <= today


def place(row, near, sensor, rules):
    """The lake's pixel grid and the image tiles it needs. Settled once per lake, so every month uses the same grid."""
    one = near[near.waterbody_id == row.waterbody_id]
    if sensor.name == "sentinel-2":
        with SEARCHES:
            items = sensor.search(bbox(row.geometry), "2020-01-01", "2020-12-31", 100)
        if items.empty:
            raise RuntimeError("no images of this place in 2020")
        grids = tile_grids(items)
        [home], [tiles] = assign_tiles(one, grids)
        grid = grids[home]
        pixel = max(sensor.pixel, pixel_for(one.geometry.to_crs(grid["epsg"]).iloc[0]))
    else:
        x, y = row.geometry.centroid.coords[0]
        zone = int((x + 180) % 360 // 6) + 1
        tiles, pixel, grid = None, sensor.pixel, dict(epsg=(32600 if y >= 0 else 32700) + zone, bounds=(0, 0, 0, 0))
    local = near.to_crs(grid["epsg"])
    shape = local.geometry[local.waterbody_id == row.waterbody_id].iloc[0]
    others = [g for g in local.geometry[local.waterbody_id != row.waterbody_id] if g.distance(shape) <= rules.buffer_m]
    lake = Lake(row.waterbody_id, shape, others, grid, pixel, (), rules.buffer_m)
    return lake, tiles


def bbox(outline):
    w, s, e, n = outline.bounds
    if e > 180:  # across the 180th meridian: the side with more of the lake finds the same images
        w, e = (w, 180) if 180 - w > e - 180 else (-180, e - 360)
    return [w, s, e, n]


def cell_path(folder, sensor, body, year):
    return folder / "cells" / sensor.cells / f"{body.replace(':', '-')}_{year}.json"


def measure_year(folder, row, ready, sensor, rules, year, months, mark, today):
    """One lake and year. Months already measured under the same settings are kept; the rest are added."""
    path = cell_path(folder, sensor, row.waterbody_id, year)
    old = json.loads(path.read_text("utf-8")) if path.exists() else {}
    rows = {r["observation_period"]: r for r in old.get("rows", []) if r["quality_status"] != obs.FAILED} if old.get("settings") == mark else {}
    todo = [m for m in months if over(year, m, today) and f"{year}-{m:02d}" not in rows]
    if not todo:
        return dict(measured=0, failed=0, kept=len(rows))
    lake, tiles = ready
    with SEARCHES:
        items = sensor.search(bbox(row.geometry), f"{year}-{todo[0]:02d}-01", obs.month(year, todo[-1])["period_end"], rules.max_cloud)
    if tiles:
        items = items[items.tile.isin(tiles)]
    failed = 0
    for m in todo:
        mine = items[items.date.str[5:7] == f"{m:02d}"]
        try:
            got = steady(lambda: observe_month(lake, row.geometry, mine, sensor, rules))
        except Exception as e:
            failed, got = failed + 1, dict(quality_status=obs.FAILED, candidate_count=len(mine), error=brief(e))
        rows[f"{year}-{m:02d}"] = dict(got, **obs.month(year, m), waterbody_id=row.waterbody_id, sensor=sensor.name, spatial_resolution_m=lake.pixel,
                                       method_version=sensor.method, outline_source=row.outline_source, settings=mark, processing_timestamp=now())
    write_json(path, dict(settings=mark, rows=[rows[k] for k in sorted(rows)]))
    return dict(measured=len(todo) - failed, failed=failed, kept=len(rows) - len(todo))


def rules_for(row, rules):
    """A lake may ask for a wider buffer than the others."""
    wide = getattr(row, "buffer_m", None)
    return rules if wide is None or np.isnan(wide) else replace(rules, buffer_m=int(wide))


def mark_of(row, near, sensor, rules):
    """Fingerprint of everything that shaped a lake's numbers: method, rules, its outline and those of its neighbours."""
    touching = near[near.intersects(row.geometry.buffer(max(0.01, 2 * rules.buffer_m / catalog.METRES_PER_DEGREE)))]
    return fingerprint(dict(method=sensor.method, collection=sensor.collection, rules=asdict(rules), outlines=outlines_digest(touching),
                            body=row.waterbody_id, source=row.outline_source))


def run(folder, lakes, near, years, months=range(1, 13), sensor="sentinel-2", rules=Rules(), threads=24, today=None, say=print, method=CURRENT):
    """lakes, near: from catalog.select and catalog.around. Returns the observation table of everything asked for."""
    t0, sensor, today = time.time(), METHODS[method][sensor], today or date.today()
    years, months, folder = list(years), sorted(months), Path(folder)
    near = near if "waterbody_id" in near else near.assign(waterbody_id=near.index.astype(str))
    lakes = lakes if "outline_source" in lakes else lakes.assign(outline_source=HYDROLAKES)
    job = Job(folder / "runs" / sensor.method, dict(kind="monthly", sensor=sensor.name, method=sensor.method))
    ready, own = {}, {r.waterbody_id: rules_for(r, rules) for r in lakes.itertuples()}
    marks = {r.waterbody_id: mark_of(r, near, sensor, own[r.waterbody_id]) for r in lakes.itertuples()}
    locks = {b: Lock() for b in marks}

    def one(r, year):
        with locks[r.waterbody_id]:
            if r.waterbody_id not in ready:
                ready[r.waterbody_id] = steady(lambda: place(r, near, sensor, own[r.waterbody_id]))
        return measure_year(folder, r, ready[r.waterbody_id], sensor, own[r.waterbody_id], year, months, marks[r.waterbody_id], today)

    # newest years first, lake after lake, so a stopped run holds complete recent years
    calls = [(r, y) for y in sorted(years, reverse=True) for r in lakes.itertuples()]
    with ThreadPoolExecutor(threads) as pool:
        futures = {pool.submit(one, *k): k for k in calls}
        for n, f in enumerate(as_completed(futures), 1):
            r, year = futures[f]
            name = f"{r.waterbody_id} {year}"
            try:
                got = f.result()
                job.task(name, status="failed" if got["failed"] else "done", **{k: v for k, v in got.items() if k != "failed"}, months_failed=got["failed"])
            except Exception as e:
                job.task(name, status="failed", error=brief(e))
            if n % 20 == 0 or n == len(calls):
                say(f"{n}/{len(calls)} lake-years, {time.time() - t0:.0f}s")
    bad = job.finish()
    if bad:
        say(f"incomplete: {len(bad)} lake-years need another run ({', '.join(bad[:5])}{'...' if len(bad) > 5 else ''})")
    return collect(folder, lakes.waterbody_id, years, months, sensor.name, marks, method)


def collect(folder, bodies, years, months, sensor="sentinel-2", marks=None, method=CURRENT):
    """The table of what is measured so far. Cells made with other settings are left out, never mixed in."""
    rows = []
    for b in bodies:
        for y in years:
            path = cell_path(Path(folder), METHODS[method][sensor], b, y)
            if path.exists():
                cell = json.loads(path.read_text("utf-8"))
                if marks is None or cell["settings"] == marks[b]:
                    rows += [r for r in cell["rows"] if int(r["observation_period"][5:]) in set(months)]
    return obs.table(rows)


# ---------- experiments ----------

def load(path):
    """An experiment file: name, years, months, rules, and lakes given by HydroLAKES id or by catalogue filters."""
    e = tomllib.loads(Path(path).read_text("utf-8"))
    ids = [k["id"] for k in e.get("lake", [])]
    parts = [catalog.select(ids=ids)] if ids else []
    parts += [catalog.select(**f) for f in e.get("select", [])]
    lakes = pd.concat(parts).drop_duplicates("waterbody_id").reset_index(drop=True)
    lakes["buffer_m"] = lakes.hylak_id.map({k["id"]: k["buffer_m"] for k in e.get("lake", []) if "buffer_m" in k}).astype(float)
    first, last = e["years"]
    return e, lakes, range(first, last + 1), e.get("months", list(range(1, 13))), Rules(**e.get("rules", {}))


# seconds and megabytes per image read, from the pilot: whole run divided by the reads counted below, everything the computer received included
COST = {"sentinel-2": (0.25, 0.58), "landsat-8-9": (0.18, 0.20), "landsat-7": (0.18, 0.20), "landsat-5": (0.18, 0.20)}


def estimate(lakes, years, months, rules, sensor="sentinel-2", threads=24):
    """What a run would take, if its lakes are like those of the pilot (1 to 160 km2) and every month inspects all its candidates."""
    seconds, megabytes = COST[sensor]
    n = len(lakes) * len(years) * len(months)
    reads = n * (rules.candidates + 2 * rules.looks)
    return dict(lakes=len(lakes), lake_months=n, searches=len(lakes) * (len(years) + 1), image_reads=reads,
                download_gb=round(reads * megabytes / 1024, 1), hours=round(reads * seconds / threads / 3600, 2), cache_mb=round(n * 1.2 / 1024, 1))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("experiment", help="a .toml file, see experiments/pilot/pilot.toml")
    p.add_argument("--sensor", default="sentinel-2", choices=list(SENSORS))
    p.add_argument("--years", help="only these, e.g. 2022-2025")
    p.add_argument("--threads", type=int, default=24)
    p.add_argument("--estimate", action="store_true")
    a = p.parse_args()
    e, lakes, years, months, rules = load(a.experiment)
    if a.years:
        first, _, last = a.years.partition("-")
        years = range(int(first), int(last or first) + 1)
    print(json.dumps(estimate(lakes, years, months, rules, a.sensor, a.threads)))
    if not a.estimate:
        d = run(c.CACHE / "monthly" / e["name"], lakes, catalog.around(lakes, 4 * max(rules.buffer_m, np.nanmax([*lakes.buffer_m, 0]))), years, months, a.sensor, rules, a.threads, method=e.get("method", CURRENT))
        out = Path(a.experiment).parent / "results"
        for kind in ("parquet", "csv"):
            obs.write(d, out / f"observations-{a.sensor}.{kind}")
        print(d.quality_status.value_counts().to_string())
        whole = len(lakes) * sum(over(y, m, date.today()) for y in years for m in months)
        raise SystemExit(bool((d.quality_status == obs.FAILED).any() or len(d) < whole))
