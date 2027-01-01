import * as maplibregl from './vendor/maplibre-gl.mjs';
import { T, HOW, fmt } from './i18n.js';
import { $, el, svg, tip } from './dom.js';
import { INK } from './charts.js';
import { dock } from './dock.js';
import { soft, forget } from './photo.js';
import { panel, period, lastSeen, basisRange } from './monthly.js';
import * as atlas from './atlas.js';

let site; let YEARS = []; // from data/index.json: which areas exist, for which years, in which files
const COLOR = { shrinking: '#c2255c', growing: '#1f6f9f', stable: '#7b8c91', uncertain: '#ffffff', odd: '#c2255c', usual: '#1f6f9f', unjudged: '#ffffff' };
const ON_MAP = { shrinking: '#ff6690', growing: '#62c8f2', stable: '#b9c7c9', uncertain: 'rgba(255,255,255,.14)', odd: '#ff6690', usual: '#62c8f2', unjudged: 'rgba(255,255,255,.14)' }; // brighter, to stand out from the satellite image
const pale = (v) => v === 'uncertain' || v === 'unjudged';
// what can be listed: lakes with one area per summer and a trend, or lakes with one area per month
const FORM = {
  summer: { shows: ['all', 'shrinking', 'growing', 'stable', 'uncertain', 'dry'], sorts: ['ha', 'pct', 'size'], start: 'shrinking', legend: ['shrinking', 'growing', 'stable', 'uncertain'] },
  month: { shows: ['all', 'odd', 'usual', 'unjudged'], sorts: ['size', 'seen'], start: 'all', legend: ['odd', 'usual', 'unjudged'] },
};

const state = { lang: localStorage.lang === 'en' ? 'en' : 'ro', area: 'RO', q: '', show: 'shrinking', kind: 'all', sort: 'ha', country: '', continent: '', limit: 100, id: null, period: '' };
const info = () => site.areas[state.area];
const form = () => FORM[info().period];
const monthly = () => info().period === 'month';
const data = {}; let map; let mapReady = false; let current = null; let bar = null; let frame = null; // frame: shows again what the page chose to show, until the reader moves the map
let arrived = false; // a shared link opens on its lake at once; only later moves are animated
const t = () => T[state.lang];
const n = (x, d) => fmt(state.lang, x, d ?? (Math.abs(x) < 10 ? 1 : 0));
const plain = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const title = (l) => l.n || t().unnamed;
const managed = (l) => l.k !== '';
const lost = (l) => l.f - l.l;

async function load(area) {
  if (data[area]) return data[area];
  const r = await fetch(`data/${site.areas[area].rows}`);
  if (!r.ok) throw new Error(r.status);
  const got = await r.json(); const rows = Array.isArray(got) ? got : got.lakes;
  for (const l of rows) l.s = plain(`${l.n || ''} ${l.near || ''}`);
  if (got.first) for (const l of rows) { l.y0 = +got.first.slice(0, 4); l.min = got.min_years; l.s += plain(` ${['ro', 'en'].map((g) => country(l.c, g)).join(' ')} ${l.id}`); }
  return (data[area] = rows);
}

// ---------- list ----------
const shows = (l, v) => v === 'all' || (v === 'dry' ? l.dry.length > 0 : v === 'rec' ? Boolean(l.rec) : l.v === v);
function visible() {
  const q = plain(state.q.trim());
  const rows = data[state.area].filter((l) => (!q || l.s.includes(q))
    && shows(l, state.show)
    && (state.kind === 'all' || managed(l) === (state.kind === 'managed'))
    && (!state.country || l.c === state.country) && (!state.continent || l.ct === state.continent));
  const sign = state.show === 'growing' ? -1 : 1;
  const key = { ha: (l) => -sign * lost(l), pct: (l) => sign * l.ch, size: (l) => -l.u, seen: (l) => -l.a.filter((v) => v != null).length }[state.sort];
  return rows.sort((a, b) => key(a) - key(b));
}

function spark(l) {
  if (monthly()) return sparkLine(l);
  const s = svg('svg', { viewBox: '0 0 78 28', class: 'spark', 'aria-hidden': 'true' });
  const max = Math.max(...l.a.filter((v) => v != null));
  l.a.forEach((v, i) => { if (v != null) { const h = Math.max(1, (26 * v) / max); s.append(svg('rect', { x: i * 7.1, y: 28 - h, width: 5.1, height: h, fill: i > 7 && l.v !== 'uncertain' ? COLOR[l.v] : '#9fb3b9' })); } });
  return s;
}
function sparkLine(l) {
  const s = svg('svg', { viewBox: '0 0 78 28', class: 'spark', 'aria-hidden': 'true' });
  const max = Math.max(...l.a.filter((v) => v != null), 1); let d = '';
  l.a.forEach((v, i) => { if (v != null) d += `${l.a[i - 1] == null ? 'M' : 'L'}${((i * 78) / l.a.length).toFixed(1)} ${(27 - (25 * v) / max).toFixed(1)}h.6`; });
  s.append(svg('path', { d, fill: 'none', stroke: INK.water, 'stroke-width': 1.4, 'stroke-linejoin': 'round' }));
  return s;
}
const signed = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + n(Math.abs(x));

