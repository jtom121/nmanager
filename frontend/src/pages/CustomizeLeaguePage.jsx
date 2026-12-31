import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import ConfirmDialog, { isConfirmSkipped } from '../components/ConfirmDialog';
import { randomizeDriverName, randomizeDriverRatings } from './EditorPage';
import { numberOr } from '../format';
import SortTable from '../components/SortTable';

const RANDOMIZE_RATINGS_SKIP_KEY = 'nmanager_skip_randomize_ratings_confirm';

const TABS = ['Settings', 'Teams', 'Drivers', 'Schedule', 'Points & Chase'];
const MANUFACTURERS = ['Chevrolet', 'Ford', 'Toyota', 'Honda', 'Nissan', 'Subaru', 'Dodge', 'BMW', 'Audi', 'Kia', 'Mazda', 'Volkswagen', 'Acura', 'Volvo', 'Hyundai', 'Cadillac', 'Lexus', 'Porsche', 'Mercedes-Benz', 'Genesis', 'Infiniti', 'Alfa Romeo', 'Aston Martin', 'Jaguar', 'Geely', 'Mahindra'];
const SCHEDULE_LENGTHS = [26, 32, 36];

let _tmpId = 0;
function tempId() { return `tmp-${Date.now()}-${_tmpId++}`; }

function emptyTeam() {
  return { name: 'New Team', manufacturer: 'Chevrolet', driver_owner: null, car_rating: 80, seats: [emptySeat()] };
}
function emptySeat() {
  return { number: '00', driver: null, prestige: 70, charter: false };
}
function emptyDriver() {
  return {
    name: 'New Driver', age: 25, skill: 75, consistency: 75, aggression: 75,
    intermediate: 75, short_track: 75, superspeedway: 75, road_course: 75,
    manufacturer: 'Chevrolet',
  };
}
function emptyRaceFromTrack(track) {
  return { ...track };
}

function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Settings tab (schedule length/style, parity, start year)
// ---------------------------------------------------------------------------

