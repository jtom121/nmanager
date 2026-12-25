// A car number's colors as they're shown everywhere: {bg, border, text}.

const lab = (hex) => {
  const m = /^#([0-9a-f]{6})$/i.exec(String(hex || ''));
  if (!m) return null;
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047);
  const y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
  const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
};

// How far apart two colors look (about 0 to 150+). Navy and black are 33,
// white and light blue 32, red and black 80. Under this they blur together.
const TOO_CLOSE = 50;

/** Whether two colors look alike. */
export function alike(a, b, limit = TOO_CLOSE) {
  if (String(a).toLowerCase() === String(b).toLowerCase()) return true;
  const x = lab(a);
  const y = lab(b);
  return !!x && !!y && Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) < limit;
}

/** The outline either matches the number exactly or is clearly another
 * color: one that's nearly the number's color becomes it. */
export function cleanColors(colors) {
  if (!colors || colors.border === colors.text || !alike(colors.border, colors.text)) return colors;
  return { ...colors, border: colors.text };
}
