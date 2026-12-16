import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import { RaceEventsModal } from '../components/RaceResultSummary';
import { WeekendInfoBoard, MultiEventCard } from './RaceWeekendPage';
import { compareCarNumbers } from '../format';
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

function FieldTable({ title, entries, openDriver, openTeam, note }) {
  return (
    <div className="box">
      <div className="box-title">{title}</div>
      <p className="muted" style={{ marginTop: 0 }}>{(entries || []).length} cars entered{note ? ` · ${note}` : ''}</p>
      <div className="table-scroll">
        <table>
          <thead><tr><th>#</th><th>Driver</th><th>Team</th></tr></thead>
          <tbody>
            {[...(entries || [])].sort((a, b) => compareCarNumbers(entryNum(a), entryNum(b))).map((e) => (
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

const STEP_ORDER = ['open_field', 'fan_vote', 'allstar_field', 'complete'];

// The All-Star weekend (NMBeta 0.0.8.5), laid out like Race Weekend: its
// track, forecast and All-Star history up top, then the Cup Series card --
// the only series racing -- with a row each for The Open, the fan vote and
// the All-Star Race.
/**
 * The All-Star Race's card on Race Weekend (NMBeta 0.0.12.9): The Open, the
 * fan vote and the All-Star Race, run in that week alongside its races.
 */
export function AllStarCard({ openDriver, openTeam, onChanged, pageBusy, startOpen = false }) {
  const { data, error, loading, refetch: refetchOwn } = useApiData(() => api.allstarOverview(), []);
  const refetch = () => { refetchOwn(); if (onChanged) onChanged(); };
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [fanVote, setFanVote] = useState('');
  const [active, setActive] = useState(null);
  const [open, setOpen] = useState(startOpen);
  const [notice, setNotice] = useState(null);
  const [events, setEvents] = useState(null); // {title, events, rows, laps}

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetchOwn} />;
  if (!data) return null;

  const { available, completed, year, open_track, allstar_track, open_field, allstar_field,
    open_results, open_transferees, fan_vote_candidates, fan_vote_winner, allstar_results } = data;

  if (!available && !completed) {
    return (
      <div className="box">
        <div className="box-title">ALL-STAR RACE</div>
        <p className="muted">The All-Star Race runs the week of {data.before_race_name ? `Race ${data.before_race_number}, the ${data.before_race_name}` : 'its race'}, on that week's Race Weekend.</p>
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

  const act = async (key, fn, next, after) => {
    setBusy(key);
    setActionError(null);
    setNotice(null);
    setOpen(true);
    try {
      const fresh = await fn();
      refetch();
      setActive(next);
      if (after) after(fresh);
    } catch (err) { setActionError(err); }
    finally { setBusy(null); }
  };

  const runStep = (key) => {
    setNotice(null);
    setOpen(true);
    if (key === 'open' && !ran.open) {
      act(key, () => api.allstarRunOpen(), 'open', (fresh) => fresh && watch(`${year} ${(fresh.open_track || 'The Open').toUpperCase()}`,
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
      act(key, () => api.allstarRunRace(), 'allstar', (fresh) => fresh && watch(`${year} ${(fresh.allstar_track || 'All-Star Race').toUpperCase()}`,
        { events: fresh.allstar_events, rows: fresh.allstar_results, laps: fresh.allstar_laps, trackType: fresh.allstar_track_type }));
      return;
    }
    setActive(key);
  };

  const toggle = (value) => {
    setOpen(value);
    if (value && !active) {
      // Opens on the step the weekend is at.
      setActive(ran.allstar ? 'allstar' : ran.fan_vote ? 'allstar_field' : ran.open ? 'fan_vote' : 'open_field');
    }
  };

  const badge = (e, label) => e && (
    <>
      {label}
      <NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} alt={e.number_colors_alt} size="sm" />
      <DriverNameLink name={e.driver} onOpen={openDriver} />
    </>
  );
  const miles = (laps) => (laps && data.track_length ? Math.round(laps * data.track_length) : null);
  const place = (name, prefix) => String(name || data.track || '').replace(prefix, '').trim() || data.track;
  const distance = (track, laps) => `${track} - ${laps ?? '—'} laps${miles(laps) ? `, ${miles(laps)} miles` : ''}`;
  const openTop = (open_results || [])[0];
  const winner = (allstar_results || [])[0];
  const eventRows = [
    { key: 'open', title: 'THE OPEN',
      sub: ran.open && openTop ? badge(openTop, 'Winner:') : distance(place(open_track, /^The Open at /), data.open_laps),
      buttons: [
        { key: 'open_field', label: 'ENTRY LIST' },
        { key: 'open', label: ran.open ? 'RESULTS' : 'RUN RACE', primary: ran.open },
      ] },
    { key: 'fan_vote', title: 'FAN VOTE',
      sub: ran.fan_vote && fan_vote_winner ? badge({ ...fan_vote_winner, number_colors: (allstar_field || []).find((e) => entryName(e) === fanVoteName)?.number_colors }, 'Voted in:') : null,
      buttons: [{ key: 'fan_vote', label: ran.fan_vote ? 'RESULT' : 'FAN VOTE', primary: ran.fan_vote }] },
    { key: 'allstar', title: 'ALL-STAR RACE',
      sub: ran.allstar && winner ? badge(winner, 'Race Winner:') : distance(place(allstar_track, /^All-Star Race at /), data.allstar_laps),
      buttons: [
        { key: 'allstar_field', label: 'ENTRY LIST' },
        { key: 'allstar', label: ran.allstar ? 'RESULTS' : 'RUN RACE', primary: ran.allstar },
      ] },
  ];

  return (
          <MultiEventCard title="ALL-STAR RACE" subs={['Exhibition Event']} events={eventRows}
            open={open} setOpen={toggle} onButton={runStep} busy={busy || pageBusy}>
            {busy && busy !== 'next' && <Loading label="WORKING..." />}
            <ErrorBox error={actionError} />
            {notice && <p className="muted" style={{ marginTop: 0 }}>{notice}</p>}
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
                <button className="cta" disabled={!fanVote || busy} onClick={() => act('fan_vote', () => api.allstarFanVote(fanVote), 'allstar_field')}>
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
          </MultiEventCard>
  );
}

/** The All-Star Race on its own page (from the Schedule): its history board and card. */
export default function AllStarPage() {
  const { data } = useApiData(() => api.allstarOverview(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  return (
    <div>
      <div className="rw-board">
        <div className="rw-header">
          <h1 className="rw-title">ALL-STAR RACE: {String(data?.track || '').toUpperCase()}</h1>
        </div>
        {data && <WeekendInfoBoard data={data} historySeries="cup" setHistorySeries={() => {}} openDriver={openDriver} historyTitle="ALL-STAR HISTORY" />}
        <div className="rw-cards">
          <AllStarCard openDriver={openDriver} openTeam={openTeam} startOpen />
        </div>
      </div>
      <Modals />
    </div>
  );
}
