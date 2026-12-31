"""Water bodies anywhere on Earth, picked from HydroLAKES by place, size, kind or id.

    python -m luciu.catalog --country Kenya --min-km2 10
    python -m luciu.catalog --bounds 170 -48 -170 -34 --kind reservoir     # west > east crosses the 180th meridian

HydroLAKES 1.0 lists 1.43 million lakes of at least 10 ha, drawn mostly from images of around 2000 to 2010. Lakes made later
are missing, and so are smaller ones, which are most of the lakes on Earth by number. `country` is the country of the outlet,
so a lake shared by two countries is listed under one of them. `kind` is "reservoir" only for dams listed in GRanD."""
import argparse
from difflib import get_close_matches
import hashlib

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely

from . import config as c
from . import lakes as source
from .store import atomic

FIELDS = ["Hylak_id", "Lake_name", "Country", "Continent", "Lake_type", "Lake_area", "Elevation"]
KINDS = {1: "lake", 2: "reservoir", 3: "controlled lake"}
METRES_PER_DEGREE = 111_320


# ---------- outlines ----------

def unwrap(geometry):
    """An outline across the 180th meridian, in one piece: longitudes run on past 180 instead of jumping to -180."""
    west, _, east, _ = geometry.bounds
    if east - west <= 180:
        return geometry
    return shapely.transform(geometry, lambda xy: np.column_stack([np.where(xy[:, 0] < 0, xy[:, 0] + 360, xy[:, 0]), xy[:, 1]]))


def beside(geometry, lon):
    """The same outline, moved by whole turns of the globe to lie next to `lon`. Pieces cut at 180 come together."""
    parts = [unwrap(g) for g in getattr(geometry, "geoms", [geometry])]
    moved = [shapely.transform(g, lambda xy, k=360 * round((lon - g.centroid.x) / 360): xy + [k, 0]) for g in parts]
    return shapely.union_all(moved) if len(moved) > 1 else moved[0]


def tidy(shapes):
    """Outlines in degrees, valid and polygonal; says which shape is wrong instead of measuring nonsense."""
    if shapes.crs is None:
        raise ValueError("the outlines have no coordinate system")
    g = shapes.geometry.to_crs(4326)
    out = []
    for i, shape in g.items():
        if shape is None or shape.is_empty:
            raise ValueError(f"every shape must be a polygon (shape {i} is empty)")
        if shape.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"every shape must be a polygon (shape {i} is a {shape.geom_type})")
        w, s, e, n = shape.bounds
        if not np.isfinite([w, s, e, n]).all() or w < -180 or e > 360 or s < -90 or n > 90:
            raise ValueError(f"shape {i} lies outside the globe; is its coordinate system right?")
        if not shape.is_valid:
            fixed = shapely.make_valid(shape)
            shape = shapely.union_all([p for p in getattr(fixed, "geoms", [fixed]) if p.geom_type in ("Polygon", "MultiPolygon")])
            if shape.is_empty:
                raise ValueError(f"shape {i} has no area")
        out.append(unwrap(shape))
    return shapes.set_geometry(gpd.GeoSeries(out, index=shapes.index, crs=4326))


def own_id(shape):
    """A stable id for an outline that is not in HydroLAKES: the same outline always gets the same one."""
    return "outline:" + hashlib.sha256(shapely.to_wkb(shapely.normalize(shapely.set_precision(shape, 1e-6)))).hexdigest()[:12]


# ---------- HydroLAKES ----------

def index():
    """Attributes and bounds of every lake, without outlines. Built once, about half a minute."""
    path = c.CACHE / f"hydrolakes_{source.SHP.with_suffix('.dbf').stat().st_size}.parquet"
    if not path.exists():
        crs = pyogrio.read_info(source.SHP)["crs"]
        if crs != "EPSG:4326":
            raise ValueError(f"expected HydroLAKES in EPSG:4326, found {crs}")
        d = pyogrio.read_dataframe(source.SHP, columns=FIELDS, read_geometry=False)
        fid, b = pyogrio.read_bounds(source.SHP)
        d = d.rename(columns=str.lower).assign(fid=fid, west=b[0], south=b[1], east=b[2], north=b[3])
        d["kind"] = d.lake_type.map(KINDS)
        with atomic(path) as t:
            d.to_parquet(t)
    return pd.read_parquet(path)


def _known(wanted, column, what):
    names = {n.lower(): n for n in column.dropna().unique()}
    out = []
    for w in [wanted] if isinstance(wanted, str) else wanted:
        w = c.EU.get(w, w)
        if w.lower() not in names:
            close = [names[k] for k in get_close_matches(w.lower(), names)]
            raise ValueError(f"no {what} called {w!r} in HydroLAKES" + (f"; did you mean {', '.join(close)}?" if close else ""))
        out.append(names[w.lower()])
    return out


