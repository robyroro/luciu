// Satellite images prepared for the map: the edges fade out, so the image joins the background without a frame.
const ready = new Map(); // address of the image -> promise of the prepared one

async function prepare(url) {
  const r = await fetch(url); if (!r.ok) throw new Error(r.status);
  const image = await createImageBitmap(await r.blob()); const { width: w, height: h } = image;
  const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h;
  const g = canvas.getContext('2d', { willReadFrequently: true }); g.drawImage(image, 0, 0); image.close();
  const all = g.getImageData(0, 0, w, h); const p = all.data; const edge = 0.14 * Math.min(w, h);
  for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
    const f = Math.min(1, Math.min(x, y, w - 1 - x, h - 1 - y) / edge);
    p[i + 3] = p[i] + p[i + 1] + p[i + 2] < 4 ? 0 : 255 * f * f * (3 - 2 * f); // black: outside the strip the satellite saw
  }
  g.putImageData(all, 0, 0);
  const blob = await new Promise((ok, no) => { canvas.toBlob((b) => (b ? ok(b) : no(new Error('image'))), 'image/webp', 0.9); });
  return URL.createObjectURL(blob);
}
export function soft(url) {
  if (!ready.has(url)) { const p = prepare(url); ready.set(url, p); p.catch(() => ready.delete(url)); }
  return ready.get(url);
}
export function forget() { for (const p of ready.values()) p.then(URL.revokeObjectURL, () => {}); ready.clear(); }
