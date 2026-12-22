"""Lake names from GeoNames, Wikidata and OpenStreetMap, matched by position."""
import io
import json
import re
import time
import unicodedata
import zipfile

import geopandas as gpd
import pandas as pd
import pyogrio
import requests

from .config import EU, RAW

AGENT = {"User-Agent": "lake-area-research/0.1"}
WATER_CODES = {"LK", "LKS", "LKN", "LKO", "LKC", "LKI", "LKX", "LGN", "LGNS", "RSV", "RSVI", "PND", "PNDS", "PNDSF"}
WIKIDATA_ID = {"AT": 40, "BE": 31, "BG": 219, "HR": 224, "CY": 229, "CZ": 213, "DK": 35, "EE": 191, "FI": 33, "FR": 142,
               "DE": 183, "GR": 41, "HU": 28, "IE": 27, "IT": 38, "LV": 211, "LT": 37, "LU": 32, "MT": 233, "NL": 55,
               "PL": 36, "PT": 45, "RO": 218, "SK": 214, "SI": 215, "ES": 29, "SE": 34}


def geonames(code):
    path = RAW / "names" / f"gn_{code}.parquet"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(f"https://download.geonames.org/export/dump/{code}.zip", timeout=300, headers=AGENT)
        r.raise_for_status()
        raw = zipfile.ZipFile(io.BytesIO(r.content)).read(f"{code}.txt")
        d = pd.read_csv(io.BytesIO(raw), sep="\t", header=None, quoting=3, usecols=[1, 4, 5, 6, 7],
                        names=["name", "lat", "lon", "cls", "code"], keep_default_na=False)
        d["kind"] = d.code.map({"RSV": "reservoir", "RSVI": "reservoir", "PNDSF": "fishpond"}).fillna("")
        d[(d.cls == "H") & d.code.isin(WATER_CODES)].to_parquet(path)
        places = d[(d.cls == "P") & d.code.str.startswith("PPL") & ~d.code.isin(["PPLQ", "PPLH", "PPLW", "PPLX"])]
        places[["name", "lat", "lon"]].to_parquet(RAW / "names" / f"places_{code}.parquet")
    return pd.read_parquet(path)[["name", "lat", "lon", "kind"]]


def places(code):
    geonames(code)
    return pd.read_parquet(RAW / "names" / f"places_{code}.parquet")


def wikidata(code):
    path = RAW / "names" / f"wd_{code}.parquet"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        # reservoirs (Q131681) are not a subclass of lakes everywhere, so both are asked for, one at a time:
        # the service gives up on a single big question for the larger countries
        parts = []
        for what in ("Q23397", "Q131681"):
            q = f"""SELECT ?i ?n ?c ?k WHERE {{ BIND(wd:{what} AS ?k) ?i wdt:P17 wd:Q{WIKIDATA_ID[code]}; wdt:P31/wdt:P279* wd:{what};
                  wdt:P625 ?c; rdfs:label ?n. FILTER(LANG(?n)="{LANG[code]}") }}"""
            for i in range(5):
                try:
                    r = requests.get("https://query.wikidata.org/sparql", params={"query": q}, timeout=90,
                                     headers={**AGENT, "Accept": "text/csv"})
                    if r.ok and "Exception" not in r.text[-3000:]:
                        parts.append(r.text)
                        break
                except requests.RequestException:
                    pass
                time.sleep(5 * 2 ** i)
            else:
                print(f"Wikidata did not answer for {code}; its names are left out this time")
                return pd.DataFrame(columns=["name", "lat", "lon", "kind"])
        d = pd.concat(pd.read_csv(io.StringIO(t)) for t in parts)
        xy = d.c.str.extract(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)").astype(float)
        kind = d.k.str.endswith("Q131681").map({True: "reservoir", False: ""})
        pd.DataFrame(dict(name=d.n, lat=xy[1], lon=xy[0], kind=kind)).dropna().drop_duplicates().to_parquet(path)
    return pd.read_parquet(path)


