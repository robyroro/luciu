// The few helpers every part of the page needs.
export const $ = (id) => document.getElementById(id);
export const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
export const svg = (tag, attrs = {}, text) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
export function tip(e, head, text) {
  const x = $('tip'); x.replaceChildren(el('b', { textContent: head }), text); x.hidden = false;
  x.style.left = `${Math.min(e.clientX + 14, innerWidth - x.offsetWidth - 8)}px`; x.style.top = `${Math.min(e.clientY + 14, innerHeight - x.offsetHeight - 8)}px`;
}
export const hideTip = () => { $('tip').hidden = true; };
