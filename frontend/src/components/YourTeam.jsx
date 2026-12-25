import React from 'react';
import NumberBadge from './NumberBadge';
import { useGame } from '../GameContext';
import { ordinal } from '../format';

/** The player's team name (null when spectating), and the class for its rows. */
export function useOwnTeam() {
  const { teamStatus } = useGame();
  const name = teamStatus?.team_name || null;
  return { name, rowClass: (team) => (name && team === name ? 'own-row' : '') };
}

/**
 * How the player's cars did in a race: [{driver, number, number_colors,
 * finish, start, status}].
 */
export function YourTeamFinishes({ rows }) {
  if (!rows || !rows.length) return null;
  return (
    <div className="your-team">
      <span className="your-team-label">YOUR TEAM</span>
      <div>
        {rows.map((r) => (
          <div key={`${r.number}-${r.driver}`}>
            <NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" />{' '}
            <b>{r.driver}</b> finished <b className="gold">{ordinal(r.finish)}</b>
            {r.start ? <span className="muted"> after starting {ordinal(r.start)}</span> : null}
            {/^(DNF|DQ|Disq)/i.test(r.status || '') ? <span className="muted"> ({r.status})</span> : null}
          </div>
        ))}
      </div>
    </div>
  );
}
