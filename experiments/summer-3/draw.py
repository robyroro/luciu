"""Draws the lakes of the check outside Romania: by place and by lot, before anything was measured there.

    python experiments/summer-3/draw.py"""
from pathlib import Path

import numpy as np

from luciu import catalog

HERE, EACH, SEED = Path(__file__).parent, 25, 20270101
REGIONS = {   # west, south, east, north, and why
    "kiskunsag": (19.0, 46.3, 20.2, 47.2, "soda lakes and reeds, Hungary"),
    "vojvodina": (19.8, 45.0, 21.0, 46.0, "fish ponds and soda lakes, Serbia"),
    "odesa": (29.9, 45.5, 31.2, 46.8, "salt lagoons and steppe ponds, Ukraine and Moldova"),
    "la_mancha": (-3.8, 38.9, -2.4, 39.9, "salt lakes that dry in summer, Spain"),
    "anatolia": (32.4, 37.6, 34.2, 39.0, "salt lakes, Turkey"),
    "nile": (30.2, 30.3, 32.4, 31.6, "high sun, fish ponds, plants, Egypt"),
    "alentejo": (-8.4, 37.6, -7.2, 38.6, "high sun, reservoirs, Portugal"),
    "macedonia": (21.5, 39.3, 23.5, 41.2, "reservoirs and shallow lakes, Greece"),
    "masuria": (21.2, 53.6, 22.2, 54.2, "ordinary lakes, Poland"),
    "savonia": (27.0, 62.4, 28.0, 63.0, "black water, Finland"),
}

if __name__ == "__main__":
    t, rng, out = catalog.index(), np.random.default_rng(SEED), []
    x, y = (t.west + t.east) / 2, (t.south + t.north) / 2
    for name, (w, s, e, n, _) in REGIONS.items():
        k = t[(x > w) & (x < e) & (y > s) & (y < n) & t.lake_area.between(.1, 10) & (t.country != "Romania")].sort_values("hylak_id")
        k = k.iloc[np.sort(rng.choice(len(k), min(EACH, len(k)), replace=False))]
        out.append(k.assign(region=name)[["hylak_id", "region", "country", "lake_name", "kind", "lake_area"]])
    import pandas as pd
    d = pd.concat(out)
    d.to_csv(HERE / "lakes.csv", index=False, lineterminator="\n")
    print(d.groupby("region", sort=False).agg(lakes=("hylak_id", "size"), median_km2=("lake_area", "median")).to_string(), len(d))