function drawList() {
  const rows = visible();
  $('count').textContent = t().count(rows.length);
  $('list').replaceChildren(...rows.slice(0, state.limit).map((l) => {
    const last = monthly() && lastSeen(l);
    const b = el('button', { type: 'button', onclick: () => { location.hash = `${state.area}/${l.id}`; }, onpointerenter: () => point(l.id), onpointerleave: () => point(null), onfocus: () => point(l.id), onblur: () => point(null) },
      el('span', {}, el('span', { className: 'name', textContent: title(l) }), el('span', { className: 'where', textContent: where(l) })),
      spark(l), monthly() ? el('span', { className: 'delta' }, l.a[last] == null ? '' : `${n(l.a[last])} ha`, el('small', { textContent: t().short(last % 12, l.y0 + Math.floor(last / 12)) }))
        : el('span', { className: 'delta' }, `${signed(l.l - l.f)} ha`, el('small', { textContent: `${n(l.l)} ha` })));
    return el('li', {}, b);
  }));
  $('more').hidden = rows.length <= state.limit;
  if (mapReady) map.getSource('lakes').setData(points(rows));
  drawFound();
}
// the world view also finds lakes by name that are only in the catalogue
async function drawFound() {
  const q = plain(state.q.trim()); const box = $('found'); const asked = `${state.area} ${state.lang} ${q}`; box.dataset.for = asked;
  if (!info().atlas || q.length < 2) { box.hidden = true; return; }
  let rows; try { rows = await atlas.search(q, plain); } catch { rows = []; }
  if (box.dataset.for !== asked) return; // typed on meanwhile
  const measured = new Set(data.W.map((l) => l.id)); rows = rows.filter((l) => !measured.has(l.id)).sort((a, b) => b.u - a.u);
  box.hidden = !rows.length; const k = t().atlas;
  box.replaceChildren(el('h2', { textContent: k.found(rows.length) }), el('ol', { className: 'list' }, ...rows.slice(0, 50).map((l) => el('li', {}, el('button', { type: 'button', onclick: () => { location.hash = address(l); } },
    el('span', {}, el('span', { className: 'name', textContent: l.n }), el('span', { className: 'where', textContent: country(l.c) })), el('span'), el('span', { className: 'delta' }, `${n(l.u)} ha`))))));
}
const address = (l) => `W/${l.id}/@${l.y.toFixed(4)},${l.x.toFixed(4)}`;
function country(c, lang = state.lang) { return c ? new Intl.DisplayNames([lang], { type: 'region' }).of(c) : ''; }
const where = (l) => [l.near && t().near(l.near), t().kind[l.k], state.area !== 'RO' && country(l.c)].filter(Boolean).join(', ');

function drawOverview() {
  const rows = data[state.area]; const k = t();
  const by = (v) => rows.filter((l) => l.v === v).length;
  const [first, last] = info().years;
  if (monthly()) {
    $('headline').textContent = info().atlas ? k.atlas.headline(info().atlas, rows.length) : k.w.headline(rows.length);
    $('lead').textContent = `${info().atlas ? `${k.atlas.lead} ` : ''}${k.w.lead(rows.length, new Set(rows.map((l) => l.ct)).size, first, last)}`;
  } else {
    const dry = rows.filter((l) => l.dry.length).length;
    $('headline').textContent = k.headline(by('shrinking'), first, state.area === 'EU');
    $('lead').textContent = k.lead(rows.length, by('growing'), dry, k.size[state.area], rows.filter((l) => l.v === 'shrinking' && l.g > 0.6).length, first, last);
  }
  $('q').placeholder = monthly() ? k.w.search : k.search; $('q').value = state.q;
  $('kinds').replaceChildren(...[...form().shows, ...(state.area === 'RO' ? ['rec'] : [])].map((v) => {
    const b = el('button', { type: 'button', onclick: () => { state.show = v; state.limit = 100; drawOverview(); } });
    b.setAttribute('aria-pressed', state.show === v);
    b.append(el('span', { className: `dot ${v}` }));
    b.append(v === 'all' ? k.kinds.all : k.v[v], el('b', { textContent: n(rows.filter((l) => shows(l, v)).length, 0) }));
    return b;
  }));
  $('split').replaceChildren(...form().legend.map((v) => { const i = el('i', { className: v }); i.style.setProperty('--c', by(v)); i.hidden = !by(v); return i; }));
  options('kind', k.kinds, state.kind); options('sort', Object.fromEntries(form().sorts.map((v) => [v, k.sorts[v]])), state.sort);
  $('countryBox').hidden = state.area === 'RO';
  $('continentBox').hidden = !monthly();
  if (monthly()) options('continent', { '': k.all, ...Object.fromEntries([...new Set(rows.map((l) => l.ct))].sort().map((c) => [c, k.continents[c] || c])) }, state.continent);
  if (state.area !== 'RO') {
    const cs = [...new Set(rows.map((l) => l.c))].map((c) => [c, country(c)]).sort((a, b) => a[1].localeCompare(b[1], state.lang));
    options('country', { '': k.allCountries, ...Object.fromEntries(cs) }, state.country);
  }
  $('files').replaceChildren(...info().files.map((f) => el('a', { href: `data/${f}`, download: '', textContent: k.files[f.split('/').pop().replace('.csv', '')] || k.csv })));
  drawLegend(); drawList();
}
// over all lakes: what the colours mean; over one lake: what the lines mean
function drawLegend(lines) {
  $('legend').classList.toggle('lines', Boolean(lines)); const k = t(); const row = (mark, text) => el('span', {}, el('i', { className: mark }), text);
  $('legend').replaceChildren(...(lines ? lines.map(([c, text]) => row(`line ${c}`, text)) : [...form().legend.map((v) => row(`dot ${v}`, k.v[v])), ...(info().atlas ? [row('dot listed', k.atlas.legend)] : [])]));
}
function options(id, map_, value) {
  $(id).replaceChildren(...Object.entries(map_).map(([v, s]) => el('option', { value: v, textContent: s, selected: v === value })));
}

