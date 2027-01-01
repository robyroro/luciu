"""Why do images stay in doubt in Portugal and Egypt? Looks at lakes already measured and changes no rule. See CAUSES.md.

    python experiments/summer-3/causes.py"""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import planetary_computer
import requests

import compare
from luciu import catalog, config as c, summer
from luciu.measure import Lake, assign_tiles, lake_water
from luciu.sensors import Sentinel2
from luciu.water import DRY, WATER, reflectance

REGIONS, LOOKS = ("alentejo", "nile", "savonia"), 30
BANDS = {"blue": "_B02_", "red": "_B04_"}          # 10 m, beside green
COARSE = {"nir": "_B8A_", "swir2": "_B12_"}        # 20 m, beside short-wave infrared


def chosen():
    """Lakes of the regions where method 2 refuses a fifth of the images, with outlines and home tiles."""
    drawn = pd.read_csv(compare.HERE / "lakes.csv").set_index("hylak_id")
    yearly, _ = compare.load("summer3_check", len(drawn))
    t = yearly[yearly.method == "s2-summer-2"].groupby("hylak_id")[["doubtful", "looks"]].sum()
    ids = [int(i) for i in t.index[(t.doubtful >= summer.HABIT * t.sum(axis=1).clip(lower=1))] if drawn.region[i] in REGIONS]
    items, grids = pd.read_pickle(c.CACHE / "summer3_check" / "plan.pkl")
    lakes = catalog.select(ids=ids)
    lakes["home"], lakes["tiles"] = assign_tiles(lakes, grids)
    return lakes.assign(region=lakes.hylak_id.map(drawn.region)), items, grids


@lru_cache(None)
def angles(granule):
    answer = requests.get(planetary_computer.sign(granule + "/MTD_TL.xml"), timeout=60)
    answer.raise_for_status()
    return answer.content


def glint_angle(i, x, y):
    """Degrees between the satellite and the mirror image of the sun on flat water at (x, y). Small means glint. None if the angles cannot be read."""
    root = ET.fromstring(angles(i.green.split("/IMG_DATA/")[0]))
    corner = root.find(".//Geoposition[@resolution='20']")
    col, row = (x - float(corner.find("ULX").text)) / 5000, (float(corner.find("ULY").text) - y) / 5000

    def at(node, kind):
        grid = np.array([[float(v) for v in line.text.split()] for line in node.find(kind).iter("VALUES")])
        return grid[min(int(round(row)), len(grid) - 1), min(int(round(col)), grid.shape[1] - 1)]
    sun = root.find(".//Sun_Angles_Grid")
    views = [(at(v, "Zenith"), at(v, "Azimuth")) for v in root.iter("Viewing_Incidence_Angles_Grids") if v.get("bandId") == "11"]
    views = [v for v in views if np.isfinite(v).all()]
    if not views:
        return None
    sz, sa, (vz, va) = np.radians(at(sun, "Zenith")), np.radians(at(sun, "Azimuth")), np.radians(views[0])
    return float(np.degrees(np.arccos(np.clip(np.cos(sz) * np.cos(vz) - np.sin(sz) * np.sin(vz) * np.cos(sa - va), -1, 1))))


def spectrum(i, lake):
    names = ["scl", "green", "swir", *BANDS, *COARSE]
    hrefs = [i.quality, i.green, i.swir, *[i.green.replace("_B03_", b) for b in BANDS.values()], *[i.swir.replace("_B11_", b) for b in COARSE.values()]]
    raw = dict(zip(names, (x[0] for x in summer.read(hrefs, [lake]))))
    labels, doubt = Sentinel2.judge(raw["green"], raw["swir"], i.baseline, raw["scl"])
    return raw["scl"], labels, doubt, {k: reflectance(v, i.baseline) for k, v in raw.items() if k != "scl"}


def read():
    """Every chosen look with its pixels. Kept in the cache, because reading takes a minute."""
    store = c.CACHE / "summer3_causes.pkl"
    if store.exists():
        return pd.read_pickle(store)
    lakes, items, grids = chosen()
    jobs = []
    for r in lakes.itertuples():
        grid = grids[r.home]
        lake = Lake(r.hylak_id, lakes[lakes.hylak_id == r.hylak_id].to_crs(grid["epsg"]).geometry.iloc[0], [], grid, c.PIXEL, (), c.BUFFER)
        mine = items[(items.tile == r.home) & (items.cloud < 30)].sort_values("look")
        jobs += [(r.region, lake, i) for i in mine.iloc[np.unique(np.linspace(0, len(mine) - 1, LOOKS).astype(int))].itertuples()]

    def one(job):
        region, lake, i = job
        _, labels, doubt, b = spectrum(i, lake)
        if (lake.core & np.isin(labels, (DRY, WATER))).sum() < .5 * lake.core.sum():
            return None                                           # cloud: says nothing
        angle = glint_angle(i, lake.x0 + lake.w * c.PIXEL / 2, lake.y1 - lake.h * c.PIXEL / 2)
        return dict(region=region, hylak_id=lake.id, look=i.look, year=i.year, month=i.month, orbit=i.id.split("_")[3], glint_angle=angle,
                    core=lake.core, zone=lake.zone, labels=labels, doubt=doubt, bands={k: v.astype("float32") for k, v in b.items()})
    with ThreadPoolExecutor(24) as pool:
        out = [x for x in pool.map(one, jobs) if x]
    pd.to_pickle(out, store)
    return out


