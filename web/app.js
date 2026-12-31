import * as maplibregl from './vendor/maplibre-gl.mjs';
import { T, HOW, fmt } from './i18n.js';

const YEARS = Array.from({ length: 11 }, (_, i) => 2016 + i);
const COLOR = { shrinking: '#c2255c', growing: '#1f6f9f', stable: '#7b8c91', uncertain: '#ffffff' };
const VIEW = { RO: [[20.2, 43.5], [29.8, 48.4]], EU: [[-10.5, 34.5], [34.6, 70.2]] };
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const svg = (tag, attrs = {}) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };

const state = { lang: localStorage.lang === 'en' ? 'en' : 'ro', area: 'RO', q: '', show: 'shrinking', kind: 'all', sort: 'ha', country: '', limit: 100, id: null, year: 2026 };
const data = {}; let map; let mapReady = false; let current = null;
const t = () => T[state.lang];
const n = (x, d) => fmt(state.lang, x, d ?? (Math.abs(x) < 10 ? 1 : 0));
const plain = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const title = (l) => l.n || t().unnamed;
const managed = (l) => l.k !== '';
const lost = (l) => l.f - l.l;

async function load(area) {
  if (data[area]) return data[area];
  const r = await fetch(`data/${area}.json`);
  if (!r.ok) throw new Error(r.status);
  const rows = await r.json();
  for (const l of rows) l.s = plain(`${l.n || ''} ${l.near || ''}`);
  return (data[area] = rows);
}

// ---------- list ----------
function visible() {
  const q = plain(state.q.trim());
  const rows = data[state.area].filter((l) => (!q || l.s.includes(q))
    && (state.show === 'all' || (state.show === 'dry' ? l.dry.length : state.show === 'rec' ? l.rec : l.v === state.show))
    && (state.kind === 'all' || managed(l) === (state.kind === 'managed'))
    && (!state.country || l.c === state.country));
  const sign = state.show === 'growing' ? -1 : 1;
  const key = { ha: (l) => -sign * lost(l), pct: (l) => sign * l.ch, size: (l) => -l.u }[state.sort];
  return rows.sort((a, b) => key(a) - key(b));
}

function spark(l) {
  const s = svg('svg', { viewBox: '0 0 78 28', class: 'spark', 'aria-hidden': 'true' });
  const max = Math.max(...l.a.filter((v) => v != null));
  l.a.forEach((v, i) => { if (v != null) { const h = Math.max(1, (26 * v) / max); s.append(svg('rect', { x: i * 7.1, y: 28 - h, width: 5.1, height: h, fill: i > 7 && l.v !== 'uncertain' ? COLOR[l.v] : '#9fb3b9' })); } });
  return s;
}
const signed = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + n(Math.abs(x));

function drawList() {
  const rows = visible();
  $('count').textContent = t().count(rows.length);
  $('list').replaceChildren(...rows.slice(0, state.limit).map((l) => {
    const where = [l.near && t().near(l.near), t().kind[l.k], state.area === 'EU' && country(l.c)].filter(Boolean).join(', ');
    const b = el('button', { type: 'button', onclick: () => { location.hash = `${state.area}/${l.id}`; } },
      el('span', {}, el('span', { className: 'name', textContent: title(l) }), el('span', { className: 'where', textContent: where })),
      spark(l), el('span', { className: 'delta' }, `${signed(l.l - l.f)} ha`, el('small', { textContent: `${n(l.l)} ha` })));
    return el('li', {}, b);
  }));
  $('more').hidden = rows.length <= state.limit;
  if (mapReady) map.getSource('lakes').setData(points(rows));
}
const country = (c) => new Intl.DisplayNames([state.lang], { type: 'region' }).of(c);

