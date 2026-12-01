import React from 'react';
import { useSeriesInfo } from '../api/useApiData';

const WIN_SECTIONS = [
  { key: 'national_series_wins', series: 'national' },
  { key: 'truck_series_wins', series: 'truck' },
  { key: 'arca_series_wins', series: 'arca' },
  { key: 'ev_series_wins', series: 'ev' },
  { key: 'junior_series_wins', series: 'junior' },
];

/**
 * A driver's National Series and Truck Series race wins, each in its own
 * section (only shown if they've won in that series), as "[Year] — [Track]".
 * `driver` is the driver lookup response.
 */
export default function LowerSeriesWinsSections({ driver }) {
  const seriesInfo = useSeriesInfo();
  const rank = (key) => { const i = seriesInfo.allLower.indexOf(key); return i < 0 ? 999 : i; };
  return (
    <>
      {[...WIN_SECTIONS, ...seriesInfo.allLower
        .filter((k) => !WIN_SECTIONS.some((sec) => sec.series === k))
        .map((k) => ({ key: `${k}_series_wins`, series: k }))]
        .sort((a, b) => rank(a.series) - rank(b.series))
        .map(({ key, series }) => {
        const heading = `${seriesInfo.name(series).toUpperCase()} WINS`;
        const wins = driver[key];
        if (!wins || wins.length === 0) return null;
        return (
          <div key={key}>
            <div className="section-heading">{heading} ({wins.length})</div>
            <ul className="list-clean">
              {wins.map((w) => (
                <li key={`${w.year}-${w.race_index}`}>{w.year} — {w.track}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </>
  );
}
