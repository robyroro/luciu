"""From yearly areas to one verdict per lake."""
import argparse

import numpy as np
import pandas as pd

from . import config as c
from .lakes import country_lakes
from .names import attach
from .trends import benjamini_hochberg, trend, verdict

MIN_LOOKS = 2         # clear looks a summer needs to count
MAX_YEAR_UNKNOWN = 0.05
DRY_SHARE = 0.10      # below this share of its usual size a lake counts as dried out


def load(tag):
    folder = c.CACHE / tag
    yearly = pd.concat([pd.read_parquet(f) for f in sorted(folder.glob("*.parquet")) if ".dates" not in f.name])
    dates = pd.concat([pd.read_parquet(f) for f in sorted(folder.glob("*.dates.parquet"))])
    return yearly, dates


def analyse(lakes, yearly, dates):
    ok = yearly[(yearly.clear_looks >= MIN_LOOKS) & (yearly.unknown <= MAX_YEAR_UNKNOWN)]
    table = ok.pivot(index="hylak_id", columns="year", values="area_ha").reindex(columns=list(c.YEARS))
    rows = []
    for hid, r in table.iterrows():
        s = r.dropna()
        t = trend(s.index, s.values) if len(s) else None
        if t is None:
            rows.append(dict(hylak_id=hid, years=len(s)))
            continue
        usual = np.percentile(s, 80)
        rows.append(dict(hylak_id=hid, years=len(s), usual=usual, first=s.iloc[:3].mean(), last=s.iloc[-3:].mean(),
                         lowest=s.min(), lowest_year=int(s.idxmin()),
                         dry_years=[int(y) for y in s.index[s < DRY_SHARE * usual]] if usual > 0 else [], **t))
    out = pd.DataFrame(rows)
    # places that never hold open water in summer are reed beds, old outlines or fields
    out["valid"] = out.p.notna() & (out.usual >= 1) if "p" in out else False
    v = out.valid
    out.loc[v, "q"] = benjamini_hochberg(out.loc[v, "p"])
    out.loc[v, "verdict"] = [verdict(r.change, r.low, r.high, r.q) for r in out[v].itertuples()]
    low = dates.dropna(subset="area_ha").sort_values("area_ha").groupby("hylak_id").head(1).set_index("hylak_id")
    out["min_date"] = out.hylak_id.map(low.date)
    out["min_date_ha"] = out.hylak_id.map(low.area_ha)
    full = lakes.merge(out, on="hylak_id", how="left")
    full["valid"] = full.valid.fillna(False).astype(bool)
    return full, table


def run(code, tag, min_km2):
    lakes = attach(country_lakes(code, min_km2), code)
    yearly, dates = load(tag)
    return analyse(lakes, yearly, dates)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("country")
    p.add_argument("--tag")
    p.add_argument("--min-km2", type=float, default=0.1)
    a = p.parse_args()
    full, table = run(a.country, a.tag or a.country, a.min_km2)
    folder = c.CACHE / "results"
    folder.mkdir(exist_ok=True)
    full.to_parquet(folder / f"{a.country}.parquet")
    table.to_parquet(folder / f"{a.country}.years.parquet")
    print(full.valid.value_counts().to_dict(), full.verdict.value_counts().to_dict())
