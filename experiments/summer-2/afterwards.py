"""Looked at after the results were known, so none of this was announced. See RESULTS.md.

    python experiments/summer-2/afterwards.py"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import config as c

HERE, Y = Path(__file__).parent, list(c.YEARS)
COLS = [f"ha_{y}" for y in Y]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    web = pd.read_csv(c.ROOT / "web" / "data" / "RO.csv").set_index("hylak_id").sort_index()
    d = pd.read_csv(HERE / "RO.csv").set_index("hylak_id")
    s = pd.read_csv(HERE / "summers.csv").set_index(["hylak_id", "year"])
    old, new = (x[COLS].set_axis(Y, axis=1) for x in (web, d))
    far = (100 * (new - old).div(web.usual_ha, axis=0)).stack().dropna()
    ls = pd.concat([pd.read_parquet(c.CACHE / f"{k}.parquet") for k in ("check_random", "history_RO", "persistence_random")]).drop_duplicates(["hylak_id", "year"])
    ls = ls[(ls.unknown <= c.MAX_UNKNOWN) & (ls.clear_looks >= 2) & ls.year.isin(Y)].set_index(["hylak_id", "year"]).area_ha
    k = pd.DataFrame(dict(far=far, old=old.stack(), new=new.stack())).rename_axis(["hylak_id", "year"])
    k = k.join(ls.rename("ls"), how="inner").dropna()
    if k.index.has_duplicates:
        raise SystemExit("a summer was matched more than once")
    k["usual"] = web.usual_ha.reindex(k.index.get_level_values(0)).to_numpy()
    k = k[(k.usual >= 10) & (k.far.abs() > 5)]
    nearer = (k.new - k.ls).abs() < (k.old - k.ls).abs()
    size = pd.cut(web.usual_ha, [0, 5, 10, 50, 1e9], labels=["1-5 ha", "5-10 ha", "10-50 ha", "over 50 ha"])
    apart = pd.DataFrame(dict(size=size.reindex(far.index.get_level_values(0)).to_numpy(), big=(far.abs() > 10).to_numpy())).groupby("size", observed=True).big.agg(["sum", "count"])
    lost = (web.verdict == "shrinking") & (d.verdict == "uncertain")
    out = dict(
        where_the_methods_differ_by_over_5_pct=dict(lake_summers_with_landsat=len(k), lakes=int(k.index.get_level_values(0).nunique()), new_nearer_to_landsat=int(nearer.sum())),
        differences_over_10_pct_by_size={i: f"{r['sum']} of {r['count']}" for i, r in apart.iterrows()},
        without_verdict=[dict(hylak_id=int(i), name=str(web.name[i]), published_usual_ha=float(web.usual_ha[i]), new_p80=round(float(new.loc[i].quantile(.8)), 2), summers=int(d.summers[i])) for i in d.index[d.verdict == "no verdict"]],
        share_of_lakes_with_p_below_005=dict(all=round(float((d.p <= .05).mean()), 3), falling=round(float(((d.p <= .05) & (d.change < 0)).mean()), 3), rising=round(float(((d.p <= .05) & (d.change > 0)).mean()), 3)),
        slopes=dict(negative=int((d.change < 0).sum()), positive=int((d.change > 0).sum()), under_minus_5=int((d.change <= -5).sum()), over_plus_5=int((d.change >= 5).sum())),
        now_uncertain=dict(lakes=int(lost.sum()), median_change=round(float(d.change[lost].median()), 1), median_p=round(float(d.p[lost].median()), 3)),
        usual_ha_of_shrinking=dict(published=round(float(web.usual_ha[web.verdict == "shrinking"].sum())), new=round(float(web.usual_ha[d.verdict == "shrinking"].sum()))),
        largest=[dict(name=str(r["name"]), usual_ha=r.usual_ha, published=r.verdict, new=d.verdict[i], change=round(float(d.change[i]), 1), p=float(d.p[i])) for i, r in web[web.verdict.isin(["shrinking", "growing"])].nlargest(15, "usual_ha").iterrows()],
        doubtful_looks=dict(all=int(s.doubtful.sum()), lakes_with_any=int((s.groupby("hylak_id").doubtful.sum() > 0).sum()), in_the_20_worst_lakes=int(s.groupby("hylak_id").doubtful.sum().nlargest(20).sum())))
    (HERE / "afterwards.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
