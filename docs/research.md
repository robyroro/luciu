# Research outline

Working title: **Luciu: A Reproducible, Open-Source Framework for Monitoring Global Surface Water Dynamics Using Multi-Temporal Satellite Observations**

This is an outline, not a paper. It says what is known, what is not, and what would have to be done before anything is submitted.

## Questions

1. How closely do monthly lake areas from Sentinel-2 and Landsat agree when both are processed with the same open rules, by lake size and climate?
2. How many months can be measured at all, and does the reason for a missing month depend on the state of the lake?
3. With 10 years of data, how large must a change be before an "unusual month" is more than chance?
4. How much do counts of "shrinking lakes" depend on defensible statistical choices?

Questions 3 and 4 have first answers. Question 1 has one from [100 lakes drawn beforehand](../experiments/blind/RESULTS.md). Question 2 is described but not tested.

## What could be new

The water index is not new, nor are global water maps. What may be worth describing: every missing month has a published reason; the thresholds come with their false-alarm rate and power; a spectral test that tells sun glint from a dry lake bed; and the sensitivity of the verdicts is published next to the verdicts. Whether this is new must be checked in the literature first.

## Structure

1. Introduction: why area over time, and why gaps matter
2. Related work: JRC Global Surface Water, GLAD, HydroLAKES, ReaLSAT, GLAKES, SWOT (*to be read and compared; not done*)
3. Data: Sentinel-2 L2A, Landsat Collection 2, HydroLAKES
4. Method: [methodology.md](methodology.md)
5. Validation: held-out lakes, hand-labelled images, known events
6. Results: agreement, missing months, unusual months, sensitivity of trends
7. Limits: no causes, no volume, no water under plants, outlines from about 2000
8. Availability of code and data

## Missing before submission

- [x] a validation sample drawn after the rules were frozen: [100 lakes](../experiments/blind/RESULTS.md), one expectation failed
- [ ] hand-labelled images by two people, with their agreement (prepared, then [given up](../experiments/hand-check/README.md))
- [ ] comparison with at least one method that does not share the index
- [ ] literature review
- [ ] a co-author or reviewer from hydrology or remote sensing
- [ ] a tagged release with a DOI

## Reproducibility checklist

- [x] code public, MIT, tests that need no network
- [x] experiments described by files in the repository, with fixed random seeds
- [x] every number carries method version, settings fingerprint and image names
- [x] a repeat from an empty cache gives identical areas (204 lake-months)
- [x] results of validation published with exclusions and worst cases
- [x] cost in time and data measured
- [x] licences given per file
- [ ] exact versions of all packages recorded with the release
- [ ] input images archived (not possible; they belong to a public archive that is sometimes reprocessed)
