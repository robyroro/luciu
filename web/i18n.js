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
    v: { shrinking: 'Se micșorează', growing: 'Crește', stable: 'Stabil', uncertain: 'Neclar', dry: 'Aproape fără apă într-o vară', rec: 'Minim din 1985' },
    kinds: { all: 'Toate', natural: 'Fără baraj cunoscut', managed: 'Cu baraj sau heleșteu' },
    sorts: { ha: 'suprafața pierdută', pct: 'procentul pierdut', size: 'mărime' }, allCountries: 'Toate',
    headline: (s, n, eu) => `În ${eu ? 'UE' : 'România'}, ${s === 1 ? 'un lac are' : `${fmt('ro', s)}${de(s)} lacuri au`} mai puțin luciu de apă decât în 2016`,
    lead: (n, g, d, km, plants) => `Am măsurat din satelit ${roLakes(n)} de peste ${km}, în fiecare vară din 2016 până în 2026. La ${fmt('ro', g)} apa s\u2060-\u2060a întins, iar ${fmt('ro', d)} au rămas aproape fără apă la vedere în cel puțin o vară.${plants ? ` La ${fmt('ro', plants)} dintre cele în scădere, locul apei e acum verde: poate fi stuf, nu neapărat secetă.` : ''}`,
    size: { RO: '10 hectare', EU: '1 km²' },
    count: (n) => (n ? roLakes(n)[0].toUpperCase() + roLakes(n).slice(1) : 'Niciun lac nu se potrivește. Șterge căutarea sau alege „Toate”.'),
    unnamed: 'Lac fără nume', near: (p) => `lângă ${p}`, perDecade: 'în 10 ani', back: 'Înapoi la listă',
    kind: { reservoir: 'lac cu baraj', fishpond: 'heleșteu', '': '' },
    say: {
      shrinking: (l) => `A pierdut cam ${l.pct}% din suprafață: de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
      growing: (l) => `A crescut cu cam ${l.pct}%: de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
      stable: (l) => `A rămas cam la fel: în jur de ${l.u} ha în fiecare vară.`,
      uncertain: (l) => `Schimbarea nu e destul de clară pentru un verdict: poate fi doar variația de la o vară la alta. Suprafața a fost ${l.f} ha în 2016–2018 și ${l.l} ha în 2024–2026.`,
    },
    from0: (l) => `Suprafața medie a trecut de la ${l.f} ha în 2016–2018 la ${l.l} ha în 2024–2026.`,
    dry: (y) => `Aproape că nu avea apă la vedere în ${y.length > 1 ? 'verile' : 'vara'} ${y.join(', ')}. Poate fi secat, golit sau acoperit de plante.`,
    low: (ha, d) => `Cea mai mică suprafață confirmată de două imagini din aceeași vară: ${ha} ha, pe ${day('ro', d)}.`,
    gone: 'Dacă malurile din imagini sunt drepte, e posibil să fie un heleșteu golit, nu un lac secat natural.',
    managed: { reservoir: 'Are baraj, deci nivelul poate fi coborât și intenționat.', fishpond: 'Este heleșteu, deci poate fi golit intenționat.' },
    green: { bare: 'Unde era apă, acum terenul este gol.', mixed: 'Unde era apă, acum e în parte teren gol, în parte vegetație.', plants: 'Unde se vedea apă, acum e verde. Poate fi teren înierbat, dar și stuf sau plante care acoperă apa.' },
    rec: (y) => `În ${y} a avut cea mai mică suprafață din 1985 încoace.`, past: 'Suprafața din 1985 încoace, în hectare', pastNote: 'Măsurată separat, cu sateliții Landsat. Lipsesc verile fără destule imagini clare.',
    rings: 'Malul în fiecare vară', ringsNote: 'Albastru: apa din vara aleasă. Linia roșie: malul din prima vară măsurată. Liniile subțiri: celelalte veri.',
    year: 'Vara', chart: 'Suprafața apei în fiecare vară, în hectare', noImage: 'fără imagini clare', photos: 'Din satelit',
    slide: 'Trage pentru a compara cele două imagini', partOnly: 'Lacul e prea mare pentru o singură imagine. Se vede doar o parte, de circa 20 km.', loading: 'Se încarcă imaginile de la satelit…',
    noPhoto: 'Imaginile nu s-au încărcat. Verifică internetul și alege din nou vara.', table: 'Vezi cifrele în tabel', ha: 'hectare', y: 'an',
    noMap: 'Fundalul hărții nu s-a încărcat, dar lacurile sunt aici.', loadFail: 'Datele nu s-au încărcat. Pornește site-ul printr-un server local, cum scrie în README.',
  },
  en: {
    title: 'Luciu: which lakes are disappearing', skip: 'Skip to list', map: 'Map of lakes', area: 'Area', ro: 'Romania', eu: 'EU',
    otherLang: 'Română', search: 'Search for a lake or a place', show: 'Show', type: 'Type', sort: 'Sort by', country: 'Country',
    more: 'Show 100 more', how: 'How we measured', report: 'Full report', csv: 'Download the data (CSV)', close: 'Close',
    v: { shrinking: 'Shrinking', growing: 'Growing', stable: 'Stable', uncertain: 'Unclear', dry: 'Almost no water one summer', rec: 'Lowest since 1985' },
    kinds: { all: 'All', natural: 'No known dam', managed: 'Dammed or fishpond' },
    sorts: { ha: 'area lost', pct: 'share lost', size: 'size' }, allCountries: 'All',
    headline: (s, n, eu) => `${enLakes(s)} in ${eu ? 'the EU' : 'Romania'} ${s === 1 ? 'has' : 'have'} less open water than in 2016`,
    lead: (n, g, d, km, plants) => `We measured ${enLakes(n)} larger than ${km} from space, every summer from 2016 to 2026. In ${fmt('en', g)} the water spread, and ${fmt('en', d)} were left with almost no open water in at least one summer.${plants ? ` In ${fmt('en', plants)} of the shrinking ones the lost area is now green: that may be reeds, not necessarily drought.` : ''}`,
    size: { RO: '10 hectares', EU: '1 km²' },
    count: (n) => (n ? enLakes(n) : 'No lake matches. Clear the search or choose “All”.'),
    unnamed: 'Unnamed lake', near: (p) => `near ${p}`, perDecade: 'over 10 years', back: 'Back to the list',
    kind: { reservoir: 'dammed lake', fishpond: 'fishpond', '': '' },
    say: {
      shrinking: (l) => `Lost about ${l.pct}% of its area: from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
      growing: (l) => `Grew by about ${l.pct}%: from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
      stable: (l) => `Stayed about the same: around ${l.u} ha every summer.`,
      uncertain: (l) => `The change is not clear enough for a verdict: it may be ordinary variation between summers. The area was ${l.f} ha in 2016–2018 and ${l.l} ha in 2024–2026.`,
    },
    from0: (l) => `The average area went from ${l.f} ha in 2016–2018 to ${l.l} ha in 2024–2026.`,
    dry: (y) => `It had almost no open water in the ${y.length > 1 ? 'summers' : 'summer'} of ${y.join(', ')}. It may have dried out, been emptied, or been covered by plants.`,
    low: (ha, d) => `Smallest area confirmed by two images of the same summer: ${ha} ha, on ${day('en', d)}.`,
    gone: 'If its banks look straight in the images, it may be an emptied fishpond rather than a lake that dried naturally.',
    managed: { reservoir: 'It has a dam, so the level may also be lowered on purpose.', fishpond: 'This is a fishpond, so it may be emptied on purpose.' },
    green: { bare: 'Where there was water, the ground is now bare.', mixed: 'Where there was water, there is now partly bare ground and partly vegetation.', plants: 'Where water was visible, it is now green. That can be overgrown land, but also reeds or plants covering the water.' },
    rec: (y) => `In ${y} it had its smallest area since 1985.`, past: 'Area since 1985, in hectares', pastNote: 'Measured separately, with the Landsat satellites. Summers without enough clear images are missing.',
    rings: 'The shoreline each summer', ringsNote: 'Blue: water in the chosen summer. Red line: the shoreline in the first summer measured. Thin lines: the other summers.',
    year: 'Summer', chart: 'Water area each summer, in hectares', noImage: 'no clear images', photos: 'From space',
    slide: 'Drag to compare the two images', partOnly: 'The lake is too large for one image. Only a part of it is shown, about 20 km across.', loading: 'Loading satellite images…',
    noPhoto: 'The images did not load. Check your connection and choose the summer again.', table: 'See the numbers in a table', ha: 'hectares', y: 'year',
    noMap: 'The map background did not load, but the lakes are here.', loadFail: 'The data did not load. Start the site through a local server, as described in the README.',
  },
};

