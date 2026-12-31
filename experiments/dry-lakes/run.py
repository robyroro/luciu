"""Why do Sentinel-2 and Landsat disagree in lakes that are nearly always dry? From tables already measured; reads no image.

    python experiments/dry-lakes/run.py

"Dry" lakes: the usual size (80th percentile of good months) is under a tenth of the mapped outline. This was looked at after the blind
check had failed, on the same lakes, so it explains and suggests; it proves nothing about other lakes."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from luciu import observations as obs
from luciu.catalog import sizes

HERE = Path(__file__).parent


def pairs(name):
    s2, ls = (obs.read(HERE.parent / name / "results" / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    s2 = s2[s2.observation_period.isin(ls.observation_period)]
    d = s2.merge(ls, on=["waterbody_id", "observation_period"], suffixes=("_s", "_l"))
    d = d[(d.quality_status_s == obs.GOOD) & (d.quality_status_l == obs.GOOD)]
    d["usual"] = d.waterbody_id.map(s2[s2.quality_status == obs.GOOD].groupby("waterbody_id").open_water_area_ha.quantile(.8))
    d["outline"] = d.waterbody_id.map(sizes(d.waterbody_id.unique()))
    return d.assign(experiment=name, year=d.observation_period.str[:4].astype(int), month=d.observation_period.str[5:])


def differences(d):
    e = (d.open_water_area_ha_s - d.open_water_area_ha_l).abs()
    r = 100 * e / d.usual.where(d.usual > 0)
    o = 100 * e / d.outline
    return dict(lakes=int(d.waterbody_id.nunique()), months=len(d), **{f"{n}_{k}": round(float(v.quantile(q)), 2)
                for k, v in (("pct_of_usual", r), ("pct_of_outline", o)) for n, q in (("median", .5), ("p90", .9))})


def direction(d, smallest_outline):
    """Changes of at least 10% of the usual size and `smallest_outline` % of the outline, from one year to the next."""
    n = d.merge(d.assign(year=d.year + 1), on=["experiment", "waterbody_id", "year", "month"], suffixes=("", "_before"))
    a, b = (n[f"open_water_area_ha_{k}"] - n[f"open_water_area_ha_{k}_before"] for k in "sl")
    clear = (a.abs() >= .1 * n.usual) & (n.usual > 0) & (a.abs() >= smallest_outline / 100 * n.outline)
    return dict(changes=int(clear.sum()), lakes=int(n.waterbody_id[clear].nunique()), same_direction=round(float((np.sign(a) == np.sign(b))[clear].mean()), 3))


def excess(d, k):
    """Months whose area is larger than in every image that shows the whole lake, by the number of clear looks."""
    over = 100 * (d[f"open_water_area_ha_{k}"] - d[f"largest_look_ha_{k}"]) / d[["usual", "outline"]].max(axis=1)
    g = over.groupby(d[f"median_clear_looks_{k}"].round().astype(int))
    return {int(n): dict(months=len(v), over_by_5pct=round(float((v >= 5).mean()), 3)) for n, v in g if len(v) >= 30}


if __name__ == "__main__":
    d = pd.concat([pairs("blind"), pairs("pilot")], ignore_index=True)
    d["dry"] = d.usual < .1 * d.outline
    size = d[["usual", "outline"]].max(axis=1)
    error = 100 * (d.open_water_area_ha_s - d.open_water_area_ha_l).abs() / size
    over = pd.concat([100 * (d[f"open_water_area_ha_{k}"] - d[f"largest_look_ha_{k}"]) / size for k in "sl"], axis=1).max(axis=1) >= 5
    out = dict(
        differences={"dry lakes": differences(d[d.dry]), "other lakes": differences(d[~d.dry])},
        same_direction_by_smallest_change={f"{f}% of outline": {"dry lakes": direction(d[d.dry], f), "other lakes": direction(d[~d.dry], f)} for f in (0, 1, 2, 3, 5, 7, 10)},
        month_larger_than_every_image={"sentinel-2": excess(d, "s"), "landsat-8-9": excess(d, "l")},
        error_pct_of_size={name: dict(months=len(v), median=round(float(v.median()), 2), p90=round(float(v.quantile(.9)), 2))
                           for name, v in (("larger than every image by 5%", error[over]), ("other months", error[~over]))})
    (HERE / "results.json").write_text(json.dumps(out, indent=1), "utf-8", newline="\n")
    print(json.dumps(out, indent=1))
