# Result of the blind check

Measured on 31 December 2026, after the lakes, rules and expectations had been [published](README.md). Nothing in them was changed. All 6,000 lake-months were asked of each satellite; no lake was replaced.

## Against what we expected

| Size when drawn | Lakes | Months | Median difference | 95% interval | 9 in 10 below | Expected | |
|---|---:|---:|---:|---:|---:|---|---|
| 10–50 ha | 23 | 455 | 1.8% | 0.8–4.2 | 13.2% | nothing | |
| 50–200 ha | 25 | 524 | 2.1% | 1.3–3.2 | 13.4% | median at most 10% | met |
| 200–1,000 ha | 24 | 627 | 1.98% | 1.5–2.9 | **19.4%** | median at most 2%, 9 in 10 below 10% | median barely met, **the rest failed** |
| 1,000–10,000 ha | 25 | 571 | 1.1% | 0.7–1.8 | 5.9% | median at most 2%, 9 in 10 below 10% | met |

All lakes together: median 1.7% (1.3–2.2), 9 in 10 below 12.2%, median bias 0.0%. The satellites passed 4 days apart in the median. The "typical lake" (the median of the lakes' own medians) differs by 2.2%, and by 4.3% among lakes of 10–50 ha.

| Belt | Lakes | Months | Median | 95% interval | 9 in 10 below | Good months, Sentinel-2 |
|---|---:|---:|---:|---:|---:|---:|
| south of 23.5° S | 20 | 603 | 1.4% | 0.8–3.0 | 33.4% | 79% |
| tropics | 18 | 455 | 1.9% | 1.4–3.1 | 11.4% | 63% |
| 23.5–40° N | 20 | 586 | 1.8% | 0.9–2.8 | 10.0% | 72% |
| 40–55° N | 20 | 314 | 1.6% | 0.9–2.6 | 9.4% | 51% |
| 55–72° N | 19 | 219 | 1.9% | 1.0–2.7 | 6.5% | 33% |

**Direction of change:** of 514 year-to-year changes of at least 5%, Landsat agrees on the direction of 455, or 89%. In the pilot it was 70 of 72.

## What could not be used

Only 2,177 of 6,000 months (36%) are good from both satellites.

| | Sentinel-2 | Landsat |
|---|---:|---:|
| good | 3,567 | 2,485 |
| more than 5% of the lake never seen | 748 | 1,223 |
| no image | 632 | 720 |
| snow, ice or salt | 489 | 503 |
| one clear look only | 319 | 837 |
| contradicting evidence | 244 | 229 |
| file could not be read, tried twice | 1 | 3 |

Three lakes (in Bolivia, Brazil and Norway) have no month that is good from both. Two more (in Australia and Brazil) hold no water in most good months, so their 67 months are counted in the tables above, but have a difference only in hectares, not as a share.

## Found afterwards, not part of the plan

The large differences come mostly from lakes that are nearly always dry. In eight lakes the usual size is under a tenth of the outline. Three of them, in Chile, Argentina and Cambodia, hold 62 of the 101 months above 10% in the class that failed: a few hectares are hundreds of percent of almost nothing. Without the eight, that class has a median of 1.8% and 9 in 10 below 8.1%, and the direction agrees in 395 of 425 changes (93%). This does not undo the failure. The class was drawn with these lakes in it, and the 10% limit was chosen after seeing the result.

The worst single month is in Argentina, February 2024: 101 ha from Sentinel-2 and 81 ha from Landsat, in a lake that is usually dry.

A [closer look](../dry-lakes/README.md) followed later the same day.

## What follows

- The pilot said that lakes under 200 ha are far less certain (7.6%). That came from four lakes and was too harsh: the median is about 2%, though one month in ten is still off by more than 13%.
- The pilot was too kind to the direction of change.
- A percentage of the usual size is a poor measure for lakes that are mostly dry. Use hectares there.
- These 100 lakes are now used up. A changed method needs a new draw.

Both satellites share the water index and the outlines, so this is agreement, not truth on the ground.

## Files

`results/landsat.json` has every figure, `results/landsat-pairs.csv` every pair, worst first. The full tables are in the two Parquet files. The interval calculation was made faster after the first run; the slow and the fast version gave identical files.
