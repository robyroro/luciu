"""Rain minus potential evaporation around a group of lakes, from NASA POWER (free, no account)."""
import argparse
import calendar
import json

import numpy as np
import pandas as pd
import requests

from .config import RAW

URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"


def monthly(lon, lat, first=1984, last=2025):
    path = RAW / "rain" / f"{lat:.1f}_{lon:.1f}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(URL, timeout=120, params=dict(
            parameters="PRECTOTCORR,T2M,T2M_MAX,T2M_MIN", community="AG", longitude=lon, latitude=lat,
            start=first, end=last, format="JSON"))
        r.raise_for_status()
        path.write_text(r.text)
    p = json.loads(path.read_text())["properties"]["parameter"]
    d = pd.DataFrame(p)
    d = d[d.index.str[4:].astype(int) <= 12].replace(-999, np.nan)
    d["year"], d["month"] = d.index.str[:4].astype(int), d.index.str[4:].astype(int)
    d["days"] = [calendar.monthrange(y, m)[1] for y, m in zip(d.year, d.month)]
    return d


def extraterrestrial(lat, month):
    """Mean daily radiation at the top of the atmosphere in mm of water (FAO-56)."""
    j = 30.4 * month - 15
    phi = np.radians(lat)
    dr, delta = 1 + .033 * np.cos(2 * np.pi * j / 365), .409 * np.sin(2 * np.pi * j / 365 - 1.39)
    w = np.arccos(-np.tan(phi) * np.tan(delta))
    return .408 * 37.6 * dr * (w * np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.sin(w))


def balance(lon, lat):
    """mm per hydrological year (October to September), named after the year it ends in."""
    d = monthly(lon, lat)
    # POWER's monthly max/min are the month's extremes; half their spread is close to the mean daily range
    spread = (d.T2M_MAX - d.T2M_MIN).clip(lower=0) / 2
    pet = .0023 * extraterrestrial(lat, d.month) * (d.T2M + 17.8).clip(lower=0) * np.sqrt(spread)
    d["rain"], d["pet"] = d.PRECTOTCORR * d.days, pet * d.days
    d["hy"] = d.year + (d.month >= 10)
    g = d.groupby("hy").agg(rain=("rain", "sum"), pet=("pet", "sum"), temp=("T2M", "mean"), months=("rain", "count"))
    g = g[g.months == 12]
    return g.assign(balance=g.rain - g.pet).drop(columns="months")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lon", type=float)
    p.add_argument("lat", type=float)
    a = p.parse_args()
    print(balance(a.lon, a.lat).round(1).to_string())