// ---------- one lake ----------
const mercY = (lat) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) * (180 / Math.PI);
// outlines are stored as steps between corners, in units of 0.00001 degrees
const unpack = (g) => g && { type: 'MultiPolygon', coordinates: g.map((polygon) => polygon.map((steps) => {
  const ring = []; let x = 0; let y = 0;
  for (let i = 0; i < steps.length; i += 2) { x += steps[i]; y += steps[i + 1]; ring.push([x / 1e5, y / 1e5]); }
  return ring;
})) };
const polys = (g) => (!g ? [] : g.type === 'Polygon' ? [g.coordinates] : g.coordinates);

function ringsPicture(lake) {
  const [x0, y0, x1, y1] = lake.box; const top = mercY(y1); const bottom = mercY(y0);
  const pad = Math.max(x1 - x0, top - bottom) * 0.05;
  const w = x1 - x0 + 2 * pad; const h = top - bottom + 2 * pad; const k = 1000 / w;
  const s = svg('svg', { viewBox: `0 0 1000 ${Math.min(1400, h * k).toFixed(0)}`, class: 'rings', role: 'img', 'aria-label': t().rings });
  const path = (g) => polys(g).map((p) => p.map((r) => `M${r.map(([x, y]) => `${((x - x0 + pad) * k).toFixed(1)} ${((top + pad - mercY(y)) * k).toFixed(1)}`).join('L')}Z`).join('')).join('');
  const d = lake.rings.map(path);
  const fill = s.appendChild(svg('path', { fill: '#1f6f9f', 'fill-opacity': '.45', 'fill-rule': 'evenodd' }));
  d.forEach((p, i) => { if (p) s.append(svg('path', { d: p, fill: 'none', stroke: '#12303a', 'stroke-width': 0.8, 'stroke-opacity': 0.4 })); });
  const first = d.find(Boolean); if (first) s.append(svg('path', { d: first, fill: 'none', stroke: '#c2255c', 'stroke-width': 2.2 }));
  return { s, set: (i) => { fill.setAttribute('d', d[i] || ''); } };
}

