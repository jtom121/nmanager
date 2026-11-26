import React, { useState, useEffect } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import { RaceEventsModal } from '../components/RaceResultSummary';
import NumberBadge from '../components/NumberBadge';
import { getSettings } from '../settings';

// entry is either {driver, number} or a plain string (legacy)
function entryName(e) { return typeof e === 'object' ? e.driver : e; }
function entryNum(e)  { return typeof e === 'object' ? e.number : null; }
function entryLabel(e) {
  const num = entryNum(e);
  const name = entryName(e);
  return num ? `#${num} ${name}` : name;
}

// Laid out like Speedweeks: the weekend's steps as buttons in three groups,
// with whatever step was picked shown below. "view" steps only show a
// panel; "run" steps run that part of the weekend (once -- clicking again
// just shows its results).
const GROUPS = [
  { title: 'THE OPEN', steps: ['open_field', 'open'] },
  { title: 'FAN VOTE', steps: ['fan_vote'] },
  { title: 'ALL-STAR RACE', steps: ['allstar_field', 'allstar'] },
];
const STEP_LABELS = {
  open_field: { label: 'VIEW OPEN FIELD' },
  open: { run: 'RUN THE OPEN', done: 'OPEN RESULTS' },
  fan_vote: { run: 'FAN VOTE', done: 'FAN VOTE RESULT' },
  allstar_field: { label: 'VIEW ALL-STAR FIELD' },
  allstar: { run: 'RUN ALL-STAR RACE', done: 'ALL-STAR RESULTS' },
};
const STEP_ORDER = ['open_field', 'fan_vote', 'allstar_field', 'complete'];

