import React, { useState, useEffect } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox, OpenCarDot } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import NumberBadge from '../components/NumberBadge';
import RaceResultSummary, { RaceEventsModal } from '../components/RaceResultSummary';
import { RaceResultsView, LowerSeriesResultView, EntryListView, DevelopmentSeriesBox, QualifyingWatch } from './RaceWeekendPage';
import { getSettings } from '../settings';
import WeekendChallenge from '../components/WeekendChallenge';

// type "view" -> repeatable, just displays a panel, never "runs" anything.
// type "run"  -> fires the corresponding sim once; the backend is
//                cascading + idempotent (calling it again just re-returns
//                the same result), so the button staying clickable after
//                it's "done" is safe -- it just re-shows the same panel.
const STEPS = [
  { key: 'clash_field', type: 'view', label: 'VIEW CLASH FIELD' },
  { key: 'clash', type: 'run', runLabel: 'RUN THE CLASH', doneLabel: 'CLASH RESULTS' },
  { key: 'entry_list', type: 'view', label: 'VIEW ENTRY LISTS' },
  { key: 'qualifying', type: 'run', runLabel: 'RUN QUALIFYING', doneLabel: 'QUALIFYING RESULTS' },
  { key: 'duels', type: 'run', runLabel: 'RUN DUELS', doneLabel: 'DUEL RESULTS' },
  { key: 'starting_lineup', type: 'view', label: 'STARTING LINEUP' },
  { key: 'race', type: 'run', runLabel: 'RUN RACE', doneLabel: 'RACE RESULTS' },
];

// Everything a given step needs already simulated before it makes sense --
// used only to optimistically mark earlier buttons "done" in the UI when a
// later one cascades past them server-side; the backend enforces the real
// cascade regardless of what this component thinks has run.
const PREREQS = {
  clash: [], qualifying: ['clash'], duels: ['clash', 'qualifying'],
  race: ['clash', 'qualifying', 'duels'],
};

// Grouped for display -- matches how the real event actually flows: The
// Clash, then Daytona 500 qualifying (which now includes the Duels since
// they're what finish setting the grid), then the 500 itself.
const GROUPS = [
  { title: 'THE CLASH', steps: ['clash_field', 'clash'] },
  { title: 'DAYTONA 500 QUALIFYING', steps: ['entry_list', 'qualifying', 'duels'] },
  { title: 'DAYTONA 500', steps: ['starting_lineup', 'race'] },
];
const STEP_BY_KEY = Object.fromEntries(STEPS.map((s) => [s.key, s]));

function TransferTag({ row }) {
  // Chartered cars (and whoever already owns the front-row spot) never
  // show a tag here -- only open cars show whether they transferred in.
  if (row.entry_status !== 'open') return null;
  if (row.transfer_status === 'transferred') return <span className="tag win">TRANSFERRED</span>;
  if (row.transfer_status === 'dnq') return <span className="tag dnq">DNQ</span>;
  return null;
}