def main():
    looks, rows = read(), []
    wet, clear = {}, {}
    for x in looks:
        h = x["hylak_id"]
        wet[h] = wet.get(h, 0) + (x["labels"] == WATER).astype(int)
        clear[h] = clear.get(h, 0) + np.isin(x["labels"], (DRY, WATER)).astype(int)
    for x in looks:
        h, core, labels, b = x["hylak_id"], x["core"], x["labels"], x["bands"]
        mirror = x["doubt"] & ~summer.not_a_mirror(x["doubt"], b["green"], b["swir"], b["nir"])
        inside, water = mirror & core, (labels == WATER) & core
        black = inside & (b["green"] < .03) & (b["swir"] < .05)
        others = clear[h] - 1                                     # a doubtful pixel is clear and not water in its own look
        usual = np.where(others >= 5, wet[h] / np.maximum(others, 1), np.nan)[inside]
        area = lambda m: lake_water(np.where(m, WATER, labels), x["zone"], core).sum() * c.PIXEL ** 2 / 1e4
        out = {k: x[k] for k in ("region", "hylak_id", "look", "year", "month", "orbit", "glint_angle")}
        out |= dict(core_ha=core.sum() * c.PIXEL ** 2 / 1e4, doubt=(x["doubt"] & core).sum() / core.sum(), mirror=inside.sum() / core.sum(), black=black.sum() / core.sum(), water=water.sum() / core.sum(),
                    usually_water=float(np.nanmean(usual >= .8)) if np.isfinite(usual).any() else np.nan, seldom_water=float(np.nanmean(usual < .5)) if np.isfinite(usual).any() else np.nan,
                    area_doubt_dry=area(np.zeros_like(mirror)), area_doubt_water=area(mirror))
        for name, m in (("mirror", inside), ("water", water)):
            out |= {f"{name}_{k}": float(np.median(v[m])) for k, v in b.items()} if m.sum() >= 5 else {}
        rows.append(out)
    return pd.DataFrame(rows)


def summary(d):
    """What CAUSES.md quotes. Landsat's area of the same summer is the judge; an image counts as refused when over a tenth of the outline is in doubt."""
    ls = pd.read_parquet(c.CACHE / "summer3_landsat.parquet")
    ls = ls[(ls.unknown <= c.MAX_UNKNOWN) & (ls.clear_looks >= 2)].set_index(["hylak_id", "year"]).area_ha
    d = d.assign(refused=d.mirror > .1).join(ls.rename("ls"), on=["hylak_id", "year"])
    d["dry"], d["wet"] = (100 * (d[k] / d.ls.where(d.ls >= 1) - 1) for k in ("area_doubt_dry", "area_doubt_water"))
    out = {}
    for region, g in d.groupby("region"):
        bad, ok = g[g.refused], g[~g.refused]
        known = bad.dropna(subset="dry")
        by_lake = known.groupby("hylak_id")[["dry", "wet"]].median()
        follows = [x[["glint_angle", "water_swir"]].corr(method="spearman").iloc[0, 1] < 0 for _, x in g.groupby("hylak_id")]
        out[region] = dict(
            lakes=int(g.hylak_id.nunique()), images=len(g), refused=len(bad), angle=dict(smallest=round(g.glint_angle.min(), 1), median=round(g.glint_angle.median(), 1)),
            lakes_brighter_towards_the_mirror=int(sum(follows)), doubtful_pixels=dict(usually_water=round(bad.usually_water.median(), 2), seldom_water=round(bad.seldom_water.median(), 2)),
            refused_images_minus_landsat_pct=dict(images=len(known), lakes=len(by_lake), doubt_dry=round(known.dry.median(), 1), doubt_water=round(known.wet.median(), 1), lakes_where_water_is_nearer=int((by_lake.wet.abs() < by_lake.dry.abs()).sum())),
            accepted_images_minus_landsat_pct=round(ok.dry.median(), 1))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    d = main().round(4)
    d.to_csv(compare.HERE / "causes.csv", index=False, lineterminator="\n")
    o = json.dumps(summary(d), indent=1)
    (compare.HERE / "causes.json").write_text(o + "\n", "utf-8", newline="\n")
    print(o)
