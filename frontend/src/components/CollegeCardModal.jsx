import React from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import { DriverNameLink } from './DriverCardModal';
import StarRating from './StarRating';
import SortTable from './SortTable';

const YEAR_LABELS = ['Freshman', 'Sophomore', 'Junior', 'Senior'];

/** Clickable college name, plain text like a team name link. */
export function CollegeNameLink({ name, onOpen }) {
  if (!name) return null;
  if (!onOpen) return <span>{name}</span>;
  return (
    <button className="driver-name-link" onClick={() => onOpen(name)}>
      {name}
    </button>
  );
}

/** Conference and national titles together, oldest first (a season's
 * conference title is won before its national one). */
function titlesByYear(c) {
  return [
    ...c.conference_titles.map((t) => ({ ...t, title: t.conference, order: 0 })),
    ...c.national_titles.map((t) => ({ ...t, title: 'National', order: 1 })),
  ].sort((a, b) => a.year - b.year || a.order - b.order);
}

/** A college's pop-up: about, this season's drivers, titles, alumni. */
export default function CollegeCardModal({ college, onClose, onOpenDriver }) {
  const { data: c, error, loading, refetch } = useApiData(() => api.college(college), [college]);
  const overlay = (e) => { if (e.target === e.currentTarget) onClose(); };
  return (
    <div className="modal-overlay" onClick={overlay}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}
        {c && (
          <div>
            <div className="driver-profile">
              <div className="driver-profile-header">
                <h2 className="driver-profile-name">{c.name}</h2>
              </div>
              <div className="driver-profile-grid">
                <div className="driver-profile-col">
                  <div className="driver-profile-heading">ABOUT</div>
                  <div className="driver-profile-row"><strong>Conference</strong>: {c.conference}</div>
                  <div className="driver-profile-row"><strong>Location</strong>: {c.location}</div>
                  <div className="driver-profile-row"><strong>Home Track</strong>: {c.home_track}</div>
                </div>
                <div className="driver-profile-col ratings">
                  <div className="driver-profile-heading">STATISTICS</div>
                  <div className="driver-profile-row"><strong>Wins</strong>: {c.wins}</div>
                  <div className="driver-profile-row"><strong>National Titles</strong>: {c.national_titles.length}</div>
                  <div className="driver-profile-row"><strong>Conference Titles</strong>: {c.conference_titles.length}</div>
                </div>
              </div>
            </div>

            <div>
              <div className="section-heading">CURRENT DRIVERS</div>
              {c.drivers.length === 0 ? (
                <p className="muted">No drivers this season.</p>
              ) : (
                <ul className="list-clean">
                  {c.drivers.map((d) => (
                    <li key={d.name}>
                      {d.number != null && <><NumberBadge number={d.number} colors={d.number_colors} driverName={d.name} size="sm" />{' '}</>}
                      <DriverNameLink name={d.name} onOpen={onOpenDriver} />
                      {d.skill != null && <>{' '}<StarRating value={d.skill} /></>}
                      {' '}<span className="tag">{YEAR_LABELS[d.season - 1] || `Year ${d.season}`}</span>
                      {d.position != null && <span className="muted">{' '}&middot; P{d.position} &middot; {d.points} pts{d.wins ? ` \u00b7 ${d.wins} win${d.wins === 1 ? '' : 's'}` : ''}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {(c.national_titles.length > 0 || c.conference_titles.length > 0) && (
              <div>
                <div className="section-heading">CHAMPIONSHIPS</div>
                <ul className="list-clean">
                  {titlesByYear(c).map((t) => (
                    <li key={`${t.year}-${t.title}`}><strong>{t.year}</strong> &middot; {t.title} Champion &middot; <DriverNameLink name={t.driver} onOpen={onOpenDriver} /></li>
                  ))}
                </ul>
              </div>
            )}

            {c.alumni.length > 0 && (
              <div>
                <div className="section-heading">DRIVERS IN COLLEGE HISTORY</div>
                <div className="table-scroll" style={{ maxHeight: '16rem', overflowY: 'auto' }}>
                  <SortTable>
                    <thead><tr><th>Driver</th><th>Years</th><th>Now</th></tr></thead>
                    <tbody>
                      {c.alumni.map((a) => (
                        <tr key={a.driver}>
                          <td>
                            {a.number != null && <><NumberBadge number={a.number} colors={a.number_colors} driverName={a.driver} size="sm" />{' '}</>}
                            <DriverNameLink name={a.driver} onOpen={onOpenDriver} />
                          </td>
                          <td>{a.years}</td>
                          <td>{a.now || '-'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
