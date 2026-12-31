"""How many months can be judged when lakes that agree borrow Landsat years? See BORROWED.md, written before the measuring.

    python experiments/landsat-history/borrowed.py"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from luciu import anomaly, observations as obs

HERE = Path(__file__).parent
PILOT = HERE.parent / "pilot" / "results"


def judge(s2, landsat, outlines):
    """Every good Sentinel-2 month against the same calendar month of earlier years: Sentinel-2 where good, otherwise Landsat."""
    def good(d):
        d = d[d.quality_status == obs.GOOD]
        return d.assign(year=d.observation_period.str[:4].astype(int), m=d.observation_period.str[5:])[["waterbody_id", "observation_period", "year", "m", "open_water_area_ha"]]
    own = good(s2).assign(borrowed=False)
    mixed = pd.concat([own, good(landsat).assign(borrowed=True)]).drop_duplicates(["waterbody_id", "observation_period"], keep="first")
    rows = []
    for body, g in mixed.groupby("waterbody_id"):
        for r in g[~g.borrowed].itertuples():
            before = g[g.year < r.year]
            same = before[before.m == r.m]
            usual = float(np.percentile(before.open_water_area_ha, 80)) if len(before) else np.nan
            rows.append(dict(waterbody_id=body, observation_period=r.observation_period, open_water_area_ha=r.open_water_area_ha, borrowed_years=int(same.borrowed.sum()),
                             **anomaly.judge(same.open_water_area_ha, r.open_water_area_ha, usual, outlines.get(body, np.nan))))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    old = obs.read(HERE / "results" / "observations-landsat-8-9.parquet")
    lakes = sorted(old.waterbody_id.unique())
    s2, recent = (obs.read(PILOT / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    recent = recent[recent.waterbody_id.isin(lakes)]
    ways = {b: set(g.settings) | set(g.method_version) for b, g in recent.groupby("waterbody_id")}
    if any(set(g.settings) | set(g.method_version) != ways[b] for b, g in old.groupby("waterbody_id")):
        raise SystemExit("the older months were not measured like the newer ones")
    published = pd.read_csv(PILOT / "anomalies.csv")
    outlines = published.groupby("waterbody_id").outline_ha.max().to_dict()
    mine = s2[s2.waterbody_id.isin(lakes)]
    now = judge(mine, pd.concat([recent, old]), outlines)
    both = now.merge(published[["waterbody_id", "observation_period", "status"]], on=["waterbody_id", "observation_period"], suffixes=("", "_published"))
    new = (both.status_published == anomaly.UNKNOWN) & (both.status != anomaly.UNKNOWN)
    before = both[both.status_published != anomaly.UNKNOWN]
    judged = int((published.status != anomaly.UNKNOWN).sum())
    out = dict(measured=len(old), quality=old.quality_status.value_counts().to_dict(), good_by_lake=old[old.quality_status == obs.GOOD].groupby("waterbody_id").size().reindex(lakes, fill_value=0).to_dict(),
               pilot_months=len(published), judged_before=judged, judged_now=judged + int(new.sum()), newly_judged=both[new].status.value_counts().to_dict(),
               newly_judged_by_lake=both[new].groupby("waterbody_id").size().reindex(lakes, fill_value=0).to_dict(),
               judged_already=len(before), same_verdict=int((before.status == before.status_published).sum()),
               changed=before[before.status != before.status_published][["waterbody_id", "observation_period", "status_published", "status"]].to_dict("records"))
    (HERE / "borrowed.json").write_text(json.dumps(out, indent=1), "utf-8", newline="\n")
    both.assign(newly_judged=new).round(5).to_csv(HERE / "borrowed.csv", index=False, lineterminator="\n")
    print(json.dumps(out, indent=1))