function SettingsTab({ settings, setSettings, onResetSchedule }) {
  return (
    <div className="box">
      <div className="box-title">LEAGUE SETTINGS</div>

      <div className="section-heading">SCHEDULE LENGTH</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Quick presets that rebuild the schedule below from the default 36-race season. Fine-tune
        individual races on the Schedule tab afterward.
      </p>
      <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
        {SCHEDULE_LENGTHS.map((n) => (
          <button
            key={n}
            className={`nav-btn${settings.schedule_length === n ? ' active' : ''}`}
            onClick={() => { setSettings({ ...settings, schedule_length: n }); onResetSchedule(n); }}
          >
            {n} RACES
          </button>
        ))}
      </div>

      <div className="section-heading">COMPETITIVE PARITY</div>
      <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
        {[
          { value: 'wide_open', label: 'Wide Open' },
          { value: 'default', label: 'Default' },
          { value: 'dynasty', label: 'Dynasty-Friendly' },
        ].map((p) => (
          <button
            key={p.value}
            className={`nav-btn${settings.parity === p.value ? ' active' : ''}`}
            onClick={() => setSettings({ ...settings, parity: p.value })}
          >
            {p.label}
          </button>
        ))}
      </div>

      <div className="section-heading">START YEAR</div>
      <input
        type="number"
        value={settings.start_year || 2027}
        onChange={(e) => setSettings({ ...settings, start_year: parseInt(e.target.value, 10) || 2027 })}
        style={{ width: '7.5rem' }}
      />

      <div className="section-heading">REAL-LIFE HISTORY</div>
      <p className="muted" style={{ marginTop: 0 }}>
        {settings.real_history
          ? 'Real champions, wins and records from before your league count, and so do the legends in the trading cards.'
          : 'Nothing before your first season counts. Drivers and teams keep their ratings, but every career starts at zero, and the records, Hall of Fame and trading cards only come from your league.'}
      </p>
      <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
        {[[true, 'On'], [false, 'Off']].map(([value, label]) => (
          <button key={label} className={`nav-btn${settings.real_history === value ? ' active' : ''}`} aria-pressed={settings.real_history === value}
            onClick={() => setSettings({ ...settings, real_history: value })}>
            {label}
          </button>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Teams tab
// ---------------------------------------------------------------------------

function TeamRow({ team, driverNames, charterSystemEnabled, onChange, onRemove }) {
  const [expanded, setExpanded] = useState(false);

  const patch = (p) => onChange({ ...team, ...p });
  const patchSeat = (idx, p) => {
    const seats = team.seats.map((s, i) => (i === idx ? { ...s, ...p } : s));
    patch({ seats });
  };
  const addSeat = () => patch({ seats: [...team.seats, emptySeat()] });
  const removeSeat = (idx) => patch({ seats: team.seats.filter((_, i) => i !== idx) });

  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', cursor: 'pointer' }} onClick={() => setExpanded(!expanded)}>
        <span style={{ flex: 1 }}>
          <strong>{team.name}</strong> <span className="muted">{team.manufacturer} · Rating {team.car_rating} · {team.seats.length} car{team.seats.length === 1 ? '' : 's'}</span>
        </span>
        <div style={{ display: 'flex', gap: '0.25rem' }}>
          {team.seats.map((seat, i) => (
            <NumberBadge key={i} number={numberOr(seat.number, '\u2014')} colors={seat.number_colors} size="sm" />
          ))}
        </div>
        <span className="nav-btn" style={{ padding: '2px 8px', fontSize: '1.2rem' }}>{expanded ? '▲' : '▼'}</span>
      </div>
      {expanded && (
        <div style={{ marginTop: '0.625rem', padding: '0 8px' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.625rem' }}>
            <label style={{ fontSize: '1.0rem' }}>Team Name:<br />
              <input type="text" value={team.name} style={{ width: '100%' }} onChange={(e) => patch({ name: e.target.value })} /></label>
            <label style={{ fontSize: '1.0rem' }}>Car Rating:<br />
              <input type="number" min={40} max={99} value={team.car_rating} style={{ width: '100%' }} onChange={(e) => patch({ car_rating: parseInt(e.target.value, 10) || 0 })} /></label>
            <label style={{ fontSize: '1.0rem' }}>Manufacturer:<br />
              <select value={team.manufacturer} style={{ width: '100%' }} onChange={(e) => patch({ manufacturer: e.target.value })}>
                {MANUFACTURERS.map((m) => <option key={m} value={m}>{m}</option>)}
              </select></label>
            <label style={{ fontSize: '1.0rem' }}>Driver-Owner (optional):<br />
              <input type="text" value={team.driver_owner || ''} style={{ width: '100%' }} onChange={(e) => patch({ driver_owner: e.target.value || null })} /></label>
          </div>

          <div className="section-heading" style={{ fontSize: '1.1rem' }}>CARS / SEATS</div>
          {team.seats.map((seat, i) => {
            const colors = seat.number_colors || {};
            return (
              <div key={i} style={{ marginBottom: '0.625rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--panel-light)' }}>
                <div style={{ display: 'flex', gap: '0.375rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '0.25rem' }}>
                  <NumberBadge number={numberOr(seat.number, '\u2014')} colors={colors} size="sm" />
                  <label>#: <input type="text" inputMode="numeric" pattern="[0-9]*" value={seat.number} style={{ width: '3.125rem' }}
                    onChange={(e) => patchSeat(i, { number: e.target.value.replace(/[^0-9]/g, '') })} /></label>
                  <input
                    list="cl-driver-names"
                    placeholder="Driver name (blank = open seat)"
                    value={seat.driver || ''}
                    style={{ flex: 1, minWidth: '10rem' }}
                    onChange={(e) => {
                      const newDriver = e.target.value || null;
                      patchSeat(i, seat.number_colors ? { driver: newDriver, _number_colors_driver: newDriver } : { driver: newDriver });
                    }}
                  />
                  <label><input type="checkbox" checked={!!seat.charter} onChange={(e) => patchSeat(i, { charter: e.target.checked })} /> {charterSystemEnabled ? 'Chartered' : 'Full-Time'}</label>
                  <label title={!seat.driver ? 'Empty seats cannot be marked as owner' : undefined}>
                    <input type="checkbox" checked={!!seat.driver_owner} disabled={!seat.driver}
                      onChange={(e) => patchSeat(i, { driver_owner: e.target.checked ? seat.driver : null })} /> Owner
                  </label>
                  <button className="cta danger" style={{ padding: '4px 10px' }} onClick={() => removeSeat(i)}>REMOVE</button>
                </div>
                <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                    Background
                    <input type="color" value={colors.bg || '#232845'}
                      onChange={(e) => patchSeat(i, { number_colors: { ...colors, bg: e.target.value }, _number_colors_driver: seat.driver })} />
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                    Number
                    <input type="color" value={colors.text || '#ffffff'}
                      onChange={(e) => patchSeat(i, { number_colors: { ...colors, text: e.target.value }, _number_colors_driver: seat.driver })} />
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                    Outline
                    <input type="color" value={colors.border || '#000000'}
                      onChange={(e) => patchSeat(i, { number_colors: { ...colors, border: e.target.value }, _number_colors_driver: seat.driver })} />
                  </label>
                </div>
              </div>
            );
          })}
          <div className="cta-row" style={{ marginBottom: '0.25rem' }}>
            <button className="cta secondary" onClick={addSeat}>ADD CAR</button>
            <button className="cta danger" onClick={onRemove}>REMOVE TEAM</button>
          </div>
        </div>
      )}
    </div>
  );
}

function TeamsTab({ teams, setTeams, driverNames, charterSystemEnabled }) {
  const [search, setSearch] = useState('');
  const filtered = teams.filter((t) => t.name.toLowerCase().includes(search.toLowerCase()));

  const updateAt = (idx, updated) => setTeams(teams.map((t, i) => (i === idx ? updated : t)));
  const removeAt = (idx) => setTeams(teams.filter((_, i) => i !== idx));
  const addTeam = () => setTeams([...teams, emptyTeam()]);

  return (
    <div className="box">
      <div className="box-title">TEAMS ({teams.length})</div>
      <datalist id="cl-driver-names">
        {driverNames.map((n) => <option key={n} value={n} />)}
      </datalist>
      <input type="text" placeholder="Search by team name..." value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
      {filtered.map((t) => {
        const idx = teams.indexOf(t);
        return <TeamRow key={idx} team={t} driverNames={driverNames} charterSystemEnabled={charterSystemEnabled} onChange={(u) => updateAt(idx, u)} onRemove={() => removeAt(idx)} />;
      })}
      <div className="cta-row">
        <button className="cta secondary" onClick={addTeam}>ADD TEAM</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Drivers tab
// ---------------------------------------------------------------------------

const DRIVER_STATS = [
  { key: 'skill', label: 'Skill' },
  { key: 'consistency', label: 'Consistency' },
  { key: 'aggression', label: 'Aggression' },
  { key: 'intermediate', label: 'Intermediate' },
  { key: 'short_track', label: 'Short Track' },
  { key: 'superspeedway', label: 'Superspeedway' },
  { key: 'road_course', label: 'Road Course' },
];

function DriverRow({ driver, nameLists, usedNames, onChange, onRemove }) {
  const [expanded, setExpanded] = useState(false);
  const [showRandomizeConfirm, setShowRandomizeConfirm] = useState(false);
  const patch = (p) => onChange({ ...driver, ...p });

  // randomizeDriverName/randomizeDriverRatings expect a React-setState-style
  // updater (setEdits(prev => ({...prev, ...changes}))) since that's how
  // the live Editor's per-row local state works. This page commits every
  // change straight to the parent list instead, so bridge the same
  // updater shape into patch() -- calling updaterFn({}) yields just the
  // new fields (spreading {} contributes nothing), which is exactly the
  // patch object needed here.
  const bridgeSetEdits = (updaterFn) => {
    const result = typeof updaterFn === 'function' ? updaterFn({}) : updaterFn;
    if ('new_name' in result) {
      // This page's driver objects only ever have a "name" field (no
      // live-game "current vs renamed-to" distinction pre-creation).
      patch({ name: result.new_name });
    } else {
      patch(result);
    }
  };

  const augmentedNameLists = { ...(nameLists || {}), used_names: Array.from(usedNames || []) };

  const handleRandomizeRatingsClick = () => {
    if (isConfirmSkipped(RANDOMIZE_RATINGS_SKIP_KEY)) {
      randomizeDriverRatings(bridgeSetEdits);
    } else {
      setShowRandomizeConfirm(true);
    }
  };

  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', cursor: 'pointer' }} onClick={() => setExpanded(!expanded)}>
        <span style={{ flex: 1 }}><strong>{driver.name}</strong> <span className="muted">{driver.manufacturer} · Age {driver.age}</span></span>
        <span className="muted" style={{ fontSize: '1.0rem' }}>Skill {driver.skill}</span>
        <span className="nav-btn" style={{ padding: '2px 8px', fontSize: '1.2rem' }}>{expanded ? '▲' : '▼'}</span>
      </div>
      {expanded && (
        <div style={{ marginTop: '0.625rem', padding: '0 8px' }}>
          <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.375rem' }}>Name:<br />
            <input type="text" value={driver.name} style={{ width: '100%' }} onChange={(e) => patch({ name: e.target.value })} /></label>
          <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.625rem', flexWrap: 'wrap' }}>
            <button className="cta secondary" style={{ fontSize: '0.85rem', padding: '2px 8px' }}
              onClick={() => randomizeDriverName(bridgeSetEdits, driver.gender || 'male', augmentedNameLists)}>
              🔀 RANDOMIZE NAME
            </button>
            <button className="cta secondary" style={{ fontSize: '0.85rem', padding: '2px 8px' }}
              onClick={handleRandomizeRatingsClick}>
              🎲 RANDOMIZE RATINGS
            </button>
          </div>
          <ConfirmDialog
            open={showRandomizeConfirm}
            message={`Are you sure you want to randomize ratings for ${driver.name}?`}
            skipStorageKey={RANDOMIZE_RATINGS_SKIP_KEY}
            onConfirm={() => { randomizeDriverRatings(bridgeSetEdits); setShowRandomizeConfirm(false); }}
            onCancel={() => setShowRandomizeConfirm(false)}
          />

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
            <label style={{ fontSize: '1.0rem' }}>Age:<br />
              <input type="number" min={18} max={65} value={driver.age} style={{ width: '100%' }} onChange={(e) => patch({ age: parseInt(e.target.value, 10) || 0 })} /></label>
            <label style={{ fontSize: '1.0rem' }}>Gender:<br />
              <select value={driver.gender || 'male'} style={{ width: '100%' }} onChange={(e) => patch({ gender: e.target.value })}>
                <option value="male">Male</option>
                <option value="female">Female</option>
              </select></label>
            <label style={{ fontSize: '1.0rem' }}>Manufacturer:<br />
              <select value={driver.manufacturer} style={{ width: '100%' }} onChange={(e) => patch({ manufacturer: e.target.value })}>
                {MANUFACTURERS.map((m) => <option key={m} value={m}>{m}</option>)}
              </select></label>
            <label style={{ fontSize: '1.0rem' }}>Contract Years:<br />
              <input type="number" min={0} max={5} value={driver.contract_years ?? 1} style={{ width: '100%' }} onChange={(e) => patch({ contract_years: parseInt(e.target.value, 10) || 0 })} /></label>
          </div>

          <div className="section-heading" style={{ fontSize: '1.1rem' }}>CAREER STATS (OPTIONAL)</div>
          <p className="muted" style={{ marginTop: 0, fontSize: '0.9rem' }}>
            Give this driver a starting career record so race recaps are accurate from the very first race
            (e.g. "his 3rd career win," "his 45th career start") — leave both at 0 for a true rookie.
          </p>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
            <label style={{ fontSize: '1.0rem' }}>Career Starts:<br />
              <input type="number" min={0} max={2000} value={driver.career_starts ?? 0} style={{ width: '100%' }}
                onChange={(e) => patch({ career_starts: parseInt(e.target.value, 10) || 0 })} /></label>
            <label style={{ fontSize: '1.0rem' }}>Career Wins:<br />
              <input type="number" min={0} max={2000} value={driver.career_wins ?? 0} style={{ width: '100%' }}
                onChange={(e) => patch({ career_wins: Math.min(parseInt(e.target.value, 10) || 0, driver.career_starts ?? 0) })} /></label>
          </div>

          <div className="section-heading" style={{ fontSize: '1.1rem' }}>FAMILY (OPTIONAL)</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
            <label style={{ fontSize: '1.0rem' }}>Parent(s):<br />
              <input list="cl-driver-names" type="text" value={driver.father || ''} placeholder="Driver name, or blank for none"
                style={{ width: '100%' }} onChange={(e) => patch({ father: e.target.value || null })} /></label>
            <label style={{ fontSize: '1.0rem' }}>Sibling(s):<br />
              <input list="cl-driver-names" type="text" value={(driver.brothers || []).join(', ')} placeholder="Comma-separated driver names"
                style={{ width: '100%' }} onChange={(e) => patch({ brothers: e.target.value.split(',').map((s) => s.trim()).filter(Boolean) })} /></label>
          </div>

          <div className="section-heading" style={{ fontSize: '1.1rem' }}>RATINGS</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
            {DRIVER_STATS.map(({ key, label, min, max }) => (
              <label key={key} style={{ fontSize: '1.0rem' }}>
                {label}: <input type="number" min={min ?? 40} max={max ?? (key === 'road_course' ? 150 : 120)} value={driver[key] ?? 70} style={{ width: '3.75rem' }}
                  onChange={(e) => patch({ [key]: parseInt(e.target.value, 10) || 0 })} />
              </label>
            ))}
          </div>
          <div className="cta-row">
            <button className="cta danger" onClick={onRemove}>REMOVE DRIVER</button>
          </div>
        </div>
      )}
    </div>
  );
}

function DriversTab({ drivers, setDrivers }) {
  const [search, setSearch] = useState('');
  // Best-effort -- only succeeds if a previous game happens to be active in
  // this session; randomizeDriverName() falls back to its own small
  // built-in name lists if this never resolves (e.g. brand new install,
  // no active game yet).
  const { data: nameLists } = useApiData(() => api.editorNameLists(), []);
  const filtered = drivers.filter((d) => d.name.toLowerCase().includes(search.toLowerCase()));

  const updateAt = (idx, updated) => setDrivers(drivers.map((d, i) => (i === idx ? updated : d)));
  const removeAt = (idx) => setDrivers(drivers.filter((_, i) => i !== idx));
  const addDriver = () => setDrivers([...drivers, emptyDriver()]);
  // Never generate a duplicate of another driver already in this custom
  // roster (a live game's used-names list, folded in via nameLists.
  // used_names when available, doesn't know about names only added here).
  const usedNames = new Set([...(nameLists?.used_names || []), ...drivers.map((d) => d.name)]);

  return (
    <div className="box">
      <div className="box-title">DRIVERS ({drivers.length})</div>
      <input type="text" placeholder="Search by name..." value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
      {filtered.map((d) => {
        const idx = drivers.indexOf(d);
        return <DriverRow key={idx} driver={d} nameLists={nameLists} usedNames={usedNames} onChange={(u) => updateAt(idx, u)} onRemove={() => removeAt(idx)} />;
      })}
      <div className="cta-row">
        <button className="cta secondary" onClick={addDriver}>ADD DRIVER</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Schedule tab
// ---------------------------------------------------------------------------

function ScheduleTab({ schedule, setSchedule, trackPool }) {
  const [addTrack, setAddTrack] = useState('');

  const move = (idx, dir) => {
    const j = idx + dir;
    if (j < 0 || j >= schedule.length) return;
    const next = [...schedule];
    [next[idx], next[j]] = [next[j], next[idx]];
    setSchedule(next);
  };
  const removeAt = (idx) => setSchedule(schedule.filter((_, i) => i !== idx));
  const patchAt = (idx, p) => setSchedule(schedule.map((r, i) => (i === idx ? { ...r, ...p } : r)));
  const replaceTrack = (idx, trackName) => {
    const track = trackPool.find((t) => t.name === trackName);
    if (!track) return;
    patchAt(idx, { ...track, race_name: track.race_name });
  };
  const addRace = () => {
    const track = trackPool.find((t) => t.name === addTrack) || trackPool[0];
    if (!track) return;
    setSchedule([...schedule, emptyRaceFromTrack(track)]);
  };

  const trackOptions = [...new Set(trackPool.map((t) => t.name))].sort();

  return (
    <div className="box">
      <div className="box-title">SCHEDULE ({schedule.length} RACES)</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Reorder, rename, remove, or swap the track for any race. Replacing a track fills in its
        type/length/laps automatically — edit the race name afterward if you'd like something custom.
      </p>
      <div className="table-scroll" style={{ marginBottom: '0.75rem' }}>
        <SortTable>
          <thead><tr><th>#</th><th>Race Name</th><th>Track</th><th>Type</th><th>Laps</th><th></th></tr></thead>
          <tbody>
            {schedule.map((race, i) => (
              <tr key={i}>
                <td>{i + 1}</td>
                <td><input type="text" value={race.race_name || ''} style={{ width: '10rem' }} onChange={(e) => patchAt(i, { race_name: e.target.value })} /></td>
                <td>
                  <select value={race.name} style={{ width: '8.75rem' }} onChange={(e) => replaceTrack(i, e.target.value)}>
                    {trackOptions.map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </td>
                <td className="muted">{(race.type || '').replace('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase())}</td>
                <td><input type="number" min={40} max={600} value={race.laps} style={{ width: '4.375rem' }} onChange={(e) => patchAt(i, { laps: parseInt(e.target.value, 10) || 0 })} /></td>
                <td style={{ whiteSpace: 'nowrap' }}>
                  <button className="nav-btn" style={{ padding: '2px 8px' }} disabled={i === 0} onClick={() => move(i, -1)}>▲</button>
                  <button className="nav-btn" style={{ padding: '2px 8px' }} disabled={i === schedule.length - 1} onClick={() => move(i, 1)}>▼</button>
                  <button className="cta danger" style={{ padding: '2px 8px' }} onClick={() => removeAt(i)}>✕</button>
                </td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div className="section-heading">ADD A RACE</div>
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        <select value={addTrack} onChange={(e) => setAddTrack(e.target.value)} style={{ flex: 1, minWidth: '11.25rem' }}>
          <option value="">Select track...</option>
          {trackOptions.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <button className="cta secondary" onClick={addRace} disabled={!addTrack}>ADD RACE</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Points & Chase tab
// ---------------------------------------------------------------------------

const FORMAT_LABELS = {
  chase: 'CHASE',
  full_season: 'FULL SEASON CHAMPIONSHIP',
  playoffs: 'PLAYOFFS (2017–2025 FORMAT)',
};

function PointsTab({ pointsSystem, setPointsSystem, stagePointsSystem, setStagePointsSystem, chaseFieldSize, setChaseFieldSize, raceFieldSize, setRaceFieldSize, championshipFormat, setChampionshipFormat, charterSystemEnabled, setCharterSystemEnabled, sillySeasonEnabled, setSillySeasonEnabled, stagesEnabled, setStagesEnabled }) {
  const patchPoint = (i, val) => {
    const next = [...pointsSystem];
    next[i] = parseInt(val, 10) || 0;
    setPointsSystem(next);
  };
  const patchStage = (i, val) => {
    const next = [...stagePointsSystem];
    next[i] = parseInt(val, 10) || 0;
    setStagePointsSystem(next);
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">CHARTER SYSTEM</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${charterSystemEnabled ? ' active' : ''}`} onClick={() => setCharterSystemEnabled(true)}>ON</button>
          <button className={`nav-btn${!charterSystemEnabled ? ' active' : ''}`} onClick={() => setCharterSystemEnabled(false)}>OFF</button>
        </div>
        {charterSystemEnabled ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Chartered cars are guaranteed a starting spot every race. Teams buy and sell charters, and a new
            team entering the series has to purchase one from an existing owner.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            No charters at all — cars are simply full-time or part-time. The fastest 35 qualifiers lock into
            the race on speed alone; any remaining spots go to whichever drivers weren't already in that top 35,
            ranked by current points standing. A new team entering the series just starts racing, with no
            charter to buy.
          </p>
        )}
      </div>

      <div className="box">
        <div className="box-title">SILLY SEASON</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${sillySeasonEnabled ? ' active' : ''}`} onClick={() => setSillySeasonEnabled(true)}>ON</button>
          <button className={`nav-btn${!sillySeasonEnabled ? ' active' : ''}`} onClick={() => setSillySeasonEnabled(false)}>OFF</button>
        </div>
        {sillySeasonEnabled ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Each offseason, the AI decides driver movement, prospect promotions and affiliations, manufacturer
            changes, the charter market, and team closures/new entries — same as it always has.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            None of that happens automatically. Age-ups, contract-year countdowns, already-committed
            retirements, and contract expirations still occur, but nobody gets moved, signed, promoted, or
            reassigned by the AI. Instead of "Run Silly Season," the Offseason page shows "Customize Silly
            Season" — completing the offseason and handing control to you, with the Editor's tools to make
            whatever roster changes you want.
          </p>
        )}
      </div>

      <div className="box">
        <div className="box-title">STAGES</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${stagesEnabled ? ' active' : ''}`} onClick={() => setStagesEnabled(true)}>ON</button>
          <button className={`nav-btn${!stagesEnabled ? ' active' : ''}`} onClick={() => setStagesEnabled(false)}>OFF</button>
        </div>
        {stagesEnabled ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Every race is split into two scored stages, with bonus points and a stage-win credit (the Stages column) for each stage
            winner, same as real NASCAR's current format.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            No stages at all — races run start to finish with no stage breaks, no stage bonus points, and no
            stage-win credit. Stage results and columns disappear from race recaps and standings.
          </p>
        )}
      </div>

      <div className="box">
        <div className="box-title">CHAMPIONSHIP FORMAT</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem', flexWrap: 'wrap' }}>
          {Object.entries(FORMAT_LABELS).map(([key, label]) => (
            <button key={key} className={`nav-btn${championshipFormat === key ? ' active' : ''}`}
              onClick={() => setChampionshipFormat(key)}>
              {label}
            </button>
          ))}
        </div>
        {championshipFormat === 'chase' && (
          <p className="muted" style={{ marginTop: 0 }}>
            Top drivers make a playoff field that races for points over the final stretch of the season — the
            highest point total when it ends wins.
          </p>
        )}
        {championshipFormat === 'full_season' && (
          <p className="muted" style={{ marginTop: 0 }}>
            No playoff at all — the champion is simply whoever leads points after the final race of the year.
          </p>
        )}
        {championshipFormat === 'playoffs' && (
          <p className="muted" style={{ marginTop: 0 }}>
            The real 2017-2025 NASCAR format: the playoff field is cut in three elimination rounds, then the
            final four drivers race head-to-head in the last race of the season — whoever finishes best among
            them wins the title outright, regardless of points.
          </p>
        )}
        {championshipFormat !== 'full_season' && (
          <>
            <div className="section-heading">CHASE / PLAYOFF FIELD SIZE</div>
            <p className="muted" style={{ marginTop: 0 }}>How many drivers make the Chase/Playoff field after the regular season.</p>
            <input type="number" min={4} max={40} value={chaseFieldSize}
              onChange={(e) => setChaseFieldSize(parseInt(e.target.value, 10) || 16)} style={{ width: '6.25rem' }} />
          </>
        )}
      </div>

      <div className="box">
        <div className="box-title">RACE FIELD SIZE</div>
        <p className="muted" style={{ marginTop: 0 }}>How many cars start each points race.</p>
        <input type="number" min={20} max={43} value={raceFieldSize}
          onChange={(e) => setRaceFieldSize(parseInt(e.target.value, 10) || 40)} style={{ width: '6.25rem' }} />
      </div>

      <div className="box">
        <div className="box-title">RACE FINISH POINTS PAYOUT</div>
        <p className="muted" style={{ marginTop: 0 }}>Points awarded by finishing position (1st through {pointsSystem.length}th).</p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(70px, 1fr))', gap: '0.375rem' }}>
          {pointsSystem.map((pts, i) => (
            <label key={i} style={{ fontSize: '0.95rem', textAlign: 'center' }}>
              P{i + 1}<br />
              <input type="number" min={0} max={200} value={pts} style={{ width: '100%' }} onChange={(e) => patchPoint(i, e.target.value)} />
            </label>
          ))}
        </div>
      </div>

      {stagesEnabled && (
        <div className="box">
          <div className="box-title">STAGE BONUS POINTS</div>
          <p className="muted" style={{ marginTop: 0 }}>Bonus points for the top {stagePointsSystem.length} finishers in each of the race's first two stages.</p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(70px, 1fr))', gap: '0.375rem' }}>
            {stagePointsSystem.map((pts, i) => (
              <label key={i} style={{ fontSize: '0.95rem', textAlign: 'center' }}>
                P{i + 1}<br />
                <input type="number" min={0} max={50} value={pts} style={{ width: '100%' }} onChange={(e) => patchStage(i, e.target.value)} />
              </label>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Top-level Customize League screen
// ---------------------------------------------------------------------------

export default function CustomizeLeaguePage({ onStart, onCancel, starting, startError }) {
  const { data: defaults, error: loadError, loading, refetch } = useApiData(() => api.leagueDefaults(), []);
  const [tab, setTab] = useState('Settings');
  const [settings, setSettings] = useState({ schedule_length: 36, schedule_style: 'default', parity: 'default', start_year: 2027, real_history: true });
  const [teams, setTeams] = useState(null);
  const [drivers, setDrivers] = useState(null);
  const [schedule, setSchedule] = useState(null);
  const [trackPool, setTrackPool] = useState([]);
  const [pointsSystem, setPointsSystem] = useState(null);
  const [stagePointsSystem, setStagePointsSystem] = useState(null);
  const [chaseFieldSize, setChaseFieldSize] = useState(16);
  const [raceFieldSize, setRaceFieldSize] = useState(40);
  const [championshipFormat, setChampionshipFormat] = useState('chase');
  const chaseEnabled = championshipFormat !== 'full_season';
  const [charterSystemEnabled, setCharterSystemEnabled] = useState(true);
  const [sillySeasonEnabled, setSillySeasonEnabled] = useState(true);
  const [stagesEnabled, setStagesEnabled] = useState(true);
  const [importMessage, setImportMessage] = useState(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    if (defaults && teams === null) {
      setTeams(defaults.teams);
      setDrivers(defaults.drivers);
      setSchedule(defaults.schedule);
      setTrackPool(defaults.track_pool || []);
      setPointsSystem(defaults.points_system);
      setStagePointsSystem(defaults.stage_points_system);
      setChaseFieldSize(defaults.chase_field_size || 16);
      setRaceFieldSize(defaults.race_field_size || 40);
    }
  }, [defaults, teams]);

  if (loading || teams === null) return <Loading label="LOADING CUSTOMIZATION..." />;
  if (loadError) return <ErrorBox error={loadError} onRetry={refetch} />;

  const resetSchedule = (n) => {
    // Client-side approximation: slice/repeat the full default schedule to
    // the chosen length. The backend regenerates the real thing at league
    // creation time if this exact array isn't further hand-edited; once the
    // user touches Schedule tab, this array (custom_schedule) is what wins.
    const base = defaults.schedule;
    setSchedule(base.slice(0, n));
  };

  const driverNames = drivers.map((d) => d.name);

  const buildExportBundle = () => ({
    format: 'nmanager_custom_league',
    version: 1,
    settings: { real_history: settings.real_history, start_year: settings.start_year, parity: settings.parity, chase_enabled: chaseEnabled, championship_format: championshipFormat, charter_system_enabled: charterSystemEnabled, silly_season_enabled: sillySeasonEnabled, stages_enabled: stagesEnabled },
    custom_teams: teams,
    custom_drivers: drivers,
    custom_schedule: schedule,
    points_system: pointsSystem,
    stage_points_system: stagePointsSystem,
    chase_field_size: chaseFieldSize,
    race_field_size: raceFieldSize,
  });

  const handleExport = () => {
    downloadJson(`nmanager-custom-league-${Date.now()}.json`, buildExportBundle());
  };

  const handleImportClick = () => fileInputRef.current?.click();

  const handleImportFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setImportMessage(null);
    try {
      const text = await file.text();
      const bundle = JSON.parse(text);
      if (Array.isArray(bundle.custom_teams)) setTeams(bundle.custom_teams);
      if (Array.isArray(bundle.custom_drivers)) setDrivers(bundle.custom_drivers);
      if (Array.isArray(bundle.custom_schedule)) setSchedule(bundle.custom_schedule);
      if (Array.isArray(bundle.points_system)) setPointsSystem(bundle.points_system);
      if (Array.isArray(bundle.stage_points_system)) setStagePointsSystem(bundle.stage_points_system);
      if (typeof bundle.chase_field_size === 'number') setChaseFieldSize(bundle.chase_field_size);
      if (typeof bundle.race_field_size === 'number') setRaceFieldSize(bundle.race_field_size);
      if (bundle.settings) {
        setSettings((s) => ({ ...s, start_year: bundle.settings.start_year || s.start_year, parity: bundle.settings.parity || s.parity, real_history: bundle.settings.real_history !== false }));
        if (typeof bundle.settings.championship_format === 'string') {
          setChampionshipFormat(bundle.settings.championship_format);
        } else if (typeof bundle.settings.chase_enabled === 'boolean') {
          // Older export files only ever had the on/off boolean -- map it
          // onto the new three-way format for backward compatibility.
          setChampionshipFormat(bundle.settings.chase_enabled ? 'chase' : 'full_season');
        }
        if (typeof bundle.settings.charter_system_enabled === 'boolean') {
          setCharterSystemEnabled(bundle.settings.charter_system_enabled);
        }
        if (typeof bundle.settings.silly_season_enabled === 'boolean') {
          setSillySeasonEnabled(bundle.settings.silly_season_enabled);
        }
      }
      setImportMessage('Imported custom league file. Review the tabs, then start the league.');
    } catch (err) {
      setImportMessage('Could not read that file — make sure it\u2019s a league export from this game.');
    }
  };

  const handleStart = () => {
    onStart({
      start_year: settings.start_year,
      parity: settings.parity,
      real_history: settings.real_history,
      chase_enabled: chaseEnabled,
      championship_format: championshipFormat,
      custom_teams: teams,
      custom_drivers: drivers,
      custom_schedule: schedule,
      points_system: pointsSystem,
      stage_points_system: stagePointsSystem,
      chase_field_size: chaseFieldSize,
      race_field_size: raceFieldSize,
      charter_system_enabled: charterSystemEnabled,
      silly_season_enabled: sillySeasonEnabled,
      stages_enabled: stagesEnabled,
    });
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">CUSTOMIZE LEAGUE</div>
        <p className="muted" style={{ marginTop: 0 }}>
          Fully edit teams, drivers, the schedule, and the points system before starting. Export
          your setup to share it, or import one someone else made.
        </p>
        {importMessage && <p style={{ color: 'var(--green)' }}>{importMessage}</p>}
        <input ref={fileInputRef} type="file" accept="application/json" style={{ display: 'none' }} onChange={handleImportFile} />
        <div className="cta-row">
          <button className="cta secondary" onClick={handleExport}>EXPORT CUSTOM LEAGUE</button>
          <button className="cta secondary" onClick={handleImportClick}>IMPORT CUSTOM LEAGUE</button>
        </div>
      </div>

      <div className="nav-row">
        {TABS.map((t) => (
          <button key={t} className={'nav-btn' + (tab === t ? ' active' : '')} onClick={() => setTab(t)}>{t.toUpperCase()}</button>
        ))}
      </div>

      {tab === 'Settings' && <SettingsTab settings={settings} setSettings={setSettings} onResetSchedule={resetSchedule} />}
      {tab === 'Teams' && <TeamsTab teams={teams} setTeams={setTeams} driverNames={driverNames} charterSystemEnabled={charterSystemEnabled} />}
      {tab === 'Drivers' && <DriversTab drivers={drivers} setDrivers={setDrivers} />}
      {tab === 'Schedule' && <ScheduleTab schedule={schedule} setSchedule={setSchedule} trackPool={trackPool} />}
      {tab === 'Points & Chase' && (
        <PointsTab
          pointsSystem={pointsSystem} setPointsSystem={setPointsSystem}
          stagePointsSystem={stagePointsSystem} setStagePointsSystem={setStagePointsSystem}
          chaseFieldSize={chaseFieldSize} setChaseFieldSize={setChaseFieldSize}
          raceFieldSize={raceFieldSize} setRaceFieldSize={setRaceFieldSize}
          championshipFormat={championshipFormat} setChampionshipFormat={setChampionshipFormat}
          charterSystemEnabled={charterSystemEnabled} setCharterSystemEnabled={setCharterSystemEnabled}
          sillySeasonEnabled={sillySeasonEnabled} setSillySeasonEnabled={setSillySeasonEnabled}
          stagesEnabled={stagesEnabled} setStagesEnabled={setStagesEnabled}
        />
      )}

      <ErrorBox error={startError} onRetry={handleStart} />
      <div className="cta-row">
        <button className="cta" onClick={handleStart} disabled={starting}>
          {starting ? 'STARTING...' : 'START CUSTOM LEAGUE'}
        </button>
        <button className="cta secondary" onClick={onCancel} disabled={starting}>CANCEL</button>
      </div>
    </div>
  );
}
