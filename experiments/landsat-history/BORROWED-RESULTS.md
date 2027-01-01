# Result: a little more can be judged, and most "unusual" months were not stable

Measured on 31 December 2026, after the [rules](BORROWED.md) had been committed. 324 lake-months were asked for and none failed to read. The computer received 0.6 GB; no image was kept. The verdicts on the map have not been changed.

| Expected | Found | |
|---|---:|---|
| at least 500 of 2,227 pilot months can be judged | **474 (21%)**, against 392 (18%) before | **failed** |
| at least 95% of the months judged before keep their verdict | 265 of 272 (97.4%) | met |
| Nuntași, September 2020: probably no verdict | no verdict | as expected |

## The second line sounds better than it is

Most months are ordinary and stay so. **Of the nine months called unusual in these lakes, only two still are.**

| Lake | Months no longer unusual | Why |
|---|---|---|
| Peñuelas, Chile | January, March, April and May 2025 (high) | still more water than in any earlier year, but the earlier years now differ so much that the p-value is 0.06 to 0.08 |
| Cajuru, Brazil | May and August 2023 (low) | May: a borrowed year was lower still. August: p-value 0.08 |
| Nuntași, Romania | August 2025 (low) | no borrowed August; the usual size moved slightly and the change is now 9.99%, just under the limit of 10% |

So a verdict that rests on six or seven years can turn when one or two are added. "Unusual" on the map means unusual **against the few years at hand**.

Five of the 82 newly judged months are unusual: Peñuelas low in November 2020 and 2021, before it was reported almost dry in March 2022; Naivasha high in October 2020 and 2021, during its known rise; Kangimi low in February 2024, for which no other source was looked up.

## Why so little was gained

Only 82 of the 324 months are good. In 106 the lake was too much hidden, 88 had one clear look instead of two, and 44 had no image, partly because Landsat 8 only began in spring 2013. One Landsat satellite passes every 16 days, so two clear looks in a month are rare.

Of the 82 months gained, 8 come from gaps filled with Landsat months of 2021–2025 that had been measured before.

**Nuntași** shows it well. September 2013 was cloudy; September 2014 (976 ha) and 2015 (941 ha) had one clear look each. They fit the 903 to 964 ha of 2016–2019 and make the 18 ha of September 2020 look no less extreme. But one look is not evidence under our rules, and the rules are not changed to get this verdict.

## What follows

- Landsat 8 alone does not solve the short memory. Before 2013 there were also only one or two Landsat satellites at a time, so the 45% named as a ceiling in [RESULTS.md](RESULTS.md) is far out of reach.
- Before any of this goes on the map, the wording there should say how many years a verdict rests on, and a rule with borrowed years needs its own version number.
- Landsat 5 and 7 were untested then. They have been [measured since](OLDER-RESULTS.md).

## Files

`results/` has the measured months, `borrowed.csv` every judged month with the old and the new verdict, `borrowed.json` the totals.
