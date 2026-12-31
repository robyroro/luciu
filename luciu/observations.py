"""The observation table: one row per water body, period and sensor, the same for months, seasons, summers and years.

A period without a trustworthy area has an empty area and a status that says why. An area of 0 always means that the place
was seen and held no open water. The columns are explained in docs/observations.md."""
from calendar import monthrange

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .store import atomic

VERSION = "luciu-observation/1"
GOOD = "good"                         # two clear looks or more
SINGLE = "single_look"                # one clear look: thin haze can halve a lake, so it is shown but never used as evidence
BRIGHT = "snow_ice_or_salt"           # white in the image; the bands used here cannot tell these from each other or from water
CONFLICT = "conflicting_evidence"   # clear, but the evidence contradicts itself: sun glint, black water, or looks days apart that do not agree
HIDDEN, NO_IMAGE = "insufficient_coverage", "no_imagery"  # clouds or gaps; nothing to look at
FAILED, FEW = "read_failed", "insufficient_months"                    # to be tried again; an average over too few months
WITH_AREA, WITHOUT_AREA = (GOOD, SINGLE), (BRIGHT, CONFLICT, HIDDEN, NO_IMAGE, FAILED, FEW)

COLUMNS = pa.schema([
    ("waterbody_id", pa.string()), ("observation_period", pa.string()), ("period_type", pa.string()),
    ("period_start", pa.string()), ("period_end", pa.string()),
    ("open_water_area_ha", pa.float64()), ("smallest_look_ha", pa.float64()), ("largest_look_ha", pa.float64()),
    ("quality_status", pa.string()), ("data_coverage", pa.float64()), ("unknown_pixel_fraction", pa.float64()),
    ("bright_fraction", pa.float64()), ("rim_water_fraction", pa.float64()), ("median_clear_looks", pa.float64()), ("valid_observation_count", pa.int32()),
    ("candidate_count", pa.int32()), ("doubtful_looks", pa.int32()), ("conflict_fraction", pa.float64()), ("look_disagreement_fraction", pa.float64()), ("sensor", pa.string()), ("spatial_resolution_m", pa.float64()),
    ("scene_ids", pa.list_(pa.string())), ("observation_dates", pa.list_(pa.string())),
    ("method_version", pa.string()), ("outline_source", pa.string()), ("settings", pa.string()), ("processing_timestamp", pa.string()),
])
KEY = ["waterbody_id", "sensor", "period_type", "observation_period"]


def month(year, m):
    return dict(observation_period=f"{year}-{m:02d}", period_type="month", period_start=f"{year}-{m:02d}-01",
                period_end=f"{year}-{m:02d}-{monthrange(year, m)[1]}")


def table(rows):
    d = pd.DataFrame(rows).reindex(columns=COLUMNS.names)
    for k in ("scene_ids", "observation_dates"):
        d[k] = [list(v) if isinstance(v, (list, tuple, np.ndarray)) else [] for v in d[k]]
    check(d)
    return d.sort_values(KEY).reset_index(drop=True)


def check(d):
    """Refuses a table that breaks the promises above."""
    area, status = d.open_water_area_ha.astype(float), d.quality_status
    wrong = ~status.isin(WITH_AREA + WITHOUT_AREA)
    if wrong.any():
        raise ValueError(f"unknown quality_status {sorted(set(status[wrong].astype(str)))}")
    if (status.isin(WITHOUT_AREA) & area.notna()).any():
        raise ValueError("a period without enough evidence must not carry an area")
    if (status.isin(WITH_AREA) & (area.isna() | (area < 0) | np.isinf(area))).any():
        raise ValueError("an accepted period needs an area of zero or more")
    if d.duplicated(KEY).any():
        raise ValueError("the same water body, sensor and period appears twice")


def write(d, path):
    """Parquet keeps types and lists; CSV joins lists with a space."""
    check(d)
    with atomic(path) as t:
        if str(path).endswith(".parquet"):
            pq.write_table(pa.Table.from_pandas(d, COLUMNS.with_metadata({"schema": VERSION}), preserve_index=False), t, compression="zstd")
        else:
            flat = d.assign(scene_ids=d.scene_ids.map(" ".join), observation_dates=d.observation_dates.map(" ".join))
            flat.to_csv(t, index=False, encoding="utf-8", lineterminator="\n")


