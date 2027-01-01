# Luciu

Cât s-au schimbat lacurile din România și din UE, vară de vară, din 2016 până în 2026. Totul e măsurat din imagini de satelit gratuite.

- **[Harta](https://robyroro.github.io/luciu/)**: 912 lacuri din România (peste 10 ha) și 9.040 din UE (peste 1 km²; Malta nu are lacuri atât de mari). Fiecare lac are malul din fiecare vară, imagini de atunci și de acum și un grafic.
- **Lacuri din toată lumea, lună de lună**: o probă cu 17 lacuri de pe șase continente, cu luni neobișnuite, luni care nu s-au putut măsura și motivul fiecăreia. Verificată apoi pe [100 de lacuri trase la sorți](experiments/blind/RESULTS.md), diferența tipică față de Landsat e de 1,7%, dar una din zece luni diferă cu peste 12%. [Metoda](docs/methodology.md) e descrisă în engleză.
- **Toate cele 1.427.688 de lacuri din catalogul HydroLAKES**, de la 10 hectare în sus, ca puncte pe harta lumii: unde sunt și cât de mari au fost desenate. Cele mai multe **nu sunt măsurate**, iar harta spune asta la fiecare.
- **[Raportul](https://robyroro.github.io/luciu/raport.html)**, cu rezultate, verificări și limite.
- **Datele**: `web/data/RO.csv` și `web/data/EU.csv`; coloanele sunt explicate în [docs/date.md](docs/date.md).

## Cum deschizi harta pe calculatorul tău

Ai nevoie doar de Python, fără nimic instalat în plus:

```
python -m http.server 8765 --directory web
```

Apoi deschide http://localhost:8765. Fundalul hărții și fotografiile din satelit se încarcă de pe internet.

## Măsoară alt lac, oriunde în lume

```
pip install luciu
luciu lac.geojson                              # conturul unui lac
luciu --box 27.28 45.24 27.40 45.33 --csv suprafete.csv   # sau o casetă: vest, sud, est, nord
```

Primești suprafața de apă din fiecare vară și tendința. Caseta adună toată apa din ea, deci și lacurile vecine; pentru un singur lac folosește conturul. Pentru Balta Albă durează cam o jumătate de minut. Pentru emisfera sudică folosește `--months 1-3`.

## Cum refaci măsurătorile

Python 3.11 sau mai nou, circa 10 GB liberi și o conexiune bună. România durează vreo jumătate de oră, UE câteva ore. Nu e nevoie de niciun cont.

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # Linux, macOS: .venv/bin/pip
```

Descarcă [HydroLAKES](https://www.hydrosheds.org/products/hydrolakes) (poligoane, shapefile) în `data/raw/hl/` și [Global Dam Watch](https://www.globaldamwatch.org/database) (gdb) în `data/raw/gdw/`. Apoi:

```
python -m luciu.measure RO                                   # descarcă și măsoară
python -m luciu.export RO                                    # tabele și fișierele hărții
python -m luciu.measure SE,FI --min-km2 1 --max-cloud 50 --tag north
python -m luciu.export north
python -m luciu.export EU                                    # adună toate țările
python -m luciu.report                                       # raportul
```

O rulare oprită continuă de unde a rămas.

Pentru lacurile din lume, măsurate lună de lună (HydroLAKES e de ajuns):

```
python -m luciu.catalog --country Kenya --min-km2 10         # ce lacuri există
python -m luciu.observe experiments/pilot/pilot.toml --estimate   # cât ar dura
python -m luciu.observe experiments/pilot/pilot.toml
python -m luciu.publish experiments/pilot/pilot.toml         # pune rezultatul pe hartă
```

Pașii pe larg și ce rezultate trebuie să obții: [docs/reproduce.md](docs/reproduce.md).

## Cum e organizat

| Fișier | Rol |
|---|---|
| `luciu/lakes.py`, `names.py` | lista de lacuri, nume, baraje |
| `luciu/scenes.py` | caută imaginile potrivite |
| `luciu/water.py` | decide ce pixel e apă |
| `luciu/measure.py` | citește imaginile și calculează suprafețele |
| `luciu/trends.py`, `analyse.py` | tendințe, incertitudine, verdict |
| `luciu/explain.py` | ce a rămas în locul apei |
| `luciu/check_landsat.py` | verificare independentă și istoric din 1985 |
| `luciu/rain.py` | ploaie și evaporare |
| `luciu/anywhere.py` | comanda `luciu`, pentru orice lac |
| `luciu/export.py`, `report.py` | fișierele hărții și raportul |
| `luciu/catalog.py` | toate lacurile din HydroLAKES, după țară, continent, casetă, mărime |
| `luciu/sensors.py`, `observe.py` | o lună dintr-un lac, cu Sentinel-2 sau Landsat |
| `luciu/observations.py` | tabelul de observații și regulile lui |
| `luciu/anomaly.py` | luni neobișnuite față de aceeași lună din anii trecuți |
| `luciu/atlas.py` | toate lacurile lumii ca puncte pe hartă |
| `luciu/publish.py`, `dataset.py` | datele lunare pe hartă; setul de date pentru arhivare |
| `luciu/store.py` | scriere sigură pe disc, reluare, amprente |
| `experiments/` | proba, verificările și testele pragurilor, cu rezultatele lor |
| `web/` | harta, fără pas de compilare |

Testele: `python -m pytest`.

## Limite

Datele arată că suprafața apei s-a schimbat, nu de ce. Nu măsurăm adâncimea. Verdele apărut în locul apei poate fi stuf crescut peste apă. În sud-estul României, 2016–2018 au fost ani ploioși, deci comparația pornește de la un nivel ridicat. Lacurile apărute după anul 2000 lipsesc.

## English

Luciu measures how the open water of lakes in Romania (over 10 ha) and the EU (over 1 km²) changed each summer from 2016 to 2026, using free Sentinel-2 images, with an independent Landsat check. To measure any other lake in the world: `pip install luciu`, then `luciu lake.geojson` ([details](docs/pypi.md)). The [interactive map](https://robyroro.github.io/luciu/) is in Romanian and English. The tables are in `web/data`. A pilot measures 17 lakes on six continents month by month, with the reason for every missing month. On [100 other lakes drawn beforehand](experiments/blind/RESULTS.md), the median monthly difference from Landsat is 1.7%, but one month in ten differs by more than 12%. The world map also shows all 1,427,688 lakes of the HydroLAKES catalogue as dots; nearly all of them are not measured, and the page says so. The numbers show change in open water, not its cause. Read next: [methodology and validation](docs/methodology.md), [data dictionary](docs/observations.md), [how to reproduce](docs/reproduce.md), [roadmap](ROADMAP.md), [changelog](CHANGELOG.md).

## Surse și licențe

Codul: MIT. Imagini: conține date Copernicus Sentinel modificate (2016–2026) și Landsat (USGS), prin Microsoft Planetary Computer. Contururi: HydroLAKES 1.0, Messager et al. 2016, CC BY 4.0. Baraje: Global Dam Watch 1.0, CC BY 4.0. Nume și baraje: © contribuitorii OpenStreetMap, ODbL; Wikidata, CC0; GeoNames, CC BY 4.0. Ploaie și temperatură: NASA POWER. Fundalul hărții: [EOxCloudless](https://cloudless.eox.at) de [EOX](https://eox.at) (conține date Copernicus Sentinel modificate din 2016), CC BY 4.0. Harta: MapLibre GL (BSD), OpenFreeMap, OpenMapTiles. Fonturi: Literata, Instrument Sans (OFL).

Tabelele României și UE conțin nume din OpenStreetMap, deci se distribuie sub ODbL. Numele căutate lac cu lac sunt în [experiments/names](experiments/names/README.md), cu sursa fiecăruia, tot sub ODbL. Observațiile lunare și punctele lacurilor din lume nu conțin date din OpenStreetMap și se distribuie sub CC BY 4.0, cu menționarea surselor.
