import React, { useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import SortTable from './SortTable';
import StarRating from './StarRating';
import CupYearlyStats from './CupYearlyStats';
import DriverCardModal from './DriverCardModal';
import { ExpandStatsButton } from './ExtraStats';

// Crew chiefs: the Teams / Drivers tab, and one's own pop-up from wherever his
// name is (backend/app/simulation/crew_chiefs.py).

const plural = (n, word) => `${Number(n || 0).toLocaleString('en-US')} ${word}${n === 1 ? '' : 's'}`;
// The best in the garage are in the low 90s: that's five stars for a crew chief.
export const ChiefStars = ({ value }) => <StarRating value={Math.min(99, value + 5)} />;
const STATUS = { 'Hot Seat': 'feud', 'Contract Ending': 'rivalry', Rookie: 'pace-on-pace' };

const Link = ({ name, onOpen }) => (onOpen ? <button type="button" className="driver-name-link" onClick={() => onOpen(name)}>{name}</button> : name);

/** Everything about one crew chief: his pop-up, and the Crew Chief tab of a
 * retired driver who became one (inDriver: his name is already up top). */
export function CrewChiefProfile({ id, inDriver = false, onOpenDriver, onOpenTeam }) {
  const { data: c, error, loading } = useApiData(() => api.crewChief(id), [id]);
  const [more, setMore] = useState(false);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!c) return null;
  const summary = [inDriver ? null : 'Crew Chief', c.team || (c.retired ? `Retired ${c.retired}` : 'Free Agent'), c.age && `Age ${c.age}`].filter(Boolean).join(' \u00b7 ');
  const drove = c.college_seasons ? plural(c.college_seasons, 'College Series season') : c.driver_starts > 0 && plural(c.driver_starts, 'Cup start');
  const rows = [
    ['Team', c.team && <Link name={c.team} onOpen={onOpenTeam} />],
    ['Manufacturer', c.manufacturer],
    ['Driver', c.driver && <>{c.team && c.number != null && `${c.number} - `}<Link name={c.driver} onOpen={onOpenDriver} /></>],
    ['Contract', c.signed_through && `Through ${c.signed_through}`],
    ['Retired', c.retired],
    ['Hall of Fame', c.hall_of_fame && !inDriver && `Class of ${c.hall_of_fame}`],
    ['Born', c.born && `${c.born} (Age ${c.age})`],
    ['Home', c.home],
    ['College', c.college],
    ['As a Driver', drove && (inDriver ? drove : <Link name={drove} onOpen={onOpenDriver && (() => onOpenDriver(c.name))} />)],
  ].filter(([, v]) => v);
  const ratings = [['Overall', c.overall], ['Setup', c.setup], ['Strategy', c.strategy], ['Leadership', c.leadership]];
  return (
    <div className="driver-profile">
      {!inDriver && (
        <div className="driver-profile-header">
          {c.team && c.driver && <NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="xl" />}
          <h2 className={c.retired ? 'driver-profile-name inactive' : 'driver-profile-name'}>{c.name}</h2>
        </div>
      )}
      <div className="driver-summary-line">{summary}</div>
      <div className="driver-tiles-label">CREW CHIEF CAREER</div>
      <div className="driver-tiles chief-tiles">
        {[['CUP WINS', c.wins], ['TITLES', c.titles]].map(([l, v]) => <div key={l} className="driver-tile"><b>{v || 0}</b><i>{l}</i></div>)}
      </div>
      <div className="driver-profile-grid">
        <div className="driver-profile-col">
          <div className="driver-profile-heading">BIOGRAPHY</div>
          {rows.map(([label, value]) => <div key={label} className="driver-profile-row"><strong>{label}</strong>: {value}</div>)}
        </div>
        <div className="driver-profile-col ratings">
          <div className="driver-profile-heading">RATINGS</div>
          {ratings.map(([label, value]) => <div key={label} className="driver-profile-row"><strong>{label}</strong>: <ChiefStars value={value} /></div>)}
          {c.chemistry != null && <div className="driver-profile-row"><strong>Chemistry</strong>: <StarRating value={c.chemistry} /></div>}
        </div>
      </div>
      {c.yearly_stats.length > 0 && <ExpandStatsButton extra={{ open: more, toggle: () => setMore(!more) }} />}
      <CupYearlyStats driver={{ career_totals: c.totals, yearly_stats: c.yearly_stats, stages_enabled: c.stages_enabled }} title={`CREW CHIEF STATS SINCE ${c.since}`}
        extra={{ on: more }} onOpenTeam={onOpenTeam} driverCell={(name) => <Link name={name} onOpen={onOpenDriver} />} />
      {c.yearly_stats.length === 0 && <p className="muted">No races as a Cup crew chief yet.</p>}
    </div>
  );
}

