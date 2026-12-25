import React, { useState } from 'react';
import AutosaveNotice from '../components/AutosaveNotice';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import NumberBadge from '../components/NumberBadge';
import { ordinal } from '../format';
import SortTable from '../components/SortTable';

const RACE_PRESETS = [
  { label: 'Sim 6 Races', getRaces: (m) => 6 },
  { label: 'Sim Half-Season', getRaces: (m) => Math.max(1, Math.floor(m.total_races / 2)) },
  { label: 'Sim to End of Season', getRaces: (m) => m.total_races - m.current_race_index },
  {
    label: 'Sim to Chase',
    getRaces: (m) => Math.max(0, m.regular_season_races - m.current_race_index),
    disabledIf: (m) => m.current_race_index >= m.regular_season_races,
    disabledLabel: 'Already at or past the start of the Chase',
  },
];

const YEAR_PRESETS = [5, 10, 25, 50, 100];

/** The player's own team in the Skip Ahead summary. */
function SkipPlayerTeam({ team, ended, openDriver }) {
  return (
    <div>
      <div className="section-heading">{team.team_name.toUpperCase()}{team.cars.length ? ` IN ${team.year}` : ''}</div>
      {team.cars.length === 0 ? <p className="muted">Your team hasn't raced yet{team.year < ended ? ' this season' : ''}.</p> : (
        <div className="table-scroll">
          <table>
            <thead><tr><th>#</th><th>Driver</th><th>Races</th><th>Wins</th><th>T10</th><th>Best</th><th>Avg Fin</th></tr></thead>
            <tbody>
              {team.cars.map((c) => (
                <tr key={c.number}>
                  <td><NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /></td>
                  <td><DriverNameLink name={c.driver} onOpen={openDriver} /></td>
                  <td>{c.races}</td><td>{c.wins}</td><td>{c.top10}</td><td>{ordinal(c.best)}</td><td>{c.average}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {team.last_race?.rows?.length > 0 && (
        <p className="muted">
          In the {team.last_race.race_name}: {team.last_race.rows.map((r) => `${r.driver} ${ordinal(r.finish)}`).join(', ')}.
        </p>
      )}
    </div>
  );
}

function SkipAheadSummary({ result }) {
  const { openDriver, openTeam, Modals } = useNameCardModals();

  return (
    <div className="box">
      <div className="box-title">{result.stopped ? 'SKIP AHEAD STOPPED' : 'SKIP AHEAD COMPLETE'}</div>
      <p>
        Simulated forward from Race {result.starting_race_number}, {result.starting_year} to{' '}
        {result.season_complete
          ? `the end of the ${result.ending_year} season`
          : result.ending_race_number === 0
            ? `the start of the ${result.ending_year} season`
            : `Race ${result.ending_race_number}, ${result.ending_year}`}
        .
      </p>
      <AutosaveNotice autosave={result.autosave} />
      <div className="stat-strip">
        <div><span className="label">RACES SIMULATED</span><span className="value">{result.races_simulated}</span></div>
        <div><span className="label">SEASONS COMPLETED</span><span className="value">{result.seasons_completed}</span></div>
        <div><span className="label">NOW</span><span className="value">{result.ending_year}</span></div>
      </div>

      {result.player && <SkipPlayerTeam team={result.player} ended={result.ending_year} openDriver={openDriver} />}

      {result.champions.length > 0 && (
        <div>
          <div className="section-heading">CHAMPIONS</div>
          <ul className="list-clean">
            {result.champions.map((c) => (
              <li key={c.year}>
                {c.year}: <NumberBadge number={c.champion_number} colors={c.champion_number_colors} driverName={c.champion} size="sm" />{' '}
                <DriverNameLink name={c.champion} onOpen={openDriver} /> —{' '}
                <TeamNameLink name={c.champion_team} onOpen={openTeam} /> ({c.champion_wins} wins)
              </li>
            ))}
          </ul>
        </div>
      )}

      {!result.season_complete && (<>
      <div className="section-heading">{result.current_leader ? 'CURRENT POINTS LEADER' : 'CURRENT SEASON'}</div>
      {result.current_leader ? (
        <p>
          <NumberBadge number={result.current_leader.number} colors={result.current_leader.number_colors} driverName={result.current_leader.driver} size="sm" />{' '}
          <DriverNameLink name={result.current_leader.driver} onOpen={openDriver} /> —{' '}
          <TeamNameLink name={result.current_leader.team} onOpen={openTeam} />
        </p>
      ) : (
        <p className="muted">No races have been run yet in {result.ending_year}.</p>
      )}
      </>)}

      {result.recent_winners.length > 0 && (
        <div>
          <div className="section-heading">RECENT RACE WINNERS</div>
          <ul className="list-clean">
            {result.recent_winners.map((w) => (
              <li key={w.race_number}>
                Race {w.race_number} — {w.race_name}:{' '}
                <NumberBadge number={w.winner_number} colors={w.winner_number_colors} driverName={w.winner_name} size="sm" />{' '}
                <DriverNameLink name={w.winner_name} onOpen={openDriver} />
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="cta-row">
        <Link to="/standings" className="cta" style={{ textDecoration: 'none' }}>VIEW STANDINGS</Link>
        <Link to="/schedule" className="cta secondary" style={{ textDecoration: 'none' }}>VIEW SCHEDULE</Link>
      </div>

      <Modals />
    </div>
  );
}

const WINNER_LIST_MAX = 60;

export default function SkipAheadPage() {
  const { refreshMenuState, refreshTeamStatus } = useGame();
  const { data: menuState, error: menuError, loading: menuLoading, refetch } = useApiData(
    () => api.menuState(),
    []
  );

  const [running, setRunning] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [runError, setRunError] = useState(null);
  const [result, setResult] = useState(null);
  const [progressState, setProgressState] = useState(null);
  const progress = progressState;
  // Race winners as Skip Ahead runs them: each step's arrive in a batch,
  // then show one at a time, newest at the top of the list.
  const [winners, setWinners] = useState([]);
  const queue = React.useRef([]);
  const counter = React.useRef(0);
  const setProgress = (p, newWinners) => {
    setProgressState(p);
    if (p === null) { queue.current = []; setWinners([]); }
    (newWinners || []).forEach((w) => { counter.current += 1; queue.current.push({ ...w, id: counter.current }); });
  };
  React.useEffect(() => {
    let timer;
    const tick = () => {
      const backlog = queue.current.length;
      if (backlog) {
        // A backlog (a fast device) shows several per tick, so the list
        // keeps up with the sim instead of falling behind.
        const take = Math.max(1, Math.ceil(backlog / 3));
        const next = queue.current.splice(0, take).reverse();
        setWinners((prev) => [...next, ...prev].slice(0, WINNER_LIST_MAX));
      }
      timer = setTimeout(tick, 110);
    };
    tick();
    return () => clearTimeout(timer);
  }, []);

  const runRaces = async (races) => {
    if (races <= 0) return;
    setRunning(true);
    setRunError(null);
    try {
      setProgress(null);
      const res = await api.skipAheadRaces(races, setProgress);
      setResult(res);
      refreshMenuState();
      refreshTeamStatus();
    } catch (err) {
      setRunError(err);
    } finally {
      setRunning(false);
    }
  };

  const runYears = async (years) => {
    setRunning(true);
    setRunError(null);
    try {
      setProgress(null);
      const res = await api.skipAheadYears(years, setProgress);
      setResult(res);
      refreshMenuState();
      refreshTeamStatus();
    } catch (err) {
      setRunError(err);
    } finally {
      setRunning(false);
    }
  };

  const [targetYear, setTargetYear] = useState('');
  const [targetRace, setTargetRace] = useState('1');

  const runSkipTo = async () => {
    const year = parseInt(targetYear, 10);
    const race = parseInt(targetRace, 10) || 1;
    if (!year || year < menuState.current_year) return;
    setRunning(true);
    setRunError(null);
    try {
      setProgress(null);
      const res = await api.skipAheadTo(year, race, setProgress);
      setResult(res);
      refreshMenuState();
      refreshTeamStatus();
    } catch (err) {
      setRunError(err);
    } finally {
      setRunning(false);
    }
  };

  // Stop Sim: the sim stops after the race (or offseason) it's on and shows
  // how far it got.
  const stopSim = async () => {
    setStopping(true);
    try { await api.skipAheadStop(); } catch (err) { setStopping(false); setRunError(err); }
  };
  React.useEffect(() => { if (!running) setStopping(false); }, [running]);

  const handleRunAgain = () => {
    setResult(null);
    setProgress(null);
    refetch();
  };

  const winnersList = winners.length > 0 ? (
    <div className="table-scroll skip-winners">
        <SortTable>
          <thead><tr><th>Series</th><th>Race</th><th>#</th><th>Winner</th></tr></thead>
          <tbody>
            {winners.map((w) => (
              <tr key={w.id} className="skip-winner-row">
                <td className="muted skip-winner-series">{w.series}</td>
                <td>{w.race_name}</td>
                <td><NumberBadge number={w.number} colors={w.number_colors} driverName={w.driver} size="sm" /></td>
                <td>{w.driver}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
  ) : null;

  if (menuLoading) return <Loading />;
  if (menuError) return <ErrorBox error={menuError} onRetry={refetch} />;
  if (!menuState) return null;

  return (
    <div>
      {result && (
        <div>
          <SkipAheadSummary result={result} />
          <div className="cta-row" style={{ marginBottom: '1.5rem' }}>
            <button className="cta secondary" onClick={handleRunAgain}>SKIP AHEAD AGAIN</button>
          </div>
          {winnersList && (
            <div className="box">
              <div className="box-title">RACE WINNERS</div>
              {winnersList}
            </div>
          )}
        </div>
      )}

      {!result && (
        <div>
          <div className="box">
            <div className="box-title">SKIP TO SPECIFIC POINT</div>
            <p className="muted">Jump to a specific year and race number.</p>
            {!running && (
              <div style={{ display: 'flex', gap: '0.625rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                <div>
                  <div className="label" style={{ marginBottom: '0.25rem' }}>YEAR</div>
                  <input
                    className="search-input"
                    type="number"
                    min={menuState.current_year}
                    value={targetYear}
                    onChange={e => setTargetYear(e.target.value)}
                    placeholder={String(menuState.current_year)}
                    style={{ width: '5.625rem' }}
                  />
                </div>
                <div>
                  <div className="label" style={{ marginBottom: '0.25rem' }}>RACE #</div>
                  <input
                    className="search-input"
                    type="number"
                    min={1}
                    max={menuState.total_races}
                    value={targetRace}
                    onChange={e => setTargetRace(e.target.value)}
                    placeholder="1"
                    style={{ width: '4.375rem' }}
                  />
                </div>
                <button className="cta" onClick={runSkipTo} disabled={!targetYear}>
                  SKIP TO THIS POINT
                </button>
              </div>
            )}
          </div>

          <div className="box">
            <div className="box-title">SKIP AHEAD</div>
            <p className="muted">
              {menuState.season_complete
                ? `${menuState.current_year} season complete — next skip will run the offseason first.`
                : `Currently at Race ${menuState.current_race_index + 1} of ${menuState.total_races}, ${menuState.current_year}.`}
            </p>
            <ErrorBox error={runError} />
            {running ? (
              <>
                <Loading label={stopping ? 'STOPPING...' : 'SIMULATING...'} />
                {progress && (
                  <p className="muted skip-progress">
                    {progress.race_number >= progress.season_races
                      ? `${progress.year} season complete`
                      : `${progress.year} · Race ${progress.race_number + 1} of ${progress.season_races}`}
                    {' · '}
                    {progress.races_simulated} race{progress.races_simulated === 1 ? '' : 's'} simulated
                    {progress.seasons_completed > 0 && ` · ${progress.seasons_completed} season${progress.seasons_completed === 1 ? '' : 's'} completed`}
                  </p>
                )}
                <div className="cta-row">
                  <button className="cta danger" onClick={stopSim} disabled={stopping}>
                    {stopping ? 'STOPPING...' : 'STOP SIM'}
                  </button>
                </div>
                {winnersList}
              </>
            ) : (
              <div className="cta-row">
                {RACE_PRESETS.map((preset) => {
                  const disabled = preset.disabledIf ? preset.disabledIf(menuState) : false;
                  return (
                    <button
                      key={preset.label}
                      className="cta"
                      disabled={disabled}
                      title={disabled ? preset.disabledLabel : undefined}
                      onClick={() => runRaces(preset.getRaces(menuState))}
                    >
                      {preset.label.toUpperCase()}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <div className="box">
            <div className="box-title">SKIP WAY AHEAD</div>
            <p className="muted">Simulate multiple full seasons (races + offseason) at once.</p>
            {!running && (
              <div className="cta-row">
                {YEAR_PRESETS.map((years) => (
                  <button key={years} className="cta secondary" onClick={() => runYears(years)}>
                    SIM {years} YEAR{years !== 1 ? 'S' : ''}
                  </button>
                ))}
              </div>
            )}
          </div>

        </div>
      )}
    </div>
  );
}
