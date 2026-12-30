import React from 'react';
import NumberBadge from './NumberBadge';
import SortTable from './SortTable';
import StarRating from './StarRating';
import CrewChiefLink, { ChiefStars } from './CrewChiefs';

// A team's cars right now: number, driver, crew chief (when the team has
// them), each with a rating, and where the car is in the standings.
export default function TeamLineup({ rows, onOpenDriver }) {
  const chiefs = rows.some((s) => s.crew_chief);
  const raced = rows.some((s) => s.position != null);
  const status = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : '');
  return (
    <div className="table-scroll">
      <SortTable className="lineup-table">
        <thead>
          <tr>
            <th>#</th><th>Driver</th>
            {chiefs && <th>Crew Chief</th>}
            {raced && <><th>Pos</th><th>Wins</th></>}
            <th>Car</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((seat) => (
            <tr key={seat.number}>
              <td><NumberBadge number={seat.number} colors={seat.number_colors} driverName={seat.driver} size="sm" /></td>
              <td>
                {onOpenDriver && seat.driver !== 'Open' ? (
                  <button className="driver-name-link" onClick={() => onOpenDriver(seat.driver)}>{seat.driver}</button>
                ) : seat.driver}
                {seat.driver !== 'Open' && seat.skill != null && <div><StarRating value={seat.skill} /></div>}
              </td>
              {chiefs && <td>{seat.crew_chief ? <><CrewChiefLink chief={seat.crew_chief} onOpenDriver={onOpenDriver} /><div><ChiefStars value={seat.crew_chief.overall} /></div></> : '—'}</td>}
              {raced && <><td className="pos-num">{seat.position ?? '—'}</td><td>{seat.wins ?? '—'}</td></>}
              <td className="muted">{status(seat.status)}</td>
            </tr>
          ))}
        </tbody>
      </SortTable>
    </div>
  );
}
