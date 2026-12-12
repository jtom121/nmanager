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

const RUN_LABEL = { rally: 'RUN THE RALLY', prelude: 'RUN THE PRELUDE', six_hours: 'RUN THE 6 HOURS' };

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
    const timer = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 700 : 650);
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
  if (finished) line = `Rally complete -- ${best ? `${best.driver} wins in ${fmt(best.time)}` : 'no finishers'}.`;
  else if (latest) {
    line = latest.time == null
      ? `${shown} of ${runs.length}: #${latest.number} ${latest.driver} -- out (${latest.dnf})`
      : `${shown} of ${runs.length}: #${latest.number} ${latest.driver} -- ${fmt(latest.time)}, P${timed.indexOf(latest) + 1}`;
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
            <table>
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
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

/** An event's full results: tables for its main event plus its extras. */
export function SpecialEventResults({ result, openDriver, autoWatch = false }) {
  const [showEvents, setShowEvents] = useState(false);
  const [watching, setWatching] = useState(autoWatch && result?.key === 'rally');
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
        {key === 'rally' && `Time trial: one car at a time. Winning time ${result.winning_time}.`}
      </p>
      <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
        {key === 'rally'
          ? <button className="cta secondary" onClick={() => setWatching(true)}>WATCH THE RALLY</button>
          : (result.race_events || []).length > 0 && <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>}
      </div>
      {showEvents && (
        <RaceEventsModal title={title} events={result.race_events} rows={result.results}
          scheduledLaps={result.laps} trackType={result.track_type} onClose={() => setShowEvents(false)} />
      )}
      {key === 'prelude' && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>TEAM STANDINGS</div>
          <div className="table-scroll" style={{ marginBottom: '1rem' }}>
            <table>
              <thead><tr><th>Pos</th><th>Team</th><th>Charity</th><th>Avg. Finish</th><th>Donation</th></tr></thead>
              <tbody>
                {(result.teams || []).map((t) => (
                  <tr key={t.team} className={t.position === 1 ? 'lead-row' : ''}>
                    <td className="pos-num">{t.position}</td>
                    <td><span style={{ display: 'inline-block', width: '0.7em', height: '0.7em', background: t.color, borderRadius: 2, marginRight: '0.4em' }} />{t.team}</td>
                    <td>{t.charity}</td>
                    <td>{t.average_finish}</td>
                    <td>${(t.donation || 0).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {key === 'six_hours' && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>CLASS WINNERS</div>
          <div className="table-scroll" style={{ marginBottom: '1rem' }}>
            <table>
              <thead><tr><th>Class</th><th>Car</th><th>Winner</th></tr></thead>
              <tbody>
                {(result.classes || []).map((c) => {
                  const r = (result.results || []).find((x) => x.driver === c.winner) || { driver: c.winner };
                  return (
                    <tr key={c.key}>
                      <td>{c.class}</td>
                      <td className="muted">{c.car_rating} rating · {c.entries} cars</td>
                      <td><Badge r={r} /> <DriverNameLink name={c.winner} onOpen={openDriver} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>{key === 'prelude' ? 'MAIN EVENT' : 'RESULTS'}</div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Pos</th><th>#</th><th>Driver</th>
              {key === 'six_hours' && <><th>Class</th><th>In Class</th></>}
              {key === 'prelude' && <th>Team</th>}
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
                {key === 'prelude' && <td>{r.charity_team}</td>}
                {key === 'rally'
                  ? <td className={r.position === 1 ? '' : 'muted'}>{r.status === 'DNF' ? `DNF (${r.dnf})` : r.position === 1 ? r.time_text : fmtGap(r.gap)}</td>
                  : <td className={r.status && r.status !== 'Running' ? 'muted' : ''}>{r.status || 'Running'}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {key === 'prelude' && (result.heats || []).length > 0 && (
        <div style={{ marginTop: '1rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(14rem, 1fr))', gap: '0.75rem' }}>
          {result.heats.map((h) => (
            <div key={h.heat}>
              <div className="section-heading" style={{ fontSize: '1.05rem' }}>HEAT {h.heat}</div>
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
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const act = async (kind) => {
    setBusy(true); setError(null); setOpen(true);
    try {
      if (kind === 'field') setPanel({ kind, data: await api.specialEventField(card.key) });
      else if (kind === 'run') { const res = await api.runSpecialEvent(card.key); setPanel({ kind: 'results', data: res, fresh: true }); onChanged && onChanged(); }
      else setPanel({ kind: 'results', data: await api.specialEventResults(card.key, card.year) });
    } catch (err) { setError(err); } finally { setBusy(false); }
  };
  return (
    <div className={`rw-card${open ? ' open' : ''}`}>
      <div className="rw-card-head">
        <div className="rw-card-text">
          <h2 className="rw-card-title">{card.name.toUpperCase()} - {String(card.place).toUpperCase()}</h2>
          {card.done && card.winner ? (
            <div className="rw-card-sub rw-winner">
              Winner: <Badge r={card.winner} /> <DriverNameLink name={card.winner.driver} onOpen={openDriver} />
            </div>
          ) : (card.subs || []).map((s) => <div key={s} className="rw-card-sub">{s}</div>)}
          <div className="rw-card-sub muted">Non-points exhibition</div>
        </div>
        <div className="rw-card-actions">
          <button className="cta secondary" disabled={busy || !!pageBusy} onClick={() => act('field')}>ENTRY LIST</button>
          <button className={card.done ? 'cta secondary' : 'cta'} disabled={busy || !!pageBusy} onClick={() => act(card.done ? 'results' : 'run')}>
            {busy ? 'RUNNING...' : card.done ? 'RESULTS' : RUN_LABEL[card.key]}
          </button>
        </div>
        <button type="button" className={`series-card-chevron${open ? ' open' : ''}`} aria-expanded={open}
          aria-label={`${open ? 'Hide' : 'Show'} ${card.name}`}
          onClick={() => { if (!open && !panel) act(card.done ? 'results' : 'field'); else setOpen(!open); }}>
          <svg viewBox="0 0 24 14" aria-hidden="true"><path d="M2 2l10 10L22 2" /></svg>
        </button>
      </div>
      {open && (
        <div className="rw-card-panel">
          <ErrorBox error={error} />
          {panel?.kind === 'field' && (
            <div className="table-scroll">
              <p className="muted">{panel.data.entries.length} drivers</p>
              <table>
                <thead><tr><th>#</th><th>Driver</th>{card.key === 'six_hours' && <><th>Class</th><th>From</th></>}{card.key === 'prelude' && card.done && <th>Team</th>}</tr></thead>
                <tbody>
                  {panel.data.entries.map((r) => (
                    <tr key={r.driver}>
                      <td><Badge r={r} /></td>
                      <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                      {card.key === 'six_hours' && <><td>{r.class}</td><td className="muted">{r.series}</td></>}
                      {card.key === 'prelude' && card.done && <td>{r.charity_team}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {panel?.kind === 'results' && <SpecialEventResults result={panel.data} openDriver={openDriver} autoWatch={panel.fresh} />}
        </div>
      )}
    </div>
  );
}
