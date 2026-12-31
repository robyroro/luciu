"""Would the published verdicts survive other reasonable choices? Works on the published tables, nothing is downloaded."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from luciu.trends import benjamini_hochberg, mann_kendall_p, verdict

Y = np.arange(2016, 2027)
COLS = [f"ha_{y}" for y in Y]


@lru_cache
def orders(n):
    """Exact distribution of the number of rising pairs among n values without ties."""
    d = np.array([1.0])
    for k in range(2, n + 1):
        d = np.convolve(d, np.ones(k) / k)
    return d


def exact_p(x):
    x = np.asarray(x, float)
    n = len(x)
    i, j = np.triu_indices(n, 1)
    s = np.sign(x[j] - x[i]).sum()
    if s == 0 or len(np.unique(x)) < n:
        return mann_kendall_p(x)
    up, d = int((abs(s) + n * (n - 1) / 2) / 2), orders(n)
    return float(min(1, 2 * d[up:].sum()))


def lag1(x, t):
    e = x - np.polyval(np.polyfit(t, x, 1), t)
    return float((e[1:] * e[:-1]).sum() / (e * e).sum()) if (e * e).sum() > 0 else 0.0


def corrected_p(x, t):
    """Mann-Kendall with the variance raised for serial correlation (effective sample size of an AR(1) process).
    The lag-1 estimate from n values is biased low by about (1 + 4r)/n, so it is put right first."""
    n, r = len(x), lag1(x, t)
    r = min(max((n * r + 1) / (n - 4), 0), 0.9)
    k = np.arange(1, n)
    inflate = 1 + 2 * ((1 - k / n) * r ** k).sum()
    z = stats.norm.isf(mann_kendall_p(x) / 2) / np.sqrt(inflate)
    return float(2 * stats.norm.sf(z))


def verdicts(d, years=Y, p_of=lambda x, t: mann_kendall_p(x), size="p80", family="country", clip=True):
    rows = []
    for c, a in zip(d.country, d[[f"ha_{y}" for y in years]].to_numpy()):
        ok = ~np.isnan(a)
        t, x = years[ok].astype(float), a[ok]
        ref = {"p80": lambda: np.percentile(x, 80), "median": lambda: np.median(x), "max": lambda: x.max(), "first3": lambda: x[:3].mean()}[size]() if len(x) >= 8 else 0
        if ref <= 0:
            rows.append((c, np.nan, np.nan, np.nan, np.nan))
            continue
        slope, _, lo, hi = stats.theilslopes(x, t, .95)
        v = [k * 1000 / ref for k in (slope, lo, hi)]
        rows.append((c, *([max(k, -100) for k in v] if clip else v), p_of(x, t)))
    r = pd.DataFrame(rows, columns=["country", "ch", "lo", "hi", "p"], index=d.index)
    v, ok = pd.Series("no verdict", d.index), r.p.notna()
    groups = [r[ok].index] if family == "all" else [g.index for _, g in r[ok].groupby("country")]
    for g in groups:
        q = benjamini_hochberg(r.p[g])
        v[g] = [verdict(k.ch, k.lo, k.hi, kq) for k, kq in zip(r.loc[g].itertuples(), q)]
    return v


CASES = {
    "as published": {}, "exact Mann-Kendall distribution": dict(p_of=lambda x, t: exact_p(x)),
    "corrected for serial correlation": dict(p_of=corrected_p), "all countries one family": dict(family="all"),
    "relative to the median summer": dict(size="median"), "relative to the largest summer": dict(size="max"),
    "relative to the first three summers": dict(size="first3"), "not limited to -100%": dict(clip=False),
    "without 2016": dict(years=Y[1:]), "without 2016-2018": dict(years=Y[3:]), "without 2024-2026": dict(years=Y[:-3]),
}


def false_alarms(n, rho, sims=4000):
    rng = np.random.default_rng(n * 100 + int(rho * 10))
    e = rng.normal(size=(sims, n))
    for i in range(1, n):
        e[:, i] = rho * e[:, i - 1] + np.sqrt(1 - rho ** 2) * e[:, i]
    t = np.arange(n, dtype=float)
    return {k: round(float(np.mean([f(x) <= .05 for x in e])), 3) for k, f in
            (("published", mann_kendall_p), ("exact", exact_p), ("corrected", lambda x: corrected_p(x, t)))}


def case(job):
    area, name = job
    return verdicts(pd.read_csv(f"web/data/{area}.csv"), **CASES[name])


if __name__ == "__main__":
    jobs = [(area, name) for area in ("EU", "RO") for name in CASES]
    sims = [(n, r) for n in (8, 11) for r in (0, .3, .6)]
    with ProcessPoolExecutor(8) as pool:
        alarms = [pool.submit(false_alarms, *k) for k in sims]
        done = dict(zip(jobs, pool.map(case, jobs)))
        out = dict(false_alarms_at_5pct={f"{n} summers, serial correlation {r}": f.result() for (n, r), f in zip(sims, alarms)}, areas={})
    for area in ("RO", "EU"):
        d = pd.read_csv(f"web/data/{area}.csv")
        base, res = d.verdict, {}
        for name in CASES:
            v = done[area, name]
            res[name] = dict(v.value_counts().to_dict(), shrinking_kept=int(((base == "shrinking") & (v == "shrinking")).sum()),
                             opposite=int((((base == "shrinking") & (v == "growing")) | ((base == "growing") & (v == "shrinking"))).sum()))
        a, f3, l3 = d[COLS], d.mean_2016_2018_ha, d.mean_2024_2026_ha
        whole = a.notna().all(axis=1)
        first, last = a[COLS[:3]].mean(axis=1), a[COLS[-3:]].mean(axis=1)
        moved = (a[COLS[:3]].isna().any(axis=1) | a[COLS[-3:]].isna().any(axis=1))
        shift = 100 * ((first - f3).abs().combine((last - l3).abs(), max) / d.usual_ha)[moved]
        r = [lag1(x, Y.astype(float)) for x in a[whole].to_numpy()]
        out["areas"][area] = dict(lakes=len(d), verdicts=res, median_lag1=round(float(np.median(r)), 3),
                                  windows=dict(lakes_with_other_years=int(moved.sum()), largest_shift_pct=round(float(shift.max()), 2) if len(shift) else 0,
                                               median_shift_pct=round(float(shift.median()), 2) if len(shift) else 0),
                                  at_the_limit=dict(point=int((d.change_pct_per_decade <= -100).sum()), lower_end=int((d.change_low95 <= -100).sum())))
        print(area, "lag1", out["areas"][area]["median_lag1"], out["areas"][area]["windows"])
        for k, v in res.items():
            print(f"  {k:38s}", v)
    rng = np.random.default_rng(0)
    out["median_lag1_of_pure_noise_11"] = round(float(np.median([lag1(x, Y.astype(float)) for x in rng.normal(size=(4000, 11))])), 3)
    print(out["false_alarms_at_5pct"], out["median_lag1_of_pure_noise_11"])
    Path(__file__).with_name("results.json").write_text(json.dumps(out, indent=1), "utf-8")
