// Exhibition events (NMBeta 0.0.12.7): the Prelude to the Dream, the
// 6 Hours of NASCAR and the NASCAR Rally -- their Race Weekend card, their
// results (also shown from the Schedule and Misc. Stats) and the Rally's
// run-by-run watch view.
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import NumberBadge from './NumberBadge';
import { DriverNameLink } from './DriverCardModal';
import { RaceEventsModal } from './RaceResultSummary';
import { ErrorBox } from './Common';
import { getSettings } from '../settings';
import { ManufacturerNameLink } from './ManufacturerCardModal';
import StartingLineupButton from './StartingLineup';
import SortTable from './SortTable';


function Badge({ r }) {
  return <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" />;
}

function fmtGap(g) {
  if (g == null) return '';
  if (g < 60) return `+${g.toFixed(3)}`;
  const m = Math.floor(g / 60);
  return `+${m}:${(g - m * 60).toFixed(3).padStart(6, '0')}`;
}

/** The Rally, run by run: each car's time drops into the order. */
export function TimeTrialWatch({ title, runs, onDone, openDriver }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown >= runs.length) return undefined;
    const timer = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 900 : 1100);
    return () => clearTimeout(timer);
  }, [shown, runs.length]);
  const finished = shown >= runs.length;
  const done = runs.slice(0, shown);
  const timed = done.filter((r) => r.time != null).sort((a, b) => a.time - b.time);
  const out = done.filter((r) => r.time == null);
  const latest = shown > 0 ? runs[shown - 1] : null;
  const best = timed[0];
  const fmt = (t) => { const m = Math.floor(t / 60); return `${m}:${(t - m * 60).toFixed(3).padStart(6, '0')}`; };
  let line = `${runs.length} cars will make a run.`;
  if (finished) line = `Rally complete — ${best ? `${best.driver} wins in ${fmt(best.time)}` : 'no finishers'}.`;
  else if (latest) {
    line = latest.time == null
      ? `${shown} of ${runs.length}: #${latest.number} ${latest.driver} — out (${latest.dnf})`
      : `${shown} of ${runs.length}: #${latest.number} ${latest.driver} — ${fmt(latest.time)}, P${timed.indexOf(latest) + 1}`;
  }
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onDone(); }}>
      <div className="modal-card race-events-card">
        <div className="race-events-top">
          <button className="modal-close" onClick={onDone} aria-label="Close">X</button>
          <div className="race-events-title-row"><div className="race-events-title">{title}</div></div>
          <div className="race-events-lapline"><span className="race-events-lap" aria-live="polite">{line}</span></div>
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta" onClick={onDone}>{finished ? 'RESULTS' : 'SKIP TO RESULTS'}</button>
          </div>
        </div>
        <div className="race-events-scroll">
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Time</th></tr></thead>
              <tbody>
                {timed.map((r, idx) => (
                  <tr key={r.driver} className={latest && r.driver === latest.driver && !finished ? 'qual-latest-row' : idx === 0 ? 'lead-row' : ''}>
                    <td className="pos-num">{idx + 1}</td>
                    <td><Badge r={r} /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td className={idx === 0 ? '' : 'muted'}>{idx === 0 ? fmt(r.time) : fmtGap(r.time - best.time)}</td>
                  </tr>
                ))}
                {out.map((r) => (
                  <tr key={r.driver}>
                    <td className="pos-num">—</td>
                    <td><Badge r={r} /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td className="muted">DNF</td>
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

/** An event's full results: tables for its main event plus its extras. */
export function SpecialEventResults({ result, openDriver, autoWatch = false }) {
  // Watch Races: a race you just ran plays on its own.
  const watchOn = autoWatch && !!getSettings().watchRaces;
  const [showEvents, setShowEvents] = useState(watchOn && result?.key !== 'rally' && (result?.race_events || []).length > 0);
  const [watching, setWatching] = useState(watchOn && result?.key === 'rally');
  const [byClass, setByClass] = useState(false);
  if (!result) return null;
  const key = result.key;
  const title = `${result.year} ${result.name}`.toUpperCase();
  if (watching) {
    return <TimeTrialWatch title={title} runs={result.runs || []} onDone={() => setWatching(false)} openDriver={openDriver} />;
  }
  return (
    <div style={{ marginTop: '0.75rem' }}>
      <div className="section-heading" style={{ marginTop: 0 }}>{result.name}: {result.track}</div>
      <p className="muted" style={{ marginTop: 0 }}>
        {key === 'six_hours' && `${result.laps} laps (${result.miles} miles), ${result.cautions} cautions.`}
        {key === 'prelude' && `Four heat races, then a ${result.laps}-lap main event.`}
        {key === 'manufacturers' && `${result.laps} laps (${result.miles} miles)${result.location ? ` in ${result.location}` : ''}. Identical cars; the make with the most points wins.`}
        {key === 'rally' && `Time trial: one car at a time. Winning time ${result.winning_time}.`}
      </p>
      <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
        {key === 'rally'
          ? <button className="cta secondary" onClick={() => setWatching(true)}>WATCH THE RALLY</button>
          : (result.race_events || []).length > 0 && <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>}
        {key !== 'rally' && <StartingLineupButton title={title} rows={result.results} />}
      </div>
      {showEvents && (
        <RaceEventsModal title={title} events={result.race_events} rows={result.results}
          scheduledLaps={result.laps} trackType={result.track_type} timed={key === 'six_hours'} onClose={() => setShowEvents(false)} />
      )}
      {key === 'prelude' && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>TEAM STANDINGS</div>
          <div className="table-scroll" style={{ marginBottom: '1rem' }}>
            <SortTable>
              <thead><tr><th>Pos</th><th>Team</th><th>Charity</th>{(result.teams || []).some((t) => t.points != null) ? <th>Points</th> : <th>Avg. Finish</th>}<th>Donation</th></tr></thead>
              <tbody>
                {(result.teams || []).map((t) => (
                  <tr key={t.team} className={t.position === 1 ? 'lead-row' : ''}>
                    <td className="pos-num">{t.position}</td>
                    <td><span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: t.color, borderRadius: 2, marginRight: '0.4em', boxShadow: '0 0 0 1px rgba(255,255,255,0.35)' }} /><ManufacturerNameLink name={t.team} /></td>
                    <td>{t.charity}</td>
                    <td>{t.points != null ? t.points : t.average_finish}</td>
                    <td>${(t.donation || 0).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </>
      )}
      {key === 'manufacturers' && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>MANUFACTURER STANDINGS</div>
          <div className="table-scroll" style={{ marginBottom: '1rem' }}>
            <SortTable>
              <thead><tr><th>Pos</th><th>Manufacturer</th><th>Points</th><th>Best Finish</th></tr></thead>
              <tbody>
                {(result.teams || []).map((t) => (
                  <tr key={t.team} className={t.position === 1 ? 'lead-row' : ''}>
                    <td className="pos-num">{t.position}</td>
                    <td><span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: t.color, borderRadius: 2, marginRight: '0.4em', boxShadow: '0 0 0 1px rgba(255,255,255,0.35)' }} /><ManufacturerNameLink name={t.team} /></td>
                    <td>{t.points}</td>
                    <td>{t.best}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </>
      )}
      {key === 'six_hours' && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>CLASS WINNERS</div>
          <div className="table-scroll" style={{ marginBottom: '1rem' }}>
            <SortTable>
              <thead><tr><th>Class</th><th>Winner</th></tr></thead>
              <tbody>
                {(result.classes || []).map((c) => {
                  const r = (result.results || []).find((x) => x.driver === c.winner) || { driver: c.winner };
                  return (
                    <tr key={c.key}>
                      <td>{c.class}</td>
                      <td><Badge r={r} /> <DriverNameLink name={c.winner} onOpen={openDriver} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </SortTable>
          </div>
        </>
      )}
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>{key === 'prelude' ? 'MAIN EVENT' : 'RESULTS'}</div>
      {key === 'six_hours' && (
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.75rem' }}>
          <button className={byClass ? 'nav-btn' : 'nav-btn active'} onClick={() => setByClass(false)}>Full Results</button>
          <button className={byClass ? 'nav-btn active' : 'nav-btn'} onClick={() => setByClass(true)}>By Class</button>
        </div>
      )}
      {key === 'six_hours' && byClass ? (result.classes || []).map((c) => {
        const rows = (result.results || []).filter((r) => r.class === c.class)
          .sort((a, b) => (a.class_position || 99) - (b.class_position || 99));
        return (
          <div key={c.key} style={{ marginBottom: '1rem' }}>
            <div className="section-heading" style={{ fontSize: '1rem' }}>{c.class.toUpperCase()}</div>
            <div className="table-scroll">
              <SortTable>
                <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Overall</th><th>Status</th></tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.driver} className={r.class_position === 1 ? 'lead-row' : ''}>
                      <td className="pos-num">{r.class_position}</td>
                      <td><Badge r={r} /></td>
                      <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                      <td>{r.position}</td>
                      <td className={r.status && r.status !== 'Running' ? 'muted' : ''}>{r.status || 'Running'}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          </div>
        );
      }) : (
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th>
              {key === 'six_hours' && <><th>Class</th><th>In Class</th></>}
              {key === 'manufacturers' && <><th>Make</th><th>Pts</th></>}
              {key === 'rally' ? <th>Time</th> : <th>Status</th>}
            </tr>
          </thead>
          <tbody>
            {(result.results || []).map((r) => (
              <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><Badge r={r} /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                {key === 'six_hours' && <><td>{r.class}</td><td>{r.class_position}</td></>}
                {key === 'manufacturers' && <><td><ManufacturerNameLink name={r.manufacturer} /></td><td>{[21, 17, 14, 12, 10, 9, 8, 7, 6, 5, 4, 3][r.position - 1] || 0}</td></>}
                {key === 'rally'
                  ? <td className={r.position === 1 ? '' : 'muted'}>{r.status === 'DNF' ? `DNF (${r.dnf})` : r.position === 1 ? r.time_text : fmtGap(r.gap)}</td>
                  : <td className={r.status && r.status !== 'Running' ? 'muted' : ''}>{r.status || 'Running'}</td>}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      )}
      {key === 'prelude' && (result.heats || []).length > 0 && (
        <div style={{ marginTop: '1rem' }}><PreludeHeats heats={result.heats} openDriver={openDriver} /></div>
      )}
    </div>
  );
}

/** A past year's results in a pop-up (Schedule, Misc. Stats). */
export function SpecialEventResultsModal({ eventKey, year, onClose, openDriver }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    api.specialEventResults(eventKey, year).then(setResult).catch(setError);
  }, [eventKey, year]);
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <ErrorBox error={error} />
        {result ? <SpecialEventResults result={result} openDriver={openDriver} /> : !error && <p className="muted">Loading...</p>}
      </div>
    </div>
  );
}

/** Race Weekend: the event's card (entry list, run, results). */
export function SpecialEventCard({ card, openDriver, onChanged, pageBusy }) {
  const [open, setOpen] = useState(false);
  const [panel, setPanel] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const act = async (kind) => {
    setBusy(kind); setError(null); setOpen(true);
    try {
      if (kind === 'field') setPanel({ kind, data: await api.specialEventField(card.key) });
      else if (kind === 'heats') {
        const data = await api.preludeHeats();
        setPanel({ kind, data });
        if (!card.heats_done && onChanged) onChanged();
      } else if (kind === 'run') {
        const res = await api.runSpecialEvent(card.key);
        setPanel({ kind: 'results', data: res, fresh: true });
        if (onChanged) onChanged();
      } else setPanel({ kind: 'results', data: await api.specialEventResults(card.key, card.year) });
    } catch (err) { setError(err); } finally { setBusy(null); }
  };
  const isBusy = !!busy || !!pageBusy;
  return (
    <div className={`rw-card${open ? ' open' : ''}`}>
      <div className="rw-card-head">
        <div className="rw-card-text">
          <h2 className="rw-card-title">{card.name.toUpperCase()}</h2>
          {(card.subs || []).map((s) => <div key={s} className="rw-card-sub">{s}</div>)}
          {card.done && card.winner && (
            <div className="rw-card-sub rw-winner">
              Winner: <Badge r={card.winner} /> <DriverNameLink name={card.winner.driver} onOpen={openDriver} />
            </div>
          )}
          <div className="rw-card-sub">{card.kind}</div>
        </div>
        <div className="rw-card-actions">
          <button className="cta secondary" disabled={isBusy} onClick={() => act('field')}>ENTRY LIST</button>
          {card.key === 'prelude' && (
            <button className={card.heats_done ? 'cta secondary' : 'cta'} disabled={isBusy} onClick={() => act('heats')}>
              {busy === 'heats' ? 'RUNNING...' : card.heats_done ? 'HEAT RESULTS' : 'RUN HEATS'}
            </button>
          )}
          <button className={card.done ? 'cta secondary' : 'cta'} disabled={isBusy} onClick={() => act(card.done ? 'results' : 'run')}>
            {busy === 'run' ? 'RUNNING...' : card.done ? 'RESULTS' : 'RUN RACE'}
          </button>
        </div>
        <button type="button" className={`series-card-chevron${open ? ' open' : ''}`} aria-expanded={open}
          aria-label={`${open ? 'Hide' : 'Show'} ${card.name}`}
          onClick={() => { if (!open && !panel) act(card.done ? 'results' : card.heats_done ? 'heats' : 'field'); else setOpen(!open); }}>
          <svg viewBox="0 0 24 14" aria-hidden="true"><path d="M2 2l10 10L22 2" /></svg>
        </button>
      </div>
      {open && (
        <div className="rw-card-panel">
          <ErrorBox error={error} />
          {panel?.kind === 'field' && (
            <div className="table-scroll">
              <p className="muted">{panel.data.entries.length} drivers</p>
              <SortTable>
                <thead><tr><th>#</th><th>Driver</th>{card.key === 'six_hours' && <><th>Class</th><th>From</th></>}{card.key === 'manufacturers' && <th>Make</th>}</tr></thead>
                <tbody>
                  {panel.data.entries.map((r) => (
                    <tr key={r.driver}>
                      <td><Badge r={r} /></td>
                      <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                      {card.key === 'six_hours' && <><td>{r.class}</td><td className="muted">{r.series}</td></>}
                      {card.key === 'manufacturers' && <td><ManufacturerNameLink name={r.manufacturer} /></td>}
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          )}
          {panel?.kind === 'heats' && <PreludeHeats heats={panel.data.heats} lineup={panel.data.lineup} openDriver={openDriver} />}
          {panel?.kind === 'results' && <SpecialEventResults result={panel.data} openDriver={openDriver} autoWatch={panel.fresh} />}
        </div>
      )}
    </div>
  );
}

/** The Prelude's four heats and the main event lineup they set. */
export function PreludeHeats({ heats, lineup, openDriver }) {
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(14rem, 1fr))', gap: '0.75rem' }}>
        {(heats || []).map((h) => (
          <div key={h.heat}>
            <div className="section-heading" style={{ fontSize: '1.05rem' }}>HEAT {h.heat} ({h.laps} LAPS)</div>
            <table>
              <tbody>
                {h.results.map((r) => (
                  <tr key={r.driver}><td className="pos-num">{r.position}</td><td><Badge r={r} /></td><td><DriverNameLink name={r.driver} onOpen={openDriver} /></td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
      {(lineup || []).length > 0 && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>MAIN EVENT LINEUP</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th></tr></thead>
              <tbody>
                {lineup.map((r) => (
                  <tr key={r.driver}><td className="pos-num">{r.position}</td><td><Badge r={r} /></td><td><DriverNameLink name={r.driver} onOpen={openDriver} /></td></tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </>
      )}
    </div>
  );
}
