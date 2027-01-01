"""Errors of the water rule against what two people saw. See README.md, written before the draw.

    python experiments/hand-check/results.py answers/luciu-verificare-A.csv answers/luciu-verificare-B.csv
    python experiments/hand-check/results.py A.csv B.csv --settled settled.csv

The first call compares the two people and writes disputed.csv, the squares to look at once more together. The key is opened only
by the second call, when nothing is disputed any more."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
ANSWERS = ("water", "land", "ice", "salt", "unclear")
KEY = ["image", "point"]


def read(path):
    d = pd.read_csv(path, dtype={"image": str})
    if d.duplicated(KEY).any() or not set(d.answer) <= set(ANSWERS):
        raise SystemExit(f"{path}: a square answered twice, or an unknown answer")
    return d.set_index(KEY).answer


def side(a):
    return a.where(a.isin(["water", "unclear"]), "other")


def agreement(a, b):
    """On squares where both could tell: share of equal answers and Cohen's kappa, water against everything else."""
    a, b = side(a), side(b)
    both = (a != "unclear") & (b != "unclear")
    x, y = a[both] == "water", b[both] == "water"
    same, chance = (x == y).mean(), x.mean() * y.mean() + (1 - x.mean()) * (1 - y.mean())
    return dict(squares=len(a), both_could_tell=int(both.sum()), same_pct=round(float(100 * same), 1), kappa=round(float((same - chance) / (1 - chance)), 3) if chance < 1 else None)


def settle(a, b, settled=None):
    """(truth, disputed). Equal on water or not: agreed. Everything else needs a look together."""
    truth = a.where(side(a) == side(b))
    disputed = truth[truth.isna()].index
    if settled is not None:
        if missing := set(disputed) - set(settled.index):
            raise SystemExit(f"{len(missing)} disputed squares have no common answer")
        truth[disputed] = settled.loc[disputed]
    return truth, disputed


def errors(d, draws=2000, seed=1):
    """Shares of area. Every image counts the same, whatever its lake's size. The interval comes from drawing whole images again."""
    known = d[d.truth != "unclear"]
    if known.empty:
        return dict(images=0, squares=0, unclear=len(d))
    wet, true = known.method == "water", known.truth == "water"
    sums = pd.DataFrame({k: known.share.where(m, 0.0) for k, m in (("wrong", wet & ~true), ("wet", wet), ("missed", true & ~wet), ("true", true))}).groupby(known.image).sum().to_numpy()
    n = len(sums)
    again = np.random.default_rng(seed).multinomial(n, np.full(n, 1 / n), size=draws) @ sums
    out = dict(images=n, squares=len(known), unclear=len(d) - len(known))
    for name, k in (("commission_pct", 0), ("omission_pct", 2)):
        part, whole = sums[:, k].sum(), sums[:, k + 1].sum()
        ok = again[:, k + 1] > 0
        out[name] = round(float(100 * part / whole), 1) if whole > 0 else None
        out[name + "_95"] = [round(float(q), 1) for q in np.quantile(100 * again[ok, k] / again[ok, k + 1], [.025, .975])] if whole > 0 else None
    return out


def report(d):
    out = dict(usable=errors(d[d.usable]), all_images=errors(d), not_usable=errors(d[~d.usable]))
    for k, g in d.groupby("condition"):
        out[k] = dict(usable=errors(g[g.usable]), all_images=errors(g))
    wrong = d[(d.truth != "unclear") & ((d.truth == "water") != (d.method == "water"))]
    out["taken_for_water"] = wrong[wrong.method == "water"].truth.value_counts().to_dict()
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("first"), p.add_argument("second"), p.add_argument("--settled")
    p = p.parse_args()
    drawn = json.loads((HERE / "draw.json").read_text("utf-8"))
    a, b = read(p.first), read(p.second)
    if len(a) != drawn["points"] or set(a.index) != set(b.index):
        raise SystemExit(f"not finished: {len(a)} and {len(b)} answers of {drawn['points']}")
    b = b.loc[a.index]
    out = dict(agreement=agreement(a, b))
    truth, disputed = settle(a, b, read(p.settled) if p.settled else None)
    if not p.settled and len(disputed):
        pd.DataFrame(dict(first=a[disputed], second=b[disputed])).to_csv(HERE / "disputed.csv", lineterminator="\n")
        print(json.dumps(out), f"\n{len(disputed)} squares to settle together: disputed.csv. Write image,point,answer into a file and pass it with --settled.")
        raise SystemExit
    from luciu import config
    path = config.CACHE / "hand-check" / "key.parquet"
    if hashlib.sha256(path.read_bytes()).hexdigest() != drawn["key_sha256"]:
        raise SystemExit("the key is not the one that was registered")
    key = pd.read_parquet(path)
    d = key.merge(truth.rename("truth").reset_index(), on=KEY, validate="1:1")
    if len(d) != len(key):
        raise SystemExit("answers and key do not match")
    out.update(settled_together=len(disputed), **report(d))
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8", newline="\n")
    d.to_csv(HERE / "squares.csv", index=False, lineterminator="\n")
    print(json.dumps(out, indent=1))
