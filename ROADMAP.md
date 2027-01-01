# Roadmap

In order. Each step says when it is done.

## Next
1. **Check monthly method 5, or drop it.** It is [written](experiments/two-looks/README.md) and counts a pixel seen wet once and dry once as half. The estimate shows no gain for Sentinel-2, so this is not urgent. If it is taken up: 100 new lakes, expectations first, methods 4 and 5 from the same images. Done when 5 is shown to be no worse than 4, or dropped.

## Tried, and not solved
- **Longer memory for unusual months.** Only 18% of pilot months can be judged, because Sentinel-2 starts in 2016. Landsat 8 from 2013 [raised the share to 21%](experiments/landsat-history/BORROWED-RESULTS.md), Landsat 5 and 7 from 1999 [to 26%](experiments/landsat-history/OLDER-RESULTS.md), all of it in three more lakes. The goal was a verdict for Lake Nuntași in September 2020; it missed the rule by one common month, and the rule was not bent. What is left is time: every year adds one to the memory.

## Then
2. Lakes over 10 km² worldwide (16,689), one year first. Needs an agreement with the operators of the catalogue, or another copy of the archive.
3. Monthly shorelines on the map, not only areas; tiles for the measured lakes too, once there are more than about 2,000 (the catalogue's dots already come in pieces).
4. A scheduled monthly update of the published lakes.
5. The second summer method on the map and for the EU. It is [measured for Romania](experiments/summer-2/RESULTS.md): the areas stay the same, 89 lakes are clearly shrinking instead of 381. Two weaknesses first need a new version: a dried lake can lose its verdict, and waters of unusual colour are refused too often.

## Later, and only if the earlier steps hold up
6. Radar (Sentinel-1) for cloudy and dark months.
7. Water level (SWOT, ICESat-2, altimetry), because area alone says little about volume.
8. Rain, evaporation and use of water next to the curves, without claiming a cause.

## Not planned
**A review by hand.** 200 difficult images were drawn and [rules written](experiments/hand-check/README.md), but nobody will label them. The errors against what people see therefore stay unknown, and nothing is claimed beyond agreement with Landsat.

A paid backend, accounts, or automatic explanations of why a lake changed.
