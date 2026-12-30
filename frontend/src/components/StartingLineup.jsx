import React, { useState } from 'react';
import { DriverNameLink } from './DriverCardModal';
import { TeamNameLink } from './TeamCardModal';
import { useNameCardModals } from './useNameCardModals';
import { useOwnTeam } from './YourTeam';
import { ordinal } from '../format';
import NumberBadge from './NumberBadge';
import SortTable from './SortTable';

/**
 * STARTING LINEUP, for a race that's been run: who started where, from the
 * finishing order's own starting spots. No button when the race didn't keep
 * them. `dnq`: who missed it; `rear`: cars sent to the back before the start.
 */
export default function StartingLineupButton({ title, rows, dnq, rear }) {
  const [open, setOpen] = useState(false);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const own = useOwnTeam();
  const started = (rows || []).filter((r) => Number.isInteger(r.start));
  if (started.length < 2 || started.length < (rows || []).length / 2) return null;
  const lineup = started.map((r) => ({ ...r, finish: r.position ?? rows.indexOf(r) + 1 })).sort((a, b) => a.start - b.start);
  const hasTeam = lineup.some((r) => r.team);
  const toRear = Object.fromEntries((rear || []).map((r) => [r.driver, r]));
  return (
    <>
      <button type="button" className="cta secondary" onClick={() => setOpen(true)}>STARTING LINEUP</button>
      {open && (
        <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) setOpen(false); }}>
          <div className="modal-card">
            <button type="button" className="modal-close" onClick={() => setOpen(false)} aria-label="Close">X</button>
            <div className="section-heading">{title ? `${title} — ` : ''}STARTING LINEUP</div>
            <p className="muted" style={{ marginTop: 0 }}>
              {lineup.length} starters{dnq?.length > 0 ? ` \u00b7 ${dnq.length} did not qualify` : ''}
            </p>
            <div className="table-scroll">
              <SortTable>
                <thead><tr><th>Start</th><th>#</th><th>Driver</th>{hasTeam && <th>Team</th>}<th>Finish</th></tr></thead>
                <tbody>
                  {lineup.map((r, i) => (
                    <tr key={r.driver} className={`${i === 0 ? 'lead-row' : ''} ${own.rowClass(r.team)}`}>
                      <td className="pos-num">{r.start}</td>
                      <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                      <td>
                        <DriverNameLink name={r.driver} onOpen={openDriver} />
                        {toRear[r.driver] && (
                          <span className="muted" style={{ fontSize: '0.85em' }}>
                            {' '}&middot; to the rear{toRear[r.driver].qualified_position ? ` (qualified ${ordinal(toRear[r.driver].qualified_position)})` : ''}
                          </span>
                        )}
                      </td>
                      {hasTeam && <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>}
                      <td>{r.finish}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
            {dnq?.length > 0 && (
              <div>
                <div className="section-heading">DID NOT QUALIFY</div>
                <ul className="list-clean">
                  {dnq.map((q) => (
                    <li key={q.driver}>
                      <NumberBadge number={q.number} colors={q.number_colors} driverName={q.driver} size="sm" /> <DriverNameLink name={q.driver} onOpen={openDriver} />
                      {q.team && <> — <TeamNameLink name={q.team} onOpen={openTeam} /></>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="cta-row"><button type="button" className="cta secondary" onClick={() => setOpen(false)}>CLOSE</button></div>
          </div>
          <Modals />
        </div>
      )}
    </>
  );
}
