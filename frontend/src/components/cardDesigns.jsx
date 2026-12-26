import React from 'react';

// The backgrounds behind the numbers on trading cards, one per season: 32
// patterns, each in two versions, then the same 64 mirrored, upside down
// and both. No two seasons match until 256 years apart.
const W = 200;
const H = 270;
const list = (n, f) => Array.from({ length: n }, (_, i) => f(i));
const P = (d, k, more) => <path key={k} d={d} {...more} />;
const bar = (x, w, slant = 60) => `M${x + slant} 0h${w}L${x + w} ${H}h${-w}z`;
// A repeatable "random" number for scattered patterns.
const noise = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

const slashes = (v) => (v ? [P(bar(-40, 70)), P(bar(40, 12), 1), P(bar(160, 40), 2)] : P('M0 260 200 90v60L0 320zM0 340 200 170v26L0 366z'));
const checks = (v) => {
  const [size, bands] = v ? [20, [[0, 2], [230, 2]]] : [25, [[195, 3]]];
  return bands.flatMap(([top, rows]) => list(rows * (W / size), (i) => {
    const x = i % (W / size);
    const y = Math.floor(i / (W / size));
    return (x + y) % 2 ? null : <rect key={`${top}-${i}`} x={x * size} y={top + y * size} width={size} height={size} />;
  }));
};
const chevrons = (v) => (v ? list(4, (i) => P(`M0 ${270 - i * 44}L100 ${212 - i * 44}l100 58v${-22 + i * 4}L100 ${190 - i * 40}L0 ${248 - i * 40}z`, i)) : P('M0 0h200v34L100 92 0 34zM0 56l100 58 100-58v14l-100 58L0 70z'));
const beltline = (v) => P(v ? 'M0 40h200v10H0zM0 60h200v26H0zM0 224h200v26H0zM0 260h200v10H0z' : 'M0 196h200v44H0zM0 250h200v12H0zM0 270h200v5H0z');
const rings = (v) => <g fill="none">{list(v ? 5 : 2, (i) => <circle key={i} cx={v ? 100 : 200} cy={v ? 270 : 0} r={v ? 40 + i * 42 : 130 + i * 46} strokeWidth={v ? 14 : 26 - i * 17} />)}</g>;
const rays = (v) => {
  const [cx, cy, n, from, to] = v ? [0, 270, 9, -90, 0] : [100, 135, 14, 0, 360];
  const step = (to - from) / n;
  const at = (deg) => `${(cx + 400 * Math.cos((deg * Math.PI) / 180)).toFixed(1)} ${(cy + 400 * Math.sin((deg * Math.PI) / 180)).toFixed(1)}`;
  return list(n, (i) => P(`M${cx} ${cy}L${at(from + i * step)}L${at(from + (i + 0.45) * step)}z`, i));
};
const dots = (v) => list(12 * 9, (i) => {
  const x = (i % 9) * 25 + (Math.floor(i / 9) % 2 ? 12.5 : 0);
  const y = Math.floor(i / 9) * 25;
  const r = v ? (x / W) * 10 : 11 - (y / H) * 11;
  return r > 0.8 ? <circle key={i} cx={x} cy={y} r={r} /> : null;
});
const shards = (v) => P(v ? 'M0 0h120L40 90zM200 60v110L130 130zM0 270l60-90 50 90zM200 270h-60l60-60z' : 'M200 0v120L80 0zM0 270V150l120 120zM200 134v14L52 0h14zM0 136v-14l148 148h-14z');
const bolt = (v) => (v ? P('M150 0 70 120h50L40 270 180 95h-55L195 0z') : [P('M0 180 60 120l30 40 60-70 50 60v40l-50-60-60 70-30-40L0 220z'), P('M0 236l60-60 30 40 60-70 50 60v12l-50-60-60 70-30-40L0 248z', 1)]);
const waves = (v) => list(v ? 6 : 3, (i) => {
  const y = v ? 14 + i * 46 : 170 + i * 36;
  const t = v ? 14 : 22 - i * 5;
  return P(`M0 ${y}c35-34 65-34 100 0s65 34 100 0v${t}c-35 34-65 34-100 0s-65-34-100 0z`, i);
});
const uprights = (v) => (v ? list(6, (i) => P(`M${i * 36 + 4} 0h${22 - i * 3}v${H}h${-22 + i * 3}z`, i)) : P('M70 0h60v270H70zM54 0h8v270h-8zM138 0h8v270h-8z'));
const diamonds = (v) => {
  const s = v ? 50 : 100;
  return list((W / s) * Math.ceil(H / (s * 1.35) + 1) * 1, (i) => {
    const x = (i % (W / s)) * s;
    const y = Math.floor(i / (W / s)) * s * 1.35;
    return v && (x / s + Math.round(y / (s * 1.35))) % 2 ? null : P(`M${x + s / 2} ${y}l${s / 2} ${s * 0.675}l${-s / 2} ${s * 0.675}l${-s / 2} ${-s * 0.675}z`, i);
  });
};
const speed = (v) => list(16, (i) => {
  const len = 50 + noise(i + (v ? 40 : 3)) * 120;
  return <rect key={i} x={v ? (i % 2 ? 0 : W - len) : W - len} y={6 + i * 17} width={len} height={3 + noise(i + 9) * 7} />;
});
const hexes = (v) => {
  const r = v ? 34 : 22;
  const w = r * Math.sqrt(3);
  return list(90, (i) => {
    const row = Math.floor(i / 6);
    const cx = (i % 6) * w + (row % 2 ? w / 2 : 0);
    const cy = row * r * 1.5;
    if (cy > H + r || cx > W + r || noise(i + (v ? 5 : 77)) < (v ? 0.45 : 0.55)) return null;
    return <polygon key={i} points={list(6, (k) => `${(cx + (r - 2) * Math.sin((k * Math.PI) / 3)).toFixed(1)},${(cy + (r - 2) * Math.cos((k * Math.PI) / 3)).toFixed(1)}`).join(' ')} />;
  });
};
const star = (cx, cy, r, k) => <polygon key={k} points={list(10, (i) => { const q = i % 2 ? r * 0.42 : r; const a = (i * Math.PI) / 5; return `${(cx + q * Math.sin(a)).toFixed(1)},${(cy - q * Math.cos(a)).toFixed(1)}`; }).join(' ')} />;
const stars = (v) => (v ? star(100, 142, 150, 0) : list(35, (i) => star((i % 5) * 45 + (Math.floor(i / 5) % 2 ? 22 : 0), 14 + Math.floor(i / 5) * 42, 14, i)));
const plaid = (v) => list(v ? 3 : 4, (i) => {
  const s = v ? 70 : 50;
  return <g key={i}><rect x={i * s + 8} width={v ? 26 : 14} height={H} opacity="0.7" /><rect y={i * s * 1.35 + 14} width={W} height={v ? 26 : 14} opacity="0.7" /><rect x={i * s + (v ? 44 : 30)} width="4" height={H} /><rect y={i * s * 1.35 + (v ? 52 : 40)} width={W} height="4" /></g>;
});
const flames = (v) => P(v ? 'M0 0h200v60c-14-6-20 10-14 44-22-14-20-44-36-50-12 14-4 50 4 92-26-30-22-74-40-86-12 18-6 40-10 72-20-26-10-58-30-70-10 14-6 30-14 50-16-20-8-46-26-56C24 70 18 90 0 100z'
  : 'M0 270V120c22 20 14 50 34 60 8-34-14-62 6-104 6 40 30 54 30 92 14-14 8-36 18-54 10 30 26 40 22 76 16-20 6-60 28-96 0 44 20 50 18 92 14-10 10-34 20-46 12 24 10 60 24 72v58z');
