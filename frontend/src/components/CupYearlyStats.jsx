import React from 'react';
import NumberBadge from './NumberBadge';
import CareerTotalsLine from './CareerTotalsLine';
import SortTable from './SortTable';
import { TeamNameLink } from './TeamCardModal';
import { LapCells, LapHeaders, average } from './ExtraStats';

/** A driver's Cup Series career and year-by-year table (or a crew chief's:
 * his rows say who drove, and bring their own extra stats). */
export default function CupYearlyStats({ driver, onOpenTeam, extra, title = 'CUP SERIES STATS', driverCell = null }) {
  const stages = driver.stages_enabled !== false;
  return (
    <div>
      <div className="section-heading">{title}</div>
      <CareerTotalsLine totals={driver.career_totals} label={driverCell ? 'Total' : 'Career'} />
      {driver.yearly_stats.length > 0 && (
        <div className="table-scroll">
          <SortTable className="freeze-year">
            <thead>
              <tr>
                <th>Year</th><th>#</th><th>Team</th>{driverCell && <th>Driver</th>}<th>Pts</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{stages && <th>Stages</th>}
                {extra.on && <th>Avg Start</th>}<th>{extra.on ? 'Avg Fin' : 'AVG'}</th>{extra.on && <th title="Best finish">Best</th>}{extra.on && LapHeaders()}<th>Pos</th>
              </tr>
            </thead>
            <tbody>
              {driver.yearly_stats.map((y, i) => {
                const x = y.extra || extra.of('cup', y.year);
                return (
                  <tr key={i}>
                    <td>{y.year}{y.in_progress ? '*' : ''}</td>
                    <td><NumberBadge number={y.number} colors={y.number_colors} size="sm" /></td>
                    <td>{onOpenTeam ? <TeamNameLink name={y.team} onOpen={onOpenTeam} /> : y.team}</td>
                    {driverCell && <td>{driverCell(y.driver)}</td>}
                    <td>{y.points ? y.points : '—'}</td>
                    <td>{y.starts}</td>
                    <td>{y.wins}</td>
                    <td>{y.top5}</td>
                    <td>{y.top10}</td>
                    {stages && <td>{y.stage_wins ?? 0}</td>}
                    {extra.on && <td>{average(x.avg_start)}</td>}
                    <td>{average(y.avg_finish)}</td>
                    {extra.on && <td>{x.best_finish ?? '--'}</td>}
                    {extra.on && LapCells({ x })}
                    <td className="pos-num">{y.standings_position ?? '—'}</td>
                  </tr>
                );
              })}
            </tbody>
          </SortTable>
          {driver.yearly_stats.some((y) => y.in_progress) && (
            <p className="muted" style={{ fontSize: '0.85rem', margin: '0.25rem 0 0' }}>* season in progress</p>
          )}
        </div>
      )}
    </div>
  );
}