def pick(table, countries=(), continents=(), bounds=None, ids=(), min_km2=0, max_km2=np.inf, kinds=()):
    """Rows of `index()` that pass every given filter."""
    keep = (table.lake_area >= min_km2) & (table.lake_area <= max_km2)
    if countries:
        keep &= table.country.isin(_known(countries, table.country, "country"))
    if continents:
        keep &= table.continent.isin(_known(continents, table.continent, "continent"))
    if kinds:
        keep &= table.kind.isin(_known(kinds, table.kind, "kind"))
    if bounds is not None:
        west, south, east, north = bounds
        if not (-180 <= west <= 180 and -180 <= east <= 180 and -90 <= south < north <= 90) or west == east:
            raise ValueError("bounds are west, south, east, north in degrees; west may be larger than east across the 180th meridian")
        across = (table.east >= west) | (table.west <= east) if west > east else (table.east >= west) & (table.west <= east)
        keep &= across & (table.north >= south) & (table.south <= north)
    if len(ids):
        missing = set(map(int, ids)) - set(table.hylak_id)
        if missing:
            raise ValueError(f"not in HydroLAKES: {sorted(missing)}")
        keep &= table.hylak_id.isin(list(map(int, ids)))
    return table[keep]


def outlines(rows):
    """Adds the outlines to rows of `index()`."""
    if rows.empty:
        return gpd.GeoDataFrame(rows.drop(columns="fid"), geometry=[], crs=4326)
    g = pyogrio.read_dataframe(source.SHP, fids=rows.fid.to_numpy(), columns=["Hylak_id"]).set_index("Hylak_id").geometry
    out = gpd.GeoDataFrame(rows.drop(columns="fid").reset_index(drop=True), geometry=g.loc[rows.hylak_id].values, crs=4326)
    return tidy(out).assign(waterbody_id="hydrolakes:" + out.hylak_id.astype(str))


def sizes(bodies):
    """Mapped size in hectares of each `hydrolakes:` id. Outlines of your own are not in the catalogue and are left out."""
    ids = {b: int(b.split(":")[1]) for b in bodies if b.startswith("hydrolakes:")}
    area = index().set_index("hylak_id").lake_area if ids else {}
    return {b: 100 * float(area[i]) for b, i in ids.items()}


def select(**filters):
    return outlines(pick(index(), **filters)).reset_index(drop=True)


def around(lakes, metres=None):
    """The lakes and every HydroLAKES neighbour within `metres`, whose water must not be counted twice."""
    metres = metres or 4 * c.BUFFER
    table = index()
    tree = shapely.STRtree(shapely.box(table.west, table.south, table.east, table.north))
    b = lakes.geometry.bounds
    dy = metres / METRES_PER_DEGREE
    dx = dy / np.cos(np.radians(np.minimum(np.maximum(b.miny.abs(), b.maxy.abs()) + dy, 89)))
    hits = tree.query(shapely.box(b.minx - dx, b.miny - dy, b.maxx + dx, b.maxy + dy))[1]
    return outlines(table.iloc[np.unique(hits)]).reset_index(drop=True)


def add_filters(p):
    p.add_argument("--country", action="append", default=[], help="HydroLAKES country name or two-letter EU code; repeat for more")
    p.add_argument("--continent", action="append", default=[])
    p.add_argument("--bounds", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    p.add_argument("--ids", help="comma separated HydroLAKES ids")
    p.add_argument("--min-km2", type=float, default=0.1)
    p.add_argument("--max-km2", type=float, default=np.inf)
    p.add_argument("--kind", action="append", default=[], choices=list(KINDS.values()))


def filters(a):
    return dict(countries=a.country, continents=a.continent, bounds=a.bounds, ids=a.ids.split(",") if a.ids else (),
                min_km2=a.min_km2, max_km2=a.max_km2, kinds=a.kind)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_filters(p)
    p.add_argument("--out", help="write the outlines here (GeoPackage, GeoJSON or GeoParquet)")
    a = p.parse_args()
    found = pick(index(), **filters(a))
    print(f"{len(found):,} lakes, {found.lake_area.sum():,.0f} km²")
    print(found.groupby(["continent", "kind"]).lake_area.agg(lakes="size", km2="sum").round(0).to_string())
    if a.out:
        g = outlines(found)
        g.to_parquet(a.out) if a.out.endswith("parquet") else g.to_file(a.out)
