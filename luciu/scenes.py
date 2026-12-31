"""Finding Sentinel-2 images on the Planetary Computer (free, no account)."""
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
import time

import pandas as pd
import requests
from shapely.geometry import shape

API = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
FIELDS = ["id", "geometry", "links", "assets.B03.href", "assets.B11.href", "assets.SCL.href", "assets.visual.href",
          "properties.datetime", "properties.eo:cloud_cover", "properties.s2:mgrs_tile",
          "properties.s2:processing_baseline", "properties.grid:code", "properties.proj:epsg", "properties.proj:code"]

COLUMNS = ["id", "time", "year", "month", "cloud", "tile", "baseline", "green", "swir", "scl", "visual", "geometry", "look"]


def tile_of(feature):
    """The catalogue stopped filling in `s2:mgrs_tile` for images from the end of 2026; newer ones say MGRS-37MBV in `grid:code`."""
    p = feature["properties"]
    return p.get("s2:mgrs_tile") or p["grid:code"].removeprefix("MGRS-")


def _post(session, body, tries=9):
    """The service is free and shared: when it asks for a pause, wait as long as it says."""
    for i in range(tries):
        wait = min(2 ** (i + 1), 120)
        try:
            r = session.post(API, json=body, timeout=90)
            if r.ok:
                return r.json()
            if 400 <= r.status_code < 500 and r.status_code not in (408, 425, 429):
                raise RuntimeError(f"image search refused ({r.status_code}): {r.text[:200]}")
            wait = max(wait, float(r.headers.get("Retry-After") or 0))
        except (requests.RequestException, ValueError):
            pass
        time.sleep(wait)
    raise RuntimeError(f"image search failed for {body['datetime']}")


def _month(box, year, month, max_cloud):
    body = {"collections": ["sentinel-2-l2a"], "bbox": box, "limit": 1000,
            "datetime": f"{year}-{month:02d}-01T00:00:00Z/{year}-{month:02d}-{monthrange(year, month)[1]}T23:59:59Z",
            "query": {"eo:cloud_cover": {"lt": max_cloud}},
            "fields": {"include": FIELDS}}
    rows = []
    with requests.Session() as s:
        while body:
            page = _post(s, body)
            for f in page["features"]:
                p, a = f["properties"], f["assets"]
                rows.append(dict(id=f["id"], time=p["datetime"], year=year, month=month,
                                 cloud=p["eo:cloud_cover"], tile=tile_of(f),
                                 baseline=p["s2:processing_baseline"],
                                 green=a["B03"]["href"], swir=a["B11"]["href"], scl=a["SCL"]["href"],
                                 visual=a["visual"]["href"], geometry=shape(f["geometry"])))
            nxt = [l for l in page.get("links", []) if l["rel"] == "next"]
            body = {**body, **nxt[0]["body"]} if nxt else None
    return rows


def find(boxes, years, months, max_cloud, workers=3):
    """All usable images over the boxes; one row per image, newest processing wins."""
    jobs = [(b, y, m, max_cloud) for b in boxes for y in years for m in months]
    with ThreadPoolExecutor(workers) as pool:
        rows = [r for part in pool.map(lambda j: _month(*j), jobs) for r in part]
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows)
    df["look"] = df.id.str.split("_").str[2]  # shared by all tiles of one satellite pass
    df = df.sort_values("baseline").drop_duplicates(["tile", "look"], keep="last")
    return df.reset_index(drop=True)
