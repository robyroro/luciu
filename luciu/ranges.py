"""Verdicts when some summers are known only as a range, and for lakes that dried out.

A summer may have a smallest and a largest possible area (`summer.extremes`). The trend is judged twice, once with every such summer at its
smallest and once at its largest, and only a verdict that comes out both ways is given."""
import numpy as np
import pandas as pd

from . import persistence
from .trends import UNCERTAIN, benjamini_hochberg, verdict

NONE = "no verdict"
MIN_SUMMERS, MIN_HA = 8, 1
VANISHED = 0.10   # below this share of its size a lake counts as almost without water, as in the published table


def usual_size(areas):
    """The published size is the 80th percentile, in eleven summers the third fullest. A lake that held water in only two of them
    before it dried would have size zero and be taken for a place without water. There the second fullest summer is its size.
    One full summer is not enough: it may be a flood, or one bad picture."""
    x = np.asarray(areas, float)
    p80, second = np.percentile(x, 80), np.sort(x)[-2]
    return float(second if p80 < VANISHED * second else p80)


def _one(table, correlations):
    rows = []
    for hid, r in table.iterrows():
        s, row = r.dropna(), dict(hylak_id=hid, usual=np.nan, change=np.nan, low=np.nan, high=np.nan, p=np.nan)
        if len(s) >= MIN_SUMMERS and usual_size(s) >= MIN_HA:
            size = usual_size(s)
            slope, low, high, p = persistence.test(s.index, s.values, correlations)
            row.update(usual=size, p=p, **{k: max(v * 1000 / size, -100.0) for k, v in (("change", slope), ("low", low), ("high", high))})
        rows.append(row)
    d = pd.DataFrame(rows).set_index("hylak_id")
    ok = d.p.notna()
    d["q"] = np.nan
    d.loc[ok, "q"] = benjamini_hochberg(d.p[ok])
    d["verdict"] = [verdict(k.change, k.low, k.high, k.q) if np.isfinite(k.p) else NONE for k in d.itertuples()]
    return d


def verdicts(low, high, correlations):
    """Tables lake x summer with the smallest and the largest areas (equal where the area is known) to one row per lake.
    The numbers shown are those of the less certain end, the one with the larger p-value."""
    if (low > high + 1e-9).any().any() or not low.notna().equals(high.notna()):
        raise ValueError("every summer needs both ends, the smaller one first")
    a, b = _one(low, correlations), _one(high, correlations)
    worse = (b.p > a.p) | a.p.isna()
    out = a.where(~worse, b)
    agree = a.verdict == b.verdict
    out["verdict"] = np.where(agree, a.verdict, UNCERTAIN)
    out["summers"], out["as_range"] = low.notna().sum(axis=1), (high - low > 1e-9).sum(axis=1)
    last = high.apply(lambda r: r.dropna().iloc[-3:].max() if r.notna().sum() >= MIN_SUMMERS else np.nan, axis=1)
    out["dry_now"] = last < VANISHED * out.usual
    return out
