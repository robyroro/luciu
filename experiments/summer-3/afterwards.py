"""Looked at after the results were known, so none of this was announced. See RESULTS.md.

    python experiments/summer-3/afterwards.py"""
import json
import sys

import numpy as np
import pandas as pd

import compare as k
import measure
from luciu import config as c, ranges


def main():
    drawn = pd.read_csv(k.HERE / "lakes.csv").set_index("hylak_id")
    yearly, _ = k.load("summer3_check", len(drawn))
    two, three = (yearly[yearly.method == f"s2-summer-{n}"].set_index(["hylak_id", "year"]).sort_index() for n in (2, 3))
    good = three.area_ha.where(three.quality_status == "good").unstack()
    size = good.apply(lambda r: ranges.usual_size(r.dropna()) if r.notna().sum() >= 2 else np.nan, axis=1)
    ls = pd.read_parquet(c.CACHE / "summer3_landsat.parquet")
    ls = ls[(ls.unknown <= c.MAX_UNKNOWN) & (ls.clear_looks >= 2)].set_index(["hylak_id", "year"]).area_ha
    lake = lambda d: d.index.get_level_values(0)

    # how wide are the ranges that held Landsat's area?
    span = three[(three.area_high - three.area_low > 1e-9)].join(ls.rename("ls"))
    width = 100 * (span.area_high - span.area_low) / np.maximum(span.area_high, 1e-9)
    # how sure is the share of summers nearer to Landsat, when lakes and not summers are drawn again?
    a = pd.DataFrame(dict(a2=two.area_ha.where(two.quality_status == "good"), a3=three.area_ha.where(three.quality_status == "good"))).join(ls.rename("ls")).dropna()
    a["size"] = lake(a).map(size)
    a = a[(a["size"] >= ranges.MIN_HA) & ((a.a3 - a.a2).abs() > .01 * a["size"])]
    near = ((a.a3 - a.ls).abs() < (a.a2 - a.ls).abs()).groupby(level=0).agg(["sum", "size"])
    rng = np.random.default_rng(1)
    pick = rng.integers(0, len(near), (5000, len(near)))
    share = near["sum"].to_numpy()[pick].sum(axis=1) / near["size"].to_numpy()[pick].sum(axis=1)
    # where are the refusals that stay?
    tried = two.groupby("hylak_id")[["doubtful", "looks"]].sum()
    habit = tried.index[tried.doubtful >= k.HABIT * tried.sum(axis=1).clip(lower=1)]
    left = pd.DataFrame(dict(two=two.doubtful, three=three.doubtful)).groupby(level=0).sum().loc[habit].join(drawn[["region", "lake_area"]])
    stay = left.groupby("region")[["two", "three"]].sum().assign(lakes=left.groupby("region").size())
    # Romania: lakes the published table leaves out
    ro, _ = k.load("summer3_RO", len(k.country_lakes("RO", .1)))
    g = ro.pivot(index="hylak_id", columns="year", values="area_ha")
    dried = {}
    for h in measure.DRIED:
        top = g.loc[h].nlargest(2)
        dried[h] = dict(sentinel={int(y): round(float(v), 1) for y, v in top.items()}, landsat={int(y): round(float(ls.get((h, y), np.nan)), 1) for y in top.index}, landsat_since_2022=round(float(ls.loc[h].loc[2022:].max()), 1))
    v = pd.read_csv(k.HERE / "RO.csv").set_index("hylak_id")
    out = dict(
        ranges=dict(all=len(span), lakes=int(lake(span).nunique()), by_region=drawn.region.reindex(lake(span)).value_counts().to_dict(), width_pct_of_largest=dict(median=round(float(width.median()), 1), p25=round(float(width.quantile(.25)), 1), p75=round(float(width.quantile(.75)), 1), over_50=int((width > 50).sum()))),
        nearer_to_landsat=dict(summers=len(a), lakes=len(near), share=round(100 * float(near["sum"].sum() / near["size"].sum()), 1), interval_95=[round(100 * float(q), 1) for q in np.quantile(share, [.025, .975])], lakes_mostly_nearer=int((near["sum"] > near["size"] / 2).sum())),
        refusals_at_lakes_in_doubt_by_nature=stay.to_dict("index"), worst_left={int(i): [r.region, int(r.two), int(r.three)] for i, r in left.nlargest(8, "three").iterrows()},
        no_water=int((~(size >= 1)).sum()), dried_in_romania=dried, dry_now=v[v.dry_now == True].published_verdict.value_counts().to_dict(),  # noqa: E712
        changed_areas_in_romania=dict(lakes=0))
    old = pd.read_csv(k.HERE.parent / "summer-2" / "summers.csv").set_index(["hylak_id", "year"]).area_ha
    new = ro.set_index(["hylak_id", "year"]).area_ha
    diff = (100 * (new.reindex(old.index) - old) / lake(old.to_frame()).map(v.usual)).dropna()
    out["changed_areas_in_romania"] = dict(lakes=int(lake(diff[diff.abs() > 1].to_frame()).nunique()), summers=int((diff.abs() > 1).sum()), median_change=round(float(diff[diff.abs() > 1].median()), 1), refused=[int(pd.read_csv(k.HERE.parent / "summer-2" / "summers.csv").doubtful.sum()), int(ro[ro.hylak_id.isin(lake(old.to_frame()))].doubtful.sum())])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    o = json.loads(json.dumps(main()).replace("NaN", "null"))
    (k.HERE / "afterwards.json").write_text(json.dumps(o, indent=1) + "\n", "utf-8", newline="\n")
    print(json.dumps(o, indent=1))
