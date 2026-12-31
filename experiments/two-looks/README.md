# Method 5: undecided pixels count half

In method 4 a pixel is water if at least half of its clear looks say so. With two looks, one is enough. Two different mistakes then add up, and the month can come out [larger than either image](../dry-lakes/README.md#3-another-fault-found-on-the-way).

Method 5 (`s2-month-5`, `landsat-month-5`) reads the same images in the same way. Only a pixel that was water in **exactly half** of its clear looks is treated differently. The area is measured twice, once with those pixels as water and once as dry ground, and the month gets the mean. With three looks at every pixel nothing changes.

**It is not in use yet.** Method 4 stays the default, and no published number has changed.

## What to expect

`run.py` estimates the effect from areas already stored, without reading an image. This works for months whose two clear looks both show the whole lake. Other months are left as they are. The errors are differences between Sentinel-2 and Landsat, as a share of the lake's size.

| Months | Rule | Median | 9 in 10 below | Mean, with sign |
|---|---|---:|---:|---:|
| two looks from Landsat, three from Sentinel-2 (623) | method 4 | 1.4% | 7.7% | −1.7% |
| | method 5 | 1.4% | **6.1%** | **+0.5%** |
| two looks from Sentinel-2, three from Landsat (104) | method 4 | 1.8% | 9.5% | +0.9% |
| | method 5 | 1.8% | 9.5% | −1.4% |
| two looks from both (58) | method 4 | 2.7% | 11.4% | −0.5% |
| | method 5 | 2.7% | 11.9% | +0.1% |
| all months (2,592) | method 4 | 1.2% | 6.2% | −0.4% |
| | method 5 | 1.2% | 6.0% | 0.0% |

- **The gain is small.** Only the first group improves by more than chance: the limit that 9 in 10 months stay below falls by 1.65 points (95% interval 0.1 to 2.9, redrawing whole lakes).
- **For Sentinel-2, whose months are the ones published, no gain can be seen**, and the average error is not smaller either. There are only 104 such months.
- The typical month does not change.
- Counting undecided pixels as dry, the other simple choice, is worse than method 4 in the first two groups and overall.

The reason to change is therefore the rule itself, which leans towards water whenever the looks disagree, more than the accuracy to be won.

## What this does not show

- The rule was chosen on these lakes, after their results were known. That is not a test. A test needs new lakes, drawn and registered before measuring.
- It is an estimate from areas. Images with clouds over part of the lake, where some pixels have two looks and others three, are not in it.
- Method 5 can still give a month larger than its whole images, when the rest comes from a partly cloudy one.

## Using it

```toml
method = 5   # in the experiment file, above [rules]
```

Or `observe.run(..., method=5)`. Its months are stored apart from those of method 4, and the two are never averaged together.
