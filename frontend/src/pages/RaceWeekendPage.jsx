import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, OpenCarDot } from '../components/Common';
import { DriverNameLink, ChaseDriversContext } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import RaceResultSummary, { RaceEventsModal, PostRaceStandings } from '../components/RaceResultSummary';
import NumberBadge from '../components/NumberBadge';
import WeekendChallenge from '../components/WeekendChallenge';
import { getSettings } from '../settings';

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
import AllStarPage from './AllStarPage';
import SpeedweeksPage from './SpeedweeksPage';

/**
 * A National/Truck/ARCA entry list for the weekend: the exact field that
 * series' race will run.
 */
function LowerSeriesEntryList({ list, openDriver }) {
  return (
    <div className="box">
      <div className="box-title">{list.label.toUpperCase()}: {list.race_name.toUpperCase()} — ENTRY LIST</div>
      <p className="muted">{list.entries.length} cars entered &middot; <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />part-time</p>
      <div className="table-scroll">
        <table>
          <thead><tr><th>#</th><th>Driver</th><th>Make</th></tr></thead>
          <tbody>
            {list.entries.map((e) => (
              <tr key={`${e.number}-${e.driver}`}>
                <td><NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} size="sm" /></td>
                <td>
                  <DriverNameLink name={e.driver} onOpen={openDriver} />
                  {e.status !== 'Full-time' && <span className="open-car-dot" title="Part-time" aria-label="Part-time" />}
                </td>
                <td>{e.make || '\u2014'}</td>
              </tr>
            ))}
          </tbody>
        </table>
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
          <button className={`nav-btn${series === 'cup' ? ' active' : ''}`} onClick={() => setSeries('cup')}>Cup Series</button>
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
  const showThrowbacks = data.entries.some((e) => e.throwback);
  return (
    <div className="box">
      <div className="box-title">{(title || data.track.display_name).toUpperCase()} — ENTRY LIST</div>
      <p className="muted">
        {data.entries.length} cars entered &middot; max {data.max_field_size} starters &middot;{' '}
        <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />open car
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr><th>#</th><th>Driver</th><th>Team</th>{showThrowbacks && <th>Throwback</th>}</tr>
          </thead>
          <tbody>
            {data.entries.map((e) => (
              <tr key={`${e.number}-${e.driver}`}>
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
        </table>
      </div>
    </div>
  );
}

const ordinal = (n) => {
  const v = n % 100;
  const suffix = (v >= 11 && v <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th');
  return `${n}${suffix}`;
};

const QUAL_CAR_MS = 450;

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
                ? `Qualifying complete -- ${run.length} cars.`
                : latest
                  ? `${shown} of ${run.length}: #${latest.number} ${latest.driver} -- P${latestPos}${latestPos > 1 ? ` (+${(latest.lap_time - best.lap_time).toFixed(3)})` : ''}`
                  : `${run.length} cars will make a qualifying run.`}
            </span>
          </div>
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta" onClick={onDone}>{finished ? doneLabel : `SKIP TO ${doneLabel}`}</button>
          </div>
        </div>
        <div className="race-events-scroll">
          <div className="table-scroll">
            <table>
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
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

function StartingLineupView({ data, openDriver, openTeam }) {
  return (
    <div className="box">
      <div className="box-title">{data.track.display_name.toUpperCase()} — STARTING LINEUP</div>
      {data.rained_out && (
        <p style={{ marginBottom: 0 }}>🌧️ Qualifying was rained out -- the field is set by owner points.</p>
      )}
      <p className="muted">
        {data.starting_lineup.length} starters
        {data.dnq_results.length > 0 ? ` \u00b7 ${data.dnq_results.length} did not qualify` : ''}
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th></tr>
          </thead>
          <tbody>
            {data.starting_lineup.map((r, idx) => (
              <tr key={r.driver} className={idx === 0 ? 'lead-row' : ''}>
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
        </table>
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
      {!result.season_complete && (
        <div className="cta-row" style={{ marginTop: 0 }}>
          <button className="cta" onClick={onNextRace}>VIEW NEXT RACE</button>
        </div>
      )}

      <div className="box">
        <div className="box-title">{result.track.display_name.toUpperCase()} — RESULTS</div>
        <p className="muted">
          {result.track.type.replace('_', ' ')} &middot; {result.track.laps} laps &middot;{' '}
          {result.cautions} cautions &middot; {result.lead_changes} lead changes
          {result.overtime ? ' \u00b7 OVERTIME' : ''}
        </p>
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          <button className="cta secondary" onClick={onViewFullResults}>VIEW FULL RESULTS</button>
          {result.race_events?.length > 0 && (
            <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>
          )}
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th>Started</th><th>Pts</th></tr>
            </thead>
            <tbody>
              {top10.map((r, idx) => (
                <tr key={r.driver} className={idx === 0 ? 'lead-row' : ''}>
                  <td className="pos-num">{idx + 1}</td>
                  <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                  <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                  <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                  <td>{r.start}</td>
                  <td>{r.race_points ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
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

function NewsBox() {
  const { data, error, loading, refetch } = useApiData(() => api.nascarNews(), []);
  if (loading || error || !data) return null;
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

function MiniStandingsBox({ openDriver }) {
  const { data, error, loading, refetch } = useApiData(() => api.standings(), []);
  const rows = data?.rows?.slice(0, 10) || [];
  if (loading || error || !data || rows.length === 0) return null;
  return (
    <div className="box">
      <div className="box-title">STANDINGS</div>
      <div className="table-scroll">
      <table>
        <tbody>
          {rows.map((row) => (
            <tr key={row.driver} className={row.position === 1 ? 'lead-row' : ''}>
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

export default function RaceWeekendPage() {
  const { refreshMenuState, refreshTeamStatus, menuState } = useGame();
  const { data: raceInfo, error: infoError, loading: infoLoading, refetch } = useApiData(
    () => api.raceWeekendInfo(),
    []
  );
  const { openDriver, openTeam, Modals } = useNameCardModals();
  // Chase drivers' names show in yellow on this week's Cup entry list,
  // qualifying and results (still-alive Cup Chase drivers), and on each
  // lower series' results (that series' Chase field).
  const cupChase = new Set(raceInfo?.chase_drivers || []);

  const [entryListData, setEntryListData] = useState(null);
  const [qualifyingData, setQualifyingData] = useState(null);
  const [watchingQualifying, setWatchingQualifying] = useState(false);
  const [raceResult, setRaceResult] = useState(null);
  const [fullResultsRaceIndex, setFullResultsRaceIndex] = useState(null);


  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  // Only one button's information shows at a time: 'entry', 'lineup',
  // 'national', 'truck' or 'arca' (null = none yet).
  const [activePanel, setActivePanel] = useState(null);

  // When the All-Star weekend is available, the Race Weekend page becomes
  // the All-Star page for that week — but only if we're not currently
  // showing a just-completed race result (race 12 / Watkins Glen finishes
  // and advances current_race to 12 = All-Star week, but the user needs
  // to see those results first before we swap the UI).
  if (menuState?.allstar_available && !raceResult) {
    return <AllStarPage onDone={() => { refreshMenuState(); refetch(); }} />;
  }

  const handleViewEntryList = async () => {
    setBusy(true);
    setActionError(null);
    try {
      const res = await api.raceWeekendEntryList();
      setEntryListData(res);
      setActivePanel('entry');
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleRunQualifying = async () => {
    setBusy(true);
    setActionError(null);
    const wasRun = qualifyingDone;
    try {
      const res = await api.raceWeekendRunQualifying();
      setQualifyingData(res);
      // Watch Races: a qualifying session just run plays out car by car.
      setWatchingQualifying(!wasRun && !!getSettings().watchRaces && (res.qualifying_run || []).length > 0);
      setActivePanel('lineup');
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleRunRace = async () => {
    setBusy(true);
    setActionError(null);
    try {
      const res = await api.raceWeekendRunRace();
      setRaceResult(res);
      refreshMenuState();
      refreshTeamStatus();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleNextRace = () => {
    setFullResultsRaceIndex(null);
    setEntryListData(null);
    setQualifyingData(null);
    setRaceResult(null);
    setActivePanel(null);
    refetch();
  };

  if (fullResultsRaceIndex !== null) {
    return (
      <div>
        {/* Same as on the results: straight on to the next race from here. */}
        {raceResult && !raceResult.season_complete && (
          <div className="cta-row" style={{ marginTop: 0 }}>
            <button className="cta" onClick={handleNextRace}>VIEW NEXT RACE</button>
          </div>
        )}
        <ChaseDriversContext.Provider value={cupChase}>
          <RaceResultSummary
            raceIndex={fullResultsRaceIndex}
            defaultShowFull
            onClose={() => setFullResultsRaceIndex(null)}
          />
        </ChaseDriversContext.Provider>
        <Modals />
      </div>
    );
  }

  if (raceResult) {
    return (
      <div>
        <ChaseDriversContext.Provider value={cupChase}>
          <RaceResultsView
            result={raceResult}
            onViewFullResults={() => setFullResultsRaceIndex(raceResult.race_index)}
            onNextRace={handleNextRace}
            openDriver={openDriver}
            openTeam={openTeam}
            autoWatch
          />
        </ChaseDriversContext.Provider>
        <Modals />
      </div>
    );
  }

  if (infoLoading) return <Loading />;

  if (infoError) {
    if (infoError.status === 409) {
      return (
        <div className="box">
          <div className="box-title">SEASON COMPLETE</div>
          <p>{infoError.detail}</p>
          <div className="cta-row">
            <Link to="/offseason" className="cta" style={{ textDecoration: 'none' }}>GO TO OFFSEASON</Link>
          </div>
        </div>
      );
    }
    return <ErrorBox error={infoError} onRetry={refetch} />;
  }

  if (!raceInfo) return null;

  // Daytona 500 week uses the Speedweeks flow (The Clash -> Qualifying ->
  // Duels -> the 500 itself) instead of the normal 3-step race weekend --
  // same swap-in pattern as the All-Star week above.
  if (raceInfo.is_speedweeks) {
    return (
      <SpeedweeksPage
        onDone={() => { refreshMenuState(); refreshTeamStatus(); refetch(); }}
      />
    );
  }

  const qualifyingDone = qualifyingData?.qualifying_done ?? raceInfo.qualifying_done;

  return (
    <div>
      <div className="box">
        <div className="box-title">RACE {raceInfo.race_number} — {raceInfo.name.toUpperCase()}</div>
        <div className="stat-strip">
          <div><span className="label">TRACK</span><span className="value">{raceInfo.track}</span></div>
          <div><span className="label">TYPE</span><span className="value">{raceInfo.type.replace('_', ' ').toUpperCase()}</span></div>
          <div><span className="label">LAPS</span><span className="value">{raceInfo.laps}</span></div>
          <div><span className="label">MILES</span><span className="value">{raceInfo.distance_miles}</span></div>
        </div>
        <ErrorBox error={actionError} />
        {busy ? (
          <Loading label="WORKING..." />
        ) : (
          <div className="cta-row">
            <button className="cta secondary" onClick={handleViewEntryList}>VIEW ENTRY LISTS</button>
            <button className="cta" onClick={handleRunQualifying}>
              {qualifyingDone ? 'STARTING LINEUP' : 'RUN QUALIFYING'}
            </button>
            <button className="cta" onClick={handleRunRace}>RUN RACE</button>
          </div>
        )}
      </div>

      <DevelopmentSeriesBox weekKey={`${raceInfo.race_number}`} active={activePanel} setActive={setActivePanel} openDriver={openDriver} />

      <WeekendChallenge weekKey={`${raceInfo.race_number}`} qualifyingDone={qualifyingDone} />

      <ChaseDriversContext.Provider value={cupChase}>
        {activePanel === 'entry' && entryListData && <EntryListView data={entryListData} openDriver={openDriver} openTeam={openTeam} />}
        {activePanel === 'lineup' && qualifyingData && (watchingQualifying
          ? <QualifyingWatch title={qualifyingData.track.display_name.toUpperCase()} run={qualifyingData.qualifying_run}
              onDone={() => setWatchingQualifying(false)} openDriver={openDriver} />
          : <StartingLineupView data={qualifyingData} openDriver={openDriver} openTeam={openTeam} />)}
      </ChaseDriversContext.Provider>
      <NewsBox />
      <MiniStandingsBox openDriver={openDriver} />
      <Modals />
    </div>
  );
}

function LowerSeriesStageTable({ title, rows, openDriver }) {
  return (
    <div>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>{title}</div>
      <div className="table-scroll">
      <table>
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
      </table>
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
        <table>
          <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Pts</th>{hasStatus && <th>Status</th>}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.position} className={full && r.position === 1 ? 'lead-row' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.full_time === false && !r.scores_points ? '—' : (r.points ?? 0)}</td>
                {hasStatus && <td className={r.status ? 'muted' : ''}>{r.status || '—'}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {hasStages && (
        <div style={{ marginTop: '1rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(15rem, 1fr))', gap: '0.75rem' }}>
          {(result.stage_1_results || []).length > 0 && <LowerSeriesStageTable title="STAGE 1 TOP 10" rows={result.stage_1_results} openDriver={openDriver} />}
          {(result.stage_2_results || []).length > 0 && <LowerSeriesStageTable title="STAGE 2 TOP 10" rows={result.stage_2_results} openDriver={openDriver} />}
        </div>
      )}
      {full && <PostRaceStandings rows={result.standings_after} openDriver={openDriver} />}
      {full && result.fastest_lap && (
        <p className="muted" style={{ margin: '1rem 0 0' }}>
          Fastest Lap:{' '}
          <NumberBadge number={result.fastest_lap.number} colors={result.fastest_lap.number_colors} driverName={result.fastest_lap.driver} size="sm" />{' '}
          <DriverNameLink name={result.fastest_lap.driver} onOpen={openDriver} />
          {result.fastest_lap.bonus_point ? ' (+1 bonus point)' : ''}
        </p>
      )}
    </div>
  );
}