def read(path):
    if str(path).endswith(".parquet"):
        t = pq.read_table(path)
        found = (t.schema.metadata or {}).get(b"schema", b"").decode()
        if found != VERSION:
            raise ValueError(f"{path} holds {found or 'an unknown layout'}, not {VERSION}")
        return table(t.to_pandas())
    d = pd.read_csv(path, keep_default_na=True)
    return table(d.assign(scene_ids=d.scene_ids.fillna("").str.split(), observation_dates=d.observation_dates.fillna("").astype(str).str.split()))


# ---------- longer periods ----------

SEASONS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}


def local_season(m, lat):
    """What a calendar month is called where the lake lies. Between the tropics the four seasons say little about water."""
    if abs(lat) < 23.44:
        return "tropical"
    names = dict(DJF="winter", MAM="spring", JJA="summer", SON="autumn")
    return names[SEASONS[m if lat > 0 else (m + 5) % 12 + 1]]


def aggregate(months, to="season"):
    """Mean area of the months with status "good". A season needs 2 of its 3 months; a year needs 9 of 12, with at least 2 in every season,
    because a year seen only when the lake is full would look like a full year. December counts towards the next year's DJF."""
    d = months[months.period_type == "month"].copy()
    year, m = d.observation_period.str[:4].astype(int), d.observation_period.str[5:].astype(int)
    d["_season"] = m.map(SEASONS)
    if to == "season":
        d["_period"], expected, needed = (year + (m == 12)).astype(str) + "-" + d["_season"], 3, 2
    elif to == "year":
        d["_period"], expected, needed = year.astype(str), 12, 9
    else:
        raise ValueError("aggregate to 'season' or 'year'")
    rows = []
    for (body, sensor, period), g in d.groupby(["waterbody_id", "sensor", "_period"]):
        for k in ("method_version", "settings", "outline_source"):
            if g[k].nunique() > 1:
                raise ValueError(f"{body} {period}: months measured in different ways ({k}) cannot be averaged")
        ok = g[g.quality_status == GOOD]
        enough = len(ok) >= needed and (to == "season" or (len(ok._season.unique()) == 4 and ok._season.value_counts().min() >= 2))
        first = g.iloc[0]
        rows.append(dict(
            waterbody_id=body, observation_period=period, period_type=to, period_start=g.period_start.min(), period_end=g.period_end.max(),
            open_water_area_ha=ok.open_water_area_ha.mean() if enough else np.nan, smallest_look_ha=ok.smallest_look_ha.min(),
            largest_look_ha=ok.largest_look_ha.max(), quality_status=GOOD if enough else FEW,
            data_coverage=len(ok) / expected, unknown_pixel_fraction=ok.unknown_pixel_fraction.mean(), bright_fraction=g.bright_fraction.mean(),
            rim_water_fraction=ok.rim_water_fraction.max(),
            median_clear_looks=ok.median_clear_looks.median(), valid_observation_count=int(ok.valid_observation_count.sum()),
            candidate_count=int(g.candidate_count.sum()), doubtful_looks=int(g.doubtful_looks.sum()), conflict_fraction=ok.conflict_fraction.max(),
            look_disagreement_fraction=ok.look_disagreement_fraction.max(), sensor=sensor, spatial_resolution_m=first.spatial_resolution_m,
            scene_ids=[s for v in ok.scene_ids for s in v], observation_dates=[s for v in ok.observation_dates for s in v],
            method_version=first.method_version + "+mean-of-months", outline_source=first.outline_source, settings=first.settings,
            processing_timestamp=g.processing_timestamp.max()))
    return table(rows)


def from_summers(csv, months=(7, 9), method="s2-summer-1"):
    """The published summer tables in this layout. What they did not record stays empty."""
    rows = []
    for r in csv.to_dict("records"):
        for k in [k for k in csv.columns if k.startswith("ha_")]:
            y, missing = k[3:], pd.isna(r[k])
            rows.append(dict(waterbody_id=f"hydrolakes:{r['hylak_id']}", observation_period=f"{y}-{months[0]:02d}/{y}-{months[1]:02d}",
                             period_type="summer", period_start=f"{y}-{months[0]:02d}-01", period_end=f"{y}-{months[1]:02d}-{monthrange(int(y), months[1])[1]}",
                             open_water_area_ha=r[k], quality_status=HIDDEN if missing else GOOD, sensor="sentinel-2",
                             method_version=method, outline_source="HydroLAKES 1.0"))
    return table(rows)