const sweep = (v) => (v ? [P('M0 0c20 120 80 220 200 250v20H0z'), P('M30 0c20 110 80 190 170 220v10C100 206 36 120 18 0z', 1)] : [P('M200 0C190 130 130 230 0 262v8h200z'), P('M176 0C164 116 110 204 0 236v10C118 212 176 122 188 0z', 1)]);
const tread = (v) => (v ? list(9, (i) => P(`M0 ${i * 32}l60 26v14L0 ${i * 32 + 16}zM200 ${i * 32}l-60 26v14l60-24z`, i)) : scales());
const scales = () => <g fill="none" strokeWidth="5">{list(48, (i) => {
  const row = Math.floor(i / 6);
  const x = (i % 6) * 40 - (row % 2 ? 20 : 0);
  return <path key={i} d={`M${x} ${row * 36 - 4}a20 24 0 0 0 40 0`} />;
})}</g>;
const sunset = (v) => (v
  // Quarter circles in opposite corners.
  ? [<circle key="a" cx="0" cy="0" r="92" />, <circle key="b" cx={W} cy={H} r="118" />, <g key="c" fill="none" strokeWidth="6"><circle cx="0" cy="0" r="106" /><circle cx={W} cy={H} r="132" /></g>]
  // A sun going down behind the horizon.
  : [P('M14 176a86 86 0 0 1 172 0z', 0), ...list(5, (i) => <rect key={i + 1} y={186 + i * 17} width={W} height={12 - i * 2.2} />)]);
