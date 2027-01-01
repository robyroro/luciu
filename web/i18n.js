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
    world: 'Lume', continent: 'Continentul', all: 'Toate', method: 'Metoda pe larg (în engleză)',
    continents: { Africa: 'Africa', Asia: 'Asia', Europe: 'Europa', Oceania: 'Oceania', 'North America': 'America de Nord', 'South America': 'America de Sud' },
    files: { RO: 'Descarcă datele (CSV)', EU: 'Descarcă datele (CSV)', 'observations-sentinel-2': 'Lunile, Sentinel-2 (CSV)', 'observations-landsat-8-9': 'Lunile, Landsat (CSV)', anomalies: 'Lunile neobișnuite (CSV)' },
    month: (i) => months.ro[i], short: (i, y) => `${months.ro[i].slice(0, 3)}. ${y}`, and: (y) => `${y.slice(0, -1).join(', ')} și ${y[y.length - 1]}`,
    atlas: {
      headline: (all, n) => `${fmt('ro', all)} de lacuri pe hartă, ${n} măsurate lună de lună`, lead: 'Punctele gri sunt lacurile din catalogul mondial HydroLAKES, de la 10 hectare în sus. Arată doar unde sunt și cât de mari au fost desenate. Apropie harta ca să apară și cele mici.',
      legend: 'Nemăsurat lună de lună', unnamed: 'Lac fără nume în catalog', found: (n) => (n === 1 ? 'Un lac din catalogul mondial' : `${fmt('ro', n)}${de(n)} lacuri din catalogul mondial`),
      say: (ha) => `Pe harta mondială a lacurilor are ${ha} ha. Luciu nu l-a măsurat încă.`, why: 'Mărimea vine din imagini de prin anii 2000–2010, deci azi poate fi alta. Nu știm dacă a scăzut sau a crescut.', label: 'Dacă are nume, de obicei îl vezi scris pe hartă când apropii.',
      how: 'Îl poți măsura singur', howText: 'Cu Python instalat, comenzile de mai jos dau suprafața apei din fiecare vară. Dreptunghiul e aproximativ: verifică să cuprindă tot lacul și nimic altceva.', osm: 'Vezi locul pe OpenStreetMap',
    },
    w: {
      headline: (n) => `${n} lacuri din toată lumea, măsurate lună de lună`,
      lead: (n, c, a, b) => `O probă pentru o hartă a întregii lumi: ${n} lacuri de pe ${c === 6 ? 'șase' : c} continente, din ${a} până în ${b}. Treisprezece au fost trase la sorți, patru au fost alese pentru că se știa ce au pățit. Sunt prea puține ca să spună ceva despre lacurile lumii.`,
      search: 'Caută un lac sau o țară', choose: 'Luna', view: 'Ce arată graficul', views: { all: 'Toate lunile', same: (m) => `Doar ${m}`, year: 'Media pe an' }, chart: 'Suprafața apei în fiecare lună, în hectare',
      plain: (m, y, a) => `În ${m} ${y} apa se întindea pe ${a} ha.`,
      none: (m, y) => `Pentru ${m} ${y} nu avem o suprafață.`,
      says: { n: (m, y, a) => `În ${m} ${y} apa se întindea pe ${a} ha, nimic neobișnuit față de anii dinainte.`, more: (m, y, a) => `În ${m} ${y} apa se întindea pe ${a} ha. E mai mult decât în anii dinainte, dar nu destul ca să spunem că e neobișnuit.`, less: (m, y, a) => `În ${m} ${y} apa se întindea pe ${a} ha. E mai puțin decât în anii dinainte, dar nu destul ca să spunem că e neobișnuit.`, l: (m, y, a) => `În ${m} ${y} erau doar ${a} ha de apă, neobișnuit de puțin pentru luna asta.`, h: (m, y, a) => `În ${m} ${y} erau ${a} ha de apă, neobișnuit de mult pentru luna asta.` },
      basis: (c, min) => `Bazat pe ${c}${de(c)} ani dinainte${c === min ? ', minimul cerut' : ''}.`, than: (c) => `față de ${c}${de(c)} ani dinainte`,
      before: (lo, hi, mid) => `În aceeași lună din acei ani au fost între ${lo} și ${hi} ha, de regulă în jur de ${mid} ha.`,
      few: (m, c, min) => `Nu spunem dacă e neobișnuit: ${c === 0 ? 'nu avem măsurători sigure' : c === 1 ? 'avem o singură măsurătoare sigură' : `avem doar ${c} măsurători sigure`} pentru ${m} din anii dinainte, iar pentru un verdict cerem cel puțin ${min}.`,
      row: (c) => `E a ${c}-a lună neobișnuită la rând.`, noCause: 'Harta nu arată cauza, iar suprafața nu spune câtă apă s-a pierdut.',
      why: { 1: 'Vine dintr-o singură imagine clară. O pâclă subțire poate ascunde jumătate de lac, așa că nu tragem nicio concluzie din ea.', c: 'Lacul a fost acoperit de nori sau a lipsit din imagini. Nu înseamnă că era secat.', w: 'Era alb în imagini: zăpadă, gheață sau crustă de sare. Sateliții folosiți aici nu le pot deosebi sigur de apă.', x: 'Imaginile se contrazic, de obicei din cauza soarelui oglindit în apă. Nu înseamnă că era secat.', n: 'Nu există nicio imagine potrivită din luna asta. Nu înseamnă că lacul era secat.', f: 'Fișierul cu imaginea e deteriorat la sursă.' },
      short: { g: 'imagini clare', 1: 'o singură imagine clară', c: 'nori sau goluri', w: 'zăpadă, gheață sau sare', x: 'imagini care se contrazic', n: 'nicio imagine', f: 'fișier deteriorat' },
      odd: { l: 'neobișnuit de puțin', h: 'neobișnuit de mult' }, oddKey: 'lună neobișnuită', second: 'Landsat, ca verificare', later: 'încă nemăsurat', fewMonths: 'prea puține luni măsurate',
      yearRule: 'Un an are medie numai dacă s-au măsurat cel puțin 9 luni, din toate anotimpurile.',
      grid: 'Ce s-a putut măsura', scale: 'mai puțină apă, mai multă apă', rim: 'Apa ajunge până la marginea zonei în care o căutăm, deci lacul poate fi și mai mare decât arată cifrele.',
      photo: 'Din satelit', used: (id) => `Una dintre imaginile folosite: ${id}. Linia roșie de pe hartă este conturul cunoscut, din jurul anului 2000.`, noPicture: 'Nicio imagine din luna asta nu a fost bună de măsurat.',
      month: 'luna', state: 'cum s-a văzut', known: 'Ce se știa dinainte', source: 'sursa', knownNote: 'Lacul a fost ales tocmai ca să vedem dacă metoda regăsește schimbarea.',
    },
    v: { odd: 'Au avut luni neobișnuite', usual: 'Nimic neobișnuit', unjudged: 'Prea puține luni', shrinking: 'Se micșorează', growing: 'Crește', stable: 'Stabil', uncertain: 'Neclar', dry: 'Aproape fără apă într-o vară', rec: 'Minim din 1985' },
    kinds: { all: 'Toate', natural: 'Fără baraj cunoscut', managed: 'Cu baraj sau heleșteu' },
    sorts: { ha: 'suprafața pierdută', pct: 'procentul pierdut', size: 'mărime', seen: 'luni măsurate' }, allCountries: 'Toate',
    headline: (s, first, eu) => `În ${eu ? 'UE' : 'România'}, ${s === 1 ? 'un lac are' : `${fmt('ro', s)}${de(s)} lacuri au`} mai puțin luciu de apă decât în ${first}`,
    lead: (n, g, d, km, plants, first, last) => `Am măsurat din satelit ${roLakes(n)} de peste ${km}, în fiecare vară din ${first} până în ${last}. La ${fmt('ro', g)} apa s\u2060-\u2060a întins, iar ${fmt('ro', d)} au rămas aproape fără apă la vedere în cel puțin o vară.${plants ? ` La ${fmt('ro', plants)} dintre cele în scădere, locul apei e acum verde: poate fi stuf, nu neapărat secetă.` : ''}`,
    size: { RO: '10 hectare', EU: '1 km²' },
    count: (n) => (n ? roLakes(n)[0].toUpperCase() + roLakes(n).slice(1) : 'Niciun lac nu se potrivește. Șterge căutarea sau alege „Toate”.'),
    unnamed: 'Lac fără nume', near: (p) => `lângă ${p}`, perDecade: 'în 10 ani', back: 'Înapoi la listă',
    kind: { reservoir: 'lac cu baraj', fishpond: 'heleșteu', '': '' },
    say: {
      shrinking: (l) => `A pierdut cam ${l.pct}% din suprafață: de la ${l.f} ha în ${l.from} la ${l.l} ha în ${l.to}.`,
      growing: (l) => `A crescut cu cam ${l.pct}%: de la ${l.f} ha în ${l.from} la ${l.l} ha în ${l.to}.`,
      stable: (l) => `A rămas cam la fel: în jur de ${l.u} ha în fiecare vară.`,
      uncertain: (l) => `Schimbarea nu e destul de clară pentru un verdict: poate fi doar variația de la o vară la alta. Suprafața a fost ${l.f} ha în ${l.from} și ${l.l} ha în ${l.to}.`,
    },
    basis: (c, a, b) => `Bazat pe ${c}${de(c)} veri măsurate între ${a} și ${b}.`, over: { summer: (a) => `${a}${de(a)} veri`, month: (a, b) => `față de ${a === b ? a : `${a}–${b}`}${de(b)} ani dinainte` },
    from0: (l) => `Suprafața medie a trecut de la ${l.f} ha în ${l.from} la ${l.l} ha în ${l.to}.`,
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
    years: 'Anii', bar: { play: 'Redă anii', stop: 'Oprește' }, key: { now: 'Apa din vara aleasă', first: (y) => `Malul din ${y}`, known: 'Conturul din jurul anului 2000' },
    shot: { loading: 'Se încarcă imaginea…', from: (d) => `Imagine din ${day('ro', d)}`, background: 'Fundal din 2016', failed: 'Imaginea nu s-a încărcat. Se vede fundalul din 2016.' },
    noMap: 'Fundalul hărții nu s-a încărcat, dar lacurile sunt aici.', loadFail: 'Datele nu s-au încărcat. Pornește site-ul printr-un server local, cum scrie în README.',
  },
  en: {
    title: 'Luciu: which lakes are disappearing', skip: 'Skip to list', map: 'Map of lakes', area: 'Area', ro: 'Romania', eu: 'EU',
    otherLang: 'Română', search: 'Search for a lake or a place', show: 'Show', type: 'Type', sort: 'Sort by', country: 'Country',
    more: 'Show 100 more', how: 'How we measured', report: 'Full report', csv: 'Download the data (CSV)', close: 'Close',
    world: 'World', continent: 'Continent', all: 'All', method: 'The method in full',
    continents: { Africa: 'Africa', Asia: 'Asia', Europe: 'Europe', Oceania: 'Oceania', 'North America': 'North America', 'South America': 'South America' },
    files: { RO: 'Download the data (CSV)', EU: 'Download the data (CSV)', 'observations-sentinel-2': 'The months, Sentinel-2 (CSV)', 'observations-landsat-8-9': 'The months, Landsat (CSV)', anomalies: 'Unusual months (CSV)' },
    month: (i) => months.en[i], short: (i, y) => `${months.en[i].slice(0, 3)} ${y}`, and: (y) => `${y.slice(0, -1).join(', ')} and ${y[y.length - 1]}`,
    atlas: {
      headline: (all, n) => `${fmt('en', all)} lakes on the map, ${n} measured month by month`, lead: 'The grey dots are the lakes of the world catalogue HydroLAKES, from 10 hectares up. They only show where a lake is and how large it was drawn. Zoom in to see the small ones.',
      legend: 'Not measured monthly', unnamed: 'Lake without a name in the catalogue', found: (n) => (n === 1 ? 'One lake in the world catalogue' : `${fmt('en', n)} lakes in the world catalogue`),
      say: (ha) => `On the world map of lakes it covers ${ha} ha. Luciu has not measured it yet.`, why: 'That size comes from images of around 2000 to 2010, so it may be different today. We do not know whether it has shrunk or grown.', label: 'If it has a name, the map usually shows it when you zoom in.',
      how: 'You can measure it yourself', howText: 'With Python installed, the commands below give the water area of each summer. The rectangle is approximate: check that it holds the whole lake and nothing else.', osm: 'See the place on OpenStreetMap',
    },
    w: {
      headline: (n) => `${n} lakes around the world, measured month by month`,
      lead: (n, c, a, b) => `A trial run for a map of the whole world: ${n} lakes on ${c === 6 ? 'six' : c} continents, from ${a} to ${b}. Thirteen were drawn at random; four were chosen because what happened to them was already known. They are too few to say anything about the world's lakes.`,
      search: 'Search for a lake or a country', choose: 'Month', view: 'What the chart shows', views: { all: 'Every month', same: (m) => `Only ${m}`, year: 'Yearly mean' }, chart: 'Water area each month, in hectares',
      plain: (m, y, a) => `In ${m} ${y} the water covered ${a} ha.`,
      none: (m, y) => `There is no area for ${m} ${y}.`,
      says: { n: (m, y, a) => `In ${m} ${y} the water covered ${a} ha, nothing unusual compared with earlier years.`, more: (m, y, a) => `In ${m} ${y} the water covered ${a} ha. That is more than in earlier years, but not enough to call it unusual.`, less: (m, y, a) => `In ${m} ${y} the water covered ${a} ha. That is less than in earlier years, but not enough to call it unusual.`, l: (m, y, a) => `In ${m} ${y} there were only ${a} ha of water, unusually little for that month.`, h: (m, y, a) => `In ${m} ${y} there were ${a} ha of water, unusually much for that month.` },
      basis: (c, min) => `Based on ${c} earlier years${c === min ? ', the minimum required' : ''}.`, than: (c) => `compared with ${c} earlier years`,
      before: (lo, hi, mid) => `In the same month of those years it was between ${lo} and ${hi} ha, typically around ${mid} ha.`,
      few: (m, c, min) => `We do not say whether that is unusual: there ${c === 0 ? 'is no dependable measurement' : c === 1 ? 'is only one dependable measurement' : `are only ${c} dependable measurements`} for ${m} in earlier years, and a verdict needs at least ${min}.`,
      row: (c) => `That makes ${c} unusual months in a row.`, noCause: 'The map does not show the cause, and area does not tell how much water was lost.',
      why: { 1: 'It comes from a single clear image. Thin haze can hide half a lake, so we draw no conclusion from it.', c: 'The lake was under cloud or missing from the images. That does not mean it was dry.', w: 'It was white in the images: snow, ice or salt crust. The satellites used here cannot reliably tell these from water.', x: 'The images contradict each other, usually because the water mirrored the sun. That does not mean it was dry.', n: 'There is no usable image from this month. That does not mean the lake was dry.', f: 'The image file is damaged at its source.' },
      short: { g: 'clear images', 1: 'a single clear image', c: 'cloud or gaps', w: 'snow, ice or salt', x: 'contradictory images', n: 'no image', f: 'damaged file' },
      odd: { l: 'unusually little', h: 'unusually much' }, oddKey: 'unusual month', second: 'Landsat, as a check', later: 'not measured yet', fewMonths: 'too few months measured',
      yearRule: 'A year has a mean only if at least 9 months were measured, from every season.',
      grid: 'What could be measured', scale: 'less water, more water', rim: 'The water reaches the edge of the zone we search, so the lake may be even larger than the numbers say.',
      photo: 'From space', used: (id) => `One of the images used: ${id}. The red line on the map is the known outline, from around the year 2000.`, noPicture: 'No image from this month was good enough to measure.',
      month: 'month', state: 'how it was seen', known: 'What was known beforehand', source: 'source', knownNote: 'This lake was chosen to see whether the method finds the change again.',
    },
    v: { odd: 'Had unusual months', usual: 'Nothing unusual', unjudged: 'Too few months', shrinking: 'Shrinking', growing: 'Growing', stable: 'Stable', uncertain: 'Unclear', dry: 'Almost no water one summer', rec: 'Lowest since 1985' },
    kinds: { all: 'All', natural: 'No known dam', managed: 'Dammed or fishpond' },
    sorts: { ha: 'area lost', pct: 'share lost', size: 'size', seen: 'months measured' }, allCountries: 'All',
    headline: (s, first, eu) => `${enLakes(s)} in ${eu ? 'the EU' : 'Romania'} ${s === 1 ? 'has' : 'have'} less open water than in ${first}`,
    lead: (n, g, d, km, plants, first, last) => `We measured ${enLakes(n)} larger than ${km} from space, every summer from ${first} to ${last}. In ${fmt('en', g)} the water spread, and ${fmt('en', d)} were left with almost no open water in at least one summer.${plants ? ` In ${fmt('en', plants)} of the shrinking ones the lost area is now green: that may be reeds, not necessarily drought.` : ''}`,
    size: { RO: '10 hectares', EU: '1 km²' },
    count: (n) => (n ? enLakes(n) : 'No lake matches. Clear the search or choose “All”.'),
    unnamed: 'Unnamed lake', near: (p) => `near ${p}`, perDecade: 'over 10 years', back: 'Back to the list',
    kind: { reservoir: 'dammed lake', fishpond: 'fishpond', '': '' },
    say: {
      shrinking: (l) => `Lost about ${l.pct}% of its area: from ${l.f} ha in ${l.from} to ${l.l} ha in ${l.to}.`,
      growing: (l) => `Grew by about ${l.pct}%: from ${l.f} ha in ${l.from} to ${l.l} ha in ${l.to}.`,
      stable: (l) => `Stayed about the same: around ${l.u} ha every summer.`,
      uncertain: (l) => `The change is not clear enough for a verdict: it may be ordinary variation between summers. The area was ${l.f} ha in ${l.from} and ${l.l} ha in ${l.to}.`,
    },
    basis: (c, a, b) => `Based on ${c} measured summers between ${a} and ${b}.`, over: { summer: (a) => `${a} summers`, month: (a, b) => `compared with ${a === b ? a : `${a}–${b}`} earlier years` },
    from0: (l) => `The average area went from ${l.f} ha in ${l.from} to ${l.l} ha in ${l.to}.`,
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
    years: 'Years', bar: { play: 'Play the years', stop: 'Stop' }, key: { now: 'Water in the chosen summer', first: (y) => `Shoreline in ${y}`, known: 'Outline from around 2000' },
    shot: { loading: 'Loading the image…', from: (d) => `Image from ${day('en', d)}`, background: 'Background from 2016', failed: 'The image did not load. The background is from 2016.' },
    noMap: 'The map background did not load, but the lakes are here.', loadFail: 'The data did not load. Start the site through a local server, as described in the README.',
  },
};

