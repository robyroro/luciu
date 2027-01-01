// The bar under the map: one column per summer or month. Choosing a column changes the map; play goes through the years.
import { el, svg, tip, hideTip } from './dom.js';

const icon = (d) => { const s = svg('svg', { viewBox: '0 0 18 18', 'aria-hidden': 'true' }); s.append(svg('path', { d, fill: 'currentColor' })); return s; };
const PLAY = 'M4 1.8v14.4a.8.8 0 0 0 1.2.7l11.6-7.2a.8.8 0 0 0 0-1.4L5.2 1.1A.8.8 0 0 0 4 1.8z';
const STOP = 'M3 2h4v14H3zM11 2h4v14h-4z';
const pause = (ms) => new Promise((ok) => { setTimeout(ok, ms); });

/* `values`: areas, or null; `heads`: the name of each; `years`: what is written below; `odd`: 'l' or 'h' where unusual;
   `soon(i)`: column i comes next, so its image can be fetched already; `step`: how many columns make a year; `say(i)`: the two parts of the tooltip; `pick(i)`: resolves once the map shows column i. */
export function dock({ values, heads, years, odd = [], step = 1, say, area, name, words, pick, soon }) {
  const max = Math.max(...values.filter((v) => v != null), 1e-9); let now = 0; let run = 0;
  const out = el('output'); const ha = el('strong'); const shot = el('p', { className: 'shot' }); shot.setAttribute('aria-live', 'polite');
  const play = el('button', { type: 'button', className: 'play' });
  const cols = values.map((v, i) => { const c = el('i', { className: [v == null && 'none', (odd[i] === 'l' || odd[i] === 'h') && 'odd'].filter(Boolean).join(' ') }); if (v != null) c.style.setProperty('--h', `${(100 * v) / max}%`); return c; });
  const marks = years.map((y) => el('span', { textContent: y }));
  const range = el('input', { type: 'range', min: 0, max: values.length - 1, step: 1 }); range.setAttribute('aria-label', name);
  const strip = el('div', { className: `strip${step > 1 ? ' dense' : ''}` }, el('div', { className: 'cols' }, ...cols), el('div', { className: 'years' }, ...marks), range);
  strip.firstChild.setAttribute('aria-hidden', 'true'); strip.children[1].setAttribute('aria-hidden', 'true'); strip.style.setProperty('--n', values.length);

  function face() { play.replaceChildren(icon(run ? STOP : PLAY)); play.setAttribute('aria-label', run ? words.stop : words.play); play.title = run ? words.stop : words.play; }
  const stop = () => { if (run) { run = 0; face(); } };
  let turn = 0;
  play.onclick = async () => {
    if (run) { stop(); return; }
    const mine = run = ++turn; face();
    let i = now + step >= values.length ? now % step : now + step; // from the start again once the end is reached
    for (; i < values.length && run === mine; i += step) {
      const shown = pick(i); if (i + step < values.length) soon(i + step);
      await Promise.all([pause(1300), Promise.race([shown, pause(6000)])]);
    }
    if (run === mine) stop();
  };
  range.oninput = () => { stop(); pick(+range.value); };
  let over = -1; const hover = (i) => { cols[over]?.classList.remove('over'); cols[over = i]?.classList.add('over'); };
  range.onpointermove = (e) => { const b = range.getBoundingClientRect(); const i = Math.max(0, Math.min(values.length - 1, Math.floor(((e.clientX - b.left) / b.width) * values.length))); hover(i); tip(e, ...say(i)); };
  range.onpointerleave = () => { hover(-1); hideTip(); };
  face();
  return { stop, nodes: [el('div', { className: 'now' }, play, out, ha, shot), strip], status: (text) => { shot.textContent = text; },
    set(i) {
      cols[now].classList.remove('on'); marks[Math.floor(now / step)]?.classList.remove('on');
      now = i; range.value = i; cols[i].classList.add('on'); marks[Math.floor(i / step)]?.classList.add('on');
      out.textContent = heads[i]; ha.textContent = area(i); range.setAttribute('aria-valuetext', say(i).join(': '));
    } };
}