const blocks = (v) => list(v ? 24 : 60, (i) => {
  const [w, h, cols] = v ? [50, 45, 4] : [40, 22.5, 5];
  return noise(i + (v ? 21 : 88)) > 0.55 ? <rect key={i} x={(i % cols) * w + 1.5} y={Math.floor(i / cols) * h + 1.5} width={w - 3} height={h - 3} /> : null;
});
const frame = (v) => <path fillRule="evenodd" d={v ? 'M0 0h200v270H0zM30 0 0 30v210l30 30h140l30-30V30L170 0z M44 14h112l30 30v182l-30 30H44l-30-30V44z M50 22 22 50v170l28 28h100l28-28V50l-28-28z' : 'M0 0h200v270H0zM16 16v238h168V16zM24 24h152v222H24zM30 30v210h140V30z'} />;
const mesh = (v) => list(v ? 9 : 16, (i) => {
  const s = v ? 56 : 30;
  const t = v ? 9 : 3.5;
  return <g key={i}>{P(`M${i * s - 270} 0h${t}l270 270h${-t}z`)}{P(`M${i * s} 0h${t}l-270 270h${-t}z`)}</g>;
});
const bubbles = (v) => list(v ? 16 : 30, (i) => <circle key={i} cx={noise(i + 11) * W} cy={noise(i * 3 + (v ? 50 : 7)) * H} r={(v ? 12 : 4) + noise(i + 60) * (v ? 30 : 15)} />);
const road = (v) => (v ? [P('M84 0h32l84 230v40h-40z'), P('M84 0h6l-60 270H0v-20z', 1), P('M99 0h3l10 60h-14zM96 80h18l8 60H92zM89 165h36l14 105H78z', 2)] : [P('M0 270 70 0h12L30 270zM200 270 130 0h-12l52 270z'), P('M97 0h6v40h-6zM95 60h10v50H95zM93 130h14v55H93zM91 206h18v64H91z', 1)]);
const halves = (v) => P(v ? 'M0 0h100v270H0zM108 0h8v270h-8z' : 'M0 0h200L0 270zM200 16v18L14 270H0z');
const wings = (v) => (v ? P('M0 0 82 135 0 270v-34l62-101L0 34zM0 58l47 77L0 212zM200 0l-82 135 82 135v-34l-62-101 62-101zM200 58l-47 77 47 77z') : list(5, (i) => P(`M0 ${100 + i * 30}h${74 - i * 13}l-12 20H0zM200 ${100 + i * 30}h${-74 + i * 13}l12 20h${62 - i * 13}z`, i)));
// Race winners' confetti: a scatter of its own for every season, in strips
// one year and triangles the next.
const confetti = (year) => {
  const v = year % 2;
  const roll = (n) => noise(n + (year % 997) * 17.3);
  return list(v ? 46 : 70, (i) => {
    const s = (v ? 9 : 5) + roll(i + 31) * (v ? 13 : 7);
    const x = roll(i * 2 + 204) * W;
    const y = roll(i * 5 + 602) * H;
    const turn = `rotate(${(roll(i + 1008) * 360).toFixed(0)} ${x.toFixed(1)} ${y.toFixed(1)})`;
    return v ? P(`M${x} ${y}l${s} ${s * 0.4}l${-s * 0.7} ${s * 0.8}z`, i, { transform: turn }) : <rect key={i} x={x} y={y} width={s * 1.6} height={s * 0.7} transform={turn} />;
  });
};
const steps = (v) => list(v ? 5 : 8, (i) => { const s = v ? 40 : 25; return <rect key={i} x={i * s} y={H - (i + 1) * (v ? 48 : 28)} width={v ? s : s - 4} height={H} />; });
const triangles = (v) => list(v ? 24 : 54, (i) => {
  const [s, cols] = v ? [50, 4] : [33.4, 6];
  const x = (i % cols) * s;
  const y = Math.floor(i / cols) * s;
  return P(noise(i + 14) > 0.5 ? `M${x} ${y}h${s}L${x} ${y + s}z` : `M${x + s} ${y}v${s}h${-s}z`, i);
});
const cross = (v) => P(v ? 'M0 0h34l166 226v44h-34L0 44zM166 0h34v44L34 270H0v-44z' : 'M72 0h56v98h72v56h-72v116H72V154H0V98h72z');
const swoosh = (v) => (v ? P('M0 60C80 0 140 30 200 90v44C140 74 80 50 0 112zM0 130c80-62 140-34 200 26v14C140 110 80 88 0 146z') : P('M0 230C90 250 160 180 200 60v70C166 230 90 280 0 270zM0 206c80 14 140-40 176-140l12-6C156 170 86 236 0 220z'));

