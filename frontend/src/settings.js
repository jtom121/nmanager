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

// Font choices (fonts.css; the first of each is the default). Trading cards
// keep their own.
export const HEADING_FONTS = {
  saira: { label: 'Saira Condensed', family: "'Saira Condensed'" },
  barlow: { label: 'Barlow Condensed', family: "'NM barlow-condensed'" },
  oswald: { label: 'Oswald', family: "'NM oswald'" },
  teko: { label: 'Teko', family: "'NM teko'" },
  bebas: { label: 'Bebas Neue', family: "'NM bebas-neue'" },
  exo: { label: 'Exo 2', family: "'NM exo-2'" },
};
export const TEXT_FONTS = {
  inter: { label: 'Inter Tight', family: "'Inter Tight'" },
  roboto: { label: 'Roboto', family: "'NM roboto'" },
  source: { label: 'Source Sans', family: "'NM source-sans-3'" },
  atkinson: { label: 'Atkinson Hyperlegible', family: "'NM atkinson-hyperlegible'" },
  nunito: { label: 'Nunito Sans', family: "'NM nunito-sans'" },
  lora: { label: 'Lora', family: "'NM lora'" },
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

  // (The default's behind each one, for a letter it doesn't have.)
  const fontVar = (name, fonts, key) => applyColorVar(html, name, key && fonts[key] ? `${fonts[key].family}, ${Object.values(fonts)[0].family}, sans-serif` : null);
  fontVar('--font-pixel', HEADING_FONTS, settings.headingFont);
  fontVar('--font-body', TEXT_FONTS, settings.textFont);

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

  // Personality words: None to Very High, readable on this background.
  // Pop-ups sit on the panel color, pages on the darker backdrop.
  levelColors(shades ? shades.panel : '#302f36').forEach((hex, i) => html.style.setProperty(`--popup-level-${i}`, hex));
  levelColors(shades ? shades.bgBase : '#17171a').forEach((hex, i) => html.style.setProperty(`--page-level-${i}`, hex));

  applyColorVar(html, '--white', resolveColor(settings.textColor, TEXT_COLORS, 'white'));
  // The heading color is the app's accent: headings, buttons, links, stars
  // and every other gold touch (--heading follows --gold).
  const accent = resolveColor(settings.headingColor, HEADING_COLORS, 'gold');
  applyColorVar(html, '--gold', accent);
  applyColorVar(html, '--gold-dim', accent ? scaleHex(accent, 0.62) : null);
}

// Personality levels 0-5: grey, red, orange, yellow, green, blue, as
// [hue, saturation]. The background can be any color, so each one is made
// lighter (on dark) or darker (on light) until it reads clearly on it --
// but never so far that it stops looking like its color.
const LEVEL_HUES = [[220, 6], [2, 85], [26, 92], [50, 92], [135, 60], [212, 92]];
const LEVEL_CONTRAST = 4.6; // WCAG AA for normal text is 4.5

function hslToRgb(h, s, l) {
  const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
  return [0, 8, 4].map((n) => {
    const k = (n + h / 30) % 12;
    return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))));
  });
}

function luminance(rgb) {
  const [r, g, b] = rgb.map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function levelColors(background) {
  const back = luminance([1, 3, 5].map((i) => parseInt(background.slice(i, i + 2), 16)));
  const contrast = (lum) => (Math.max(lum, back) + 0.05) / (Math.min(lum, back) + 0.05);
  const lighter = contrast(1) >= contrast(0);
  return LEVEL_HUES.map(([h, s]) => {
    let l = lighter ? 55 : 45;
    let rgb = hslToRgb(h, s, l);
    while (contrast(luminance(rgb)) < LEVEL_CONTRAST && l > 18 && l < 86) {
      l += lighter ? 1 : -1;
      rgb = hslToRgb(h, s, l);
    }
    return `#${rgb.map((v) => v.toString(16).padStart(2, '0')).join('')}`;
  });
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
