"""Summer method 2 against the published one, for the 912 Romanian lakes. See README.md, written before the measuring.

    python experiments/summer-2/compare.py"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import config as c, persistence as per
from luciu.trends import benjamini_hochberg, trend, verdict

HERE, Y = Path(__file__).parent, list(c.YEARS)
COLS = [f"ha_{y}" for y in Y]
OLD, NEW = "published", "correlation of neighbours counted"
TUNED_ON = 60  # of the 150 random lakes, the first 60 were used to tune the first method


def judge(table, test, mix):
    """Verdict per lake from a table lake x summer. Everything except the trend test is the published rule."""
    rows = []
    for hid, r in table.iterrows():
        s = r.dropna()
        row = dict(hylak_id=hid, summers=len(s))
        if len(s) >= 8 and np.percentile(s, 80) >= 1:
            usual = float(np.percentile(s, 80))
            if test == OLD:
                row.update(usual=usual, **trend(s.index, s.values))
            else:
                slope, low, high, p = per.test(s.index, s.values, mix)
                row.update(usual=usual, p=p, **{k: max(v * 1000 / usual, -100.0) for k, v in (("change", slope), ("low", low), ("high", high))})
        rows.append(row)
    d = pd.DataFrame(rows).set_index("hylak_id")
    ok = d.p.notna()
    d["q"] = np.nan
    d.loc[ok, "q"] = benjamini_hochberg(d.p[ok])
    d["verdict"] = [verdict(k.change, k.low, k.high, k.q) if np.isfinite(k.p) else "no verdict" for k in d.itertuples()]
    return d


def pct(x, qs=(.5, .9, .95)):
    return {("median" if q == .5 else f"p{round(100 * q)}"): round(float(x.quantile(q)), 2) for q in qs}


def against_landsat(old, new, ls):
    """Differences from Landsat as % of the lake's usual size, on summers that have an area from all three."""
    ls = ls[(ls.unknown <= c.MAX_UNKNOWN) & (ls.clear_looks >= 2)].pivot(index="hylak_id", columns="year", values="area_ha").reindex(columns=Y)
    usual = old.quantile(.8, axis=1)
    big = usual.index[usual >= 10].intersection(ls.index)
    both = old.loc[big].notna() & new.reindex(big).notna() & ls.loc[big].notna()
    share = lambda d: (100 * (d.reindex(big) - ls.loc[big]).where(both).div(usual[big], axis=0)).stack().dropna()
    a, b = share(old), share(new)
    rng, lakes = np.random.default_rng(1), a.index.get_level_values(0).unique()
    ga, gb = ({k: v.abs().to_numpy() for k, v in x.groupby(level=0)} for x in (a, b))
    again = []
    for _ in range(1000):
        pick = rng.choice(lakes, len(lakes))
        x, y = (np.concatenate([g[k] for k in pick]) for g in (ga, gb))
        again.append((np.median(y) - np.median(x), np.quantile(y, .9) - np.quantile(x, .9)))
    lo, hi = np.quantile(again, [.025, .975], axis=0).round(2).tolist()
    return dict(lakes=len(lakes), summers=len(a), published=dict(pct(a.abs()), bias=round(float(a.median()), 2)), new=dict(pct(b.abs()), bias=round(float(b.median()), 2)),
                median_gets_smaller_by=round(float(a.abs().median() - b.abs().median()), 2), change_of_median_95=[lo[0], hi[0]], change_of_p90_95=[lo[1], hi[1]])


