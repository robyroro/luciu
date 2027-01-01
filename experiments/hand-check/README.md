# The hand check

**Not carried out.** On 1 January 2027, after the draw and before anyone had labelled an image, it was decided not to do it. There is no result, good or bad. The text below is as it was written before.

Everything so far compares one satellite with another, and both use the same water index. If the index is wrong, both are wrong together. Here two people say what they see, and the index is measured against that.

**Written on 1 January 2027, before the 200 images were drawn.** The commit that adds this file holds no draw and no result.

## What is fixed

- **200 images, 40 for each of five difficult conditions**, each from another lake, drawn by [draw.py](draw.py) with a fixed seed from images of 2017 to 2025. Left out: Romania, the 17 pilot lakes and the 100 lakes of the blind check. If a condition runs out of lakes before 40, it keeps what was found.
- **Half of the lakes looked at** are spread over five belts of latitude and four sizes, the other half comes from 16 countries with salt lakes. Otherwise hardly any would be white.
- **At most six squares of 20 m in each image**, one pixel of the method: between two and four where the method saw open water, the rest where it saw none. If it saw only one of the two, all come from there.
- **The rule under test** is the labelling of one image in `s2-month-4`. An image counts as *usable* if the method itself would have used it: at most 5% hidden, at most 5% white, at most 10% in doubt.

| Condition | How an image gets in |
|---|---|
| salty | at least a quarter of the lake is white, in a month with a mean above 5 °C |
| glinting | water to ESA, equally bright in every band, high sun |
| turbid | water, with red reflectance of 0.08 or more |
| dry | less than half of the outline is water, to the index or to ESA |
| frozen | at least a quarter of the lake is white, in a month with a mean below 0 °C |

A lake that fits several goes to the first in this order that still has room.

## How it is labelled

- Two people, each alone. They do not see the result, the condition, the place or the date, and do not look for them.
- They see natural colours and near infrared. The short-wave infrared band, on which the index rests, is not shown.
- The question is what covers **more than half** of the square: open water, ground or plants, ice or snow, salt, or "cannot tell".
- What the method said is in a file that nobody opens before both are done. Its fingerprint is in `draw.json`.
- Squares on which they differ are looked at once more together, still without the key. If they cannot settle one, it is "cannot tell" and left out, but counted.

## What will be reported

1. How often the two agree before talking, with Cohen's kappa.
2. **Main figures:** commission (called water, is not) and omission (is water, was missed) over all usable images, as shares of area, every image counting the same, with a 95% interval from drawing images again.
3. The same for each condition, and for all images including those the method refuses.

## Expected

| | At most |
|---|---:|
| Commission, usable images | 5% |
| Omission, usable images | 10% |
| Omission, turbid, usable | 5% |
| Commission, salty, usable | 10% |

- The two people agree on at least 90% of the squares where both can tell.
- Omission is higher in the images the method refuses than in those it uses. If not, the test for doubt is useless.
- Frozen images are nearly always refused, so for usable ones there will probably be nothing to report.

An expectation fails if the measured value is beyond it, even if the interval still reaches it.

## What it will not show

- **Difficult images on purpose.** The errors say how the rule behaves when it is hard, not how it does on an average image.
- "Dry" images are chosen partly by the index itself, so lakes it wrongly calls dry are more frequent there than elsewhere.
- One image, not a month. The month takes the majority of up to three.
- People can be wrong too, above all at the edge of the water and under plants.

Before this was written, draw.py was tried on about 300 other lakes, to see how often each condition occurs. The definition of glint was tightened then, because shallow water with plants had passed for it. No comparison with the method was made.

## Doing it

```
python experiments/hand-check/draw.py --practice    # ten images of other lakes
python experiments/hand-check/draw.py               # the 200, once
```

The page lands in `data/release/hand-check`, needs no internet and opens with a double click on `index.html`. Send the whole folder to the second person. Each downloads a file with the answers at the end. Then:

```
python experiments/hand-check/results.py first.csv second.csv
python experiments/hand-check/results.py first.csv second.csv --settled settled.csv
```
