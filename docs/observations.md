# The observation table

One row per water body, period and satellite. The same columns serve months, seasons, years and the published summers (`luciu.observations.from_summers`). Layout version: `luciu-observation/1`, stored in the Parquet metadata.

| Column | Meaning |
|---|---|
| `waterbody_id` | `hydrolakes:<number>`, or `outline:<hash>` for your own outline; the same outline always gets the same one |
| `observation_period`, `period_type` | `2020-09` and `month`; `2020-DJF` and `season` (December counts towards the next year); `2020` and `year` |
| `period_start`, `period_end` | first and last day |
| `open_water_area_ha` | open water in hectares. **Empty = not known, 0 = seen and dry** |
| `smallest_look_ha`, `largest_look_ha` | range of the single images that show the whole lake. If the area is clearly larger than `largest_look_ha`, [trust it less](../experiments/dry-lakes/README.md#3-another-fault-found-on-the-way) |
| `quality_status` | `good`, `single_look`, `insufficient_coverage`, `snow_ice_or_salt`, `conflicting_evidence`, `no_imagery`, `read_failed`, `insufficient_months`; explained in [methodology](methodology.md#the-monthly-method-s2-month-4) |
| `data_coverage`, `unknown_pixel_fraction` | share of the zone that was seen, or never seen. For seasons and years, `data_coverage` is the share of months used |
| `bright_fraction` | share of the outline that was white |
| `rim_water_fraction` | share of the outer edge of the search zone that was wet; above 0.05 the lake may be larger than the number |
| `median_clear_looks` | typical number of clear looks per pixel |
| `valid_observation_count` | images that show nearly the whole lake |
| `candidate_count` | images that existed and could show the lake |
| `doubtful_looks` | images left out for glint or black water |
| `conflict_fraction` | largest share of doubt among the images used |
| `look_disagreement_fraction` | share of the outline that was water in one image and dry in another |
| `sensor`, `spatial_resolution_m` | `sentinel-2` (20 m) or `landsat-8-9` (30 m). `landsat-7` and `landsat-5` exist only for [one test](../experiments/landsat-history/OLDER-RESULTS.md) |
| `scene_ids`, `observation_dates` | the images used; in CSV separated by spaces |
| `method_version` | see [methodology](methodology.md) |
| `outline_source` | where the outline came from |
| `settings` | fingerprint of the method, the rules and the outlines. Rows with different fingerprints must not be compared |
| `processing_timestamp` | when it was computed (UTC) |

`luciu.observations.check` refuses a table in which a period without evidence has an area, an accepted one has none, or a row appears twice.

## Unusual months

`anomalies.csv`, layout `luciu-anomaly/2`: `status` (`normal`, `unusually_low`, `unusually_high`, `insufficient_evidence`), `persistent`, `months_in_a_row`, `difference_pct` (from the median of earlier years, as a share of `usual_ha`), `normal_ha`, `earlier_low_ha`, `earlier_high_ha`, `earlier_years`, `usual_ha`, `outline_ha` (mapped size; the change must cover 5% of it), `z`, `rank`, `p_value`, `q_value`, `anomaly_version`.

## Files behind the map

`web/data/index.json` (`luciu-site/1`) lists the areas, their years and files; the page has no year or area of its own. `web/data/world.json` (`luciu-monthly/1`) holds one string per lake with a letter for each month: `q` for quality (`g` good, `1` single look, `c` cloud, `w` white, `x` conflicting, `n` none, `f` failed) and `e` for the verdict (`l`, `h`, `n`, `-`).

A lake's address is stable: `#RO/1292/2019`, `#EU/1292`, `#W/1591/2020-09`.
