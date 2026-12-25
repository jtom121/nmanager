import React, { useMemo, useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox, EmptyState } from './Common';
import { Overlay } from './TradingCards';
import { ART, BASE, NO_BASE, RIM, dressTrophies } from './trophyArt';

export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
const place = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'}`;

function Trophy({ race, locked }) {
  const { shape, tint } = race.look;
  const base = NO_BASE.includes(shape) ? '' : BASE;
  return (
    <svg className={`trophy${locked ? ' locked' : ''}${tint !== null ? ' tinted' : ''}`} style={tint !== null ? { '--tint': `${tint}deg` } : undefined} viewBox="-6 -4 132 156" aria-hidden="true">
      <g className="rim" dangerouslySetInnerHTML={{ __html: RIM[shape] + base }} />
      <g className="art" dangerouslySetInnerHTML={{ __html: ART[shape] + base }} />
    </svg>
  );
}

// Everything in a case, each with its look (see dressTrophies).
const fetchCase = (holder) => api.trophies(holder).then((data) => {
  dressTrophies([data.champion, ...data.exhibitions, ...data.races]);
  return data;
});

function years(list) {
  return list.length > 3 ? `Last won in ${list[list.length - 1]}` : list.join(' · ');
}

function Shelf({ races, top, title, onOpen }) {
  if (!races.length) return null;
  return (
    <div className={`trophy-shelf${top ? ' top' : ''}${title ? ' title' : ''}`}>
      {races.map((r) => {
        const n = r.years.length;
        return (
          <button key={r.id} type="button" className={`trophy-spot${n ? '' : ' not'}`} onClick={() => onOpen(r)}
            aria-label={`${r.race}, ${n ? `won ${plural(n, 'time')}` : 'not won yet'}`}>
            <span className="trophy-stand">
              <Trophy race={r} locked={!n} />
              {n > 1 && <span className="trophy-count">{n}×</span>}
            </span>
            <span className="trophy-name">{r.race}</span>
            {n > 0 && <span className="trophy-years">{years(r.years)}</span>}
          </button>
        );
      })}
    </div>
  );
}

function howHeWon(w, byDriver, id) {
  if (id === 'champion') return `${byDriver ? '' : `${w.driver}, `}${plural(w.wins || 0, 'win')} that season${w.real ? ', before your league began' : ''}`;
  if (id.startsWith('exhibition')) return [byDriver ? null : w.driver, w.note].filter(Boolean).join(', ') || 'Won';
  if (w.real) return 'In real life, before your league began';
  const parts = [w.start === 1 ? 'from the pole' : w.start ? `started ${place(w.start)}` : null, w.laps_led ? `led ${plural(w.laps_led, 'lap')}` : null].filter(Boolean).join(', ');
  if (byDriver) return parts ? parts[0].toUpperCase() + parts.slice(1) : 'Won';
  return `${w.driver}${parts ? `, ${parts}` : ''}`;
}

function TrophyModal({ race, holder, onClose }) {
  const { data, error, loading, refetch } = useApiData(() => api.trophy(race.id, holder), [race.id, holder?.name]);
  const won = race.years.length > 0;
  const byDriver = holder?.kind === 'driver';
  return (
    <Overlay onClose={onClose} label={race.race}>
      <div className="trophy-detail">
        <Trophy race={race} locked={!won} />
        <div className={won ? 'won' : ''}>
          <h2>{race.race}</h2>
          <p className="muted" style={{ margin: 0 }}>{won ? `Won ${plural(race.years.length, 'time')}` : 'Not won yet'}{!race.current && (race.id.startsWith('exhibition') ? '. Turned off in this league' : '. Not on the schedule anymore')}</p>
          {loading && <Loading />}
          {error && <ErrorBox error={error} onRetry={refetch} />}
          {data && (
            <dl className="trophy-wins">
              {data.wins.map((w, i) => <div key={i}><dt>{w.year}</dt><dd>{howHeWon(w, byDriver, race.id)}</dd></div>)}
              {!won && holder && <div><dt>Best</dt><dd>{data.best ? `${place(data.best.place)}${race.id === 'champion' ? ' in points' : ''} in ${data.best.year}${byDriver ? '' : `, ${data.best.driver}`}` : 'Never raced it'}</dd></div>}
              {data.next && <div><dt>Next</dt><dd>Week {data.next.week}, {data.next.year}</dd></div>}
            </dl>
          )}
        </div>
      </div>
    </Overlay>
  );
}

