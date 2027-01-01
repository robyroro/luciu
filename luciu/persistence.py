"""Trend test for summers that resemble their neighbours.

A dry lake tends to be dry again next year. The Mann-Kendall test takes every summer as news, so slow swings pass for trends.
Eleven summers are too few to measure how alike neighbours are, so this is not estimated lake by lake. It comes from a list of
correlations between one summer and the next, found in a longer record of other years (`experiments/summer-2`), and the
distribution of the statistic under "no trend" is simulated with them.

The statistic is Kendall's S, which only looks at the order of the values, so their units and spread do not matter."""
from functools import lru_cache

import numpy as np
from scipy.signal import lfilter

SIMS = 200_000


def lag1(values, years):
    """Correlation of neighbouring summers around a straight line; gaps are skipped. Nan with fewer than 12 neighbours."""
    x, t = np.asarray(values, float), np.asarray(years, float)
    e = x - np.polyval(np.polyfit(t, x, 1), t)
    near = np.diff(t) == 1
    spread = (e * e).mean()
    return float((e[1:] * e[:-1])[near].mean() / spread) if near.sum() >= 12 and spread > 1e-9 * max(1.0, (x * x).mean()) else np.nan


def unbias(r, n):
    """The estimate from n summers around a line is too low by about (2 + 4r)/n."""
    return float(np.clip((n * r + 2) / (n - 4), 0, 0.95))


def kendall_s(x):
    i, j = np.triu_indices(x.shape[-1], 1)
    return np.sign(x[..., j] - x[..., i]).sum(axis=-1)


@lru_cache(maxsize=512)
def null(years, correlations, sims=SIMS, seed=1):
    """Sorted |S| of series without a trend, seen in these summers. Each series takes one of the correlations."""
    years = np.array(years) - years[0]
    rng, per, out = np.random.default_rng(seed), max(1, sims // len(correlations)), []
    for r in correlations:
        e = rng.standard_normal((per, years[-1] + 1))
        e[:, 1:] *= np.sqrt(1 - r * r)
        out.append(np.abs(kendall_s(lfilter([1.0], [1.0, -r], e, axis=1)[:, years])))
    return np.sort(np.concatenate(out))


def test(years, areas, correlations, level=0.95):
    """(slope per year, low, high, p). The interval holds every slope the same test would not reject, so it widens with the correlation."""
    t, x = np.asarray(years, int), np.asarray(areas, float)
    ref = null(tuple(int(v) for v in t), tuple(correlations))
    i, j = np.triu_indices(len(t), 1)
    slopes = np.sort((x[j] - x[i]) / (t[j] - t[i]))
    s, n = abs(kendall_s(x)), len(slopes)
    p = float((ref >= s).mean()) if s else 1.0
    wide = ref[int(np.ceil(level * len(ref))) - 1]   # |S| stays at or below this in `level` of the series without trend
    k = int((n - wide) // 2)                         # a slope is rejected when fewer than k of the others lie on one side of it
    low, high = (slopes[k - 1], slopes[n - k]) if k > 0 else (-np.inf, np.inf)
    return float(np.median(slopes)), float(low), float(high), p
