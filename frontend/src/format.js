/**
 * "1st", "2nd", "3rd", "4th", etc. Handles the 11th/12th/13th special case.
 */
export function ordinal(n) {
  if (n === null || n === undefined) return '';
  const num = Number(n);
  if (!Number.isFinite(num)) return String(n);
  const rem100 = num % 100;
  if (rem100 >= 11 && rem100 <= 13) return `${num}th`;
  switch (num % 10) {
    case 1: return `${num}st`;
    case 2: return `${num}nd`;
    case 3: return `${num}rd`;
    default: return `${num}th`;
  }
}

// A real car number -- 0 counts (a plain truthiness check would hide it).
export function hasCarNumber(n) {
  return n !== null && n !== undefined && n !== '' && n !== '?' && n !== '??';
}

export function numberOr(n, fallback) {
  return hasCarNumber(n) ? n : fallback;
}

// Car-number order (0, 00, 1, 2 ... 99; no number last), like the backend's.
export function carNumberKey(number) {
  const text = number === null || number === undefined || number === '?' ? '' : String(number);
  if (/^\d+$/.test(text)) return [0, parseInt(text, 10), text.length];
  return text ? [0, 999, text.length] : [1, 0, 0];
}
export function compareCarNumbers(a, b) {
  const x = carNumberKey(a); const y = carNumberKey(b);
  return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
}

// Track types as shown: "road_course" -> "Road Course".
export function trackType(type) {
  return String(type || '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}
