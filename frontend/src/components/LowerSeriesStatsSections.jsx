import React from 'react';
import NumberBadge from './NumberBadge';
import CareerTotalsLine from './CareerTotalsLine';
import { useSeriesInfo } from '../api/useApiData';
import { LapCells, LapHeaders, average } from './ExtraStats';
import SortTable from './SortTable';

// Every lower series a driver may have raced -- shown even if the series has
// since been turned off (a driver's stats there stay on their page).
const SERIES_SECTIONS = [
  { series: 'National Series', key: 'national' },
  { series: 'Truck Series', key: 'truck' },
  { series: 'ARCA Series', key: 'arca' },
  { series: 'EV Series', key: 'ev' },
  { series: 'Junior Series', key: 'junior' },
];

// The built-in ones above, then the International / player-made series.
function sectionsFor(seriesInfo) {
  const extra = seriesInfo.allLower
    .filter((key) => !SERIES_SECTIONS.some((sec) => sec.key === key))
    .map((key) => ({ key, series: seriesInfo.row(key)?.label || key }));
  const rank = (key) => { const i = seriesInfo.allLower.indexOf(key); return i < 0 ? 999 : i; };
  return [...SERIES_SECTIONS, ...extra].sort((a, b) => rank(a.key) - rank(b.key));
}

/**
 * A driver's National Series and Truck Series stats, each in its own section
 * (only shown if they've raced that series): career totals first, then the
 * year-by-year table. `rows` is the driver lookup's other_series_yearly_stats;
 * `totals` is its other_series_career_totals.
 */
export default function LowerSeriesStatsSections({ rows, totals, extra }) {
  const seriesInfo = useSeriesInfo();
  if (!rows || rows.length === 0) return null;
  return (
    <>
      {sectionsFor(seriesInfo).map(({ series, key }) => {
        const heading = `${seriesInfo.name(key).toUpperCase()} STATS`;
        const seriesRows = rows.filter((y) => y.series === series);
        if (seriesRows.length === 0) return null;
        const showStages = seriesRows.some((y) => (y.stage_wins || 0) > 0);
        // College Series: each season as its conference season, then its
        // playoffs (if he made them).
        const showPhases = seriesRows.some((y) => y.phases && y.phases.length);
        const lines = showPhases
          ? seriesRows.flatMap((y) => (y.phases && y.phases.length
            ? y.phases.map((ph, i) => ({ ...y, ...ph, stage_wins: ph.stage_wins ?? (i === 0 && y.phases.length === 1 ? y.stage_wins : null), key: `${y.year}-${i}` }))
            : [{ ...y, key: `${y.year}` }]))
          : seriesRows.map((y) => ({ ...y, key: `${y.year}` }));
        return (
          <div key={series}>
            <div className="section-heading">{heading}</div>
            <CareerTotalsLine totals={totals && totals[series]} />
            <div className="table-scroll">
              <SortTable className="freeze-year">
                <thead>
                  <tr>
                    <th>Year</th><th>#</th>{showPhases && <th>Conf.</th>}<th>Pts</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{showStages && <th>Stages</th>}
                    {extra.on && <><th>Avg Start</th><th>Avg Fin</th><th title="Best finish">Best</th></>}{extra.on && LapHeaders()}<th>Pos</th>
                  </tr>
                </thead>
                <tbody>
                  {lines.map((y) => ({ ...y, x: extra.of(series, y.key) })).map((y) => (
                    <tr key={`${series}-${y.key}`}>
                      <td>{y.year}{y.in_progress ? '*' : ''}</td>
                      <td><NumberBadge number={y.number} colors={y.number_colors} size="sm" /></td>
                      {showPhases && <td>{y.phase || '—'}</td>}
                      <td>{y.points ? y.points : '—'}</td>
                      <td>{y.starts}</td>
                      <td>{y.wins}</td>
                      <td>{y.top5}</td>
                      <td>{y.top10}</td>
                      {showStages && <td>{y.stage_wins ?? '—'}</td>}
                      {extra.on && <><td>{average(y.x.avg_start)}</td><td>{average(y.x.avg_finish)}</td><td>{y.x.best_finish ?? '--'}</td></>}
                      {extra.on && LapCells({ x: y.x })}
                      <td className="pos-num">{y.full_time === false && !y.scores_points && !y.points ? '—' : (y.rank ?? '--')}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
              {seriesRows.some((y) => y.in_progress) && (
                <p className="muted" style={{ fontSize: '0.85rem', margin: '0.25rem 0 0' }}>* season in progress</p>
              )}
            </div>
          </div>
        );
      })}
    </>
  );
}
