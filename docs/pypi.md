# luciu

How much open water did a lake have, summer by summer? Give an outline or a box, anywhere in the world, and get one number per year from free Sentinel-2 images. No account or key is needed.

```
pip install luciu
luciu lake.geojson
luciu --box 27.28 45.24 27.40 45.33 --csv areas.csv --shores shores.geojson
```

An outline measures one lake. A box counts all the water inside it, so neighbouring lakes are added in.

Example, the outline of Balta Albă in Romania (about half a minute on a fast connection):

```
shape 0: shrinking, -64.7% per decade (95% interval -100.0 to -32.0)
  2016  1,079.3 ha
  2017  1,097.6 ha
  ...
  2025  210.7 ha
  2026  694.9 ha
```

South of the equator, use `--months 1-3`. `--years 2018-2025` picks other years; a trend needs at least eight.

From Python:

```python
import geopandas as gpd
from luciu.anywhere import measure

summary, areas, shores = measure(gpd.read_file("lakes.geojson"))
```

## How it works

For each month, the three clearest images that show the whole lake are read at 20 m. A pixel is water when it reflects more green than short-wave infrared light (MNDWI above 0), or when it is nearly black and ESA's own classification calls it water. Clouds are left out. The area of a summer is everything that was water in at least half of the clear images, within 120 m of the outline. The trend is a Theil-Sen slope with a Mann-Kendall test, corrected for the number of lakes you pass in.

Checked against Landsat on Romanian lakes drawn at random and not used for tuning, the typical difference is 1.4% of the lake's area for lakes over 10 hectares (74 lakes, 809 lake-summers); one measurement in ten differs by more than 6.6%. Landsat uses the same water index, so this is a check by another satellite, not by another method. More in the [methodology](https://github.com/robyroro/luciu/blob/main/docs/methodology.md).

## What it cannot tell you

- Why the water changed. Drought, pumping, dams and deliberate draining can look the same.
- Depth or volume.
- Water hidden under reeds or floating plants, which counts as lost.
- Whether a year was dry because nothing was seen: a year without enough clear images is left empty, never counted as zero.
- Very small ponds: under about 5 hectares the 20 m pixels are too coarse.

The same code measured the lakes of Romania and the EU: see the [map](https://robyroro.github.io/luciu/) and the [source](https://github.com/robyroro/luciu).

Images: Copernicus Sentinel-2, through Microsoft Planetary Computer. Code: MIT.
