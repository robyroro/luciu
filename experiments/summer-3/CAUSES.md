# Why images stay in doubt in Portugal and Egypt

Looked up on 1 January 2027, after the [results](RESULTS.md) were known. No rule was changed and no lake measured anew. [causes.py](causes.py) reads up to 30 images at each of the 26 lakes in doubt by nature in Alentejo (7), the Nile delta (7) and, for comparison, Finland (12): 371 images after cloud. An image counts as refused here when over a tenth of the outline is in doubt.

**In Portugal and Egypt the doubt is right: the pixels are mostly water that looks dry. In Finland it is wrong: they are mostly shore.**

| | Portugal | Nile delta | Finland |
|---|---:|---:|---:|
| refused images with a Landsat area, and their lakes | 31, 7 | 19, 4 | 44, 12 |
| area against Landsat, doubt counted as dry | **−44.9%** | **−30.3%** | −0.3% |
| the same, doubt counted as water | −11.1% | −8.7% | **+26.5%** |
| accepted images at the same lakes | −10.2% | −8.8% | +2.7% |
| lakes where counting it as water is nearer | 7 of 7 | 4 of 4 | 0 of 12 |

Taking these images as they are would have made the Portuguese lakes look almost half empty. Refusing them was right. In Finland the refused images were as good as the others.

## What it is

- **Portugal: mostly sun glint.** The angle between the satellite and the mirror image of the sun goes down to 13°. At all seven lakes the water is brighter at 1.6 µm the smaller that angle is, and in pictures the whole surface turns grey at once. At 1368412 it is something else: nearly black water.
- **Nile delta: glint on fish ponds with dykes between them.** All seven lakes get brighter towards the mirror angle too. But the doubt follows the dykes, which are about as narrow as a pixel, so water and bank share it. A little glint is enough to tip it.
- **Finland: the shore of black lakes.** The sun is too low for glint (never under 36°). Two thirds of the doubtful pixels are seldom water in the other images of the same lake.

## What is not explained

The angle alone does not say which image will be refused. At the Portuguese lakes brightness follows it, the share in doubt does not. Two Egyptian lakes had the smallest angles and no refused image, probably because their water is also bright in green.

## How much it matters

Little so far. At these 26 lakes 5 of 286 summers have no certain area in method 3: one in Portugal, three in Egypt, one in Finland. About eight images per summer are left. Accepted images at small angles show no sign of missing water in Portugal. In Egypt they do fall short of Landsat, but only two lakes are behind that.

## What follows

- **Nothing stands in the way of measuring the EU with method 3.** The refusals in the south protect the areas.
- **Do not relax the rule for dark pixels by colour.** Nearly black doubt is water at one Portuguese lake and shore in Finland. Position could tell them apart: a rim along the shore, or the whole surface. That would be a new method, with its own rules and its own lakes.

## Limits

- Landsat uses the same index, passes at nearly the same hour and is coarser. It can have glint too, and at ponds with dykes it blurs them into water. The Egyptian figures are the weakest.
- These lakes were chosen because their images are refused. They say nothing about lakes in general.

Data: [causes.csv](causes.csv) (one line per image), [causes.json](causes.json).