export const HOW = {
  ro: `<h2>Cum am măsurat</h2>
<p>Am luat imaginile gratuite Sentinel-2 din iulie, august și septembrie, cele mai senine trei din fiecare lună. Pentru fiecare pătrat de 20 × 20 metri am stabilit dacă e apă. Suprafața unei veri numără pătratele care au fost apă în cel puțin jumătate din zilele senine.</p>
<h2>Când spunem că un lac se micșorează</h2>
<p>Numai dacă scăderea trece de 5% în 10 ani și e puțin probabil să fie întâmplătoare. Pentru că verificăm multe lacuri deodată, pragul e mai strict decât pentru unul singur. Dacă nu e clar, scriem „Neclar”.</p>
<p>În Suedia și Finlanda, unde am testat mii de lacuri, pragul ajunge atât de strict încât niciun lac nu trece de el. Nu înseamnă că acolo nu scade nimic.</p>
<h2>Ce nu poate spune harta</h2>
<p>Nu arată cauza. Un lac poate scădea din secetă, din irigații, din lucrări la baraj sau pentru că a fost golit pentru pește.</p>
<p>Stuful și plantele de la suprafață ascund apa, mai ales în Deltă. Harta măsoară suprafața, nu adâncimea: un lac cu maluri abrupte poate pierde multă apă fără să pară mai mic.</p>
<p>Într-o vară foarte înnorată, un lac poate ieși mai mic decât era. Se întâmplă rar și nu schimbă tendința pe unsprezece ani.</p>
<p>Lista pornește de la contururi din jurul anului 2000. Lacurile apărute după aceea lipsesc.</p>
<p>Anii 2016–2018 au fost destul de ploioși în sud-estul României, deci comparația pornește de la un nivel ridicat. De aceea, la lacurile importante arătăm și istoricul din 1985.</p>
<h2>Surse</h2>
<p>Imagini: Copernicus Sentinel-2 și Landsat (USGS), prin Microsoft Planetary Computer. Contururi: HydroLAKES (CC BY 4.0). Nume: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Baraje: Global Dam Watch (CC BY 4.0), OpenStreetMap. Fundal: OpenFreeMap, OpenMapTiles.</p>`,
  en: `<h2>How we measured</h2>
<p>We took free Sentinel-2 images from July, August and September, the three clearest of each month. For every 20 × 20 metre square we decided whether it was water. A summer's area counts the squares that were water on at least half of the clear days.</p>
<h2>When we say a lake is shrinking</h2>
<p>Only if the loss is more than 5% over 10 years and unlikely to be chance. Because many lakes are tested at once, the bar is stricter than for a single one. If it is not clear, we write “Unclear”.</p>
<p>In Sweden and Finland, where thousands of lakes were tested, the bar becomes so strict that no single lake passes it. That does not mean nothing is shrinking there.</p>
<h2>What the map cannot tell</h2>
<p>It does not show the cause. A lake can drop because of drought, irrigation, work on a dam, or because it was emptied for fish.</p>
<p>Reeds and floating plants hide water, especially in the Danube Delta. The map measures area, not depth: a lake with steep banks can lose a lot of water without looking smaller.</p>
<p>In a very cloudy summer a lake can come out smaller than it was. This is rare and does not change the eleven-year trend.</p>
<p>The list starts from outlines made around the year 2000. Lakes created later are missing.</p>
<p>2016–2018 were fairly wet years in south-eastern Romania, so the comparison starts from a high level. That is why we also show the history since 1985 for the most affected lakes.</p>
<h2>Sources</h2>
<p>Images: Copernicus Sentinel-2 and Landsat (USGS), through Microsoft Planetary Computer. Outlines: HydroLAKES (CC BY 4.0). Names: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Dams: Global Dam Watch (CC BY 4.0), OpenStreetMap. Background: OpenFreeMap, OpenMapTiles.</p>`,
};
export { fmt };
