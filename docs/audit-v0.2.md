# Audit of version 0.1.1 and plan for 0.2.0

Made in December 2026 on commit `ba79fdc`. All 24 tests passed, local `main` was the same as GitHub, and there were no uncommitted changes.

## What was already good

Clear small modules, free data without accounts, honest limits in the report, a tuning set kept apart from the test set, verdicts corrected for many tests, a light website without a build step. The Romanian table was recomputed from its cache: 912 lakes, the same verdicts, largest difference in area 0.0 ha.

## What was wrong or risky

| Found | Consequence | Now |
|---|---|---|
| The cache did not know with which settings it was made | areas from different rules could be mixed silently | refused, with a manifest |
| Files written in place, retries appended | half files, a summer counted twice | written whole, retries replace |
| Unseen pixels counted as dry in the explanation of changes | wrong "what replaced the water" | unknown stays unknown |
| 8-bit labels | wrong lakes above 255 per picture | widened |
| The catalogue changed its metadata in November 2026 | the program stops on new images | both forms are read |
| "89 lakes, 1.4%" | the figure is from 74 lakes over 10 ha | corrected |
| "2016–2018" means "first three valid summers" | other years in about 170 lakes | said in the docs and on the map |
| Mann–Kendall assumes that years are independent | too many false alarms if they are not | measured and published, verdicts kept |
| Clouds judged over the whole scene, salt counted as water, half-pixel shift in large lakes | errors in some lakes | documented for the summer method, solved in the monthly one |
| Years and areas written into the page | every new year needs new code | read from `web/data/index.json` |
| Tests only on Linux | the maintainer works on Windows | both |
| No lock against two runs on one cache | possible lost work | open |

## Plan and acceptance criteria

| Step | Accepted when | State |
|---|---|---|
| P0 correctness | each defect has a test that fails on the old code; published tables unchanged | done |
| P1 catalogue | any HydroLAKES lake selectable, stable ids, date line and invalid shapes tested | done |
| P1 monthly table | versioned; a missing month can never carry an area | done |
| P1 unusual months | false alarms and power measured for the chosen thresholds | done |
| P2 pilot | six continents, bounded, resumable; a repeat gives the same numbers | done, 17 lakes |
| P2 validation | errors with intervals, exclusions counted, bad results shown | done for Landsat, later repeated on [100 new lakes](../experiments/blind/RESULTS.md); no hand-labelled truth yet |
| P3 website | old areas unchanged; months, reasons and addresses work in both languages | done |
| P3 publication | dataset with checksums and licences, methods, citation | prepared, nothing uploaded |
| P4 worldwide | see the [roadmap](../ROADMAP.md) | not started |

## How the data should be distributed

Measured on the present files:

| Option | Size | Judgement |
|---|---:|---|
| 9,717 JSON files in git, as now | 136 MB, 0.30 of that compressed | fine for 10,000 lakes; every remeasurement adds as much to the history |
| the same in one Parquet file | 38.5 MB | good for download, not for a page that needs one lake |
| `EU.json` for the list and the dots | 2.65 MB, 1.9 MB compressed | the limit of what a phone should load at once |
| `world.json`, 17 lakes with 131 months | 0.17 MB | about 10 kB a lake, so 100 lakes is comfortable and 2,000 is not |

Decision: keep GitHub Pages and the present files. Tables go to a dataset repository as Parquet. When the monthly part grows past a few hundred lakes, the list and the series must be split, one file per lake; past about 10,000 lakes, outlines belong in map tiles (PMTiles) on the dataset host. No paid server at any step.
