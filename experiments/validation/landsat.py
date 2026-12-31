"""Sentinel-2 against Landsat 8/9, month by month.

    python experiments/validation/landsat.py                      # the pilot lakes
    python experiments/validation/landsat.py experiments/blind    # the 100 lakes drawn beforehand

A pair is the same lake and month with at least two clear looks from each satellite. The days differ, so part of every
difference is the lake really changing within the month. The two share the water index, the outlines and the 5% rules: this tests the
sensors, the atmospheric corrections and the cloud masks, not the definition of open water."""
import json
from pathlib import Path
import sys
import tomllib

import numpy as np
import pandas as pd

from luciu import observations as obs

HERE = Path(__file__).parent
PILOT = HERE.parent / "pilot"


def interval(d, draws=2000):
    """95% interval when whole lakes are drawn again: months of one lake are not independent evidence."""
    rng, groups = np.random.default_rng(0), [g.to_numpy() for _, g in d.groupby("waterbody_id").pct]
    drawn = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]) for _ in range(draws)]
    ends = lambda values: [round(float(v), 2) for v in np.nanpercentile(values, [2.5, 97.5])]
    return dict(median_absolute_error_pct=ends([np.nanmedian(np.abs(k)) for k in drawn]), bias_mean_pct=ends([np.nanmean(k) for k in drawn]))


def summary(d, draws=2000):
    e, r = d.s2 - d.landsat, d.pct
    out = dict(lakes=int(d.waterbody_id.nunique()), months=len(d), median_absolute_error_ha=round(float(e.abs().median()), 2),
               rmse_ha=round(float((e ** 2).mean() ** .5), 2), bias_mean_ha=round(float(e.mean()), 2),
               median_absolute_error_pct=round(float(r.abs().median()), 2), p90_absolute_error_pct=round(float(r.abs().quantile(.9)), 2),
               bias_median_pct=round(float(r.median()), 2), bias_mean_pct=round(float(r.mean()), 2), rmse_pct=round(float((r ** 2).mean() ** .5), 2),
               typical_lake_pct=round(float(r.abs().groupby(d.waterbody_id).median().median()), 2))
    if draws:
        out["interval95"] = interval(d, draws)
    return out


def directions(d, smallest=5):
    """The same calendar month in two consecutive years: do both satellites see the lake go the same way?"""
    d = d.assign(year=d.observation_period.str[:4].astype(int), m=d.observation_period.str[5:])
    n = d.merge(d.assign(year=d.year + 1), on=["waterbody_id", "year", "m"], suffixes=("", "_before"))
    a, b = 100 * (n.s2 - n.s2_before) / n.usual, 100 * (n.landsat - n.landsat_before) / n.usual
    clear = a.abs() >= smallest
    return dict(pairs_of_years=len(n), changed_by_at_least_pct=smallest, clear_changes=int(clear.sum()), same_direction=int((np.sign(a) == np.sign(b))[clear].sum()))


def registered(experiment, *tables):
    """An experiment that named its methods beforehand is not compared with numbers from any other."""
    wanted = set(experiment.get("registered", {}).get("methods", []))
    found = {m for t in tables for m in t.method_version.unique()}
    if wanted and found != wanted:
        raise SystemExit(f"registered for {sorted(wanted)}, but the tables were made with {sorted(found)}")


def share(d):
    """Difference as a percentage of the lake's usual size. A lake that never had water has none: its months count in hectares only."""
    return (100 * (d.s2 - d.landsat) / d.usual.where(d.usual > 0)).astype(float)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # names such as Nuntași, also where Windows would use an older encoding
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else PILOT
    target = HERE if folder == PILOT else folder / "results"
    s2, ls = (obs.read(folder / "results" / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    experiment = tomllib.loads((folder / f"{folder.name}.toml").read_text("utf-8"))
    registered(experiment, s2, ls)
    lakes = {f"hydrolakes:{k['id']}": k for k in experiment["lake"]}
    s2 = s2[s2.observation_period.isin(ls.observation_period)]
    key = ["waterbody_id", "observation_period"]
    both = s2.merge(ls, on=key, suffixes=("_s", "_l"))
    usable = (both.quality_status_s == obs.GOOD) & (both.quality_status_l == obs.GOOD)
    d = both[usable].rename(columns=dict(open_water_area_ha_s="s2", open_water_area_ha_l="landsat")).reset_index(drop=True)
    size = s2[s2.quality_status == obs.GOOD].groupby("waterbody_id").open_water_area_ha.quantile(.8)
    d["usual"] = d.waterbody_id.map(size)
    d["pct"] = share(d)
    middle = lambda v: np.mean([pd.Timestamp(x).value for x in v])
    d["days_apart"] = [abs(middle(a) - middle(b)) / 864e11 for a, b in zip(d.observation_dates_s, d.observation_dates_l)]
    d["label"] = [lakes[b]["label"] for b in d.waterbody_id]
    per = {b: dict(label=lakes[b]["label"], chosen=lakes[b]["chosen"], usual_ha=round(float(size[b]), 1), **summary(g, 0)) for b, g in d.groupby("waterbody_id")}
    chosen = d.waterbody_id.map(lambda b: lakes[b]["chosen"])
    out = dict(
        period=[s2.observation_period.min(), s2.observation_period.max()], pairs_possible=len(both), pairs_used=len(d),
        left_out=dict(sentinel_2=both.quality_status_s[~usable].value_counts().to_dict(), landsat=both.quality_status_l[~usable].value_counts().to_dict()),
        lakes_without_a_pair=[lakes[b]["label"] for b in sorted(set(both.waterbody_id) - set(d.waterbody_id))],
        median_days_apart=round(float(d.days_apart.median()), 1), all=summary(d), random_lakes=summary(d[chosen == "random"]), **({"known_events": summary(d[chosen != "random"])} if (chosen != "random").any() else {}),
        by_size={f"{lo}-{hi} ha": summary(g, 0) for lo, hi in ((0, 200), (200, 1000), (1000, 100000)) if len(g := d[(d.usual >= lo) & (d.usual < hi)])},
        year_to_year=directions(d), per_lake=per)
    for name in ("size", "belt"):  # classes fixed when the lakes were drawn
        if all(name in k for k in lakes.values()):
            group = d.waterbody_id.map(lambda b: lakes[b][name])
            out[f"by_drawn_{name}"] = {k: summary(d[group == k]) for k in dict.fromkeys(v[name] for v in lakes.values()) if (group == k).any()}
    if (d.usual == 0).any():
        out["lakes_never_wet"] = sorted(d.label[d.usual == 0].unique())
    (target / "landsat.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), "utf-8")
    worst = d.reindex(d.pct.abs().sort_values(ascending=False).index)
    keep = ["waterbody_id", "label", "observation_period", "s2", "landsat", "usual", "pct", "days_apart"]
    worst[keep].round(3).to_csv(target / "landsat-pairs.csv", index=False, lineterminator="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "per_lake"}, indent=1, ensure_ascii=False))
    print(pd.DataFrame(per).T[["label", "usual_ha", "months", "median_absolute_error_pct", "bias_median_pct", "p90_absolute_error_pct"]].to_string())
    print(worst[keep].head(12).round(1).to_string())
