import React from 'react';

/**
 * One series' career totals, shown under that series' heading on driver
 * pages, above its year-by-year table.
 */
export default function CareerTotalsLine({ totals, label = 'Career' }) {
  if (!totals) return null;
  return (
    <p>
      <strong>{label}:</strong>{' '}
      Starts: {totals.starts || 0} &middot; Wins: {totals.wins || 0} &middot;{' '}
      Top 5s: {totals.top5 || 0} &middot; Top 10s: {totals.top10 || 0} &middot;{' '}
      Championships: {totals.championships || 0}
    </p>
  );
}
