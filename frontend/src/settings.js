// Display settings (text size / density, theme color) -- pure device-local
// UI preferences, so this intentionally lives in localStorage rather than the
// backend's save-game state. It should NOT sync between devices: someone's
// phone and desktop reasonably want different text sizes/colors, and there's
// no "league" this belongs to.

const STORAGE_KEY = 'nmanager_display_settings';

// Keep in sync with the html[data-density="..."] rules in styles.css.
export const TEXT_SIZES = {
  tiny: { label: 'Tiny', fontSize: '9px', hint: 'Smallest option -- fits the most on screen, text is small.' },
  compact: { label: 'Compact', fontSize: '13px', hint: 'Fits a lot on screen while staying easy to read. Good for phones.' },
  normal: { label: 'Normal', fontSize: '16px', hint: 'The default, desktop-sized text.' },
  large: { label: 'Large', fontSize: '19px', hint: 'Bigger text and buttons, easier to read.' },
};

// Background color presets. Each preset stores one base tone; the whole
// app's chrome (frame, boxes, box titles, nav buttons, AND the outer page
// backdrop) is derived from that single color via deriveThemeShades() below
// -- picking a color recolors the actual app, not just a decorative margin.
// "Charcoal" is the default and isn't stored explicitly -- an unset
// bgColor just falls through to styles.css's own --navy*/--panel*/--bg-*
// values (kept in sync with the "charcoal" base below). --gold/--white/etc.
// never change, so text and borders keep their contrast against any theme.
export const BG_COLORS = {
  charcoal: { label: 'Charcoal', base: '#26262b' },
  blue: { label: 'Blue', base: '#232845' },
  red: { label: 'Red', base: '#452323' },
  green: { label: 'Green', base: '#234528' },
  purple: { label: 'Purple', base: '#332345' },
  gold: { label: 'Gold', base: '#453a1f' },
  teal: { label: 'Teal', base: '#1f4040' },
};

// Text and heading color presets (the first of each is the default and
// isn't stored). Text color is --white (all regular text); heading color is
// --gold, the accent color: headings, buttons, links and highlights.
export const TEXT_COLORS = {
  white: { label: 'White', hex: '#e8e6dd' },
  bright: { label: 'Bright white', hex: '#ffffff' },
  cream: { label: 'Cream', hex: '#f2e6c4' },
  silver: { label: 'Silver', hex: '#c4c6cc' },
  blue: { label: 'Ice blue', hex: '#cfe3ff' },
  green: { label: 'Mint', hex: '#cdf2d8' },
};
export const HEADING_COLORS = {
  gold: { label: 'Gold', hex: '#c9a04e' },
  yellow: { label: 'Yellow', hex: '#f0c419' },
  orange: { label: 'Orange', hex: '#f08a3c' },
  red: { label: 'Red', hex: '#e0605a' },
  blue: { label: 'Blue', hex: '#6fa8ff' },
  green: { label: 'Green', hex: '#5cc489' },
  white: { label: 'White', hex: '#e8e6dd' },
};

function resolveColor(value, presets, defaultKey) {
  if (!value || value === defaultKey) return null;
  return value.startsWith('#') ? value : presets[value]?.hex || null;
}

function clampByte(n) {
  return Math.max(0, Math.min(255, n));
}

// Scales a "#rrggbb" hex color's brightness by a factor, used to derive an
// entire theme's shades (darkest to lightest) from one base tone.
function scaleHex(hex, factor) {
  const match = /^#?([0-9a-f]{6})$/i.exec(hex || '');
  if (!match) return hex;
  const num = parseInt(match[1], 16);
  const r = clampByte(Math.round(((num >> 16) & 255) * factor));
  const g = clampByte(Math.round(((num >> 8) & 255) * factor));
  const b = clampByte(Math.round((num & 255) * factor));
  return `#${[r, g, b].map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

// Derives the full set of theme variables from a single base color, using
// the same relative brightness ratios as the default charcoal palette
// (navy-deep darkest, then navy, then panel, then panel-light lightest).
function deriveThemeShades(baseHex) {
  return {
    navyDeep: scaleHex(baseHex, 0.62),
    navy: baseHex,
    panel: scaleHex(baseHex, 1.25),
    panelLight: scaleHex(baseHex, 1.6),
    bgAccent: scaleHex(baseHex, 1.15),
    bgBase: scaleHex(baseHex, 0.62),
  };
}

// Resolves a stored bgColor value (undefined, a BG_COLORS preset key, or a
// custom "#rrggbb" string) to a full theme-shades object, or null if it
// should just fall back to the CSS defaults (the default Charcoal).
function resolveThemeShades(bgColor) {
  if (!bgColor || bgColor === 'charcoal') return null;
  const base = bgColor.startsWith('#') ? bgColor : BG_COLORS[bgColor]?.base;
  if (!base) return null;
  return deriveThemeShades(base);
}

export function getSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

// Applies settings to <html> immediately. Safe to call with an empty/partial
// object -- anything unset just falls back to styles.css's own defaults
// (including the automatic phone-width media query for text size, and the
// default Charcoal theme).
export function applySettings(settings) {
  const html = document.documentElement;

  if (settings.textSize && TEXT_SIZES[settings.textSize]) {
    html.style.fontSize = TEXT_SIZES[settings.textSize].fontSize;
    html.setAttribute('data-density', settings.textSize);
  } else {
    html.style.fontSize = '';
    html.removeAttribute('data-density');
  }

  const shades = resolveThemeShades(settings.bgColor);
  if (shades) {
    html.style.setProperty('--navy', shades.navy);
    html.style.setProperty('--navy-deep', shades.navyDeep);
    html.style.setProperty('--panel', shades.panel);
    html.style.setProperty('--panel-light', shades.panelLight);
    html.style.setProperty('--bg-accent', shades.bgAccent);
    html.style.setProperty('--bg-base', shades.bgBase);
  } else {
    html.style.removeProperty('--navy');
    html.style.removeProperty('--navy-deep');
    html.style.removeProperty('--panel');
    html.style.removeProperty('--panel-light');
    html.style.removeProperty('--bg-accent');
    html.style.removeProperty('--bg-base');
  }

  applyColorVar(html, '--white', resolveColor(settings.textColor, TEXT_COLORS, 'white'));
  // The heading color is the app's accent: headings, buttons, links, stars
  // and every other gold touch (--heading follows --gold).
  const accent = resolveColor(settings.headingColor, HEADING_COLORS, 'gold');
  applyColorVar(html, '--gold', accent);
  applyColorVar(html, '--gold-dim', accent ? scaleHex(accent, 0.62) : null);
}

function applyColorVar(html, name, hex) {
  if (hex) html.style.setProperty(name, hex);
  else html.style.removeProperty(name);
}

export function saveSettings(partial) {
  const merged = { ...getSettings(), ...partial };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(merged));
  } catch {
    // Storage can fail (private browsing, quota) -- the setting still
    // applies for this session via applySettings below, just won't persist.
  }
  applySettings(merged);
  return merged;
}

// Clears a single setting (e.g. just textSize, or just bgColor) back to its
// default, leaving every other stored preference untouched -- e.g. picking
// "Automatic" text size shouldn't also silently revert a chosen theme color
// back to Charcoal, and vice versa.
export function resetSetting(key) {
  const current = getSettings();
  delete current[key];
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(current));
  } catch {
    // ignore, same as saveSettings above
  }
  applySettings(current);
  return current;
}

// Clears every stored display preference at once.
export function resetSettings() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore
  }
  applySettings({});
  return {};
}
