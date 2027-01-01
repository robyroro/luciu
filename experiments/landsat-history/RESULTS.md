# Result: only lake by lake, and only Landsat 8 and 9 so far

Calculated on 31 December 2026 from tables already measured, after the [rules](README.md) had been committed. No image was read. No published number has changed.

**One expectation of three failed.** Too many lakes disagree to use Landsat years everywhere. In the lakes that agree, the verdicts hardly depend on which satellite supplied the earlier years.

## 1. Lake by lake: failed

Of 117 lakes, 114 have a common month and 86 have enough of them to judge.

| Verdict | Lakes | Of those judged |
|---|---:|---:|
| agrees | 56 | **65%** (95% interval 55–74), expected at least 80% |
| constant difference | 8 | 9% |
| disagrees | 22 | 26% |
| not known | 28 | |

| Size when drawn (blind check only) | agrees | constant | disagrees | not known |
|---|---:|---:|---:|---:|
| 10–50 ha | 7 | 2 | 7 | 7 |
| 50–200 ha | 9 | 3 | 5 | 8 |
| 200–1,000 ha | 16 | 1 | 3 | 4 |
| 1,000–10,000 ha | 15 | 1 | 3 | 6 |

Of the 30 lakes that differ, 21 usually hold less than 200 ha. But three Spanish reservoirs of about 550 to 825 ha are among them, with Sentinel-2 seeing less than Landsat. The reason was not looked into.

Of the pilot lakes, nine agree: Cajuru, Peñuelas, Naivasha, Theewaterskloof, Nuntași, Çamlıgöze, Kangimi, Ohakuri and Blackshear.

## 2. The verdicts: met

| | Months | Same verdict | Reversed | Unusual with Sentinel-2 years | with Landsat years | Extra |
|---|---:|---:|---:|---:|---:|---:|
| all lakes | 650 | 98.9% | 0 | 24 | 29 | 0.8 points |
| lakes that agree | 555 | 99.5% | 0 | 24 | 25 | 0.2 points |
| other lakes | 95 | 95.8% | 0 | 0 | 4 | 4.2 points |

Most months are ordinary, so a high share of equal verdicts comes easily. The harder figure is that 23 of the 24 unusual months were found with either satellite; all the unusual months together come from only 12 lakes. In the other lakes, all four unusual months came from the change of satellite.

## 3. Does it last: met

Lakes that agreed in 2021–2023 stayed within the limit in 98.9% of their 738 common months of 2024–2025 (expected: at least 90%). In those that disagreed it was 81.7%.

## 4. The older satellites: no alarm, no clearance

From 2008–2011 to 2013–2016 the typical lake in the stored summers became 3.6% smaller. Between groups of years before 2013 the same figure runs from −5.5% to +1.5%, so the change to Landsat 8 does not stand out. A difference of a few percent could still hide in it. (The first version of `run.py` called the earlier group "Landsat 5 only"; 1999 to 2002 also contain Landsat 7. Only the name was corrected.)

## What follows

- **Lakes that agree may borrow Landsat 8 and 9 years.** The others may not, and neither may lakes with too few common months.
- **No year before 2013** until Landsat 5 and 7 have been compared with Landsat 8 on images. ([Done since](OLDER-RESULTS.md): three of nine lakes passed for Landsat 7, one for Landsat 5.)

## Found afterwards, not part of the plan

- Landsat 8 worked alone before 2021. In the lakes that agree, months seen by it alone (290) are within the limit in 98.3% of cases, like the rest.
- **How much it would help.** Now 392 of 2,227 pilot months can be judged (18%). The Landsat months already measured (2021–2025) would add 8. Landsat 8 from 2013 to 2015 would bring the total to at most 684 (31%), and everything from 1985 to at most 995 (45%). "At most" means that every borrowed month turns out good, which will not happen.
- **Lake Nuntași, September 2020** has four earlier Septembers from Sentinel-2 and needs six. Two good Septembers from 2013–2015 would be enough, without the older satellites.

The missing months have been measured since: [what they brought](BORROWED-RESULTS.md).

## What this does not show

Both satellites use the same water index and outlines, so this is agreement, not truth on the ground. The limits of a quarter and of 9 in 10 are choices. Months were judged against four years here, not six. A lake that agrees today could stop doing so if it changes its nature, for example if reeds cover it.

## Files

`results.json` has every figure, `lakes.csv` every lake. To repeat, from the project folder: `python -m pip install -e .`, then `python experiments/landsat-history/run.py`. The part about older satellites needs a local cache and is skipped without it.
