import React from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import StarRating from './StarRating';
import { DriverNameLink } from './DriverCardModal';
import { TeamNameLink } from './TeamCardModal';
import SortTable from './SortTable';

/** Clickable manufacturer name, matching DriverNameLink/TeamNameLink.
 * Without onOpen it opens the app-wide manufacturer pop-up
 * (ManufacturerModalHost), so a make anywhere can be a link. */
export function ManufacturerNameLink({ name, onOpen, children }) {
  if (!name || name === 'Unknown' || name === '\u2014' || name === '—') return name || null;
  const open = onOpen || openManufacturerAnywhere;
  return (
    <button className="driver-name-link" onClick={(e) => { e.stopPropagation(); open(name); }}>
      {children || name}
    </button>
  );
}

export function openManufacturerAnywhere(name) {
  window.dispatchEvent(new CustomEvent('nm-open-manufacturer', { detail: name }));
}

const fmt = (n) => (typeof n === 'number' ? n.toLocaleString('en-US') : (n ?? 0));

/**
 * Top of a manufacturer's pop-up: name (white once it has left NASCAR),
 * then About (car rating, joined/left, headquarters) beside Statistics.
 */
function ManufacturerProfileTop({ mfr }) {
  const about = [
    ['Car Rating', mfr.is_active && mfr.car_rating != null ? <StarRating value={mfr.car_rating} /> : null],
    ['Joined', mfr.joined_year],
    ['Left', mfr.is_active ? null : mfr.left_year],
    ['Headquarters', mfr.headquarters],
  ].filter(([, value]) => value !== null && value !== undefined && value !== '');
  const stats = [
    ['Starts', mfr.starts], ['Wins', mfr.wins], ['Top-10', mfr.top10],
    ['Poles', mfr.poles], ['Championships', mfr.championships],
  ];
  return (
    <div className="driver-profile">
      <div className="driver-profile-header">
        <h2 className={mfr.is_active ? 'driver-profile-name' : 'driver-profile-name inactive'}>{mfr.manufacturer}</h2>
      </div>
      <div className="driver-profile-grid">
        <div className="driver-profile-col">
          <div className="driver-profile-heading">ABOUT</div>
          {about.map(([label, value]) => (
            <div key={label} className="driver-profile-row"><strong>{label}</strong>: {value}</div>
          ))}
        </div>
        <div className="driver-profile-col ratings">
          <div className="driver-profile-heading">STATISTICS</div>
          {stats.map(([label, value]) => (
            <div key={label} className="driver-profile-row"><strong>{label}</strong>: {fmt(value)}</div>
          ))}
        </div>
      </div>
    </div>
  );
}

/**
 * Lightweight popup card showing a manufacturer's all-time record,
 * championships, current + past teams, and current drivers. Render
 * conditionally: <ManufacturerCardModal manufacturer={x} onClose={...} />
 * only when manufacturer is non-null.
 */
export default function ManufacturerCardModal({ manufacturer, onClose, onOpenDriver, onOpenTeam }) {
  const { data: mfr, error, loading, refetch } = useApiData(
    () => api.manufacturerLookup(manufacturer),
    [manufacturer]
  );

  const handleOverlayClick = (e) => {
    if (e.target === e.currentTarget) onClose();
  };

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>

        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}

        {mfr && (
          <div>
            <ManufacturerProfileTop mfr={mfr} />

            {mfr.current_teams.length > 0 && (
              <div>
                <div className="section-heading">CURRENT TEAMS</div>
                <ul className="list-clean">
                  {[...mfr.current_teams].sort((a, b) => (b.car_rating || 0) - (a.car_rating || 0) || a.team.localeCompare(b.team)).map((t, i) => (
                    <li key={i}>
                      <TeamNameLink name={t.team} onOpen={onOpenTeam} />{t.is_player && <span className="gold"> (you)</span>}
                      {' '}<StarRating value={t.car_rating} />
                      {t.cars.length > 0 && (
                        <>
                          {' '}
                          {t.cars.map((c, ci) => (
                            <span key={ci} style={{ marginRight: '0.375rem', display: 'inline-block' }}>
                              <NumberBadge number={c.number} colors={c.number_colors} size="sm" />
                            </span>
                          ))}
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {mfr.current_drivers.length > 0 && (
              <div>
                <div className="section-heading">CURRENT DRIVERS</div>
                <div className="table-scroll" style={{ maxHeight: '16.25rem', overflowY: 'auto' }}>
                  <SortTable>
                    <thead>
                      <tr><th>#</th><th>Driver</th><th>Team</th><th>Pts</th><th>Wins</th></tr>
                    </thead>
                    <tbody>
                      {mfr.current_drivers.map((d, i) => (
                        <tr key={i}>
                          <td><NumberBadge number={d.number} colors={d.number_colors} size="sm" /></td>
                          <td><DriverNameLink name={d.driver} onOpen={onOpenDriver} /></td>
                          <td><TeamNameLink name={d.team} onOpen={onOpenTeam} /></td>
                          <td>{d.points}</td>
                          <td>{d.wins}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              </div>
            )}

            {mfr.championship_log.length > 0 && (
              <div>
                <div className="section-heading">CHAMPIONSHIPS</div>
                <ul className="list-clean">
                  {mfr.championship_log.map((c, i) => (
                    <li key={i}>
                      <strong>{c.year}</strong> &middot;{' '}
                      <NumberBadge number={c.number} colors={c.number_colors} size="sm" />{' '}
                      <DriverNameLink name={c.driver} onOpen={onOpenDriver} />
                      {' '}&middot; <TeamNameLink name={c.team} onOpen={onOpenTeam} />
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {mfr.past_teams.length > 0 && (
              <div>
                <div className="section-heading">PAST TEAMS</div>
                <ul className="list-clean">
                  {mfr.past_teams.map((t, i) => (
                    <li key={i}>
                      <TeamNameLink name={t.team} onOpen={onOpenTeam} />
                      {' '}&middot; {t.start_year === t.end_year ? t.start_year : `${t.start_year}\u2013${t.end_year}`}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