const peaks = (v) => (v
  // Four quarter turns around the middle.
  ? P('M100 135V0h100zM100 135h100v135zM100 135v135H0zM100 135H0V0z')
  : [P('M0 270v-70l52-62 34 40 44-66 70 84v74z', 0), P('M0 186v-14l52-62 34 40 44-66 70 84v14l-70-84-44 66-34-40z', 1)]);
const bricks = (v) => (v
  // One big disc with a ring around it.
  ? [<ellipse key="a" cx="100" cy="135" rx="78" ry="88" />, <ellipse key="b" cx="100" cy="135" rx="94" ry="106" fill="none" strokeWidth="6" />]
  : list(60, (i) => {
    const row = Math.floor(i / 5);
    return (i + row) % 2 ? null : <rect key={i} x={(i % 5) * 50 - (row % 2 ? 25 : 0)} y={row * 22.5 + 1.5} width="47" height="19.5" />;
  }));

// The order puts patterns that look alike far apart.
const PATTERNS = [slashes, checks, rings, beltline, shards, dots, chevrons, uprights, waves, rays, hexes, sweep, plaid, bolt, stars,
  speed, diamonds, bricks, flames, frame, triangles, sunset, bubbles, halves, tread, swoosh, blocks, wings, peaks, mesh, cross, steps];
// Every race winner's card has confetti and every manufacturer's the road
// (its two versions take turns); no season uses either.
// A patriotic car's card has camouflage or stars, by driver and year.
const camo = (n) => list(26, (i) => {
  // Jagged, branching patches in two shades, laid out differently on every card.
  const roll = (k) => noise(n * 3.7 + i * 13.1 + k * 41.3);
  const dark = i >= 14;
  const [cols, wide, tall] = dark ? [3, 76, 70] : [3, 78, 60];
  const j = dark ? i - 14 : i;
  const cx = (j % cols) * wide + (Math.floor(j / cols) % 2 ? 4 : 38) + roll(1) * 26 - 12;
  const cy = Math.floor(j / cols) * tall + roll(2) * 30 + (dark ? 26 : 0);
  const r = dark ? 27 : 36;
  const tilt = roll(4) * 2;
  const at = list(12, (k) => {
    const a = (k / 12) * 2 * Math.PI + tilt;
    const reach = r * (k % 2 ? 0.3 + roll(k + 5) * 0.4 : 0.75 + roll(k + 5) * 0.6);
    return [cx + reach * 1.35 * Math.cos(a), cy + reach * 0.85 * Math.sin(a)];
  });
  const mid = (a, b) => `${((a[0] + b[0]) / 2).toFixed(1)} ${((a[1] + b[1]) / 2).toFixed(1)}`;
  const d = at.map((p, k) => `${k ? '' : `M${mid(at[11], p)}`}Q${p[0].toFixed(1)} ${p[1].toFixed(1)} ${mid(p, at[(k + 1) % 12])}`).join('');
  return P(`${d}z`, i, { opacity: dark ? 0.6 : 0.3 });
});
const letters = (text) => [...String(text || '')].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 9973, 7);
const patriot = (year, name) => {
  const n = letters(name) + year;
  return n % 2 ? camo(n % 997) : stars(0);
};
const OWN = { win: confetti, maker: (year) => road(year % 2), patriot };
const COUNT = PATTERNS.length * 2;
const FLIPS = [undefined, `matrix(-1 0 0 1 ${W} 0)`, `matrix(1 0 0 -1 0 ${H})`, `matrix(-1 0 0 -1 ${W} ${H})`];

/** The background for a season's cards, in the car's second color. */
export function SetDesign({ year, color, kind, name, faint }) {
  const n = ((year % (COUNT * 4)) + COUNT * 4) % (COUNT * 4);
  const i = n % COUNT;
  return (
    <svg className="tcard-design" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" fill={color} stroke={color} strokeWidth="0" opacity={faint ? 0.42 : undefined} aria-hidden="true">
      {OWN[kind] ? OWN[kind](year, name) : <g transform={FLIPS[Math.floor(n / COUNT)]}>{PATTERNS[i % PATTERNS.length](Math.floor(i / PATTERNS.length))}</g>}
    </svg>
  );
}
