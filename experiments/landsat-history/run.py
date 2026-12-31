"""May Landsat months stand in as earlier years for Sentinel-2 months? From tables already measured; reads no image.

    python experiments/landsat-history/run.py

The rules were written down in README.md before this was run on real numbers."""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import anomaly, config

HERE = Path(__file__).parent
AGREES, CONSTANT, DISAGREES, FEW = "agrees", "constant difference", "disagrees", "not known"
OFFSET, WITHIN = 0.25, 0.9


def limit(usual, outline):
    """The smallest change that luciu-anomaly/2 can call unusual, in hectares."""
    return np.maximum(anomaly.MIN_CHANGE / 100 * usual, anomaly.MIN_OUTLINE / 100 * outline)


def verdict(e, years, least_months=12, least_years=3):
    """`e`: Sentinel-2 minus Landsat in limits, one per common month."""
    e = np.asarray(e, float)
    if len(e) < least_months or len(set(years)) < least_years:
        return FEW
    middle = np.median(e)
    if (np.abs(e - middle if abs(middle) > OFFSET else e) <= 1).mean() < WITHIN:
        return DISAGREES
    return CONSTANT if abs(middle) > OFFSET else AGREES


def verdicts(d, **least):
    return pd.Series({b: verdict(g.e, g.year, **least) for b, g in d.groupby("waterbody_id")}, dtype=object)


def lake_table(d, v):
    """`worst_month_offset`: the largest median difference of one calendar month, where at least three years are there."""
    rows = []
    for b, g in d.groupby("waterbody_id"):
        m = g.groupby("month").e.agg(["median", "size"])
        m = m["median"][m["size"] >= 3]
        rows.append(dict(waterbody_id=b, experiment=g.experiment.iloc[0], verdict=v[b], months=len(g), years=g.year.nunique(), usual_ha=g.usual.iloc[0],
                         outline_ha=g.outline.iloc[0], limit_ha=g.limit.iloc[0], median_difference_ha=(g.s - g.l).median(), median_difference=g.e.median(),
                         p90_difference=g.e.abs().quantile(.9), within_limit=(g.e.abs() <= 1).mean(), worst_month_offset=m[m.abs().idxmax()] if len(m) else np.nan))
    return pd.DataFrame(rows)


def swap(d, years=4):
    """Each month against the same calendar month of the other years, seen by one satellite and by the other."""
    rows = []
    for (b, m), g in d.groupby(["waterbody_id", "month"]):
        if len(g) != years + 1:
            continue
        for i in range(len(g)):
            now, rest = g.iloc[i], g.drop(g.index[i])
            rows.append(dict(waterbody_id=b, observation_period=now.observation_period, **{
                k: anomaly.judge(rest[k], now.s, now.usual, now.outline, min_years=years)["status"] for k in "sl"}))
    return pd.DataFrame(rows, columns=["waterbody_id", "observation_period", "s", "l"])


def swapped(t):
    odd = t[["s", "l"]] != anomaly.NORMAL
    return dict(lakes=int(t.waterbody_id.nunique()), months=len(t), same_pct=share(t.s == t.l), reversed=int((odd.s & odd.l & (t.s != t.l)).sum()),
                unusual_with_sentinel_2=int(odd.s.sum()), unusual_with_landsat=int(odd.l.sum()), both=int((odd.s & odd.l & (t.s == t.l)).sum()),
                extra_points=round(float(100 * (odd.l.mean() - odd.s.mean())), 2) if len(t) else None)


def share(x):
    return round(float(100 * np.mean(x)), 1) if len(x) else None


def lasting(d):
    early, late = d[d.year <= 2023], d[d.year > 2023]
    v = verdicts(early, least_months=8, least_years=2)
    late = late.assign(v=late.waterbody_id.map(v).fillna(FEW))
    return {k: dict(lakes=int(g.waterbody_id.nunique()), later_months=len(g), within_limit_pct=share(g.e.abs() <= 1), median_difference=round(float(g.e.median()), 3))
            for k, g in late.groupby("v")}


def step(h, year):
    """Median change of the lakes, in % of their size, between the four summers from `year` and the four that end two years before it."""
    a = h.loc[:, year - 5:year - 2]
    b = h.loc[:, year:year + 3]
    ok = (a.notna().sum(axis=1) >= 3) & (b.notna().sum(axis=1) >= 3)
    a, b = a[ok].median(axis=1), b[ok].median(axis=1)
    size = np.maximum(a, b)
    r = (100 * (b - a) / size)[size > 0]
    return dict(year=year, lakes=len(r), median_pct=round(float(r.median()), 2), typical_size_pct=round(float(r.abs().median()), 2))


