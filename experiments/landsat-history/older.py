"""Do Landsat 5 and 7 agree with the newer satellites, and what do their years change? See OLDER.md, written before the measuring.

    python experiments/landsat-history/older.py"""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import anomaly, observations as obs

HERE = Path(__file__).parent
PILOT = HERE.parent / "pilot" / "results"
ORDER = ("sentinel-2", "landsat-8-9", "landsat-7", "landsat-5")  # the first good month of a year is used


def script(name):
    spec = importlib.util.spec_from_file_location(name + "_of_landsat_history", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run = script("run")
KEY = ["waterbody_id", "observation_period"]


def good(d):
    d = d[d.quality_status == obs.GOOD]
    return d.assign(year=d.observation_period.str[:4].astype(int), month=d.observation_period.str[5:])[KEY + ["year", "month", "open_water_area_ha"]]


def first_good(tables):
    """One row per lake and month, from the first table that has it good. `source` says which."""
    return pd.concat([good(t).assign(source=k) for k, t in tables.items()]).drop_duplicates(KEY, keep="first").reset_index(drop=True)


def link(reference, other, outlines, years):
    """Common good months of two satellites, with the difference in limits. Both tables come from `good` or `first_good`."""
    first, last = years
    reference = reference[reference.year.between(first, last)]
    d = reference.merge(other[KEY + ["open_water_area_ha"]], on=KEY, suffixes=("_r", "_o"))
    d["usual"] = d.waterbody_id.map(reference.groupby("waterbody_id").open_water_area_ha.quantile(.8))
    d["outline"] = d.waterbody_id.map(outlines)
    d["limit"] = run.limit(d.usual, d.outline)
    return d.assign(e=(d.open_water_area_ha_r - d.open_water_area_ha_o) / d.limit)


def lakes_of(d, lakes):
    v = run.verdicts(d)
    rows = []
    for b in lakes:
        g = d[d.waterbody_id == b]
        rows.append(dict(waterbody_id=b, verdict=v.get(b, run.FEW), months=len(g), years=int(g.year.nunique()), median_difference=g.e.median(),
                         p90_difference=g.e.abs().quantile(.9), within_limit=(g.e.abs() <= 1).mean() if len(g) else np.nan))
    return pd.DataFrame(rows)


def judge(tables, outlines):
    """Every good Sentinel-2 month against the same calendar month of earlier years, whichever satellite saw them."""
    mixed, rows = first_good(tables), []
    for body, g in mixed.groupby("waterbody_id"):
        for r in g[g.source == "sentinel-2"].itertuples():
            before = g[g.year < r.year]
            same = before[before.month == r.month]
            usual = float(np.percentile(before.open_water_area_ha, 80)) if len(before) else np.nan
            rows.append(dict(waterbody_id=body, observation_period=r.observation_period, open_water_area_ha=r.open_water_area_ha,
                             **{k.replace("-", "_"): int((same.source == k).sum()) for k in ORDER[1:]},
                             **anomaly.judge(same.open_water_area_ha, r.open_water_area_ha, usual, outlines.get(body, np.nan))))
    return pd.DataFrame(rows)


def compare(now, before):
    """Verdicts now against those of another run, on the months judged there."""
    d = now.merge(before[KEY + ["status"]], on=KEY, suffixes=("", "_before"))
    known = d[d.status_before != anomaly.UNKNOWN]
    odd = known[known.status_before != anomaly.NORMAL]
    return dict(judged_before=len(known), same_verdict=int((known.status == known.status_before).sum()), unusual_before=len(odd), still_unusual=int((odd.status == odd.status_before).sum()),
                changed=known[known.status != known.status_before][KEY + ["status_before", "status", "earlier_years"]].to_dict("records"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    old7, old5, l8 = (obs.read(HERE / "results" / f"observations-{k}.parquet") for k in ("landsat-7", "landsat-5", "landsat-8-9"))
    lakes = sorted(l8.waterbody_id.unique())
    for d, years, method in ((old7, 23, "landsat-7-month-4"), (old5, 13, "landsat-5-month-4")):
        if len(d) != len(lakes) * years * 12 or set(d.method_version) != {method} or (d.quality_status == obs.FAILED).any():
            raise SystemExit(f"{method}: the months are not all there, or were not measured as registered")
    s2, recent = (obs.read(PILOT / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    s2, recent = (d[d.waterbody_id.isin(lakes)] for d in (s2, recent))
    published = pd.read_csv(PILOT / "anomalies.csv")
    outlines = published.groupby("waterbody_id").outline_ha.max().to_dict()
    new = {"sentinel-2": s2, "landsat-8-9": pd.concat([recent, l8])}
    a = link(first_good(new), good(old7), outlines, (2013, 2021))
    b = link(good(old7), good(old5), outlines, (1999, 2011))
    links = {k: lakes_of(d, lakes) for k, d in (("A", a), ("B", b))}
    passed = {k: set(t.waterbody_id[t.verdict == run.AGREES]) for k, t in links.items()}
    may = {"landsat-7": passed["A"], "landsat-5": passed["A"] & passed["B"]}
    tables = {**new, **{k: d[d.waterbody_id.isin(may[k])] for k, d in (("landsat-7", old7), ("landsat-5", old5))}}
    now, with8 = judge(tables, outlines), judge(new, outlines)
    elsewhere = published[~published.waterbody_id.isin(lakes)]
    total = lambda d: int((d.status != anomaly.UNKNOWN).sum() + (elsewhere.status != anomaly.UNKNOWN).sum())
    n = now[(now.waterbody_id == "hydrolakes:171404") & (now.observation_period == "2020-09")]
    out = dict(measured={k: d.quality_status.value_counts().to_dict() for k, d in (("landsat-7", old7), ("landsat-5", old5))},
               links={k: t.verdict.value_counts().to_dict() for k, t in links.items()}, may_supply={k: sorted(v) for k, v in may.items()},
               pilot_months=len(published), judged_published=int((published.status != anomaly.UNKNOWN).sum()), judged_with_landsat_8=total(with8), judged_now=total(now),
               against_landsat_8_years=compare(now, with8), against_published=compare(now, published), nuntasi_september_2020=n.to_dict("records"))
    (HERE / "older.json").write_text(json.dumps(out, indent=1, default=lambda x: x.item()), "utf-8", newline="\n")
    pd.concat([t.assign(link=k) for k, t in links.items()]).round(3).to_csv(HERE / "older-lakes.csv", index=False, lineterminator="\n")
    now.merge(with8[KEY + ["status"]], on=KEY, suffixes=("", "_with_landsat_8")).round(5).to_csv(HERE / "older.csv", index=False, lineterminator="\n")
    print(json.dumps(out, indent=1, default=lambda x: x.item()))
