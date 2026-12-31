// The page of one lake that is measured every month.
import { el, svg } from './dom.js';
import { INK, SIGN, bars, calendar, months, shade, triangle } from './charts.js';

export const period = (l, i) => `${l.y0 + Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}`;
export const lastSeen = (l) => { for (let i = l.a.length - 1; i >= 0; i--) if (l.a[i] != null) return i; return l.a.length - 1; };
const median = (v) => { const s = [...v].sort((a, b) => a - b); const h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };

// What the same calendar month was like in earlier years. Months seen only once do not count, here as in the verdicts.
export function earlier(l, i) {
  const v = []; for (let j = i - 12; j >= 0; j -= 12) if (l.q[j] === 'g') v.push(l.a[j]);
  return { count: v.length, low: Math.min(...v), high: Math.max(...v), usual: v.length ? median(v) : null };
}

// How many earlier years the verdict of month i rests on; 0 where there is no verdict.
export const basis = (l, i) => (l.e[i] === '-' ? 0 : earlier(l, i).count);
// Fewest and most years behind the verdicts that give the lake its colour on the map: the unusual months, or else all that were judged.
export function basisRange(l) {
  const c = [...l.e].flatMap((e, i) => ((l.v === 'odd' ? e === 'l' || e === 'h' : e === 'n') ? [basis(l, i)] : []));
  return c.length ? [Math.min(...c), Math.max(...c)] : null;
}

// The verdict, what it rests on (empty without a verdict), and the rest.
export function sentences(l, i, k, n) {
  const m = k.month(i % 12); const y = l.y0 + Math.floor(i / 12); const w = k.w;
  if (l.a[i] == null) return [w.none(m, y), '', w.why[l.q[i]]];
  const e = earlier(l, i); const now = n(l.a[i]);
  // outside everything seen before, yet not unusual: too small a change, or a lake that varies a lot
  const beyond = l.a[i] > e.high && now !== n(e.high) ? 'more' : l.a[i] < e.low && now !== n(e.low) ? 'less' : 'n';
  const said = l.e[i] === '-' ? [w.plain(m, y, now), '', l.q[i] === '1' ? w.why['1'] : w.few(m, e.count, l.min)]
    : [w.says[l.e[i] === 'n' ? beyond : l.e[i]](m, y, now), w.basis(e.count, l.min), w.before(n(e.low), n(e.high), n(e.usual))];
  if (l.m[i] >= 3) said[2] += ` ${w.row(l.m[i])}`;
  if (l.e[i] === 'l') said[2] += ` ${w.noCause}`;
  return said;
}

const capital = (s) => s[0].toUpperCase() + s.slice(1);
const key = (mark, text) => el('span', {}, mark, text);
const chip = (draw) => { const s = svg('svg', { viewBox: '0 0 16 16', width: 16, height: 16, 'aria-hidden': 'true' }); s.append(draw); return s; };
const dot = (fill) => chip(svg('circle', { cx: 8, cy: 8, r: 4, fill }));
const sign = (q) => { const g = svg('g'); g.append(svg('rect', { x: 0.5, y: 1.5, width: 15, height: 13, rx: 2, fill: '#fff', stroke: '#c9d6d8' }), svg('text', { x: 8, y: 12, 'text-anchor': 'middle', 'font-size': 11, fill: '#4d666e' }, SIGN[q])); return chip(g); };