function FieldTable({ title, entries, openDriver, openTeam, note }) {
  return (
    <div className="box">
      <div className="box-title">{title}</div>
      <p className="muted" style={{ marginTop: 0 }}>{(entries || []).length} cars entered{note ? ` · ${note}` : ''}</p>
      <div className="table-scroll">
        <table>
          <thead><tr><th>#</th><th>Driver</th><th>Team</th></tr></thead>
          <tbody>
            {(entries || []).map((e) => (
              <tr key={entryName(e)}>
                <td><NumberBadge number={entryNum(e)} colors={e.number_colors} driverName={entryName(e)} alt={e.number_colors_alt} size="sm" /></td>
                <td><DriverNameLink name={entryName(e)} onOpen={openDriver} /></td>
                <td>{e.team ? <TeamNameLink name={e.team} onOpen={openTeam} /> : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ResultsBox({ title, subtitle, results, events, laps, openDriver, openTeam, onEvents, tags = {} }) {
  if (!results || results.length === 0) return null;
  const hasStatus = results.some((r) => r.status);
  return (
    <div className="box">
      <div className="box-title">{title}</div>
      {subtitle && <p className="muted" style={{ marginTop: 0 }}>{subtitle}</p>}
      {(events || []).length > 0 && (
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          <button className="cta secondary" onClick={onEvents}>RACE EVENTS</button>
        </div>
      )}
      <div className="table-scroll">
        <table>
          <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th>{hasStatus && <th>Status</th>}<th></th></tr></thead>
          <tbody>
            {results.map((r) => (
              <tr key={`${r.position}-${r.driver}`} className={r.position === 1 ? 'lead-row' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.team ? <TeamNameLink name={r.team} onOpen={openTeam} /> : '—'}</td>
                {hasStatus && <td className="muted">{r.status || '—'}</td>}
                <td>{tags[r.driver] && <span className={`tag${tags[r.driver] === 'TRANSFERRED' ? ' win' : ''}`}>{tags[r.driver]}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function AllStarPage({ onDone }) {
  const { data, error, loading, refetch } = useApiData(() => api.allstarStatus(), []);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [fanVote, setFanVote] = useState('');
  const [active, setActive] = useState(null);
  const [notice, setNotice] = useState(null);
  const [events, setEvents] = useState(null); // {title, events, rows, laps}
  const { openDriver, openTeam, Modals } = useNameCardModals();

  // Open on the step the weekend is at.
  useEffect(() => {
    if (!data || active) return;
    if (data.completed || data.step === 'complete') setActive('allstar');
    else if (data.step === 'fan_vote') setActive('fan_vote');
    else if (data.step === 'allstar_field') setActive('allstar_field');
    else setActive('open_field');
  }, [data, active]);

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;

  const { available, completed, year, open_track, allstar_track, open_field, allstar_field,
    open_results, open_transferees, fan_vote_candidates, fan_vote_winner, allstar_results } = data;

  if (!available && !completed) {
    return (
      <div className="box">
        <div className="box-title">ALL-STAR RACE</div>
        <p className="muted">The All-Star weekend becomes available the week of {data.before_race_name ? `Race ${data.before_race_number}, the ${data.before_race_name}` : 'its race'} (before that race).</p>
      </div>
    );
  }

  const stepAt = completed ? 'complete' : (data.step || 'open_field');
  const reached = (step) => STEP_ORDER.indexOf(stepAt) >= STEP_ORDER.indexOf(step);
  const ran = { open: reached('fan_vote'), fan_vote: reached('allstar_field'), allstar: reached('complete') };
  const fanVoteName = fan_vote_winner ? entryName(fan_vote_winner) : null;
  const tags = {};
  (open_transferees || []).forEach((t) => { tags[entryName(t)] = 'TRANSFERRED'; });
  if (fanVoteName) tags[fanVoteName] = 'FAN VOTE';

  const watch = (title, result) => {
    // Watch Races: a race you just ran plays its events straight away.
    if (getSettings().watchRaces && (result.events || []).length) setEvents({ title, ...result });
  };

  const act = async (fn, next, after) => {
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await fn();
      const fresh = await api.allstarStatus();
      refetch();
      setActive(next);
      if (after) after(fresh);
    } catch (err) { setActionError(err); }
    finally { setBusy(false); }
  };

  const runStep = (key) => {
    setNotice(null);
    if (key === 'open' && !ran.open) {
      act(() => api.allstarRunOpen(), 'open', (fresh) => fresh && watch(`${year} ${(fresh.open_track || 'The Open').toUpperCase()}`,
        { events: fresh.open_events, rows: fresh.open_results, laps: fresh.open_laps, trackType: fresh.open_track_type }));
      return;
    }
    if (key === 'fan_vote' && !ran.open) {
      setNotice('Run The Open first -- the fan vote picks from the drivers who didn’t transfer from it.');
      setActive('open_field');
      return;
    }
    if (key === 'allstar' && !ran.allstar) {
      if (!ran.fan_vote) {
        setNotice(ran.open ? 'Cast the fan vote first -- it decides the last spot in the All-Star field.'
          : 'Run The Open and cast the fan vote first -- they decide the last spots in the All-Star field.');
        setActive(ran.open ? 'fan_vote' : 'open_field');
        return;
      }
      act(() => api.allstarRunRace(), 'allstar', (fresh) => fresh && watch(`${year} ${(fresh.allstar_track || 'All-Star Race').toUpperCase()}`,
        { events: fresh.allstar_events, rows: fresh.allstar_results, laps: fresh.allstar_laps, trackType: fresh.allstar_track_type }));
      return;
    }
    setActive(key);
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">{year} ALL-STAR WEEKEND</div>
        <div className="stat-strip">
          <div><span className="label">THE OPEN</span><span className="value">{open_track}</span></div>
          <div><span className="label">OPEN LAPS</span><span className="value">{data.open_laps ?? '—'}</span></div>
          <div><span className="label">ALL-STAR</span><span className="value">{allstar_track}</span></div>
          <div><span className="label">ALL-STAR LAPS</span><span className="value">{data.allstar_laps ?? '—'}</span></div>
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
                  const s = STEP_LABELS[key];
                  const isRun = !!s.run;
                  const label = isRun ? (ran[key] ? s.done : s.run) : s.label;
                  return (
                    <button key={key} className={isRun ? 'cta' : 'cta secondary'} onClick={() => runStep(key)}>{label}</button>
                  );
                })}
              </div>
            </div>
          ))
        )}
        {notice && <p className="muted" style={{ marginBottom: 0 }}>{notice}</p>}
        {completed && onDone && (
          <div className="cta-row">
            <button className="cta" onClick={onDone}>NEXT RACE WEEKEND</button>
          </div>
        )}
      </div>

      {active === 'open_field' && (
        <FieldTable title="THE OPEN — ENTRY LIST" entries={open_field} openDriver={openDriver} openTeam={openTeam}
          note="the top two transfer to the All-Star Race" />
      )}

      {active === 'open' && (
        <ResultsBox title="THE OPEN — RESULTS" subtitle={open_track} results={open_results} events={data.open_events}
          laps={data.open_laps} openDriver={openDriver} openTeam={openTeam} tags={tags}
          onEvents={() => setEvents({ title: `${year} ${(open_track || 'The Open').toUpperCase()}`, events: data.open_events, rows: open_results, laps: data.open_laps, trackType: data.open_track_type })} />
      )}

      {active === 'fan_vote' && ran.open && (
        <div className="box">
          <div className="box-title">FAN VOTE</div>
          {ran.fan_vote ? (
            <p style={{ marginTop: 0 }}>
              The fans voted <strong>{entryLabel(fan_vote_winner)}</strong> into the All-Star Race.
            </p>
          ) : (
            <>
              <p className="muted" style={{ marginTop: 0 }}>One more driver from The Open joins the All-Star Race via fan vote. Select your pick:</p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
                {(fan_vote_candidates || []).map((e) => (
                  <button key={entryName(e)} className={`cta${fanVote === entryName(e) ? '' : ' secondary'}`} onClick={() => setFanVote(entryName(e))}>
                    {entryLabel(e)}
                  </button>
                ))}
              </div>
              <div className="cta-row">
                <button className="cta" disabled={!fanVote || busy} onClick={() => act(() => api.allstarFanVote(fanVote), 'allstar_field')}>
                  {busy ? 'VOTING...' : 'CAST FAN VOTE'}
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {active === 'allstar_field' && (
        <FieldTable title="ALL-STAR RACE — ENTRY LIST" entries={allstar_field} openDriver={openDriver} openTeam={openTeam}
          note={ran.fan_vote ? `fan vote: ${entryLabel(fan_vote_winner)}` : 'plus two transfers from The Open and the fan vote winner'} />
      )}

      {active === 'allstar' && ran.allstar && (
        <>
          <ResultsBox title="ALL-STAR RACE — RESULTS" subtitle={allstar_track} results={allstar_results} events={data.allstar_events}
            laps={data.allstar_laps} openDriver={openDriver} openTeam={openTeam} tags={tags}
            onEvents={() => setEvents({ title: `${year} ${(allstar_track || 'All-Star Race').toUpperCase()}`, events: data.allstar_events, rows: allstar_results, laps: data.allstar_laps, trackType: data.allstar_track_type })} />
          {allstar_results && allstar_results[0] && (
            <p style={{ marginTop: '-0.25rem', color: 'var(--gold)', fontFamily: 'var(--font-pixel)', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
              <NumberBadge number={allstar_results[0].number} colors={allstar_results[0].number_colors} driverName={allstar_results[0].driver} /> {allstar_results[0].driver} wins the {year} All-Star Race!
            </p>
          )}
        </>
      )}

      {events && (
        <RaceEventsModal title={events.title} trackType={events.trackType} events={events.events} rows={events.rows} scheduledLaps={events.laps} onClose={() => setEvents(null)} />
      )}
      <Modals />
    </div>
  );
}
