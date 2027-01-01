# Changelog

## Not released yet
- **A second summer method, `s2-summer-2`, tried on the 912 Romanian lakes**, next to the published one, with the rules written first. Judging clouds over the lake hardly moves the areas and brings them no closer to Landsat. Counting that summers resemble their neighbours leaves 89 clearly shrinking lakes of the published 381; most of the others become uncertain, and none turns the other way ([results](experiments/summer-2/RESULTS.md)). No published number, verdict or map changed.
- **A third summer method, `s2-summer-3`, repairs the second**, checked on 246 lakes outside Romania with the rules written first. Banks and water plants are no longer taken for sun glint, a summer in doubt gets a range instead of nothing, and lakes that dried out are counted. Eight of ten expectations were met and one failed: fewer images are refused, but not half as many. In Romania 91 lakes are clearly shrinking ([results](experiments/summer-3/RESULTS.md)). No published number, verdict or map changed.
- **Found: why the third method still refuses images** ([causes](experiments/summer-3/CAUSES.md)). In Portugal and Egypt it is mostly sun glint, and taking those images would have made lakes look 30 to 45% smaller. In Finland it is the shore of black lakes, and refusing was not needed. No rule changed.
- **Found: the published table leaves out lakes that dried out early.** Four Romanian outlines had 19 to 33 ha in 2016 and 2017 and nothing since. They were taken for places without water. The table is not changed.
- **The report now gives both counts for Romania**, 381 and 89, and says why they differ. The map, the tables and the verdicts are the same as before.
- **The check by eye announced in 0.3.0 will not be done.** Nobody labelled an image, so there is no result. The accuracy figures still mean agreement with Landsat, not truth on the ground.

## 0.3.0 (2027-01-01)
Areas are measured exactly as before, and no published number or verdict changed.

- **A check by eye is ready**: 200 difficult images, drawn by lot, and a page on which two people say what they see ([rules](experiments/hand-check/README.md)). Nobody has labelled them yet, so there is no result.
- **Landsat 5 and 7 as earlier years**: four expectations of five failed. Wherever they can be compared with the newer satellites they agree, but only three of nine lakes have enough common months. 571 of 2,227 pilot months could be judged instead of 474 ([results](experiments/landsat-history/OLDER-RESULTS.md)). Not in use. The sensors `landsat-7` and `landsat-5` can be asked for.
- The README names the source of the map's background, EOxCloudless.
- **New design for the map and the report.** The background is a satellite image from 2016 ([EOxCloudless](https://cloudless.eox.at), CC BY 4.0). For a chosen lake, the map shows the image of the chosen summer or month under the first shoreline, and a bar with every year can play them in turn. The world is a globe. No number, verdict or address changed.
- **The map says how many years each verdict rests on**, for months and for summers. No verdict or number changed.
- **May Landsat supply earlier years for unusual months?** Checked lake by lake on months already measured, with the rules written first. One expectation of three failed: 65% of the lakes agree, not 80%. In those, 99.5% of the verdicts stay the same ([results](experiments/landsat-history/RESULTS.md)). Nothing is in use yet, and no published number changed.
- **Nine lakes with Landsat 8 years from 2013 to 2015**: 474 of 2,227 pilot months can be judged instead of 392, fewer than expected. Of nine months called unusual, only two remain so with the longer memory ([results](experiments/landsat-history/BORROWED-RESULTS.md)). The map still shows the old verdicts.
- **All 1,427,688 lakes of HydroLAKES on the world map**, as dots with the size they had when the catalogue was drawn, and a search by name or number. They are marked as not measured (`luciu.atlas`).
- **598 of the 1,087 published lakes without a name now have one**, looked up one by one, each with its source ([how](experiments/names/README.md)). 489 stay without one, because no source names them. No measurement changed.
- **Monthly method 5**, only on request (`method = 5`): a pixel that was water in exactly half of its clear looks counts half. Method 4 stays the default and gives the same numbers as before. The expected gain is small ([estimate](experiments/two-looks/README.md)).

## 0.2.2 (2026-12-31)
Areas are measured exactly as before.

- **Unusual months, version 2**: the change must also cover 5% of the mapped outline, so a few pixels in a lake that is nearly always dry are no longer an event. One of 2,227 published verdicts changes. A lake that was always dry and fills up can now be judged.
- The map says so when a month lies outside all earlier years but not by enough to call it unusual. Before, it said "nothing unusual".
- Found, not corrected: a month with only two clear looks can come out larger than either image ([details](experiments/dry-lakes/README.md)).

## 0.2.1 (2026-12-31)
The method and the package's code are unchanged; the accuracy figures are new.

- **Blind check on 100 new lakes**, drawn and published before measuring. Median monthly difference from Landsat 1.7%; one of the expectations failed ([results](experiments/blind/RESULTS.md)). These figures replace those of the pilot.
- The comparison with Landsat works for any experiment, prints names on every Windows setup, and takes seconds instead of minutes.

## 0.2.0 (2026-12-31)

### Added
- **Any lake in HydroLAKES**, chosen by country, continent, box, size, kind or id (`luciu.catalog`), with stable ids, also for your own outlines.
- **Months**: Sentinel-2 or Landsat, one versioned table, a reason for every missing month (`luciu.observe`, `luciu.observations`). Runs continue where they stopped and take in new months.
- **Unusual months**, compared with the same month of at least six earlier years; thresholds tested by simulation (`luciu.anomaly`).
- **A pilot of 17 lakes on six continents**, 2016–2026, checked against Landsat, JRC Global Surface Water and four known events.
- **World view on the map**: monthly, same-month and yearly charts, a calendar of what could be measured, continent and country filters, the image used, addresses that name the lake and the month.
- Dataset builder with checksums and a licence for each file (`luciu.dataset`). Nothing is uploaded.
- The monthly observations and unusual months are published under CC BY 4.0. The tables for Romania and the EU stay under ODbL 1.0.
- Methodology, data dictionary, reproduction guide, audit of the first version.

### Fixed
- A cache made with other settings was silently reused. It is now refused.
- Interrupted writes could leave half a file; a retry could count the same summer twice.
- Pixels nobody had seen were treated as dry land when explaining what replaced the water.
- Images from late November 2026 on name their tile differently in the catalogue, which stopped the program.
- More than 255 lakes in one picture overflowed the 8-bit lake labels.
- The map drew a shoreline for summers without an accepted area (one Romanian lake, three summers).
- The map now names the years behind "first" and "last three summers" when clouds made them other years.

### Corrected claims
- The 1.4% typical difference from Landsat belongs to 74 lakes over 10 ha, not to all 89 test lakes.
- Counts of shrinking lakes depend on the test: with a correction for years that resemble their neighbours, 210 instead of 381 in Romania and 105 instead of 202 in the EU.

### Unchanged
- The published tables and verdicts for Romania and the EU, the `luciu` command and its results.

## 0.1.1
First version on PyPI: summer areas and trends for any outline or box; map and report for Romania and the EU.
