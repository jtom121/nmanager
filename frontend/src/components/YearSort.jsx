import React, { useState } from 'react';

// Year-ordered lists (History tabs, Misc. Stats, etc.) share one small
// toggle: newest first (the default) or oldest first. Driver and team
// pages' year-by-year stats deliberately don't use this.

export function useYearSort() {
  return useState('desc');
}

// Sort rows chronologically by year, then by the race within that year
// (race_number / race_index / week when present), then by their original
// order -- and reverse the whole thing for newest first. Pass
// sourceNewestFirst when the rows arrive newest-first, so ties within the
// same race keep the right order.
export function sortByYear(rows, dir, { getYear = (r) => r.year, sourceNewestFirst = false } = {}) {
  if (!Array.isArray(rows)) return rows;
  const withIndex = rows.map((row, index) => ({ row, index: sourceNewestFirst ? -index : index }));
  const raceOf = (r) => r.race_number ?? (r.race_index != null ? r.race_index + 1 : null) ?? r.week ?? 0;
  withIndex.sort((a, b) =>
    (Number(getYear(a.row)) || 0) - (Number(getYear(b.row)) || 0)
    || (Number(raceOf(a.row)) || 0) - (Number(raceOf(b.row)) || 0)
    || a.index - b.index);
  const sorted = withIndex.map((x) => x.row);
  return dir === 'asc' ? sorted : sorted.reverse();
}

export function YearSortToggle({ dir, onChange }) {
  return (
    <div className="year-sort-row">
      <button
        className="year-sort-btn"
        onClick={() => onChange(dir === 'desc' ? 'asc' : 'desc')}
        title="Change the year order"
      >
        {dir === 'desc' ? 'Newest first ▼' : 'Oldest first ▲'}
      </button>
    </div>
  );
}
