# The blind check

*Measured since: [RESULTS.md](RESULTS.md). The text below is as it was published before.*

The accuracy of the monthly method was measured on 17 lakes, and its rules were changed after some of those comparisons. Such figures tend to be too good. This check uses 100 lakes that nobody had looked at.

**Written on 31 December 2026, before any image of these lakes was read.** The date of the commit that adds this file is the proof. No result exists yet.

## What is fixed

- **The lakes:** [blind.toml](blind.toml), drawn by [draw.py](draw.py) with a fixed seed. Five lakes for each of five belts of latitude and four sizes, from 10 to 10,000 ha, each of the five from another country. The pilot lakes and Romania are left out, because the rules were tuned there.
- **The methods:** `s2-month-4` and `landsat-month-4` with the rules in the file. The comparison stops if the numbers come from any other method.
- **The period:** every month from 2021 to 2025.
- **The comparison:** [landsat.py](../validation/landsat.py), months that are `good` from both satellites, as a share of the lake's usual size (80th percentile of its good months).

## What will be reported

1. **Main figure:** the median absolute difference for each of the four sizes, with a 95% interval from drawing whole lakes again.
2. The same for each belt, the 90th percentile, the bias, and the direction of year-to-year changes.
3. How many of the 6,000 possible months could not be used, and why, for each satellite.
4. Lakes with no usable month at all, and the worst cases by name.

## What we expect

| Size | Median difference | 9 in 10 below |
|---|---:|---:|
| 200 ha and more (two classes) | at most 2% | 10% |
| 50–200 ha | at most 10% | no expectation |
| 10–50 ha | no expectation; the pilot had too few | |

An expectation fails if the measured value is above it, even if the interval still reaches it.

## Rules for ourselves

- No lake is replaced or dropped because its result is bad. A lake that is hardly ever visible stays in the count of missing months.
- **Whatever comes out replaces the pilot's figures** in the README, on PyPI and in the methodology.
- If the method is changed afterwards, these lakes are used up: the new version needs a new draw.
- Anything looked at beyond this list is reported as found afterwards.

## What it will not show

Landsat uses the same water index and the same outlines, so this is agreement between two satellites, not truth on the ground. Each class weighs the same here, while on Earth small northern lakes are by far the most numerous, so no single number for "the world's lakes" follows from it.

## Running it

About 41 GB of images for Sentinel-2 and 14 GB for Landsat pass through the network and are not kept; about 14 MB stay on disk. It can be done one year at a time (about 11 GB), and a stopped run continues:

```
python -m luciu.observe experiments/blind/blind.toml --years 2025
python -m luciu.observe experiments/blind/blind.toml --years 2025 --sensor landsat-8-9
```

After the last year, run both commands once more without `--years` to gather the full tables, then:

```
python experiments/validation/landsat.py experiments/blind
```

The figures are to be looked at only after all five years are in.
