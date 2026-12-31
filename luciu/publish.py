"""Puts measured months on the web map, and writes down what the map holds.

    python -m luciu.publish experiments/pilot/pilot.toml   # monthly observations -> web/data/world.json and the files to download
    python -m luciu.publish                                # only web/data/index.json

The page takes its areas, years and files from web/data/index.json, so a new year or area needs no change in the page itself."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
import shapely

from . import anomaly, config as c
from . import observations as obs
from .export import num, pack
from .observe import load
from .store import now, write_json

WEB = c.ROOT / "web" / "data"
SITE, MONTHLY = "luciu-site/1", "luciu-monthly/1"
VIEW = {"RO": [[20.2, 43.5], [29.8, 48.4]], "EU": [[-10.5, 34.5], [34.6, 70.2]], "W": [[-150, -48], [178, 72]]}
# one letter per month keeps the file small; the page explains each of them
QUALITY = {obs.GOOD: "g", obs.SINGLE: "1", obs.BRIGHT: "w", obs.CONFLICT: "x", obs.HIDDEN: "c", obs.NO_IMAGE: "n", obs.FAILED: "f"}
VERDICT = {anomaly.LOW: "l", anomaly.HIGH: "h", anomaly.NORMAL: "n", anomaly.UNKNOWN: "-"}


@lru_cache
def iso2():
    """HydroLAKES country name to two-letter code, from which the page makes names in either language."""
    d = pd.read_csv(Path(__file__).with_name("countries.csv"), keep_default_na=False)
    return dict(zip(d.country, d.iso2))


def shore(geometry, corners=300):
    """The known outline, simplified until it is light enough for a web page."""
    step = 0.0002
    while shapely.get_num_coordinates(g := geometry.simplify(step)) > corners and step < 0.1:
        step *= 1.5
    return pack(shapely.geometry.mapping(shapely.geometry.MultiPolygon([g] if g.geom_type == "Polygon" else list(g.geoms))))


def world(lakes, told, months, scores, other):
    """What the page needs of a monthly experiment. `told`: what the experiment file says of each lake; `other`: the second satellite."""
    periods = sorted(months.observation_period.unique())
    want = [str(p) for p in pd.period_range(periods[0], periods[-1], freq="M")]
    years = obs.aggregate(months, "year")
    out = []
    for r in lakes.itertuples():
        def column(d, name, fill):
            k = d[d.waterbody_id == r.waterbody_id].set_index("observation_period")[name].reindex(want)
            return [fill(v) for v in k]
        mine, t = months[months.waterbody_id == r.waterbody_id], told.get(r.hylak_id, {})
        point = r.geometry.representative_point()
        good = mine[mine.quality_status == obs.GOOD].open_water_area_ha
        verdicts = "".join(column(scores, "status", lambda v: VERDICT.get(v, "-")))
        y = years[years.waterbody_id == r.waterbody_id].set_index("observation_period").open_water_area_ha
        out.append(dict(
            id=r.hylak_id, n=t.get("name") or (r.lake_name if isinstance(r.lake_name, str) and r.lake_name else None),
            c=iso2().get(r.country) or None, ct=r.continent, k="" if r.kind == "lake" else r.kind, x=num(point.x, 4), y=num(point.y, 4),
            box=[num(v, 4) for v in r.geometry.bounds], o=shore(r.geometry), u=num(good.median()), km2=num(r.lake_area, 2),
            v="odd" if set(verdicts) & {"l", "h"} else "usual" if "n" in verdicts else "unjudged",
            a=column(months, "open_water_area_ha", num), q="".join(column(months, "quality_status", lambda v: QUALITY.get(v, "n"))),
            e=verdicts, m=column(scores, "months_in_a_row", lambda v: 0 if pd.isna(v) else int(v)),
            ls=column(other.assign(open_water_area_ha=other.open_water_area_ha.where(other.quality_status == obs.GOOD)), "open_water_area_ha", num),
            pics=column(months, "scene_ids", lambda v: v[0] if isinstance(v, (list, np.ndarray)) and len(v) else None),
            yr=[num(y.get(k)) for k in sorted({p[:4] for p in want})],
            rim=num(mine.rim_water_fraction.max(), 2),
            **({"event": {k: t[k] for k in ("event", "event_ro", "source") if k in t}} if "event" in t else {})))
    return dict(schema=MONTHLY, first=want[0], last=want[-1], methods=sorted(months.method_version.unique()),
                settings=sorted(months.settings.unique()), anomalies=anomaly.VERSION, min_years=anomaly.MIN_YEARS, lakes=out)


def site_index(web=WEB):
    """web/data/index.json, read off the files themselves."""
    areas = {}
    for k in ("RO", "EU"):
        if (web / f"{k}.csv").exists():
            d = pd.read_csv(web / f"{k}.csv")
            years = [int(n[3:]) for n in d.columns if n.startswith("ha_")]
            areas[k] = dict(period="summer", years=[min(years), max(years)], view=VIEW[k], rows=f"{k}.json", files=[f"{k}.csv"], lakes=len(d), method="s2-summer-1")
    if (web / "world.json").exists():
        w = json.loads((web / "world.json").read_text("utf-8"))
        areas["W"] = dict(period="month", years=[int(w["first"][:4]), int(w["last"][:4])], view=VIEW["W"], rows="world.json",
                          files=sorted(f"world/{f.name}" for f in (web / "world").iterdir()), lakes=len(w["lakes"]), method="+".join(w["methods"]))
        if (web / "atlas" / "index.json").exists():  # every lake in the catalogue, see atlas.py
            areas["W"]["atlas"] = json.loads((web / "atlas" / "index.json").read_text("utf-8"))["lakes"]
    write_json(web / "index.json", dict(schema=SITE, created=now(), areas=areas), indent=1)
    return areas


def publish(experiment, web=WEB):
    e, lakes, *_ = load(experiment)
    results = Path(experiment).parent / "results"
    months = obs.read(results / "observations-sentinel-2.parquet")
    second = results / "observations-landsat-8-9.parquet"
    other = obs.read(second) if second.exists() else months.iloc[:0]
    scores = anomaly.score(months, dict(zip(lakes.waterbody_id, 100 * lakes.lake_area)))
    anomaly.write(scores, results / "anomalies.csv")
    write_json(web / "world.json", world(lakes, {k["id"]: k for k in e.get("lake", [])}, months, scores, other), separators=(",", ":"))
    (web / "world").mkdir(exist_ok=True)
    for f in sorted(results.glob("observations-*.csv")) + [results / "anomalies.csv"]:  # the very same bytes, so git keeps them once
        shutil.copyfile(f, web / "world" / f.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("experiment", nargs="?")
    a = p.parse_args()
    if a.experiment:
        publish(a.experiment)
    print({k: (v["lakes"], v["years"]) for k, v in site_index().items()})
