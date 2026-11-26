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
