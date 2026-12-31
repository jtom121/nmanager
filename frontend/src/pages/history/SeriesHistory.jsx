import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, useSeriesInfo } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { TeamNameLink } from '../../components/TeamCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import NumberBadge from '../../components/NumberBadge';
import { PastSeasonStandings } from '../StandingsPage';
import { useYearSort, sortByYear, YearSortToggle } from '../../components/YearSort';
import SortTable from '../../components/SortTable';

// " (6🏁)" after a champion's name -- that season's wins.
const winsTag = (wins) => (wins == null ? null : <>{' '}<span style={{ whiteSpace: 'nowrap' }}>({wins}🏁)</span></>);

// A name links to its card unless it's a real-life past champion the game
// doesn't know (e.g. Richard Petty) -- then it's plain text.
function NameLink({ name, linkable, onOpen, Link }) {
  if (linkable === false) return <span>{name}</span>;
  return <Link name={name} onOpen={onOpen} />;
}

// Column widths (rem).
const YEAR_COL_REM = 4.5;
const SERIES_COL_REM = 11;

// The champion fields for each lower series' column.
const CHAMPION_FIELD = { national: 'oreilly_series_champion', truck: 'truck_series_champion', arca: 'arca_series_champion', ev: 'ev_series_champion', junior: 'junior_series_champion' };

function LowerChampionCell({ row, field, openDriver }) {
  const name = row[field];
  if (!name || name === 'N/A') return <td onClick={(e) => e.stopPropagation()}>{name || '—'}</td>;
  return (
    <td onClick={(e) => e.stopPropagation()}>
      <NumberBadge number={row[`${field}_number`]} colors={row[`${field}_number_colors`]} driverName={name} size="sm" />{' '}
      <NameLink name={name} linkable={row[`${field}_linkable`]} onOpen={openDriver} Link={DriverNameLink} />{winsTag(row[`${field}_wins`])}
    </td>
  );
}

export default function SeriesHistory() {
  const { data, error, loading, refetch } = useApiData(() => api.historySeries(), []);
  const series = useSeriesInfo();
  // Every series running now, and any that ran in the past.
  // Only the series that are running (a series turned off gets no column).
  const historyCols = series.allLower.filter((key) => series.enabled(key));
  const [openYear, setOpenYear] = useState(null);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No completed seasons in history yet.</EmptyState>;

  // Newest first by default; the toggle flips it.
  const rows = sortByYear(data, dir);

  return (
    <div>
      {openYear !== null && (
        <PastSeasonStandings year={openYear} onClose={() => setOpenYear(null)} />
      )}
      <div className="box">
        <div className="box-title">SERIES HISTORY</div>
        <p className="muted">
          Click a season to view its full final standings.{(data || []).some((r) => r.real_life) && ' Seasons with white numbers are real-life champions from before your league began.'}
        </p>
        <YearSortToggle dir={dir} onChange={setDir} />
        <div className="table-scroll">
          {/* Every series' column the same width (the Year column narrower). */}
          <SortTable className="freeze-year equal-cols" style={{ tableLayout: 'fixed', width: `${YEAR_COL_REM + (2 + historyCols.length) * SERIES_COL_REM}rem` }}>
            <colgroup>
              <col style={{ width: `${YEAR_COL_REM}rem` }} />
              {Array.from({ length: 2 + historyCols.length }, (_x, i) => <col key={i} style={{ width: `${SERIES_COL_REM}rem` }} />)}
            </colgroup>
            <thead>
              <tr>
                <th>Year</th><th>{series.name('cup').replace(/ Series$/, '')} Champion</th><th>Owner</th>
                {historyCols.map((key) => <th key={key}>{series.name(key)}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.year}
                  className={row.real_life ? '' : 'clickable-row'}
                  onClick={() => { if (!row.real_life) setOpenYear(row.year); }}
                >
                  <td className="pos-num">{row.year}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {row.champion ? (
                      <>
                        <NumberBadge number={row.champion_number} colors={row.champion_number_colors} driverName={row.champion} size="sm" />{' '}
                        <NameLink name={row.champion} linkable={row.champion_linkable} onOpen={openDriver} Link={DriverNameLink} />{winsTag(row.champion_wins)}
                      </>
                    ) : 'No Champion'}
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {row.owner_champion_team ? (
                      <>
                        <NumberBadge number={row.owner_champion_number} colors={row.owner_champion_number_colors} driverName={row.owner_champion_drivers?.[0]} size="sm" />{' '}
                        <NameLink name={row.owner_champion_team} linkable={row.owner_champion_linkable} onOpen={openTeam} Link={TeamNameLink} />{winsTag(row.owner_champion_wins)}
                      </>
                    ) : '—'}
                  </td>
                  {historyCols.includes('national') && <LowerChampionCell row={row} field={CHAMPION_FIELD.national} openDriver={openDriver} />}
                  {historyCols.includes('truck') && <LowerChampionCell row={row} field={CHAMPION_FIELD.truck} openDriver={openDriver} />}
                  {historyCols.includes('arca') && (
                  <td onClick={(e) => e.stopPropagation()}>
                    {row.arca_series_champions?.length
                      ? row.arca_series_champions.map((c, ci) => (
                        // Real-life seasons (1974 had co-champions).
                        <div key={c.name} style={ci ? { marginTop: '0.25rem' } : undefined}>
                          {c.number != null && <><NumberBadge number={c.number} colors={c.number_colors} driverName={c.name} size="sm" />{' '}</>}
                          <NameLink name={c.name} linkable={c.linkable} onOpen={openDriver} Link={DriverNameLink} />{winsTag(c.wins)}
                          {row.arca_series_champions.length > 1 && <span className="muted" style={{ fontSize: '0.8rem' }}> (co-champion)</span>}
                        </div>
                      ))
                      : row.arca_series_champion
                      ? (
                        <>
                          <NumberBadge number={row.arca_series_champion_number} colors={row.arca_series_champion_number_colors} driverName={row.arca_series_champion} size="sm" />{' '}
                          <DriverNameLink name={row.arca_series_champion} onOpen={openDriver} />{winsTag(row.arca_series_champion_wins)}
                        </>
                      )
                      : '—'}
                  </td>
                  )}
                  {historyCols.filter((key) => !['national', 'truck', 'arca'].includes(key)).map((key) => (
                    <LowerChampionCell key={key} row={row} field={CHAMPION_FIELD[key] || `${key}_series_champion`} openDriver={openDriver} />
                  ))}
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
        <Modals />
      </div>
    </div>
  );
}
