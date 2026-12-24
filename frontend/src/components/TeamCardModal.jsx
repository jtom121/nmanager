import React, { useState } from 'react';
import { OwnedCards, useTrophyCase } from './TradingCards';
import { WonTrophies } from './Trophies';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import StarRating from './StarRating';
import { TeamEditFields, carNumberConflicts, oneOffProblems } from '../pages/EditorPage';
import { ManufacturerNameLink } from './ManufacturerCardModal';
import SortTable from './SortTable';

/**
 * Inline edit form shown inside TeamCardModal when the person clicks EDIT.
 * Same fields as the Editor page's team row (name, short name, rating,
 * manufacturer, per-seat number/charter/colors) -- fetches the editor's own
 * team record separately since TeamCardModal's own payload (built for
 * display: driver_history, win_log, current_lineup, etc.) doesn't carry
 * the raw editable seat/charter shape TeamEditFields expects.
 */
function TeamEditPanel({ teamName, onSaved, onCancel }) {
  const { data: teams, loading } = useApiData(() => api.editorTeams(), []);
  const [edits, setEdits] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  if (loading) return <Loading />;
  const editorTeam = (teams || []).find((t) => t.name === teamName);
  if (!editorTeam) {
    return <ErrorBox error={{ message: 'This team is not editable (it may be a closed/historical team).' }} onRetry={onCancel} />;
  }

  const save = async () => {
    setBusy(true); setError(null);
    try { await api.editorUpdateTeam(teamName, edits); onSaved(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  return (
    <div>
      <div className="section-heading">EDIT TEAM</div>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
      <TeamEditFields team={editorTeam} edits={edits} setEdits={setEdits} allTeams={teams} />
      <div className="cta-row" style={{ marginTop: '0.625rem' }}>
        <button className="cta secondary" onClick={save} disabled={busy || Object.keys(carNumberConflicts(editorTeam, edits, teams)).length > 0
          || oneOffProblems(editorTeam, edits, teams).any}>SAVE CHANGES</button>
        <button className="cta secondary" onClick={onCancel} disabled={busy}>CANCEL</button>
      </div>
    </div>
  );
}

const fmt = (n) => (typeof n === 'number' ? n.toLocaleString('en-US') : (n ?? 0));

/**
 * Top of a team's page/pop-up: name (white once the team has closed), then
 * About (rating, founded/closed, manufacturer, headquarters) with the
 * owners under it, beside Statistics -- the same layout as a driver's page.
 */
/** The user's cards of a team, unless cards are turned off. */
function TeamCards({ team }) {
  return useTrophyCase().on ? <OwnedCards team={team} /> : null;
}

/** Overview / Trophy Case, under a team's name. */
export function TeamTabs({ tab, setTab }) {
  return (
    <div className="driver-tabs" role="tablist">
      {[['overview', 'Overview'], ['trophies', 'Trophy Case']].map(([key, label]) => (
        <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{label}</button>
      ))}
    </div>
  );
}

export function TeamProfileTop({ team, renderOwner, belowHeader = null, hideDetails = false }) {
  const about = [
    ['Team Rating', team.is_active && team.car_rating != null ? <StarRating value={team.car_rating} /> : null],
    ['Founded', team.founded_year],
    ['Closed', team.is_active ? null : team.closed_year],
    ['Manufacturer', team.is_active && team.manufacturer ? <ManufacturerNameLink name={team.manufacturer} /> : null],
    ['Headquarters', team.headquarters],
  ].filter(([, value]) => value !== null && value !== undefined && value !== '');
  const stats = [
    ['Starts', team.starts], ['Wins', team.wins], ['Top-10', team.top10],
    ['Poles', team.poles], ['Championships', team.championships],
  ];
  return (
    <div className="driver-profile">
      <div className="driver-profile-header">
        <h2 className={team.is_active ? 'driver-profile-name' : 'driver-profile-name inactive'}>{team.name}</h2>
      </div>
      {belowHeader}
      {!hideDetails && <div className="driver-profile-grid">
        <div className="driver-profile-col">
          <div className="driver-profile-heading">ABOUT</div>
          {about.map(([label, value]) => (
            <div key={label} className="driver-profile-row"><strong>{label}</strong>: {value}</div>
          ))}
          {team.owners && team.owners.length > 0 && (
            <>
              <div className="driver-profile-heading" style={{ marginTop: '0.75rem' }}>OWNERS</div>
              {team.owners.map((o) => (
                <div key={o.name} className="driver-profile-row">
                  {renderOwner(o)}
                  {o.since ? <span className="muted"> &bull; since {o.since}</span> : null}
                </div>
              ))}
            </>
          )}
        </div>
        <div className="driver-profile-col ratings">
          <div className="driver-profile-heading">STATISTICS</div>
          {stats.map(([label, value]) => (
            <div key={label} className="driver-profile-row"><strong>{label}</strong>: {fmt(value)}</div>
          ))}
        </div>
      </div>}
    </div>
  );
}

/**
 * Lightweight popup card showing a team's manufacturer, rating, all-time
 * record, driver history, and current lineup -- the same data as
 * History > Team Lookup, without navigating away. Render conditionally:
 * <TeamCardModal teamName={x} onClose={...} /> only when teamName is
 * non-null.
 */
export default function TeamCardModal({ teamName, onClose, onOpenDriver }) {
  const { data: team, error, loading, refetch } = useApiData(
    () => api.historyTeam(teamName),
    [teamName]
  );
  const [editing, setEditing] = useState(false);
  const [tab, setTab] = useState('overview');

  const handleOverlayClick = (e) => {
    if (e.target === e.currentTarget) onClose();
  };

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>

        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}

        {team && editing && (
          <TeamEditPanel
            teamName={team.name}
            onSaved={onClose}
            onCancel={() => setEditing(false)}
          />
        )}

        {team && !editing && (
          <div>
            <TeamProfileTop
              team={team}
              belowHeader={<TeamTabs tab={tab} setTab={setTab} />}
              hideDetails={tab !== 'overview'}
              renderOwner={(o) => (o.is_driver && onOpenDriver
                ? <button className="driver-name-link" onClick={() => onOpenDriver(o.name)}>{o.name}</button>
                : o.name)}
            />

            {tab === 'trophies' && <><WonTrophies team={team.name} /><TeamCards team={team.name} /></>}
            {tab === 'overview' && <>
            {team.is_active && (
              <div>
                <div className="section-heading">CURRENT LINEUP</div>
                {team.current_lineup.length === 0 ? (
                  <p className="muted">No active cars.</p>
                ) : (
                  <ul className="list-clean">
                    {team.current_lineup.map((seat) => (
                      <li key={seat.number}>
                        <NumberBadge number={seat.number} colors={seat.number_colors} driverName={seat.driver} size="sm" />{' '}
                        {onOpenDriver && seat.driver !== 'Open' ? (
                          <button className="driver-name-link" onClick={() => onOpenDriver(seat.driver)}>
                            {seat.driver}
                          </button>
                        ) : seat.driver}
                        {seat.driver !== 'Open' && seat.skill != null && <>{' '}<StarRating value={seat.skill} /></>}
                        {' '}<span className="tag">{seat.status}</span>
                        {seat.position != null && <span className="muted">{' '}&middot; P{seat.position} &middot; {seat.points} pts{seat.wins ? ` \u00b7 ${seat.wins} win${seat.wins === 1 ? '' : 's'}` : ''}</span>}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {team.is_active && team.prospects && team.prospects.length > 0 && (
              <div>
                <div className="section-heading">PROSPECTS</div>
                <ul className="list-clean">
                  {team.prospects.map((p) => (
                    <li key={p.name}>
                      {p.number != null && <><NumberBadge number={p.number} colors={p.number_colors} driverName={p.name} size="sm" />{' '}</>}
                      {onOpenDriver ? (<button className="driver-name-link" onClick={() => onOpenDriver(p.name)}>{p.name}</button>) : p.name}
                      {p.skill != null && <>{' '}<StarRating value={p.skill} /></>}
                      {' '}<span className="muted">&middot; {p.series}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {team.championship_log && team.championship_log.length > 0 && (
              <div>
                <div className="section-heading">CHAMPIONSHIPS</div>
                <ul className="list-clean">
                  {team.championship_log.map((c, i) => (
                    <li key={i}>
                      <strong>{c.year}</strong> &middot;{' '}
                      <NumberBadge number={c.number} colors={c.number_colors} size="sm" />{' '}
                      {onOpenDriver ? (
                        <button className="driver-name-link" onClick={() => onOpenDriver(c.driver)}>{c.driver}</button>
                      ) : c.driver}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {team.win_log && team.win_log.length > 0 && (
              <div>
                <div className="section-heading">RACE WINS</div>
                <div className="table-scroll" style={{ maxHeight: '16.25rem', overflowY: 'auto' }}>
                  <SortTable className="freeze-year">
                    <thead>
                      <tr><th>Year</th><th>Race</th><th>#</th><th>Driver</th></tr>
                    </thead>
                    <tbody>
                      {team.win_log.map((w, i) => (
                        <tr key={i}>
                          <td>{w.year}</td>
                          <td>{w.race_name}</td>
                          <td><NumberBadge number={w.number} colors={w.number_colors} size="sm" /></td>
                          <td>
                            {onOpenDriver ? (
                              <button className="driver-name-link" onClick={() => onOpenDriver(w.driver)}>{w.driver}</button>
                            ) : w.driver}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              </div>
            )}

            {team.driver_history.length > 0 && (
              <div>
                <div className="section-heading">DRIVERS IN TEAM HISTORY</div>
                <div className="table-scroll">
                  <SortTable>
                    <thead>
                      <tr><th>Driver</th><th>#</th><th>Years</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th></tr>
                    </thead>
                    <tbody>
                      {team.driver_history.map((d) => (
                        <tr key={d.driver}>
                          <td>
                            {onOpenDriver ? (
                              <button className="driver-name-link" onClick={() => onOpenDriver(d.driver)}>
                                {d.driver}
                              </button>
                            ) : d.driver}
                          </td>
                          <td>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                              {d.numbers.map((n, i) => (
                                <NumberBadge key={i} number={n} colors={d.number_colors_list?.[i]} size="sm" />
                              ))}
                            </div>
                          </td>
                          <td>{d.years.length > 1 ? `${d.years[0]}-${d.years[d.years.length - 1]}` : d.years[0]}</td>
                          <td>{d.starts}</td>
                          <td>{d.wins}</td>
                          <td>{d.top5}</td>
                          <td>{d.top10}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              </div>
            )}

            {team.manufacturer_history && team.manufacturer_history.length > 0 && (
              <div>
                <div className="section-heading">MANUFACTURER HISTORY</div>
                <ul className="list-clean">
                  {[...team.manufacturer_history].reverse().map((m, i) => (
                    <li key={i}>
                      <ManufacturerNameLink name={m.manufacturer} /> &middot; {m.start_year === m.end_year ? m.start_year : `${m.start_year}\u2013${m.end_year}`}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            </>}
          </div>
        )}

        <div className="cta-row">
          {team && team.is_active && !editing && (
            <button className="cta secondary" onClick={() => setEditing(true)}>EDIT</button>
          )}
          <button className="cta secondary" onClick={onClose}>CLOSE</button>
        </div>
      </div>
    </div>
  );
}

/**
 * Clickable team name button that opens the TeamCardModal when clicked.
 * Drop-in replacement for plain text wherever a team name is displayed.
 * Usage: <TeamNameLink name={row.team} onOpen={setSelectedTeam} />
 */
export function TeamNameLink({ name, onOpen }) {
  if (!name || name === 'Free Agent') return null;
  return (
    <button className="driver-name-link" onClick={() => onOpen(name)}>
      {name}
    </button>
  );
}