/* Returns the nodes and `set(i)`, which shows month i. `ctx`: words k, number format n, `picture(item)` and `chosen(i)`. */
export function panel(l, ctx) {
  const { k, n } = ctx; const w = k.w; let now = 0; let view = 'all'; let shown;
  const name = (i) => `${k.month(i % 12)} ${l.y0 + Math.floor(i / 12)}`;
  const odd = (i) => (l.e[i] === 'l' || l.e[i] === 'h' ? `${w.odd[l.e[i]]} ${w.than(basis(l, i))}` : '');
  const about = (i) => [name(i), [l.a[i] == null ? w.short[l.q[i]] : `${n(l.a[i])} ha`, l.ls[i] != null && `Landsat ${n(l.ls[i])} ha`, odd(i)].filter(Boolean).join(', ')];
  const say = el('p', { className: 'say' }); const why = el('p', { className: 'why' }); const years = el('p', { className: 'basis' }); for (const p of [say, years]) p.setAttribute('aria-live', 'polite');
  const out = el('output'); const ha = el('strong');
  const range = el('input', { type: 'range', min: 0, max: l.a.length - 1, step: 1 }); range.setAttribute('aria-label', w.choose);
  range.oninput = () => set(+range.value);

  const views = el('div', { className: 'switch views', role: 'group' }); views.setAttribute('aria-label', w.view);
  const plot = el('div'); const under = el('div', { className: 'keys' });
  const yearsOf = (i) => Array.from({ length: Math.ceil(l.a.length / 12) }, (_, r) => r * 12 + (i % 12));
  function draw() {
    views.replaceChildren(...['all', 'same', 'year'].map((v) => { const b = el('button', { type: 'button', textContent: v === 'same' ? w.views.same(k.month(now % 12)) : w.views[v], onclick: () => { view = v; draw(); } }); b.setAttribute('aria-pressed', v === view); return b; }));
    const labels = yearsOf(0).map((i) => `’${String(l.y0 + i / 12).slice(2)}`);
    if (view === 'all') shown = months({ values: l.a, second: l.ls, odd: l.e, firstYear: l.y0, title: w.chart, n, say: about, pick: set });
    else if (view === 'same') {
      const at = yearsOf(now);
      shown = bars({ chosen: INK.water, values: at.map((i) => l.a[i] ?? null), odd: at.map((i) => l.e[i]), note: (r) => odd(at[r]), labels, heads: at.map(name), title: w.views.same(k.month(now % 12)), n, missing: (r) => (at[r] < l.a.length ? w.short[l.q[at[r]]] : w.later), pick: (r) => at[r] < l.a.length && set(at[r]) });
    } else shown = bars({ chosen: INK.water, values: l.yr, labels, heads: labels.map((_, r) => `${l.y0 + r}`), title: w.views.year, n, missing: () => w.fewMonths });
    plot.replaceChildren(shown.s);
    under.replaceChildren(...(view === 'all' ? [key(dot(INK.water), 'Sentinel-2'), ...(l.ls.some((v) => v != null) ? [key(dot(INK.second), w.second)] : [])] : view === 'year' ? [el('span', { textContent: w.yearRule })] : []),
      ...(view !== 'year' && /[lh]/.test(l.e) ? [key(chip(svg('path', { d: triangle(8, 12, true), fill: INK.odd })), w.oddKey)] : []));
    mark();
  }
  const mark = () => shown.set(view === 'all' ? now : Math.floor(now / 12));

  const letters = Array.from({ length: 12 }, (_, m) => k.month(m)[0].toUpperCase());
  const grid = calendar({ values: l.a, quality: l.q, odd: l.e, firstYear: l.y0, letters, title: w.grid, say: about, pick: set });
  const blues = svg('svg', { viewBox: '0 0 44 12', width: 44, height: 12, 'aria-hidden': 'true' });
  for (let i = 0; i < 4; i++) blues.append(svg('rect', { x: i * 11, y: 0, width: 10, height: 12, rx: 2, fill: shade(i / 3) }));
  const signs = el('div', { className: 'keys' }, key(blues, w.scale), ...(l.q.includes('1') ? [key(chip(svg('circle', { cx: 8, cy: 8, r: 3, fill: '#fff', stroke: '#12303a' })), w.short['1'])] : []),
    ...['c', 'w', 'x', 'n', 'f'].filter((q) => l.q.includes(q)).map((q) => key(sign(q), w.short[q])));

  const image = el('div', { className: 'pair single' }); const label = el('p', { className: 'note' }); let timer;
  function photo(i) {
    clearTimeout(timer); const p = ctx.picture(l, l.pics[i]);
    image.hidden = !p; label.textContent = p ? w.used(l.pics[i]) : w.noPicture;
    if (!p) return;
    image.style.aspectRatio = p.ratio;
    timer = setTimeout(() => { const wait = el('div', { className: 'wait', textContent: k.loading }); const img = el('img', { alt: '', onload: () => wait.remove(), onerror: () => { wait.textContent = k.noPhoto; img.remove(); } }); image.replaceChildren(wait, img); img.src = p.url; }, 300);
  }

  function set(i) {
    const turn = i % 12 !== now % 12; now = i; range.value = i; out.textContent = name(i); range.setAttribute('aria-valuetext', about(i).join(': '));
    ha.textContent = l.a[i] == null ? '' : `${n(l.a[i])} ha`;
    [say.textContent, years.textContent, why.textContent] = sentences(l, i, k, n);
    if (turn) draw(); else mark();
    grid.set(i); photo(i); ctx.chosen(i);
  }
  const head = [w.month, 'Sentinel-2 (ha)', 'Landsat (ha)', w.state];
  const event = l.event && [el('h2', { textContent: w.known }), el('p', { className: 'note' }, capital(ctx.lang === 'ro' ? l.event.event_ro : l.event.event), ...(l.event.source ? [' (', el('a', { href: l.event.source, textContent: w.source, rel: 'noopener' }), ')'] : []), '. ', w.knownNote)];
  draw();
  return { set, nodes: [el('div', { className: 'year wide' }, out, range, ha), say, years, why, views, // the slider comes first, so that longer sentences do not push it from under the hand
    plot, under,
    el('h2', { textContent: w.grid }), grid.s, signs, ...(l.rim > 0.05 ? [el('p', { className: 'note', textContent: w.rim })] : []),
    el('h2', { textContent: w.photo }), image, label, ...(event || []),
    el('details', {}, el('summary', { textContent: k.table }), el('table', {}, el('tr', {}, ...head.map((t) => el('th', { textContent: t, scope: 'col' }))),
      ...l.a.map((v, i) => el('tr', {}, el('td', { textContent: period(l, i) }), el('td', { textContent: v == null ? '' : n(v, 1) }), el('td', { textContent: l.ls[i] == null ? '' : n(l.ls[i], 1) }),
        el('td', { textContent: [w.short[l.q[i]], odd(i)].filter(Boolean).join(', ') })))))] };
}
