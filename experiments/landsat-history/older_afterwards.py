"""Looked at after the result of older.py was known. It explains; it decides nothing.

    python experiments/landsat-history/older_afterwards.py"""
import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("older", HERE / "older.py")
older = importlib.util.module_from_spec(spec)
spec.loader.exec_module(older)
obs, anomaly, NUNTASI = older.obs, older.anomaly, "hydrolakes:171404"

if __name__ == "__main__":
    old7, old5, l8 = (obs.read(HERE / "results" / f"observations-{k}.parquet") for k in ("landsat-7", "landsat-5", "landsat-8-9"))
    lakes = set(l8.waterbody_id)
    s2, recent = (obs.read(older.PILOT / f"observations-{k}.parquet") for k in ("sentinel-2", "landsat-8-9"))
    s2, recent = (d[d.waterbody_id.isin(lakes)] for d in (s2, recent))
    outlines = pd.read_csv(older.PILOT / "anomalies.csv").groupby("waterbody_id").outline_ha.max().to_dict()
    new = {"sentinel-2": s2, "landsat-8-9": pd.concat([recent, l8])}
    a = older.link(older.first_good(new), older.good(old7), outlines, (2013, 2021))
    b = older.link(older.good(old7), older.good(old5), outlines, (1999, 2011))
    pooled = {k: dict(lakes=int(d.waterbody_id.nunique()), months=len(d), within_limit=int((d.e.abs() <= 1).sum()), median_difference=round(float(d.e.median()), 3)) for k, d in (("A", a), ("B", b))}
    good7 = older.good(old7)
    stripes = {k: round(100 * float((old7[m].quality_status == "good").mean()), 1) for k, m in (
        ("before_june_2003_pct_good", old7.observation_period < "2003-06"), ("after_pct_good", old7.observation_period >= "2003-06"))}
    # what Lake Nuntasi would have got if 11 common months had been enough
    if_allowed = older.judge({**new, "landsat-7": old7[old7.waterbody_id == NUNTASI]}, outlines)
    if_allowed = if_allowed[(if_allowed.waterbody_id == NUNTASI) & (if_allowed.observation_period == "2020-09")]
    septembers = pd.concat([d[(d.waterbody_id == NUNTASI) & d.observation_period.str.endswith("-09") & d.open_water_area_ha.notna()] for d in (*new.values(), old7, old5)])
    now = pd.read_csv(HERE / "older.csv")
    turned = now[(now.status != now.status_with_landsat_8) & (now.status_with_landsat_8 != anomaly.UNKNOWN)]
    fresh = now[(now.status_with_landsat_8 == anomaly.UNKNOWN) & (now.status != anomaly.UNKNOWN)]
    out = dict(pooled=pooled, landsat_7_good_months=stripes, nuntasi_september_2020_if_allowed=if_allowed.to_dict("records"),
               nuntasi_septembers=septembers.sort_values("observation_period")[["observation_period", "sensor", "quality_status", "open_water_area_ha"]].to_dict("records"),
               why_turned=turned[["waterbody_id", "observation_period", "status_with_landsat_8", "earlier_years", "open_water_area_ha", "normal_ha", "earlier_low_ha", "earlier_high_ha", "difference_pct", "p_value"]].to_dict("records"),
               newly_judged=fresh.status.value_counts().to_dict(), newly_unusual=fresh[fresh.status != anomaly.NORMAL][["waterbody_id", "observation_period", "status", "earlier_years"]].to_dict("records"),
               newly_judged_by_lake=fresh.waterbody_id.value_counts().to_dict())
    (HERE / "older-afterwards.json").write_text(json.dumps(out, indent=1, default=lambda x: x.item()), "utf-8", newline="\n")
    print(json.dumps(out, default=lambda x: x.item()))
