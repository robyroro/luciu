"""Asks OpenStreetMap, Wikidata and Global Dam Watch about every published lake without a name. Slow on purpose: these are shared services.

    python experiments/names/gather.py data/raw/names/found      # about half an hour; run again to continue

Two requests at a time at most, longer and longer pauses when a server is busy, and every answer is kept, so nothing is asked twice."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import requests
import shapely

from luciu import catalog
from luciu.config import RAW
from luciu.names import AGENT
from luciu.publish import WEB

OVERPASS, SPARQL = "https://overpass-api.de/api/interpreter", "https://query.wikidata.org/sparql"
AREAS = ("[name][natural]", "[name][water]", '[name][landuse~"reservoir|basin|aquaculture|salt_pond"]', "[name][waterway]")
AROUND = ("[name][natural=water]", '[name][landuse~"reservoir|basin|aquaculture|salt_pond"]', '[name][waterway~"dam|weir"]', '[name][power=plant]["plant:source"=hydro]')


def nameless():
    rows = pd.concat([pd.read_json(WEB / f"{k}.json") for k in ("EU", "RO")]).drop_duplicates("id").set_index("id")
    rows = rows[rows.n.isna() | (rows.n == "")]
    world = [r["id"] for r in json.loads((WEB / "world.json").read_text("utf-8"))["lakes"] if not r["n"]]
    d = catalog.select(ids=[*rows.index, *world])
    return d.assign(c=d.hylak_id.map(rows.c).fillna("W"))


def spread(outline, rng, n=8):
    """Points well inside a lake, in degrees."""
    crs = (s := gpd.GeoSeries([outline], crs=4326)).estimate_utm_crs()
    p = s.to_crs(crs).iloc[0]
    core = next((q for f in (.1, .05, .02, .005) if not (q := p.buffer(-f * p.area ** .5)).is_empty and q.area > .05 * p.area), p)
    x0, y0, x1, y1 = core.bounds
    got = [core.representative_point()]
    while len(got) < n:
        got += [q for q in shapely.points(rng.uniform((x0, y0), (x1, y1), (200, 2))) if core.contains(q)]
    return [(round(q.y, 5), round(q.x, 5)) for q in gpd.GeoSeries(got[:n], crs=crs).to_crs(4326)]


def ask(send, tries=6):
    for i in range(tries):
        try:
            r = send()
            if r.ok:
                return r.json()
            wait = r.headers.get("Retry-After", "")
        except (requests.ConnectionError, requests.Timeout):
            wait = ""
        time.sleep(int(wait) if wait.isdigit() else 10 * 2 ** i)
    raise SystemExit("the service does not answer; run again later")


def overpass(parts, mark):
    """`parts`: (lake, question) pairs in one request. Returns (lake, element) pairs."""
    body = "[out:json][timeout:120];\n" + "\n".join(f"make p l={i},n={n};out;{q}" for i, n, q in parts)
    got = ask(lambda: requests.post(OVERPASS, data={"data": body}, headers=AGENT, timeout=180))
    if got.get("remark"):
        raise SystemExit(f"{mark}: {got['remark']}")
    time.sleep(1)
    who = None
    for e in got["elements"]:
        if e["type"] == "p":
            who = int(e["tags"]["l"]), int(e["tags"]["n"])
        else:
            yield who, e


def keep(path, make):
    if not path.exists():
        rows = make()
        path.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")


def wikidata(outline):
    w, s, e, n = outline.buffer(.003).bounds
    q = f"""SELECT ?i ?c ?kl ?n WHERE {{ SERVICE wikibase:box {{ ?i wdt:P625 ?c. bd:serviceParam wikibase:cornerSouthWest "Point({w} {s})"^^geo:wktLiteral.
        bd:serviceParam wikibase:cornerNorthEast "Point({e} {n})"^^geo:wktLiteral. }} ?i wdt:P31 ?k. ?k wdt:P279* wd:Q15324. ?i rdfs:label ?n.
        OPTIONAL {{ ?k rdfs:label ?kl. FILTER(LANG(?kl)="en") }} }} LIMIT 600"""
    got = ask(lambda: requests.get(SPARQL, params={"query": q}, headers={**AGENT, "Accept": "application/sparql-results+json"}, timeout=60))
    time.sleep(.3)
    return [dict(q=x["i"]["value"].split("/")[-1], c=x["c"]["value"], k=x.get("kl", {}).get("value"), n=x["n"]["value"], l=x["n"].get("xml:lang"))
            for x in got["results"]["bindings"]]


if __name__ == "__main__":
    raw = Path(sys.argv[1])
    for k in ("in", "wd", "near"):
        (raw / k).mkdir(parents=True, exist_ok=True)
    if not (raw / "todo.parquet").exists():
        nameless().to_parquet(raw / "todo.parquet")
    lakes = gpd.read_parquet(raw / "todo.parquet")
    ids, shape, rng = list(lakes.hylak_id), lakes.set_index("hylak_id").geometry, np.random.default_rng(1)
    points = {i: spread(shape[i], rng) for i in ids}
    d = pyogrio.read_dataframe(RAW / "gdw" / "GDW_v1_0.gdb", layer="GDW_barriers_v1_0", read_geometry=False)
    pd.DataFrame(dict(river=sorted({r.strip() for r in d.RIVER.dropna() if r.strip()}))).to_csv(raw / "rivers.csv", index=False)
    d = d[d.HYLAK_ID.isin(ids) & ((d.DAM_NAME.fillna("") != "") | (d.RES_NAME.fillna("") != ""))]
    d.rename(columns=dict(HYLAK_ID="hylak_id"))[["GDW_ID", "RES_NAME", "DAM_NAME", "ALT_NAME", "RIVER", "hylak_id", "QUALITY"]].to_csv(raw / "gdw.csv", index=False)

    def inside(k):
        parts = [(i, n, f"is_in({a},{b})->.a;(" + "".join(f"area.a{f};" for f in AREAS) + ");out tags;") for i in ids[k:k + 20] for n, (a, b) in enumerate(points[i])]
        keep(raw / "in" / f"{k}.json", lambda: [dict(lake=i, point=n, area=e["id"], tags=e["tags"]) for (i, n), e in overpass(parts, k)])

    def around(some):
        parts = []
        for i in some:
            w, s, e, n = shape[i].buffer(.003).bounds
            parts.append((i, 0, "(" + "".join(f"nwr{f}({s},{w},{n},{e});" for f in AROUND) + ");out tags center 60;"))
        keep(raw / "near" / f"{some[0]}.json", lambda: [dict(lake=i, t=e["type"], id=e["id"], **{k: (e.get("center") or e)[k] for k in ("lat", "lon")}, tags=e["tags"])
                                                         for (i, _), e in overpass(parts, some[0])])

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(inside, range(0, len(ids), 20)))
        hits = pd.DataFrame([(r["lake"], r["area"]) for f in (raw / "in").glob("*.json") for r in json.loads(f.read_text("utf-8"))
                             if (r["tags"].get("natural") == "water" or r["tags"].get("water")) and r["tags"].get("water") not in ("river", "stream", "canal", "harbour")],
                            columns=["lake", "area"]).value_counts()
        sure = set(hits[hits >= 5].reset_index().lake)
        rest = [i for i, land in zip(ids, lakes.c) if i not in sure or land == "W"]
        list(pool.map(around, [rest[k:k + 20] for k in range(0, len(rest), 20)]))
        list(pool.map(lambda i: keep(raw / "wd" / f"{i}.json", lambda: wikidata(shape[i])), rest))
    print(len(ids), "lakes without a name,", len(sure), "inside a named water,", len(rest), "looked up further")
