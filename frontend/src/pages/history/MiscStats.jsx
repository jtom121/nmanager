import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, useSeriesInfo, seriesName } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { TeamNameLink } from '../../components/TeamCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import HighlightedText from '../../components/HighlightedText';
import NumberBadge from '../../components/NumberBadge';
import { CollegeNameLink } from '../../components/CollegeCardModal';
import { ordinal } from '../../format';
import { useYearSort, sortByYear, YearSortToggle } from '../../components/YearSort';
import RaceResultSummary, { RaceEventsModal } from '../../components/RaceResultSummary';
import { LowerRaceResultBox } from './RaceWinnerLookup';
import { SpecialEventResultsModal } from '../../components/SpecialEvents';
import { ManufacturerNameLink } from '../../components/ManufacturerCardModal';
import StartingLineupButton from '../../components/StartingLineup';
import SortTable from '../../components/SortTable';
import Rivalries from '../../components/Rivalries';
import CompareDrivers from './CompareDrivers';

const MISC_TABS = [
  'Compare Drivers',
  // Win-related records
  'First-Time Winners',
  'Win Streaks',
  'Winless Streaks',
  'Youngest/Oldest Winners',
  'Iron Man Streaks',
  'Crown Jewels',
  'Grand Slams',
  'Weekend Sweeps',
  '1-2 Finishes',
  'Regular Season Champs',
  'Other Format Champions',
  'Most Popular Driver',
  'Points Leaders',
  'Car Generations',
  'Pole Awards',
  'Most Dominant Races',
  'Most Wins (Season)',
  // On-track incidents/drama
  'Rivalry Tracker',
  'Photo Finishes',
  'Flips',
  'Injuries',
  'Suspensions',
  'Disqualifications',
  'Post-Race Fights',
  // Roster movement
  'Transfers',
  'Families',
  'Six Degrees',
  'Female Drivers',
  // League
  'Rookie of the Year',
  'Rookie Classes',
  'Schedule Changes',
  'Colleges',
  // Exhibition races
  'All-Star Winners',
  'Clash Winners',
  'Duel Winners',
  'NASCAR Rally',
  'Prelude to the Dream',
  '6 Hours of NASCAR',
  'Manufacturers Challenge',
  'Olympic Medals',
  // Last
  'Razzies',
  // Always at the very bottom, and only when there is one
  'Defunct Series',
];

// The Olympics (NMBeta 0.0.5.5): the medal table by country, each Games'
// podium, and the drivers with the most medals.
function OlympicMedals() {
  const { data, error, loading, refetch } = useApiData(() => api.olympicMedals(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || !data.games.length) return <div className="box"><p className="muted">No Olympics have been held yet.</p></div>;
  const icon = { Gold: '🥇', Silver: '🥈', Bronze: '🥉' };
  return (
    <div>
      <Modals />
      <div className="box">
        <div className="box-title">MEDAL TABLE</div>
        <div className="table-scroll"><SortTable>
          <thead><tr><th>#</th><th>Country</th><th>🥇</th><th>🥈</th><th>🥉</th><th>Total</th></tr></thead>
          <tbody>{data.table.map((r, i) => (
            <tr key={r.country}><td className="pos-num">{i + 1}</td><td>{r.country}</td><td>{r.gold}</td><td>{r.silver}</td><td>{r.bronze}</td><td>{r.gold + r.silver + r.bronze}</td></tr>
          ))}</tbody>
        </SortTable></div>
      </div>
      <div className="box">
        <div className="box-title">GAMES</div>
        <div className="table-scroll"><SortTable>
          <thead><tr><th>Year</th><th>Host</th><th>Gold</th><th>Silver</th><th>Bronze</th></tr></thead>
          <tbody>{data.games.map((g) => (
            <tr key={g.year}><td>{g.year}</td><td>{g.host || '—'}</td>
              {g.podium.map((p) => (
                <td key={p.medal}>{icon[p.medal]} <DriverNameLink name={p.driver} onOpen={openDriver} /> <span className="muted">({p.country || '—'})</span></td>
              ))}
            </tr>
          ))}</tbody>
        </SortTable></div>
      </div>
      <div className="box">
        <div className="box-title">MOST MEDALS</div>
        <div className="table-scroll"><SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>Country</th><th>🥇</th><th>🥈</th><th>🥉</th></tr></thead>
          <tbody>{data.drivers.slice(0, 25).map((r, i) => (
            <tr key={r.driver}><td className="pos-num">{i + 1}</td><td><DriverNameLink name={r.driver} onOpen={openDriver} /></td><td>{r.country || '—'}</td><td>{r.gold}</td><td>{r.silver}</td><td>{r.bronze}</td></tr>
          ))}</tbody>
        </SortTable></div>
      </div>
    </div>
  );
}

// A car-number icon cell for the Misc. Stats tables.
function NumberCell({ number, colors, alt, driver }) {
  if (number == null || number === '' || number === '?') return <td>—</td>;
  return <td><NumberBadge number={number} colors={colors} alt={alt} driverName={driver} size="sm" /></td>;
}

// Number icon + clickable driver name together in one cell.
function DriverWithNumber({ driver, number, colors, alt, openDriver }) {
  if (!driver) return <>—</>;
  return (
    <span style={{ whiteSpace: 'nowrap' }}>
      {number != null && number !== '' && (
        <span style={{ marginRight: '0.35rem' }}>
          <NumberBadge number={number} colors={colors} alt={alt} driverName={driver} size="sm" />
        </span>
      )}
      <DriverNameLink name={driver} onOpen={openDriver} />
    </span>
  );
}

// A Cup race's full results in a pop-up, for lists of things that happened
// in a given race: clicking the row opens it (clicks on a driver or team
// name inside the row still open that instead).
// (series: another series' key for its race -- Show All Series.)
function useRaceResults() {
  const [race, setRace] = useState(null);
  const rowProps = (year, raceIndex, series = null) => (year != null && raceIndex != null && raceIndex >= 0
    ? {
        className: 'clickable-row',
        title: 'View the full results',
        onClick: (e) => {
          if (!e.target.closest('button, a')) setRace({ year, raceIndex, series: series && series !== 'cup' ? series : null });
        },
      }
    : {});
  const RaceModal = ({ openDriver }) => (race ? (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) setRace(null); }}>
      <div className="modal-card wide">
        <button className="modal-close" onClick={() => setRace(null)} aria-label="Close">X</button>
        {race.series ? (
          <LowerRaceResultBox series={race.series} year={race.year} raceIndex={race.raceIndex} openDriver={openDriver}
            defaultShowFull onClose={() => setRace(null)} />
        ) : (
          <>
            <RaceResultSummary raceIndex={race.raceIndex} year={race.year} defaultShowFull onClose={() => setRace(null)} />
            <div className="cta-row">
              <button className="cta secondary" onClick={() => setRace(null)}>CLOSE</button>
            </div>
          </>
        )}
      </div>
    </div>
  ) : null);
  return { rowProps, RaceModal };
}

// Show All Series: oldest to newest by the week each race ran (Cup weeks),
// then in the series' order; else the Cup-only lists' usual year sort.
function sortIncidentRows(rows, dir, allSeries) {
  if (!allSeries || !Array.isArray(rows)) return sortByYear(rows, dir);
  const week = (r) => r.week ?? r.race_index ?? ((r.race_number ?? 1) - 1);
  const sorted = rows.map((row, index) => ({ row, index })).sort((a, b) =>
    (Number(a.row.year) || 0) - (Number(b.row.year) || 0)
    || (Number(week(a.row)) || 0) - (Number(week(b.row)) || 0)
    || (a.row.series_rank ?? 0) - (b.row.series_rank ?? 0)
    || a.index - b.index).map((x) => x.row);
  return dir === 'asc' ? sorted : sorted.reverse();
}

// The Series column (Show All Series), in the player's names.
function SeriesCell({ row }) {
  const seriesInfo = useSeriesInfo();
  return <td style={{ whiteSpace: 'nowrap' }}>{seriesInfo.name(row.series_key || 'cup') || row.series_label}</td>;
}

// Merges a row's own class name with the clickable-row props.
function withRowClass(props, className) {
  if (!className) return props;
  return { ...props, className: [className, props.className].filter(Boolean).join(' ') };
}

