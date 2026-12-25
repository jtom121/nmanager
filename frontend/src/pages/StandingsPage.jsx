import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox, EmptyState, OpenCarDot } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import { CollegeNameLink } from '../components/CollegeCardModal';
import NumberBadge from '../components/NumberBadge';
import { useOwnTeam } from '../components/YourTeam';
import SortTable from '../components/SortTable';

// ---------------------------------------------------------------------------
// Tables. Each takes its data as a prop, so the live Standings page and a
// past season's standings (History -> Series History) render identically.
// ---------------------------------------------------------------------------

function formatAvg(value) {
  return typeof value === 'number' ? value.toFixed(1) : (value ?? '--');
}

// The "Results" / "Statistics" toggle: Results swaps each row's season
// stats for its finish in every race. The choice carries across tabs (and
// past seasons) until the page is reloaded.
let standingsViewChoice = 'stats';
function useStandingsView(grid) {
  const [view, setView] = useState(standingsViewChoice);
  const change = (next) => { standingsViewChoice = next; setView(next); };
  return [grid ? view : 'stats', change];
}

// "Expand Stats" / "Basic Stats": more columns, loaded the first time they're
// asked for. The choice carries across tabs like the view does.
let expandChoice = false;
function useExtraStats(kind, year) {
  const [open, setOpen] = useState(expandChoice);
  const { data, error, loading } = useApiData(() => (open ? api.standingsExtra(kind, year) : Promise.resolve(null)), [open, kind, year]);
  const toggle = () => { expandChoice = !open; setOpen(!open); };
  const stats = open && !loading ? data : null;
  return {
    open, toggle, error,
    busy: open && loading,
    // The extra columns show once they're loaded.
    on: !!stats,
    of: (key) => (stats && stats[key]) || {},
  };
}

function StandingsViewToggle({ grid, view, onChange, extra }) {
  if (!grid && !extra) return null;
  const results = view === 'results';
  return (
    <>
      <div className="year-sort-row" style={{ gap: '0.375rem' }}>
        {extra && !results && (
          <button className="year-sort-btn" onClick={extra.toggle} disabled={extra.busy}
            title={extra.open ? 'Show only the main stats' : 'Show more stats: average start, laps led and more'}>
            {extra.busy ? 'Loading...' : extra.open ? 'Basic Stats' : 'Expand Stats'}
          </button>
        )}
        {grid && (
          <button
            className="year-sort-btn"
            onClick={() => onChange(results ? 'stats' : 'results')}
            title={results ? 'Show season statistics' : 'Show each finish, race by race'}
          >
            {results ? 'Statistics' : 'Results'}
          </button>
        )}
      </div>
      {extra && extra.error && <ErrorBox error={extra.error} />}
    </>
  );
}

const cell = (v) => v ?? '--';
const count = (v) => (v == null ? '--' : v.toLocaleString('en-US'));

// The extra columns, in three places: points back after Pts, the averages
// around Avg Fin, and laps and DNFs at the end.
function BehindCell({ rows, row, scores = true }) {
  const leader = rows[0]?.points ?? 0;
  const back = leader - row.points;
  return <td>{!scores ? '—' : back > 0 ? `-${back}` : 0}</td>;
}
const LapHeaders = () => <><th title="Laps led">Led</th><th title="Laps completed">Laps</th><th title="Share of all laps completed">Lap %</th><th title="Did not finish">DNF</th></>;
const LapCells = ({ x }) => (
  <><td>{count(x.laps_led)}</td><td>{count(x.laps)}</td><td>{x.laps_pct == null ? '--' : `${x.laps_pct.toFixed(1)}%`}</td><td>{cell(x.dnfs)}</td></>
);

function RaceGridHeaders({ grid }) {
  return grid.races.map((race) => (
    <th key={race.race_number} className="finish-grid-cell" title={race.race_name}>R{race.race_number}</th>
  ));
}