export function Search({ onPick }) {
  const [text, setText] = useState('');
  const [on, setOn] = useState(0);
  const [everyone, setEveryone] = useState(null);
  const [error, setError] = useState(null);
  const load = () => { if (!everyone) api.trophyHolders().then(setEveryone).catch(setError); };
  const q = text.trim().toLowerCase();
  const found = useMemo(() => {
    if (!q || !everyone) return [];
    const hits = everyone.filter((h) => h.name.toLowerCase().includes(q));
    const rank = (h) => (h.name.toLowerCase().startsWith(q) ? 0 : h.name.toLowerCase().includes(` ${q}`) ? 1 : 2);
    return hits.map((h, i) => [rank(h), i, h]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 30).map((x) => x[2]);
  }, [q, everyone]);
  const pick = (h) => { setText(''); onPick(h); };
  const onKey = (e) => {
    if (e.key === 'Escape') setText('');
    else if (e.key === 'Enter' && found[on]) pick(found[on]);
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setOn(Math.max(0, Math.min(found.length - 1, on + (e.key === 'ArrowDown' ? 1 : -1)))); }
  };
  return (
    <div className="trophy-find">
      <input type="text" value={text} placeholder="Search for a driver or team" aria-label="Search for a driver or team"
        onFocus={load} onChange={(e) => { setText(e.target.value); setOn(0); load(); }} onKeyDown={onKey} />
      <ErrorBox error={error} />
      {q && (
        <div className="trophy-found">
          {!everyone && !error && <p className="muted">Looking...</p>}
          {everyone && !found.length && <p className="muted">No driver or team by that name.</p>}
          {found.map((h, i) => (
            <button key={`${h.kind}-${h.name}`} type="button" className={i === on ? 'on' : ''} onClick={() => pick(h)}><strong>{h.name}</strong><span className="muted">{h.note}</span></button>
          ))}
        </div>
      )}
    </div>
  );
}

/** The Trophies page: the player's team, or anyone picked in the search. */
export function TrophiesPage() {
  const [who, setWho] = useState(null);
  const [open, setOpen] = useState(null);
  const { data, error, loading, refetch } = useApiData(() => fetchCase(who), [who?.kind, who?.name]);
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return <Loading />;
  const { holder, races } = data;
  const now = races.filter((r) => r.current);
  const past = races.filter((r) => !r.current);
  return (
    <div className="box" aria-busy={loading}>
      <Search onPick={(h) => setWho({ kind: h.kind, name: h.name })} />
      <div className="trophy-head">
        <div className="box-title">{holder ? holder.name.toUpperCase() : 'TROPHIES'}</div>
        {holder && <span className="muted"><b>{data.won}</b> of {data.total} races won</span>}
      </div>
      {!holder && <p className="muted" style={{ marginTop: 0 }}>You don't have a team, so there's nothing here yet. Search for a driver or team to see theirs.</p>}
      {who && !holder?.mine && <button type="button" className="tcase-link" onClick={() => setWho(null)}>Back to {data.has_team ? 'your team' : 'the start'}</button>}
      <div className="trophy-case">
        <Shelf top title races={[data.champion]} onOpen={setOpen} />
        <Shelf top races={now.filter((r) => r.crown)} onOpen={setOpen} />
        <Shelf races={now.filter((r) => !r.crown)} onOpen={setOpen} />
      </div>
      {data.exhibitions.length > 0 && (
        <>
          <div className="section-heading" style={{ marginTop: '2rem' }}>EXHIBITION RACES</div>
          <div className="trophy-case"><Shelf races={data.exhibitions} onOpen={setOpen} /></div>
        </>
      )}
      {past.length > 0 && (
        <>
          <div className="section-heading" style={{ marginTop: '2rem' }}>NOT ON THE SCHEDULE ANYMORE</div>
          <div className="trophy-case"><Shelf races={past} onOpen={setOpen} /></div>
        </>
      )}
      {open && <TrophyModal race={open} holder={holder} onClose={() => setOpen(null)} />}
    </div>
  );
}

/** Just the trophies a driver or team has won, for their own page. */
export function WonTrophies({ driver, team }) {
  const holder = driver ? { kind: 'driver', name: driver } : { kind: 'team', name: team };
  const { data, error, loading, refetch } = useApiData(() => fetchCase(holder), [driver, team]);
  const [open, setOpen] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const won = [data.champion, ...data.races, ...data.exhibitions].filter((r) => r.years.length);
  return (
    <div className="trophy-won">
      <div className="section-heading">TROPHIES</div>
      {won.length ? <Shelf races={won} onOpen={setOpen} /> : <EmptyState>No trophies yet.</EmptyState>}
      {open && <TrophyModal race={open} holder={holder} onClose={() => setOpen(null)} />}
    </div>
  );
}
