"""Draws the 100 lakes of the blind check and writes blind.toml. No image is read.

Five lakes in each of 20 cells: five belts of latitude by four sizes. Inside a cell every lake comes from another country, otherwise
Canada would fill the north. Left out: the 17 pilot lakes and all of Romania, because the rules were tuned there.
Run it again and it writes the same file. A lake that turns out badly is not replaced."""
from pathlib import Path
import tomllib

import numpy as np
import pandas as pd

from luciu.catalog import index

SEED, EACH = 20270101, 5
BELTS = {"south": (-60, -23.5), "tropics": (-23.5, 23.5), "north 23-40": (23.5, 40), "north 40-55": (40, 55), "north 55-72": (55, 72)}
SIZES = {"10-50 ha": (.1, .5), "50-200 ha": (.5, 2), "200-1000 ha": (2, 10), "1000-10000 ha": (10, 100)}
HERE = Path(__file__).parent
HEAD = '''# The blind check: 100 lakes drawn by draw.py before anything was measured. See README.md. Do not edit by hand.
name = "blind"
years = [2021, 2025]
months = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

[registered]       # the comparison refuses numbers made with any other method
methods = ["s2-month-4", "landsat-month-4"]

'''


def draw(table, used):
    middle = (table.south + table.north) / 2
    free = table[~table.hylak_id.isin(used) & (table.country != "Romania")].sort_values("hylak_id")
    out = []
    for i, (belt, (s, n)) in enumerate(BELTS.items()):
        for j, (size, (lo, hi)) in enumerate(SIZES.items()):
            cell = free[(middle[free.index] >= s) & (middle[free.index] < n) & (free.lake_area >= lo) & (free.lake_area < hi)]
            got = cell.sample(frac=1, random_state=np.random.RandomState([SEED, i, j])).drop_duplicates("country").head(EACH)
            if len(got) < EACH:
                raise SystemExit(f"only {len(got)} countries have a lake for {belt}, {size}")
            out.append(got.assign(belt=belt, size=size, in_cell=len(cell)))
    return pd.concat(out)


def write(lakes, rules):
    text = HEAD + rules
    for r in lakes.itertuples():
        label = f"{r.lake_name}, {r.country}" if isinstance(r.lake_name, str) else r.country
        text += f'\n[[lake]]\nid = {r.hylak_id}\nchosen = "random"\nlabel = "{label}"\nbelt = "{r.belt}"\nsize = "{r.size}"\n'
    return text


if __name__ == "__main__":
    pilot = (HERE.parent / "pilot" / "pilot.toml").read_text("utf-8")
    rules = pilot[pilot.index("[rules]"):pilot.index("[[lake]]")].rstrip() + "\n"
    lakes = draw(index(), [k["id"] for k in tomllib.loads(pilot)["lake"]])
    (HERE / "blind.toml").write_text(write(lakes, rules), "utf-8", newline="\n")
    print(lakes.groupby(["belt", "size"], sort=False).agg(drawn=("hylak_id", "size"), out_of=("in_cell", "first")).unstack().to_string())
    print(lakes.continent.value_counts().to_string(), lakes.country.nunique(), "countries", lakes.kind.value_counts().to_dict(), sep="\n")
