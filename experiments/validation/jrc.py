"""The pilot lakes in JRC Global Surface Water (Pekel et al. 2016), year 2020, against Luciu's months of 2020.

The JRC seasonality layer says in how many months of 2020 a 30 m pixel was water. Water in all 12 months is the permanent
area, water in at least one is the largest extent. Luciu's months should fall between the two. JRC classifies Landsat with an expert system,
so unlike the Landsat check it does not share Luciu's water index."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np
import pandas as pd

from luciu import catalog, observations as obs, observe
from luciu.sensors import SENSORS, pages, read_band
from luciu.water import lake_water

HERE = Path(__file__).parent


def one(row, near, rules):
    lake, _ = observe.place(row, near, SENSORS["landsat-8-9"], observe.rules_for(row, rules))
    pieces = [f["assets"]["seasonality"]["href"] for f in pages({"collections": ["jrc-gsw"], "bbox": observe.bbox(row.geometry), "limit": 20})]
    months = np.maximum.reduce([np.where((v := read_band(h, lake, False)) > 12, 0, v) for h in pieces])
    area = lambda m: float(lake_water(m.astype("uint8"), lake.zone, lake.core).sum() * lake.pixel_ha)
    return row.waterbody_id, area(months == 12), area(months >= 1)


if __name__ == "__main__":
    e, lakes, _, _, rules = observe.load(HERE.parent / "pilot" / "pilot.toml")
    near, label = catalog.around(lakes, 8000), {f"hydrolakes:{k['id']}": k["label"] for k in e["lake"]}
    with ThreadPoolExecutor(6) as pool:
        jrc = pd.DataFrame(pool.map(lambda r: one(r, near, rules), lakes.itertuples()), columns=["waterbody_id", "jrc_permanent_ha", "jrc_largest_ha"]).set_index("waterbody_id")
    d = obs.read(HERE.parent / "pilot" / "results" / "observations-sentinel-2.parquet")
    g = d[d.observation_period.str.startswith("2020") & (d.quality_status == obs.GOOD)].groupby("waterbody_id").open_water_area_ha
    t = jrc.join(g.agg(months="size", smallest_ha="min", median_ha="median", largest_ha="max"))
    slack = 0.05 * t.jrc_largest_ha
    t["median_within"] = np.where(t.months.isna(), None, (t.median_ha >= t.jrc_permanent_ha - slack) & (t.median_ha <= t.jrc_largest_ha + slack))
    t.insert(0, "label", t.index.map(label))
    t.round(1).to_csv(HERE / "jrc-2020.csv", lineterminator="\n")
    print(t.round(1).to_string())
    seen = t.median_within.dropna()
    (HERE / "jrc-2020.json").write_text(json.dumps(dict(source="JRC Global Surface Water 1984-2020 (v1.3), seasonality 2020, doi:10.1038/nature20584", lakes=len(t),
                                                         compared=len(seen), median_between_permanent_and_largest=int(seen.sum()), slack_pct=5), indent=1), "utf-8")
