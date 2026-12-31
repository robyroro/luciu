# May Landsat supply the earlier years?

*Calculated since: [RESULTS.md](RESULTS.md). The text below is as it was written before.*

A month is called unusual only if the same calendar month was measured in at least six earlier years. Sentinel-2 starts in 2016, so in the pilot only 18% of months can be judged. Landsat goes back to 1985. Before its months are used as earlier years for a Sentinel-2 month, the two must agree **lake by lake**: a constant difference between the satellites would look like a change of the lake.

`run.py` tests this on tables already measured. It reads no image.

**The rules below were written on 31 December 2026, before `run.py` was used on real numbers.** The commit that adds them holds no result. They are not blind: the overall difference between the satellites (median 1.7%) and the worst cases of these lakes had been published before.

## Material

- 100 lakes of the [blind check](../blind/README.md) and 17 of the [pilot](../pilot/pilot.toml), every month from 2021 to 2025, `s2-month-4` and `landsat-month-4`. Only months that are `good` from both.
- For the older satellites, which these tables do not contain: the summers from 1985 of 275 lakes, stored earlier (`data/cache/history_*.parquet`, not in the repository).

## The yardstick

`luciu-anomaly/2` never calls a month unusual for a change below **the limit**: 10% of the lake's usual size or 5% of its outline, whichever is larger. A difference between the satellites matters if it is not small against that limit, so everything here is measured in limits.

## 1. Lake by lake

At least 12 common months in at least 3 years; with fewer, the lake is "not known". Otherwise:

| Verdict | Median difference | 9 in 10 months |
|---|---|---|
| agrees | at most a quarter of the limit | within the limit |
| constant difference | more than a quarter | within the limit once the median is taken off |
| disagrees | | everything else |

**Expected:** at least 80% of the lakes that can be judged agree.

## 2. Would the verdicts change?

Each good Sentinel-2 month is judged twice against the same calendar month of the other four years: once with their Sentinel-2 areas, once with their Landsat areas. Only the satellite of the earlier years differs. The rule normally asks for six years; five years of data allow four, and the p-value allows for that. "Other years" includes later ones, which does no harm here.

**Expected:** at least 95% of the verdicts are the same, none is reversed from low to high, and Landsat years give at most 2 points more unusual months than Sentinel-2 years.

## 3. Does the verdict on a lake last?

Lakes are sorted by the rules above with 2021–2023 only (at least 8 common months in at least 2 years), then looked at in 2024–2025. **Expected:** in lakes that agreed, at least 90% of the later months are within the limit.

## 4. The older satellites

The tables contain Landsat 8 and 9. The years before 2013 come from Landsat 5 and 7, of which the first never flew together with Sentinel-2 and the second is not in our tables. Only an indirect look is possible: does the area of many lakes jump between 2008–2011 (Landsat 5) and 2013–2016 (Landsat 8), more than between other groups of years measured by one satellite family? Weather moves many lakes at once, so this can raise an alarm but **cannot clear the older satellites**.

## What follows from the result

- A lake may borrow Landsat years only if it agrees. "Not known" counts as no.
- If expectation 2 or 3 fails among the lakes that agree, no lake borrows.
- Even if all is met, it holds for Landsat 8 and 9. Landsat 5 and 7 need their own test on images before any year before 2013 is used.
