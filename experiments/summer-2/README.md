# A second summer method, for Romania

The published summers (`s2-summer-1`) have two known weaknesses. Images are ranked by cloud over the whole scene, not over the lake. And the trend test takes every summer as independent, although a dry lake tends to be dry again next year, so slow swings can pass for trends. `s2-summer-2` changes these two things, and as little else as possible.

**Written on 1 January 2027, before any Romanian summer was measured this way.** The commit that adds this file holds no result. Only the code was tried, on the seven lakes of Slovenia. The results came later and are in [RESULTS.md](RESULTS.md).

## What changes

| | `s2-summer-1` (published, stays) | `s2-summer-2` |
|---|---|---|
| Ranking of images | cloud over the scene, at most 70% | what the quality layer hides **over the lake**; scene at most 80%, lake less than half hidden |
| Images per month | the three clearest | the three clearest, up to six tried |
| Sun glint, black water | not checked | such an image is left out and replaced, with the limits of the monthly method |
| White ground: snow, ice, salt | can count as water | no evidence; more than 5% of the lake white leaves the summer empty |
| Pixel | water in at least half of its clear looks | the same |
| A summer counts | at most 5% never seen, two clear looks | the same |
| Trend test | Mann–Kendall | the same statistic, judged against series in which neighbouring summers are alike |
| 95% interval of the slope | Sen, independent summers | the same slopes, as wide as the new test demands |
| Verdict | q ≤ 0.10 and 5% per decade; "stable" inside ±10% | the same |

## The trend test

Eleven summers are too few to measure how alike neighbours are. So this comes from other years: the Landsat summers **up to 2015** of 150 Romanian lakes drawn at random, before the period that is judged. Each lake with at least 18 summers gives one correlation, after a straight line is taken out. "No trend" is then simulated with that whole list, for the summers each lake really has ([persistence.py](../../luciu/persistence.py), [calibrate.py](calibrate.py)).

The 150 correlations have a median of 0.37; a tenth are above 0.82. With them, on made-up series of eleven summers:

| | published test | correction in the audit | new test |
|---|---|---|---|
| **False alarms, should be 5%**: lakes as they are | 15.6% | 8.5% | 4.7% |
| false alarms if every lake had correlation 0 | 4.0% | 2.9% | 0.4% |
| false alarms if every lake had correlation 0.3 | 11.0% | 6.9% | 1.6% |
| false alarms if every lake had correlation 0.6 | 22.5% | 12.0% | 5.4% |
| false alarms if every lake had correlation 0.8 | 35.2% | 17.0% | 13.5% |
| real change found, 1 times the usual scatter | 26.1% | 15.5% | 8.9% |
| real change found, 2 times the usual scatter | 50.2% | 32.9% | 22.1% |
| real change found, 3 times the usual scatter | 76.0% | 51.5% | 42.3% |
| real change found, 4 times the usual scatter | 91.8% | 65.6% | 62.8% |

The new test is right **on average over the lakes**, not for each one: it is too strict for lakes whose summers are independent and still too easy on those with the longest memory. It also misses more real changes. Both are the price of eleven summers.

The older correction in the [audit](../trend-audit/run.py) guessed the correlation of each lake from its own eleven summers.

## What is fixed

- **The lakes:** the 912 of the published table. No lake is dropped because its result is bad.
- **The period:** July to September, 2016 to 2026.
- **The comparison:** [compare.py](compare.py). It measures how far the areas moved, how both methods differ from Landsat on the same lakes and summers, and what each of the two changes does to the verdicts by itself.
- **The published table, map and report stay as they are**, whatever comes out.

## Expected

The published areas, their verdicts and the audit were known when this was written, so these are not blind guesses. In particular, the audit's correction had left 210 of the 381 shrinking lakes.

1. At least 98% of the lake-summers that have a published area keep one.
2. The areas hardly move: half of them by at most 1% of the lake's usual size, 95% by at most 10%.
3. On the random lakes over 10 ha that were not used to tune the first method, the median difference from Landsat is at most 0.15 points above that of the published areas. These lakes were already used once, to report the first method.
4. With the new areas but the published test, at least 90% of the 381 shrinking lakes stay shrinking. So it is the test, not the images, that changes the verdicts.
5. With both changes, 80 to 200 lakes are shrinking.
6. No lake turns from shrinking to growing or back.

An expectation fails if the measured value is beyond it. Whatever comes out is reported.

## What it will not show

- "Uncertain" does not mean that a lake is well. It means that eleven summers cannot tell a trend from a slow swing. A lake that really shrinks can be missed, and the table above says how often.
- Lakes share their weather. A wet start of the period, as in 2016 to 2018 in the south-east, pushes many of them the same way, and no test on single lakes can take that out.
- The correlations come from Landsat, whose own errors make neighbours look less alike, and from years in which some reservoirs were built or drained, which makes them look more alike.
- Landsat uses the same water index, so agreement with it is not truth on the ground.

## Running it

```
python -m luciu.check_landsat data/cache/persistence_ids.txt data/cache/persistence_random.parquet --since 1985
python experiments/summer-2/calibrate.py
python -m luciu.summer RO
python experiments/summer-2/compare.py
```