function longChart(past) {
  const W = 396; const H = 170; const base = 146; const left = 38; const first = YEARS[YEARS.length - 1] - past.length + 1;
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': t().past });
  const max = Math.max(...past.filter((v) => v != null), 1) * 1.05;
  const x = (i) => left + 6 + (i * (W - left - 12)) / (past.length - 1); const y = (v) => base - (v / max) * (base - 10);
  const mag = 10 ** Math.floor(Math.log10(max)); const tick = [0.5, 1, 1.25, 2.5, 5].map((f) => f * mag).find((q) => max / q <= 4);
  for (let v = 0; v <= max; v += tick) {
    s.append(svg('line', { x1: left, x2: W, y1: y(v), y2: y(v), stroke: v ? '#e1e9ea' : '#4d666e' }));
    const e = svg('text', { x: left - 7, y: y(v) + 4, 'text-anchor': 'end' }); e.textContent = n(v, v % 1 ? 1 : 0); s.append(e);
  }
  for (let i = 0; i < past.length; i++) if ((first + i) % 10 === 5) { const e = svg('text', { x: x(i), y: base + 17, 'text-anchor': 'middle' }); e.textContent = first + i; s.append(e); }
  let d = ''; let pen = 'M'; past.forEach((v, i) => { if (v == null) { pen = 'M'; return; } d += `${pen}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; pen = 'L'; });
  s.append(svg('path', { d, fill: 'none', stroke: '#1f6f9f', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  const low = past.reduce((a, v, i) => (v != null && (a < 0 || v < past[a]) ? i : a), -1);
  s.append(svg('circle', { cx: x(low), cy: y(past[low]), r: 5, fill: '#c2255c', stroke: '#fff', 'stroke-width': 2 }));
  const mark = s.appendChild(svg('line', { y1: 8, y2: base, stroke: '#12303a', visibility: 'hidden' }));
  const hit = s.appendChild(svg('rect', { x: left, y: 0, width: W - left, height: H, fill: 'transparent' }));
  hit.onpointermove = (e) => { const b = s.getBoundingClientRect(); const i = Math.max(0, Math.min(past.length - 1, Math.round((((e.clientX - b.left) * W) / b.width - left - 6) / ((W - left - 12) / (past.length - 1)))));
    mark.setAttribute('x1', x(i)); mark.setAttribute('x2', x(i)); mark.setAttribute('visibility', 'visible'); tip(e, `${first + i}`, past[i] == null ? t().noImage : `${n(past[i])} ha`); };
  hit.onpointerleave = () => { mark.setAttribute('visibility', 'hidden'); $('tip').hidden = true; };
  return s;
}

// one satellite image is about 110 km wide, so of the largest lakes only the 20 km around a point in the middle are shown
const tooWide = ([x0, y0, x1, y1]) => Math.max((x1 - x0) * Math.cos((y0 * Math.PI) / 180), y1 - y0) > 0.3;
const photo = (lake, i, spot) => picture(lake, lake.pics[i], spot);
// `wide`: for the map, with more land around the lake and as many pixels as the satellite saw
function picture(lake, id, spot, wide) {
  if (!id || (wide && tooWide(lake.box))) return null;
  let [x0, y0, x1, y1] = lake.box; const m = Math.cos(((y0 + y1) / 2) * Math.PI / 180);
  if (tooWide(lake.box)) [x0, y0, x1, y1] = [spot.x - 0.07 / m, spot.y - 0.07, spot.x + 0.07 / m, spot.y + 0.07];
  let w = (x1 - x0) * m; let h = y1 - y0; const pad = Math.max(w, h) * (wide ? 0.45 : 0.18); w += 2 * pad; h += 2 * pad;
  if (w / h > 1.5) h = w / 1.5; if (h / w > (wide ? 0.7 : 1.1)) w = h / (wide ? 0.7 : 1.1);
  const cx = (x0 + x1) / 2; const cy = (y0 + y1) / 2;
  const px = wide ? Math.round(Math.max(600, Math.min(1400, w * 11132))) : 800; const py = Math.round((px * h) / w);
  const edges = [cx - w / m / 2, cy - h / 2, cx + w / m / 2, cy + h / 2]; const box = edges.map((v) => v.toFixed(5)).join(','); const [W, S, E, N] = edges;
  return { corners: [[W, N], [E, N], [E, S], [W, S]], ratio: `${px}/${py}`, url: `https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/${box}/${px}x${py}.jpg?collection=sentinel-2-l2a&item=${id}&assets=visual&asset_bidx=visual%7C1,2,3&nodata=0` };
}

function photos(lake, spot) {
  const first = lake.pics.findIndex(Boolean); if (first < 0) return null;
  const a = photo(lake, first, spot);
  const old = el('img', { alt: '', draggable: false }); const now = el('img', { alt: '', className: 'now', draggable: false });
  const wait = el('div', { className: 'wait', textContent: t().loading });
  const b = el('span', { className: 'tag b' });
  const box = el('div', { className: 'pair' }, wait, old, now, el('span', { className: 'tag a', textContent: YEARS[first] }), b);
  box.style.aspectRatio = a.ratio;
  const slider = el('input', { type: 'range', min: 0, max: 100, value: 50 }); slider.setAttribute('aria-label', t().slide);
  const cut = (v) => { slider.value = v; box.style.setProperty('--cut', `${v}%`); };
  slider.oninput = () => cut(slider.value);
  const drag = (e) => { if (e.type === 'pointerdown' || e.buttons) { const r = box.getBoundingClientRect(); cut(Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100))); } };
  box.onpointerdown = (e) => { box.setPointerCapture(e.pointerId); drag(e); }; box.onpointermove = drag;
  const fail = () => { wait.textContent = t().noPhoto; old.hidden = now.hidden = true; };
  old.onerror = fail; now.onerror = fail; now.onload = () => { now.hidden = false; };
  old.src = a.url;
  let timer;
  return { nodes: [el('h2', { textContent: t().photos }), box, slider, ...(tooWide(lake.box) ? [el('p', { className: 'note', textContent: t().partOnly })] : [])], set: (i) => {
    clearTimeout(timer);
    timer = setTimeout(() => { const p = photo(lake, i, spot); now.hidden = true; b.textContent = p ? YEARS[i] : `${YEARS[i]}: ${t().noImage}`; if (p) now.src = p.url; }, 250);
  } };
}

// "first" and "last" are the first and last three summers with an area; clouds can make them other years than one expects
function windows(l) {
  const seen = YEARS.filter((_, i) => l.a[i] != null);
  const name = (y) => (y[y.length - 1] - y[0] === y.length - 1 ? `${y[0]}\u2060–\u2060${y[y.length - 1]}` : t().and(y));
  return { from: name(seen.slice(0, 3)), to: name(seen.slice(-3)) };
}
const summers = (l) => l.a.filter((v) => v != null).length;
// the verdict in a few words, with the years behind it
function verdict(l) {
  const k = t(); const c = monthly() ? basisRange(l) : [summers(l)];
  return c ? `${k.v[l.v]} (${k.over[info().period](...c)})` : k.v[l.v];
}
function sentences(l) {
  const k = t(); const pct = l.f > 0 ? Math.round((100 * Math.abs(l.l - l.f)) / l.f) : null;
  const v = { f: n(l.f), l: n(l.l), u: n(l.u), pct, ...windows(l) };
  // the trend and the simple before/after can disagree when single years jump; then only state the averages
  const agrees = pct && pct >= 1 && pct < 1000 && (l.v === 'shrinking') === (l.l < l.f);
  const main = (l.v === 'shrinking' || l.v === 'growing') && !agrees ? k.from0(v) : k.say[l.v](v);
  const why = [];
  if (l.rec) why.push(k.rec(l.rec));
  if (l.dry.length) why.push(k.dry(l.dry));
  if (l.v === 'shrinking' && l.g != null) why.push(k.green[l.g > 0.6 ? 'plants' : l.g > 0.25 ? 'mixed' : 'bare']);
  if (l.k) why.push(k.managed[l.k]);
  else if (l.v === 'shrinking' && l.l < 0.1 * l.f) why.push(k.gone);
  if (l.v !== 'stable' && l.md && l.ma < 0.9 * Math.min(...l.a.filter((x) => x != null))) why.push(k.low(n(l.ma), l.md));
  return [main, k.basis(summers(l), YEARS[0], YEARS[YEARS.length - 1]), why.join(' ')];
}

async function openLake(l) {
  const box = $('lake'); const k = t();
  state.id = l.id;
  if (monthly()) { openMonthly(l); return; }
  let lake;
  try { lake = await (await fetch(`data/lakes/${l.id}.json`)).json(); } catch { $('count').textContent = k.loadFail; return; }
  if (state.id !== l.id) return;
  // a number means: same shoreline as in that earlier summer
  lake.rings = lake.rings.map((r) => (typeof r === 'number' ? r : unpack(r))).map((r, i, all) => (typeof r === 'number' ? all[r] : r))
    .map((r, i) => (l.a[i] == null ? null : r)); // too few clear images for an area means too few for a shoreline
  current = lake;
  const [main, years, why] = sentences(l);
  const rings = ringsPicture(lake); const pics = photos(lake, l);
  const area = (i) => (l.a[i] == null ? k.noImage : `${n(l.a[i])} ha`);
  const set = (i) => {
    remember(YEARS[i]); rings.set(i); bar.set(i); pics?.set(i); showRing(i);
    return showPhoto(lake, lake.pics[i], l);
  };
  box.replaceChildren(...heading(l),
    el('p', { className: 'say', textContent: main }), el('p', { className: 'basis', textContent: years }), ...(why ? [el('p', { className: 'why', textContent: why })] : []),
    el('h2', { textContent: k.rings }), rings.s, el('p', { className: 'note', textContent: k.ringsNote }),
    ...(pics ? pics.nodes : []),
    ...(lake.past ? [el('h2', { textContent: k.past }), longChart(lake.past), el('p', { className: 'note', textContent: k.pastNote })] : []),
    el('details', {}, el('summary', { textContent: k.table }), el('table', {}, el('tr', {}, el('th', { textContent: k.y, scope: 'col' }), el('th', { textContent: k.ha, scope: 'col' })),
      ...YEARS.map((y, i) => el('tr', {}, el('td', { textContent: y }), el('td', { textContent: l.a[i] == null ? k.noImage : fmt(state.lang, l.a[i], 1) }))))));
  openBar({ values: l.a, heads: YEARS.map(String), years: YEARS.map((y) => `’${String(y).slice(2)}`), name: k.year, area, say: (i) => [`${YEARS[i]}`, area(i)], pick: set, soon: (i) => fetchSoon(lake, lake.pics[i], l) });
  const first = lake.rings.findIndex(Boolean); drawLegend([['now', k.key.now], ...(first < 0 ? [] : [['first', k.key.first(YEARS[first])]])]);
  const asked = YEARS.indexOf(+state.period);
  reveal(l, lake.box); set(asked < 0 ? lastSeen(l) : asked);
}
const heading = (l, none) => [el('button', { type: 'button', className: 'back', textContent: t().back, onclick: () => { location.hash = state.area; } }), el('h1', { textContent: l.n || none || title(l) }), el('span', { className: 'where', textContent: where(l) })];
// the address always names the lake and the period on screen, so it can be shared
function remember(p) { state.period = String(p); history.replaceState(null, '', `#${state.area}/${state.id}/${p}`); }
function reveal(l, box, none) {
  hideDot(l.id); $('overview').hidden = true; $('lake').hidden = false; $('panel').scrollTop = 0; document.title = `${l.n || none || title(l)} | Luciu`;
  if (!mapReady) return;
  const fit = (animate) => map.fitBounds([[box[0], box[1]], [box[2], box[3]]], { padding: more(), maxZoom: 15, animate });
  frame = () => { if (info().atlas) map.setPadding(room()); fit(false); }; fit(arrived && !still());
}
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
// what the floating parts leave free of the map
function room() {
  if (innerWidth <= 860) return { top: 70, right: 24, bottom: bar ? 50 : 24, left: 24 };
  return { top: 36, right: 48, bottom: bar ? $('dock').offsetHeight + 66 : 48, left: $('panel').getBoundingClientRect().right + 36 };
}
// the globe keeps a padding of its own; a lake needs only what is missing from it
const more = () => { const a = room(); const has = map.getPadding(); return Object.fromEntries(Object.entries(a).map(([k, v]) => [k, Math.max(0, v - (has[k] || 0))])); };
function openBar(what, monthlyLake) {
  closeBar(); bar = dock({ ...what, words: t().bar }); $('dock').replaceChildren(...bar.nodes); $('dock').classList.toggle('monthly', Boolean(monthlyLake)); $('dock').hidden = false;
}
function closeBar() { bar?.stop(); bar = null; $('dock').hidden = true; $('tip').hidden = true; hidePhoto(); forget(); }

function openMonthly(l) {
  const asked = l.a.findIndex((_, i) => period(l, i) === state.period);
  const p = panel(l, { k: t(), n, lang: state.lang, picture: (lake, id) => picture(lake, id, l), chosen: (i) => { remember(period(l, i)); bar.set(i); return showPhoto(l, l.pics[i], l); } });
  openBar({ ...p.bar, soon: (i) => fetchSoon(l, l.pics[i], l) }, true); drawLegend(l.o ? [['first', t().key.known]] : []);
  current = null; $('lake').replaceChildren(...heading(l), ...p.nodes);
  reveal(l, l.box); p.set(asked < 0 ? lastSeen(l) : asked);
  if (mapReady) { map.getSource('ring').setData(empty); map.getSource('first').setData(feature(unpack(l.o))); }
}
/* A lake that is only in the catalogue: where it is and how large it was drawn. It has no measurements, and the page says so. */
async function openListed(id, place) {
  const [lat, lon] = place.slice(1).split(',').map(Number); const k = t().atlas; state.id = id;
  let l = null; try { if (Number.isFinite(lat) && Math.abs(lat) <= 85 && Math.abs(lon) <= 180) l = await atlas.lake(id, lon, lat); } catch { $('count').textContent = t().loadFail; }
  if (state.id !== id) return;
  if (!l) { closeLake(); return; }
  if (l.in) { location.hash = `${l.in}/${id}`; return; }
  const r = Math.max(0.005, (Math.sqrt(l.u / 100 / Math.PI) / 111) * 2.2); const w = r / Math.cos((l.y * Math.PI) / 180);
  const box = [l.x - w, l.y - r, l.x + w, l.y + r]; current = null; closeBar(); drawLegend([]);
  $('lake').replaceChildren(...heading(l, k.unnamed), el('p', { className: 'say', textContent: k.say(n(l.u)) }), el('p', { className: 'why', textContent: `${k.why}${l.n ? '' : ` ${k.label}`}` }),
    ...(l.u <= 3e5 ? [el('h2', { textContent: k.how }), el('p', { className: 'why', textContent: k.howText }), el('pre', { textContent: `pip install luciu\nluciu --box ${box.map((v) => v.toFixed(3)).join(' ')}` })] : []),
    el('p', { className: 'note' }, el('a', { href: `https://www.openstreetmap.org/#map=13/${l.y.toFixed(4)}/${l.x.toFixed(4)}`, textContent: k.osm })));
  reveal(l, box, k.unnamed);
  if (mapReady) { map.getSource('ring').setData(empty); map.getSource('first').setData(feature({ type: 'Point', coordinates: [l.x, l.y] })); }
}
function closeLake() {
  state.id = null; state.period = ''; current = null; closeBar(); drawLegend(); hideDot(null); $('lake').hidden = true; $('overview').hidden = false; document.title = t().title;
  if (mapReady) { map.getSource('ring').setData(empty); map.getSource('first').setData(empty); }
}

// ---------- map ----------
const empty = { type: 'FeatureCollection', features: [] };
const feature = (g, p = {}) => ({ type: 'Feature', geometry: g, properties: p });
const points = (rows) => ({ type: 'FeatureCollection', features: rows.map((l) => feature({ type: 'Point', coordinates: [l.x, l.y] }, { id: l.id, v: l.v, u: l.u, w: pale(l.v) || l.v === 'stable' ? 0 : 1 })) });
function showRing(i) {
  if (!mapReady || !current) return;
  map.getSource('ring').setData(current.rings[i] ? feature(current.rings[i]) : empty);
  const f = current.rings.find(Boolean); map.getSource('first').setData(f ? feature(f) : empty);
}

// The image the chosen summer or month was measured from, laid over the background. Resolves when it is on screen, or is not going to be.
let shown = null; let asked = 0; let layers = 0;
function hidePhoto() { asked++; if (shown) fade(shown); shown = null; }
function fade(id) { if (map.getLayer(id)) map.setPaintProperty(id, 'raster-opacity', 0); setTimeout(() => { if (map.getLayer(id)) { map.removeLayer(id); map.removeSource(id); } }, 600); }
async function showPhoto(lake, id, spot) {
  const mine = ++asked; const k = t().shot; const words_ = bar; if (!mapReady) return;
  const p = picture(lake, id, spot, true);
  if (!p) { hidePhoto(); words_.status(k.background); return; }
  words_.status(k.loading); await new Promise((ok) => { setTimeout(ok, 180); }); if (mine !== asked) return; // moved on meanwhile
  let url; try { url = await soft(p.url); } catch { if (mine === asked) { hidePhoto(); words_.status(k.failed); } return; }
  if (mine !== asked) return;
  const name = `photo${++layers}`; const before = shown; shown = name;
  map.addSource(name, { type: 'image', url, coordinates: p.corners });
  map.addLayer({ id: name, type: 'raster', source: name, paint: { 'raster-opacity': 0, 'raster-opacity-transition': { duration: still() ? 0 : 450 }, 'raster-fade-duration': 0 } }, 'ring');
  await new Promise((ok) => { const done = () => { if (map.getSource(name) && !map.isSourceLoaded(name)) return; map.off('sourcedata', done); ok(); }; map.on('sourcedata', done); setTimeout(ok, 3000); });
  if (map.getLayer(name) && shown === name) map.setPaintProperty(name, 'raster-opacity', 1);
  if (before) setTimeout(() => fade(before), still() ? 0 : 450); // the old one goes only once the new one covers it
  if (mine === asked) words_.status(k.from(id.match(/_(\d{8})T/)?.[1]));
}
const fetchSoon = (lake, id, spot) => { const p = picture(lake, id, spot, true); if (p) soft(p.url).catch(() => {}); };
const point = (id) => { if (mapReady) map.setFilter('hot', ['==', ['get', 'id'], id ?? -1]); };

const placeName = () => ['coalesce', ['get', `name:${state.lang}`], ['get', 'name:latin'], ['get', 'name']];
const MOSAIC = { type: 'raster', tiles: ['https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg'], tileSize: 256, maxzoom: 14,
  attribution: '<a href="https://cloudless.eox.at">EOxCloudless</a> by <a href="https://eox.at">EOX</a> (modified Copernicus Sentinel data 2016, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>)' };
// Only names and borders are kept from the drawn map; the land and the water are the satellite's.
async function baseStyle() {
  let s = { version: 8, sources: {}, layers: [] };
  try {
    s = await (await fetch('https://tiles.openfreemap.org/styles/positron', { signal: AbortSignal.timeout(6000) })).json();
    s.layers = s.layers.filter((l) => /^(label_|water_name|boundary_[23]$)/.test(l.id));
    for (const l of s.layers) {
      if (l.type === 'line') { Object.assign(l.paint, { 'line-color': '#ffffff', 'line-opacity': l.id === 'boundary_2' ? 0.6 : 0.16 }); continue; }
      delete l.layout['icon-image']; l.layout['text-field'] = placeName();
      Object.assign(l.paint, { 'text-color': l.id.startsWith('water') ? '#bfe6f5' : '#ffffff', 'text-halo-color': 'rgba(6,24,30,.8)', 'text-halo-width': 1.3, 'text-halo-blur': 0.4 });
    }
  } catch { /* without names, the image and the lakes still show */ }
  s.sources.mosaic = MOSAIC;
  s.layers.unshift({ id: 'ground', type: 'background', paint: { 'background-color': '#12333c' } }, { id: 'mosaic', type: 'raster', source: 'mosaic', paint: { 'raster-brightness-min': 0.05, 'raster-saturation': 0.08, 'raster-contrast': 0.06 } });
  return s;
}

async function startMap() {
  if (maplibregl.setWorkerUrl) maplibregl.setWorkerUrl(new URL('./vendor/maplibre-gl-worker.mjs', import.meta.url).href);
  map = new maplibregl.Map({ container: 'map', style: await baseStyle(), bounds: info().view, fitBoundsOptions: { padding: room() }, attributionControl: false, dragRotate: false, maxZoom: 16 });
  const credit = new maplibregl.AttributionControl({ compact: true, customAttribution: 'HydroLAKES' });
  map.addControl(credit);
  // in the narrow layout the open credit line would cover the legend; it stays one tap away
  const narrow = matchMedia('(max-width: 860px)'); const fold = () => { if (narrow.matches) map.getContainer().querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show'); };
  map.once('load', fold); narrow.addEventListener('change', fold);
  map.on('movestart', (e) => { if (e.originalEvent) frame = null; });
  let settle; map.on('resize', () => { clearTimeout(settle); settle = setTimeout(() => frame?.(), 150); });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  map.touchZoomRotate.disableRotation();
  const again = {}; // a background tile that came broken is asked for twice more
  map.on('error', (e) => { const c = e.tile?.tileID.canonical; if (!c || e.sourceId !== 'mosaic') { console.warn(e.error); return; }
    const key = `${c.z}/${c.x}/${c.y}`; again[key] = (again[key] || 0) + 1; if (again[key] < 3) setTimeout(() => map.refreshTiles('mosaic', [c]), 1500 * again[key]); });
  await new Promise((ok) => { map.once('style.load', ok); }); // not 'load': lakes must show even when background tiles are slow
  maplibregl.addProtocol('luciu', async ({ url }) => { const [z, x, y] = url.slice(8).split('/').map(Number); return { data: await atlas.tile(z, x, y) }; });
  map.addSource('atlas', { type: 'vector', tiles: ['luciu://{z}/{x}/{y}'], minzoom: 0, maxzoom: 7 });
  const wide = (k) => ['*', k, ['+', 1, ['/', ['get', 's'], 9]]]; // `s` is 8 for 10 hectares and 32 for 100 km2
  map.addLayer({ id: 'atlas', type: 'circle', source: 'atlas', 'source-layer': 'lakes', layout: { visibility: 'none' }, paint: { 'circle-color': '#b4ccd3',
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 1, wide(0.25), 5, wide(0.5), 8, wide(1.1), 12, wide(2.2)], 'circle-opacity': 0.55, 'circle-stroke-width': 0 } });
  for (const s of ['first', 'ring', 'lakes']) map.addSource(s, { type: 'geojson', data: empty });
  map.addLayer({ id: 'ring', type: 'fill', source: 'ring', paint: { 'fill-color': '#62c8f2', 'fill-opacity': 0.24 } });
  map.addLayer({ id: 'ringLine', type: 'line', source: 'ring', paint: { 'line-color': '#62c8f2', 'line-width': 2 } });
  map.addLayer({ id: 'spot', type: 'circle', source: 'first', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 14, 'circle-color': 'transparent', 'circle-stroke-color': '#ff6690', 'circle-stroke-width': 3 } });
  map.addLayer({ id: 'firstEdge', type: 'line', source: 'first', paint: { 'line-color': '#06181e', 'line-width': 5.5, 'line-opacity': 0.5 } });
  map.addLayer({ id: 'first', type: 'line', source: 'first', paint: { 'line-color': '#ff6690', 'line-width': 2.6 } });
  const r = (k) => ['max', ['case', ['in', ['get', 'v'], ['literal', FORM.month.shows]], 6, 2.2], ['min', 22, ['*', k, ['^', ['get', 'u'], 0.32]]]];
  map.addLayer({ id: 'lakes', type: 'circle', source: 'lakes', layout: { 'circle-sort-key': ['get', 'w'] }, paint: {
    'circle-color': ['match', ['get', 'v'], ...Object.entries(ON_MAP).flat(), ON_MAP.uncertain],
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, r(0.3), 7, r(1), 11, r(1.6)],
    'circle-opacity': ['interpolate', ['linear'], ['zoom'], 10, 0.92, 12.5, 0],
    'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 10, 1, 12.5, 0],
    'circle-stroke-width': ['match', ['get', 'v'], ['uncertain', 'unjudged'], 1.2, 0.8],
    'circle-stroke-color': ['match', ['get', 'v'], ['uncertain', 'unjudged'], '#ffffff', 'rgba(6,24,30,.7)'] } });
  map.addLayer({ id: 'hot', type: 'circle', source: 'lakes', filter: ['==', ['get', 'id'], -1], paint: { 'circle-color': 'transparent', 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2.5,
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, ['+', 6, r(0.3)], 7, ['+', 6, r(1)], 11, ['+', 6, r(1.6)]] } });
  const find = (e) => data[state.area].find((l) => l.id === e.features[0].properties.id);
  map.on('mousemove', 'lakes', (e) => { map.getCanvas().style.cursor = 'pointer'; const l = find(e); if (l) tip(e.originalEvent, title(l), `${verdict(l)}, ${n(monthly() ? l.u : l.l)} ha`); });
  map.on('mouseleave', 'lakes', () => { map.getCanvas().style.cursor = ''; $('tip').hidden = true; });
  map.on('click', 'lakes', (e) => { const l = find(e); if (l) location.hash = `${state.area}/${l.id}`; });
  // the small grey dots give way to the measured lakes drawn over them, and are easier to hit than they are large
  const near = (e) => { if (!info().atlas || map.queryRenderedFeatures(e.point, { layers: ['lakes'] }).length) return null;
    const { x, y } = e.point; const all = map.queryRenderedFeatures([[x - 4, y - 4], [x + 4, y + 4]], { layers: ['atlas'] });
    const far = (f) => { const p = map.project(f.geometry.coordinates); return Math.hypot(p.x - x, p.y - y); };
    return all.sort((a, b) => far(a) - far(b))[0]; };
  map.on('mousemove', (e) => { if (!info().atlas) return; const f = near(e); if (f) { map.getCanvas().style.cursor = 'pointer'; tip(e.originalEvent, t().atlas.legend, `${n(atlas.hectares(1000 * f.properties.s + 500))} ha`); }
    else if (!map.queryRenderedFeatures(e.point, { layers: ['lakes'] }).length) { map.getCanvas().style.cursor = ''; $('tip').hidden = true; } });
  map.on('click', (e) => { const f = near(e); if (f) { const [x, y] = f.geometry.coordinates; location.hash = address({ id: f.id, x, y }); } });
  mapReady = true; showAtlas();
}

