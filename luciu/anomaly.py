"""Is this month unusual for this lake at this time of year?

    python -m luciu.anomaly experiments/pilot/results/observations-sentinel-2.parquet out.csv

A month is compared only with the same calendar month of earlier years: July with earlier Julys, never with June. The score is
the distance from their median in units of their median absolute deviation, which one odd year cannot distort.

With five to ten earlier years the usual cut-offs for that score do not mean what the textbooks say: |z| > 3.5 marks 12% of
ordinary months when there are five years to compare with. So the score is turned into a p-value by simulating ordinary months with
the same number of earlier years. experiments/anomaly-thresholds holds the tests behind the defaults.

"unusually low" means less open water than in the same month of earlier years. It does not say why, and it says nothing about volume."""
import argparse
from functools import lru_cache

import numpy as np
import pandas as pd

from . import observations as obs
from .store import atomic
from .trends import benjamini_hochberg

VERSION = "luciu-anomaly/1"
NORMAL, LOW, HIGH, UNKNOWN = "normal", "unusually_low", "unusually_high", "insufficient_evidence"
MIN_YEARS = 6      # earlier years with an accepted area for this calendar month
ALPHA = 0.05       # chance of calling an ordinary month unusual, before the other two conditions
MIN_CHANGE = 10.0  # % of the lake's usual size; smaller differences are within what two satellites disagree by
NOISE = 0.02       # the yardstick is never finer than this share of the usual size
PERSISTENT = 3     # months in a row


def robust_z(history, value, floor=0.0):
    middle = np.median(history, axis=-1)
    spread = 1.4826 * np.median(np.abs(history - np.expand_dims(middle, -1)), axis=-1)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (value - middle) / np.maximum(spread, floor)
    return np.nan_to_num(z, nan=0.0, posinf=np.inf, neginf=-np.inf)


@lru_cache(maxsize=64)
def _ordinary(n, draws=100_000):
    """Sorted |z| of ordinary months with n earlier years: independent, bell-shaped, nothing happening."""
    x = np.random.default_rng(20261231 + n).normal(size=(draws, n + 1))
    return np.sort(np.abs(robust_z(x[:, :-1], x[:, -1])))


def p_value(z, n):
    """How often an ordinary month scores at least this far from the middle, on either side."""
    null = _ordinary(int(n))
    return (len(null) - np.searchsorted(null, abs(z), "left") + 1) / (len(null) + 1)


def judge(history, value, usual, min_years=MIN_YEARS, alpha=ALPHA, min_change=MIN_CHANGE):
    """One month against the same month of earlier years. All three conditions must hold to call it unusual:
    a small p-value, a value outside everything seen before, and a difference large enough to be measured."""
    h = np.asarray(history, float)
    h = h[~np.isnan(h)]
    out = dict(earlier_years=len(h), usual_ha=usual)
    if np.isnan(value) or len(h) < min_years or not usual > 0:
        return dict(out, status=UNKNOWN)
    middle = float(np.median(h))
    z = float(robust_z(h, value, NOISE * usual))
    change = 100 * (value - middle) / usual
    p = p_value(z, len(h))
    out.update(normal_ha=middle, earlier_low_ha=h.min(), earlier_high_ha=h.max(), difference_pct=change, z=z, p_value=p,
               rank=float(((h < value).sum() + 0.5 * (h == value).sum()) / len(h)))
    odd = p <= alpha and abs(change) >= min_change and (value < h.min() or value > h.max())
    return dict(out, status=NORMAL if not odd else LOW if value < middle else HIGH)


COLUMNS = ["waterbody_id", "sensor", "observation_period", "open_water_area_ha", "status", "persistent", "months_in_a_row", "difference_pct", "normal_ha",
           "earlier_low_ha", "earlier_high_ha", "earlier_years", "usual_ha", "z", "rank", "p_value", "q_value", "anomaly_version"]


def score(months, **rules):
    """One row per month of the observation table; only months with status "good" count as evidence. Only earlier years are used, so a verdict never changes when new data arrive."""
    d = months[months.period_type == "month"].sort_values(["waterbody_id", "sensor", "observation_period"])
    rows = []
    for (body, sensor), g in d.groupby(["waterbody_id", "sensor"], sort=False):
        if g[["method_version", "settings"]].drop_duplicates().shape[0] > 1:
            raise ValueError(f"{body}: months measured in different ways cannot be compared")
        period, area = g.observation_period.to_numpy(), g.open_water_area_ha.where(g.quality_status == obs.GOOD).to_numpy(float)
        year, m = np.array([int(p[:4]) for p in period]), np.array([int(p[5:]) for p in period])
        for i in range(len(g)):
            before = (year < year[i]) & ~np.isnan(area)
            usual = float(np.percentile(area[before], 80)) if before.any() else np.nan
            rows.append(dict(waterbody_id=body, sensor=sensor, observation_period=period[i], open_water_area_ha=area[i],
                             **judge(area[before & (m == m[i])], area[i], usual, **rules)))
    out = pd.DataFrame(rows).reindex(columns=COLUMNS)
    out["anomaly_version"] = VERSION
    # many lakes are looked at in the same month: that is the family of tests
    for _, g in out[out.p_value.notna()].groupby(["sensor", "observation_period"]):
        out.loc[g.index, "q_value"] = benjamini_hochberg(g.p_value)
    out["months_in_a_row"] = 0
    for _, g in out.groupby(["waterbody_id", "sensor"], sort=False):
        out.loc[g.index, "months_in_a_row"] = runs(g.observation_period, g.status)
    out["persistent"] = out.months_in_a_row >= PERSISTENT
    return out.reset_index(drop=True)


def runs(periods, status):
    """How many unusual months on the same side in a row end here. One month without evidence neither counts nor breaks the row."""
    out, side, length, last = [], None, 0, None
    for p, s in zip(periods, status):
        now = int(p[:4]) * 12 + int(p[5:])
        if s in (LOW, HIGH):
            length = length + 1 if s == side and now - last <= 2 else 1
            side, last = s, now
            out.append(length)
        else:
            if s == NORMAL:
                side, length = None, 0
            out.append(0)
    return out


def write(scores, path):
    with atomic(path) as t:
        scores.to_parquet(t) if str(path).endswith(".parquet") else scores.round(5).to_csv(t, index=False, lineterminator="\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("observations")
    p.add_argument("out", help=".csv or .parquet")
    a = p.parse_args()
    d = score(obs.read(a.observations))
    write(d, a.out)
    print(d.status.value_counts().to_string())
