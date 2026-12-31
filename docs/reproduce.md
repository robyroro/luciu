# Reproducing the results

Everything runs on an ordinary computer, without a GPU, an account or a paid service.

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Linux, macOS: .venv/bin/pip
.venv/Scripts/pip install --no-deps -e .          # lets the scripts in experiments/ find the package
python -m pytest                                  # no network needed, about 10 seconds
python -m pytest -m live                          # asks the real catalogue: one small lake, one month, both satellites
```

Outlines: [HydroLAKES](https://www.hydrosheds.org/products/hydrolakes) (polygons, shapefile) in `data/raw/hl/`. Raw data and caches stay in `data/raw` and `data/cache`, outside git.

## The monthly pilot

```
python -m luciu.observe experiments/pilot/pilot.toml --estimate
python -m luciu.observe experiments/pilot/pilot.toml
python -m luciu.observe experiments/pilot/pilot.toml --sensor landsat-8-9 --years 2021-2025
python experiments/validation/landsat.py
python experiments/validation/jrc.py
python -m luciu.publish experiments/pilot/pilot.toml
```

Expected: 2,227 lake-months from Sentinel-2 (1,344 `good`) and 1,020 from Landsat (488 `good`). Run it again to continue after an interruption, to retry what failed, or to add new months; what is already measured with the same settings is kept.

The Landsat run ends with exit code 1 and one `read_failed` month (lake 166678, May 2022): the green band of `LC09_L2SP_150025_20220510_20220512_02_T1` is damaged on the server.

Repeating the whole of 2020 from an empty cache gave the same status, images and settings for all 204 lake-months, and the same area to the last digit. The archive itself can change: ESA reprocesses old images, and then `scene_ids` show what was used.

## The world catalogue on the map, and names

```
python -m luciu.atlas                             # every HydroLAKES lake as a dot, about a minute, no network
python experiments/names/gather.py data/raw/names/found   # asks OpenStreetMap and Wikidata, about half an hour
python experiments/names/choose.py data/raw/names/found
python -m luciu.names                             # puts the names in the finished tables; no number changes
```

`gather.py` only asks about lakes that have no name in the published tables, so after a finished run there is little left to ask.

## What it costs

Measured with 24 threads on one computer (12 cores, December 2026). The download is all the computer received during the run, so it is an upper bound.

| | Lake-months | Time | Download |
|---|---:|---:|---:|
| Sentinel-2 | 2,227 | 4 min 36 s | 15.3 GB |
| Landsat | 1,020 | 1 min 31 s | 2.5 GB |

At that rate one year of every lake over 10 km² (16,689 lakes, 200,000 lake-months) would take about 1.4 TB and 7 hours; every lake over 1 km² (185,181) about 15 TB and three days. These are extrapolations from 17 lakes, and the catalogue is a shared free service: **do not start such a run without asking its operators**. The searches are already limited to three at a time.

## Your own selection

```
python -m luciu.catalog --country Kenya --min-km2 10
```

or in an experiment file, next to or instead of `[[lake]]` entries:

```toml
name = "kenya"
years = [2016, 2026]

[[select]]
countries = ["Kenya"]
min_km2 = 10
```

## The older parts

The summer maps: see the [README](../README.md). A cache made with other settings is refused; `--adopt` accepts one made before settings were recorded. The audits: `python experiments/trend-audit/run.py`, `python experiments/anomaly-thresholds/run.py`.

## The dataset

```
python -m luciu.dataset data/release
```

writes Parquet files, a manifest with checksums, and the dataset card. It uploads nothing.