function drawOverview() {
  const rows = data[state.area]; const k = t();
  const by = (v) => rows.filter((l) => l.v === v).length;
  const dry = rows.filter((l) => l.dry.length).length;
  $('headline').textContent = k.headline(by('shrinking'), rows.length, state.area === 'EU');
  $('lead').textContent = k.lead(rows.length, by('growing'), dry, k.size[state.area], rows.filter((l) => l.v === 'shrinking' && l.g > 0.6).length);
  $('q').placeholder = k.search; $('q').value = state.q;
  $('kinds').replaceChildren(...['all', 'shrinking', 'growing', 'stable', 'uncertain', 'dry', ...(state.area === 'RO' ? ['rec'] : [])].map((v) => {
    const b = el('button', { type: 'button', onclick: () => { state.show = v; state.limit = 100; drawOverview(); } });
    b.setAttribute('aria-pressed', state.show === v);
    if (v !== 'all') b.append(el('span', { className: `dot ${v}` }));
    b.append(v === 'all' ? k.kinds.all : k.v[v]);
    return b;
  }));
  options('kind', k.kinds, state.kind); options('sort', k.sorts, state.sort);
  $('countryBox').hidden = state.area === 'RO';
  if (state.area === 'EU') {
    const cs = [...new Set(rows.map((l) => l.c))].map((c) => [c, country(c)]).sort((a, b) => a[1].localeCompare(b[1], state.lang));
    options('country', { '': k.allCountries, ...Object.fromEntries(cs) }, state.country);
  }
  $('csv').href = `data/${state.area}.csv`;
  $('legend').replaceChildren(...['shrinking', 'growing', 'stable', 'uncertain'].map((v) => el('span', {}, el('i', { className: `dot ${v}` }), k.v[v])));
  drawList();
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

function chart(l, pick) {
  const W = 396; const H = 190; const base = 162; const left = 38; const step = (W - left) / 11;
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': t().chart });
  const max = Math.max(...l.a.filter((v) => v != null), 1);
  const mag = 10 ** Math.floor(Math.log10(max)); const tick = [1, 2, 2.5, 5, 10].map((f) => (f * mag) / 2).find((x) => max / x <= 4) || mag * 5;
  const y = (v) => base - (v / (max * 1.05)) * (base - 12);
  for (let v = 0; v <= max * 1.05; v += tick) {
    s.append(svg('line', { x1: left, x2: W, y1: y(v), y2: y(v), stroke: v ? '#e1e9ea' : '#4d666e' }));
    const x = svg('text', { x: left - 7, y: y(v) + 4, 'text-anchor': 'end' }); x.textContent = n(v, v < 10 && v % 1 ? 1 : 0); s.append(x);
  }
  const bars = l.a.map((v, i) => {
    const x = left + i * step + 4; const w = step - 8; const h = v == null ? 0 : Math.max(1.5, base - y(v));
    const hit = svg('rect', { class: 'hit', x: left + i * step, y: 0, width: step, height: H });
    const r = Math.min(3, h);
    const bar = svg('path', { d: `M${x} ${base}v${-(h - r)}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}v${h - r}z`, 'pointer-events': 'none' });
    const lab = svg('text', { x: x + w / 2, y: base + 17, 'text-anchor': 'middle', 'pointer-events': 'none' }); lab.textContent = `’${String(YEARS[i]).slice(2)}`;
    hit.onclick = () => pick(i);
    hit.onpointermove = (e) => tip(e, `${YEARS[i]}`, v == null ? t().noImage : `${n(v)} ha`);
    hit.onpointerleave = () => { $('tip').hidden = true; };
    s.append(hit); if (v != null) s.append(bar); s.append(lab);
    return bar;
  });
  return { s, set: (i) => bars.forEach((b, j) => b.setAttribute('fill', j === i ? '#c2255c' : '#8fb7cd')) };
}

function longChart(past) {
  const W = 396; const H = 170; const base = 146; const left = 38; const first = 2026 - past.length + 1;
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
function photo(lake, i, spot) {
  const id = lake.pics[i]; if (!id) return null;
  let [x0, y0, x1, y1] = lake.box; const m = Math.cos(((y0 + y1) / 2) * Math.PI / 180);
  if (tooWide(lake.box)) [x0, y0, x1, y1] = [spot.x - 0.07 / m, spot.y - 0.07, spot.x + 0.07 / m, spot.y + 0.07];
  let w = (x1 - x0) * m; let h = y1 - y0; const pad = Math.max(w, h) * 0.18; w += 2 * pad; h += 2 * pad;
  if (w / h > 1.5) h = w / 1.5; if (h / w > 1.1) w = h / 1.1;
  const cx = (x0 + x1) / 2; const cy = (y0 + y1) / 2;
  const px = 800; const py = Math.round((px * h) / w);
  const box = [cx - w / m / 2, cy - h / 2, cx + w / m / 2, cy + h / 2].map((v) => v.toFixed(5)).join(',');
  return { ratio: `${px}/${py}`, url: `https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/${box}/${px}x${py}.jpg?collection=sentinel-2-l2a&item=${id}&assets=visual&asset_bidx=visual%7C1,2,3&nodata=0` };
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

function sentences(l) {
  const k = t(); const pct = l.f > 0 ? Math.round((100 * Math.abs(l.l - l.f)) / l.f) : null;
  const v = { f: n(l.f), l: n(l.l), u: n(l.u), pct };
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
  return [main, why.join(' ')];
}

async function openLake(l) {
  const box = $('lake'); const k = t();
  state.id = l.id;
  let lake;
  try { lake = await (await fetch(`data/lakes/${l.id}.json`)).json(); } catch { $('count').textContent = k.loadFail; return; }
  if (state.id !== l.id) return;
  // a number means: same shoreline as in that earlier summer
  lake.rings = lake.rings.map((r) => (typeof r === 'number' ? r : unpack(r))).map((r, i, all) => (typeof r === 'number' ? all[r] : r));
  current = lake;
  const [main, why] = sentences(l);
  const rings = ringsPicture(lake); const pics = photos(lake, l);
  const out = el('output'); const ha = el('strong');
  const range = el('input', { type: 'range', min: 0, max: 10, step: 1 }); range.setAttribute('aria-label', k.year);
  const ch = chart(l, (i) => set(i));
  const set = (i) => {
    state.year = YEARS[i]; range.value = i; out.textContent = YEARS[i]; range.setAttribute('aria-valuetext', YEARS[i]);
    ha.textContent = l.a[i] == null ? k.noImage : `${n(l.a[i])} ha`;
    rings.set(i); ch.set(i); pics?.set(i); showRing(i);
  };
  range.oninput = () => set(+range.value);
  const where = [l.near && k.near(l.near), k.kind[l.k], state.area === 'EU' && country(l.c)].filter(Boolean).join(', ');
  box.replaceChildren(
    el('button', { type: 'button', className: 'back', textContent: k.back, onclick: () => { location.hash = state.area; } }),
    el('h1', { textContent: title(l) }), el('span', { className: 'where', textContent: where }),
    el('p', { className: 'say', textContent: main }), ...(why ? [el('p', { className: 'why', textContent: why })] : []),
    el('h2', { textContent: k.rings }), rings.s, el('div', { className: 'year' }, out, range, ha), el('p', { className: 'note', textContent: k.ringsNote }),
    ...(pics ? pics.nodes : []), el('h2', { textContent: k.chart }), ch.s,
    ...(lake.past ? [el('h2', { textContent: k.past }), longChart(lake.past), el('p', { className: 'note', textContent: k.pastNote })] : []),
    el('details', {}, el('summary', { textContent: k.table }), el('table', {}, el('tr', {}, el('th', { textContent: k.y, scope: 'col' }), el('th', { textContent: k.ha, scope: 'col' })),
      ...YEARS.map((y, i) => el('tr', {}, el('td', { textContent: y }), el('td', { textContent: l.a[i] == null ? k.noImage : fmt(state.lang, l.a[i], 1) }))))));
  $('overview').hidden = true; box.hidden = false; $('panel').scrollTop = 0;
  document.title = `${title(l)} | Luciu`;
  let last = l.a.length - 1; while (last > 0 && l.a[last] == null) last--;
  set(last);
  if (mapReady) map.fitBounds([[lake.box[0], lake.box[1]], [lake.box[2], lake.box[3]]], { padding: 70, maxZoom: 14, animate: !matchMedia('(prefers-reduced-motion: reduce)').matches });
}
function closeLake() {
  state.id = null; current = null; $('lake').hidden = true; $('overview').hidden = false; document.title = t().title;
  if (mapReady) { map.getSource('ring').setData(empty); map.getSource('first').setData(empty); }
}

// ---------- map ----------
const empty = { type: 'FeatureCollection', features: [] };
const feature = (g, p = {}) => ({ type: 'Feature', geometry: g, properties: p });
const points = (rows) => ({ type: 'FeatureCollection', features: rows.map((l) => feature({ type: 'Point', coordinates: [l.x, l.y] }, { id: l.id, v: l.v, u: l.u, w: l.v === 'uncertain' || l.v === 'stable' ? 0 : 1 })) });
function showRing(i) {
  if (!mapReady || !current) return;
  map.getSource('ring').setData(current.rings[i] ? feature(current.rings[i]) : empty);
  const f = current.rings.find(Boolean); map.getSource('first').setData(f ? feature(f) : empty);
}
function tip(e, head, text) {
  const x = $('tip'); x.replaceChildren(el('b', { textContent: head }), text); x.hidden = false;
  x.style.left = `${Math.min(e.clientX + 14, innerWidth - x.offsetWidth - 8)}px`; x.style.top = `${Math.min(e.clientY + 14, innerHeight - x.offsetHeight - 8)}px`;
}

const placeName = () => ['coalesce', ['get', `name:${state.lang}`], ['get', 'name:latin'], ['get', 'name']];
async function baseStyle() {
  try {
    const r = await fetch('https://tiles.openfreemap.org/styles/positron', { signal: AbortSignal.timeout(6000) });
    const s = await r.json();
    for (const l of s.layers) {
      if (l.type === 'background') l.paint['background-color'] = '#f3f6f5';
      if (l.id.includes('water') && l.type === 'fill') l.paint['fill-color'] = '#cfe0e6';
      if (l.id.includes('waterway') && l.type === 'line') l.paint['line-color'] = '#cfe0e6';
    }
    for (const l of s.layers) if (l.layout?.['text-field'] && !l.id.includes('shield')) l.layout['text-field'] = placeName();
    return s;
  } catch { return { version: 8, sources: {}, layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#eef3f3' } }] }; }
}

async function startMap() {
  if (maplibregl.setWorkerUrl) maplibregl.setWorkerUrl(new URL('./vendor/maplibre-gl-worker.mjs', import.meta.url).href);
  map = new maplibregl.Map({ container: 'map', style: await baseStyle(), bounds: VIEW[state.area], fitBoundsOptions: { padding: 30 }, attributionControl: false, dragRotate: false, maxZoom: 16 });
  const credit = new maplibregl.AttributionControl({ compact: true, customAttribution: 'Copernicus Sentinel-2, HydroLAKES' });
  map.addControl(credit);
  // on a phone the open credit line would sit under the legend; it stays one tap away
  if (innerWidth < 760) map.once('load', () => map.getContainer().querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show'));
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  map.touchZoomRotate.disableRotation();
  await new Promise((ok) => { map.once('style.load', ok); }); // not 'load': lakes must show even when background tiles are slow
  for (const s of ['first', 'ring', 'lakes']) map.addSource(s, { type: 'geojson', data: empty });
  map.addLayer({ id: 'ring', type: 'fill', source: 'ring', paint: { 'fill-color': '#1f6f9f', 'fill-opacity': 0.5 } });
  map.addLayer({ id: 'first', type: 'line', source: 'first', paint: { 'line-color': '#c2255c', 'line-width': 2 } });
  const r = (k) => ['max', 2.2, ['min', 22, ['*', k, ['^', ['get', 'u'], 0.32]]]];
  map.addLayer({ id: 'lakes', type: 'circle', source: 'lakes', layout: { 'circle-sort-key': ['get', 'w'] }, paint: {
    'circle-color': ['match', ['get', 'v'], 'shrinking', COLOR.shrinking, 'growing', COLOR.growing, 'stable', COLOR.stable, COLOR.uncertain],
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, r(0.3), 7, r(1), 11, r(1.6)],
    'circle-opacity': ['interpolate', ['linear'], ['zoom'], 10, 0.82, 12.5, 0],
    'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 10, 1, 12.5, 0],
    'circle-stroke-width': ['case', ['==', ['get', 'v'], 'uncertain'], 1.2, 0.8],
    'circle-stroke-color': ['case', ['==', ['get', 'v'], 'uncertain'], COLOR.stable, '#ffffff'] } });
  const find = (e) => data[state.area].find((l) => l.id === e.features[0].properties.id);
  map.on('mousemove', 'lakes', (e) => { map.getCanvas().style.cursor = 'pointer'; const l = find(e); if (l) tip(e.originalEvent, title(l), `${t().v[l.v]}, ${n(l.l)} ha`); });
  map.on('mouseleave', 'lakes', () => { map.getCanvas().style.cursor = ''; $('tip').hidden = true; });
  map.on('click', 'lakes', (e) => { const l = find(e); if (l) location.hash = `${state.area}/${l.id}`; });
  mapReady = true;
}

// ---------- start ----------
function words() {
  const k = t(); document.documentElement.lang = state.lang; document.title = k.title;
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = k[e.dataset.t];
  for (const e of document.querySelectorAll('[data-t-label]')) e.setAttribute('aria-label', k[e.dataset.tLabel]);
  $('lang').textContent = k.otherLang; $('howText').innerHTML = HOW[state.lang];
}
async function route() {
  const [area, id] = location.hash.slice(1).split('/');
  const next = area === 'EU' ? 'EU' : 'RO'; const moved = next !== state.area || !data[next];
  if (next !== state.area) { state.country = ''; state.limit = 100; if (state.show === 'rec') state.show = 'shrinking'; } // only Romania is measured back to 1985
  state.area = next;
  for (const b of document.querySelectorAll('[data-area]')) b.setAttribute('aria-pressed', b.dataset.area === state.area);
  try { await load(state.area); } catch { $('headline').textContent = t().loadFail; return; }
  drawOverview();
  const l = id && data[state.area].find((x) => x.id === +id);
  if (l) await openLake(l); else { closeLake(); if (mapReady && (moved || !id)) map.fitBounds(VIEW[state.area], { padding: 30, animate: false }); }
}
for (const b of document.querySelectorAll('[data-area]')) b.onclick = () => { location.hash = b.dataset.area; };
$('lang').onclick = () => { state.lang = state.lang === 'ro' ? 'en' : 'ro'; localStorage.lang = state.lang; words(); route(); if (mapReady) for (const l of map.getStyle().layers) if (l.layout?.['text-field'] && !l.id.includes('shield')) map.setLayoutProperty(l.id, 'text-field', placeName()); };
$('q').oninput = (e) => { state.q = e.target.value; state.limit = 100; if (state.q && state.show !== 'all') { state.show = 'all'; const s = $('q').selectionStart; drawOverview(); $('q').focus(); $('q').setSelectionRange(s, s); } else drawList(); };
for (const k of ['kind', 'sort', 'country']) $(k).onchange = (e) => { state[k] = e.target.value; state.limit = 100; drawList(); };
$('more').onclick = () => { state.limit += 100; drawList(); };
$('openHow').onclick = () => $('how').showModal();
$('how').onclick = (e) => { if (e.target === $('how')) $('how').close(); };
addEventListener('hashchange', () => { $('how').close(); (route)(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && state.id && !$('how').open) location.hash = state.area; });
words(); await route();
startMap().then(() => { drawList(); if (state.id) openLake(data[state.area].find((l) => l.id === state.id)); else map.fitBounds(VIEW[state.area], { padding: 30, animate: false }); }).catch((e) => { console.warn(e); });
