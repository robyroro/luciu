"""How alike are neighbouring summers, and what does that do to a trend test? Uses only Landsat summers up to 2015 of 150 lakes drawn at random.

    python experiments/summer-2/calibrate.py

Needs the local cache (data/cache/history_RO.parquet and persistence_random.parquet, both from luciu.check_landsat --since 1985)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from luciu import config, persistence as per
from luciu.trends import mann_kendall_p

HERE, LAST, LEAST = Path(__file__).parent, 2015, 18
YEARS = tuple(range(2016, 2027))


def audit():
    spec = importlib.util.spec_from_file_location("trend_audit", HERE.parent / "trend-audit" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def correlations(h):
    """One per lake, from its summers up to LAST. Lakes that hardly ever hold water, or have too few summers, give none."""
    h = h[(h.year <= LAST) & (h.unknown <= config.MAX_UNKNOWN) & h.area_ha.notna()].sort_values("year")
    rows = []
    for hid, g in h.groupby("hylak_id"):
        r = per.lag1(g.area_ha, g.year) if len(g) >= LEAST and np.percentile(g.area_ha, 80) >= 1 else np.nan
        rows.append(dict(hylak_id=hid, summers=len(g), measured=r, correlation=per.unbias(r, len(g)) if np.isfinite(r) else np.nan))
    return pd.DataFrame(rows).round(3)


def series(r, k, rng, n=11):
    e = rng.standard_normal((k, n))
    e[:, 1:] *= np.sqrt(1 - r * r)
    return per.lfilter([1.0], [1.0, -r], e, axis=1)


def rates(x, mix, corrected):
    t = np.arange(11.0)
    ref = per.null(YEARS, mix)
    s = np.abs(per.kendall_s(x))
    return dict(published=round(float(np.mean([mann_kendall_p(v) <= .05 for v in x])), 3), audit=round(float(np.mean([corrected(v, t) <= .05 for v in x])), 3),
                new=round(float(((1 - np.searchsorted(ref, s, "left") / len(ref)) <= .05).mean()), 3))


if __name__ == "__main__":
    ids = set(pd.read_parquet(config.CACHE / "check_random.parquet").hylak_id)
    h = pd.concat([pd.read_parquet(config.CACHE / f"{k}.parquet") for k in ("history_RO", "persistence_random")]).drop_duplicates(["hylak_id", "year"])
    d = correlations(h[h.hylak_id.isin(ids)])
    d.to_csv(HERE / "correlations.csv", index=False, lineterminator="\n")
    mix, rng, corrected = tuple(d.correlation.dropna()), np.random.default_rng(0), audit().corrected_p
    cases = {"the lakes' own mix": np.concatenate([series(r, max(1, 3000 // len(mix)), rng) for r in mix]), **{f"all {r}": series(r, 3000, rng) for r in (0, .3, .6, .8)}}
    step = (np.arange(11) - 5) / 10
    out = dict(lakes=len(d), with_enough_summers=len(mix), correlation={f"p{round(100 * q)}": round(float(np.quantile(mix, q)), 2) for q in (.1, .25, .5, .75, .9)},
               false_alarms_at_5pct={k: rates(x, mix, corrected) for k, x in cases.items()},
               found_when_the_change_over_11_summers_is={f"{b} times the usual scatter": rates(cases["the lakes' own mix"] + b * step, mix, corrected) for b in (1, 2, 3, 4)})
    (HERE / "calibration.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8", newline="\n")
    print(json.dumps(out, indent=1))
