import { TrackOutline } from '../components/TrackOutline';
import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData, useSeriesInfo, seriesName } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, OpenCarDot } from '../components/Common';
import { DriverNameLink, ChaseDriversContext } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import RaceResultSummary, { RaceEventsModal, PostRaceStandings, RaceBonusPoints } from '../components/RaceResultSummary';
import NumberBadge from '../components/NumberBadge';
import WeekendChallenge from '../components/WeekendChallenge';
import { getSettings } from '../settings';
import ConfirmDialog, { isConfirmSkipped } from '../components/ConfirmDialog';
import PickEm from '../components/PickEm';
import { useOwnTeam, YourTeamFinishes } from '../components/YourTeam';
import { ordinal, trackType } from '../format';
import { ManufacturerNameLink } from '../components/ManufacturerCardModal';

// Race results whose events already opened on their own (Watch Races), so
// coming back to the results screen doesn't start them again. Each race you
// run returns a new result object, so it's tracked by the object itself --
// keying by race number collided with the same race in later seasons (the
// Cup result has no year), which stopped Watch Races after season one.
const autoWatchedResults = new WeakSet();

/** True once per freshly run race when the Watch Races setting is on. */
export function shouldAutoWatch(autoWatch, result) {
  if (!autoWatch || !result || !getSettings().watchRaces || !(result.race_events || []).length) return false;
  if (autoWatchedResults.has(result)) return false;
  autoWatchedResults.add(result);
  return true;
}
import { AllStarCard } from './AllStarPage';
import { SpeedweeksCupCard } from './SpeedweeksPage';
import { SpecialEventCard } from '../components/SpecialEvents';
import StartingLineupButton from '../components/StartingLineup';
import SortTable from '../components/SortTable';

/**
 * A National/Truck/ARCA entry list for the weekend: the exact field that
 * series' race will run.
 */