export const HOW = {
  ro: `<h2>Cum am măsurat</h2>
<p>Am luat imaginile gratuite Sentinel-2 din iulie, august și septembrie, cele mai senine trei din fiecare lună. Pentru fiecare pătrat de 20 × 20 metri am stabilit dacă e apă. Suprafața unei veri numără pătratele care au fost apă în cel puțin jumătate din zilele senine.</p>
<h2>Când spunem că un lac se micșorează</h2>
<p>Numai dacă scăderea trece de 5% în 10 ani și e puțin probabil să fie întâmplătoare. Pentru că verificăm multe lacuri deodată, pragul e mai strict decât pentru unul singur. Dacă nu e clar, scriem „Neclar”.</p>
<p>În Suedia și Finlanda, unde am testat mii de lacuri, pragul ajunge atât de strict încât niciun lac nu trece de el. Nu înseamnă că acolo nu scade nimic.</p>
<h2>Lacurile din lume, lună de lună</h2>
<p>Aici luăm până la trei imagini clare din fiecare lună. O lună rămâne goală dacă lacul a fost sub nori, alb de zăpadă, gheață sau sare, sau dacă imaginile se contrazic. O lună goală nu înseamnă un lac secat.</p>
<p>O lună e „neobișnuită” numai față de aceeași lună din cel puțin șase ani dinainte, dacă iese din tot ce s-a văzut atunci și diferă cu peste 10% din mărimea obișnuită a lacului și cu cel puțin 5% din conturul lui de pe hartă. Chiar și așa, 4 până la 8 din o sută de luni obișnuite pot fi marcate din întâmplare.</p>
<p>Sub fiecare verdict scrie pe câți ani se bazează. Cu cât sunt mai puțini, cu atât se poate schimba mai ușor când adăugăm alții.</p>
<h2>Ce nu poate spune harta</h2>
<p>Nu arată cauza. Un lac poate scădea din secetă, din irigații, din lucrări la baraj sau pentru că a fost golit pentru pește.</p>
<p>Stuful și plantele de la suprafață ascund apa, mai ales în Deltă. Harta măsoară suprafața, nu adâncimea: un lac cu maluri abrupte poate pierde multă apă fără să pară mai mic.</p>
<p>Într-o vară foarte înnorată, un lac poate ieși mai mic decât era. Se întâmplă rar și nu schimbă tendința pe unsprezece ani.</p>
<p>Lista pornește de la contururi din jurul anului 2000. Lacurile apărute după aceea lipsesc.</p>
<p>Punctele gri de pe harta lumii vin din același catalog și nu sunt măsurători. Catalogul începe de la 10 hectare, deci majoritatea bălților lumii nu sunt în el.</p>
<p>Anii 2016–2018 au fost destul de ploioși în sud-estul României, deci comparația pornește de la un nivel ridicat. De aceea, la lacurile importante arătăm și istoricul din 1985.</p>
<h2>Surse</h2>
<p>Imagini: Copernicus Sentinel-2 și Landsat (USGS), prin Microsoft Planetary Computer. Contururi: HydroLAKES (CC BY 4.0). Nume: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Baraje: Global Dam Watch (CC BY 4.0), OpenStreetMap. Fundal: EOxCloudless de la EOX, cu date Copernicus Sentinel din 2016, modificate (CC BY 4.0). Nume de locuri: OpenFreeMap, OpenMapTiles, OpenStreetMap.</p>`,
  en: `<h2>How we measured</h2>
<p>We took free Sentinel-2 images from July, August and September, the three clearest of each month. For every 20 × 20 metre square we decided whether it was water. A summer's area counts the squares that were water on at least half of the clear days.</p>
<h2>When we say a lake is shrinking</h2>
<p>Only if the loss is more than 5% over 10 years and unlikely to be chance. Because many lakes are tested at once, the bar is stricter than for a single one. If it is not clear, we write “Unclear”.</p>
<p>In Sweden and Finland, where thousands of lakes were tested, the bar becomes so strict that no single lake passes it. That does not mean nothing is shrinking there.</p>
<h2>Lakes of the world, month by month</h2>
<p>Here we take up to three clear images from each month. A month stays empty if the lake was under cloud, white with snow, ice or salt, or if the images contradict each other. An empty month does not mean a dry lake.</p>
<p>A month is “unusual” only compared with the same month of at least six earlier years, if it falls outside everything seen then and differs by more than 10% of the lake's usual size and by at least 5% of its mapped outline. Even so, 4 to 8 in a hundred ordinary months may be marked by chance.</p>
<p>Below each verdict it says how many years it rests on. The fewer they are, the more easily it can change when others are added.</p>
<h2>What the map cannot tell</h2>
<p>It does not show the cause. A lake can drop because of drought, irrigation, work on a dam, or because it was emptied for fish.</p>
<p>Reeds and floating plants hide water, especially in the Danube Delta. The map measures area, not depth: a lake with steep banks can lose a lot of water without looking smaller.</p>
<p>In a very cloudy summer a lake can come out smaller than it was. This is rare and does not change the eleven-year trend.</p>
<p>The list starts from outlines made around the year 2000. Lakes created later are missing.</p>
<p>The grey dots on the world map come from the same catalogue and are not measurements. The catalogue starts at 10 hectares, so most of the world's ponds are not in it.</p>
<p>2016–2018 were fairly wet years in south-eastern Romania, so the comparison starts from a high level. That is why we also show the history since 1985 for the most affected lakes.</p>
<h2>Sources</h2>
<p>Images: Copernicus Sentinel-2 and Landsat (USGS), through Microsoft Planetary Computer. Outlines: HydroLAKES (CC BY 4.0). Names: OpenStreetMap (ODbL), Wikidata, GeoNames (CC BY 4.0). Dams: Global Dam Watch (CC BY 4.0), OpenStreetMap. Background: EOxCloudless by EOX, with modified Copernicus Sentinel data from 2016 (CC BY 4.0). Place names: OpenFreeMap, OpenMapTiles, OpenStreetMap.</p>`,
};
export { fmt };