function Flips({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscFlips(allSeries), [allSeries]);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No flips have been recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Rolls</th></tr></thead>
          <tbody>
            {sortIncidentRows(data, dir, allSeries).map((f, idx) => (
              <tr key={idx} {...rowProps(f.year, f.race_number - 1, f.series_key)}>
                <td>{f.year}</td>
                {allSeries && <SeriesCell row={f} />}
                <td>{f.race_number ?? '—'}</td>
                <td>{f.race_name || f.track}</td>
                <NumberCell number={f.number} colors={f.number_colors} alt={f.number_colors_alt} driver={f.driver} />
                <td><DriverNameLink name={f.driver} onOpen={openDriver} /></td>
                <td>{f.rolls}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

// Cup races where one driver led more than 67% of the laps.
function MostDominantRaces() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscDominantRaces(), []);
  const [dir, setDir] = useYearSort();
  const [byPercent, setByPercent] = useState(false);
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No driver has led more than 67% of a race yet.</EmptyState>;
  const rows = byPercent
    ? [...data].sort((a, b) => b.percent - a.percent || b.laps_led - a.laps_led || a.year - b.year || a.race_number - b.race_number)
    : sortByYear(data, dir);
  return (
    <div>
      <p className="muted" style={{ marginTop: 0 }}>Every race where one driver led more than 67% of the laps.</p>
      <div className="year-sort-row" style={{ gap: '0.5rem' }}>
        <button className={`year-sort-btn${byPercent ? '' : ' active'}`} onClick={() => (byPercent ? setByPercent(false) : setDir(dir === 'desc' ? 'asc' : 'desc'))}>
          {byPercent ? 'Sort by Year' : (dir === 'desc' ? 'Newest First' : 'Oldest First')}
        </button>
        <button className={`year-sort-btn${byPercent ? ' active' : ''}`} onClick={() => setByPercent(true)}>Sort by %</button>
      </div>
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th><th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Laps Led</th><th>%</th><th>Finish</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.year}-${r.race_number}-${r.driver}`} {...rowProps(r.year, r.race_index)}>
                <td>{r.year}</td>
                <td>{r.race_number}</td>
                <td>{r.race_name}</td>
                <NumberCell number={r.number} colors={r.number_colors} alt={r.number_colors_alt} driver={r.driver} />
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.laps_led} / {r.race_laps}</td>
                <td>{r.percent.toFixed(1)}%</td>
                <td title={r.status && r.status !== 'Running' ? r.status : undefined}>{r.finish != null ? ordinal(r.finish) : '—'}{r.status && r.status.startsWith('DNF') ? ' (DNF)' : ''}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function PhotoFinishes({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscPhotoFinishes(allSeries), [allSeries]);
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();
  const [sortMode, setSortMode] = useState('chronological');
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No photo finishes have been recorded yet.</EmptyState>;
  const secs = (m) => (typeof m === 'number' ? `${m.toFixed(3)}s` : '—');
  // Closest = smallest margin between the winner and second place.
  const rows = sortMode === 'closest'
    ? [...data].sort((a, b) => (a.margin ?? 999) - (b.margin ?? 999))
    : sortIncidentRows(data, dir, allSeries);
  const anyThird = data.some((f) => f.three_wide && f.third);
  return (
    <div>
      <div className="cta-row" style={{ marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        <button className={`nav-btn${sortMode === 'chronological' ? ' active' : ''}`} onClick={() => setSortMode('chronological')}>
          SORT CHRONOLOGICALLY
        </button>
        <button className={`nav-btn${sortMode === 'closest' ? ' active' : ''}`} onClick={() => setSortMode('closest')}>
          SORT BY CLOSEST
        </button>
      </div>
      {sortMode === 'chronological' && <YearSortToggle dir={dir} onChange={setDir} />}
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead>
            <tr>
              <th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>Winner</th><th>2nd</th><th>Margin</th>
              {anyThird && <><th>3rd</th><th>Margin</th></>}
            </tr>
          </thead>
          <tbody>
            {rows.map((f, idx) => (
              <tr key={idx} {...rowProps(f.year, f.race_number - 1, f.series_key)}>
                <td>{f.year}</td>
                {allSeries && <SeriesCell row={f} />}
                <td>{f.race_number ?? '—'}</td>
                <td>{f.race_name || f.track}</td>
                <td><DriverWithNumber driver={f.winner} number={f.winner_number} colors={f.winner_number_colors} alt={f.winner_number_colors_alt} openDriver={openDriver} /></td>
                <td><DriverWithNumber driver={f.runner_up} number={f.runner_up_number} colors={f.runner_up_number_colors} alt={f.runner_up_number_colors_alt} openDriver={openDriver} /></td>
                <td>{secs(f.margin)}</td>
                {anyThird && (f.three_wide && f.third
                  ? <>
                      <td><DriverWithNumber driver={f.third} number={f.third_number} colors={f.third_number_colors} alt={f.third_number_colors_alt} openDriver={openDriver} /></td>
                      <td>{secs(f.third_margin)}</td>
                    </>
                  : <><td>—</td><td>—</td></>)}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function Injuries({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscInjuries(allSeries), [allSeries]);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No driver injuries have been recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Team</th><th>Out For</th><th>Substitute</th></tr></thead>
          <tbody>
            {sortIncidentRows(data, dir, allSeries).map((i, idx) => (
              <tr key={idx} {...rowProps(i.year, i.race_index, i.series_key)}>
                <td>{i.year}</td>
                {allSeries && <SeriesCell row={i} />}
                <td>{i.race_index != null ? i.race_index + 1 : '—'}</td>
                <td>{i.race}</td>
                <NumberCell number={i.number} colors={i.number_colors} driver={i.driver} />
                <td><DriverNameLink name={i.driver} onOpen={openDriver} /></td>
                <td>{i.team ? <TeamNameLink name={i.team} onOpen={openTeam} /> : '—'}</td>
                <td>{i.career_ending ? <strong>Career-ending</strong> : `${i.races_missed} race${i.races_missed !== 1 ? 's' : ''}`}</td>
                <td>{i.substitute && i.substitute !== 'TBD' ? <DriverNameLink name={i.substitute} onOpen={openDriver} /> : '—'}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function Suspensions({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscSuspensions(allSeries), [allSeries]);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No driver suspensions have been recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Team</th><th>Length</th><th>Reason</th></tr></thead>
          <tbody>
            {sortIncidentRows(data, dir, allSeries).map((s, idx) => (
              <tr key={idx} {...rowProps(s.year, s.race_index, s.series_key)}>
                <td>{s.year}</td>
                {allSeries && <SeriesCell row={s} />}
                <td>{s.race_index != null ? s.race_index + 1 : '—'}</td>
                <td>{s.race}</td>
                <NumberCell number={s.number} colors={s.number_colors} driver={s.driver} />
                <td><DriverNameLink name={s.driver} onOpen={openDriver} /></td>
                <td>{s.team ? <TeamNameLink name={s.team} onOpen={openTeam} /> : '—'}</td>
                <td style={{ whiteSpace: 'nowrap' }}>{s.races} race{s.races !== 1 ? 's' : ''}</td>
                <td>
                  {s.reason}
                  {s.victim ? <> (incident with <DriverNameLink name={s.victim} onOpen={openDriver} />)</> : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function WinStreaks() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscWinStreaks(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No winning streaks of 2+ races have been recorded yet.</EmptyState>;
  return (
    <div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>Wins in a Row</th><th>From</th><th>Through</th></tr></thead>
          <tbody>
            {data.map((s, idx) => (
              <tr key={idx}>
                <td style={{ whiteSpace: 'nowrap' }}>
                  {(s.numbers || []).length === 0 ? '—' : s.numbers.map((n) => (
                    <span key={n.number} style={{ marginRight: '0.25rem' }}>
                      <NumberBadge number={n.number} colors={n.number_colors} driverName={s.driver} size="sm" />
                    </span>
                  ))}
                </td>
                <td><DriverNameLink name={s.driver} onOpen={openDriver} /></td>
                <td>{s.length}</td>
                <td>{s.start_year} &middot; Race {s.start_race_number} &middot; {s.start_race_name}</td>
                <td>{s.end_year} &middot; Race {s.end_race_number} &middot; {s.end_race_name}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <Modals />
    </div>
  );
}

function IronManStreaks() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscIronManStreaks(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  const years = (r) => `${r.from}–${r.active ? 'present' : r.through}`;
  return (
    <div>
      <div className="section-heading">ALL-TIME STREAKS</div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>Consecutive Starts</th><th>Years</th></tr></thead>
          <tbody>
            {data.all_time.map((r, i) => (
              <tr key={r.driver}>
                <td className="pos-num">{i + 1}</td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.races}</td>
                <td>{years(r)}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div className="section-heading" style={{ marginTop: '1.25rem' }}>ACTIVE STREAKS</div>
      {data.active.length === 0 ? <EmptyState>No active streaks.</EmptyState> : (
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>#</th><th>Driver</th><th>Consecutive Starts</th><th>Since</th></tr></thead>
            <tbody>
              {data.active.map((r, i) => (
                <tr key={r.driver}>
                  <td className="pos-num">{i + 1}</td>
                  <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                  <td>{r.races}</td>
                  <td>{r.from}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      )}
      <Modals />
    </div>
  );
}

function RookiesOfTheYear() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscRookiesOfTheYear(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Rookie of the Year has been crowned yet.</EmptyState>;
  return (
    <div>
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th><th>#</th><th>Driver</th><th>Team</th><th>Pos</th><th>Pts</th><th>Wins</th><th>T5</th><th>T10</th></tr></thead>
          <tbody>
            {data.map((r) => (
              <tr key={r.year}>
                <td>{r.year}</td>
                <td>{r.number != null && r.number !== '' ? <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /> : '—'}</td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.team ? <TeamNameLink name={r.team} onOpen={openTeam} /> : '—'}</td>
                <td className="pos-num">{r.position ?? '—'}</td>
                <td>{r.points ?? '—'}</td>
                <td>{r.wins}</td>
                <td>{r.top5}</td>
                <td>{r.top10}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <Modals />
    </div>
  );
}

function WinlessStreaks() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscWinlessStreaks(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No active previous winners have a winless streak yet.</EmptyState>;
  return (
    <div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>Races Since Win</th><th>Last Win</th></tr></thead>
          <tbody>
            {data.map((s, idx) => (
              <tr key={idx}>
                <NumberCell number={s.number} colors={s.number_colors} driver={s.driver} />
                <td><DriverNameLink name={s.driver} onOpen={openDriver} /></td>
                <td>{s.races_since_win}</td>
                <td>{s.last_win_year} &middot; Race {s.last_win_race_number} &middot; {s.last_win_race_name}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <Modals />
    </div>
  );
}

function Transfers() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscTransfers(), []);
  const [dir, setDir] = useYearSort();
  const { data: knownNames } = useApiData(() => api.knownDriverNames(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No charter transfers or manufacturer changes have been recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      {sortByYear(data, dir).map((yearBlock) => (
        <div key={yearBlock.year}>
          <div className="section-heading">{yearBlock.year}</div>
          {yearBlock.charter_transfers.length > 0 && (
            <div>
              <strong>Charter Transfers:</strong>
              <ul className="list-clean">
                {yearBlock.charter_transfers.map((t, idx) => (
                  <li key={idx}>
                    <HighlightedText text={t} knownNames={knownNames || []} onOpenDriver={openDriver} />
                  </li>
                ))}
              </ul>
            </div>
          )}
          {yearBlock.manufacturer_changes.length > 0 && (
            <div>
              <strong>Manufacturer Changes:</strong>
              <ul className="list-clean">
                {yearBlock.manufacturer_changes.map((t, idx) => (
                  <li key={idx}>
                    <HighlightedText text={t} knownNames={knownNames || []} onOpenDriver={openDriver} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ))}
      <Modals />
    </div>
  );
}

function MostWinsSeason() {
  const { data, error, loading, refetch } = useApiData(() => api.allTimeRecords(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  return (
    <div>
      <Modals />
      <div className="section-heading">MOST WINS IN A SINGLE CUP SEASON</div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>Year</th><th>Wins</th></tr></thead>
          <tbody>
            {data.most_wins_season.map((row, i) => (
              <tr key={i}>
                <td className="pos-num">{i + 1}</td>
                <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                <td>{row.year}</td>
                <td>{row.wins}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

function YoungestOldestWinners() {
  const { data, error, loading, refetch } = useApiData(() => api.allTimeRecords(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  return (
    <div>
      <Modals />
      {[['YOUNGEST CUP RACE WINNERS', data.youngest_winners], ['OLDEST CUP RACE WINNERS', data.oldest_winners]].map(([title, rows]) => (
        <div key={title} style={{ marginBottom: '1rem' }}>
          <div className="section-heading">{title}</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Driver</th><th>Age</th><th>Year</th><th>Race</th></tr></thead>
              <tbody>
                {rows.map((row, i) => (
                  <tr key={i}>
                    <td className="pos-num">{i + 1}</td>
                    <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                    <td>{row.age}</td>
                    <td>{row.year}</td>
                    <td>{row.race}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
    </div>
  );
}

function FirstTimeWinners() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscFirstTimeWinners(), []);
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [sortMode, setSortMode] = useState('chronological');
  const [dir, setDir] = useYearSort();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No first-time winners have been recorded in this save yet.</EmptyState>;

  // The API already returns these oldest-to-newest (chronological).
  const sorted = sortMode === 'chronological' ? sortByYear(data, dir) : [...data];
  if (sortMode === 'earliest') {
    sorted.sort((a, b) => (a.start_number ?? Infinity) - (b.start_number ?? Infinity));
  } else if (sortMode === 'latest') {
    sorted.sort((a, b) => (b.start_number ?? -Infinity) - (a.start_number ?? -Infinity));
  }

  return (
    <div>
      <div className="cta-row" style={{ marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        <button className={`nav-btn${sortMode === 'chronological' ? ' active' : ''}`} onClick={() => setSortMode('chronological')}>
          SORT CHRONOLOGICALLY
        </button>
        <button className={`nav-btn${sortMode === 'earliest' ? ' active' : ''}`} onClick={() => setSortMode('earliest')}>
          SORT BY EARLIEST
        </button>
        <button className={`nav-btn${sortMode === 'latest' ? ' active' : ''}`} onClick={() => setSortMode('latest')}>
          SORT BY LATEST
        </button>
      </div>
      {sortMode === 'chronological' && <YearSortToggle dir={dir} onChange={setDir} />}
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th><th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Team</th><th>Career Start</th></tr></thead>
          <tbody>
            {sorted.map((w, idx) => (
              <tr key={idx} {...rowProps(w.year, w.race_number - 1)}>
                <td>{w.year}</td>
                <td>{w.race_number}</td>
                <td>{w.race_name}</td>
                <NumberCell number={w.number} colors={w.number_colors} driver={w.driver} />
                <td><DriverNameLink name={w.driver} onOpen={openDriver} /></td>
                <td>{w.team ? <TeamNameLink name={w.team} onOpen={openTeam} /> : '—'}</td>
                <td>{w.start_number ? ordinal(w.start_number) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function WeekendSweeps() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscWeekendSweeps(), []);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) {
    return <EmptyState>No weekend sweeps yet — no driver has won races in more than one series in the same weekend.</EmptyState>;
  }
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>#</th><th>Driver</th><th>Year</th><th>Week</th><th>Track</th><th>Series</th></tr>
          </thead>
          <tbody>
            {sortByYear(data, dir).map((s) => (
              <tr key={`${s.year}-${s.week}-${s.driver}`} {...withRowClass(s.series.includes('Cup') ? rowProps(s.year, s.week - 1) : {}, s.series_count >= 3 ? 'lead-row' : '')}>
                <td style={{ whiteSpace: 'nowrap' }}>
                  {s.numbers.map((n) => (
                    <span key={n.series} title={/Series$/.test(n.series) ? n.series : `${n.series} Series`} style={{ marginRight: '0.25rem' }}>
                      <NumberBadge number={n.number} colors={n.number_colors} driverName={s.driver} size="sm" />
                    </span>
                  ))}
                </td>
                <td><DriverNameLink name={s.driver} onOpen={openDriver} /></td>
                <td>{s.year}</td>
                <td>{s.week}</td>
                <td>{s.track}</td>
                <td>{s.series.join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function Disqualifications({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscDisqualifications(allSeries), [allSeries]);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) {
    return <EmptyState>No cars have been disqualified in post-race inspection yet.</EmptyState>;
  }
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead>
            <tr><th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>Car #</th><th>Driver</th><th>Team</th><th>Finished</th><th>Penalty</th></tr>
          </thead>
          <tbody>
            {sortIncidentRows(data, dir, allSeries).map((d, i) => (
              <tr key={`${d.year}-${d.series_key || ''}-${d.race_number}-${d.driver}-${i}`} {...withRowClass(rowProps(d.year, d.race_number - 1, d.series_key), d.won_race ? 'lead-row' : '')}>
                <td>{d.year}</td>
                {allSeries && <SeriesCell row={d} />}
                <td>{d.race_number}</td>
                <td>{d.race}</td>
                <td><NumberBadge number={d.number} colors={d.number_colors} driverName={d.driver} size="sm" /></td>
                <td><DriverNameLink name={d.driver} onOpen={openDriver} /></td>
                <td>{d.team ? <TeamNameLink name={d.team} onOpen={openTeam} /> : '—'}</td>
                <td>{d.finished ? ordinal(d.finished) : '—'}</td>
                <td style={{ whiteSpace: 'nowrap' }}>{d.points_penalty ? `-${d.points_penalty} pts` : '—'}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function PostRaceFights({ allSeries = false }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscPostRaceFights(allSeries), [allSeries]);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) {
    return <EmptyState>No post-race fights yet.</EmptyState>;
  }
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead>
            <tr><th>Year</th>{allSeries && <th>Series</th>}<th>Race #</th><th>Race</th><th>Drivers</th><th>What Happened</th></tr>
          </thead>
          <tbody>
            {sortIncidentRows(data, dir, allSeries).map((f, i) => (
              <tr key={`${f.year}-${f.series_key || ''}-${f.race_number}-${i}`} {...rowProps(f.year, f.race_number - 1, f.series_key)}>
                <td>{f.year}</td>
                {allSeries && <SeriesCell row={f} />}
                <td>{f.race_number}</td>
                <td>{f.race}</td>
                <td>
                  {f.drivers.map((d) => (
                    <div key={d.driver} style={{ whiteSpace: 'nowrap', marginBottom: '0.2rem' }}>
                      <span style={{ marginRight: '0.35rem' }}>
                        <NumberBadge number={d.number} colors={d.number_colors} driverName={d.driver} size="sm" />
                      </span>
                      <DriverNameLink name={d.driver} onOpen={openDriver} />
                    </div>
                  ))}
                </td>
                <td>{f.text}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function PlaceCell({ place, openDriver }) {
  if (!place) return <td>—</td>;
  return (
    <td style={{ whiteSpace: 'nowrap' }}>
      <span style={{ marginRight: '0.35rem' }}>
        <NumberBadge number={place.number} colors={place.number_colors} driverName={place.driver} size="sm" />
      </span>
      <DriverNameLink name={place.driver} onOpen={openDriver} />
    </td>
  );
}

function FinishesTable({ rows, showThird, openDriver, openTeam, emptyText, rowProps = () => ({}) }) {
  if (!rows || rows.length === 0) return <EmptyState>{emptyText}</EmptyState>;
  return (
    <div className="table-scroll">
      <SortTable className="freeze-year">
        <thead>
          <tr>
            <th>Year</th><th>Race #</th><th>Race</th><th>Team</th><th>1st Place</th><th>2nd Place</th>
            {showThird && <th>3rd Place</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.year}-${r.race_number}`} {...rowProps(r.year, r.race_number - 1)}>
              <td>{r.year}</td>
              <td>{r.race_number}</td>
              <td>{r.race}</td>
              <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
              <PlaceCell place={r.first} openDriver={openDriver} />
              <PlaceCell place={r.second} openDriver={openDriver} />
              {showThird && <PlaceCell place={r.third} openDriver={openDriver} />}
            </tr>
          ))}
        </tbody>
      </SortTable>
    </div>
  );
}