function LowerSeriesEntryList({ list, openDriver }) {
  const college = list.entries.some((e) => e.college);
  return (
    <div className="box">
      <div className="box-title">{list.label.toUpperCase()}: {list.race_name.toUpperCase()} — ENTRY LIST</div>
      <p className="muted">{list.entries.length} cars entered &middot; <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />part-time</p>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>#</th><th>Driver</th><th>{college ? 'College' : 'Make'}</th></tr></thead>
          <tbody>
            {list.entries.map((e) => (
              <tr key={`${e.number}-${e.driver}`}>
                <td><NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={e.driver} onOpen={openDriver} />
                  {e.status !== 'Full-time' && <span className="open-car-dot" title="Part-time" aria-label="Part-time" />}
                </td>
                <td>{college ? (e.college || '\u2014') : (e.make ? <ManufacturerNameLink name={e.make} /> : '\u2014')}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

/** Every series' entry list for the race weekend, one tab per series. */
export function EntryListView({ data, openDriver, openTeam, cupTitle }) {
  const [series, setSeries] = useState('cup');
  const lowerLists = data.lower_series || [];
  const lower = lowerLists.find((l) => l.series === series);
  return (
    <div>
      {lowerLists.length > 0 && (
        <div className="nav-row" style={{ marginBottom: '1rem' }}>
          <button className={`nav-btn${series === 'cup' ? ' active' : ''}`} onClick={() => setSeries('cup')}>{seriesName('cup')}</button>
          {lowerLists.map((l) => (
            <button key={l.series} className={`nav-btn${series === l.series ? ' active' : ''}`} onClick={() => setSeries(l.series)}>
              {l.label}
            </button>
          ))}
        </div>
      )}
      {lower
        ? (
          // The lower series' own Chase field (not the Cup one) in yellow.
          <ChaseDriversContext.Provider value={new Set(lower.chase_drivers || [])}>
            <LowerSeriesEntryList list={lower} openDriver={openDriver} />
          </ChaseDriversContext.Provider>
        )
        : <CupEntryList data={data} openDriver={openDriver} openTeam={openTeam} title={cupTitle} />}
    </div>
  );
}

// Open cars (not chartered) get a yellow dot on the Cup entry list.
const isChartered = (e) => String(e.entry_status || '').toLowerCase() === 'chartered';

function CupEntryList({ data, openDriver, openTeam, title }) {
  // Southern 500: cars running a throwback scheme show who and when it honors.
  const own = useOwnTeam();
  const showThrowbacks = data.entries.some((e) => e.throwback);
  return (
    <div className="box">
      <div className="box-title">{(title || data.track.display_name).toUpperCase()} — ENTRY LIST</div>
      <p className="muted">
        {data.entries.length} cars entered &middot; max {data.max_field_size} starters &middot;{' '}
        <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />open car
      </p>
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>#</th><th>Driver</th><th>Team</th>{showThrowbacks && <th>Throwback</th>}</tr>
          </thead>
          <tbody>
            {data.entries.map((e) => (
              <tr key={`${e.number}-${e.driver}`} className={own.rowClass(e.team)}>
                <td><NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={e.driver} onOpen={openDriver} />
                  {!isChartered(e) && <span className="open-car-dot" title="Open car" aria-label="Open car" />}
                  {e.replacement_for && <span className="muted"> (sub for {e.replacement_for})</span>}
                </td>
                <td><TeamNameLink name={e.team} onOpen={openTeam} /></td>
                {showThrowbacks && (
                  <td>
                    {!e.throwback ? <span className="muted">—</span>
                      : e.throwback.year
                        ? <>{e.throwback.year} <DriverNameLink name={e.throwback.driver} onOpen={openDriver} /></>
                        : <span className="muted">Classic #{e.number} scheme</span>}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

const QUAL_CAR_MS = 750;

/**
 * Watch Races: qualifying, car by car. The cars go out in reverse order of
 * owner points; each one drops into the order where its lap ranks so far
 * (the first car out sits on the provisional pole until someone beats
 * it). `run` is the response's qualifying_run.
 */
export function QualifyingWatch({ title, run, onDone, openDriver, doneLabel = 'STARTING LINEUP' }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown >= run.length) return undefined;
    const timer = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 700 : QUAL_CAR_MS);
    return () => clearTimeout(timer);
  }, [shown, run.length]);
  const finished = shown >= run.length;
  const latest = shown > 0 ? run[shown - 1] : null;
  const order = run.slice(0, shown).sort((a, b) => a.rank - b.rank);
  const latestPos = latest ? order.findIndex((r) => r.driver === latest.driver) + 1 : null;
  const best = order[0];
  return (
    // A pop-up like Race Events; the starting lineup shows when it closes.
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onDone(); }}>
      <div className="modal-card race-events-card">
        <div className="race-events-top">
          <button className="modal-close" onClick={onDone} aria-label="Close">X</button>
          <div className="race-events-title-row">
            <div className="race-events-title">{title} — QUALIFYING</div>
          </div>
          <div className="race-events-lapline">
            <span className="race-events-lap" aria-live="polite">
              {finished
                ? `Qualifying complete: ${run.length} cars.`
                : latest
                  ? `${shown} of ${run.length}: #${latest.number} ${latest.driver}, P${latestPos}${latestPos > 1 ? ` (+${(latest.lap_time - best.lap_time).toFixed(3)})` : ''}`
                  : `${run.length} cars will make a qualifying run.`}
            </span>
          </div>
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta" onClick={onDone}>{finished ? doneLabel : `SKIP TO ${doneLabel}`}</button>
          </div>
        </div>
        <div className="race-events-scroll">
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Interval</th></tr></thead>
              <tbody>
                {order.map((r, idx) => (
                  <tr key={r.driver} className={latest && r.driver === latest.driver && !finished ? 'qual-latest-row' : idx === 0 ? 'lead-row' : ''}>
                    <td className="pos-num">{idx + 1}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td className="muted">{idx === 0 ? '—' : `+${(r.lap_time - best.lap_time).toFixed(3)}`}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * Heat races (a series' Qualifying Format): each heat's finishing order.
 * Every heat winner starts ahead of every runner-up, and so on.
 */
function HeatRacesView({ heats, openDriver }) {
  if (!heats || !heats.length) return null;
  return (
    <div style={{ marginBottom: '1rem' }}>
      <div className="heat-grid">
        {heats.map((h) => (
          <div key={h.heat} className="heat-box">
            <div className="section-heading">HEAT {h.heat}</div>
            <SortTable>
              <thead><tr><th>Fin</th><th>#</th><th>Driver</th><th>St</th></tr></thead>
              <tbody>
                {h.results.map((r) => (
                  <tr key={r.driver}>
                    <td className="pos-num">{r.finish}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td>
                      <DriverNameLink name={r.driver} onOpen={openDriver} />
                      {r.status !== 'Running' && <span className="muted" style={{ fontSize: '0.85em' }}> &middot; {r.status}</span>}
                    </td>
                    <td className="muted">{r.start}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        ))}
      </div>
      <div className="section-heading" style={{ marginTop: '1rem' }}>STARTING LINEUP</div>
    </div>
  );
}

function StartingLineupView({ data, openDriver, openTeam }) {
  const own = useOwnTeam();
  const open = data.starting_lineup.some((r) => r.entry_status && r.entry_status !== 'chartered');
  return (
    <div className="box">
      <div className="box-title">{data.track.display_name.toUpperCase()} — STARTING LINEUP</div>
      {data.rained_out && (
        <p style={{ marginBottom: 0 }}>🌧️ Qualifying was rained out, so the field is set by owner points.</p>
      )}
      {data.qualifying_format === 'none' && (
        <p style={{ marginBottom: 0 }}>No qualifying: the field is set by owner points.</p>
      )}
      <HeatRacesView heats={data.heats} openDriver={openDriver} />
      <p className="muted">
        {data.starting_lineup.length} starters
        {data.dnq_results.length > 0 ? ` \u00b7 ${data.dnq_results.length} did not qualify` : ''}
        {open && <>{' \u00b7 '}<span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />open car</>}
      </p>
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th></tr>
          </thead>
          <tbody>
            {data.starting_lineup.map((r, idx) => (
              <tr key={r.driver} className={`${idx === 0 ? 'lead-row' : ''} ${own.rowClass(r.team)}`}>
                <td className="pos-num">{idx + 1}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={r.driver} onOpen={openDriver} />
                  <OpenCarDot row={r} />
                  {r.sent_to_rear && (
                    <span className="muted" style={{ fontSize: '0.85em' }}>
                      {' '}&middot; to the rear (qualified {ordinal(r.qualified_position)})
                    </span>
                  )}
                </td>
                <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>

      {data.dnq_results.length > 0 && (
        <div>
          <div className="section-heading">DID NOT QUALIFY</div>
          <ul className="list-clean">
            {data.dnq_results.map((q) => (
              <li key={q.driver}>
                <NumberBadge number={q.number} colors={q.number_colors} driverName={q.driver} size="sm" /> <DriverNameLink name={q.driver} onOpen={openDriver} /> — <TeamNameLink name={q.team} onOpen={openTeam} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function RaceResultsView({ result, onViewFullResults, onNextRace, openDriver, openTeam, autoWatch = false }) {
  const top10 = result.race_results.slice(0, 10);
  const own = useOwnTeam();
  const mine = own.name ? result.race_results.map((r, i) => ({ ...r, finish: i + 1 })).filter((r) => r.team === own.name) : [];
  const laps = Math.max(result.track.laps || 0, ...result.race_results.map((r) => r.laps || r.laps_completed || 0));
  // Watch Races: while the race plays out, nothing behind it gives the
  // result away -- the results only appear once Race Events is closed.
  const [watching, setWatching] = useState(() => shouldAutoWatch(autoWatch, result));
  const [showEvents, setShowEvents] = useState(watching);
  const closeEvents = () => { setShowEvents(false); setWatching(false); };

  if (watching && showEvents) {
    return (
      <RaceEventsModal
        title={result.track.display_name.toUpperCase()}
        events={result.race_events}
        rows={result.race_results}
        scheduledLaps={result.track?.laps}
        trackType={result.track?.playback_type || result.track?.type}
        onClose={closeEvents}
      />
    );
  }

  return (
    <div>
      {!result.season_complete && onNextRace && (
        <div className="cta-row" style={{ marginTop: 0 }}>
          <button className="cta" onClick={onNextRace}>VIEW NEXT RACE</button>
        </div>
      )}

      <div className="box">
        <div className="box-title">{result.track.display_name.toUpperCase()} — RESULTS</div>
        <p className="muted">
          {trackType(result.track.type)} &middot; {laps} laps{laps > result.track.laps ? ` (${result.track.laps} scheduled)` : ''} &middot;{' '}
          {result.cautions} cautions &middot; {result.lead_changes} lead changes
          {result.overtime ? ' \u00b7 OVERTIME' : ''}
        </p>
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          <button className="cta secondary" onClick={onViewFullResults}>VIEW FULL RESULTS</button>
          {result.race_events?.length > 0 && (
            <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>
          )}
          <StartingLineupButton title={result.track.display_name.toUpperCase()} rows={result.race_results} dnq={result.dnq_results} rear={result.sent_to_rear} />
        </div>
        <YourTeamFinishes rows={mine} />
        <div className="table-scroll">
          <SortTable>
            <thead>
              <tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th>Started</th><th>Pts</th></tr>
            </thead>
            <tbody>
              {top10.map((r, idx) => (
                <tr key={r.driver} className={`${idx === 0 ? 'lead-row' : ''} ${own.rowClass(r.team)}`}>
                  <td className="pos-num">{idx + 1}</td>
                  <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                  <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                  <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                  <td>{r.start}</td>
                  <td>{r.race_points ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      </div>

      <div className="box">
        <div className="box-title">RACE RECAP</div>
        <div className="article-text">{result.article}</div>
      </div>

      {showEvents && (
        <RaceEventsModal
          title={result.track.display_name.toUpperCase()}
          events={result.race_events}
          rows={result.race_results}
          scheduledLaps={result.track?.laps}
          trackType={result.track?.playback_type || result.track?.type}
          onClose={closeEvents}
        />
      )}

      {result.season_complete && (
        <div className="box">
          <div className="box-title">SEASON COMPLETE</div>
          <p>That was the final race of the season. Head to the Offseason page to run Silly Season.</p>
          <div className="cta-row">
            <Link to="/offseason" className="cta" style={{ textDecoration: 'none' }}>GO TO OFFSEASON</Link>
          </div>
        </div>
      )}
    </div>
  );
}

// These two sit under the week's races: `refreshKey` changes when a race
// has been run or the week moves on, and they catch up.
function NewsBox({ refreshKey }) {
  const { data } = useApiData(() => api.nascarNews(), [refreshKey]);
  if (!data) return null;
  return (
    <div className="box">
      <div className="box-title">NASCAR NEWS</div>
      <p className="muted" style={{ marginTop: 0 }}>{data.heading}</p>
      <ul className="list-clean">
        {data.stories.map((story, idx) => (
          <li key={idx}>{story.headline ?? story}</li>
        ))}
      </ul>
    </div>
  );
}

function MiniStandingsBox({ openDriver, refreshKey }) {
  const { data } = useApiData(() => api.standings(), [refreshKey]);
  const own = useOwnTeam();
  const rows = data?.rows?.slice(0, 10) || [];
  if (rows.length === 0) return null;
  return (
    <div className="box">
      <div className="box-title">STANDINGS</div>
      <div className="table-scroll">
      <table>
        <tbody>
          {rows.map((row) => (
            <tr key={row.driver} className={`${row.position === 1 ? 'lead-row' : ''} ${own.rowClass(row.team)}`}>
              <td className="pos-num">{row.position}</td>
              <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
              <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
              <td>{row.points} pts</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
      <div className="cta-row">
        <Link to="/standings" className="cta secondary" style={{ textDecoration: 'none' }}>FULL STANDINGS</Link>
      </div>
    </div>
  );
}

/**
 * The Development Series and International Series boxes on the Race Weekend
 * and Speedweeks pages: a button per race this weekend -- run it, or view
 * it once run -- and the chosen race's results. A series racing its own
 * track says where ("CANADA SERIES @ CTMP"); the Euro Series' two races
 * each get a button. `weekKey` resets it for a new week; `active` /
 * `setActive` share the page's one-panel-at-a-time choice.
 */
export function DevelopmentSeriesBox({ weekKey, active, setActive, openDriver }) {
  const series = useSeriesInfo();
  return (
    <>
      <SeriesRaceBox title="DEVELOPMENT SERIES" keys={series.development} weekKey={weekKey} active={active}
        setActive={setActive} openDriver={openDriver} />
      {series.international.length > 0 && (
        <SeriesRaceBox title="INTERNATIONAL SERIES" keys={series.international} weekKey={weekKey} active={active}
          setActive={setActive} openDriver={openDriver} international />
      )}
    </>
  );
}

function SeriesRaceBox({ title, keys, weekKey, active, setActive, openDriver, international = false }) {
  const series = useSeriesInfo();
  const [statuses, setStatuses] = useState({});
  const [results, setResults] = useState({});
  const [busyKey, setBusyKey] = useState(null);
  const [error, setError] = useState(null);
  const loadStatus = (key) => api.lowerSeriesStatus(key)
    .then((status) => setStatuses((prev) => ({ ...prev, [key]: status })))
    .catch(() => {});
  useEffect(() => {
    setResults({});
    keys.forEach(loadStatus);
  }, [weekKey, keys.join(',')]); // eslint-disable-line react-hooks/exhaustive-deps

  // One button per race: a weekly series' race, or each of an
  // International/player-made series' races this weekend.
  const buttons = [];
  keys.forEach((key) => {
    const status = statuses[key];
    const name = series.name(key).toUpperCase();
    if (status?.races && status.races.length) {
      status.races.forEach((race) => {
        const own = international || series.ownTracks(key);
        const where = own ? `${name} @ ${race.track.toUpperCase()}` : name;
        buttons.push({
          id: `${key}:${race.slot}`, key, slot: race.slot, on: true, done: race.already_run, final: !!race.season_final,
          // A doubleheader's two races by their names ("@ SPAIN 150", "@ SPAIN 125").
          label: race.weekend_races > 1 && own ? `${name} @ ${race.race_name.toUpperCase()}` : where,
        });
      });
    } else if (!international || !status) {
      buttons.push({ id: key, key, slot: null, on: !!status?.races_this_week, done: !!status?.already_run, final: !!status?.season_final, label: name });
    } else {
      buttons.push({ id: key, key, slot: null, on: false, done: false, label: name });
    }
  });

  const run = async (button) => {
    setBusyKey(button.id);
    setError(null);
    try {
      const res = await api.lowerSeriesRun(button.key, button.slot);
      setResults((prev) => ({ ...prev, [button.id]: res }));
      loadStatus(button.key);
      setActive(button.id);
    } catch (err) {
      setError(err);
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <div className="box">
      <div className="box-title">{title}</div>
      <ErrorBox error={error} />
      <div className="cta-row">
        {buttons.map((b) => (
          <button key={b.id} className={b.on && b.final ? 'cta secondary season-final' : 'cta secondary'}
            title={b.on && b.final ? 'Season finale' : undefined}
            disabled={!b.on || busyKey === b.id} onClick={() => run(b)}>
            {!b.on
              ? `${b.label} (OFF THIS WEEK)`
              : busyKey === b.id
                ? 'RUNNING...'
                : b.done ? `VIEW ${b.label} RESULTS` : b.label}
          </button>
        ))}
      </div>
      {buttons.map((b) => (active === b.id && results[b.id] ? (
        <ChaseDriversContext.Provider key={b.id} value={new Set(statuses[b.key]?.chase_drivers || [])}>
          <LowerSeriesResultView result={results[b.id]} openDriver={openDriver} autoWatch />
        </ChaseDriversContext.Provider>
      ) : null))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Race Weekend (NMBeta 0.0.7.9): the week's track, forecast and track
// history up top, then a card per series -- racing this week first, each
// with its own ENTRY LIST / QUALIFYING / RUN RACE -- and NEXT WEEKEND to
// run whatever's left and move on.
// ---------------------------------------------------------------------------

// Filled weather icons in the accent color (the board's dark ground cuts a
// gap where a cloud sits over the sun).
const CLOUD = 'M19 52h29a12 12 0 0 0 1.5-23.9A16 16 0 0 0 19.3 24 13 13 0 0 0 19 52z';

function Sun({ cx, cy, r }) {
  const rays = [...Array(8)].map((_, i) => {
    const a = (i * Math.PI) / 4;
    return <line key={i} x1={cx + Math.cos(a) * (r + 4)} y1={cy + Math.sin(a) * (r + 4)}
      x2={cx + Math.cos(a) * (r + 9)} y2={cy + Math.sin(a) * (r + 9)} />;
  });
  return <g className="rw-wx-sun"><circle cx={cx} cy={cy} r={r} />{rays}</g>;
}

function Drops({ n = 3, y = 54 }) {
  return [...Array(n)].map((_, i) => (
    <path key={i} className="rw-wx-fill" d={`M${22 + i * 10} ${y}c2.5 3.5 3.8 5.6 3.8 7.2a3.8 3.8 0 0 1-7.6 0c0-1.6 1.3-3.7 3.8-7.2z`} />
  ));
}

function ForecastIcon({ icon }) {
  return (
    <svg className="rw-wx-icon" viewBox="0 0 68 68" aria-hidden="true">
      {icon === 'sunny' && <Sun cx={34} cy={34} r={13} />}
      {icon === 'partly' && <><Sun cx={23} cy={23} r={11} /><path className="rw-wx-fill rw-wx-cut" transform="translate(15 13) scale(0.85)" d={CLOUD} /></>}
      {icon === 'cloudy' && <><path className="rw-wx-fill" transform="translate(14 -4) scale(0.8)" d={CLOUD} style={{ opacity: 0.55 }} /><path className="rw-wx-fill rw-wx-cut" transform="translate(2 6)" d={CLOUD} /></>}
      {(icon === 'showers' || icon === 'rain') && <><path className="rw-wx-fill" transform="translate(2 -10)" d={CLOUD} /><Drops n={icon === 'rain' ? 4 : 3} y={47} /></>}
    </svg>
  );
}

function RainIcon() {
  return (
    <svg className="rw-wx-small" viewBox="0 0 68 68" aria-hidden="true">
      <path className="rw-wx-fill" transform="translate(2 -12)" d={CLOUD} /><Drops n={3} y={45} />
    </svg>
  );
}

function ThermometerIcon() {
  return (
    <svg className="rw-wx-small" viewBox="0 0 68 68" aria-hidden="true">
      <path className="rw-wx-line" d="M28 40V14a6 6 0 0 1 12 0v26a11 11 0 1 1-12 0z" />
      <circle className="rw-wx-fill" cx="34" cy="49" r="6" />
      <rect className="rw-wx-fill" x="31.5" y="26" width="5" height="22" rx="2.5" />
    </svg>
  );
}

function HistoryRow({ label, entry, openDriver, showWins }) {
  return (
    <div className="rw-row">
      <span className="rw-row-label">{label}</span>
      {entry ? (
        <span className="rw-row-value">
          {entry.number != null && <NumberBadge number={entry.number} colors={entry.number_colors} driverName={entry.driver} size="sm" />}
          <DriverNameLink name={entry.driver} onOpen={openDriver} />
          {showWins && entry.wins ? <span className="muted"> ({entry.wins})</span> : null}
        </span>
      ) : <span className="rw-row-value muted">—</span>}
    </div>
  );
}

export function WeekendInfoBoard({ data, historySeries, setHistorySeries, openDriver, historyTitle = 'TRACK HISTORY' }) {
  const fc = data.forecast || {};
  const h = data.history || {};
  const type = trackType(data.type);
  return (
    <div className="rw-info">
      <section className="rw-info-col">
        <div className="rw-col-head">
          <h3 className="rw-col-title">TRACK INFORMATION</h3>
          {(data.history_options || []).length > 1 && (
            <select value={data.history_series || historySeries} onChange={(e) => setHistorySeries(e.target.value)} aria-label="Series">
              {data.history_options.map((o) => <option key={o.key} value={o.key}>{o.name}</option>)}
            </select>
          )}
        </div>
        <div className="rw-track">
          <TrackOutline outline={data.outline} icon />
          <div>
            {data.cup_track && data.track !== data.cup_track && (
              <div className="rw-row"><span className="rw-row-label">Track</span><span className="rw-row-value">{data.track}</span></div>
            )}
            <div className="rw-row"><span className="rw-row-label">Location</span><span className="rw-row-value">{data.location || '—'}</span></div>
            <div className="rw-row"><span className="rw-row-label">Type</span><span className="rw-row-value">{type}</span></div>
            <div className="rw-row"><span className="rw-row-label">Length</span><span className="rw-row-value">{data.track_length} miles</span></div>
          </div>
        </div>
      </section>
      <section className="rw-info-col">
        <h3 className="rw-col-title">FORECAST</h3>
        <div className="rw-forecast">
          <div className="rw-forecast-main"><ForecastIcon icon={fc.icon} /><span>{fc.condition}</span></div>
          <div className="rw-forecast-nums">
            <span className="rw-wx-stat"><RainIcon /><b>{fc.rain}%</b><span className="sr-only"> chance of rain</span></span>
            <span className="rw-wx-stat"><ThermometerIcon /><b>{fc.temp}°F</b></span>
          </div>
        </div>
      </section>
      <section className="rw-info-col">
        <h3 className="rw-col-title">{historyTitle}</h3>
        <HistoryRow label="Most Recent Winner" entry={h.most_recent} openDriver={openDriver} />
        <HistoryRow label="Active Wins Leader" entry={h.active_leader} openDriver={openDriver} showWins />
        <HistoryRow label="All-Time Wins Leader" entry={h.all_time_leader} openDriver={openDriver} showWins />
      </section>
    </div>
  );
}

export function Chevron({ open, onClick, label }) {
  return (
    <button type="button" className={`series-card-chevron${open ? ' open' : ''}`} onClick={onClick} aria-label={label} aria-expanded={open}>
      <svg viewBox="0 0 24 14" aria-hidden="true"><path d="M2 2l10 10L22 2" /></svg>
    </button>
  );
}

/**
 * A Cup card with more than one event this weekend (Speedweeks: The Clash,
 * the Duels, the Daytona 500; the All-Star weekend: The Open, the fan vote,
 * the All-Star Race): the card's title and race info, a row per event with
 * its buttons, and the picked step's panel under them.
 * events: [{key, title, sub, buttons: [{key, label, primary, final, disabled}]}]
 */
export function MultiEventCard({ title, subs, events, open, setOpen, onButton, busy, children, extra }) {
  return (
    <div className={`rw-card${open ? ' open' : ''}`}>
      <div className="rw-card-head">
        <div className="rw-card-text">
          <h2 className="rw-card-title">{title}</h2>
          {subs.map((sub, i) => <div key={i} className="rw-card-sub rw-winner">{sub}</div>)}
        </div>
        <Chevron open={open} onClick={() => setOpen(!open)} label={`${open ? 'Hide' : 'Show'} ${title}`} />
      </div>
      <div className="rw-events">
        {events.map((ev) => (
          <div key={ev.key} className="rw-event">
            <div className="rw-event-text">
              <h3 className="rw-event-title">{ev.title}</h3>
              {ev.sub && <div className="rw-card-sub rw-winner">{ev.sub}</div>}
            </div>
            <div className="rw-card-actions">
              {ev.buttons.map((b) => (
                <button key={b.key} className={b.primary ? 'cta' : `cta secondary${b.final ? ' season-final' : ''}`}
                  disabled={!!busy || b.disabled} onClick={() => onButton(b.key)}>
                  {busy === b.key ? 'RUNNING...' : b.label}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
      {extra}
      {open && <div className="rw-card-panel">{children}</div>}
    </div>
  );
}

function LowerLineupView({ data, title, openDriver }) {
  const college = data.lineup.some((r) => r.college);
  return (
    <div className="box">
      <div className="box-title">{title} — STARTING LINEUP</div>
      {data.rained_out && <p style={{ marginTop: 0 }}>Qualifying was rained out, so the field lines up by points.</p>}
      {data.qualifying_format === 'none' && <p style={{ marginTop: 0 }}>No qualifying: the field lines up by points.</p>}
      <HeatRacesView heats={data.heats} openDriver={openDriver} />
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>{college ? 'College' : 'Make'}</th></tr></thead>
          <tbody>
            {data.lineup.map((r) => (
              <tr key={r.driver} className={r.dnq ? 'muted' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={r.driver} onOpen={openDriver} />
                  {r.status !== 'Full-time' && <span className="open-car-dot" title="Part-time" aria-label="Part-time" />}
                </td>
                <td>{college ? (r.college || '—') : (r.make ? <ManufacturerNameLink name={r.make} /> : '—')}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

function SeriesCard({ card, cupTrack, open, setOpen, panel, busy, onAction, openDriver, openTeam, cupChase, extra }) {
  const title = card.racing
    ? `${card.name.toUpperCase()} - ${String(card.race_name || '').toUpperCase()}`
    : `${card.name.toUpperCase()} - OFF WEEK`;
  const finalCls = card.season_final && !card.race_done ? ' season-final' : '';
  const chase = card.series === 'cup' ? cupChase : new Set(panel?.data?.chase_drivers || []);
  return (
    <div className={`rw-card${open ? ' open' : ''}`}>
      <div className="rw-card-head">
        <div className="rw-card-text">
          <h2 className="rw-card-title">{title}</h2>
          {card.racing && card.race_done && card.winner ? (
            <div className="rw-card-sub rw-winner">
              Race Winner:
              <NumberBadge number={card.winner.number} colors={card.winner.number_colors} driverName={card.winner.driver} size="sm" />
              <DriverNameLink name={card.winner.driver} onOpen={openDriver} />
            </div>
          ) : null}
          {card.racing && card.race_done && card.winner ? null : card.racing ? (
            <>
              <div className="rw-card-sub">
                {/* A series racing somewhere else this weekend says where (track first). */}
                {card.series !== 'cup' && card.track && card.track !== cupTrack ? `${card.track} - ` : ''}
                {card.laps} laps, {card.miles} miles
              </div>
              <div className="rw-card-sub">Race {card.race_number} of {card.races_total}{card.season_final ? ' · Season finale' : ''}</div>
            </>
          ) : (
            <div className="rw-card-sub">
              {card.next_race ? `Next Race: ${card.next_race} (Week ${card.next_week})` : 'Season Complete'}
            </div>
          )}
          {card.champion && (
            <div className="rw-card-sub rw-winner">
              Champion:
              <NumberBadge number={card.champion.number} colors={card.champion.number_colors} driverName={card.champion.driver} size="sm" />
              <DriverNameLink name={card.champion.driver} onOpen={openDriver} />
            </div>
          )}
        </div>
        {card.racing && (
          <div className="rw-card-actions">
            <button className="cta secondary" disabled={busy} onClick={() => onAction(card, 'entry')}>ENTRY LIST</button>
            {/* No qualifying (the field lines up by points): no button. */}
            {card.qualifying_format !== 'none' && (
              <button className={card.qualifying_done ? 'cta' : 'cta secondary'} disabled={busy} onClick={() => onAction(card, 'lineup')}>
                {card.qualifying_done ? 'LINEUP' : card.qualifying_format === 'heats' ? 'HEAT RACES' : 'QUALIFYING'}
              </button>
            )}
            <button className={card.race_done ? 'cta' : `cta secondary${finalCls}`} disabled={busy}
              title={card.season_final ? 'Season finale' : undefined} onClick={() => onAction(card, 'race')}>
              {busy === card.id ? 'RUNNING...' : card.race_done ? 'RESULTS' : 'RUN RACE'}
            </button>
          </div>
        )}
        {card.racing && <Chevron open={open} onClick={() => setOpen(!open)} label={`${open ? 'Hide' : 'Show'} ${card.name}`} />}
      </div>
      {extra}
      {open && (
        <div className="rw-card-panel">
          {!panel && <Loading />}
          {panel?.error && <ErrorBox error={panel.error} />}
          <ChaseDriversContext.Provider value={chase}>
            {panel?.kind === 'cup-entry' && <CupEntryList data={{ ...panel.data, lower_series: [] }} openDriver={openDriver} openTeam={openTeam} />}
            {panel?.kind === 'cup-lineup' && (panel.watch
              ? <QualifyingWatch title={panel.data.track.display_name.toUpperCase()} run={panel.data.qualifying_run}
                  onDone={() => panel.onWatched()} openDriver={openDriver} />
              : <StartingLineupView data={panel.data} openDriver={openDriver} openTeam={openTeam} />)}
            {panel?.kind === 'cup-race' && (panel.full
              ? <RaceResultSummary raceIndex={panel.data.race_index} defaultShowFull onClose={() => panel.onFull(false)} />
              : <RaceResultsView result={panel.data} onViewFullResults={() => panel.onFull(true)}
                  openDriver={openDriver} openTeam={openTeam} autoWatch={panel.fresh} />)}
            {panel?.kind === 'entry' && (
              <LowerSeriesEntryList list={{ label: card.name, race_name: card.race_name, entries: panel.data.entries }} openDriver={openDriver} />
            )}
            {panel?.kind === 'lineup' && <LowerLineupView data={panel.data} title={`${card.name.toUpperCase()}: ${String(card.race_name).toUpperCase()}`} openDriver={openDriver} />}
            {panel?.kind === 'race' && panel.data && <LowerSeriesResultView result={panel.data} openDriver={openDriver} autoWatch={panel.fresh} />}
          </ChaseDriversContext.Provider>
        </div>
      )}
    </div>
  );
}

export const NEXT_WEEKEND_SKIP = 'nmanager_skip_next_weekend_ask';

export default function RaceWeekendPage() {
  const { refreshMenuState, refreshTeamStatus, menuState } = useGame();
  const [historySeries, setHistorySeries] = useState('cup');
  const [tick, setTick] = useState(0);
  const [sideTick, setSideTick] = useState(0);
  const { data, error, loading, refetch } = useApiData(() => api.raceWeekendOverview(historySeries), [historySeries, tick]);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [openIds, setOpenIds] = useState({});
  const [panels, setPanels] = useState({});
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [askNext, setAskNext] = useState(false);
  const [lastRace, setLastRace] = useState(null);   // the race NEXT WEEKEND just ran
  const cupChase = new Set(data?.chase_drivers || []);
  const week = data?.week;

  // A new week: everything closes.
  useEffect(() => { setOpenIds({}); setPanels({}); }, [week]);

  // The Cup race NEXT WEEKEND ran on the way here: who won, and how the
  // player's cars did.
  const lastRaceBox = lastRace && (
    <div className="box last-race">
      <div className="box-title-row">
        <div className="box-title">LAST WEEK: {lastRace.race_name.toUpperCase()}</div>
        <button type="button" className="small-toggle" onClick={() => setLastRace(null)}>HIDE</button>
      </div>
      {lastRace.full ? (
        <RaceResultSummary raceIndex={lastRace.race_index} defaultShowFull onClose={() => setLastRace({ ...lastRace, full: false })} />
      ) : (
        <>
          <div className="your-team">
            <span className="your-team-label">WINNER</span>
            <div>
              <NumberBadge number={lastRace.winner.number} colors={lastRace.winner.number_colors} driverName={lastRace.winner.driver} size="sm" />{' '}
              <DriverNameLink name={lastRace.winner.driver} onOpen={openDriver} />
            </div>
          </div>
          <YourTeamFinishes rows={lastRace.player} />
          <div className="cta-row"><button type="button" className="cta secondary" onClick={() => setLastRace({ ...lastRace, full: true })}>VIEW FULL RESULTS</button></div>
        </>
      )}
    </div>
  );

  if (loading && !data) return <Loading />;
  if (error) {
    if (error.status === 409) {
      return (
        <div>
          <div className="box">
            <div className="box-title">SEASON COMPLETE</div>
            <p>{error.detail}</p>
            <div className="cta-row">
              <Link to="/offseason" className="cta" style={{ textDecoration: 'none' }}>GO TO OFFSEASON</Link>
            </div>
          </div>
          {lastRaceBox}
          <Modals />
        </div>
      );
    }
    return <ErrorBox error={error} onRetry={refetch} />;
  }
  if (!data) return null;

  const setPanel = (id, panel) => setPanels((p) => ({ ...p, [id]: panel }));
  const openCard = (id) => setOpenIds((o) => ({ ...o, [id]: true }));

  const onAction = async (card, kind) => {
    setBusy(card.id);
    setActionError(null);
    openCard(card.id);
    try {
      if (card.series === 'cup') {
        if (kind === 'entry') {
          setPanel('cup', { kind: 'cup-entry', data: await api.raceWeekendEntryList() });
        } else if (kind === 'lineup') {
          const wasRun = card.qualifying_done;
          const res = await api.raceWeekendRunQualifying();
          const watch = !wasRun && !!getSettings().watchRaces && (res.qualifying_run || []).length > 0;
          const panel = { kind: 'cup-lineup', data: res, watch };
          panel.onWatched = () => setPanel('cup', { ...panel, watch: false });
          setPanel('cup', panel);
        } else {
          const res = await api.raceWeekendRunRace(true);
          if (!card.race_done) {
            setLastRace(null);
            // The weekend's other races ran with it: their cards close (an
            // open one would still show its pre-race entry list or lineup).
            setPanels((p) => ({ cup: p.cup }));
            setOpenIds((o) => ({ cup: o.cup }));
          }
          const panel = { kind: 'cup-race', data: res, fresh: !card.race_done, full: false };
          panel.onFull = (full) => setPanel('cup', { ...panel, fresh: false, full });
          setPanel('cup', panel);
          refreshMenuState();
          refreshTeamStatus();
        }
      } else if (kind === 'entry') {
        setPanel(card.id, { kind: 'entry', data: await api.lowerSeriesEntryList(card.series, card.slot) });
      } else if (kind === 'lineup') {
        setPanel(card.id, { kind: 'lineup', data: await api.lowerSeriesQualify(card.series, card.slot) });
      } else {
        setPanel(card.id, { kind: 'race', data: await api.lowerSeriesRun(card.series, card.slot), fresh: !card.race_done });
      }
      setTick((t) => t + 1);
    } catch (err) {
      setPanel(card.id, { error: err });
    } finally {
      setBusy(null);
    }
  };

  const setOpen = (card) => async (value) => {
    setOpenIds((o) => ({ ...o, [card.id]: value }));
    if (value && card.racing && !panels[card.id]) {
      // Opens on where the weekend is: results, else the lineup, else the entry list.
      onAction(card, card.race_done ? 'race' : card.qualifying_done ? 'lineup' : 'entry');
      return;
    }
    if (value && !card.racing && !panels[card.id]) {
      try {
        const res = await api.lowerSeriesLastResult(card.series);
        setPanel(card.id, res ? { kind: 'race', data: res, fresh: false } : { error: { detail: 'No races yet this season.' } });
      } catch (err) {
        setPanel(card.id, { error: err });
      }
    }
  };

  const nextWeekend = async () => {
    setBusy('next');
    setActionError(null);
    try {
      const res = await api.raceWeekendNextWeekend();
      setLastRace(res?.race || null);
      refreshMenuState();
      refreshTeamStatus();
      setTick((t) => t + 1);
      window.scrollTo(0, 0);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(null);
    }
  };

  const cup = data.cards.find((c) => c.series === 'cup');
  // NEXT WEEKEND with races still to run asks first (until told not to).
  const unrun = data.cards.filter((c) => c.racing && !c.race_done);
  const onNext = () => {
    if (unrun.length && !isConfirmSkipped(NEXT_WEEKEND_SKIP)) setAskNext(true);
    else nextWeekend();
  };
  const unrunNames = unrun.length > 3 ? `${unrun.length} races` : unrun.map((c) => (c.series === 'cup' ? `the ${c.race_name}` : `the ${c.name} race`)).join(' and ').replace(/ and (?=.* and )/g, ', ');
  const newsKey = `${data.week}-${!!cup?.race_done}-${sideTick}`;
  return (
    <div>
      <ConfirmDialog open={askNext} skipStorageKey={NEXT_WEEKEND_SKIP} skipLabel="Don't ask again"
        message={`You haven't run ${unrunNames} yet. Simulate ${unrun.length === 1 ? 'it' : 'them'} and move on?`}
        confirmLabel="SIMULATE" cancelLabel="STAY HERE"
        onConfirm={() => { setAskNext(false); nextWeekend(); }} onCancel={() => setAskNext(false)} />
      {lastRaceBox}
      <div className="rw-board">
        <div className="rw-header">
          <h1 className="rw-title">WEEK {data.week}: {String(data.cup_track || data.track).toUpperCase()}</h1>
          <button className="cta" disabled={!!busy} onClick={onNext}>
            {busy === 'next' ? 'RUNNING THE WEEKEND...' : data.season_last_week ? 'FINISH SEASON' : 'NEXT WEEKEND'}
          </button>
        </div>
        <ErrorBox error={actionError} />
        <WeekendInfoBoard data={data} historySeries={historySeries} setHistorySeries={setHistorySeries} openDriver={openDriver} />
        <PickEm key={data.week} refreshKey={`${data.week}-${!!cup?.qualifying_done}-${!!cup?.race_done}-${tick}`} openDriver={openDriver} />
        <div className="rw-cards">
          {data.allstar_this_week && (
            <AllStarCard key={`allstar-${data.week}`} openDriver={openDriver} openTeam={openTeam} pageBusy={busy}
              onChanged={() => { refreshMenuState(); setTick((t) => t + 1); setSideTick((t) => t + 1); }} />
          )}
          {(data.special_events || []).map((ev) => (
            <SpecialEventCard key={`${ev.key}-${data.week}`} card={ev} openDriver={openDriver} pageBusy={busy}
              onChanged={() => { refreshMenuState(); setTick((t) => t + 1); setSideTick((t) => t + 1); }} />
          ))}
          {data.cards.map((card) => (card.series === 'cup' && data.is_speedweeks ? (
            <SpeedweeksCupCard key={`sw-${data.week}`} card={card} open={!!openIds.cup}
              setOpen={(v) => setOpenIds((o) => ({ ...o, cup: v }))}
              onChanged={(raceRun) => {
                if (raceRun) { setLastRace(null); setPanels({}); setOpenIds((o) => ({ cup: o.cup })); }
                refreshMenuState(); refreshTeamStatus(); setTick((t) => t + 1);
              }}
              pageBusy={busy} openDriver={openDriver} openTeam={openTeam}
              extra={<div className="rw-challenge"><WeekendChallenge key={data.week} raceOver={!!cup?.race_done} weekKey={`${data.week}-${!!cup?.qualifying_done}`} /></div>} />
          ) : (
            <SeriesCard key={card.id} card={card} cupTrack={data.cup_track || data.track} open={!!openIds[card.id]} setOpen={setOpen(card)}
              panel={panels[card.id]} busy={busy} onAction={onAction}
              openDriver={openDriver} openTeam={openTeam} cupChase={cupChase}
              extra={card.series === 'cup' ? (
                <div className="rw-challenge"><WeekendChallenge key={data.week} raceOver={!!cup?.race_done} weekKey={`${data.week}-${!!cup?.qualifying_done}`} /></div>
              ) : null} />
          )))}
        </div>
      </div>
      <NewsBox refreshKey={newsKey} />
      <MiniStandingsBox openDriver={openDriver} refreshKey={newsKey} />
      <Modals />
    </div>
  );
}

function LowerSeriesStageTable({ title, rows, openDriver }) {
  return (
    <div>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>{title}</div>
      <div className="table-scroll">
      <SortTable>
        <thead><tr><th>Pos</th><th>#</th><th>Driver</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.position}>
              <td className="pos-num">{r.position}</td>
              <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
              <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      </div>
    </div>
  );
}

/**
 * A National/Truck Series race result: the top 10, with a "View Full
 * Results" button (like the Cup Series) that shows the whole field with
 * points, plus each stage's top 10. Races run before the full finishing
 * order was saved only have their top 10, so they show no button.
 */
export function LowerSeriesResultView({ result, openDriver, autoWatch = false, defaultShowFull = false, openEvents = false }) {
  // Results are saved under the series' own label; show the player's name for it.
  const seriesNames = useSeriesInfo();
  const seriesKey = seriesNames.keyForLabel(result?.series);
  const seriesLabel = seriesKey ? seriesNames.name(seriesKey) : result?.series;
  const [showFull, setShowFull] = useState(defaultShowFull);
  // Watch Races: the results stay hidden until Race Events is closed.
  // NASCAR Classics (openEvents) watches the race the same way.
  const [watching, setWatching] = useState(() => shouldAutoWatch(autoWatch, result) || (openEvents && (result?.race_events || []).length > 0));
  const [showEvents, setShowEvents] = useState(watching);
  const closeEvents = () => { setShowEvents(false); setWatching(false); };
  if (!result) return null;
  const hasEvents = (result.race_events || []).length > 0;
  const fullRows = result.full_results || [];
  const canShowFull = fullRows.length > (result.results || []).length;
  const full = showFull && canShowFull;
  const rows = full ? fullRows : result.results;
  const hasStages = full && ((result.stage_1_results || []).length > 0 || (result.stage_2_results || []).length > 0);
  // Full results always show Status (like the Cup Series); the top 10 only
  // when one of those cars had trouble.
  const hasStatus = full || (rows || []).some((r) => r.status);
  const hasCollege = (rows || []).some((r) => r.college);
  const eventsTitle = (seriesLabel && !String(result.race_name || '').startsWith(seriesLabel)
    ? `${seriesLabel}: ${result.race_name}` : (result.race_name || '')).toUpperCase();
  if (watching && showEvents) {
    return (
      <RaceEventsModal title={eventsTitle} trackType={result.playback_type || result.type} events={result.race_events}
        rows={fullRows.length ? fullRows : result.results} scheduledLaps={result.race_laps} onClose={closeEvents} />
    );
  }
  return (
    <div style={{ marginTop: '0.875rem' }}>
      <div className="section-heading" style={{ marginTop: 0 }}>
        {/* Races from before series race names were "National Series @ Track". */}
        {seriesLabel && !String(result.race_name || '').startsWith(seriesLabel)
          ? `${seriesLabel}: ${result.race_name}` : result.race_name}
      </div>
      {(canShowFull || full || hasEvents) && (
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          {canShowFull && !full && <button className="cta secondary" onClick={() => setShowFull(true)}>VIEW FULL RESULTS</button>}
          {full && <button className="cta secondary" onClick={() => setShowFull(false)}>HIDE FULL RESULTS</button>}
          {hasEvents && <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>}
          <StartingLineupButton title={eventsTitle} rows={fullRows.length ? fullRows : result.results} dnq={result.dnq_results} />
        </div>
      )}
      {showEvents && (
        <RaceEventsModal
          title={(seriesLabel && !String(result.race_name || '').startsWith(seriesLabel)
            ? `${seriesLabel}: ${result.race_name}` : (result.race_name || '')).toUpperCase()}
          events={result.race_events}
          rows={fullRows.length ? fullRows : result.results}
          scheduledLaps={result.race_laps}
          trackType={result.playback_type || result.type}
          onClose={closeEvents}
        />
      )}
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Pos</th><th>#</th><th>Driver</th>{hasCollege && <th>College</th>}<th>Pts</th>{hasStatus && <th>Status</th>}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.position} className={full && r.position === 1 ? 'lead-row' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                {hasCollege && <td>{r.college || '—'}</td>}
                <td>{r.full_time === false && !r.scores_points ? '—' : (r.points ?? 0)}</td>
                {hasStatus && <td className={r.status ? 'muted' : ''}>{r.status || '—'}</td>}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {hasStages && (
        <div style={{ marginTop: '1rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(15rem, 1fr))', gap: '0.75rem' }}>
          {(result.stage_1_results || []).length > 0 && <LowerSeriesStageTable title="STAGE 1 TOP 10" rows={result.stage_1_results} openDriver={openDriver} />}
          {(result.stage_2_results || []).length > 0 && <LowerSeriesStageTable title="STAGE 2 TOP 10" rows={result.stage_2_results} openDriver={openDriver} />}
        </div>
      )}
      {full && <RaceBonusPoints bonuses={result.bonus_points} results={fullRows} openDriver={openDriver} />}
      {full && <PostRaceStandings rows={result.standings_after} label={result.standings_label} openDriver={openDriver} />}
      {/* Listed with the bonus points when it earned one. */}
      {full && result.fastest_lap && !(result.bonus_points || []).some((b) => b.key === 'fastest_lap_bonus') && (
        <p className="muted" style={{ margin: '1rem 0 0' }}>
          Fastest Lap:{' '}
          <NumberBadge number={result.fastest_lap.number} colors={result.fastest_lap.number_colors} driverName={result.fastest_lap.driver} size="sm" />{' '}
          <DriverNameLink name={result.fastest_lap.driver} onOpen={openDriver} />
          {!result.bonus_points && result.fastest_lap.bonus_point ? ' (+1 bonus point)' : ''}
        </p>
      )}
    </div>
  );
}
