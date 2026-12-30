import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';

// [key, name, what it does, whether it needs Silly Season]
const SETTINGS = [
  ['silly_season', 'Silly Season', 'The other teams sign, release and trade drivers, move prospects up, buy and sell charters, and open or close in the offseason. With it off, only birthdays, contracts running out and planned retirements happen, and you make the moves yourself in the Editor.'],
  ['manufacturers', 'Manufacturers Join/Leave', 'Manufacturers can join or leave NASCAR in the offseason.', true],
  ['car_generations', 'New Car Generations', 'NASCAR can bring in a new car generation in the offseason.'],
  ['field_size', 'Field Size', 'The Cup Series field can get bigger or smaller in the offseason. It doesn\u2019t happen often.', true],
  ['charters', 'Number of Charters', 'NASCAR can add or take away charters, usually when the field size changes. New ones go to the teams that have run open cars the longest, and the worst chartered cars lose theirs. This includes your cars.', true],
  ['new_series', 'New Series', 'A series that\u2019s turned off can start up in the offseason.'],
];

/** League Evolution Settings: on the Settings page and in Commissioner. */
export default function LeagueEvolution({ onChanged }) {
  const { data, error, loading } = useApiData(() => api.leagueEvolution(), []);
  const [now, setNow] = useState(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(null);
  if (error?.status === 409) return null;   // (no league open)
  const values = now || data;
  const set = async (key, value) => {
    const before = values;
    setBusy(true);
    setFailed(null);
    setNow({ ...values, [key]: value });   // (ticked right away)
    try {
      setNow(await api.updateLeagueEvolution({ [key]: value }));
      if (onChanged) await onChanged();
    } catch (err) {
      setNow(before);
      setFailed(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="box">
      <div className="box-title">LEAGUE EVOLUTION SETTINGS</div>
      <p className="muted" style={{ marginTop: 0 }}>What can change by itself between seasons. These are saved with this league.</p>
      {loading && !values && <Loading />}
      <ErrorBox error={error || failed} />
      {values && SETTINGS.filter(([key]) => key !== 'charters' || values.charter_system).map(([key, name, what, needs]) => {
        const off = needs && !values.silly_season;
        return (
          <label key={key} className={`evolution-row${off ? ' off' : ''}`}>
            <input type="checkbox" checked={!!values[key]} disabled={busy || off} onChange={(e) => set(key, e.target.checked)} />
            <span><b>{name}</b><span className="muted">{what}{off ? ' Needs Silly Season on.' : ''}</span></span>
          </label>
        );
      })}
    </div>
  );
}
