import React from 'react';

/**
 * Converts a raw 0-99+ rating number into a half-star scale (0.5 - 5.0),
 * per the game's fixed scale:
 *   99+     -> 5
 *   95-98   -> 4.5
 *   91-94   -> 4
 *   87-90   -> 3.5
 *   83-86   -> 3
 *   79-82   -> 2.5
 *   75-78   -> 2
 *   71-74   -> 1.5
 *   67-70   -> 1
 *   under 67 -> 0.5
 * Road course/track category ratings can run above 99 (up to 150) -- those
 * just clamp to the same 5-star ceiling as anything else at 99+.
 */
export function ratingToStars(value) {
  const v = Number(value);
  if (!Number.isFinite(v)) return 0;
  if (v >= 99) return 5;
  if (v >= 95) return 4.5;
  if (v >= 91) return 4;
  if (v >= 87) return 3.5;
  if (v >= 83) return 3;
  if (v >= 79) return 2.5;
  if (v >= 75) return 2;
  if (v >= 71) return 1.5;
  if (v >= 67) return 1;
  return 0.5;
}

/**
 * Renders a rating as a row of 5 star icons (full/half/empty), used
 * everywhere a driver/car/team rating is shown to the player -- the raw
 * number itself is only ever shown in the Editor, where exact values
 * actually need to be readable/settable.
 */
export default function StarRating({ value, size }) {
  if (value === null || value === undefined || value === '' || value === '??') {
    return <span className="muted">--</span>;
  }
  const stars = ratingToStars(value);
  const full = Math.floor(stars);
  const hasHalf = stars % 1 !== 0;
  const empty = 5 - full - (hasHalf ? 1 : 0);
  const style = size ? { fontSize: size } : undefined;

  return (
    <span className="star-rating" style={style} title={`${value}`}>
      {Array.from({ length: full }).map((_, i) => (
        <span key={`f${i}`} className="star star-full">★</span>
      ))}
      {hasHalf && (
        <span className="star star-half">
          <span className="star-half-fill">★</span>☆
        </span>
      )}
      {Array.from({ length: empty }).map((_, i) => (
        <span key={`e${i}`} className="star star-empty">☆</span>
      ))}
    </span>
  );
}