def table_of(folder):
    d = pd.concat([pd.read_parquet(f) for f in sorted(folder.glob("*.parquet")) if ".dates" not in f.name])
    return d, d[d.quality_status == "good"].pivot(index="hylak_id", columns="year", values="area_ha").reindex(index=sorted(d.hylak_id.unique()), columns=Y)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    web = pd.read_csv(c.ROOT / "web" / "data" / "RO.csv").set_index("hylak_id").sort_index()
    old = web[COLS].set_axis(Y, axis=1)
    folder = c.CACHE / "summer2_RO"
    if json.loads((folder / "manifest.json").read_text("utf-8"))["status"] != "complete":
        raise SystemExit("the measuring is not complete")
    raw, new = table_of(folder)
    if list(new.index) != list(old.index) or len(raw) != len(old) * len(Y):
        raise SystemExit("not the 912 published lakes")
    mix = tuple(pd.read_csv(HERE / "correlations.csv").correlation.dropna())
    v = {(a, t): judge(x, t, mix) for a, x in (("old areas", old), ("new areas", new)) for t in (OLD, NEW)}
    if (v["old areas", OLD].verdict != web.verdict).any():
        raise SystemExit("the published verdicts do not come out again")
    final = v["new areas", NEW]
    moved = (100 * (new - old).div(web.usual_ha, axis=0)).stack().dropna()
    turned = pd.crosstab(web.verdict, final.verdict)
    ls, order = pd.read_parquet(c.CACHE / "check_random.parquet"), [int(i) for i in (c.CACHE / "rand_ids.txt").read_text().split()]
    opposite = ((web.verdict == "shrinking") & (final.verdict == "growing")) | ((web.verdict == "growing") & (final.verdict == "shrinking"))
    out = dict(lakes=len(old), lake_summers=int(old.size), with_area=dict(published=int(old.notna().sum().sum()), new=int(new.notna().sum().sum()), lost=int((old.notna() & new.isna()).sum().sum()), gained=int((old.isna() & new.notna()).sum().sum())),
               status=raw.quality_status.value_counts().to_dict(), looks_left_out_as_doubtful=int(raw.doubtful.sum()), summers_with_all_three_months=int((~raw.looks_in_months.str.contains("0")).sum()),
               difference_pct_of_usual=dict(pct(moved.abs(), (.5, .9, .95, .99)), bias=round(float(moved.median()), 3), over_10=int((moved.abs() > 10).sum())),
               against_landsat=dict(all=against_landsat(old, new, ls), not_used_for_tuning=against_landsat(old, new, ls[~ls.hylak_id.isin(order[:TUNED_ON])])),
               verdicts={f"{a}, {t}": d.verdict.value_counts().to_dict() for (a, t), d in v.items()},
               from_published_to_new={k: {m: int(n) for m, n in r.items() if n} for k, r in turned.iterrows()}, opposite=int(opposite.sum()))
    kept = int(((web.verdict == "shrinking") & (v["new areas", OLD].verdict == "shrinking")).sum())
    ours, shrinking = out["against_landsat"]["not_used_for_tuning"], int((final.verdict == "shrinking").sum())
    out["expected"] = {
        "1 published summers that keep an area, at least 98%": [round(100 * float((old.notna() & new.notna()).sum().sum() / old.notna().sum().sum()), 2)],
        "2 difference from the published areas, median at most 1%, p95 at most 10%": [out["difference_pct_of_usual"]["median"], out["difference_pct_of_usual"]["p95"]],
        "3 median difference from Landsat, at most 0.15 points above the published method": [ours["new"]["median"], ours["published"]["median"]],
        "4 published shrinking lakes still shrinking when only the areas change, at least 90%": [round(100 * kept / int((web.verdict == "shrinking").sum()), 1)],
        "5 shrinking lakes, 80 to 200": [shrinking],
        "6 lakes that turn from shrinking to growing or back, none": [out["opposite"]]}
    met = [lambda a: a >= 98, lambda a, b: a <= 1 and b <= 10, lambda a, b: a - b <= .15, lambda a: a >= 90, lambda a: 80 <= a <= 200, lambda a: a == 0]
    out["expected"] = {k: dict(measured=x, met=bool(f(*x))) for (k, x), f in zip(out["expected"].items(), met)}
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8", newline="\n")
    names = web[["name", "nearest_settlement"]]
    final.join(names).join(web.verdict.rename("published_verdict")).join(new.set_axis(COLS, axis=1)).round(4).to_csv(HERE / "RO.csv", lineterminator="\n")
    raw.drop(columns="scenes").sort_values(["hylak_id", "year"]).to_csv(HERE / "summers.csv", index=False, lineterminator="\n")
    print(json.dumps(out, indent=1))
