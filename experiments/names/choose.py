"""Chooses a name for each lake that GeoNames, Wikidata and HydroLAKES had left nameless, from what gather.py brought.

    python experiments/names/choose.py data/raw/names/found      # writes found.csv and left.csv

The rules, strongest first. A name is only taken for the water itself, never invented from a village nearby.
 area     an OpenStreetMap water with a name holds at least 5 of 8 points spread over the lake
 dam      Global Dam Watch links the lake to a dam: the dam's name
 wikidata a lake, reservoir or lagoon of Wikidata lies inside the outline
 label    OpenStreetMap has one name for the water as a mere point inside the outline
 barrier  a named dam of OpenStreetMap touches the lake
 parts    the outline covers several named ponds: up to three names, joined by " / "
 river    the outline is a stretch of a named river, a bay, a harbour or a marsh: that name
Names from OpenStreetMap are under the ODbL. The monthly world lakes are published under CC BY, so for them only `dam` and `wikidata` count."""
import csv
import json
from pathlib import Path
import re
import sys

import geopandas as gpd
import pandas as pd

from luciu.names import GENERIC, _bare, _nice, latin, places

HERE = Path(__file__).parent
FLOWS = {"river", "stream", "canal", "harbour", "ditch", "moat", "lock", "rapids"}
# further words that only say "lake", "pond", "dam" or "number so-and-so"
MORE = set("""iaz iazuri iazurile balti baltile helesteie elesteu elesteul elesteele pescaria amenajarea piscicola baraj barajul barrage presa represa staw stawy rybnik
    ribnjak ribnjaci halasto to tava viztarozo tarozo dam weir pond ponds lakes embassament encoro azud tv tvenkinys hranice nadrz vodna plas gravel pit
    lacul mare mic mica nou noua vechi veche nr no unu doi trei bazin bazinul acumulari priza polder new old big small sjon saline salina salinas""".split())


SPELLED = {"Camligoze": "Çamlıgöze",         # as in Wikidata, Q1090346, the dam itself
           "Lake Ghioroc": "Lacul Ghioroc"}  # Wikidata has only the English label
SHORT = {r"^Acum\.? ": "Acumularea ", r" tv\.$": " tvenkinys", r"^[Yy]az\. ": "Yazovir ", r"\bSONTEA\b": "Șontea",
         r"^Ež\. ": "Ežeras ", r"^(.+) / \1$": r"\1"}
# read by eye and refused
WRONG = {"Lacus Ligustinus": "a lake of Roman times, long silted up",
         "Lincang Mangnuohe Small": "a power station in China, put on the river Olt by mistake"}
LEAVE = {169386: "Global Dam Watch calls it Racova, but OpenStreetMap has that dam 6 km downstream; the village lies between the two",
         1348461: "the pool below the Stânca-Costești dam, not its reservoir"}


def empty(name):
    """True for names like "Iaz", "VI. tó" or "Balta 3", which tell no lake from another."""
    if name in WRONG:
        return True
    words = [_bare(w) for w in re.split(r"[\s'’./–-]+", latin(name))]
    return not any(len(w) > 2 and not w.isdigit() and not re.fullmatch(r"[ivxl]+", w) and w not in GENERIC and w not in MORE for w in words)


def clean(tags, country):
    name = tags.get("name:ro") if country == "RO" and tags.get("name:ro") else tags["name"]
    name = latin(_nice(name.split(";")[0]))
    for short, full in SHORT.items():
        name = re.sub(short, full, name)
    return name[0].upper() + name[1:]


def sort_of(tags):
    if tags.get("place") in ("islet", "island", "region"):
        return None
    if re.match(r"(Lacul|Acumularea|Amenajarea|Balta|Iazul) |(?!Canal).+ (Lake|\d|[IVX]+)$", tags["name"]):
        return "water"  # called a lake, though the map marks some of these in Romania as rivers or marshes
    if tags.get("water") in FLOWS or tags.get("waterway") in ("dock", "riverbank", "river"):
        return "flow"
    if tags.get("natural") == "water" or tags.get("water") or tags.get("landuse") in ("reservoir", "basin", "aquaculture", "salt_pond"):
        return "water"
    return "flow" if tags.get("natural") in ("bay", "strait", "wetland") else None


def accents(name, country, spot, reach=0.6):
    """Global Dam Watch writes "Dragasani"; the town next to it is called Drăgășani."""
    p = places(country)
    p = p[(p.lat.astype(float) - spot.y).abs().lt(reach) & (p.lon.astype(float) - spot.x).abs().lt(reach)]
    words = {}
    for w in {w for n in p.name for w in re.split(r"[\s-]+", n)}:
        words.setdefault(_bare(w), set()).add(_nice(w))
    # only where every place nearby writes the word the same way
    return " ".join(next(iter(words[_bare(w)])) if len(words.get(_bare(w), ())) == 1 else w for w in name.split())


