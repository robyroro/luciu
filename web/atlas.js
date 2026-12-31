// Every lake of the HydroLAKES catalogue as a dot, measured or not. Files and their layout: luciu/atlas.py.
// Map tiles are made here, in the browser, from one small file per map square.
let index; let names; const cells = {};
const bytes = async (name) => { const r = await fetch(`data/atlas/${name}.bin`); if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); };

export async function open() {
  if (!index) { const r = await fetch('data/atlas/index.json'); if (!r.ok) throw new Error(r.status); index = await r.json(); index.has = new Set(index.files); }
  return index;
}

function columns(buffer, wide) {
  const n = new Uint32Array(buffer, 0, 1)[0]; let at = 4; const W = wide ? Uint32Array : Uint16Array;
  const take = (T) => { const c = new T(buffer, at, n); at += c.byteLength; return c; };
  return { n, side: wide ? 2 ** 32 : 65536, id: take(Uint32Array), x: take(W), y: take(W), size: take(Uint16Array), code: take(Uint8Array), mark: take(Uint8Array) };
}
const cell = (name) => (cells[name] ??= bytes(name).then((b) => columns(b, name === 'large')).catch((e) => { delete cells[name]; throw e; }));
export const hectares = (size) => 10 ** (size / 8000);

// ---------- map tiles ----------
// smallest lake drawn at each zoom, in hectares; from 7 on, all of them
const LEAST = [10000, 10000, 10000, 3000, 1000, 100, 30];
const least = (z) => (z < LEAST.length ? 8000 * Math.log10(LEAST[z]) : 0);

/* A vector tile (Mapbox Vector Tile 2.1) with one layer of points. Each has its lake number as id and `s`, its size in 60 steps. */
export function encode(d, keep, place) {
  let out = new Uint8Array(1 << 16); let at = 0;
  const room = (n) => { if (at + n > out.length) { const more = new Uint8Array(Math.max(out.length * 2, at + n)); more.set(out); out = more; } };
  const num = (v) => { while (v > 127) { out[at++] = (v % 128) | 128; v = Math.floor(v / 128); } out[at++] = v; };
  const len = (v) => (v < 128 ? 1 : v < 16384 ? 2 : v < 2097152 ? 3 : v < 268435456 ? 4 : 5);
  const text = (field, s) => { num(field * 8 + 2); num(s.length); for (const c of s) out[at++] = c.charCodeAt(0); };
  room(64); text(1, 'lakes'); num(15 * 8); num(2); num(5 * 8); num(4096); text(3, 's');
  for (let i = 0; i < 66; i++) { room(8); num(4 * 8 + 2); num(2); num(5 * 8); num(i); }
  let drawn = 0;
  for (let i = 0; i < d.n; i++) {
    if (!keep(i)) continue;
    const [x, y] = place(i); if (x < 0 || y < 0 || x >= 4096 || y >= 4096) continue;
    const s = Math.floor(d.size[i] / 1000); const gx = x * 2; const gy = y * 2; const g = 1 + len(gx) + len(gy);
    room(40); num(2 * 8 + 2); num(1 + len(d.id[i]) + 4 + 2 + 2 + g);
    num(8); num(d.id[i]); num(18); num(2); num(0); num(s); num(24); num(1); num(34); num(g); num(9); num(gx); num(gy); drawn++;
  }
  const body = out.subarray(0, at); if (!drawn) return new Uint8Array(0).buffer;
  const head = []; let v = at; head.push(26); while (v > 127) { head.push((v % 128) | 128); v = Math.floor(v / 128); } head.push(v);
  const tile = new Uint8Array(head.length + at); tile.set(head); tile.set(body, head.length); return tile.buffer;
}

export async function tile(z, x, y) {
  const { zoom, has } = await open(); const deep = z >= zoom; const up = 2 ** (z - zoom);
  const name = deep ? `${Math.floor(x / up)}-${Math.floor(y / up)}` : 'large';
  if (deep && !has.has(name)) return new ArrayBuffer(0);
  const d = await cell(name); const small = least(z); const parts = deep ? up : 2 ** z; const k = (parts * 4096) / d.side;
  const ox = (deep ? x % up : x) * 4096; const oy = (deep ? y % up : y) * 4096;
  return encode(d, (i) => d.size[i] >= small && !(d.mark[i] & 8), (i) => [Math.floor(d.x[i] * k) - ox, Math.floor(d.y[i] * k) - oy]); // 8: measured monthly, drawn by the page itself
}

// ---------- one lake, and names ----------
const down = (v) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * v))) * 180) / Math.PI;
const known = async () => (names ??= await (await fetch('data/atlas/names.json')).json());

export async function lake(id, lon, lat) {
  const { zoom, has, countries } = await open(); const n = 2 ** zoom; const s = Math.sin((lat * Math.PI) / 180);
  const fx = ((lon + 180) / 360) * n; const fy = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n;
  for (const [i, j] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) { // the address is rounded, so a lake at the edge may lie next door
    const cx = Math.floor(fx + i * 1e-4); const cy = Math.floor(fy + j * 1e-4); const name = `${cx}-${cy}`; if (!has.has(name)) continue;
    const d = await cell(name); const at = d.id.indexOf(id); if (at < 0) continue;
    const mark = d.mark[at]; const own = (await known()).find((r) => r[0] === id);
    return { id, n: own?.[1] || null, c: countries[d.code[at]], k: mark & 1 ? 'reservoir' : '', u: hectares(d.size[at]), in: mark & 2 ? 'RO' : mark & 4 ? 'EU' : mark & 8 ? 'W' : null,
      x: ((cx + d.x[at] / d.side) / n) * 360 - 180, y: down((cy + d.y[at] / d.side) / n) };
  }
  return null;
}

export async function search(q, plain) {
  const { countries } = await open();
  return (await known()).filter((r) => plain(r[1]).includes(q)).map(([id, n, x, y, u, c]) => ({ id, n, x, y, u, c: countries[c], k: '' }));
}
