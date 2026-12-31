# Names for the lakes that had none

The names of the published lakes come from HydroLAKES, GeoNames and Wikidata, and in Romania also from OpenStreetMap. That left 1,087 of 9,717 published summer lakes, and 12 of the 17 monthly ones, without a name. Each of them was then looked up on its own.

**Result: 598 of the 1,087 now have a name, and 6 of the 12.** 489 summer lakes stay without one (331 in Romania, half of them under 20 ha), and 6 monthly ones. Nothing that was measured changed.

## How a name was chosen

`gather.py` asked OpenStreetMap (what named area holds each of 8 points spread over the lake, and which named waters and dams touch it), Wikidata (lakes inside the outline) and Global Dam Watch (the dam linked to the lake). `choose.py` then applied these rules in order:

| Rule | What the name is | Lakes |
|---|---|---:|
| `area` | an OpenStreetMap water with this name holds at least 5 of the 8 points | 483 |
| `dam` | the dam that Global Dam Watch links to the lake | 21 |
| `wikidata` | the only lake, reservoir, lagoon or bay of Wikidata inside the outline | 21 |
| `barrier` | the only named dam or power station of OpenStreetMap touching the lake | 9 |
| `parts` | the outline covers several named ponds: up to three names, joined by "/" | 36 |
| `river` | the outline is a stretch of a named river, a bay, a harbour or a marsh | 34 |

`found.csv` gives the rule and the source of every name, `left.csv` the lakes that stay without one. All names were read once by eye; what looked wrong was corrected in the rules, or refused in `choose.py` with the reason.

**Check.** Global Dam Watch is made without OpenStreetMap. For 106 lakes named by the rule `area` it also has a name: 99 are the same, apart from spelling, and in 7 the dam is called differently from the lake (Lago di Cingoli, dam Castreccioni). This says something about reservoirs, less about small ponds.

## What to keep in mind

- **A name is never taken from a village nearby.** A lake without a name in these sources stays without one. Most of the rest are small ponds.
- Names that tell no lake from another ("Iaz", "Balta 3", "VI. tó") are not used.
- `area` can mean a part of a larger water: several outlines of HydroLAKES lie inside the same fish farm or lagoon and get the same name.
- `river` is not a lake's own name: the outline is a stretch of that river, a bay, a harbour or a marsh.
- `dam` and `barrier` give the name of the dam, which people may not use for the lake.
- The sources may be wrong or out of date. Nobody checked the names on the ground.

## Licence

`found.csv` is under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/): most names are © OpenStreetMap contributors. Wikidata is CC0, Global Dam Watch 1.0 is CC BY 4.0. The monthly results of the world's lakes are published under CC BY 4.0, so their names use only Wikidata and Global Dam Watch. One of those lakes, 184266 in Australia, has a name in OpenStreetMap that the other two do not confirm, so it stays without one.

```
python experiments/names/gather.py data/raw/names/found   # about half an hour, can be interrupted
python experiments/names/choose.py data/raw/names/found
python -m luciu.names
```
