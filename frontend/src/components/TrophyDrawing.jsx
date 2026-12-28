import React from 'react';
import { ART, BASE, NO_BASE, RIM } from './trophyArt';

/** A race's trophy; `race.look` says which (see dressTrophies). */
export function Trophy({ race, locked }) {
  const { shape, tint } = race.look;
  const base = NO_BASE.includes(shape) ? '' : BASE;
  return (
    <svg className={`trophy${locked ? ' locked' : ''}${tint !== null ? ' tinted' : ''}`} style={tint !== null ? { '--tint': `${tint}deg` } : undefined} viewBox="-6 -4 132 156" aria-hidden="true">
      <g className="rim" dangerouslySetInnerHTML={{ __html: RIM[shape] + base }} />
      <g className="art" dangerouslySetInnerHTML={{ __html: ART[shape] + base }} />
    </svg>
  );
}
