/* Soft 3D folds: a height field lit from the top left, drawn small and scaled up smoothly. */
const PALETTES = {
  software: [[206, 186, 152], [241, 231, 212], [255, 253, 247]], // shadow, middle, light
  studio: [[214, 178, 154], [244, 228, 214], [255, 251, 246]]
};

function drawFolds(canvas, { w, h, seed = 0, shift = 0, time = 0, scale = 2, depth = 1, blend = 0 }) {
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(w, h);
  const W = w + 1, field = new Float32Array(W * (h + 1));
  const unit = scale / Math.max(w, h);
  for (let y = 0; y <= h; y++) for (let x = 0; x < W; x++) {
    const u = x * unit + shift, v = y * unit;
    const q = u + .5 * Math.sin(v * 1.7 + seed + time) + .22 * Math.sin(u * 1.9 - v * 1.2 + seed * 2.3);
    field[y * W + x] = Math.sin(q * 2.6 + v * 1.5 + seed) + .5 * Math.sin(q * 1.3 - v * 2.4 + seed * 1.7 - time);
  }
  const [dark, mid, light] = PALETTES.software.map((c, i) => c.map((n, j) => n + (PALETTES.studio[i][j] - n) * blend));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * W + x, k = .3 * depth / unit;
    const nx = -(field[i + 1] - field[i]) * k, ny = -(field[i + W] - field[i]) * k;
    const lit = (-.5 * nx - .55 * ny + .67) / Math.hypot(nx, ny, 1); // -1..1, flat = .67
    const t = Math.min(1, Math.max(0, (lit + .42) / 1.42));
    const [a, b, m] = t < .68 ? [dark, mid, t / .68] : [mid, light, (t - .68) / .32];
    const s = m, o = (y * w + x) * 4;
    for (let c = 0; c < 3; c++) image.data[o + c] = a[c] + (b[c] - a[c]) * s;
    image.data[o + 3] = 255;
  }
  ctx.putImageData(image, 0, 0);
}
