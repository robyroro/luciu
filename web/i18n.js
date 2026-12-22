// "de" is needed in Romanian after numbers ending in 00 or 20–99
const de = (n) => { const r = n % 100; return n >= 20 && (r === 0 || r >= 20) ? ' de' : ''; };
const roLakes = (n) => (n === 1 ? 'un lac' : `${fmt('ro', n)}${de(n)} lacuri`);
const enLakes = (n) => `${fmt('en', n)} ${n === 1 ? 'lake' : 'lakes'}`;
const fmt = (l, n, d = 0) => n.toLocaleString(l === 'ro' ? 'ro-RO' : 'en-GB', { maximumFractionDigits: d });
const months = {
  ro: ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie', 'octombrie', 'noiembrie', 'decembrie'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
};
const day = (l, s) => `${+s.slice(6, 8)} ${months[l][+s.slice(4, 6) - 1]} ${s.slice(0, 4)}`;

export const T = {
  ro: {
    title: 'Luciu: ce lacuri dispar', skip: 'Sari la listă', map: 'Harta lacurilor', area: 'Zona', ro: 'România', eu: 'UE',
    otherLang: 'English', search: 'Caută un lac sau o localitate', show: 'Arată', type: 'Tip', sort: 'Ordonează după', country: 'Țara',
    more: 'Arată încă 100', how: 'Cum am măsurat', report: 'Raportul complet', csv: 'Descarcă datele (CSV)', close: 'Închide',
    v: { shrinking: 'Se micșorează', growing: 'Crește', stable: 'Stabil', uncertain: 'Neclar', dry: 'A secat într-o vară' },
    kinds: { all: 'Toate', natural: 'Restul lacurilor', managed: 'Baraje și heleștee' },
    sorts: { ha: 'suprafața pierdută', pct: 'procentul pierdut', size: 'mărime' }, allCountries: 'Toate',
    headline: (s, n, eu) => `${s === 1 ? 'Un lac' : `${fmt('ro', s)}${de(s)} lacuri`} din ${eu ? 'UE' : 'România'} ${s === 1 ? 's\u2060-\u2060a micșorat' : 's\u2060-\u2060au micșorat'} clar din 2016`,
    lead: (n, g, d, km) => `Am măsurat din satelit apa din ${roLakes(n)} de peste ${km}, în fiecare vară din 2016 până în 2026. ${fmt('ro', g)} au crescut, iar ${fmt('ro', d)} au secat aproape complet în cel puțin o vară.`,
    size: { RO: '10 hectare', EU: '1 km²' },
    count: (n) => (n ? roLakes(n)[0].toUpperCase() + roLakes(n).slice(1) : 'Niciun lac nu se potrivește. Șterge căutarea sau alege „Toate”.'),
    unnamed: 'Lac fără nume', near: (p) => `lângă ${p}`, perDecade: 'în 10 ani', back: 'Înapoi la listă',
    kind: { reservoir: 'lac de acumulare', fishpond: 'heleșteu', '': '' },
    say: {
      shrinking: (l) => `A pierdut cam ${l.pct}% din suprafață: de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
      growing: (l) => `A crescut cu cam ${l.pct}%: de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
      stable: (l) => `A rămas cam la fel: în jur de ${l.u} ha în fiecare vară.`,
      uncertain: (l) => `Suprafața variază de la an la an, fără o direcție clară. A fost ${l.f} ha în 2016–2018 și ${l.l} ha în 2024–2026.`,
    },
    from0: (l) => `Suprafața medie a trecut de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
    dry: (y) => `A fost aproape secat în ${y.length > 1 ? 'verile' : 'vara'} ${y.join(', ')}.`,
    low: (ha, d) => `Cea mai mică suprafață văzută într-o singură zi: ${ha} ha, pe ${day('ro', d)}.`,
    managed: { reservoir: 'Este lac de acumulare, deci nivelul poate fi coborât intenționat.', fishpond: 'Este heleșteu, deci poate fi golit intenționat.' },
    green: { bare: 'Unde era apă, acum terenul este gol.', mixed: 'Unde era apă, acum e în parte teren gol, în parte vegetație.', plants: 'Unde se vedea apă, acum e verde. Poate fi teren înierbat, dar și stuf sau plante care acoperă apa.' },
    rings: 'Malul în fiecare vară', ringsNote: 'Fiecare linie este conturul apei dintr-o vară. Zona plină este vara aleasă.',
    year: 'Vara', chart: 'Suprafața apei în fiecare vară, în hectare', noImage: 'fără imagini clare', photos: 'Din satelit',
    slide: 'Trage pentru a compara cele două imagini', loading: 'Se încarcă imaginile de la satelit…',
    noPhoto: 'Imaginile nu s-au încărcat. Verifică internetul și alege din nou vara.', table: 'Vezi cifrele în tabel', ha: 'hectare', y: 'an',
    noMap: 'Fundalul hărții nu s-a încărcat, dar lacurile sunt aici.', loadFail: 'Datele nu s-au încărcat. Pornește site-ul printr-un server local, cum scrie în README.',
  },
  en: {
    title: 'Luciu: which lakes are disappearing', skip: 'Skip to list', map: 'Map of lakes', area: 'Area', ro: 'Romania', eu: 'EU',
    otherLang: 'Română', search: 'Search for a lake or a place', show: 'Show', type: 'Type', sort: 'Sort by', country: 'Country',
    more: 'Show 100 more', how: 'How we measured', report: 'Full report', csv: 'Download the data (CSV)', close: 'Close',
    v: { shrinking: 'Shrinking', growing: 'Growing', stable: 'Stable', uncertain: 'Unclear', dry: 'Dried out one summer' },
    kinds: { all: 'All', natural: 'Other lakes', managed: 'Reservoirs and fishponds' },
    sorts: { ha: 'area lost', pct: 'share lost', size: 'size' }, allCountries: 'All',
    headline: (s, n, eu) => `${enLakes(s)} in ${eu ? 'the EU' : 'Romania'} ${s === 1 ? 'has' : 'have'} clearly shrunk since 2016`,
    lead: (n, g, d, km) => `We measured the water in ${enLakes(n)} larger than ${km} from space, every summer from 2016 to 2026. ${fmt('en', g)} grew, and ${fmt('en', d)} dried out almost completely in at least one summer.`,
    size: { RO: '10 hectares', EU: '1 km²' },
    count: (n) => (n ? enLakes(n) : 'No lake matches. Clear the search or choose “All”.'),
    unnamed: 'Unnamed lake', near: (p) => `near ${p}`, perDecade: 'over 10 years', back: 'Back to the list',
    kind: { reservoir: 'reservoir', fishpond: 'fishpond', '': '' },
    say: {
      shrinking: (l) => `Lost about ${l.pct}% of its area: from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
      growing: (l) => `Grew by about ${l.pct}%: from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
      stable: (l) => `Stayed about the same: around ${l.u} ha every summer.`,
      uncertain: (l) => `The area changes from year to year with no clear direction. It was ${l.f} ha in 2016–2018 and ${l.l} ha in 2024–2026.`,
    },
    from0: (l) => `The average area went from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
    dry: (y) => `It was almost dry in the ${y.length > 1 ? 'summers' : 'summer'} of ${y.join(', ')}.`,
    low: (ha, d) => `Smallest area seen on a single day: ${ha} ha, on ${day('en', d)}.`,
    managed: { reservoir: 'This is a reservoir, so the level may be lowered on purpose.', fishpond: 'This is a fishpond, so it may be emptied on purpose.' },
    green: { bare: 'Where there was water, the ground is now bare.', mixed: 'Where there was water, there is now partly bare ground and partly vegetation.', plants: 'Where water was visible, it is now green. That can be overgrown land, but also reeds or plants covering the water.' },
    rings: 'The shoreline each summer', ringsNote: 'Each line is the edge of the water in one summer. The filled area is the chosen summer.',
    year: 'Summer', chart: 'Water area each summer, in hectares', noImage: 'no clear images', photos: 'From space',
    slide: 'Drag to compare the two images', loading: 'Loading satellite images…',
    noPhoto: 'The images did not load. Check your connection and choose the summer again.', table: 'See the numbers in a table', ha: 'hectares', y: 'year',
    noMap: 'The map background did not load, but the lakes are here.', loadFail: 'The data did not load. Start the site through a local server, as described in the README.',
  },
};

