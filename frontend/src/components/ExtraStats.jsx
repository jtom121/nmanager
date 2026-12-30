import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';

const cell = (v) => v ?? '--';
const count = (v) => (v == null ? '--' : v.toLocaleString('en-US'));
export const average = (v) => (typeof v === 'number' ? v.toFixed(1) : '--');

/** The last of the "Expand Stats" columns, on the standings and driver pages. */
export const LapHeaders = () => (
  <><th title="Laps led">Led</th><th title="Laps completed">Laps</th><th title="Share of all laps completed">Lap %</th><th title="Did not finish">DNF</th><th title="Did not qualify">DNQ</th></>
);
export const LapCells = ({ x }) => (
  <><td>{count(x.laps_led)}</td><td>{count(x.laps)}</td><td>{x.laps_pct == null ? '--' : `${x.laps_pct.toFixed(1)}%`}</td><td>{cell(x.dnfs)}</td><td>{cell(x.dnqs)}</td></>
);

// The choice carries from one driver to the next.
let expanded = false;

/** A driver's "Expand Stats": loaded the first time it's asked for.
 *  of(series, year) has that season's extra stats ("cup", or a series' label). */
export function useDriverExtra(driver) {
  const [open, setOpen] = useState(expanded);
  const { data, error, loading } = useApiData(() => (open ? api.historyDriverExtra(driver) : Promise.resolve(null)), [open, driver]);
  const busy = open && loading;
  return {
    open, error, busy,
    on: open && !busy && !!data,
    toggle: () => { expanded = !open; setOpen(!open); },
    of: (series, year) => ((data || {})[series] || {})[year] || {},
  };
}

export function ExpandStatsButton({ extra }) {
  return (
    <div className="year-sort-row" style={{ gap: '0.375rem' }}>
      <button type="button" className="year-sort-btn" onClick={extra.toggle} disabled={extra.busy}
        title={extra.open ? 'Show only the main stats' : 'Show more stats: average start, laps led and more'}>
        {extra.busy ? 'Loading...' : extra.open ? 'Basic Stats' : 'Expand Stats'}
      </button>
    </div>
  );
}
