"""How often do the anomaly rules cry wolf, and how often do they miss a real drop? Simulated lakes, so the truth is known.

Areas are % of the usual size. `ordinary` cases contain nothing unusual, so every flag is a false alarm."""
import json
from pathlib import Path

import numpy as np

from luciu.anomaly import MIN_CHANGE, NOISE, _ordinary, robust_z

N = 20_000


def series(rng, n, cv, rho=0.0, skew=False, slope=0.0):
    """n earlier years and the year under test."""
    e = rng.normal(size=(N, n + 1))
    x = e.copy()
    for i in range(1, n + 1):
        x[:, i] = rho * x[:, i - 1] + np.sqrt(1 - rho ** 2) * e[:, i]
    x = np.exp(cv * x) * 100 if skew else 100 + 100 * cv * x
    return np.maximum(x + slope * np.arange(n + 1), 0)


def flagged(x, alpha):
    h, v = x[:, :-1], x[:, -1]
    n = h.shape[1]
    z, null = robust_z(h, v, NOISE * 100), _ordinary(n)
    p = (N_NULL - np.searchsorted(null, np.abs(z), "left") + 1) / (N_NULL + 1)
    return (p <= alpha) & (np.abs(v - np.median(h, 1)) >= MIN_CHANGE) & ((v < h.min(1)) | (v > h.max(1)))


N_NULL = len(_ordinary(5))
ORDINARY = {"independent years, 10% spread": dict(cv=.10), "independent years, 25% spread": dict(cv=.25),
            "years that resemble the last (0.3), 25% spread": dict(cv=.25, rho=.3), "years that resemble the last (0.6), 25% spread": dict(cv=.25, rho=.6),
            "skewed areas, 25% spread": dict(cv=.25, skew=True), "steady loss of 3% a year, 10% spread": dict(cv=.10, slope=-3)}

if __name__ == "__main__":
    rng, rows = np.random.default_rng(7), []
    for n in (5, 6, 8, 10):
        for alpha in (.01, .02, .05, .10):
            r = dict(earlier_years=n, alpha=alpha, false_alarms={k: round(float(flagged(series(rng, n, **kw), alpha).mean()), 4) for k, kw in ORDINARY.items()}, found={})
            for drop in (20, 30, 50, 80):
                for cv in (.05, .10, .25):
                    x = series(rng, n, cv)
                    x[:, -1] = np.maximum(x[:, -1] - drop, 0)
                    r["found"][f"drop of {drop}%, {cv:.0%} spread"] = round(float(flagged(x, alpha).mean()), 3)
            rows.append(r)
    Path(__file__).with_name("results.json").write_text(json.dumps(dict(simulated_lakes=N, min_change=MIN_CHANGE, noise=NOISE, results=rows), indent=1), "utf-8")
    for r in rows:
        f, g = list(r["false_alarms"].values()), r["found"]
        print(r["earlier_years"], r["alpha"], "false", f, "| found 30/10", g["drop of 30%, 10% spread"], "50/10", g["drop of 50%, 10% spread"], "50/25", g["drop of 50%, 25% spread"], "80/25", g["drop of 80%, 25% spread"])
