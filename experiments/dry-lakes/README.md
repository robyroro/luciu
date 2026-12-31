# Lakes that are nearly always dry

The [blind check](../blind/RESULTS.md) failed one expectation, mostly because of such lakes. `run.py` looks for the reason in the tables already measured, 114 lakes in all. No image was read. It is an explanation found afterwards on the same lakes, not a new test.

## 1. The percentage was the problem, not the area

In nine lakes the usual size is under a tenth of the outline. Dividing by almost nothing makes any difference look huge.

| 9 in 10 months differ by less than | of the usual size | of the mapped outline |
|---|---:|---:|
| 9 lakes nearly always dry | 102% | 3.9% |
| 105 other lakes | 8.4% | 7.4% |

Against the outline the dry lakes are not worse than the others. That is partly easy: in many of these months both satellites see no water at all.

## 2. Small changes there mean nothing

Direction of the change from one year to the next, for changes of at least 10% of the usual size:

| and at least this much of the outline | Dry lakes: changes | Same direction | Other lakes: changes | Same direction |
|---|---:|---:|---:|---:|
| no limit | 83 | 72% | 346 | 97% |
| 2% | 49 | 86% | 341 | 97% |
| **5%** | 32 | **91%** | 325 | 97% |
| 10% | 14 | 93% | 302 | 98% |

`luciu-anomaly/2` therefore calls a month unusual only if the change also covers 5% of the outline. At 5% most of the gain is there and the other lakes hardly notice. The dry changes come from only five lakes, so the limit is a sensible choice, not a proven one.

Of the 2,227 published lake-months one verdict changes: the South Australian lake in July 2025, 5.8 ha where 0.4 is normal, in an outline of 407 ha. It is no longer called unusual. The water may well have been there; it is too little to say so. A lake that was always dry and fills up can now be judged, which was impossible before.

## 3. Another fault, found on the way

A month can come out **larger than every image that shows the whole lake**. A pixel counts as water if at least half of its clear looks say so, and with two looks one is half. Two different mistakes then add up instead of cancelling.

| Clear looks in the month | Sentinel-2: months 5% too large | Landsat |
|---|---:|---:|
| two | 10.3% | 6.0% |
| three | 0.6% | 0.4% |

In these months the satellites differ by 6.3% of the lake's size in the median, against 1.1% in the others. This is **not corrected** in the published numbers. A [method 5](../two-looks/README.md) is written, but it needs new measurements and a new draw. Until then, compare `open_water_area_ha` with `largest_look_ha`: if it is clearly larger, trust it less.