export const HOW = {
  ro: `<h2>Cum am măsurat</h2>
<p>Am luat imaginile gratuite Sentinel-2 din iulie, august și septembrie, cele mai senine trei din fiecare lună. Pentru fiecare pătrat de 20 × 20 metri am stabilit dacă e apă. Suprafața unei veri numără pătratele care au fost apă în cel puțin jumătate din zilele senine.</p>
<h2>Când spunem că un lac se micșorează</h2>
<p>Numai dacă scăderea trece de 5% în 10 ani și e puțin probabil să fie întâmplătoare. Pentru că verificăm multe lacuri deodată, pragul e mai strict decât pentru unul singur. Dacă nu e clar, scriem „Neclar”.</p>
<h2>Ce nu poate spune harta</h2>
<p>Nu arată cauza. Un lac poate scădea din secetă, din irigații, din lucrări la baraj sau pentru că a fost golit pentru pește.</p>
<p>Stuful și plantele de la suprafață ascund apa, mai ales în Deltă. Harta măsoară suprafața, nu adâncimea: un lac cu maluri abrupte poate pierde multă apă fără să pară mai mic.</p>
<p>Lista pornește de la contururi din jurul anului 2000. Lacurile apărute după aceea lipsesc.</p>
<h2>Surse</h2>
<p>Imagini: Copernicus Sentinel-2, prin Microsoft Planetary Computer. Contururi: HydroLAKES (CC BY 4.0). Nume: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Fundal: OpenFreeMap, OpenMapTiles.</p>`,
  en: `<h2>How we measured</h2>
<p>We took free Sentinel-2 images from July, August and September, the three clearest of each month. For every 20 × 20 metre square we decided whether it was water. A summer's area counts the squares that were water on at least half of the clear days.</p>
<h2>When we say a lake is shrinking</h2>
<p>Only if the loss is more than 5% over 10 years and unlikely to be chance. Because many lakes are tested at once, the bar is stricter than for a single one. If it is not clear, we write “Unclear”.</p>
<h2>What the map cannot tell</h2>
<p>It does not show the cause. A lake can drop because of drought, irrigation, work on a dam, or because it was emptied for fish.</p>
<p>Reeds and floating plants hide water, especially in the Danube Delta. The map measures area, not depth: a lake with steep banks can lose a lot of water without looking smaller.</p>
<p>The list starts from outlines made around the year 2000. Lakes created later are missing.</p>
<h2>Sources</h2>
<p>Images: Copernicus Sentinel-2, through Microsoft Planetary Computer. Outlines: HydroLAKES (CC BY 4.0). Names: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Background: OpenFreeMap, OpenMapTiles.</p>`,
};
export { fmt };