def older():
    files = sorted(config.CACHE.glob("history_*.parquet"))
    if not files:
        return None
    h = pd.concat(map(pd.read_parquet, files)).drop_duplicates(["hylak_id", "year"])
    h = h[h.unknown <= config.MAX_UNKNOWN].pivot(index="hylak_id", columns="year", values="area_ha")
    return dict(landsat_5_to_8=step(h, 2013), landsat_5_and_7=[step(h, y) for y in range(1990, 2009)], landsat_8_and_9_only=[step(h, y) for y in range(2018, 2024)])


def by_satellite(d):
    """Found afterwards: months seen by Landsat 8 alone, the only one of the two before 2021."""
    kind = d.scene_ids_l.map(lambda ids: "+".join(sorted({i[:4] for i in ids})))
    return {k: dict(months=len(g), median_difference=round(float(g.e.median()), 3), within_limit_pct=share(g.e.abs() <= 1)) for k, g in d.groupby(kind)}


def reach(good):
    """Found afterwards: how many pilot months could be judged at most, if lakes that agree borrowed Landsat years. `extra`: years before 2016,
    each counted as if its month were good, which is the best case."""
    s2, ls = (pd.read_parquet(HERE.parent / "pilot" / "results" / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    have = [{(b, int(p[:4]), p[5:]) for b, p in d[d.quality_status == "good"][["waterbody_id", "observation_period"]].itertuples(index=False)} for d in (s2, ls)]
    own = {k: sum((k[0], y, k[2]) in have[0] for y in range(2016, k[1])) for k in have[0]}
    gaps = {k: sum((k[0], y, k[2]) in have[1] - have[0] for y in range(2021, k[1])) if k[0] in good else 0 for k in have[0]}
    count = lambda extra: sum(own[k] >= anomaly.MIN_YEARS or (k[0] in good and own[k] + gaps[k] + extra >= anomaly.MIN_YEARS) for k in own)
    return dict(months=len(s2), good=len(own), judged_now=sum(n >= anomaly.MIN_YEARS for n in own.values()), with_landsat_2021_2025=count(0),
                with_landsat_8_from_2013_at_most=count(3), with_all_landsat_from_1985_at_most=count(31))


def load():
    path = HERE.parent / "dry-lakes" / "run.py"
    spec = importlib.util.spec_from_file_location("dry_lakes_run", path)
    dry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dry)
    d = pd.concat([dry.pairs("blind"), dry.pairs("pilot")], ignore_index=True)
    d = d.rename(columns=dict(open_water_area_ha_s="s", open_water_area_ha_l="l"))
    d["limit"] = limit(d.usual, d.outline)
    d["e"] = (d.s - d.l) / d.limit
    return d


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    d = load()
    v = verdicts(d)
    lakes, t = lake_table(d, v), swap(d)
    judged = lakes[lakes.verdict != FEW]
    good = set(lakes.waterbody_id[lakes.verdict == AGREES])
    out = dict(lakes_asked=117, lakes_with_a_common_month=len(lakes), verdicts=lakes.verdict.value_counts().to_dict(),
               agrees_pct_of_judged=share(judged.verdict == AGREES),
               by_experiment={k: g.verdict.value_counts().to_dict() for k, g in lakes.groupby("experiment")},
               swap=dict(all=swapped(t), lakes_that_agree=swapped(t[t.waterbody_id.isin(good)]), other_lakes=swapped(t[~t.waterbody_id.isin(good)])),
               lasting=lasting(d), older_satellites=older(),
               found_afterwards=dict(by_satellite=by_satellite(d[d.waterbody_id.isin(good)]), pilot_months=reach(good),
                                     lakes_with_unusual_months=int(t.waterbody_id[(t[["s", "l"]] != anomaly.NORMAL).any(axis=1)].nunique())))
    (HERE / "results.json").write_text(json.dumps(out, indent=1), "utf-8", newline="\n")
    lakes.sort_values(["verdict", "waterbody_id"]).round(3).to_csv(HERE / "lakes.csv", index=False, lineterminator="\n")
    print(json.dumps(out, indent=1))