def choose(lake, points, dam, wiki, near, rivers=()):
    """`points`: {area id: (points inside, tags)}; `dam`, `wiki`, `near`: candidates, may be empty; `rivers`: bare names of dammed rivers. Returns (name, rule, reference) or None."""
    free = lake.c == "W"  # nothing from OpenStreetMap
    held = {}
    for ref, (n, tags) in points.items():
        kind, name = sort_of(tags), clean(tags, lake.c)
        if kind == "water" and _bare(re.sub(r"^(La|Le|Rio|Río) ", "", name)) in rivers and tags.get("water") not in ("lake", "lagoon", "estuary"):
            kind = "flow"
        if kind and not empty(name):
            k = held.setdefault((kind, name), [0, ref])
            k[0] += n
    water = sorted(((n, -len(name), name, ref) for (kind, name), (n, ref) in held.items() if kind == "water"), reverse=True)
    if not free and water and water[0][0] >= 5:
        return water[0][2], "area", f"osm:{water[0][3]}"
    if free and wiki:
        return wiki[0][0], "wikidata", f"wikidata:{wiki[0][1]}"
    if dam is not None:
        name = dam["RES_NAME"] if isinstance(dam["RES_NAME"], str) and dam["RES_NAME"] else dam["DAM_NAME"]
        if isinstance(name, str) and not empty(name):
            return (SPELLED.get(name, name) if free else accents(name, lake.c, lake.geometry.centroid)), "dam", f"gdw:{dam['GDW_ID']}"
    if wiki:
        return *wiki[0][:1], "wikidata", f"wikidata:{wiki[0][1]}"
    if free:
        return None
    inside = {}
    for k in near:
        if k["what"] == "water" and k["inside"] and not empty(k["name"]):
            inside.setdefault(k["name"], k["ref"])
    if len(inside) == 1 and not water and "node" in next(iter(inside.values())):  # a pond drawn there may be only a corner of the lake
        return *inside, "label", next(iter(inside.values()))
    dams = {k["name"]: k["ref"] for k in near if k["what"] == "dam" and k["touches"] and not empty(k["name"])}
    if len(dams) == 1:
        name, ref = next(iter(dams.items()))
        short = re.sub(r"^(Barajul|Baraj|Hidrocentrala|Deversor)\s+", "", name)  # the lake is called after its dam, it is not the dam
        return short[0].upper() + short[1:], "barrier", ref
    names = [(w[2], f"osm:{w[3]}") for w in water] + [k for k in inside.items() if k[0] not in {w[2] for w in water}]
    if len(names) > 1 or (water and water[0][0] >= 4):
        return " / ".join(n for n, _ in names[:3]) + (" / …" if len(names) > 3 else ""), "parts", names[0][1]
    flow = sorted(((n, -len(name), name, ref) for (kind, name), (n, ref) in held.items() if kind == "flow"), reverse=True)
    if flow and flow[0][0] >= 5:
        return flow[0][2], "river", f"osm:{flow[0][3]}"
    return None


def wikidata(rows, lake, country_words):
    """Lakes, not settlements or rivers, whose point lies in the outline; the local or English label first."""
    out = {}
    for r in rows:
        x, y = map(float, re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", r["c"]).groups())
        if re.search(r"lake|reservoir|lagoon|pond|bay|estuary|fjord|oxbow", r["k"] or "") and lake.grown.contains(gpd.points_from_xy([x], [y])[0]):
            out.setdefault(r["q"], {})[r["l"]] = r["n"]
    names = [(next((v[k] for k in (*country_words, "en", "mul", "sv", "ceb") if k in v), next(iter(v.values()))), q) for q, v in out.items()]
    names = [(SPELLED.get(n, latin(_nice(n))), q) for n, q in names if not empty(n)]
    return names if len(names) == 1 else []


if __name__ == "__main__":
    raw = Path(sys.argv[1])
    from luciu.names import LANG
    lakes = gpd.read_parquet(raw / "todo.parquet")
    metric = lakes.geometry.to_crs(6933).buffer(120)
    lakes["grown"], lakes["edge"] = metric.to_crs(4326), lakes.geometry.to_crs(6933).buffer(250).to_crs(4326)
    points, near = {}, {}
    for f in (raw / "in").glob("*.json"):
        for r in json.loads(f.read_text("utf-8")):
            k = points.setdefault(r["lake"], {}).setdefault(r["area"], [0, r["tags"]])
            k[0] += 1
    for f in (raw / "near").glob("*.json"):
        for r in json.loads(f.read_text("utf-8")):
            near.setdefault(r["lake"], []).append(r)
    rivers = set(pd.read_csv(raw / "rivers.csv").river.map(_bare))
    dams = pd.read_csv(raw / "gdw.csv").drop_duplicates("hylak_id").set_index("hylak_id")
    found, left = [], []
    for lake in lakes.itertuples():
        around = []
        for r in near.get(lake.hylak_id, []):
            spot = gpd.points_from_xy([r["lon"]], [r["lat"]])[0]
            around.append(dict(name=clean(r["tags"], lake.c), ref=f"osm:{r['t']}/{r['id']}", what="dam" if r["tags"].get("waterway") in ("dam", "weir") or "power" in r["tags"] else sort_of(r["tags"]),
                               inside=lake.geometry.contains(spot), touches=lake.edge.contains(spot)))
        w = raw / "wd" / f"{lake.hylak_id}.json"
        wiki = wikidata(json.loads(w.read_text("utf-8")), lake, [LANG.get(lake.c, "en")]) if w.exists() else []
        got = choose(lake, points.get(lake.hylak_id, {}), dams.loc[lake.hylak_id] if lake.hylak_id in dams.index else None, wiki, around, rivers)
        got = None if lake.hylak_id in LEAVE else got
        (found if got else left).append((lake.hylak_id, lake.c, *got) if got else (lake.hylak_id, lake.c, round(lake.geometry.centroid.y, 4), round(lake.geometry.centroid.x, 4), lake.lake_area))
    for name, rows, head in (("found.csv", found, "hylak_id country name rule source"), ("left.csv", left, "hylak_id country lat lon km2")):
        with open(HERE / name, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([head.split(), *sorted(rows)])
    d = pd.DataFrame(found, columns="hylak_id country name rule source".split())
    print(f"{len(d)} of {len(lakes)} named, {len(left)} left"), print(d.rule.value_counts().to_string())
