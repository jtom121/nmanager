import React from 'react';

// Mirrors engine.py's NUMBER_BADGE_PALETTE -- used only as a client-side
// fallback so a number is never shown with no color at all (e.g. if a
// caller forgets to pass colors). The backend is the source of truth for
// real, persistent per-car colors; this is just a safety net.
const FALLBACK_PALETTE = [
  { bg: '#3ec142', border: '#1c5c22', text: '#1f6b2e' },
  { bg: '#16214f', border: '#e8c250', text: '#e8c250' },
  { bg: '#f5e642', border: '#1a1a1a', text: '#1a3fa0' },
  { bg: '#e8752a', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#e0a83a', border: '#1a1a1a', text: '#1a1a1a' },
  { bg: '#ffffff', border: '#1a3fa0', text: '#1a3fa0' },
  { bg: '#5b2a86', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#28348f', border: '#1a1a1a', text: '#e8c250' },
];

function hashString(str) {
  let hash = 0;
  const s = String(str || '');
  for (let i = 0; i < s.length; i++) {
    hash = (hash << 5) - hash + s.charCodeAt(i);
    hash |= 0;
  }
  return Math.abs(hash);
}

function fallbackColors(seedText) {
  return FALLBACK_PALETTE[hashString(seedText) % FALLBACK_PALETTE.length];
}

const light = (hex) => {
  const m = /^#([0-9a-f]{6})$/i.exec(String(hex || ''));
  if (!m) return null;
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

/** A number too close to its background's shade to read gets a thin
 * outline, like the real cars' numbers. */
function outline(scheme) {
  const text = light(scheme.text);
  const bg = light(scheme.bg);
  if (text === null || bg === null) return null;
  if ((Math.max(text, bg) + 0.05) / (Math.min(text, bg) + 0.05) >= 3) return null;
  return { WebkitTextStroke: `0.12em ${text > 0.22 ? '#111111' : '#ffffff'}`, paintOrder: 'stroke fill' };
}

/**
 * Colored car number badge, replacing plain "#45" text.
 * Usage: <NumberBadge number={45} colors={row.number_colors} driverName={row.driver} />
 * If `colors` isn't supplied, falls back to a deterministic color derived
 * from driverName (or the number itself) so it's at least stable and
 * non-clashing, even though it won't match the backend's real system.
 */
export default function NumberBadge({ number, colors, driverName, alt, size = 'md' }) {
  if (number === null || number === undefined || number === '' || number === '?') return null;
  const scheme = colors || fallbackColors(driverName || number);

  // In rem (font-size) + em (width/height/border/radius, relative to that
  // same font-size) rather than fixed px, so the whole badge scales
  // proportionally with the root font-size lever that drives every other
  // size in the app (Settings text size, and the automatic phone-width
  // default) -- a fixed-px badge would otherwise stay full-size while
  // everything around it shrinks.
  const dims = size === 'sm'
    ? { width: '2.5em', height: '1.75em', fontSize: '1rem' }
    : size === 'lg'
      ? { width: '2.4em', height: '1.6em', fontSize: '1.625rem' }
      : size === 'xl'
        ? { width: '2.45em', height: '1.65em', fontSize: '2.25rem' }
        : { width: '2.6em', height: '1.8em', fontSize: '1.2rem' };
  const digits = String(number).length;
  const fontSizeRem = parseFloat(dims.fontSize) * (digits >= 3 ? 0.7 : 1);

  return (
    <span
      data-number-badge=""
      title={alt ? 'Alternate/throwback paint scheme this race' : undefined}
      style={{
        display: 'inline-flex',
        flexShrink: 0,
        alignItems: 'center',
        justifyContent: 'center',
        background: scheme.bg,
        border: `0.125em solid ${scheme.border}`,
        borderRadius: '0.35em',
        color: scheme.text,
        fontFamily: 'var(--font-body, sans-serif)',
        fontStyle: 'normal',
        fontWeight: 700,
        lineHeight: 1,
        boxSizing: 'border-box',
        textAlign: 'center',
        ...outline(scheme),
        ...dims,
        fontSize: `${fontSizeRem}rem`,
      }}
    >
      {number}
    </span>
  );
}