const showAtlas = () => { if (mapReady) { map.setLayoutProperty('atlas', 'visibility', info().atlas ? 'visible' : 'none'); map.setProjection({ type: info().atlas ? 'globe' : 'mercator' }); } };
function showAll() {
  frame = showAll;
  const p = room(); map.setPadding(info().atlas ? p : { top: 0, right: 0, bottom: 0, left: 0 }); if (!info().atlas) { map.fitBounds(info().view, { padding: p, animate: false }); return; }
  // the world is a globe as large as the free part of the map, turned to where most measured lakes are
  const box = map.getContainer(); const w = box.clientWidth - p.left - p.right; const h = box.clientHeight - p.top - p.bottom; const lat = 24;
  map.jumpTo({ center: [22, lat], zoom: Math.log2((Math.min(w, h) * Math.PI) / 512 / Math.cos((lat * Math.PI) / 180)) });
}
// the dot of the lake on screen would hide its water
const hideDot = (id) => { if (mapReady) map.setFilter('lakes', id == null ? null : ['!=', ['get', 'id'], id]); };

// ---------- start ----------
function words() {
  const k = t(); document.documentElement.lang = state.lang; document.title = k.title;
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = k[e.dataset.t];
  for (const e of document.querySelectorAll('[data-t-label]')) e.setAttribute('aria-label', k[e.dataset.tLabel]);
  $('lang').textContent = k.otherLang; $('howText').innerHTML = HOW[state.lang];
}
async function route() {
  const [area, id, when = ''] = location.hash.slice(1).split('/');
  const next = site.areas[area] ? area : 'RO'; const moved = next !== state.area || !data[next];
  if (next !== state.area) { state.area = next; state.country = state.continent = ''; state.limit = 100; if (!form().shows.includes(state.show)) state.show = form().start; if (!form().sorts.includes(state.sort)) [state.sort] = form().sorts; }
  state.period = when; YEARS = Array.from({ length: info().years[1] - info().years[0] + 1 }, (_, i) => info().years[0] + i);
  for (const b of document.querySelectorAll('[data-area]')) b.setAttribute('aria-pressed', b.dataset.area === state.area);
  try { await load(state.area); } catch { $('headline').textContent = t().loadFail; return; }
  drawOverview(); showAtlas();
  if (id && when.startsWith('@') && info().atlas && !data[state.area].some((x) => x.id === +id)) { await openListed(+id, when); return; }
  const l = id && data[state.area].find((x) => x.id === +id);
  if (l) await openLake(l); else { closeLake(); if (mapReady && (moved || !id)) showAll(); }
}
for (const b of document.querySelectorAll('[data-area]')) b.onclick = () => { location.hash = b.dataset.area; };
$('lang').onclick = () => { state.lang = state.lang === 'ro' ? 'en' : 'ro'; localStorage.lang = state.lang; words(); route(); if (mapReady) for (const l of map.getStyle().layers) if (l.layout?.['text-field'] && !l.id.includes('shield')) map.setLayoutProperty(l.id, 'text-field', placeName()); };
$('q').oninput = (e) => { state.q = e.target.value; state.limit = 100; if (state.q && state.show !== 'all') { state.show = 'all'; const s = $('q').selectionStart; drawOverview(); $('q').focus(); $('q').setSelectionRange(s, s); } else drawList(); };
for (const k of ['kind', 'sort', 'country', 'continent']) $(k).onchange = (e) => { state[k] = e.target.value; state.limit = 100; drawList(); };
$('more').onclick = () => { state.limit += 100; drawList(); };
$('openHow').onclick = () => $('how').showModal();
$('how').onclick = (e) => { if (e.target === $('how')) $('how').close(); };
addEventListener('hashchange', () => { $('how').close(); (route)(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && state.id && !$('how').open) location.hash = state.area; });
words();
try { const r = await fetch('data/index.json'); if (!r.ok) throw new Error(r.status); site = await r.json(); } catch (e) { $('headline').textContent = t().loadFail; throw e; }
for (const b of document.querySelectorAll('[data-area]')) b.hidden = !site.areas[b.dataset.area];
await route();
startMap().then(async () => { drawList(); const l = data[state.area].find((x) => x.id === state.id); if (l) openLake(l); else if (state.id) await openListed(state.id, state.period); else showAll(); arrived = true; }).catch((e) => { console.warn(e); });
