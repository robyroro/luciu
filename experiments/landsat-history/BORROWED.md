# Landsat 8, 2013–2015, as earlier years for nine lakes

*Measured since: [BORROWED-RESULTS.md](BORROWED-RESULTS.md). The text below is as it was written before.*

The [comparison](RESULTS.md) allows nine pilot lakes to borrow Landsat 8 and 9 years. This measures the missing ones.

**Written on 31 December 2026, before any of these months was measured.** The commit that adds this file holds no result.

## Rules

- **Measured:** the nine lakes in [landsat-history.toml](landsat-history.toml), every month from 2013 to 2015, `landsat-month-4`, with the rules of the pilot. Landsat 8 sent its first images in spring 2013.
- **Judged:** every good Sentinel-2 month of these lakes from 2016 on, by `luciu-anomaly/2` as it stands: six earlier years, the same limits.
- **Earlier years:** for each year the Sentinel-2 month if it is good, otherwise the Landsat month if that is good. This also fills gaps from 2021 to 2025. The usual size comes from the same mixed series.
- A Landsat month is never itself judged, and no Sentinel-2 number is replaced.

## Expected

1. At least 500 of the 2,227 pilot months can be judged, against 392 now. The ceiling is 684.
2. Of the months of these lakes judged already, at least 95% keep their verdict.
3. **Lake Nuntași, September 2020: more likely no verdict than one.** It needs two good Septembers of three. From 2021 to 2025, mostly with two Landsat satellites, only two of five were good; before that there was one satellite.

Whatever comes out is reported. If a verdict on Nuntași does not come, the rule of six years is not lowered to get one.
