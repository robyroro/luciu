"""Summer areas, second method: clouds are judged over each lake, not over the whole scene.

    python -m luciu.summer RO        # resumable, tile by tile

For each lake and month every image of the scene catalogue is ranked by what its quality layer hides over the lake itself, and the
three clearest are read. Looks in which water mirrors the sun or is nearly black are left out as in the monthly method and replaced by the next one,
six tried at most. Then the rule of the first method applies: a pixel belongs to the summer's water if it was water in at least
half of its clear looks. White ground (snow, ice, salt) is no evidence either way.

The first method, `s2-summer-1` in measure.py, stays as it is. The two never share a cache."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import time
import zlib

import numpy as np
import pandas as pd
import rasterio
from shapely.strtree import STRtree

from . import config as c, observations as obs
from .lakes import HYDROLAKES, country_lakes, european_lakes
from .measure import GDAL, SOURCE, Lake, _warped, _window, assign_tiles, open_image, search_boxes, tile_grids
from .observe import Rules, majority, patch, steady
from .scenes import find
from .sensors import BRIGHT, Sentinel2
from .store import Job, atomic, brief, outlines_digest
from .water import DRY, UNKNOWN, WATER, lake_water

METHOD = "s2-summer-2"
PROCESSES, THREADS = 5, 10
RULES = Rules()          # looks per month, images tried, and limits are those of the monthly method
MOST_HIDDEN = 0.5        # an image that hides half of the lake is not worth reading
COLUMNS = ["hylak_id", "year", "area_ha", "quality_status", "clear_looks", "unknown", "bright", "looks", "doubtful", "looks_in_months", "scenes"]


def squeeze(a):
    return a.shape, zlib.compress(a.tobytes(), 1)


def unsqueeze(k):
    return np.frombuffer(zlib.decompress(k[1]), "uint8").reshape(k[0])


def read(hrefs, lakes):
    """[[pixels of each lake] of each file]; every file is opened once."""
    out = []
    for href in hrefs:
        with rasterio.Env(**GDAL), open_image(href) as d:
            epsg = d.crs.to_epsg()
            out.append([_window(d, k) if k.epsg == epsg else _warped(d, k) for k in lakes])
    return out


def order(passes):
    """Images of one month, clearest over the lake first; equals by cloud over the scene, then by name. [(hidden, cloud, look)]"""
    return [look for hidden, _, look in sorted(passes) if hidden < MOST_HIDDEN]


def judge(lake, labels, doubt):
    """Share of the known lake that the index calls dry against other evidence."""
    inside = lake.core if lake.core.any() else lake.zone
    return float((doubt & (labels == DRY))[inside].mean())


def summer(lake, stack):
    """(fields, water map) of one summer from the labels of its looks."""
    empty = dict(area_ha=np.nan, clear_looks=0.0, unknown=1.0, bright=0.0)
    if not stack:
        return dict(empty, quality_status=obs.HIDDEN), None
    votes, clear, white = majority(stack)
    unknown = float((clear[lake.zone] == 0).mean())
    bright = float(white[lake.core].mean()) if lake.core.any() else 0.0
    typical = float(np.median(clear[lake.zone]))
    out = dict(empty, clear_looks=typical, unknown=round(unknown, 4), bright=round(bright, 4))
    if bright > RULES.max_bright:
        return dict(out, quality_status=obs.BRIGHT), None
    if unknown > RULES.max_unknown:
        return dict(out, quality_status=obs.HIDDEN), None
    water = lake_water(votes, lake.zone, lake.core)
    return dict(out, area_ha=float(water.sum() * lake.pixel_ha), quality_status=obs.GOOD if typical >= 2 else obs.SINGLE), water


def measure_tile(tag, tile, lakes, items, grid, neighbours):
    folder = c.CACHE / tag
    target = folder / f"{tile}.parquet"
    if target.exists():
        return tile, 0, 0
    local, near = lakes.to_crs(grid["epsg"]), neighbours.to_crs(grid["epsg"])
    tree, objs = STRtree(near.geometry.values), {}
    for r in local.itertuples():
        others = [near.geometry.iloc[i] for i in tree.query(r.geometry.buffer(c.BUFFER)) if near.hylak_id.iloc[i] != r.hylak_id]
        objs[r.hylak_id] = Lake(r.hylak_id, r.geometry, others, grid, c.PIXEL, (), c.BUFFER)
    on = {t: [h for h, ts in zip(lakes.hylak_id, lakes.tiles) if t in ts] for t in set(items.tile)}
    rows = {(i.look, i.tile): i for i in items.itertuples()}
    failed = []

    def quality(key):
        item = rows[key]
        try:
            return key, [(h, scl) for h, scl in zip(on[item.tile], steady(lambda: read([item.quality], [objs[h] for h in on[item.tile]])[0]))]
        except Exception as e:
            failed.append(f"{item.id}: {brief(e)}")
            return key, []

    layers = {}
    with ThreadPoolExecutor(THREADS) as pool:
        for (look, t), got in pool.map(quality, rows):
            for h, scl in got:
                if (scl > 0).any():
                    layers.setdefault((h, look), {})[t] = squeeze(scl.astype("uint8"))
        cloud, when = items.groupby("look").cloud.mean(), items.groupby("look")[["year", "month"]].first()
        queues = {}
        for (h, look), parts in layers.items():
            hidden = float((patch([Sentinel2.veil(unsqueeze(k)) for k in parts.values()])[objs[h].zone] == UNKNOWN).mean())
            queues.setdefault((h, int(when.year[look]), int(when.month[look])), []).append((round(hidden, 4), float(cloud[look]), look))
        queues = {k: order(v)[:RULES.candidates] for k, v in queues.items()}

        def bands(job):
            """Water and doubt for every lake that asked for this image."""
            (look, t), wanted = job
            item = rows[look, t]
            try:
                green, swir = steady(lambda: read([item.green, item.swir], [objs[h] for h in wanted]))
            except Exception as e:
                failed.append(f"{item.id}: {brief(e)}")
                return [((h, look), None) for h in wanted]
            return [((h, look), Sentinel2.judge(g, w, item.baseline, unsqueeze(layers[h, look][t]))) for h, g, w in zip(wanted, green, swir)]

        kept, doubtful, place, reads = {k: [] for k in queues}, {k: 0 for k in queues}, {k: 0 for k in queues}, 0
        while True:
            asked = {}
            for k, q in queues.items():
                need = RULES.looks - len(kept[k])
                for look in q[place[k]:place[k] + need] if need > 0 else []:
                    asked[k[0], look] = k
                place[k] += max(need, 0)
            if not asked:
                break
            images, parts = {}, {}
            for h, look in asked:
                for t in layers[h, look]:
                    images.setdefault((look, t), []).append(h)
            reads += len(images)
            for got in pool.map(bands, sorted(images.items())):
                for key, seen in got:
                    parts.setdefault(key, []).append(seen)
            for (h, look), k in asked.items():
                seen = parts[h, look]
                if any(s is None for s in seen):
                    continue
                labels = patch([s for s, _ in seen])
                if judge(objs[h], labels, np.any([d for _, d in seen], axis=0)) > RULES.max_conflict:
                    doubtful[k] += 1
                else:
                    kept[k].append((look, squeeze(labels)))
    if len(failed) > 0.02 * (len(rows) + reads):
        raise RuntimeError(f"{tile}: {len(failed)} of {len(rows) + reads} images failed, first {failed[0]}")
    out, looks, maps = [], [], {}
    for h, lake in objs.items():
        water = []
        for y in c.YEARS:
            months = {m: kept.get((h, y, m), []) for m in c.MONTHS}
            used = [k for m in c.MONTHS for k in months[m]]
            stack = [unsqueeze(k) for _, k in used]
            fields, w = summer(lake, stack)
            water.append(w if w is not None else np.zeros_like(lake.zone))
            bad = sum(doubtful.get((h, y, m), 0) for m in c.MONTHS)
            if not stack and bad:
                fields["quality_status"] = obs.CONFLICT
            out.append(dict(fields, hylak_id=h, year=y, looks=len(used), doubtful=bad, looks_in_months="-".join(str(len(months[m])) for m in c.MONTHS), scenes=" ".join(look for look, _ in used)))
            for (look, _), k in zip(used, stack):
                hidden = float(np.isin(k[lake.zone], (UNKNOWN, BRIGHT)).mean())
                looks.append((h, y, look[:8], round(hidden, 4), lake_water(k, lake.zone, lake.core).sum() * lake.pixel_ha if hidden <= RULES.max_unknown else np.nan))
        m = np.array(water)
        maps[f"m{h}"], maps[f"g{h}"] = np.packbits(m), np.array([*m.shape, lake.epsg, lake.x0, lake.y1, lake.pixel], float)
    with atomic(folder / f"{tile}.npz") as t:
        np.savez_compressed(t, **maps)
    with atomic(folder / f"{tile}.dates.parquet") as t:
        pd.DataFrame(looks, columns=["hylak_id", "year", "date", "hidden", "area_ha"]).to_parquet(t)
    with atomic(target) as t:  # last: its presence means the tile is done
        pd.DataFrame(out)[COLUMNS].to_parquet(t)
    return tile, len(rows) + reads, len(failed)


def settings(lakes):
    return dict(method=METHOD, source=SOURCE, outlines=HYDROLAKES, lakes=outlines_digest(lakes), years=list(c.YEARS), months=list(c.MONTHS), looks_per_month=RULES.looks,
                candidates=RULES.candidates, max_cloud=RULES.max_cloud, most_hidden=MOST_HIDDEN, max_unknown=RULES.max_unknown, max_bright=RULES.max_bright,
                max_conflict=RULES.max_conflict, pixel_m=c.PIXEL, buffer_m=c.BUFFER)


def run(tag, lakes, neighbours=None, only=None, say=lambda s: print(s, flush=True)):
    """Measures `lakes` (with hylak_id) into data/cache/<tag>. `only`: some tiles, for a trial. Returns the tiles that failed."""
    t0, folder = time.time(), c.CACHE / tag
    folder.mkdir(parents=True, exist_ok=True)
    job = Job(folder, settings(lakes))
    plan = folder / "plan.pkl"
    if plan.exists():
        items, grids = pd.read_pickle(plan)
    else:
        items = find(search_boxes(lakes), c.YEARS, c.MONTHS, RULES.max_cloud)
        grids = tile_grids(items)
        with atomic(plan) as t:
            pd.to_pickle((items.rename(columns={"scl": "quality"}).drop(columns=["geometry", "visual"]), grids), t)
        items, grids = pd.read_pickle(plan)
    lakes = lakes.copy()
    lakes["home"], lakes["tiles"] = assign_tiles(lakes, grids)
    everything = european_lakes() if neighbours is None else neighbours
    jobs = []
    for tile, g in lakes.groupby("home"):
        l, b, r, t = g.total_bounds
        mine = items[items.tile.isin({k for ts in g.tiles for k in ts})]
        jobs.append((tag, tile, g, mine, grids[tile], everything.cx[l - .05:r + .05, b - .05:t + .05]))
    jobs = [j for j in sorted(jobs, key=lambda j: -len(j[2]) * len(j[3])) if only is None or j[1] in only]
    say(f"{tag}: {len(lakes)} lakes, {len(items)} images listed, {len(jobs)} tiles, planned in {time.time() - t0:.0f}s")
    with ProcessPoolExecutor(PROCESSES) as pool:
        futures = {pool.submit(measure_tile, *j): j[1] for j in jobs}
        for n, f in enumerate(as_completed(futures), 1):
            try:
                tile, reads, failed = f.result()
                if reads or tile not in job.data["tasks"]:
                    job.task(tile, status="done", images=reads, unreadable=failed)
                say(f"[{n}/{len(jobs)}] {tile} {reads} reads, {failed} failed, {time.time() - t0:.0f}s")
            except Exception as e:
                job.task(futures[f], status="failed", error=brief(e))
                say(f"[{n}/{len(jobs)}] {futures[f]} FAILED {e}")
    return job.finish()


def published(code):
    """The lakes of a country in the published table, with their outlines."""
    table = pd.read_csv(c.ROOT / "web" / "data" / ("RO.csv" if code == "RO" else "EU.csv"))
    lakes = country_lakes(code, 0.1)
    return lakes[lakes.hylak_id.isin(table.hylak_id[table.country == code])].reset_index(drop=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("country", help="two-letter code of a published country, e.g. RO")
    p.add_argument("--tiles", help="only these, comma separated, for a trial")
    a = p.parse_args()
    raise SystemExit(bool(run(f"summer2_{a.country}", published(a.country), only=a.tiles and a.tiles.split(","))))
