"""Gathers the published tables into one folder that can be uploaded to a dataset repository. It uploads nothing itself.

    python -m luciu.dataset data/release      # the folder must be new or made by this command

Parquet files, a manifest with a checksum, size, row count and licence for each, and dataset/README.md as the dataset card."""
import argparse
import hashlib
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import shutil

import pandas as pd

from . import config as c
from . import observations as obs
from .store import now, write_json

SCHEMA = "luciu-dataset/1"
ODBL = "ODbL-1.0"      # holds names and dams from OpenStreetMap
CCBY = "CC-BY-4.0"     # derived from HydroLAKES outlines and Copernicus and USGS images only
RESULTS = c.ROOT / "experiments" / "pilot" / "results"


def tables():
    """name -> (table, what it is, licence)"""
    romania, eu = (pd.read_csv(c.ROOT / "web" / "data" / f"{k}.csv") for k in ("RO", "EU"))
    summers = pd.concat([romania, eu[eu.country != "RO"]]).sort_values("hylak_id")  # Romania's large lakes are in both files, with the same numbers
    lakes = summers.drop(columns=[k for k in summers if k.startswith("ha_")])
    long = summers.melt(["hylak_id"], [k for k in summers if k.startswith("ha_")], "summer", "open_water_area_ha")
    long["summer"] = long.summer.str[3:].astype(int)
    out = {
        "summer_trends": (lakes, "one row per lake: names, windows, trend, verdict; Romania over 10 ha, EU over 1 km2", ODBL),
        "summer_areas": (long.sort_values(["hylak_id", "summer"]), "one row per lake and summer (July-September), 2016-2026; empty area = not enough clear images", ODBL),
    }
    found = [obs.read(f) for f in sorted(RESULTS.glob("observations-*.parquet"))]
    if found:
        out["monthly_observations"] = (obs.table(pd.concat(found)), "one row per lake, month and satellite; pilot of 17 lakes", CCBY)
        out["monthly_anomalies"] = (pd.read_csv(RESULTS / "anomalies.csv"), "one row per lake and month: compared with the same month of earlier years", CCBY)
    return out


def package():
    try:
        return version("luciu")
    except PackageNotFoundError:
        return "source"


def build(folder):
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()) and not (folder / "manifest.json").exists():
        raise SystemExit(f"{folder} holds something else; choose a new folder")
    (folder / "data").mkdir(parents=True, exist_ok=True)
    files = []
    for name, (d, about, licence) in tables().items():
        path = folder / "data" / f"{name}.parquet"
        if name == "monthly_observations":
            obs.write(d, path)
        else:
            d.to_parquet(path, index=False, compression="zstd")
        files.append(dict(path=f"data/{name}.parquet", about=about, licence=licence, rows=len(d), columns=list(d.columns), bytes=path.stat().st_size,
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    shutil.copy(c.ROOT / "dataset" / "README.md", folder / "README.md")
    write_json(folder / "manifest.json", dict(schema=SCHEMA, created=now(), software=package(), observation_schema=obs.VERSION, files=files), indent=1)
    return files


def verify(folder):
    """True when every file is the one the manifest describes."""
    folder = Path(folder)
    listed = json.loads((folder / "manifest.json").read_text("utf-8"))["files"]
    return all(hashlib.sha256((folder / f["path"]).read_bytes()).hexdigest() == f["sha256"] for f in listed)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")
    a = p.parse_args()
    for f in build(a.folder):
        print(f"{f['path']:42} {f['rows']:>8,} rows {f['bytes'] / 1e6:6.2f} MB  {f['licence']}")
    print("checksums", "match" if verify(a.folder) else "DO NOT MATCH")
