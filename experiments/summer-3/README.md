# Repairing the second summer method

[Method 2](../summer-2/RESULTS.md) had two weaknesses in Romania: a lake that dried out could lose its verdict, and some lakes had most of their images refused. `s2-summer-3` repairs both. Methods 1 and 2, the published tables and the map stay as they are.

**The rules below were written on 1 January 2027, before any lake outside Romania was measured.** Romania was the workshop: everything there had been seen, so it proves nothing. The check is on 246 other lakes. The results came later and are in [RESULTS.md](RESULTS.md).

## What was really wrong

**It was not the colour of the water.** That was my reading in the results of method 2, and it was wrong. Near infrared shows it ([spectra.py](spectra.py), 28 lakes, 336 images): the pixels in doubt are about twice as bright there as in green, as plants are. In the pictures they are banks, dykes and water plants. ESA calls them water, the index calls them dry, and method 2 took that for sun glint. Two fish ponds near Bucharest lost 82% and 73% of their images this way. What was left were the images with most water, so their areas came out too large as well.

Three lakes are different. Geamăna is a tailings pond: what shows in most images is grey mud, and there the doubt is right. Lake 1360075 is a basin of white deposits, not a natural lake. Lacul Tău is truly black, and the index misses part of it.

**Dried lakes are lost in the published table too.** The usual size is the 80th percentile, in eleven summers the third fullest. A lake with water in only two of them has size zero and is taken for a place without water. Four Romanian outlines had 19 to 32 ha in 2016 and 2017 and nothing since. They are in no table.

## The rules

1. **Glint comes and goes, a bank stays.** Where method 2 refuses at least a fifth of the images it tries at a lake, in all summers together, near infrared is asked. Pixels brighter there than in green by more than 0.02 are plants or banks, not a mirror, and no longer count against the image. Nearly black pixels stay in doubt. At every other lake a refused image stays refused: there, such a spectrum was haze or a bloom, and in one case hid over three quarters of the water.
2. **A range instead of nothing.** When a summer still has no certain area, the images in doubt are used after all. Pixels that are white or in doubt in most of their looks count once as dry and once as water. This gives the smallest and the largest area. Cloud gives no range.
3. **A verdict must hold at both ends.** The trend is judged with all ranges at their smallest and again at their largest. If the two verdicts differ, the lake is uncertain.
4. **The size of a lake that vanished** is its second fullest summer, when the 80th percentile is under a tenth of that. One full summer is not enough. Such a lake is counted from 1 ha on, like all others.
5. **`dry_now`** says that the last three summers with an area were all under a tenth of the size. It is a description, not a test.

The trend test, its correlations and the limits for a verdict are those of method 2.

How the limits were chosen: 0.02 keeps the glint known from [other continents](glint.csv) in doubt, in almost every image of the lakes where it was first found. A fifth was chosen on Romanian lakes. A first version without rule 1's habit was tried on two Romanian tiles and dropped, because it took back bad images at ordinary lakes.

## The check

[draw.py](draw.py) draws 25 lakes of 0.1 to 10 km² from each of ten regions (21 where there are no more): soda lakes, salt lagoons, fish ponds, black lakes, reservoirs under a high sun, and ordinary lakes. Regions were chosen by place, lakes by lot, and none is dropped. Both methods use the same images. Landsat is measured separately.

## Expected

1. At lakes in doubt by nature, method 3 refuses at most half of the images method 2 refuses.
2. At least 99.5% of the summers with an area in method 2 keep one.
3. Areas given by both hardly change: half of them by at most 0.2% of the lake's size, 95% by at most 5%.
4. The median difference from Landsat, on lakes over 10 ha, is at most 0.15 points above that of method 2.
5. Where the methods differ by more than 1% of the size, method 3 is nearer to Landsat in at least 60% of the summers. In three Romanian tiles it was 23 of 32.
6. Of the summers that method 2 lost to doubt or white ground, at least half get an area or a range.
7. At least 80% of the ranges hold Landsat's area, give or take 10% of the size.
8. Of the lakes that are counted only because of rule 4, Landsat confirms the two fullest summers in at least 80%: at least half the area in both.

And in Romania, where nothing is blind:

9. 85 to 115 lakes are clearly shrinking, among all 1,087 outlines.
10. No published lake turns from shrinking to growing or back.

An expectation with fewer than ten cases is reported as undecided, neither met nor failed. The rules are not changed afterwards.

## What it will not show

- Landsat uses the same index and is coarser. At ponds of a few hectares it is a weak judge.
- A lake in doubt by nature may also have real glint. With near infrared alone some of it may slip through.
- Uncertain still does not mean well, as with method 2.

## Running it

```
python experiments/summer-3/draw.py
python experiments/summer-3/measure.py sentinel
python experiments/summer-3/measure.py landsat
python -m luciu.summer RO --method 3 --all
python experiments/summer-3/compare.py
```
