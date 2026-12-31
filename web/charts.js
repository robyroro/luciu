// The charts, without any words of their own: labels and number formats come from the caller.
import { svg, tip, hideTip } from './dom.js';

export const INK = { water: '#1f6f9f', pale: '#8fb7cd', second: '#c98500', odd: '#c2255c' };
const W = 396; const LEFT = 38;

// horizontal lines and their numbers; returns the scale
function scale(s, max, base, top, n) {
  const mag = 10 ** Math.floor(Math.log10(max)); const tick = [1, 2, 2.5, 5, 10].map((f) => (f * mag) / 2).find((x) => max / x <= 4) || mag * 5;
  const y = (v) => base - (v / (max * 1.05)) * (base - top);
  for (let v = 0; v <= max * 1.05; v += tick) {
    s.append(svg('line', { x1: LEFT, x2: W, y1: y(v), y2: y(v), stroke: v ? '#e1e9ea' : '#4d666e' }), svg('text', { x: LEFT - 7, y: y(v) + 4, 'text-anchor': 'end' }, n(v, v < 10 && v % 1 ? 1 : 0)));
  }
  return y;
}
const top1 = (...lists) => Math.max(...lists.flat().filter((v) => v != null), 1);
const triangle = (x, y, up) => `M${x - 5} ${y}h10l-5 ${up ? -8 : 8}z`;

// One bar per year. `heads`: what the tooltip calls each bar; `odd`: 'l', 'h' or nothing; `note`: more words for the tooltip.
export function bars({ values, labels, heads, title, n, missing, pick, odd = [], note = () => '', chosen = INK.odd }) {
  const H = 190; const base = 162; const step = (W - LEFT) / values.length;
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': title });
  const y = scale(s, top1(values), base, 12, n);
  const all = values.map((v, i) => {
    const x = LEFT + i * step + 4; const w = step - 8; const h = v == null ? 0 : Math.max(1.5, base - y(v)); const r = Math.min(3, h);
    const hit = svg('rect', { class: 'hit', x: LEFT + i * step, y: 0, width: step, height: H });
    const bar = svg('path', { d: `M${x} ${base}v${-(h - r)}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}v${h - r}z`, 'pointer-events': 'none' });
    if (pick) hit.onclick = () => pick(i); else hit.style.cursor = 'default';
    hit.onpointermove = (e) => tip(e, heads[i], v == null ? missing(i) : [`${n(v)} ha`, note(i)].filter(Boolean).join(', '));
    hit.onpointerleave = hideTip;
    s.append(hit); if (v != null) s.append(bar);
    if (odd[i] === 'l' || odd[i] === 'h') s.append(svg('path', { d: triangle(x + w / 2, y(v) - (odd[i] === 'h' ? 5 : 13), odd[i] === 'h'), fill: INK.odd, 'pointer-events': 'none' }));
    s.append(svg('text', { x: x + w / 2, y: base + 17, 'text-anchor': 'middle', 'pointer-events': 'none' }, labels[i]));
    return bar;
  });
  return { s, set: (i) => all.forEach((b, j) => b.setAttribute('fill', j === i ? chosen : INK.pale)) };
}

