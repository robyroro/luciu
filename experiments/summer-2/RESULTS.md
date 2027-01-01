# The second summer method in Romania: results

Measured on 1 January 2027, after the [rules and expectations](README.md) were committed. 912 lakes, 10,032 lake-summers, 24,109 image reads in 39 tiles, none failed.

**The images hardly matter, the trend test matters a lot.** With clouds judged over each lake the areas stay nearly the same, and they are not closer to Landsat. With neighbouring summers counted as alike, 89 lakes are clearly shrinking instead of 381.

## The six expectations, all met

| | Expected | Measured |
|---|---|---|
| 1. Published summers that keep an area | at least 98% | 99.85% |
| 2. Difference from the published areas, % of usual size | median ≤ 1, 95% ≤ 10 | 0.18 and 5.16 |
| 3. Median difference from Landsat, 74 lakes | at most 0.15 points above 1.41% | 1.46% |
| 4. Shrinking lakes that stay so with new areas and the old test | at least 90% | 95.8% |
| 5. Shrinking lakes with both changes | 80 to 200 | **89** |
| 6. Lakes that turn to the opposite | none | none |

They were not blind: the published areas and the audit were known. Number 5 was met near its lower end.

## Verdicts

| | shrinking | growing | stable | uncertain | none |
|---|---:|---:|---:|---:|---:|
| published areas, published test | 381 | 45 | 183 | 303 | 0 |
| new areas, published test | 381 | 47 | 187 | 294 | 3 |
| published areas, new test | 85 | 8 | 119 | 700 | 0 |
| **new areas, new test** | **89** | **7** | **116** | **697** | **3** |

Of the 381 published shrinking lakes, 89 stay, 290 become uncertain and 2 have no verdict. 68 stable lakes also become uncertain, because the interval is wider.

**This does not say that 290 lakes are well.** The test misses more than half of the changes that are three times the usual scatter ([table](README.md#the-trend-test)). It says that for those lakes eleven summers cannot tell a trend from a slow swing.

## What did not get better

- **Agreement with Landsat.** The median difference is 1.46% instead of 1.41%; the change lies between −0.05 and +0.15 points (95%), so neither method is shown to be better.
- **Most lakes get no answer.** 697 of 912 are uncertain, against 303.

## Found afterwards

None of this was announced ([afterwards.py](afterwards.py)).

- **The lakes as a group do lean downwards.** 27.7% of them fall with p ≤ 0.05 and 2.0% rise, where chance alone would give about 2.5% each way. So there are probably more shrinking lakes than the 89 that can be named. But lakes share their weather, so this is no proof, and it gives no number.
- **Where the methods differ by more than 5%**, in 128 lake-summers that Landsat also saw, the new one is nearer to Landsat in 67. That is a draw.
- **A lake that dried out lost its verdict.** Lake 1360075 went from 29.6 ha in 2016 to nothing since 2021. Three early summers are now empty because its bed was partly white, so its usual size came out below 1 ha and the rule dropped it. The published verdict, shrinking, is the better one here. The rule was not changed afterwards.
- **Waters of unusual colour are refused too often.** *(Corrected later the same day: it is not the colour. Banks and water plants were taken for sun glint, and the areas of such lakes came out too large. See [method 3](../summer-3/RESULTS.md).)* At lake 1360675, 143 images were left out as doubtful, and two summers have no image left. The tailings pond at Geamăna lost 73 images and four summers.
- 241 lake-summers differ by more than 10% of the usual size, most of them in lakes under 50 ha.

## What follows

The published tables, the map and the report are unchanged. The published count of 381 should be read together with this one: **between 89 and 381 lakes, depending on how much one believes that summers resemble their neighbours.** The evidence from the Landsat years up to 2015 is that they do, with a median correlation of 0.37.

Data: [RO.csv](RO.csv) (one line per lake, both verdicts), [summers.csv](summers.csv) (one line per lake and summer), [results.json](results.json), [afterwards.json](afterwards.json).
