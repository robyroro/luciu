# The repaired summer method: results

Measured on 1 January 2027, after the [rules and expectations](README.md) were committed. 246 lakes outside Romania and all 1,087 Romanian outlines; no tile failed.

**The repair works, with limits.** Outside Romania it loses no summer and is no worse against Landsat. Lakes that dried out are counted now, but eleven summers are too few to call them shrinking, so they are marked as dry instead. In Romania 91 lakes are clearly shrinking, where method 2 had 89.

Eight of ten expectations were met, one failed, one could not be decided.

| | Expected | Measured | |
|---|---|---|---|
| 1. Images refused at lakes in doubt by nature | at most half of method 2 | 955 of 1,636 (58%) | **failed** |
| 2. Summers that keep their area | at least 99.5% | 100% | met |
| 3. Change where both give an area | median ≤ 0.2%, 95% ≤ 5% | 0.0% and 1.68% | met |
| 4. Median difference from Landsat, 182 lakes | at most 0.15 points above 3.25% | 3.21% | met |
| 5. Nearer to Landsat where the methods differ | at least 60% | 62.6% of 123 summers | met |
| 6. Lost summers that get an area or a range | at least half | 63% of 54 | met |
| 7. Ranges that hold Landsat's area | at least 80% | 92.9% of 28 | met |
| 8. Dried lakes confirmed by Landsat | at least 80% | no such lake was drawn | undecided |
| 9. Shrinking lakes in Romania | 85 to 115 | 91 | met |
| 10. Romanian lakes that turn to the opposite | none | none | met |

## Two of these are weaker than they look

- **Number 5 is not certain.** The 123 summers belong to only 30 lakes. Drawing lakes again gives 49% to 75% (95%), so chance is not excluded. What is clearer is the bias: where the methods differ, method 2 sees 8.0% of the lake's size more water than Landsat, method 3 4.2%.
- **Number 7 is partly easy.** Half of the ranges are wider than a quarter of the largest area, and nine of 28 wider than half. A wide range is honest, but says little. 17 of the 28 come from salt lakes in Turkey.

## Why the first one failed

The repair does what it should at banks and plants: refusals fell from 126 to 3 near Odesa, from 111 to none in Anatolia, from 28 to 3 in Masuria. It hardly helps in Finland (478 to 355) and Portugal (330 to 315), and only by half in the Nile delta (485 to 253). In Finland nearly black water is likely, which the rule leaves in doubt on purpose. In Portugal and Egypt I do not know whether it is glint or something else. *(Found later: mostly glint in Portugal, glint on ponds with dykes in Egypt, and in Finland the shore, not the water. See [CAUSES.md](CAUSES.md).)* Few summers are lost over it, because enough images remain.

## Romania

| | shrinking | growing | stable | uncertain | counted |
|---|---:|---:|---:|---:|---:|
| published | 381 | 45 | 183 | 303 | 912 |
| method 2 | 89 | 7 | 116 | 697 | 909 |
| **method 3** | **91** | **7** | **117** | **709** | **924** |

- All 91 are also shrinking in the published table. The other 290 published ones are uncertain, which does not mean that they are well.
- Two lakes are shrinking only now. One is 1360675, a fish pond that had lost 82% of its images.
- Refused images fell from 4,382 to 3,329 in the 912 published lakes. In 31 lakes some summer changed by more than 1%, typically to 4.5% less water.
- **Twelve outlines are counted that are in no published table.** Four of them, 1352128, 1352134, 1352364 and 1352381, had 19 to 33 ha in 2016 and 2017 and none later. Landsat saw the same water in every one of those summers it could judge, and none since 2022. These lakes were known before, so this is no test. Others filled up only lately, or held water now and then.
- **All twelve are uncertain.** With water in two summers of eleven, no honest trend test can decide. `dry_now` says what is known: it marks 84 lakes as almost without water in their last three summers, among them those four.
- Lake 1360075, the basin that had lost its verdict, has one again: uncertain, no longer none. Geamăna stays uncertain.

## What went wrong on the way

- The comparison at first read only 217 of the 246 lakes and 1,014 of the 1,087 outlines: on Windows the file filter left out every tile whose name ends in S. I saw those partial numbers before the full ones. The same expectations were met and failed. The program now stops if a lake is missing.
- Five Spanish lakes had stopped at two Landsat files that do not open. They were measured again without those files.

## What follows

Method 3 replaces method 2 as the one to build on. The published tables, the map and the report are unchanged. Left open: the European lakes, which have not been measured this way. What keeps images in doubt in Portugal and Egypt was found later, see [CAUSES.md](CAUSES.md).

Data: [RO.csv](RO.csv) (one line per outline), [results.json](results.json), [afterwards.json](afterwards.json) (looked at later, not announced), [lakes.csv](lakes.csv).