// Every month of all years: a line that breaks where a month is missing, dots of the second satellite, triangles at unusual months.
export function months({ values, second, odd, firstYear, title, n, say, pick }) {
  const H = 190; const base = 162; const x = (i) => LEFT + 5 + (i * (W - LEFT - 10)) / (values.length - 1);
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': title });
  const y = scale(s, top1(values, second), base, 14, n);
  for (let i = 0; i < values.length; i += 12) {
    s.append(svg('line', { x1: x(i), x2: x(i), y1: base, y2: base + 4, stroke: '#4d666e' }));
    if (i + 6 < values.length) s.append(svg('text', { x: x(i + 6), y: base + 17, 'text-anchor': 'middle' }, `’${String(firstYear + i / 12).slice(2)}`));
  }
  let d = '';
  values.forEach((v, i) => {
    if (v == null) return;
    d += `${values[i - 1] == null ? 'M' : 'L'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
    if (values[i - 1] == null && values[i + 1] == null) s.append(svg('circle', { cx: x(i), cy: y(v), r: 1.6, fill: INK.water }));
  });
  second.forEach((v, i) => { if (v != null) s.append(svg('circle', { cx: x(i), cy: y(v), r: 2, fill: INK.second })); });
  s.append(svg('path', { d, fill: 'none', stroke: INK.water, 'stroke-width': 1.8, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
  [...odd].forEach((o, i) => { if (o === 'l' || o === 'h') s.append(svg('path', { d: triangle(x(i), y(values[i]) + (o === 'h' ? -5 : 5), o === 'h'), fill: INK.odd, stroke: '#fff', 'stroke-width': 1 })); });
  const mark = s.appendChild(svg('line', { y1: 6, y2: base, stroke: '#12303a', 'stroke-width': 1 }));
  const hover = s.appendChild(svg('line', { y1: 6, y2: base, stroke: '#12303a', 'stroke-dasharray': '2 3', visibility: 'hidden' }));
  const hit = s.appendChild(svg('rect', { class: 'hit', x: LEFT, y: 0, width: W - LEFT, height: H }));
  const at = (e) => { const b = s.getBoundingClientRect(); return Math.max(0, Math.min(values.length - 1, Math.round((((e.clientX - b.left) * W) / b.width - LEFT - 5) / ((W - LEFT - 10) / (values.length - 1))))); };
  hit.onpointermove = (e) => { const i = at(e); hover.setAttribute('x1', x(i)); hover.setAttribute('x2', x(i)); hover.setAttribute('visibility', 'visible'); tip(e, ...say(i)); };
  hit.onpointerleave = () => { hover.setAttribute('visibility', 'hidden'); hideTip(); };
  hit.onclick = (e) => pick(at(e));
  return { s, set: (i) => { mark.setAttribute('x1', x(i)); mark.setAttribute('x2', x(i)); } };
}

// Years down, months across. Darker blue: more water. White cells hold a sign that says why there is no area.
const RAMP = [[219, 233, 240], [143, 183, 205], [31, 111, 159], [18, 48, 58]];
export function shade(f) { const p = Math.max(0, Math.min(1, f)) * (RAMP.length - 1); const i = Math.min(RAMP.length - 2, Math.floor(p)); return `rgb(${RAMP[i].map((c, j) => Math.round(c + (RAMP[i + 1][j] - c) * (p - i))).join(',')})`; }
export const SIGN = { c: '≈', w: '✱', x: '?', n: '–', f: '!' };
export function calendar({ values, quality, odd, firstYear, letters, title, say, pick }) {
  const cw = (W - LEFT) / 12; const ch = 19; const top = 18; const rows = Math.ceil(values.length / 12); const max = top1(values);
  const s = svg('svg', { viewBox: `0 0 ${W} ${top + rows * ch + 2}`, class: 'chart calendar', role: 'img', 'aria-label': title });
  letters.forEach((m, j) => s.append(svg('text', { x: LEFT + (j + 0.5) * cw, y: 12, 'text-anchor': 'middle' }, m)));
  for (let r = 0; r < rows; r++) s.append(svg('text', { x: LEFT - 7, y: top + r * ch + 13, 'text-anchor': 'end' }, firstYear + r));
  const cells = values.map((v, i) => {
    const x = LEFT + (i % 12) * cw + 1; const y = top + Math.floor(i / 12) * ch + 1;
    const cell = svg('rect', { x, y, width: cw - 2, height: ch - 2, rx: 2, class: 'cell', fill: v == null ? '#fff' : shade(v / max), stroke: v == null ? '#c9d6d8' : 'none' });
    cell.onclick = () => pick(i); cell.onpointermove = (e) => tip(e, ...say(i)); cell.onpointerleave = hideTip;
    s.append(cell);
    const mid = { x: x + cw / 2 - 1, y: y + ch / 2 - 1 };
    if (v == null) s.append(svg('text', { x: mid.x, y: mid.y + 4, 'text-anchor': 'middle', 'pointer-events': 'none' }, SIGN[quality[i]] || ''));
    else if (quality[i] === '1') s.append(svg('circle', { cx: mid.x, cy: mid.y, r: 2.4, fill: '#fff', stroke: '#12303a', 'pointer-events': 'none' }));
    if (odd[i] === 'l' || odd[i] === 'h') s.append(svg('path', { d: triangle(mid.x, mid.y + (odd[i] === 'h' ? 4 : -4), odd[i] === 'h'), fill: INK.odd, stroke: '#fff', 'stroke-width': 1.5, 'pointer-events': 'none' }));
    return cell;
  });
  // dark outside, white inside: visible on every shade
  const box = s.appendChild(svg('g', { fill: 'none', 'pointer-events': 'none' }));
  box.append(svg('rect', { x: 0, y: 0, width: cw, height: ch, rx: 3, stroke: '#12303a', 'stroke-width': 2 }), svg('rect', { x: 1.7, y: 1.7, width: cw - 3.4, height: ch - 3.4, rx: 2, stroke: '#fff', 'stroke-width': 1.6 }));
  return { s, set: (i) => cells[i] && box.setAttribute('transform', `translate(${LEFT + (i % 12) * cw} ${top + Math.floor(i / 12) * ch})`) };
}
export { triangle };
