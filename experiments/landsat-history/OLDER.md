# Landsat 5 and 7, 1999–2021, for the same nine lakes

*Measured since: [OLDER-RESULTS.md](OLDER-RESULTS.md). The text below is as it was written before.*

Landsat 8 alone [did not solve the short memory](BORROWED-RESULTS.md). Landsat 5 and 7 reach further back, but have never been compared with the newer satellites on images. This does both: first the comparison, then, only where it is passed, the verdicts.

**Written on 1 January 2027, before any of these months was measured.** The commit that adds this file holds no result.

## Two links, because Landsat 5 never met Sentinel-2

Landsat 5 stopped in 2011. Landsat 7 flew with both, so it stands between them.

| Link | Compared | Months |
|---|---|---|
| A | Landsat 7 with the newer satellites | 2013–2021: the Sentinel-2 month if good, otherwise the Landsat 8/9 month if good |
| B | Landsat 5 with Landsat 7 | 1999–2011 |

Since May 2003 a broken mirror leaves stripes without data in every Landsat 7 image, about a fifth of it. They count as never seen, like clouds. Nothing is interpolated.

## Rules

- **Measured:** the nine lakes of [landsat-history.toml](landsat-history.toml), every month, Landsat 7 from 1999 to 2021 and Landsat 5 from 1999 to 2011, with the rules of the pilot and the same water index. The methods are called `landsat-7-month-4` and `landsat-5-month-4`. 3,888 lake-months, at most 9 GB to read, not kept.
- **Agreement** is judged lake by lake, as in the [first comparison](README.md#1-lake-by-lake): at least 12 common good months in at least 3 years, the median difference at most a quarter of the limit, 9 in 10 months within the limit. "Not known" counts as no. The usual size is the 80th percentile of the good months of the satellite compared with.
- **Landsat 7** may supply years to a lake that passes link A. **Landsat 5** may do so only if the lake passes A and B.
- **Earlier years:** for each year the first good month in the order Sentinel-2, Landsat 8/9, Landsat 7, Landsat 5. Nothing before 1999, because Landsat 5 cannot be checked there.
- **Judged:** every good Sentinel-2 month of these lakes, by `luciu-anomaly/2` as it stands. No older month is itself judged, and no Sentinel-2 number is replaced.

## Expected

1. At least 6 of the 9 lakes pass link A.
2. At least 6 of the 9 lakes pass link B.
3. At least 650 of the 2,227 pilot months can be judged, against 392 published and 474 with Landsat 8.
4. Of the months judged with Landsat 8 years, at least 95% keep their verdict.
5. Lake Nuntași, September 2020, gets a verdict, and it is "unusually low". It needs two more good Septembers from 1999 to 2015.

Whatever comes out is reported, and neither the six years nor the limits are changed to get a verdict. Verdicts on the map do not change with this test.

## What it will not show

All satellites use the same index and outlines, so this is agreement, not truth on the ground. Nine lakes that already agreed with Landsat 8 are not a sample of all lakes. And a longer memory also means comparing with a lake as it was twenty years ago.

## Running it

```
python -m luciu.observe experiments/landsat-history/landsat-history.toml --sensor landsat-7 --years 1999-2021
python -m luciu.observe experiments/landsat-history/landsat-history.toml --sensor landsat-5 --years 1999-2011
python experiments/landsat-history/older.py
```