LANG = {"AT": "de", "BE": "nl", "BG": "bg", "HR": "hr", "CY": "el", "CZ": "cs", "DK": "da", "EE": "et", "FI": "fi",
        "FR": "fr", "DE": "de", "GR": "el", "HU": "hu", "IE": "en", "IT": "it", "LV": "lv", "LT": "lt", "LU": "fr",
        "MT": "en", "NL": "nl", "PL": "pl", "PT": "pt", "RO": "ro", "SK": "sk", "SI": "sl", "ES": "es", "SE": "sv"}


def osm(code):
    """Optional: only used where an Overpass extract was saved."""
    path = RAW / "names" / f"osm_{code}.json"
    if not path.exists():
        return pd.DataFrame(columns=["name", "lat", "lon", "kind"])
    rows = []
    for e in json.loads(path.read_text("utf-8")):
        p, t = e.get("center") or e, e["tags"]
        rows.append((t.get("name:ro") if code == "RO" and "name:ro" in t else t.get("name"), p["lat"], p["lon"],
                     t.get("water") or t.get("landuse") or ""))
    return pd.DataFrame(rows, columns=["name", "lat", "lon", "kind"])


def dammed(lakes, code):
    """Ids of lakes held by a dam: Global Dam Watch everywhere, plus OpenStreetMap where it was saved."""
    folder = RAW / "gdw" / "GDW_v1_0.gdb"
    metric = lakes[["hylak_id", "geometry"]].to_crs(3035)
    found = set()
    box = tuple(lakes.total_bounds)
    held = pyogrio.read_dataframe(folder, layer="GDW_reservoirs_v1_0", bbox=box, columns=["GDW_ID"]).to_crs(3035)
    held["geometry"] = held.make_valid()
    pairs = gpd.sjoin(metric, held, predicate="intersects")
    shared = pairs.geometry.intersection(gpd.GeoSeries(held.geometry.loc[pairs.index_right].values, index=pairs.index, crs=3035), align=False)
    found |= set(pairs.hylak_id[shared.area > 0.3 * pairs.area])
    points = pyogrio.read_dataframe(folder, layer="GDW_barriers_v1_0", bbox=box, columns=["GDW_ID"]).to_crs(3035)
    near = metric.assign(geometry=metric.buffer(200))
    found |= set(gpd.sjoin(near, points[["geometry"]], predicate="contains").hylak_id)
    ponds = set()
    path = RAW / "names" / f"dams_{code}.json"
    if path.exists():
        rows = []
        for e in json.loads(path.read_text("utf-8")):
            p, t = e.get("center") or e, e["tags"]
            fish = "fishpond" in t.get("water", "") or t.get("landuse") == "aquaculture"
            rows.append((p["lon"], p["lat"], fish))
        d = pd.DataFrame(rows, columns=["x", "y", "fish"])
        d = gpd.GeoDataFrame(d[["fish"]], geometry=gpd.points_from_xy(d.x, d.y), crs=4326).to_crs(3035)
        hit = gpd.sjoin(metric.assign(geometry=metric.buffer(60)), d, predicate="contains")
        ponds = set(hit.hylak_id[hit.fish])
        found |= set(hit.hylak_id[~hit.fish])
    return found, ponds


# Bulgarian: the official 2009 system. Greek: ELOT 743, simplified.
BULGARIAN = dict(zip("абвгдезийклмнопрстуфхъью", "abvgdeziyklmnoprstufhayu"), ж="zh", ц="ts", ч="ch", ш="sh", щ="sht", я="ya")
BULGARIAN["ю"], BULGARIAN["ь"] = "yu", "y"
GREEK = dict(zip("αβγδεζηικλμνξοπρσςτυφω", "avgdeziiklmnxoprsstyfo"), θ="th", χ="ch", ψ="ps")
GREEK_PAIRS = {"ου": "ou", "αυ": "av", "ευ": "ev", "γγ": "ng", "γκ": "gk", "μπ": "b"}


