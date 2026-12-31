"""From yearly areas to one verdict per lake."""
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


def confirmed_low(dates):
    """Smallest area backed by two images of the same summer. One image alone can be fooled by thin haze."""
    second = dates.dropna(subset="area_ha").sort_values("area_ha", kind="stable").groupby(["hylak_id", "year"]).nth(1)
    return second.sort_values("area_ha", kind="stable").groupby("hylak_id").head(1).set_index("hylak_id")


STATS = ["hylak_id", "years", "usual", "first", "last", "lowest", "lowest_year", "dry_years", "change", "low", "high", "p"]


def analyse(lakes, yearly, dates, years=c.YEARS):
    ok = yearly[(yearly.clear_looks >= MIN_LOOKS) & (yearly.unknown <= MAX_YEAR_UNKNOWN)]
    table = ok.pivot(index="hylak_id", columns="year", values="area_ha").reindex(columns=list(years))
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
    out = pd.DataFrame(rows, columns=STATS)
    # places that never hold open water in summer are reed beds, old outlines or fields
    out["valid"] = out.p.notna() & (out.usual >= 1)
    v = out.valid
    out.loc[v, "q"] = benjamini_hochberg(out.loc[v, "p"])
    out.loc[v, "verdict"] = [verdict(r.change, r.low, r.high, r.q) for r in out[v].itertuples()]
    low = confirmed_low(dates)
    out["min_date"] = out.hylak_id.map(low.date)
    out["min_date_ha"] = out.hylak_id.map(low.area_ha)
    full = lakes.merge(out, on="hylak_id", how="left")
    full["valid"] = full.valid.fillna(False).astype(bool)
    return full, table


def run(code, tag, min_km2):
    """Each country is its own family of tests, so a verdict does not depend on what else is on the map."""
    lakes = attach(country_lakes(code, min_km2), code)
    yearly, dates = load(tag)
    ids = set(lakes.hylak_id)
    return analyse(lakes, yearly[yearly.hylak_id.isin(ids)], dates[dates.hylak_id.isin(ids)])