export default function SpeedweeksPage({ onDone }) {
  const { data: raceInfo, error: infoError, loading: infoLoading, refetch } = useApiData(
    () => api.raceWeekendInfo(),
    []
  );
  const { openDriver, openTeam, Modals } = useNameCardModals();

  const [ran, setRan] = useState(new Set());
  const [active, setActive] = useState(null);
  const [panelData, setPanelData] = useState({});
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [raceResult, setRaceResult] = useState(null);
  const [fullResultsRaceIndex, setFullResultsRaceIndex] = useState(null);
  const [statusLoaded, setStatusLoaded] = useState(false);
  // Race Events for The Clash or a Duel: {title, events, rows, laps}.
  const [eventsView, setEventsView] = useState(null);
  const [watchingQualifying, setWatchingQualifying] = useState(false);

  const markRan = (keys) => setRan((prev) => new Set([...prev, ...keys]));

  // Restore what's already been simulated this Daytona week so navigating
  // away and back doesn't make it look like The Clash (or qualifying, or
  // the Duels) reset -- the backend never actually re-runs a completed
  // step, but the buttons need to reflect that on load too.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const status = await api.speedweeksStatus();
        if (cancelled || !status) return;
        if (status.race_done) {
          onDone();
          return;
        }
        const done = [];
        if (status.clash_done) done.push('clash');
        if (status.qualifying_done) done.push('qualifying');
        if (status.duel1_done && status.duel2_done) done.push('duels');
        markRan(done);
      } catch (err) {
        // Nothing simulated yet for a brand-new week is a normal state,
        // not an error worth surfacing here.
      } finally {
        if (!cancelled) setStatusLoaded(true);
      }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runStep = async (key) => {
    setBusy(true);
    setActionError(null);
    try {
      let data;
      switch (key) {
        case 'clash_field':
          data = await api.speedweeksClashField();
          break;
        case 'clash':
          data = await api.speedweeksRunClash();
          markRan(['clash']);
          break;
        case 'entry_list':
          data = await api.raceWeekendEntryList();
          break;
        case 'qualifying':
          data = await api.speedweeksRunQualifying();
          // Watch Races: a qualifying session just run plays out car by car.
          setWatchingQualifying(!ran.has('qualifying') && !!getSettings().watchRaces && (data.qualifying_run || []).length > 0);
          markRan([...PREREQS.qualifying, 'qualifying']);
          break;
        case 'duels': {
          const [d1, d2] = await Promise.all([api.speedweeksRunDuel1(), api.speedweeksRunDuel2()]);
          data = { duel1: d1, duel2: d2 };
          markRan([...PREREQS.duels, 'duels']);
          break;
        }
        case 'starting_lineup':
          data = await api.speedweeksStartingLineup();
          markRan(PREREQS.duels.concat('duels'));
          break;
        case 'race': {
          const res = await api.speedweeksRunRace();
          markRan([...PREREQS.race, 'race']);
          setRaceResult(res);
          setBusy(false);
          return;
        }
        default:
          setBusy(false);
          return;
      }
      setPanelData((prev) => ({ ...prev, [key]: data }));
      setActive(key);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  if (fullResultsRaceIndex !== null) {
    return (
      <div>
        {raceResult && !raceResult.season_complete && (
          <div className="cta-row" style={{ marginTop: 0 }}>
            <button className="cta" onClick={onDone}>VIEW NEXT RACE</button>
          </div>
        )}
        <RaceResultSummary
          raceIndex={fullResultsRaceIndex}
          defaultShowFull
          onClose={() => setFullResultsRaceIndex(null)}
        />
        <Modals />
      </div>
    );
  }

  if (raceResult) {
    return (
      <div>
        <RaceResultsView
          result={raceResult}
          onViewFullResults={() => setFullResultsRaceIndex(raceResult.race_index)}
          onNextRace={onDone}
          openDriver={openDriver}
          openTeam={openTeam}
          autoWatch
        />
        <Modals />
      </div>
    );
  }

  if (infoLoading || !statusLoaded) return <Loading />;
  if (infoError) return <ErrorBox error={infoError} onRetry={refetch} />;
  if (!raceInfo) return null;

  return (
    <div>
      <div className="box">
        <div className="box-title">RACE {raceInfo.race_number} — {raceInfo.name.toUpperCase()} (SPEEDWEEKS)</div>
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
          GROUPS.map((group, i) => (
            <div key={group.title} style={i > 0 ? { marginTop: '1.125rem' } : undefined}>
              <div className="section-heading" style={{ marginTop: 0 }}>{group.title}</div>
              <div className="cta-row">
                {group.steps.map((key) => {
                  const s = STEP_BY_KEY[key];
                  const isRunStep = s.type === 'run';
                  const isRan = isRunStep && ran.has(s.key);
                  const label = isRunStep ? (isRan ? s.doneLabel : s.runLabel) : s.label;
                  const cls = isRunStep ? 'cta' : 'cta secondary';
                  return (
                    <button key={s.key} className={cls} onClick={() => runStep(s.key)}>
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </div>

      <WeekendChallenge weekKey={`${raceInfo.race_number}`} qualifyingDone={false} />
      <DevelopmentSeriesBox weekKey="speedweeks" active={active} setActive={setActive} openDriver={openDriver} />

      {active === 'clash_field' && panelData.clash_field && (
        <div className="box">
          <div className="box-title">THE CLASH — ENTRY LIST</div>
          <p className="muted" style={{ marginTop: 0 }}>
            {panelData.clash_field.entries.length} cars entered
          </p>
          <div className="table-scroll">
            <table>
              <thead><tr><th>#</th><th>Driver</th><th>Team</th></tr></thead>
              <tbody>
                {panelData.clash_field.entries.map((e) => (
                  <tr key={e.driver}>
                    <td><NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} size="sm" /></td>
                    <td><DriverNameLink name={e.driver} onOpen={openDriver} /></td>
                    <td><TeamNameLink name={e.team} onOpen={openTeam} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {active === 'clash' && panelData.clash && (
        <div className="box">
          <div className="box-title">THE CLASH — RESULTS</div>
          <p className="muted" style={{ marginTop: 0 }}>Non-points exhibition</p>
          {(panelData.clash.race_events || []).length > 0 && (
            <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
              <button className="cta secondary" onClick={() => setEventsView({ title: 'THE CLASH', events: panelData.clash.race_events, rows: panelData.clash.results, laps: panelData.clash.laps })}>RACE EVENTS</button>
            </div>
          )}
          <div className="table-scroll">
            <table>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th></th></tr></thead>
              <tbody>
                {panelData.clash.results.map((r) => (
                  <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                    <td className="pos-num">{r.position}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                    <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {active === 'entry_list' && panelData.entry_list && (
        <EntryListView data={panelData.entry_list} openDriver={openDriver} openTeam={openTeam} cupTitle="Daytona 500" />
      )}

      {active === 'qualifying' && panelData.qualifying && watchingQualifying && (
        <QualifyingWatch title="DAYTONA 500" run={panelData.qualifying.qualifying_run}
          onDone={() => setWatchingQualifying(false)} openDriver={openDriver} doneLabel="FULL ORDER" />
      )}
      {active === 'qualifying' && panelData.qualifying && !watchingQualifying && (
        <div className="box">
          <div className="box-title">DAYTONA 500 QUALIFYING — FULL ORDER</div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th></tr></thead>
              <tbody>
                {panelData.qualifying.qualifying_order.map((r) => (
                  <tr key={r.driver} className={r.rank <= 2 ? 'lead-row' : ''}>
                    <td className="pos-num">{r.rank}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {active === 'duels' && panelData.duels && (
        <div className="box">
          <div className="box-title">THE DUELS — RESULTS</div>
          <div className="grid-2-even">
            <div>
              <div className="section-heading">DUEL 1 (inside lane)</div>
              {(panelData.duels.duel1.race_events || []).length > 0 && (
                <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
                  <button className="cta secondary" onClick={() => setEventsView({ title: 'DUEL 1', events: panelData.duels.duel1.race_events, rows: panelData.duels.duel1.results, laps: panelData.duels.duel1.laps })}>RACE EVENTS</button>
                </div>
              )}
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Pts</th><th></th></tr></thead>
                  <tbody>
                    {panelData.duels.duel1.results.map((r) => (
                      <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        <td>{r.duel_points || ''}</td>
                        <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>} <TransferTag row={r} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div>
              <div className="section-heading">DUEL 2 (outside lane)</div>
              {(panelData.duels.duel2.race_events || []).length > 0 && (
                <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
                  <button className="cta secondary" onClick={() => setEventsView({ title: 'DUEL 2', events: panelData.duels.duel2.race_events, rows: panelData.duels.duel2.results, laps: panelData.duels.duel2.laps })}>RACE EVENTS</button>
                </div>
              )}
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Pts</th><th></th></tr></thead>
                  <tbody>
                    {panelData.duels.duel2.results.map((r) => (
                      <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        <td>{r.duel_points || ''}</td>
                        <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>} <TransferTag row={r} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {active === 'starting_lineup' && panelData.starting_lineup && (
        <div className="box">
          <div className="box-title">DAYTONA 500 — STARTING LINEUP</div>
          <p className="muted" style={{ marginTop: 0 }}>{panelData.starting_lineup.starting_lineup.length} starters</p>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th></tr></thead>
              <tbody>
                {panelData.starting_lineup.starting_lineup.map((r) => (
                  <tr key={r.driver} className={r.pos <= 2 ? 'lead-row' : ''}>
                    <td className="pos-num">{r.pos}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td>
                      <DriverNameLink name={r.driver} onOpen={openDriver} />
                      <OpenCarDot row={r} />
                      {r.sent_to_rear && <span className="muted" style={{ fontSize: '0.85em' }}>{' '}&middot; to the rear</span>}
                    </td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {panelData.starting_lineup.dnq_results.length > 0 && (
            <div>
              <div className="section-heading">DID NOT QUALIFY</div>
              <ul className="list-clean">
                {panelData.starting_lineup.dnq_results.map((q) => (
                  <li key={q.driver}>
                    <NumberBadge number={q.number} colors={q.number_colors} driverName={q.driver} size="sm" /> <DriverNameLink name={q.driver} onOpen={openDriver} /> — <TeamNameLink name={q.team} onOpen={openTeam} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {eventsView && (
        <RaceEventsModal title={eventsView.title} trackType="superspeedway" events={eventsView.events} rows={eventsView.rows}
          scheduledLaps={eventsView.laps} onClose={() => setEventsView(null)} />
      )}
      <Modals />
    </div>
  );
}