def latin(name):
    """Greek and Cyrillic names in Latin letters; other names stay as they are."""
    if not any("\u0370" <= ch <= "\u04ff" or "\u1f00" <= ch <= "\u1fff" for ch in name):
        return name
    words = []
    for word in name.split():
        w = unicodedata.normalize("NFC", word.lower().replace("й", "\0"))
        w = "".join(ch for ch in unicodedata.normalize("NFD", w) if not unicodedata.combining(ch)).replace("\0", "й")
        out, i = "", 0
        while i < len(w):
            pair = GREEK_PAIRS.get(w[i:i + 2])
            out += pair or BULGARIAN.get(w[i]) or GREEK.get(w[i]) or w[i]
            i += 2 if pair else 1
        words.append(out[:1].upper() + out[1:] if word[:1].isupper() else out)
    return " ".join(words)


def _nice(name):
    name = re.sub(r"\s+", " ", str(name)).strip()
    # the older cedilla letters are the wrong ones for Romanian
    return name.translate(str.maketrans("ŞşŢţ", "ȘșȚț"))


# names that no source writes properly
FIXED = {14221: "Balta Albă"}


def _bare(name):
    plain = unicodedata.normalize("NFD", name.lower())
    return "".join(ch for ch in plain if ch.isalnum())


def attach(lakes, code):
    """Adds `name`, `near` (closest settlement) and `managed` (reservoir or fishpond: people set the level).
    The most trusted source with a point on the lake wins; the shortest name breaks ties."""
    metric = lakes[["hylak_id", "geometry"]].to_crs(3035)
    metric["geometry"] = metric.buffer(100)
    names, kinds, seen = {}, {}, {}
    own = lakes.set_index("hylak_id").lake_name.dropna()
    for source in (osm, wikidata, geonames):
        d = source(code)
        d = d[d.name.fillna("").astype(str).str.len() > 1]
        if d.empty:
            continue
        pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon.astype(float), d.lat.astype(float)), crs=4326).to_crs(3035)
        hit = gpd.sjoin(pts, metric, predicate="within")
        for hid, g in hit.groupby("hylak_id"):
            seen.setdefault(hid, []).extend(map(_nice, g.name.astype(str)))
            names.setdefault(hid, _nice(min(g.name.astype(str), key=len)))
            for k in g.kind:
                if k in ("reservoir", "fishpond", "aquaculture", "basin"):
                    kinds.setdefault(hid, "reservoir" if k in ("reservoir", "basin") else "fishpond")
    for hid, n in own.items():
        if n:
            names.setdefault(hid, _nice(n))
    names.update({k: v for k, v in FIXED.items() if k in set(lakes.hylak_id)})
    # same name with and without accents: keep the properly written one
    for hid, n in names.items():
        same = [m for m in seen.get(hid, []) if _bare(m) == _bare(n)] or [n]
        best = max(same, key=lambda m: sum(ord(ch) > 127 for ch in m))
        best = latin(best)
        names[hid] = best[0].upper() + best[1:]
    out = lakes.copy()
    out["name"] = out.hylak_id.map(names)
    out["kind"] = out.hylak_id.map(kinds).fillna("")
    held, ponds = dammed(lakes, code)
    out.loc[(out.kind == "") & out.hylak_id.isin(ponds), "kind"] = "fishpond"
    out.loc[(out.kind == "") & (out.lake_type.isin([2, 3]) | out.hylak_id.isin(held)), "kind"] = "reservoir"
    p = places(code)
    p = gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p.lon.astype(float), p.lat.astype(float)), crs=4326).to_crs(3035)
    near = gpd.sjoin_nearest(metric, p[["name", "geometry"]]).drop_duplicates("hylak_id").set_index("hylak_id").name
    out["near"] = out.hylak_id.map(near).map(_nice)
    return out