function FinishCell({ cell, race }) {
  if (cell == null) {
    return <td className="finish-grid-cell muted" title={race.completed ? `${race.race_name}: did not race` : race.race_name}>{race.completed ? '–' : ''}</td>;
  }
  if (cell === 'DNQ') {
    return <td className="finish-grid-cell finish-dnq" title={`${race.race_name}: did not qualify`}>DNQ</td>;
  }
  const pos = typeof cell === 'object' ? cell.p : cell;
  const flag = typeof cell === 'object' ? cell.f : null;
  const cls = flag === 'dq' ? 'finish-dq' : flag === 'dnf' ? 'finish-dnf' : pos === 1 ? 'finish-win' : pos <= 5 ? 'finish-top5' : pos <= 10 ? 'finish-top10' : '';
  const note = flag === 'dq' ? ' (disqualified)' : flag === 'dnf' ? ' (DNF)' : '';
  return <td className={`finish-grid-cell ${cls}`} title={`${race.race_name}: P${pos}${note}`}>{pos}</td>;
}

function RaceGridCells({ grid, rowKey }) {
  const cells = grid.finishes[rowKey] || [];
  return grid.races.map((race, i) => <FinishCell key={race.race_number} cell={cells[i]} race={race} />);
}

function FinishLegend() {
  return (
    <p className="muted finish-legend">
      <span className="finish-win">Win</span> · <span className="finish-top5">Top 5</span> · <span className="finish-top10">Top 10</span> · <span className="finish-dnf">DNF</span> · <span className="finish-dq">DQ</span> · – did not race
    </p>
  );
}