function OneTwoFinishes() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscOneTwoFinishes(), []);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="box-title">1-2-3 FINISHES</div>
      <FinishesTable rows={sortByYear(data?.one_two_three, dir)} showThird openDriver={openDriver} openTeam={openTeam} rowProps={rowProps}
        emptyText="No team has swept the top three in a race yet." />
      <div className="box-title" style={{ marginTop: '1.5rem' }}>1-2 FINISHES</div>
      <FinishesTable rows={sortByYear(data?.one_two, dir)} openDriver={openDriver} openTeam={openTeam} rowProps={rowProps}
        emptyText="No team has finished 1-2 in a race yet." />
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function GrandSlams() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscGrandSlams(), []);
  const [dir, setDir] = useYearSort();
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Grand Slams (pole, both stages, the win, most laps led and fastest lap, same weekend) recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th><th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Team</th></tr></thead>
          <tbody>
            {sortByYear(data, dir).map((g, idx) => (
              <tr key={idx} {...rowProps(g.year, g.race_number - 1)}>
                <td>{g.year}</td>
                <td>{g.race_number}</td>
                <td>{g.race_name}</td>
                <NumberCell number={g.number} colors={g.number_colors} driver={g.driver} />
                <td><DriverNameLink name={g.driver} onOpen={openDriver} /></td>
                <td>{g.team ? <TeamNameLink name={g.team} onOpen={openTeam} /> : '—'}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

// Each Cup season's pole leader; click a season for all its poles.
function PoleAwards() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscPoleAwards(), []);
  const [dir, setDir] = useYearSort();
  const [season, setSeason] = useState(null);
  const { rowProps, RaceModal } = useRaceResults();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Cup poles have been won yet.</EmptyState>;
  const open = season != null ? data.find((y) => y.year === season) : null;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead><tr><th>Year</th><th>#</th><th>Driver</th><th>Poles</th></tr></thead>
          <tbody>
            {sortByYear(data, dir).map((y) => (
              <tr key={y.year} className="clickable-row" title={`View every ${y.year} pole`}
                onClick={(e) => { if (!e.target.closest('button, a')) setSeason(y.year); }}>
                <td>{y.year}{!y.complete && <span className="muted"> (in progress)</span>}</td>
                <td style={{ whiteSpace: 'nowrap' }}>
                  {y.leaders.map((l) => (
                    <div key={l.driver} style={{ marginBottom: '0.2rem' }}>
                      <NumberBadge number={l.number} colors={l.number_colors} driverName={l.driver} size="sm" />
                    </div>
                  ))}
                </td>
                <td>
                  {y.leaders.map((l) => (
                    <div key={l.driver} style={{ marginBottom: '0.2rem' }}><DriverNameLink name={l.driver} onOpen={openDriver} /></div>
                  ))}
                </td>
                <td style={{ whiteSpace: 'nowrap' }}>{y.poles}<span className="muted"> of {y.races}</span></td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {open && (
        <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) setSeason(null); }}>
          <div className="modal-card">
            <button className="modal-close" onClick={() => setSeason(null)} aria-label="Close">X</button>
            <div className="section-heading" style={{ marginTop: 0 }}>{open.year} POLE WINNERS</div>
            <div className="table-scroll">
              <SortTable>
                <thead><tr><th>Race #</th><th>Race</th><th>#</th><th>Driver</th><th>Team</th></tr></thead>
                <tbody>
                  {open.pole_list.map((p) => (
                    <tr key={p.race_number} {...rowProps(open.year, p.race_index)}>
                      <td>{p.race_number}</td>
                      <td>{p.race_name}</td>
                      <NumberCell number={p.number} colors={p.number_colors} driver={p.driver} />
                      <td><DriverNameLink name={p.driver} onOpen={openDriver} /></td>
                      <td>{p.team ? <TeamNameLink name={p.team} onOpen={openTeam} /> : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
            <div className="cta-row">
              <button className="cta secondary" onClick={() => setSeason(null)}>CLOSE</button>
            </div>
          </div>
        </div>
      )}
      <RaceModal openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function Families() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscFamilies(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No multi-member racing families found yet.</EmptyState>;
  return (
    <div>
      {data.map((family, idx) => (
        <div className="box" key={idx} style={{ marginBottom: '0.75rem' }}>
          <div className="section-heading" style={{ marginTop: 0 }}>{family.family_name}</div>
          <p className="muted" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
            Combined: {family.total_wins} wins &middot; {family.total_top5} top-5s &middot; {family.total_top10} top-10s &middot;{' '}
            {family.total_starts} starts &middot; {family.total_championships} championship{family.total_championships === 1 ? '' : 's'}
          </p>
          <div className="table-scroll">
            <SortTable>
              <thead>
                <tr><th>Driver</th><th>#</th><th>Wins</th><th>T5</th><th>T10</th><th>Starts</th><th>Titles</th></tr>
              </thead>
              <tbody>
                {family.members.map((m) => (
                  <tr key={m.name}>
                    <td>
                      <DriverNameLink name={m.name} onOpen={openDriver} />
                      {m.active && <span className="tag" style={{ marginLeft: '0.3125rem' }}>ACTIVE</span>}
                      {m.prospect && <span className="tag" style={{ marginLeft: '0.3125rem' }}>PROSPECT</span>}
                    </td>
                    <td><NumberBadge number={m.number} colors={m.number_colors} driverName={m.name} size="sm" /></td>
                    <td>{m.wins}</td>
                    <td>{m.top5}</td>
                    <td>{m.top10}</td>
                    <td>{m.starts}</td>
                    <td>{m.championships}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
      <Modals />
    </div>
  );
}

// Any two Cup drivers, linked by teammates, family, fights, handed-down rides
// and 1-2 finishes.
const DEGREE_LABELS = { family: 'FAMILY', fight: 'FIGHT', teammates: 'TEAMMATES', ride: 'SAME RIDE', one_two: '1-2 FINISH' };

function SixDegrees() {
  const [data, setData] = useState(null);
  const [first, setFirst] = useState('');
  const [second, setSecond] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const { openDriver, Modals } = useNameCardModals();
  const find = async (a, b) => {
    setBusy(true);
    setError(null);
    try {
      const d = await api.historySixDegrees(a, b);
      setData(d);
      if (d.first) { setFirst(d.first); setSecond(d.second); }
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  React.useEffect(() => { find(); }, []);
  if (error && !data) return <ErrorBox error={error} onRetry={() => find()} />;
  if (!data) return <Loading />;
  if (!data.drivers.length) return <EmptyState>No {seriesName('cup')} drivers yet.</EmptyState>;
  const steps = data.chain ? data.chain.length - 1 : null;
  const reach = data.reach;
  return (
    <div className="six-degrees">
      <p className="muted" style={{ marginTop: 0 }}>
        Pick any two drivers from the league's Cup history, and see how few steps it takes to get from one to the other.
      </p>
      <datalist id="six-degrees-drivers">{data.drivers.map((n) => <option key={n} value={n} />)}</datalist>
      <form className="degrees-pick" onSubmit={(e) => { e.preventDefault(); find(first, second); }}>
        <input type="text" list="six-degrees-drivers" aria-label="First driver" placeholder="First driver" value={first} onFocus={(e) => e.target.select()} onChange={(e) => setFirst(e.target.value)} />
        <span className="muted">to</span>
        <input type="text" list="six-degrees-drivers" aria-label="Second driver" placeholder="Second driver" value={second} onFocus={(e) => e.target.select()} onChange={(e) => setSecond(e.target.value)} />
        <button type="submit" className="cta" disabled={busy}>CONNECT</button>
        <button type="button" className="cta secondary" disabled={busy} onClick={() => find()}>SURPRISE ME</button>
      </form>
      <ErrorBox error={error} />
      {data.message && <EmptyState>{data.message}</EmptyState>}
      {data.chain && (
        <div style={{ opacity: busy ? 0.5 : 1 }}>
          <div className="degrees-count">{steps === 0 ? 'SAME DRIVER' : <><span>{steps}</span> DEGREE{steps === 1 ? '' : 'S'} OF SEPARATION</>}</div>
          <ol className="degrees-chain">
            {data.chain.map((d) => (
              <li key={d.name}>
                <div className="degrees-driver">
                  <span className="degrees-badge"><NumberBadge number={d.number} colors={d.number_colors} driverName={d.name} /></span>
                  <span>
                    <span className="degrees-name"><DriverNameLink name={d.name} onOpen={openDriver} /></span>
                    <span className="muted degrees-info">
                      {d.years} · {d.wins} win{d.wins === 1 ? '' : 's'}{d.titles ? ` · ${d.titles} title${d.titles === 1 ? '' : 's'}` : ''}
                    </span>
                  </span>
                </div>
                {d.link && (
                  <div className={`degrees-link ${d.link.kind}`}>
                    <span className="degrees-kind">{DEGREE_LABELS[d.link.kind]}</span>
                    <span>{d.link.text}</span>
                  </div>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}
      {reach && reach.farthest && (
        <p className="muted degrees-reach">
          {data.first} is within six steps of {reach.within.toLocaleString()} of the league's other {reach.total.toLocaleString()} drivers, {reach.average} on average. The farthest away
          is{' '}
          <button type="button" className="degrees-far" disabled={busy} onClick={() => find(data.first, reach.farthest)}>{reach.farthest}</button>,{' '}
          {reach.farthest_steps} step{reach.farthest_steps === 1 ? '' : 's'}.
        </p>
      )}
      <Modals />
    </div>
  );
}

function FemaleDrivers() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscFemaleDrivers(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No female drivers have raced in the {seriesName('cup')} yet.</EmptyState>;
  return (
    <div className="table-scroll">
      <SortTable>
        <thead>
          <tr><th>#</th><th>Driver</th><th>Team</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th><th>Poles</th><th>Titles</th></tr>
        </thead>
        <tbody>
          {data.map((d) => (
            <tr key={d.name}>
              <td><NumberBadge number={d.number} colors={d.number_colors} driverName={d.name} size="sm" /></td>
              <td><DriverNameLink name={d.name} onOpen={openDriver} /></td>
              <td>{d.is_active && d.team !== 'Free Agent' ? <TeamNameLink name={d.team} onOpen={openTeam} /> : d.team}</td>
              <td>{d.starts}</td>
              <td>{d.wins}</td>
              <td>{d.top5}</td>
              <td>{d.top10}</td>
              <td>{d.poles ?? 0}</td>
              <td>{d.championships}</td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      <Modals />
    </div>
  );
}

function RegularSeasonChamps() {
  const { data, error, loading } = useApiData(() => api.historyRegularSeasonChamps(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.length === 0) return <EmptyState>No regular season champions recorded yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
      <SortTable className="freeze-year">
        <thead><tr><th>Year</th><th>#</th><th>Driver</th><th>Team</th><th>Wins</th><th>Pts</th><th>Finish</th></tr></thead>
        <tbody>
          {sortByYear(data, dir).map(r => (
            <tr key={r.year}>
              <td>{r.year}</td>
              <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
              <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
              <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
              <td>{r.wins}</td>
              <td>{r.points}</td>
              <td>{r.final_position ? ordinal(r.final_position) : '--'}</td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      <Modals />
      </div>
    </div>
  );
}

// Who'd have won each Cup title under the two championship formats the
// league isn't using (Full Season, Chase, Playoffs), replayed from the
// season's results.
const COLLEGE_COLUMNS = [
  ['titles', 'National Titles'], ['conference_titles', 'Conf. Titles'], ['playoffs', 'Playoff Spots'], ['wins', 'Wins'],
  ['top5', 'Top 5s'], ['top10', 'Top 10s'], ['poles', 'Poles'], ['starts', 'Starts'], ['drivers', 'Drivers'],
];

// The College Series: every season's champions and each school's record.
function Colleges() {
  const { data, error, loading } = useApiData(() => api.historyMiscColleges(), []);
  const [dir, setDir] = useYearSort();
  const [conference, setConference] = useState('All');
  const { openDriver, openCollege, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const champ = (c) => (c ? (
    <>
      <div style={{ whiteSpace: 'nowrap' }}>
        <NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" />{' '}
        <DriverNameLink name={c.driver} onOpen={openDriver} />
      </div>
      <div className="muted" style={{ fontSize: '0.9em' }}><CollegeNameLink name={c.college} onOpen={openCollege} /></div>
    </>
  ) : '--');
  const rows = data.colleges.filter((c) => conference === 'All' || c.conference === conference).sort((a, b) => {
    const key = ['titles', 'conference_titles', 'wins', 'top5', 'top10'].find((k) => a[k] !== b[k]);
    return key ? b[key] - a[key] : a.name.localeCompare(b.name);
  });
  return (
    <div>
      <div className="section-heading">CHAMPIONS</div>
      {data.champions.length === 0 ? <p className="muted">No College Series season has finished yet.</p> : (
        <>
          <YearSortToggle dir={dir} onChange={setDir} />
          <div className="table-scroll">
            <SortTable className="freeze-year">
              <thead><tr><th>Year</th><th>National</th>{data.conferences.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>
                {sortByYear(data.champions, dir).map((r) => (
                  <tr key={r.year}>
                    <td>{r.year}</td>
                    <td>{champ(r.national)}</td>
                    {data.conferences.map((c) => <td key={c}>{champ(r.conferences[c])}</td>)}
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </>
      )}
      <div className="section-heading" style={{ marginTop: '1.5rem' }}>ALL-TIME BY COLLEGE</div>
      <div className="year-sort-row" style={{ gap: '0.375rem' }}>
        {['All', ...data.conferences].map((c) => (
          <button key={c} className={`year-sort-btn${conference === c ? ' active' : ''}`} onClick={() => setConference(c)}>{c}</button>
        ))}
      </div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>College</th><th>Conf.</th>{COLLEGE_COLUMNS.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.name}>
                <td style={{ whiteSpace: 'nowrap' }}><CollegeNameLink name={c.name} onOpen={openCollege} /></td>
                <td>{c.conference}</td>
                {COLLEGE_COLUMNS.map(([k]) => <td key={k}>{c[k]}</td>)}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <Modals />
    </div>
  );
}

function MostPopularDriver() {
  const { data, error, loading } = useApiData(() => api.historyMiscMostPopularDriver(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.rows.length === 0) return <EmptyState>No Most Popular Driver has been voted yet.</EmptyState>;
  // Real-life winners from before the game have no page to open.
  const name = (r) => (r.linked ? <DriverNameLink name={r.driver} onOpen={openDriver} /> : r.driver);
  const who = (r) => (
    <span style={{ whiteSpace: 'nowrap' }}>
      {r.number !== null && r.number !== undefined && r.number !== '' && (
        <><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" />{' '}</>
      )}
      {name(r)}
    </span>
  );
  return (
    <div>
      <div>
        <div>
          <div className="section-heading">WINNERS</div>
          <YearSortToggle dir={dir} onChange={setDir} />
          <div className="table-scroll" style={{ maxHeight: '32rem', overflowY: 'auto' }}>
            <SortTable className="freeze-year">
              <thead><tr><th>Year</th><th>Driver</th></tr></thead>
              <tbody>
                {sortByYear(data.rows, dir).map((r) => (
                  <tr key={r.year}><td>{r.year}</td><td>{who(r)}</td></tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
        <div style={{ marginTop: '1.5rem' }}>
          <div className="section-heading">MOST AWARDS</div>
          <SortTable>
            <thead><tr><th>Driver</th><th>Awards</th><th>Years</th></tr></thead>
            <tbody>
              {data.leaders.map((t) => (
                <tr key={t.driver}>
                  <td>{name(t)}</td>
                  <td>{t.awards}</td>
                  <td className="muted">{t.first === t.last ? t.first : `${t.first}\u2013${t.last}`}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
          {data.favorites.length > 0 && (
            <>
              <div className="section-heading" style={{ marginTop: '1rem' }}>FAN FAVORITES TODAY</div>
              <SortTable>
                <thead><tr><th>Driver</th><th>Popularity</th><th>Awards</th></tr></thead>
                <tbody>
                  {data.favorites.map((f) => (
                    <tr key={f.driver}>
                      <td>{who(f)}</td>
                      <td>{f.popularity.toFixed(1)}</td>
                      <td>{f.awards || '--'}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </>
          )}
        </div>
      </div>
      <Modals />
    </div>
  );
}

function OtherFormatChampions() {
  const { data, error, loading } = useApiData(() => api.historyMiscOtherFormatChampions(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.rows.length === 0) return <EmptyState>No {seriesName('cup')} season has finished yet.</EmptyState>;
  const cell = (c, champ) => (c ? (
    <span style={{ whiteSpace: 'nowrap' }}>
      <NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" />{' '}
      <DriverNameLink name={c.driver} onOpen={openDriver} />
      {champ && c.driver !== champ && <span className="muted" title="Not the real champion"> *</span>}
    </span>
  ) : '--');
  const diff = (f) => data.rows.filter((r) => r[f.key] && r[f.key].driver !== r.champion?.driver).length;
  return (
    <div>
      <p className="muted">
        Each {seriesName('cup')} title as it was won ({data.current_label}), and who would have won it under the other two formats, replayed from that season's results. * = a different champion.
      </p>
      <p className="muted">
        {data.formats.map((f) => `${f.label}: ${f.note} (${diff(f)} different of ${data.rows.length})`).join(' · ')}
      </p>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead>
            <tr><th>Year</th><th>{data.current_label} (Actual)</th>{data.formats.map((f) => <th key={f.key}>{f.label}</th>)}</tr>
          </thead>
          <tbody>
            {sortByYear(data.rows, dir).map((r) => (
              <tr key={r.year}>
                <td>{r.year}</td>
                <td>{cell(r.champion)}</td>
                {data.formats.map((f) => <td key={f.key}>{cell(r[f.key], r.champion?.driver)}</td>)}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', marginTop: '1rem' }}>
        {data.formats.map((f) => (
          <div key={f.key} style={{ flex: '1 1 16rem' }}>
            <div className="section-heading">MOST {f.label.toUpperCase()} TITLES</div>
            <SortTable>
              <thead><tr><th>Driver</th><th>Titles</th><th>Actual</th></tr></thead>
              <tbody>
                {(data.leaders[f.key] || []).map((t) => (
                  <tr key={t.driver}>
                    <td><DriverNameLink name={t.driver} onOpen={openDriver} /></td>
                    <td>{t.titles}</td>
                    <td>{t.actual}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        ))}
      </div>
      <Modals />
    </div>
  );
}

// Every Cup car generation: a strip of buttons (first-last year), then the
// chosen car's tile -- its description or features, races, first race,
// champions, every race winner and wins by make. Names can be edited.
function CarGenerations() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [sel, setSel] = useState(null);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const { openDriver, Modals } = useNameCardModals();
  const stripRef = React.useRef(null);
  React.useEffect(() => { api.historyMiscCarGenerations().then(setData).catch(setError); }, []);
  React.useEffect(() => {
    const strip = stripRef.current;
    const btn = strip && strip.querySelector('.gen-btn.active');
    if (btn) strip.scrollLeft = btn.offsetLeft - strip.clientWidth / 2 + btn.clientWidth / 2;
  }, [data, sel]);
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  const gen = data.find((g) => g.gen === sel) || data.find((g) => g.current) || data[data.length - 1];
  const saveName = async (name) => {
    setBusy(true);
    try { setData(await api.renameCarGeneration(gen.gen, name)); setEditing(null); } catch (e) { setError(e); }
    setBusy(false);
  };
  const maxMake = Math.max(1, ...gen.wins_by_make.map((m) => m.wins));
  const league = !gen.real;
  return (
    <div>
      <div className="gen-strip" ref={stripRef}>
        {data.map((g) => (
          <button key={g.gen} type="button" className={`gen-btn${g.gen === gen.gen ? ' active' : ''}`} onClick={() => { setSel(g.gen); setEditing(null); }}>
            <span className="gen-btn-name">{g.name}</span>
            <span className="gen-btn-years">{g.start}–{g.end}</span>
          </button>
        ))}
      </div>
      <div className={`gen-tile${gen.current ? ' current' : ''}`}>
        <div className="gen-tile-head">
          {editing !== null ? (
            <span style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <input type="text" className="setting-text" value={editing} maxLength={30} autoFocus aria-label="Generation name"
                onChange={(e) => setEditing(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') saveName(editing); }} />
              <button type="button" className="opt-btn active" disabled={busy} onClick={() => saveName(editing)}>Save</button>
              <button type="button" className="opt-btn" disabled={busy} onClick={() => setEditing(null)}>Cancel</button>
              {gen.name !== gen.default_name && (
                <button type="button" className="link-btn" disabled={busy} onClick={() => saveName('')}>Reset to "{gen.default_name}"</button>
              )}
            </span>
          ) : (
            <>
              <span className="gen-tile-name">{gen.name}</span>
              {gen.current && <span className="gen-pill">CURRENT</span>}
              <button type="button" className="link-btn" style={{ marginLeft: 'auto' }} onClick={() => setEditing(gen.name)}>Edit name</button>
            </>
          )}
        </div>
        <div className="muted">{gen.end - gen.start + 1} season{gen.end === gen.start ? '' : 's'}</div>
        {gen.features.length > 0 ? (
          <div className="gen-feats">
            {gen.features.map((f) => <div key={f.key}><b>{f.name}.</b> {f.description}</div>)}
          </div>
        ) : (
          <div className="gen-feats"><div>{gen.description}</div></div>
        )}
        <div className={league ? 'gen-grid' : ''}>
          <div>
            {league && (
              <>
                <div className="gen-label">RACES</div>
                <div className="gen-stat">{gen.races}</div>
                {gen.first_race && (
                  <>
                    <div className="gen-label">{gen.gen === 7 ? 'FIRST RACE IN THIS LEAGUE' : 'FIRST RACE'}</div>
                    <div style={{ marginBottom: '0.6rem' }}>{gen.first_race.year} {gen.first_race.race} · won by <DriverNameLink name={gen.first_race.driver} onOpen={openDriver} /></div>
                  </>
                )}
              </>
            )}
            <div className="gen-label">CHAMPIONS</div>
            {gen.champions.length === 0 ? <p className="muted">No champion yet.</p> : (
              <div className="gen-scroll" style={league ? undefined : { maxWidth: '32rem' }}>
                <SortTable>
                  <thead><tr><th>Year</th><th>#</th><th>Driver</th><th>Wins</th></tr></thead>
                  <tbody>
                    {gen.champions.map((c) => (
                      <tr key={c.year}>
                        <td>{c.year}</td>
                        <td><NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /></td>
                        <td><DriverNameLink name={c.driver} onOpen={openDriver} /></td>
                        <td>{c.wins}</td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            )}
          </div>
          {league && (
            <div>
              <div className="gen-label">MOST WINS</div>
              {gen.most_wins.length === 0 ? <p className="muted">No races yet.</p> : (
                <div className="gen-scroll">
                  <SortTable>
                    <thead><tr><th></th><th>#</th><th>Driver</th><th>Wins</th></tr></thead>
                    <tbody>
                      {gen.most_wins.map((w, i) => (
                        <tr key={w.driver}>
                          <td>{i + 1}</td>
                          <td><NumberBadge number={w.number} colors={w.number_colors} driverName={w.driver} size="sm" /></td>
                          <td><DriverNameLink name={w.driver} onOpen={openDriver} /></td>
                          <td>{w.wins}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              )}
            </div>
          )}
          {league && gen.wins_by_make.length > 0 && (
            <div>
              <div className="gen-label">WINS BY MAKE</div>
              {gen.wins_by_make.map((m) => (
                <div key={m.make} className="gen-bar-row">
                  <span className="gen-bar-label"><ManufacturerNameLink name={m.make} /></span>
                  <span className="gen-bar" style={{ width: `${(m.wins / maxMake) * 9}rem`, background: m.color }} />
                  <span>{m.wins}</span>
                </div>
              ))}
            </div>
          )}
        </div>
        {gen.gen === 7 && <p className="muted" style={{ marginTop: '0.6rem' }}>Races and wins count this league's seasons only.</p>}
      </div>
      <Modals />
    </div>
  );
}

// "1-4, 9, 12-36" from [1, 2, 3, 4, 9, 12, ..., 36].
function raceRanges(races) {
  const parts = [];
  let start = null;
  let prev = null;
  for (const { race_number: n } of races) {
    if (start === null) { start = prev = n; continue; }
    if (n === prev + 1) { prev = n; continue; }
    parts.push(start === prev ? `${start}` : `${start}–${prev}`);
    start = prev = n;
  }
  if (start !== null) parts.push(start === prev ? `${start}` : `${start}–${prev}`);
  return parts.join(', ');
}

function PointsLeaders() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscPointsLeaders(), []);
  const { openDriver, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No races have been run yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      {sortByYear(data, dir).map((season) => (
        <div key={season.year}>
          <div className="section-heading">{season.year}{season.in_progress ? ' (in progress)' : ''}</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Driver</th><th>Races Led</th><th>Races</th></tr></thead>
              <tbody>
                {season.leaders.map((l) => (
                  <tr key={l.driver} className={l.led_after_last_race ? 'lead-row' : ''}>
                    <td><NumberBadge number={l.number} colors={l.number_colors} driverName={l.driver} size="sm" /></td>
                    <td><DriverNameLink name={l.driver} onOpen={openDriver} /></td>
                    <td>{l.races_led}</td>
                    <td title={l.races.map((r) => `Race ${r.race_number}: ${r.race_name}`).join('\n')}>{raceRanges(l.races)}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
      <Modals />
    </div>
  );
}

function CrownJewels() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscCrownJewels(), []);
  const { openDriver, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  const n = data.races.length;
  const name = (r) => (r.linkable ? <DriverNameLink name={r.driver} onOpen={openDriver} /> : r.driver);
  const wonList = (won) => (
    <ul className="list-clean" style={{ margin: '0.25rem 0 0' }}>
      {won.map((w) => <li key={w.race} style={{ padding: '0.15rem 0' }}>{w.label} Winner</li>)}
    </ul>
  );
  return (
    <div>
      <div className="section-heading">ALL {n} CROWN JEWELS</div>
      {data.complete.length === 0
        ? <p className="muted">Nobody yet.</p>
        : (
          <>
            <YearSortToggle dir={dir} onChange={setDir} />
            <div className="table-scroll">
              <SortTable>
                <thead><tr><th style={{ width: '6rem' }}>Completed</th><th style={{ width: '12rem' }}>Driver</th><th>Crown Jewel Wins</th></tr></thead>
                <tbody>
                  {sortByYear(data.complete, dir).map((r) => (
                    <tr key={r.driver}>
                      <td style={{ verticalAlign: 'top' }}>{r.year}</td>
                      <td style={{ verticalAlign: 'top' }}>{name(r)}</td>
                      <td>{wonList(r.won)}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          </>
        )}
      <div className="section-heading" style={{ marginTop: '1.25rem' }}>ACTIVE DRIVERS ONE AWAY ({n - 1}/{n})</div>
      {data.one_away.length === 0
        ? <p className="muted">No active drivers are one crown jewel away.</p>
        : (
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th style={{ width: '3.5rem' }}>#</th><th style={{ width: '12rem' }}>Driver</th><th>Crown Jewel Wins</th><th style={{ width: '10rem' }}>Still Needs</th></tr></thead>
              <tbody>
                {data.one_away.map((r) => (
                  <tr key={r.driver}>
                    <td style={{ verticalAlign: 'top' }}>{r.number != null ? <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /> : '—'}</td>
                    <td style={{ verticalAlign: 'top' }}>{name(r)}</td>
                    <td>{wonList(r.won)}</td>
                    <td style={{ verticalAlign: 'top' }}><strong>{r.missing.join(', ')}</strong></td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        )}
      <Modals />
    </div>
  );
}

function Razzies() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscRazzies(), []);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Razzies yet.</EmptyState>;
  return (
    <div>
      {data.map((list) => (
        <div key={list.title} style={{ marginBottom: '1.25rem' }}>
          <div className="section-heading">{list.title.toUpperCase()}</div>
          {list.rows.length === 0
            ? <p className="muted" style={{ margin: '0 0 0.75rem' }}>Nobody yet.</p>
            : (
              <div className="table-scroll">
                <SortTable>
                  <thead><tr><th style={{ width: '3rem' }}>Rank</th><th style={{ width: '3.5rem' }}>#</th><th>Driver</th><th style={{ width: '7rem' }}>{list.label}</th></tr></thead>
                  <tbody>
                    {list.rows.map((r, i) => (
                      <tr key={r.driver}>
                        <td className="pos-num">{i + 1}</td>
                        <td>{r.number != null ? <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /> : '—'}</td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        <td>{typeof r.value === 'number' && !Number.isInteger(r.value) ? r.value.toFixed(1) : r.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            )}
        </div>
      ))}
      <Modals />
    </div>
  );
}

function RookieClasses() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscRookieClasses(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();
  const [sortMode, setSortMode] = useState('chronological');
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No rookie classes yet.</EmptyState>;
  const classes = sortMode === 'chronological'
    ? sortByYear(data, dir)
    : data.filter((c) => c.class_rank != null)
      .sort((a, b) => (sortMode === 'greatest' ? a.class_rank - b.class_rank : b.class_rank - a.class_rank));
  const modeBtn = (key, label) => (
    <button className={`nav-btn${sortMode === key ? ' active' : ''}`} onClick={() => setSortMode(key)}>{label}</button>
  );
  return (
    <div>
      <div className="cta-row" style={{ marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        {modeBtn('chronological', 'SORT CHRONOLOGICALLY')}
        {modeBtn('greatest', 'GREATEST CLASSES')}
        {modeBtn('weakest', 'WEAKEST CLASSES')}
      </div>
      {sortMode === 'chronological' && <YearSortToggle dir={dir} onChange={setDir} />}
      {classes.map((c) => (
        <div key={c.year} style={{ marginBottom: '1.25rem' }}>
          <div className="section-heading">
            {sortMode !== 'chronological' && `#${c.class_rank} · `}{c.year} ROOKIE CLASS{c.in_progress ? ' (IN PROGRESS)' : ''}
          </div>
          <div className="muted" style={{ margin: '0 0 0.4rem' }}>
            {c.size} {c.size === 1 ? 'rookie' : 'rookies'} · {c.totals.championships} {c.totals.championships === 1 ? 'title' : 'titles'} · {c.totals.wins} wins · {c.totals.top5} top 5s · {c.totals.top10} top 10s
          </div>
          <div className="table-scroll">
            <SortTable>
              <thead>
                <tr><th>#</th><th>Driver</th><th>Rookie Team</th><th>Starts</th><th>Wins</th><th>Top 5</th><th>Top 10</th><th>Titles</th><th>Avg Fin</th></tr>
              </thead>
              <tbody>
                {c.drivers.map((d) => (
                  <tr key={d.driver}>
                    <td>{d.number ? <NumberBadge number={d.number} colors={d.number_colors} driverName={d.driver} size="sm" /> : '—'}</td>
                    <td><DriverNameLink name={d.driver} onOpen={openDriver} /></td>
                    <td>{d.team ? <TeamNameLink name={d.team} onOpen={openTeam} /> : '—'}</td>
                    <td>{d.starts}</td>
                    <td>{d.wins}</td>
                    <td>{d.top5}</td>
                    <td>{d.top10}</td>
                    <td>{d.championships}</td>
                    <td>{d.avg_finish != null ? Number(d.avg_finish).toFixed(1) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
      <Modals />
    </div>
  );
}

function ScheduleChanges() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscScheduleChanges(), []);
  const [dir, setDir] = useYearSort();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No offseason schedule changes yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      {sortByYear(data, dir).map((season) => (
        <div key={season.year} style={{ marginBottom: '1.25rem' }}>
          <div className="section-heading">{season.year}</div>
          {season.changes.length === 0
            ? <p className="muted" style={{ margin: '0 0 0.75rem' }}>No changes.</p>
            : (
              <ul className="list-clean">
                {season.changes.map((c, i) => (
                  <li key={i}>{c.kind && <strong>{c.kind}: </strong>}{c.detail}</li>
                ))}
              </ul>
            )}
        </div>
      ))}
    </div>
  );
}

// Pop-up with one year's full results for an exhibition race (All-Star
// Race + Open, The Clash, or both Duels), opened by clicking a year.
export function ExhibitionResultsModal({ kind, year, onClose, openDriver, autoEventsSection = null }) {
  const { data, error, loading } = useApiData(() => api.historyExhibitionResults(kind, year), [kind, year]);
  // The section whose Race Events are open (by index); NASCAR Classics opens
  // one straight away.
  const [eventsFor, setEventsFor] = useState(autoEventsSection);
  // Opened to watch a race (NASCAR Classics): the results stay hidden until
  // its Race Events are closed.
  const [watching, setWatching] = useState(autoEventsSection != null);
  const eventsSection = data && eventsFor != null ? data.sections[eventsFor] : null;
  if (watching && eventsSection && (eventsSection.race_events || []).length > 0) {
    return (
      <RaceEventsModal title={`${year} ${eventsSection.title}`.toUpperCase()} trackType={eventsSection.track_type} events={eventsSection.race_events}
        rows={eventsSection.rows} scheduledLaps={eventsSection.laps} onClose={() => { setEventsFor(null); setWatching(false); }} />
    );
  }
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div>
          <div className="section-heading">{data ? data.title : `${year}`}</div>
          {loading && <Loading />}
          {error && <ErrorBox error={error} />}
          {eventsSection && (eventsSection.race_events || []).length > 0 && (
            <RaceEventsModal title={`${year} ${eventsSection.title}`.toUpperCase()} trackType={eventsSection.track_type} events={eventsSection.race_events}
              rows={eventsSection.rows} scheduledLaps={eventsSection.laps} onClose={() => setEventsFor(null)} />
          )}
          {data && data.sections.map((section, sectionIndex) => (
            <div key={section.title}>
              <div className="section-heading">{section.title}</div>
              {section.note && <p className="muted" style={{ marginTop: 0 }}>{section.note}</p>}
              {(section.race_events || []).length > 0 && (
                <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
                  <button className="cta secondary" onClick={() => setEventsFor(sectionIndex)}>RACE EVENTS</button>
                  <StartingLineupButton title={`${year} ${section.title}`.toUpperCase()} rows={section.rows} />
                </div>
              )}
              <div className="table-scroll">
                <SortTable>
                  <thead>
                    <tr>
                      <th>Pos</th><th>#</th><th>Driver</th>
                      {section.kind === 'clash' && <th>Team</th>}
                      {section.kind === 'duel' && !section.note && <th>Pts</th>}
                      {section.kind === 'duel' && !section.note && <th></th>}
                      {section.kind !== 'duel' && section.rows.some((r) => r.status) && <th>Status</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {section.rows.map((r) => (
                      <tr key={`${r.position}-${r.driver}`} className={r.position === 1 ? 'lead-row' : ''}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        {section.kind === 'clash' && <td>{r.team}</td>}
                        {section.kind === 'duel' && !section.note && <td>{r.duel_points || ''}</td>}
                        {section.kind === 'duel' && !section.note && (
                          <td>
                            {r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>}{' '}
                            {r.transfer_status === 'transferred' && <span className="tag win">TRANSFERRED</span>}
                            {r.transfer_status === 'speed' && <span className="tag">IN ON SPEED</span>}
                            {r.transfer_status === 'guaranteed' && <span className="tag">GUARANTEED</span>}
                            {r.transfer_status === 'dnq' && <span className="tag dnq">DNQ</span>}
                          </td>
                        )}
                        {section.kind !== 'duel' && section.rows.some((x) => x.status) && <td className="muted">{r.status || '—'}</td>}
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// The Year cell on the exhibition-winner tables: click for that race's results.
function YearResultsButton({ year, onOpen }) {
  return (
    <button className="driver-name-link" onClick={() => onOpen(year)} title={`View the ${year} results`}>
      {year}
    </button>
  );
}

function AllStarWinners() {
  const { data, error, loading } = useApiData(() => api.historyAllstarWinners(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, Modals } = useNameCardModals();
  const [resultsYear, setResultsYear] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.length === 0) return <EmptyState>No All-Star races completed yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
      <SortTable className="freeze-year">
        <thead><tr><th>Year</th><th>Winner</th><th>Open Winner</th><th>Track</th></tr></thead>
        <tbody>
          {sortByYear(data, dir).map(r => (
            <tr key={r.year}>
              <td><YearResultsButton year={r.year} onOpen={setResultsYear} /></td>
              <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /> <DriverNameLink name={r.driver} onOpen={openDriver} /></td>
              <td>{r.open_driver
                ? <><NumberBadge number={r.open_number} colors={r.open_number_colors} driverName={r.open_driver} size="sm" /> <DriverNameLink name={r.open_driver} onOpen={openDriver} /></>
                : '—'}</td>
              <td>{r.track}</td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      </div>
      {resultsYear && <ExhibitionResultsModal kind="allstar" year={resultsYear} onClose={() => setResultsYear(null)} openDriver={openDriver} />}
      <Modals />
    </div>
  );
}

function ClashWinners() {
  const { data, error, loading, refetch } = useApiData(() => api.historyClashWinners(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [resultsYear, setResultsYear] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Clash races completed yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
      <SortTable className="freeze-year">
        <thead><tr><th>Year</th><th>Winner</th><th>Team</th><th>Field</th></tr></thead>
        <tbody>
          {sortByYear(data, dir).map(r => (
            <tr key={r.year}>
              <td><YearResultsButton year={r.year} onOpen={setResultsYear} /></td>
              <td>
                <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" />{' '}
                <DriverNameLink name={r.driver} onOpen={openDriver} />
              </td>
              <td>{r.team ? <TeamNameLink name={r.team} onOpen={openTeam} /> : null}</td>
              <td>{r.field_size ? `${r.field_size} cars` : ''}</td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      {resultsYear && <ExhibitionResultsModal kind="clash" year={resultsYear} onClose={() => setResultsYear(null)} openDriver={openDriver} />}
      <Modals />
      </div>
    </div>
  );
}

function DuelWinners() {
  const { data, error, loading, refetch } = useApiData(() => api.historyDuelWinners(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [resultsYear, setResultsYear] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No Duel races completed yet.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
      <SortTable className="freeze-year">
        <thead><tr><th>Year</th><th>Duel 1 Winner</th><th>Duel 2 Winner</th></tr></thead>
        <tbody>
          {sortByYear(data, dir).map(r => (
            <tr key={r.year}>
              <td><YearResultsButton year={r.year} onOpen={setResultsYear} /></td>
              <td>
                {r.duel1_driver ? (
                  <>
                    <NumberBadge number={r.duel1_number} colors={r.duel1_number_colors} driverName={r.duel1_driver} size="sm" />{' '}
                    <DriverNameLink name={r.duel1_driver} onOpen={openDriver} />
                    {r.duel1_team ? <> (<TeamNameLink name={r.duel1_team} onOpen={openTeam} />)</> : ''}
                  </>
                ) : <span className="muted">—</span>}
              </td>
              <td>
                {r.duel2_driver ? (
                  <>
                    <NumberBadge number={r.duel2_number} colors={r.duel2_number_colors} driverName={r.duel2_driver} size="sm" />{' '}
                    <DriverNameLink name={r.duel2_driver} onOpen={openDriver} />
                    {r.duel2_team ? <> (<TeamNameLink name={r.duel2_team} onOpen={openTeam} />)</> : ''}
                  </>
                ) : <span className="muted">—</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      {resultsYear && <ExhibitionResultsModal kind="duel" year={resultsYear} onClose={() => setResultsYear(null)} openDriver={openDriver} />}
      <Modals />
      </div>
    </div>
  );
}

// Series switched off in the Commissioner after they'd crowned a champion.
function DefunctSeries() {
  const { data, error, loading, refetch } = useApiData(() => api.historyMiscDefunctSeries(), []);
  const [dir, setDir] = useYearSort();
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No series have been shut down.</EmptyState>;
  return (
    <div>
      <YearSortToggle dir={dir} onChange={setDir} />
      {data.map((s) => (
        <div key={s.key} style={{ marginBottom: '1.75rem' }}>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>{s.name.toUpperCase()}</div>
          <p className="muted" style={{ marginTop: 0, fontSize: '0.9rem' }}>
            {s.first === s.last ? s.first : `${s.first}–${s.last}`}
            {s.most_titles && (
              <> · Most titles: {s.most_titles.drivers.map((n, i) => (
                <React.Fragment key={n}>{i > 0 && ', '}<DriverNameLink name={n} onOpen={openDriver} /></React.Fragment>
              ))} ({s.most_titles.titles})</>
            )}
          </p>
          <div className="table-scroll">
            <SortTable className="freeze-year">
              <thead><tr><th>Year</th><th>#</th><th>Champion</th><th>Wins</th><th>Points</th></tr></thead>
              <tbody>
                {sortByYear(s.champions, dir).map((c) => (
                  <tr key={c.year}>
                    <td>{c.year}</td>
                    <NumberCell number={c.number} colors={c.number_colors} driver={c.driver} />
                    <td><DriverNameLink name={c.driver} onOpen={openDriver} /></td>
                    <td>{c.wins ?? '—'}</td>
                    <td>{c.points != null ? c.points.toLocaleString() : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
      <Modals />
    </div>
  );
}

const MISC_COMPONENTS = {
  'Rivalry Tracker': Rivalries,
  'Flips': Flips,
  'Photo Finishes': PhotoFinishes,
  'Injuries': Injuries,
  'Suspensions': Suspensions,
  'Win Streaks': WinStreaks,
  'Winless Streaks': WinlessStreaks,
  'Iron Man Streaks': IronManStreaks,
  'Rookie of the Year': RookiesOfTheYear,
  'Transfers': Transfers,
  'First-Time Winners': FirstTimeWinners,
  'Most Wins (Season)': MostWinsSeason,
  'Youngest/Oldest Winners': YoungestOldestWinners,
  'Grand Slams': GrandSlams,
  'Weekend Sweeps': WeekendSweeps,
  '1-2 Finishes': OneTwoFinishes,
  'Disqualifications': Disqualifications,
  'Post-Race Fights': PostRaceFights,
  'Families': Families,
  'Six Degrees': SixDegrees,
  'Olympic Medals': OlympicMedals,
  'Female Drivers': FemaleDrivers,
  'Regular Season Champs': RegularSeasonChamps,
  'Other Format Champions': OtherFormatChampions,
  'Most Popular Driver': MostPopularDriver,
  'Colleges': Colleges,
  'Car Generations': CarGenerations,
  'Points Leaders': PointsLeaders,
  'Pole Awards': PoleAwards,
  'Most Dominant Races': MostDominantRaces,
  'Rookie Classes': RookieClasses,
  'Crown Jewels': CrownJewels,
  'Razzies': Razzies,
  'Defunct Series': DefunctSeries,
  'Schedule Changes': ScheduleChanges,
  'All-Star Winners': AllStarWinners,
  'Clash Winners': ClashWinners,
  'NASCAR Rally': () => <SpecialEventWinners eventKey="rally" />,
  'Prelude to the Dream': () => <SpecialEventWinners eventKey="prelude" />,
  '6 Hours of NASCAR': () => <SpecialEventWinners eventKey="six_hours" />,
  'Manufacturers Challenge': () => <SpecialEventWinners eventKey="manufacturers" />,
  'Duel Winners': DuelWinners,
};

// The incident lists Show All Series covers (the rest are Cup Series lists).
const ALL_SERIES_TABS = ['Photo Finishes', 'Flips', 'Injuries', 'Suspensions', 'Disqualifications', 'Post-Race Fights'];

// The optional exhibitions' tabs show once they're on (or have been run).
const SPECIAL_TABS = { 'NASCAR Rally': 'rally', 'Prelude to the Dream': 'prelude', '6 Hours of NASCAR': 'six_hours', 'Manufacturers Challenge': 'manufacturers' };

// Manufacturers Challenge: wins by make, and the drivers who've won the race.
function MakeChallengeLeaders({ data, openDriver }) {
  const makes = {};
  const drivers = {};
  data.forEach((r) => {
    if (r.team) {
      const m = makes[r.team] || (makes[r.team] = { make: r.team, color: r.team_color, wins: 0, years: [] });
      m.wins += 1; m.years.push(r.year); m.color = r.team_color || m.color;
    }
    if (r.winner) {
      const d = drivers[r.winner] || (drivers[r.winner] = { driver: r.winner, wins: 0, years: [] });
      d.wins += 1; d.years.push(r.year);
    }
  });
  const byWins = (a, b) => b.wins - a.wins || Math.max(...b.years) - Math.max(...a.years);
  const swatch = (color) => <span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: color, borderRadius: 2, marginRight: '0.4em', boxShadow: '0 0 0 1px rgba(255,255,255,0.35)' }} />;
  const years = (ys) => [...ys].sort((a, b) => a - b).join(', ');
  return (
    <div style={{ marginBottom: '1rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>WINS BY MANUFACTURER</div>
      <div className="table-scroll" style={{ marginBottom: '0.75rem' }}>
        <SortTable>
          <thead><tr><th>Manufacturer</th><th>Wins</th><th>Years</th></tr></thead>
          <tbody>
            {Object.values(makes).sort(byWins).map((m) => (
              <tr key={m.make}><td>{swatch(m.color)}<ManufacturerNameLink name={m.make} /></td><td>{m.wins}</td><td className="muted">{years(m.years)}</td></tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>RACE WINNERS</div>
      <div className="table-scroll" style={{ marginBottom: '0.75rem' }}>
        <SortTable>
          <thead><tr><th>Driver</th><th>Wins</th><th>Years</th></tr></thead>
          <tbody>
            {Object.values(drivers).sort(byWins).map((d) => (
              <tr key={d.driver}><td><DriverNameLink name={d.driver} onOpen={openDriver} /></td><td>{d.wins}</td><td className="muted">{years(d.years)}</td></tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>BY YEAR</div>
    </div>
  );
}

function SpecialEventWinners({ eventKey }) {
  const { data, error, loading, refetch } = useApiData(() => api.historySpecialEvent(eventKey), [eventKey]);
  const [dir, setDir] = useYearSort();
  const { openDriver, Modals } = useNameCardModals();
  const [resultsYear, setResultsYear] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>{eventKey === 'manufacturers' ? 'No Manufacturers Challenge has been run yet. Turn it on in Commissioner > Exhibitions.' : 'Not run yet.'}</EmptyState>;
  const W = ({ r }) => r.winner ? (
    <><NumberBadge number={r.number} colors={r.number_colors} driverName={r.winner} size="sm" />{' '}<DriverNameLink name={r.winner} onOpen={openDriver} /></>
  ) : '—';
  return (
    <div>
      {eventKey === 'manufacturers' && <MakeChallengeLeaders data={data} openDriver={openDriver} />}
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable className="freeze-year">
          <thead>
            <tr>
              <th>Year</th>
              {eventKey === 'six_hours' ? <><th>Track</th><th>Class Winners</th></> : <th>Winner</th>}
              {eventKey === 'prelude' && <><th>Winning Team</th><th>Team Drivers</th></>}
              {eventKey === 'rally' && <><th>Location</th><th>Time</th></>}
              {eventKey === 'manufacturers' && <><th>Track</th><th>Winning Make</th></>}
            </tr>
          </thead>
          <tbody>
            {sortByYear(data, dir).map((r) => (
              <tr key={r.year}>
                <td><YearResultsButton year={r.year} onOpen={setResultsYear} /></td>
                {eventKey === 'six_hours' ? (
                  <>
                    <td>{r.track}<div className="muted" style={{ fontSize: '0.85em' }}>{r.laps} laps</div></td>
                    <td>
                      {(r.classes || []).map((c) => (
                        <div key={c.key} style={{ whiteSpace: 'nowrap' }}>
                          <span className="muted">{c.class}:</span>{' '}
                          <NumberBadge number={c.number} colors={c.number_colors} driverName={c.winner} size="sm" />{' '}
                          <DriverNameLink name={c.winner} onOpen={openDriver} />
                        </div>
                      ))}
                    </td>
                  </>
                ) : <td><W r={r} /></td>}
                {eventKey === 'prelude' && (
                  <>
                    <td><span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: r.team_color, borderRadius: 2, marginRight: '0.4em', boxShadow: '0 0 0 1px rgba(255,255,255,0.35)' }} />{r.team} ({r.charity})</td>
                    <td>{(r.team_drivers || []).map((d, i) => <span key={d}>{i ? ', ' : ''}<DriverNameLink name={d} onOpen={openDriver} /></span>)}</td>
                  </>
                )}
                {eventKey === 'rally' && <><td>{r.state}</td><td>{r.time}</td></>}
                {eventKey === 'manufacturers' && (
                  <>
                    <td>{r.track}{r.location && <div className="muted" style={{ fontSize: '0.85em' }}>{r.location}</div>}</td>
                    <td>
                      <span style={{ whiteSpace: 'nowrap' }}><span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: r.team_color, borderRadius: 2, marginRight: '0.4em', boxShadow: '0 0 0 1px rgba(255,255,255,0.35)' }} />{r.team} ({r.team_points} pts)</span>
                      <div className="muted" style={{ fontSize: '0.85em' }}>
                        {(r.team_drivers || []).map((d, i) => <span key={d}>{i ? ', ' : ''}<DriverNameLink name={d} onOpen={openDriver} /></span>)}
                      </div>
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {resultsYear && <SpecialEventResultsModal eventKey={eventKey} year={resultsYear} onClose={() => setResultsYear(null)} openDriver={openDriver} />}
      <Modals />
    </div>
  );
}

// compare: somebody to open Compare Drivers with.
export default function MiscStats({ compare = null }) {
  const [shownSpecial, setShownSpecial] = useState({});
  React.useEffect(() => {
    api.exhibitionSettings().then((d) => {
      const on = {};
      (d.events || []).forEach((e) => { on[e.key] = e.enabled || e.has_history; });
      setShownSpecial(on);
    }).catch(() => {});
  }, []);
  const series = useSeriesInfo();
  const tabs = MISC_TABS.filter((t) => (t !== 'Colleges' || (series.ready && series.enabled('college'))) && (t !== 'Defunct Series' || (series.info?.series || []).some((s) => s.defunct)) && (!SPECIAL_TABS[t] || t === 'Manufacturers Challenge' || shownSpecial[SPECIAL_TABS[t]]));
  const [tab, setTab] = useState(compare ? 'Compare Drivers' : 'First-Time Winners');
  const [allSeries, setAllSeries] = useState(false);
  const Component = MISC_COMPONENTS[tab];
  const canShowAll = ALL_SERIES_TABS.includes(tab);

  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title">MISC. STATS</div>
        {canShowAll && (
          <button type="button" className={`nav-btn small-toggle${allSeries ? ' active' : ''}`} aria-pressed={allSeries}
            onClick={() => setAllSeries((on) => !on)}>
            {allSeries ? 'CUP SERIES ONLY' : 'SHOW ALL SERIES'}
          </button>
        )}
      </div>
      <label style={{ display: 'block', marginBottom: '0.875rem' }}>
        <span className="muted" style={{ display: 'block', fontSize: '0.85rem', marginBottom: '0.25rem' }}>Category</span>
        <select value={tab} onChange={(e) => setTab(e.target.value)} style={{ width: '100%' }}>
          {tabs.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </label>
      {tab === 'Compare Drivers' ? <CompareDrivers start={compare} /> : <Component allSeries={canShowAll && allSeries} />}
    </div>
  );
}
