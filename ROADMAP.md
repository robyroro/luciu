# Roadmap

In order. Each step says when it is done.

## Next
1. **Check monthly method 5.** It is [written](experiments/two-looks/README.md) and counts a pixel seen wet once and dry once as half. Draw 100 new lakes, write down the expectations first (for lakes that are nearly always dry in shares of the outline), measure with methods 4 and 5 from the same images. Done when 5 is shown to be no worse than 4, or dropped.
2. **Longer memory for unusual months.** Only 18% of pilot months can be judged, because Sentinel-2 starts in 2016. The two satellites have been [compared lake by lake](experiments/landsat-history/RESULTS.md): 65% of the lakes that can be judged agree, and only those may borrow Landsat years. Landsat 8 from 2013 to 2015 [raised the share to 21%](experiments/landsat-history/BORROWED-RESULTS.md), and seven of nine unusual months turned out not to be stable. Next: say on the map how many years a verdict rests on; then test Landsat 5 and 7 on images before any year before 2013 is used. Done when Lake Nuntași in September 2020 gets a verdict.
3. **Review by hand.** 200 images, dry, glinting, frozen, salty and turbid, labelled by two people who do not see the result. Done when commission and omission errors are known. Until then, no claim beyond agreement with Landsat.

## Then
4. Lakes over 10 km² worldwide (16,689), one year first. Needs an agreement with the operators of the catalogue, or another copy of the archive.
5. Monthly shorelines on the map, not only areas; tiles for the measured lakes too, once there are more than about 2,000 (the catalogue's dots already come in pieces).
6. A scheduled monthly update of the published lakes.
7. A new version of the summer method that judges clouds over the lake and corrects for serial correlation, published next to the old one.

## Later, and only if the earlier steps hold up
8. Radar (Sentinel-1) for cloudy and dark months.
9. Water level (SWOT, ICESat-2, altimetry), because area alone says little about volume.
10. Rain, evaporation and use of water next to the curves, without claiming a cause.

## Not planned
A paid backend, accounts, or automatic explanations of why a lake changed.
