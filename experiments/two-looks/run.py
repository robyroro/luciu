"""What would counting undecided pixels as half do to the monthly areas? Estimated from tables already measured; reads no image.

    python experiments/two-looks/run.py

With two clear looks that both show the whole lake, the water seen in both and the water seen in either add up to the two single areas.
So the month under each rule follows from numbers already stored: method 4 (either look), both looks, or the mean, which is method 5.
Other months are left as they are. The lakes are those of the blind check and the pilot, which have been looked at before."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("dry_lakes", HERE.parent / "dry-lakes" / "run.py")
dry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dry)
RULES = ("either look (method 4)", "both looks", "half (method 5)")


def rules(d, k):
    area, a, b = (d[f"{c}_{k}"] for c in ("open_water_area_ha", "smallest_look_ha", "largest_look_ha"))
    two = (d[f"median_clear_looks_{k}"] == 2) & (d[f"valid_observation_count_{k}"] == 2)
    return two, dict(zip(RULES, (area, area.where(~two, (a + b - area).clip(lower=0)), area.where(~two, (a + b) / 2))))


def numbers(e):
    return dict(median=round(float(np.median(np.abs(e))), 2), p90=round(float(np.quantile(np.abs(e), .9)), 2),
                mean_signed=round(float(e.mean()), 2), rms=round(float(np.sqrt((e ** 2).mean())), 2))


def gain(e, lakes, draws=2000):
    """Method 4 minus method 5, so above zero is better, with a 95% interval from redrawing whole lakes."""
    old, new = e[RULES[0]].to_numpy(), e[RULES[2]].to_numpy()
    where, rng = list(pd.Series(range(len(lakes))).groupby(lakes.to_numpy()).indices.values()), np.random.default_rng(0)
    stats = dict(median=lambda v: np.median(np.abs(v)), p90=lambda v: np.quantile(np.abs(v), .9), rms=lambda v: np.sqrt((v ** 2).mean()))
    picks = [np.concatenate([where[i] for i in rng.integers(0, len(where), len(where))]) for _ in range(draws)]
    return {n: [round(float(x), 2) for x in (f(old) - f(new), *np.quantile([f(old[p]) - f(new[p]) for p in picks], [.025, .975]))] for n, f in stats.items()}


if __name__ == "__main__":
    d = pd.concat([dry.pairs("blind"), dry.pairs("pilot")], ignore_index=True)
    size = d[["usual", "outline"]].max(axis=1)
    (two_s, s), (two_l, l) = rules(d, "s"), rules(d, "l")
    error = pd.DataFrame({r: 100 * (s[r] - l[r]) / size for r in RULES})
    groups = {"only Sentinel-2 has two looks": two_s & ~two_l, "only Landsat has two looks": ~two_s & two_l, "both have two looks": two_s & two_l,
              "any of these": two_s | two_l, "all months": size > 0}
    out = {n: dict(months=int(m.sum()), lakes=int(d.waterbody_id[m].nunique()), **{r: numbers(error[r][m]) for r in RULES},
                   gain_of_method_5=gain(error[m], d.waterbody_id[m])) for n, m in groups.items()}
    (HERE / "results.json").write_text(json.dumps(out, indent=1), "utf-8", newline="\n")
    print(json.dumps(out, indent=1))
