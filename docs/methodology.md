# Methodology

Luciu measures how much open water a lake shows to a satellite. It has two methods, one per summer and one per month. Each has a version name that is written next to every number, and changing a method means giving it a new name, never editing old results.

| Name | Used for | Period | Status |
|---|---|---|---|
| `s2-summer-1` | the published maps of Romania and the EU | July–September, 2016–2026 | frozen baseline |
| `s2-month-4` | the world pilot | calendar months | current |
| `landsat-month-4` | checking the monthly method | calendar months | current |
| `landsat-7-month-4`, `landsat-5-month-4` | one test of older years | calendar months | not used for any published number |
| `s2-month-5`, `landsat-month-5` | nothing yet | calendar months | written, not checked on new lakes |
| `luciu-anomaly/2` | unusual months | calendar months | current |

Numbers 1 to 3 of the monthly method were tried during development and never published. What was wrong with them is told [below](#why-the-monthly-method-is-at-number-4).

## What the numbers mean

**They can show** that the open water inside a known outline covered more or fewer hectares in one period than in another, when it did, and how sure the measurement is.

**They cannot show**

- the cause. Drought, irrigation, pumping, a lowered dam, an emptied fishpond and a warmer climate can all look the same;
- volume or depth. A steep-sided lake can lose much of its water with little change in area;
- water under reeds, floating plants, ice or salt;
- lakes that are not in HydroLAKES: those under 10 ha and most of those made after about 2000;
- what is typical of the world's lakes. The pilot has 17 of them.

An empty cell means "not known". Zero means "seen, and there was no open water".

## Water in one image

A pixel is water when green reflectance exceeds short-wave infrared (MNDWI above 0), or when both are nearly black (green below 0.03, infrared below 0.05) and the provider's own classification calls it water. Clouds, cloud shadow with no sign of water, and missing pixels are unknown. Only water connected to the lake's known outline counts, up to 120 m beyond it (2 km for Lake Naivasha, which has outgrown its outline).

Sentinel-2 is read at 20 m; Landsat at 30 m. The Sentinel-2 offset that came with processing baseline 04.00 is removed.

## The summer method, `s2-summer-1`

The three clearest images of July, August and September each. A pixel belongs to the summer's water if it was water in at least half of its clear looks. A summer is left empty if more than 5% of the zone was never seen. Known weaknesses, kept because the published numbers depend on them:

- images are ranked by cloud over the whole scene, not over the lake;
- salt crust can count as water;
- very large lakes are read at 40 or 80 m, which can shift their edge by up to 20 m;
- a lake that held water in only two of the eleven summers before it dried is taken for a place without water and left out. At least four Romanian lakes of 19 to 33 ha are missing for this reason.

### Trend and verdict

Theil–Sen slope with a 95% interval, as a percentage of the lake's usual area (its 80th percentile) per decade; Mann–Kendall test; Benjamini–Hochberg correction within each country. "Shrinking" or "growing" needs q ≤ 0.10 and at least 5% per decade. "Stable" needs the whole interval inside ±10%.

The "2016–2018" and "2024–2026" means in the tables use the first and last three summers *that have an area*. In about 170 lakes clouds made these other years. The map now names the years actually used.

### How much the verdicts depend on our choices

`experiments/trend-audit` recomputes every verdict under other reasonable choices. Lakes called shrinking:

| Choice | Romania (912) | EU (9,040) |
|---|---:|---:|
| as published | 381 | 202 |
| exact Mann–Kendall distribution | 381 | 232 |
| corrected for years that resemble their neighbours | 210 | 105 |
| all countries in one correction | 381 | 167 |
| without 2016–2018 | 188 | 91 |
| without 2024–2026 | 184 | 145 |
| slope not limited to −100% | 381 | 202 |

No lake changes to the opposite verdict under any of them. But the count is not robust: with serial correlation of 0.3 between summers, the published test marks 10% of unchanging lakes instead of 5%, and with 0.6 it marks 21.5%. Eleven values are too few to measure that correlation lake by lake (the median estimate is −0.02 in Romania and −0.15 in the EU, against −0.19 expected from pure noise). Read "381" as "between about 90 and 380, depending on how strict one is".

The lowest figure comes from a [second method](../experiments/summer-2/RESULTS.md), `s2-summer-2`, measured for Romania only and not on the map. It takes the correlation between summers from Landsat years up to 2015 (median 0.37) and finds 89 clearly shrinking lakes. It also misses more real changes, so a lake it calls uncertain may still be shrinking. A [repaired version](../experiments/summer-3/RESULTS.md), `s2-summer-3`, finds 91.

## The monthly method, `s2-month-4`

Images are tried in order of scene cloud but judged by what is hidden **over the lake**, until three clear ones are found or six were tried. Then the same majority rule applies. Each month gets one status:

| Status | Area? | Meaning |
|---|---|---|
| `good` | yes | two clear looks or more |
| `single_look` | yes | one clear look; shown, never used as evidence |
| `insufficient_coverage` | no | more than 5% of the lake was never seen |
| `snow_ice_or_salt` | no | more than 5% was white |
| `conflicting_evidence` | no | glint, black water, or looks that contradict each other |
| `no_imagery` | no | no usable image exists |
| `read_failed` | no | the file is damaged or could not be read; tried again on the next run |

Months are calendar months everywhere. Hemispheres matter only when months are joined into seasons, and between the tropics no summer or winter is named.

### Two ways a full lake can look dry

- **Sun glint.** Water that mirrors the sun adds the same light to every band, and the index drops to zero. In South Sudan in March 2022 every band read about 0.10.
- **Black water.** In the same lake in November 2023 green read 0.013 and infrared 0.023: a faint sheen on almost black water.

A pixel the index calls dry is therefore *in doubt* if it is darker than dry ground ever is, or if the provider calls it water and its spectrum is flat (infrared minus green below 0.03). Dry lake beds are brighter in infrared by 0.04 to 0.09. A look with doubt on more than 10% of the outline is not used. A month whose clear looks contradict each other over more than 25% of the outline gets no area.

### A known fault: two looks

With only two clear looks a pixel is water if one of them says so, and the month can come out larger than either image. That happens by 5% or more in 10% of Sentinel-2 months with two looks and in 0.6% of those with three. [Measured here](../experiments/dry-lakes/README.md#3-another-fault-found-on-the-way).

Method 5 counts such pixels as half. On lakes already looked at the gain is small, and for Sentinel-2 none can be seen ([estimate](../experiments/two-looks/README.md)). It must pass on a new draw before it replaces method 4.

### Why the monthly method is at number 4

1. Had no check at first, then trusted the provider's "water" class against the index. That removed glint, but black water still gave 5.6 ha for a lake where Landsat saw 742. It also removed the real drying of Lake Nuntași in 2020, because ESA's classification calls many freshly dried beds water.
2. Added the darkness test, but over the rim of the lake too. Shaded slopes around a New Zealand reservoir passed for black water, and 25 good months were lost.
3. Looked only inside the outline. Stopped halfway, because the spectra had meanwhile shown the real difference between a mirror and a dry bed.
4. Uses the spectrum, as described above.

The 0.03 limit was chosen after looking at six of the 17 pilot lakes and at their Landsat values. It was then tested, unchanged, on [100 lakes nobody had looked at](../experiments/blind/RESULTS.md).

## Unusual months, `luciu-anomaly/2`

A month is compared only with the same calendar month of **earlier** years, at least six of them, all `good`. It is unusual if it lies outside everything seen in those years, differs from their median by at least 10% of the lake's usual size, and has a p-value of at most 0.05. The p-value comes from a robust z-score (median and MAD) calibrated by simulation, because the usual cut-off of 3.5 would mark 12% of ordinary months when only five years are available. `q_value` corrects for the lakes tested in the same month. Three unusual months in a row on the same side are called persistent.

The change must also cover 5% of the mapped outline. Version 1 lacked this, and in a lake that is nearly always dry it could call a few pixels an event. [Why 5%](../experiments/dry-lakes/README.md).

From `experiments/anomaly-thresholds`: about 4 to 8% of ordinary months are marked anyway. A halving is found 78 to 93% of the time in a lake that usually varies by 10%, but only 22 to 28% of the time in one that varies by 25%. **Most months cannot be judged at all**: in the pilot 1,835 of 2,227, because the archive starts in 2016 and white, cloudy or doubtful months do not count. Landsat months could stand in as earlier years, but only in [lakes where the two satellites agree](../experiments/landsat-history/RESULTS.md): 56 of the 86 that could be judged. Landsat 5 and 7 [hardly help](../experiments/landsat-history/OLDER-RESULTS.md): only three of nine lakes had enough common months to trust them. None of this is in use.

**A verdict can change when more years are known.** In nine pilot lakes, Landsat years from 2013 to 2015 were added as a test, and [seven of nine unusual months](../experiments/landsat-history/BORROWED-RESULTS.md) were no longer unusual. The map therefore says next to each verdict how many years it rests on; `earlier_years` in `anomalies.csv` is the same number.

## How well it agrees with other sources

### Summers against Landsat

150 Romanian lakes were drawn at random; 60 were used to tune the method and 89 to test it. Over 10 ha that leaves **74 lakes and 809 lake-summers: median difference 1.41%** (95% interval 1.14–1.75%), mean 2.9%, 9 in 10 below 6.6%, largest 56%, median bias +0.30%. All 56 clear trends point the same way. Earlier texts tied the 1.4% to all 89 lakes; 15 of those are under 10 ha and are not in that figure.

### Months against Landsat, 2021–2025

100 lakes were drawn, and the rules and expectations [published](../experiments/blind/README.md), before anything was measured. Differences are a share of the lake's usual size.

| Size | Lakes | Months | Median | 95% interval | 9 in 10 below |
|---|---:|---:|---:|---:|---:|
| all | 97 | 2,177 | 1.7% | 1.3–2.2 | 12.2% |
| 10–50 ha | 23 | 455 | 1.8% | 0.8–4.2 | 13.2% |
| 50–200 ha | 25 | 524 | 2.1% | 1.3–3.2 | 13.4% |
| 200–1,000 ha | 24 | 627 | 2.0% | 1.5–2.9 | 19.4% |
| 1,000–10,000 ha | 25 | 571 | 1.1% | 0.7–1.8 | 5.9% |

- **One expectation failed**: for 200–1,000 ha we had written that 9 months in 10 would differ by less than 10%. It is 19.4%, mostly because of lakes that are nearly always dry.
- Of 514 clear year-to-year changes, 455 (89%) have the same direction.
- Only 36% of the 6,000 months are good from both satellites. Difficult months drop out, so these errors are lower than those of an average month.
- Landsat uses the same index, outlines and rules. It is another satellite with another atmospheric correction and cloud mask, not a fully independent method.

More, with the worst cases: [results of the blind check](../experiments/blind/RESULTS.md). The earlier figures from the 17 pilot lakes (median 1.06%, 7.6% under 200 ha, 70 of 72 directions) are superseded, because the rules were adjusted on those lakes. They stay in `experiments/validation/landsat.json`.

### Against JRC Global Surface Water

In 2020, the last year of that data set, the median month lies between JRC's permanent and largest extent (±5%) for 17 of 17 lakes. That bracket is wide, so this is a weak test.

### Known events

| Lake | What was reported | What Luciu finds |
|---|---|---|
| Theewaterskloof, South Africa | [near empty in early 2018](https://earthobservatory.nasa.gov/images/92428/cape-towns-reservoirs-rebound), [full in October 2020](https://www.gov.za/news/media-statements/water-and-sanitation-western-cape-dam-levels-06-oct-2020) | 1,058 ha in March 2018, about 4,200 ha in October 2020 |
| Peñuelas, Chile | [almost dry in March 2022](https://www.copernicus.eu/en/node/11521) | 0.4 ha in March 2022 |
| Nuntași, Romania | [95% dry in August 2020, with water again by November](https://financialintelligence.ro/dupa-ce-secase-in-proportie-de-95-lacul-nuntasi-din-rezervatia-biosferei-delta-dunarii-are-din-nou-apa/) | 770 ha in July, 18 ha in September, 864 ha in November 2020; the summer value (414 ha) hides it |
| Naivasha, Kenya | [far larger than in 2010](https://science.nasa.gov/earth/earth-observatory/rising-waters-swamp-lake-naivasha/) | about 14,000 ha in 2016, about 16,300 ha in 2026 |

None of these is marked "unusual": each came too early in the archive for six earlier years. The high water at Peñuelas in early 2025 is marked, but with three more years of memory four of its five months would not be.

## Other limits worth knowing

- **Missing months are not random.** Cloud follows the rainy season, ice the winter, and white salt the dry season. A yearly mean is given only with nine months measured and two in every season.
- **Growth is a lower bound** where water reaches the edge of the search zone (`rim_water_fraction`). Among 31 growing EU lakes checked, that was so in 17.
- **Outlines are old**, and a country is the country of the lake's outlet. Reservoirs are only those HydroLAKES knew.
- A run and a second run on the same cache at the same time are not guarded against each other.
