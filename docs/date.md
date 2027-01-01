# Datele, coloană cu coloană

Tabelele sunt în `web/data/RO.csv` (lacuri din România de peste 10 ha) și `web/data/EU.csv` (lacuri din UE de peste 1 km²).
Un rând este un lac. Codarea este UTF-8, separatorul este virgula, zecimalele au punct.

| Coloană | Ce înseamnă |
|---|---|
| `hylak_id` | numărul lacului în HydroLAKES 1.0 |
| `name` | numele, dacă există în OpenStreetMap, Wikidata, GeoNames, Global Dam Watch sau HydroLAKES; mai multe nume despărțite de „/” înseamnă că acel contur cuprinde mai multe ape. Sursa numelor căutate ulterior: [experiments/names/found.csv](../experiments/names/found.csv) |
| `nearest_settlement` | cea mai apropiată localitate |
| `managed_as` | `reservoir` = are un baraj cunoscut, `fishpond` = heleșteu, gol = niciunul cunoscut |
| `usual_ha` | suprafața obișnuită: valoarea sub care se află 80% din veri |
| `mean_2016_2018_ha`, `mean_2024_2026_ha` | media primelor și a ultimelor trei veri **care au o suprafață**; la circa 170 de lacuri norii au făcut ca acestea să fie alți ani decât spune numele coloanei (vezi coloanele `ha_`) |
| `change_pct_per_decade` | schimbarea în 10 ani, în procente din suprafața obișnuită (pantă Theil–Sen, limitată la −100) |
| `change_low95`, `change_high95` | intervalul de încredere de 95% |
| `p_value` | testul Mann–Kendall |
| `q_value` | aceeași probabilitate, corectată pentru numărul de lacuri din țară (Benjamini–Hochberg) |
| `verdict` | `shrinking`, `growing`, `stable` sau `uncertain`; regulile sunt mai jos |
| `green_share_of_changed_area` | cât din suprafața schimbată e acoperită de vegetație (NDVI peste 0,35), de la 0 la 1 |
| `smallest_on`, `smallest_ha` | cea mai mică suprafață confirmată de două imagini din aceeași vară și data ei; o singură imagine poate fi păcălită de ceață |
| `country`, `lon`, `lat` | țara și un punct din interiorul lacului |
| `ha_2016` … `ha_2026` | suprafața de apă din iulie–septembrie, în hectare; gol = prea puține imagini clare |

## Cum se dă verdictul

- **shrinking / growing**: `q_value` ≤ 0,10 și schimbare de cel puțin 5% în 10 ani;
- **stable**: tot intervalul de încredere este între −10% și +10%;
- **uncertain**: restul: lacuri care oscilează mult sau a căror schimbare poate fi întâmplătoare.

Corecția se face pe țări. În Suedia și Finlanda sunt mii de lacuri, iar cu unsprezece veri niciunul nu trece pragul; pentru alte reguli folosiți direct `p_value` și `change_pct_per_decade`.

O vară este „aproape fără apă” dacă apa la vedere ocupă sub 10% din suprafața obișnuită. Lacul poate fi secat, golit sau acoperit de plante.

## Cât atârnă verdictul de alegerile noastre

Dacă ținem cont că verile vecine seamănă între ele, din cele 381 de lacuri în scădere din România rămân 210, iar din cele 202 din UE rămân 105. Fără verile 2016–2018 rămân 188 și 91. Niciun lac nu trece la verdictul opus. O [a doua metodă](../experiments/summer-2/RESULTS.md), mai strictă, măsurată doar pentru România, lasă 89 de lacuri clar în scădere; celelalte devin aproape toate nesigure, ceea ce nu înseamnă că sunt bine. Tabelul complet e în [methodology.md](methodology.md#how-much-the-verdicts-depend-on-our-choices).

## Lacurile din lume, lună de lună

Tabelele din `web/data/world/` au altă structură, explicată în [observations.md](observations.md) (în engleză).

## Fișierele hărții

`web/data/lakes/<hylak_id>.json` conține, pentru fiecare lac: `box` (limitele în grade), `rings` (malul din fiecare vară),
`pics` (imaginea Sentinel-2 cea mai clară din fiecare vară) și `past` (suprafața din 1985, unde a fost măsurată).
Un mal este o listă de pași între colțuri, în unități de 0,00001 grade; un număr singur înseamnă „la fel ca în vara cu acest indice”.
