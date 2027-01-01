"""Method 3 against method 2 outside Romania, then method 3 in Romania. See README.md, written before the measuring.

    python experiments/summer-3/compare.py"""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import config as c, ranges
from luciu.lakes import country_lakes
from luciu.summer import HABIT

HERE, Y, FEW = Path(__file__).parent, list(c.YEARS), 10
COLS = [f"ha_{y}" for y in Y]


def module(path):
    spec = importlib.util.spec_from_file_location(path.parent.name.replace("-", "_"), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load(tag, lakes):
    """(summers, looks) of a finished run. Stops unless every one of the `lakes` is there with every summer."""
    folder = c.CACHE / tag
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    if manifest["status"] != "complete":
        raise SystemExit(f"{tag} is not complete")
    files = sorted(folder.glob("*.parquet"))
    dates = [f for f in files if f.name.endswith(".dates.parquet")]
    yearly, looks = (pd.concat([pd.read_parquet(f) for f in k]).reset_index(drop=True) for k in ([f for f in files if f not in dates], dates))
    if len(dates) != len(manifest["tasks"]) or yearly.hylak_id.nunique() != lakes or len(yearly) != lakes * len(Y) * yearly.method.nunique():
        raise SystemExit(f"{tag}: {yearly.hylak_id.nunique()} lakes read, {lakes} expected")
    return yearly, looks


def grid(d, column):
    return d.pivot(index="hylak_id", columns="year", values=column).reindex(columns=Y).sort_index()


def finding(measured, met, cases=None):
    """An expectation that rests on fewer than FEW cases is neither met nor failed."""
    out = dict(measured=measured, met=bool(met) if cases is None or cases >= FEW else None)
    return out if cases is None else dict(out, cases=int(cases))


def outside():
    yearly, _ = load("summer3_check", len(pd.read_csv(HERE / "lakes.csv")))
    ls = pd.read_parquet(c.CACHE / "summer3_landsat.parquet")
    two, three = (yearly[yearly.method == f"s2-summer-{k}"].set_index(["hylak_id", "year"]).sort_index() for k in (2, 3))
    good2, good3 = (grid(d.reset_index().assign(a=lambda d: d.area_ha.where(d.quality_status == "good")), "a") for d in (two, three))
    size = good3.apply(lambda r: ranges.usual_size(r.dropna()) if r.notna().sum() >= 2 else np.nan, axis=1)
    wet = size >= ranges.MIN_HA
    both = (100 * (good3 - good2).div(size, axis=0))[wet].stack().dropna().abs()
    landsat = module(HERE.parent / "summer-2" / "compare.py").against_landsat(good2, good3, ls)

    tried = two.groupby("hylak_id")[["doubtful", "looks"]].sum()
    habit = tried.index[tried.doubtful >= HABIT * tried.sum(axis=1).clip(lower=1)]
    nature = two.index.get_level_values(0).isin(habit)
    poor = (two.quality_status != "good") & ((two.doubtful > 0) | (two.quality_status == "snow_ice_or_salt"))
    helped = three.area_low.notna()[poor]

    good_ls = ls[(ls.unknown <= c.MAX_UNKNOWN) & (ls.clear_looks >= 2)].set_index(["hylak_id", "year"]).area_ha
    apart = pd.DataFrame(dict(a2=good2.stack(), a3=good3.stack())).rename_axis(["hylak_id", "year"]).join(good_ls.rename("ls")).dropna()
    apart["size"] = apart.index.get_level_values(0).map(size)
    apart = apart[(apart["size"] >= ranges.MIN_HA) & ((apart.a3 - apart.a2).abs() > .01 * apart["size"])]
    error2, error3 = (100 * (apart[k] - apart.ls) / apart["size"] for k in ("a2", "a3"))
    nearer = error3.abs() < error2.abs()
    span = three[(three.area_high - three.area_low > 1e-9)].join(good_ls.rename("ls"), how="inner").dropna(subset="ls")
    room = .1 * span.index.get_level_values(0).map(size).to_numpy(float)
    inside = (span.ls >= span.area_low - np.nan_to_num(room)) & (span.ls <= span.area_high + np.nan_to_num(room))

    fresh = [h for h in good3.index if good3.loc[h].notna().sum() >= ranges.MIN_SUMMERS and np.percentile(good3.loc[h].dropna(), 80) < 1 <= ranges.usual_size(good3.loc[h].dropna())]
    seen = []
    for h in fresh:
        top = good3.loc[h].nlargest(2)
        l = [good_ls.get((h, y), np.nan) for y in top.index]
        if not np.isnan(l).any():
            seen.append(bool((np.array(l) >= .5 * top.to_numpy()).all()))
    kept = good2.notna()
    return dict(
        lakes=len(good3), with_water=int(wet.sum()), summers=len(three), good=dict(method_2=int(good2.notna().sum().sum()), method_3=int(good3.notna().sum().sum())), in_doubt_by_nature=[int(h) for h in habit], as_range=int((three.area_high - three.area_low > 1e-9).sum()),
        refused_by_region={r: [int(d.doubtful[d.index.get_level_values(0).isin(g.hylak_id)].sum()) for d in (two, three)] for r, g in pd.read_csv(HERE / "lakes.csv").groupby("region", sort=False)},
        status={k: d.quality_status.value_counts().to_dict() for k, d in (("method_2", two), ("method_3", three))}, landsat=landsat,
        expected={
            "1 images refused at lakes in doubt by nature, at most half of those of method 2": finding([int(three.doubtful[nature].sum()), int(two.doubtful[nature].sum())], three.doubtful[nature].sum() <= .5 * two.doubtful[nature].sum(), len(habit)),
            "2 summers with an area in method 2 that keep one, at least 99.5%": finding(round(100 * float((kept & good3.notna()).sum().sum() / kept.sum().sum()), 2), (kept & good3.notna()).sum().sum() >= .995 * kept.sum().sum()),
            "3 change of areas both methods give, % of size: median at most 0.2, p95 at most 5": finding([round(float(both.median()), 2), round(float(both.quantile(.95)), 2)], both.median() <= .2 and both.quantile(.95) <= 5, len(both)),
            "4 median difference from Landsat, at most 0.15 points above method 2": finding([landsat["new"]["median"], landsat["published"]["median"]], landsat["new"]["median"] - landsat["published"]["median"] <= .15, landsat["summers"]),
            "5 summers where the methods differ by over 1% of the size: method 3 nearer to Landsat, at least 60%": finding(dict(nearer=round(100 * float(nearer.mean()), 1) if len(nearer) else None, bias_2=round(float(error2.median()), 1) if len(nearer) else None, bias_3=round(float(error3.median()), 1) if len(nearer) else None, lakes=int(apart.index.get_level_values(0).nunique())), len(nearer) and nearer.mean() >= .6, len(nearer)),
            "6 summers lost to doubt or white ground that now have an area or a range, at least half": finding(round(100 * float(helped.mean()), 1) if len(helped) else None, len(helped) and helped.mean() >= .5, len(helped)),
            "7 ranges that hold Landsat's area, give or take 10% of the size, at least 80%": finding(round(100 * float(inside.mean()), 1) if len(inside) else None, len(inside) and inside.mean() >= .8, len(inside)),
            "8 lakes counted only now whose two fullest summers Landsat confirms, at least 80%": finding(round(100 * float(np.mean(seen)), 1) if seen else None, seen and np.mean(seen) >= .8, len(seen))},
        counted_only_now=[int(h) for h in fresh])


def romania():
    yearly, _ = load("summer3_RO", len(country_lakes("RO", .1)))
    low, high = grid(yearly, "area_low"), grid(yearly, "area_high")
    mix = tuple(pd.read_csv(HERE.parent / "summer-2" / "correlations.csv").correlation.dropna())
    v = ranges.verdicts(low, high, mix)
    web, two = (pd.read_csv(p).set_index("hylak_id") for p in (c.ROOT / "web" / "data" / "RO.csv", HERE.parent / "summer-2" / "RO.csv"))
    v["published_verdict"], v["method_2_verdict"] = web.verdict.reindex(v.index).fillna("not in the table"), two.verdict.reindex(v.index).fillna("not in the table")
    v = v.join(web[["name", "nearest_settlement"]])
    counted = v[v.verdict != ranges.NONE]
    v.join(low.set_axis(COLS, axis=1)).join(high.set_axis([k + "_high" for k in COLS], axis=1)).round(4).to_csv(HERE / "RO.csv", lineterminator="\n")
    new = counted[counted.published_verdict == "not in the table"]
    turned = pd.crosstab(v.method_2_verdict, v.verdict)
    return dict(outlines=len(v), counted=len(counted), verdicts=counted.verdict.value_counts().to_dict(), from_published={k: int((v.verdict[v.published_verdict == "shrinking"] == k).sum()) for k in v.verdict.unique()},
                from_method_2={k: {m: int(n) for m, n in r.items() if n} for k, r in turned.iterrows()}, images_refused=int(yearly.doubtful.sum()), summers_as_range=int(v.as_range.sum()), lakes_dry_now=int(counted.dry_now.sum()),
                counted_only_now={int(i): dict(size_ha=round(float(r.usual), 1), verdict=r.verdict, dry_now=bool(r.dry_now)) for i, r in new.iterrows()},
                the_three_lakes={int(i): dict(verdict=v.verdict[i], summers=int(v.summers[i]), as_range=int(v.as_range[i])) for i in (1360075, 1360675, 1354549) if i in v.index},
                expected={"9 shrinking lakes in Romania, 85 to 115": finding(int((counted.verdict == "shrinking").sum()), 85 <= (counted.verdict == "shrinking").sum() <= 115),
                          "10 published lakes that turn to the opposite, none": finding(n := int((((v.published_verdict == "shrinking") & (v.verdict == "growing")) | ((v.published_verdict == "growing") & (v.verdict == "shrinking"))).sum()), n == 0)})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    out = dict(outside_romania=outside(), romania=romania())
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8", newline="\n")
    print(json.dumps(out, indent=1))
