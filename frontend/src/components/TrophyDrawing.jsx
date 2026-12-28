import React from 'react';

const PICTURES = import.meta.glob('../trophies/*.webp', { eager: true, query: '?url', import: 'default' });

/** One of the pictures in src/trophies; a locked one is only a dark shape. */
export function Model({ name, locked, tint = null }) {
  return (
    <img className={`trophy${locked ? ' locked' : tint !== null ? ' tinted' : ''}`} style={tint !== null ? { '--tint': `${tint}deg` } : undefined}
      src={PICTURES[`../trophies/${name}.webp`]} width="320" height="422" loading="lazy" decoding="async" alt="" draggable="false" />
  );
}

/** A race's trophy; `race.look` says which (see dressTrophies). */
export function Trophy({ race, locked }) {
  return <Model name={`trophy-${race.look.shape}`} tint={race.look.tint} locked={locked} />;
}