export function CrewChiefModal({ id, onClose, onOpenDriver, onOpenTeam }) {
  const then = (open) => open && ((name) => { onClose(); open(name); });
  // On top of whatever pop-up his name was in.
  return createPortal(
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label="Crew chief" onClick={(e) => { e.stopPropagation(); if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card driver-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <CrewChiefProfile id={id} onOpenDriver={then(onOpenDriver)} onOpenTeam={then(onOpenTeam)} />
        <div className="cta-row"><button className="cta secondary" onClick={onClose}>CLOSE</button></div>
      </div>
    </div>, document.body);
}

/** His name, which opens his pop-up (his driver page's Crew Chief tab, if he
 * used to race). */
export default function CrewChiefLink({ chief, onOpenDriver, onOpenTeam }) {
  const [open, setOpen] = useState(false);
  if (!chief) return null;
  if (!chief.id || chief.id === 'interim') return chief.name;
  const then = (to) => to && ((name) => { setOpen(false); to(name); });
  return (
    <>
      <button type="button" className="driver-name-link" onClick={() => setOpen(true)}>{chief.name}</button>
      {open && chief.former_driver && createPortal(
        <div onClick={(e) => e.stopPropagation()}>
          <DriverCardModal driverName={chief.name} initialTab="chief" onClose={() => setOpen(false)} onOpenDriver={then(onOpenDriver)} onOpenTeam={then(onOpenTeam)} />
        </div>, document.body)}
      {open && !chief.former_driver && <CrewChiefModal id={chief.id} onClose={() => setOpen(false)} onOpenDriver={onOpenDriver} onOpenTeam={onOpenTeam} />}
    </>
  );
}

export function CrewChiefsTab({ openDriver, openTeam }) {
  const { data, error, loading } = useApiData(() => api.crewChiefs(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div>
      <div className="box">
        <div className="box-title">CREW CHIEFS</div>
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>#</th><th>Crew Chief</th><th>Rating</th><th>Driver</th><th>Team</th><th>Wins</th><th>Titles</th><th>Status</th></tr></thead>
            <tbody>
              {data.working.map((c) => (
                <tr key={c.id}>
                  <td><NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /></td>
                  <td><CrewChiefLink chief={c} onOpenDriver={openDriver} onOpenTeam={openTeam} /></td>
                  <td><ChiefStars value={c.overall} /></td>
                  <td>{c.driver ? <button type="button" className="driver-name-link" onClick={() => openDriver(c.driver)}>{c.driver}</button> : '—'}</td>
                  <td><button type="button" className="driver-name-link" onClick={() => openTeam(c.team)}>{c.team}</button></td>
                  <td>{c.wins}</td>
                  <td>{c.titles}</td>
                  <td>{c.status ? <span className={`level-tag ${STATUS[c.status]}`}>{c.status.toUpperCase()}</span> : ''}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      </div>
      {data.free.length > 0 && (
        <div className="box">
          <div className="box-title">FREE AGENTS</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Crew Chief</th><th>Rating</th><th>Age</th><th>Wins</th><th>Titles</th></tr></thead>
              <tbody>
                {data.free.map((c) => (
                  <tr key={c.id}><td><CrewChiefLink chief={c} onOpenDriver={openDriver} onOpenTeam={openTeam} /></td><td><ChiefStars value={c.overall} /></td><td>{c.age || '—'}</td><td>{c.wins}</td><td>{c.titles}</td></tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}
      {data.moves.length > 0 && (
        <div className="box">
          <div className="box-title">RECENT MOVES</div>
          <ul className="list-clean">{data.moves.map((m, i) => <li key={i}><strong className="pos-num">{m.year}</strong> {m.text}</li>)}</ul>
        </div>
      )}
      <div className="box">
        <div className="box-title">MOST CUP WINS</div>
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>Rank</th><th>Crew Chief</th><th>Wins</th><th>Titles</th><th>Now</th></tr></thead>
            <tbody>
              {data.leaders.map((c, i) => (
                <tr key={c.id}><td className="pos-num">{i + 1}</td><td><CrewChiefLink chief={c} onOpenDriver={openDriver} onOpenTeam={openTeam} /></td><td>{c.wins}</td><td>{c.titles}</td><td className="muted">{c.note}</td></tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      </div>
    </div>
  );
}