export function ChaseStatsTables({ data, openDriver, openTeam, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('chase', year);
  return (
    <div>
      <div className="box-title">CHASE STATS</div>
      <div className="section-heading">CHASE DRIVER STATS</div>
      <StandingsViewToggle extra={extra} />
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th><th>Team</th>
              <th>Total Pts</th>{extra.on && <th title="Points behind the leader">Behind</th>}<th>Chase Pts</th>{extra.on && <th>Avg Start</th>}<th>Chase Avg.</th>{extra.on && <th title="Best finish">Best</th>}
              <th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{data.stages_enabled !== false && <th>Stages</th>}{extra.on && LapHeaders()}
            </tr>
          </thead>
          <tbody>
            {data.drivers.map((row, i) => (
              <tr key={row.driver} className={`${row.eliminated ? 'chase-eliminated-row' : ''} ${own.rowClass(row.team)}`}>
                <td className="pos-num">{i + 1}</td>
                <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={row.driver} onOpen={openDriver} />
                  {row.chase_label && (
                    <span
                      className={`tag chase-seed chase${row.eliminated ? '-eliminated' : ''}`}
                      style={{ marginLeft: '0.375rem' }}
                      title="Chase seed"
                    >
                      {row.chase_label}
                    </span>
                  )}
                </td>
                <td><TeamNameLink name={row.team} onOpen={openTeam} /></td>
                <td>{row.total_points}</td>
                {extra.on && <td>{data.drivers[0].total_points > row.total_points ? `-${data.drivers[0].total_points - row.total_points}` : 0}</td>}
                <td>{row.chase_points}</td>
                {extra.on && <td>{formatAvg(extra.of(row.driver).avg_start)}</td>}
                <td>{row.chase_avg_finish ?? '--'}</td>
                {extra.on && <td>{cell(extra.of(row.driver).best_finish)}</td>}
                <td>{row.starts}</td>
                <td>{row.wins}</td>
                <td>{row.top5}</td>
                <td>{row.top10}</td>
                {data.stages_enabled !== false && <td>{row.stage_wins}</td>}
                {extra.on && LapCells({ x: extra.of(row.driver) })}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>

      <div className="section-heading" style={{ marginTop: '1rem' }}>CHASE RACE-BY-RACE FINISHES</div>
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr>
              <th>Driver</th>
              {data.races.map((race) => (
                <th key={race.race_index} title={race.race_name}>R{race.race_number}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.drivers.map((row) => (
              <tr key={row.driver} className={`${row.eliminated ? 'chase-eliminated-row' : ''} ${own.rowClass(row.team)}`}>
                <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                {row.finishes.map((finish, i) => (
                  <td key={i} className="pos-num">{finish ?? '-'}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

export function CupStandingsTable({ data, openDriver, openTeam, past = false, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('cup', year);
  const showChaseAvg = data.chase_active && !past;
  const grid = data.race_grid;
  const [view, setView] = useStandingsView(grid);
  const results = view === 'results';
  return (
    <div>
      <div className="box-title">{data.chase_active && !past ? 'STANDINGS — THE CHASE' : 'STANDINGS'}</div>
      <StandingsViewToggle grid={grid} view={view} onChange={setView} extra={extra} />
      {!past && !data.chase_active && data.chase_enabled !== false && data.regular_season_races_left > 0 && (
        <p className="muted">
          {data.chase_wild_cards > 0 && data.chase_wild_cards < (data.chase_field_size ?? 16)
            ? `Top ${(data.chase_field_size ?? 16) - data.chase_wild_cards} in points and ${data.chase_wild_cards} wild card${data.chase_wild_cards === 1 ? '' : 's'} (most wins outside them) qualify for the ${data.chase_name || 'Chase'}.`
            : `Top ${data.chase_field_size ?? 16} in points qualify for the ${data.chase_name || 'Chase'}.`}
          {' '}Regular-season races left: {data.regular_season_races_left}.
        </p>
      )}
      <div className="table-scroll">
        <SortTable className={results || extra.on ? 'finish-grid-table' : undefined}>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th>{!results && <th>Team</th>}
              <th>Pts</th>
              {results ? <RaceGridHeaders grid={grid} /> : (<>
                {extra.on && <th title="Points behind the leader">Behind</th>}{extra.on && <th>Avg Start</th>}
                <th>Avg Fin</th>{extra.on && <th title="Best finish">Best</th>}{showChaseAvg && <th>Chase Avg.</th>}<th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{data.stages_enabled !== false && <th>Stages</th>}<th>Poles</th>{extra.on && LapHeaders()}
              </>)}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => {
              // Live rows carry chase_label; a past season's rows carry
              // made_chase + regular_season_position (= Chase seed).
              const seedLabel = past
                ? (row.made_chase ? String(row.regular_season_position ?? '') : '')
                : (row.chase_label || '').trim();
              return (
                <tr key={row.driver} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
                  <td className="pos-num">{row.position}</td>
                  <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
                  <td>
                    <DriverNameLink name={row.driver} onOpen={openDriver} />
                    {row.rookie && <span className="tag" style={{ marginLeft: '0.3125rem' }}>R</span>}
                    {seedLabel && (
                      <span
                        className={`tag chase-seed chase${row.chase_eliminated ? '-eliminated' : ''}`}
                        style={{ marginLeft: '0.375rem' }}
                        title="Chase seed"
                      >
                        {seedLabel}
                      </span>
                    )}
                  </td>
                  {!results && <td><TeamNameLink name={row.team} onOpen={openTeam} /></td>}
                  <td>{row.points}</td>
                  {results ? <RaceGridCells grid={grid} rowKey={row.driver} /> : (<>
                  {extra.on && <BehindCell rows={data.rows} row={row} />}
                {extra.on && <td>{formatAvg(extra.of(row.driver).avg_start)}</td>}
                <td>{formatAvg(row.avg_finish)}</td>
                {extra.on && <td>{cell(extra.of(row.driver).best_finish)}</td>}
                  {showChaseAvg && <td>{row.chase_avg_finish ?? '--'}</td>}
                  <td>{row.starts}</td>
                  <td>{row.wins}</td>
                  <td>{row.top5}</td>
                  <td>{row.top10}</td>
                  {data.stages_enabled !== false && <td>{row.stage_wins ?? 0}</td>}
                  <td>{row.poles ?? 0}</td>
                {extra.on && LapCells({ x: extra.of(row.driver) })}
                </>)}
                </tr>
              );
            })}
          </tbody>
        </SortTable>
      </div>
      {results && <FinishLegend />}
    </div>
  );
}

export function NonChaseStandingsTable({ data, openDriver, openTeam, past = false, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('cup', year);
  const grid = data.race_grid;
  const [view, setView] = useStandingsView(grid);
  const results = view === 'results';
  return (
    <div>
      <div className="box-title">STANDINGS — NO CHASE FORMAT</div>
      <StandingsViewToggle grid={grid} view={view} onChange={setView} extra={extra} />
      <div className="table-scroll">
        <SortTable className={results || extra.on ? 'finish-grid-table' : undefined}>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th>{!results && <th>Team</th>}
              <th>Pts</th>
              {results ? <RaceGridHeaders grid={grid} /> : (<>
                {extra.on && <th title="Points behind the leader">Behind</th>}{extra.on && <th>Avg Start</th>}
                <th>Avg Fin</th>{extra.on && <th title="Best finish">Best</th>}<th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{data.stages_enabled !== false && <th>Stages</th>}<th>Poles</th>{extra.on && LapHeaders()}
              </>)}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={row.driver} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
                <td className="pos-num">{row.position}</td>
                <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={row.driver} onOpen={openDriver} />
                  {row.rookie && <span className="tag" style={{ marginLeft: '0.3125rem' }}>R</span>}
                </td>
                {!results && <td><TeamNameLink name={row.team} onOpen={openTeam} /></td>}
                <td>{row.points}</td>
                {results ? <RaceGridCells grid={grid} rowKey={row.driver} /> : (<>
                {extra.on && <BehindCell rows={data.rows} row={row} />}
                {extra.on && <td>{formatAvg(extra.of(row.driver).avg_start)}</td>}
                <td>{formatAvg(row.avg_finish)}</td>
                {extra.on && <td>{cell(extra.of(row.driver).best_finish)}</td>}
                <td>{row.starts}</td>
                <td>{row.wins}</td>
                <td>{row.top5}</td>
                <td>{row.top10}</td>
                {data.stages_enabled !== false && <td>{row.stage_wins ?? 0}</td>}
                <td>{row.poles ?? 0}</td>
                {extra.on && LapCells({ x: extra.of(row.driver) })}
                </>)}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {results && <FinishLegend />}
    </div>
  );
}

export function OwnerStandingsTable({ data, openDriver, openTeam, past = false, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('owner', year);
  const showStages = data.stages_enabled !== false;
  const chaseName = data.chase_format === 'playoffs' ? 'Playoffs' : 'Chase';
  const grid = data.race_grid;
  const [view, setView] = useStandingsView(grid);
  const results = view === 'results';
  return (
    <div>
      <div className="box-title">{data.chase_active && !past ? `OWNER STANDINGS — THE ${chaseName.toUpperCase()}` : 'OWNER STANDINGS'}</div>
      <StandingsViewToggle grid={grid} view={view} onChange={setView} extra={extra} />
      {!past && !data.chase_active && data.chase_enabled && data.regular_season_races_left > 0 && (
        <p className="muted">
          Top {data.chase_field_size} in owner points qualify for the {chaseName}. Regular-season races left: {data.regular_season_races_left}.
        </p>
      )}
      {data.rows.some((r) => r.entry_status && r.entry_status !== 'chartered') && (
        <p className="muted" style={{ margin: '0.25rem 0' }}>
          <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />open car
        </p>
      )}
      <div className="table-scroll">
        <SortTable className={results ? 'finish-grid-table' : undefined}>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Team</th>{!results && <th>Driver(s)</th>}
              <th>Pts</th>
              {results ? <RaceGridHeaders grid={grid} /> : (<>
                {extra.on && <th title="Points behind the leader">Behind</th>}{extra.on && <th>Avg Start</th>}
                <th>Avg Fin</th>{extra.on && <th title="Best finish">Best</th>}<th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{showStages && <th>Stages</th>}{extra.on && LapHeaders()}
              </>)}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={`${row.number}`} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
                <td className="pos-num">{row.position}</td>
                <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.drivers[0]?.driver} size="sm" /></td>
                <td>
                  <TeamNameLink name={row.team} onOpen={openTeam} />
                  <OpenCarDot row={row} />
                  {row.chase_seed && (
                    <span
                      className={`tag chase-seed chase${row.chase_eliminated ? '-eliminated' : ''}`}
                      style={{ marginLeft: '0.375rem' }}
                      title={`${chaseName} seed`}
                    >
                      {row.chase_seed}
                    </span>
                  )}
                </td>
                {!results && <td>
                  {row.drivers.map((d, i) => (
                    <span key={d.driver}>
                      {i > 0 && ', '}
                      <DriverNameLink name={d.driver} onOpen={openDriver} />
                      {row.drivers.length > 1 && <span className="muted"> ({d.starts})</span>}
                    </span>
                  ))}
                </td>}
                <td>{row.points}</td>
                {results ? <RaceGridCells grid={grid} rowKey={String(row.number)} /> : (<>
                {extra.on && <BehindCell rows={data.rows} row={row} />}
                {extra.on && <td>{formatAvg(extra.of(String(row.number)).avg_start)}</td>}
                <td>{formatAvg(row.avg_finish)}</td>
                {extra.on && <td>{cell(extra.of(String(row.number)).best_finish)}</td>}
                <td>{row.starts}</td>
                <td>{row.wins}</td>
                <td>{row.top5}</td>
                <td>{row.top10}</td>
                {showStages && <td>{row.stage_wins}</td>}
                {extra.on && LapCells({ x: extra.of(String(row.number)) })}
                </>)}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {results && <FinishLegend />}
    </div>
  );
}

export function ManufacturerStandingsTable({ rows, openManufacturer, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('manufacturer', year);
  return (
    <div>
      <div className="box-title">MANUFACTURER STANDINGS</div>
      <StandingsViewToggle extra={extra} />
      <div className="table-scroll">
      <SortTable>
        <thead><tr><th>Pos</th><th>Manufacturer</th><th>Wins</th><th>Points</th>{extra.on && <><th title="Points behind the leader">Behind</th><th>Avg Start</th><th>Avg Fin</th><th title="Cars started">Starts</th><th>T5</th><th>T10</th>{LapHeaders()}</>}</tr></thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.manufacturer} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
              <td className="pos-num">{row.position}</td>
              <td>
                <button className="driver-name-link" onClick={() => openManufacturer(row.manufacturer)}>
                  {row.manufacturer}
                </button>
              </td>
              <td>{row.wins}</td>
              <td>{row.points}</td>
              {extra.on && <>
                <BehindCell rows={rows} row={row} />
                <td>{formatAvg(extra.of(row.manufacturer).avg_start)}</td>
                <td>{formatAvg(extra.of(row.manufacturer).avg_finish)}</td>
                <td>{cell(extra.of(row.manufacturer).starts)}</td>
                <td>{cell(extra.of(row.manufacturer).top5)}</td>
                <td>{cell(extra.of(row.manufacturer).top10)}</td>
                {LapCells({ x: extra.of(row.manufacturer) })}
              </>}
            </tr>
          ))}
        </tbody>
      </SortTable>
      </div>
    </div>
  );
}

export function ROTYTable({ rows, openDriver, openTeam, year }) {
  const own = useOwnTeam();
  const extra = useExtraStats('cup', year);
  return (
    <div>
      <div className="box-title">ROOKIE OF THE YEAR STANDINGS</div>
      <StandingsViewToggle extra={extra} />
      <div className="table-scroll">
      <SortTable>
        <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th>Pts</th>{extra.on && <><th title="Points behind the leader">Behind</th><th>Avg Start</th><th>Avg Fin</th><th title="Best finish">Best</th><th>Starts</th></>}<th>Wins</th><th>T5</th><th>T10</th>{extra.on && LapHeaders()}</tr></thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.driver} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
              <td className="pos-num">{row.position}</td>
              <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
              <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
              <td><TeamNameLink name={row.team} onOpen={openTeam} /></td>
              <td>{row.points}</td>
              {extra.on && <>
                <BehindCell rows={rows} row={row} />
                <td>{formatAvg(extra.of(row.driver).avg_start)}</td>
                <td>{formatAvg(extra.of(row.driver).avg_finish)}</td>
                <td>{cell(extra.of(row.driver).best_finish)}</td>
                <td>{cell(extra.of(row.driver).starts)}</td>
              </>}
              <td>{row.wins}</td>
              <td>{row.top5}</td>
              <td>{row.top10}</td>
              {extra.on && LapCells({ x: extra.of(row.driver) })}
            </tr>
          ))}
        </tbody>
      </SortTable>
      </div>
    </div>
  );
}

export function LowerSeriesStandingsTable({ data, series, year, openDriver, openCollege, past = false, noStages = false }) {
  const own = useOwnTeam();
  const extra = useExtraStats(series, year);
  const conferences = data?.conferences || null;
  const [conference, setConference] = useState('All');
  // College Series: a conference's own standings rank its drivers by their
  // conference-race points.
  const allRows = data?.rows || [];
  const rows = conferences && conference !== 'All'
    ? allRows.filter((r) => r.conference === conference)
        .sort((a, b) => (b.conference_points ?? 0) - (a.conference_points ?? 0))
        .map((r, i) => ({ ...r, position: i + 1, points: r.conference_points ?? 0 }))
    : allRows;
  // Same rule as the Cup standings: shown whenever stages are on (and for
  // any season where someone actually won a stage). ARCA races have no
  // stages, so it never shows them.
  const showStages = !noStages && (data?.stages_enabled !== false || rows.some((row) => row.stage_wins > 0));
  const showChaseAvg = data?.chase_active && !past;
  const grid = data?.race_grid;
  const [view, setView] = useStandingsView(grid);
  const results = view === 'results';
  return (
    <div>
      <StandingsViewToggle grid={grid} view={view} onChange={setView} extra={extra} />
      {conferences && (
        <div className="year-sort-row" style={{ gap: '0.375rem' }}>
          {['All', ...conferences].map((c) => (
            <button key={c} className={`year-sort-btn${conference === c ? ' active' : ''}`} onClick={() => setConference(c)}>
              {c === 'All' ? 'National' : c}
            </button>
          ))}
        </div>
      )}
      {conferences && conference !== 'All' && (
        <p className="muted">{conference} standings, from the conference races only.</p>
      )}
      {!past && data.college_note && !data.chase_active && data.college_note.conference_weeks_left > 0 && (
        <p className="muted">
          The top {data.college_note.playoff_spots} in each conference{data.college_note.at_large ? ` plus ${data.college_note.at_large} at-large` : ''} make the {data.college_note.field_size}-driver, {data.college_note.playoff_races}-race Playoffs (points reset to 1,000). Projected seeds are shown by each driver. Conference race weeks left: {data.college_note.conference_weeks_left}.
        </p>
      )}
      {!past && !data.college_note && data.chase_enabled && !data.chase_active && data.regular_season_races_left > 0 && (
        <p className="muted">
          The top {data.chase_field_size} full-time drivers in points qualify for the {data.chase_races}-race Chase. Regular-season races left: {data.regular_season_races_left}.
        </p>
      )}
      <div className="table-scroll">
        <SortTable className={results || extra.on ? 'finish-grid-table' : undefined}>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th>{conferences && <th>College</th>}
              <th>Pts</th>
              {results ? <RaceGridHeaders grid={grid} /> : (<>
                {extra.on && <th title="Points behind the leader">Behind</th>}{extra.on && <th>Avg Start</th>}
                <th>Avg Fin</th>{extra.on && <th title="Best finish">Best</th>}{showChaseAvg && <th>Chase Avg.</th>}<th>Starts</th><th>Wins</th><th>T5</th><th>T10</th>{showStages && <th>Stages</th>}<th>Poles</th>{extra.on && LapHeaders()}
              </>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <React.Fragment key={row.driver}>
              <tr className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
                <td className="pos-num">{row.position}</td>
                <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={row.driver} onOpen={openDriver} />
                  {row.chase_seed && (
                    <span className={`tag chase-seed chase${row.chase_eliminated ? '-eliminated' : ''}`} style={{ marginLeft: '0.375rem' }} title="Chase seed">{row.chase_seed}</span>
                  )}
                  {!row.chase_seed && row.projected_seed && (
                    <span className="tag chase-seed projected" style={{ marginLeft: '0.375rem' }} title="Projected playoff seed">{row.projected_seed}</span>
                  )}
                </td>
                {conferences && (
                  <td><CollegeNameLink name={row.college} colors={row.college_colors} onOpen={openCollege} /></td>
                )}
                <td>{row.full_time || row.scores_points ? row.points : '—'}</td>
                {results ? <RaceGridCells grid={grid} rowKey={row.driver} /> : (<>
                {extra.on && <BehindCell rows={rows} row={row} scores={row.full_time || row.scores_points} />}
                {extra.on && <td>{formatAvg(extra.of(row.driver).avg_start)}</td>}
                <td>{formatAvg(row.avg_finish)}</td>
                {extra.on && <td>{cell(extra.of(row.driver).best_finish)}</td>}
                {showChaseAvg && <td>{formatAvg(row.chase_avg_finish)}</td>}
                <td>{row.starts}</td>
                <td>{row.wins}</td>
                <td>{row.top5}</td>
                <td>{row.top10}</td>
                {showStages && <td>{row.stage_wins}</td>}
                <td>{row.poles ?? 0}</td>
                {extra.on && LapCells({ x: extra.of(row.driver) })}
                </>)}
              </tr>
              </React.Fragment>
            ))}
          </tbody>
        </SortTable>
      </div>
      {results && <FinishLegend />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Live (current season) tabs: fetch, then render the shared tables.
// ---------------------------------------------------------------------------

function ChaseStatsPanel() {
  const { data, error, loading, refetch } = useApiData(() => api.chaseStats(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error && error.status === 409) return <EmptyState>The Chase has not started yet.</EmptyState>;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  return (
    <div>
      <ChaseStatsTables data={data} openDriver={openDriver} openTeam={openTeam} />
      <Modals />
    </div>
  );
}

function CupStandingsTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.standings(), []);
  const { Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.rows.length === 0) return <EmptyState>No standings yet — run a race weekend first.</EmptyState>;
  return (
    <div>
      <CupStandingsTable data={data} openDriver={openDriver} openTeam={openTeam} />
      <Modals />
    </div>
  );
}

function NonChaseStandingsTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.nonChaseStandings(), []);
  const { Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.rows.length === 0) return <EmptyState>No standings yet — run a race weekend first.</EmptyState>;
  return (
    <div>
      <NonChaseStandingsTable data={data} openDriver={openDriver} openTeam={openTeam} />
      <Modals />
    </div>
  );
}

function OwnerStandingsTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.ownerStandings(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.rows.length === 0) return <EmptyState>No owner standings yet — run a race weekend first.</EmptyState>;
  return <OwnerStandingsTable data={data} openDriver={openDriver} openTeam={openTeam} />;
}

function ManufacturerStandingsTab() {
  const { data, error, loading } = useApiData(() => api.manufacturerStandings(), []);
  const { openManufacturer, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.length === 0) return <EmptyState>No manufacturer data yet.</EmptyState>;
  return (
    <div>
      <ManufacturerStandingsTable rows={data} openManufacturer={openManufacturer} />
      <Modals />
    </div>
  );
}

function ROTYTab({ openDriver, openTeam }) {
  const { data, error, loading } = useApiData(() => api.rotyStandings(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || data.length === 0) return <EmptyState>No rookies in the field this season.</EmptyState>;
  return <ROTYTable rows={data} openDriver={openDriver} openTeam={openTeam} />;
}

function LowerSeriesStandingsTab({ series, seriesName, openDriver, openCollege }) {
  const noStages = useSeriesInfo().noStages(series);
  const { data, error, loading, refetch } = useApiData(() => api.lowerSeriesStandings(series), [series]);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data?.rows?.length) return <EmptyState>No {seriesName} races have run yet this season.</EmptyState>;
  return <LowerSeriesStandingsTable data={data} series={series} openDriver={openDriver} openCollege={openCollege} noStages={noStages} />;
}

export default function StandingsPage() {
  const [tab, setTab] = useState('Cup Series');
  const { openDriver, openTeam, openCollege, Modals } = useNameCardModals();
  const series = useSeriesInfo();
  // A lightweight read of chase_active just to decide whether the Chase
  // Stats tab button should show at all -- CupStandingsTab does its own
  // full standings fetch independently, this doesn't replace that.
  const { data: standingsData } = useApiData(() => api.standings(), []);
  // Tabs are [id, label]: the series tabs carry the player's series names.
  const lowerTabs = series.lower.map((key) => [key, series.name(key)]);
  const tabs = [
    ['Cup Series', series.name('cup')],
    ...(standingsData?.chase_active ? [['Chase Stats', 'Chase Stats'], ['Non-Chase Standings', 'Non-Chase Standings']] : []),
    ['Owner Standings', 'Owner Standings'], ['Manufacturer', 'Manufacturer'], ['Rookie of the Year', 'Rookie of the Year'],
    ...lowerTabs,
  ];
  const lowerKey = series.lower.includes(tab) ? tab : null;
  return (
    <div className="box">
      <div className="nav-row">
        {tabs.map(([id, label]) => (
          <button key={id} className={`nav-btn${tab === id ? ' active' : ''}`} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      {tab === 'Cup Series' && <CupStandingsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Chase Stats' && <ChaseStatsPanel />}
      {tab === 'Non-Chase Standings' && <NonChaseStandingsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Owner Standings' && <OwnerStandingsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Manufacturer' && <ManufacturerStandingsTab />}
      {tab === 'Rookie of the Year' && <ROTYTab openDriver={openDriver} openTeam={openTeam} />}
      {lowerKey && <LowerSeriesStandingsTab key={lowerKey} series={lowerKey} seriesName={series.name(lowerKey)} openDriver={openDriver} openCollege={openCollege} />}
      <Modals />
    </div>
  );
}

// ---------------------------------------------------------------------------
// A completed season's standings, with the same tabs (History -> Series
// History). Chase Stats / Non-Chase only appear if that season had a Chase.
// ---------------------------------------------------------------------------

export function PastSeasonStandings({ year, onClose }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyStandingsTabs(year), [year]);
  const [tab, setTab] = useState('Cup Series');
  const { openDriver, openTeam, openManufacturer, openCollege, Modals } = useNameCardModals();
  const series = useSeriesInfo();

  // Every series that raced that season (whether or not it runs now).
  const lowerTabs = series.allLower
    .filter((key) => data?.[key]?.rows?.length)
    .map((key) => [key, series.name(key)]);
  const tabs = data
    ? [
        ['Cup Series', series.name('cup')],
        ...(data.chase_stats ? [['Chase Stats', 'Chase Stats'], ['Non-Chase Standings', 'Non-Chase Standings']] : []),
        ['Owner Standings', 'Owner Standings'], ['Manufacturer', 'Manufacturer'], ['Rookie of the Year', 'Rookie of the Year'],
        ...lowerTabs,
      ]
    : [];
  const lowerKey = lowerTabs.some(([key]) => key === tab) ? tab : null;

  return (
    <div className="box">
      <div className="box-title">{year} STANDINGS</div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {data && (
        <>
          <div className="nav-row">
            {tabs.map(([id, label]) => (
              <button key={id} className={`nav-btn${tab === id ? ' active' : ''}`} onClick={() => setTab(id)}>{label}</button>
            ))}
          </div>
          {tab === 'Cup Series' && (data.cup.rows.length
            ? <CupStandingsTable data={data.cup} year={year} openDriver={openDriver} openTeam={openTeam} past />
            : <EmptyState>No standings found for {year}.</EmptyState>)}
          {tab === 'Chase Stats' && data.chase_stats && <ChaseStatsTables data={data.chase_stats} year={year} openDriver={openDriver} openTeam={openTeam} />}
          {tab === 'Non-Chase Standings' && <NonChaseStandingsTable data={data.non_chase} year={year} openDriver={openDriver} openTeam={openTeam} past />}
          {tab === 'Owner Standings' && (data.owner?.rows?.length
            ? <OwnerStandingsTable data={data.owner} year={year} openDriver={openDriver} openTeam={openTeam} past />
            : <EmptyState>No owner standings for {year}.</EmptyState>)}
          {tab === 'Manufacturer' && (data.manufacturer.length
            ? <ManufacturerStandingsTable rows={data.manufacturer} year={year} openManufacturer={openManufacturer} />
            : <EmptyState>No manufacturer data for {year}.</EmptyState>)}
          {tab === 'Rookie of the Year' && (data.roty.length
            ? <ROTYTable rows={data.roty} year={year} openDriver={openDriver} openTeam={openTeam} />
            : <EmptyState>No rookies in the field in {year}.</EmptyState>)}
          {lowerKey && (data[lowerKey]?.rows?.length
            ? <LowerSeriesStandingsTable key={lowerKey} data={data[lowerKey]} series={lowerKey} year={year} openDriver={openDriver} openCollege={openCollege} past noStages={series.noStages(lowerKey)} />
            : <EmptyState>No {series.name(lowerKey)} standings saved for {year}.</EmptyState>)}
        </>
      )}
      <div className="cta-row">
        {onClose && <button className="cta secondary" onClick={onClose}>CLOSE</button>}
      </div>
      <Modals />
    </div>
  );
}
