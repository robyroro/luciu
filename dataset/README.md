---
license: other
license_name: mixed-see-manifest
pretty_name: "Luciu: open water of lakes"
language: [en, ro]
tags: [remote-sensing, hydrology, lakes, sentinel-2, landsat, tabular, time-series]
size_categories: [100K<n<1M]
configs:
  - config_name: summer_trends
    data_files: data/summer_trends.parquet
  - config_name: summer_areas
    data_files: data/summer_areas.parquet
  - config_name: monthly_observations
    data_files: data/monthly_observations.parquet
  - config_name: monthly_anomalies
    data_files: data/monthly_anomalies.parquet
---

# Luciu: open water of lakes

How much open water lakes had, measured from free satellite images.

| Table | What it holds | Licence |
|---|---|---|
| `summer_trends` | 9,717 lakes in Romania (over 10 ha) and the EU (over 1 km²): names, trend, verdict | ODbL 1.0 |
| `summer_areas` | their area each summer, 2016–2026 | ODbL 1.0 |
| `monthly_observations` | 17 lakes on six continents, month by month, with a reason for every missing month | CC BY 4.0 (proposed) |
| `monthly_anomalies` | the same months compared with earlier years | CC BY 4.0 (proposed) |

`manifest.json` gives size, row count, checksum and licence of each file. Columns: [summers (Romanian)](https://github.com/robyroro/luciu/blob/main/docs/date.md), [months](https://github.com/robyroro/luciu/blob/main/docs/observations.md).

## Before you use it

- **Empty is not zero.** Empty means not known; zero means seen without open water.
- **Missing months are not random**: they follow cloud, ice and salt. Do not fill them with averages.
- **No causes.** The tables do not show why a lake changed, nor how much water it lost.
- **The 17 lakes are a trial**, not a sample of the world. Four were chosen because their history was known.
- Lakes under 200 ha are much less certain: against Landsat the median monthly difference is 7.6%, and one in ten differs by more than 43%.
- Names, dams and settlements come from OpenStreetMap, Wikidata and GeoNames and can be wrong.

Errors, tests and versions: [methodology](https://github.com/robyroro/luciu/blob/main/docs/methodology.md).

## Sources

Contains modified Copernicus Sentinel data 2016–2026. Landsat images courtesy of the U.S. Geological Survey. Both through Microsoft Planetary Computer. Outlines: HydroLAKES 1.0, Messager et al. 2016, CC BY 4.0. Dams: Global Dam Watch 1.0, CC BY 4.0. Names and dams: © OpenStreetMap contributors, ODbL; Wikidata, CC0; GeoNames, CC BY 4.0.
