# Result: the older satellites agree where they can be compared, but too seldom to be used in most lakes

Measured on 1 January 2027, after the [rules](OLDER.md) had been committed. 3,888 lake-months were asked for and none failed to read; no image was kept. The verdicts on the map have not been changed.

**Four expectations of five failed.**

| Expected | Found | |
|---|---:|---|
| at least 6 of 9 lakes pass link A (Landsat 7 with newer satellites) | **3**; six not known | **failed** |
| at least 6 of 9 lakes pass link B (Landsat 5 with Landsat 7) | **1**; eight not known | **failed** |
| at least 650 of 2,227 pilot months can be judged | **571 (26%)**, against 474 with Landsat 8 and 392 published | **failed** |
| at least 95% of the months judged with Landsat 8 keep their verdict | 351 of 354 (99.2%) | met |
| Nuntași, September 2020: "unusually low" | no verdict | **failed** |

## Nothing disagrees; there is too little to compare

No lake was found to disagree. The lakes failed because fewer than 12 months were good from both satellites.

| Lake | A: common months | Verdict | B: common months | Verdict |
|---|---:|---|---:|---|
| Çamlıgöze | 20 | agrees | 5 | not known |
| Peñuelas | 17 | agrees | 20 | agrees |
| Theewaterskloof | 12 | agrees | 0 | not known |
| Nuntași | **11** | not known | 3 | not known |
| Kangimi | **11** | not known | 0 | not known |
| Cajuru | 10 | not known | 10 | not known |
| Blackshear | 8 | not known | 5 | not known |
| Ohakuri | 3 | not known | 0 | not known |
| Naivasha | 0 | not known | 0 | not known |

So Landsat 7 may supply years to Çamlıgöze, Peñuelas and Theewaterskloof, and Landsat 5 to Peñuelas alone. Of the Landsat 7 months, 12% are good (296 of 2,484); of Landsat 5, 13% (180 of 1,404). Landsat 7 was poor even before its mirror broke: 16% of months until May 2003, 11% after.

## Lake Nuntași missed by one month

It has 11 common months and the rule asks for 12. The rule stays. The roadmap's goal, a verdict for September 2020, is therefore **not reached**.

## What the longer memory changes

- **97 more months can be judged** than with Landsat 8, all in the three lakes above. Six of them are unusually low: four at Peñuelas (March and April 2017, December 2018, August 2021) and January 2017 and January 2018 at Theewaterskloof. The last lies in the [drought of early 2018](https://earthobservatory.nasa.gov/images/92428/cape-towns-reservoirs-rebound), which the map shows but could not judge.
- **Three verdicts turn to normal**, all at Peñuelas. In November 2021 the lake held 8.8 ha, less than in any of 15 earlier Novembers (109 to 792 ha), and is still not called unusual: the earlier years differ so much that the p-value is 0.16. In a lake that swings this widely the rule can hardly call anything unusual.
- **Of the nine months the map calls unusual in these lakes, one still is.**

## Looked at afterwards, not part of the plan

[older_afterwards.py](older_afterwards.py) was written when the result was known. It decides nothing.

- All lakes together, 92 of 92 common months of link A lie within the limit (median difference 0.04 of it), and 41 of 43 of link B (−0.12).
- **If 11 months had been enough for Nuntași**, September 2020 would be "unusually low": 18 ha against a usual 962 ha in eight earlier Septembers, none below 903 ha, p-value 0.0006. That is what one would get, not a verdict of this project.

## What follows

- The short memory cannot be solved with Landsat under these rules. 571 months is 26%, and the gain is in three lakes.
- Nothing goes on the map. Three of nine lakes do not justify a second kind of verdict there.
- A rule that pools lakes instead of asking each for 12 months looks promising, because nothing disagreed. It was thought of after seeing these numbers, so it needs other lakes and its own rules first.

## Files

`results/` has the measured months, `older-lakes.csv` both links lake by lake, `older.csv` every judged month with both verdicts, `older.json` the totals, `older-afterwards.json` the later look.
