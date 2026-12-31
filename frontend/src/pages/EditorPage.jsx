import { TrackOutline, outlineFromFile } from '../components/TrackOutline';
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import { useApiData, useSeriesInfo, seriesName } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import ConfirmDialog, { isConfirmSkipped } from '../components/ConfirmDialog';
import { NumberColorPicker } from './MyTeamPage';
import { numberOr } from '../format';
import ThrowbackLab from './ThrowbackLab';
import SortTable from '../components/SortTable';

const RANDOMIZE_RATINGS_SKIP_KEY = 'nmanager_skip_randomize_ratings_confirm';

const TABS = ['Drivers', 'Teams', 'Manufacturers', 'Schedule', 'Tracks', 'Silly Season', 'Throwback Lab'];
const MANUFACTURERS = ['Chevrolet', 'Ford', 'Toyota', 'Honda', 'Nissan', 'Subaru', 'Dodge', 'BMW', 'Audi', 'Kia', 'Mazda', 'Volkswagen', 'Acura', 'Volvo', 'Hyundai', 'Cadillac', 'Lexus', 'Porsche', 'Mercedes-Benz', 'Genesis', 'Infiniti', 'Alfa Romeo', 'Aston Martin', 'Jaguar', 'Geely', 'Mahindra'];
// The league's makes (Editor > Manufacturers can rename or add them).
let makeNamesCache = MANUFACTURERS;
function useMakeNames(current) {
  const [names, setNames] = useState(makeNamesCache);
  useEffect(() => {
    api.editorManufacturers().then((d) => {
      makeNamesCache = (d?.manufacturers || []).map((m) => m.name);
      setNames(makeNamesCache);
    }).catch(() => {});
  }, []);
  return current && !names.includes(current) ? [current, ...names] : names;
}

export const DRIVER_STATS = [
  { key: 'skill', label: 'Skill', min: 40, max: 99 },
  { key: 'consistency', label: 'Consistency', min: 40, max: 99 },
  { key: 'aggression', label: 'Aggression', min: 40, max: 99 },
  { key: 'intermediate', label: 'Intermediate', min: 40, max: 120 },
  { key: 'short_track', label: 'Short Track', min: 40, max: 120 },
  { key: 'superspeedway', label: 'Superspeedway', min: 40, max: 120 },
  { key: 'road_course', label: 'Road Course', min: 40, max: 150 },
];

// Personality ratings, 0-5 (3 is average).
export const PERSONALITY_LEVELS = ['None', 'Very Low', 'Low', 'Average', 'High', 'Very High'];
const PERSONALITY_FIELDS = [
  ['popularity', 'Popularity'], ['leadership', 'Leadership'], ['work_ethic', 'Work Ethic'],
  ['loyalty', 'Loyalty'], ['technical', 'Technical Knowledge'], ['adaptability', 'Adaptability'],
];

export function PersonalityFields({ values, setEdits }) {
  return (
    <>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>PERSONALITY</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
        {PERSONALITY_FIELDS.map(([key, label]) => (
          <label key={key} style={{ fontSize: '1.0rem' }}>
            {label}:<br />
            <select value={values[key] ?? 3} style={{ width: '100%' }}
              onChange={(e) => { const v = Number(e.target.value); setEdits((p) => ({ ...p, [key]: v })); }}>
              {PERSONALITY_LEVELS.map((name, i) => <option key={name} value={i}>{i} - {name}</option>)}
            </select>
          </label>
        ))}
      </div>
    </>
  );
}

// Small built-in fallback, used only if the /api/editor/name-lists fetch
// hasn't resolved yet (or fails) -- normally overridden by the real,
// much larger pool generate_prospects() actually draws from (see
// api_editor_name_lists()), so a manually randomized name has the same
// variety as a genuinely freshly generated prospect.
const FALLBACK_MALE_FIRST_NAMES = ['Aaron', 'Blake', 'Caleb', 'Dalton', 'Ethan', 'Gavin', 'Hunter', 'Isaac', 'Jaxon', 'Kyle', 'Logan', 'Mason', 'Nolan', 'Owen', 'Parker', 'Riley', 'Sawyer', 'Tanner', 'Wyatt', 'Zane'];
const FALLBACK_FEMALE_FIRST_NAMES = ['Ava', 'Brooke', 'Chloe', 'Delaney', 'Ella', 'Faith', 'Grace', 'Harper', 'Isla', 'Jenna', 'Kylie', 'Lauren', 'Mia', 'Natalie', 'Olivia', 'Paige', 'Quinn', 'Reagan', 'Sadie', 'Zoe'];
const FALLBACK_LAST_NAMES = ['Anderson', 'Bailey', 'Carter', 'Dawson', 'Ellison', 'Foster', 'Gibson', 'Hartley', 'Ingram', 'Jennings', 'Kessler', 'Lambert', 'Mercer', 'Nichols', 'Osborn', 'Pierce', 'Quinlan', 'Reeves', 'Sinclair', 'Turner', 'Underwood', 'Vance', 'Whitfield', 'Yates'];

// Rerolls a driver's name -- picks a first name matching the gender
// currently selected in the edit form (falling back to the driver's
// existing gender, then male) so it stays consistent with the Gender field
// right below it, plus a random last name. Never touches ratings/family/
// anything else, only setEdits' new_name key. nameLists (from
// api.editorNameLists()) should be the real generation pool; falls back to
// a small built-in list only if that hasn't loaded yet.
// Free text that follows "[Winner] celebrates the win" in the Race Events
// pop-up. Shared by the Editor and the driver pop-up's editor.
const US_STATES = [
  'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware',
  'District of Columbia', 'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas',
  'Kentucky', 'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi',
  'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico', 'New York',
  'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon', 'Pennsylvania', 'Rhode Island',
  'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia', 'Washington',
  'West Virginia', 'Wisconsin', 'Wyoming',
];
const OUTSIDE_US = '__outside_us__';

/**
 * A driver's home: a US state ("State, USA"), or a country for anyone
 * from outside the US. Saved as the "home" edit.
 */
export function HomeField({ initialValue, setEdits, field = 'home', title = 'HOME', placeholder = 'Country (e.g. Canada)' }) {
  const initial = String(initialValue || '');
  const initialState = initial.endsWith(', USA') ? initial.slice(0, -5) : '';
  const [state, setState] = useState(initialState || (initial ? OUTSIDE_US : ''));
  const [country, setCountry] = useState(initialState ? '' : initial);
  const update = (nextState, nextCountry) => {
    setState(nextState);
    setCountry(nextCountry);
    const home = nextState === OUTSIDE_US ? nextCountry.trim() : nextState ? `${nextState}, USA` : '';
    if (nextState === OUTSIDE_US && !home) return;  // wait for a country
    setEdits((p) => ({ ...p, [field]: home }));
  };
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      {title && <div className="section-heading" style={{ fontSize: '1.1rem' }}>{title}</div>}
      <select value={state} style={{ width: '100%' }} onChange={(e) => update(e.target.value, country)}>
        <option value="">Select a state...</option>
        {US_STATES.map((name) => <option key={name} value={name}>{name}</option>)}
        <option value={OUTSIDE_US}>Outside the US...</option>
      </select>
      {state === OUTSIDE_US && (
        <input type="text" value={country} placeholder={placeholder} style={{ width: '100%', marginTop: '0.375rem' }}
          onChange={(e) => update(OUTSIDE_US, e.target.value)} />
      )}
    </div>
  );
}

export function SignatureCelebrationField({ initialValue, setEdits }) {
  const [help, setHelp] = useState(false);
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        SIGNATURE CELEBRATION
        <button
          type="button"
          className="help-dot"
          aria-label="What is a signature celebration?"
          title="Whatever you type here comes after '[Winner] celebrates the win' in the Race Events."
          onClick={() => setHelp((h) => !h)}
        >?</button>
      </div>
      {help && (
        <p className="muted" style={{ fontSize: '0.9rem', margin: '0 0 0.35rem' }}>
          Whatever you type here comes after "[Winner] celebrates the win" in the Race Events every time this
          driver wins. For example, "by climbing the fence." Leave it blank for no signature celebration.
        </p>
      )}
      <input type="text" defaultValue={initialValue || ''} placeholder="e.g. by climbing the fence."
        style={{ width: '100%' }}
        onChange={(e) => setEdits((p) => ({ ...p, signature_celebration: e.target.value }))} />
    </div>
  );
}

// The names for a driver's home: their country's (from "Region, Country"
// or "Country"), else the American lists.
function countryNamePool(nameLists, home) {
  const text = String(home || '').trim();
  if (!text || text.endsWith(', USA')) return null;
  const parts = text.split(', ');
  const country = parts[parts.length - 1];
  const entry = nameLists?.countries?.[country];
  if (!entry) return null;
  const region = parts.length > 1 ? parts[0] : null;
  if (entry.alt) {
    const useAlt = region ? entry.alt_regions.includes(region) : Math.random() < (entry.alt_share || 0);
    if (useAlt) return entry.alt;
  }
  return entry;
}

export function randomizeDriverName(setEdits, gender, nameLists, home) {
  const pool = countryNamePool(nameLists, home);
  const maleNames = pool?.male?.length ? pool.male : nameLists?.male_first_names?.length ? nameLists.male_first_names : FALLBACK_MALE_FIRST_NAMES;
  const femaleNames = pool?.female?.length ? pool.female : nameLists?.female_first_names?.length ? nameLists.female_first_names : FALLBACK_FEMALE_FIRST_NAMES;
  const lastNames = pool
    ? ((gender === 'female' ? pool.female_last : pool.last) || pool.last)
    : (nameLists?.last_names?.length ? nameLists.last_names : FALLBACK_LAST_NAMES);
  const firstNames = gender === 'female' ? femaleNames : maleNames;
  const usedNames = new Set(nameLists?.used_names || []);

  // Retry until landing on a name nobody else currently has (active
  // driver, prospect, retired driver, or anyone with historical stats --
  // see api_editor_name_lists()) -- two different drivers ending up with
  // the same name would be confusing everywhere names are shown (news,
  // standings, family links, etc). The pool is tens of thousands of
  // combinations, so a collision on the first try is already rare; this
  // just guarantees it never happens. Capped so a pathologically
  // exhausted pool can't hang the button -- falls back to whatever the
  // last attempt produced.
  let name;
  for (let attempt = 0; attempt < 200; attempt++) {
    const first = firstNames[Math.floor(Math.random() * firstNames.length)];
    const last = lastNames[Math.floor(Math.random() * lastNames.length)];
    name = `${first} ${last}`;
    if (!usedNames.has(name)) break;
  }
  setEdits((p) => ({ ...p, new_name: name }));
}

// Rerolls a driver's ratings from scratch. Mirrors the backend's own
// generate_prospects() spread (skill +/- 10-15 for most tracks, +/- 20-25
// for road course, clamped 60-120/60-150) so a "randomized" driver feels
// like a freshly generated one rather than following different rules.
export function randomizeDriverRatings(setEdits) {
  const randInt = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min;
  const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
  const skill = randInt(40, 99);
  setEdits((p) => ({
    ...p,
    skill,
    consistency: randInt(40, 99),
    aggression: randInt(40, 99),
    intermediate: clamp(skill + randInt(-10, 15), 60, 120),
    short_track: clamp(skill + randInt(-10, 15), 60, 120),
    superspeedway: clamp(skill + randInt(-10, 15), 60, 120),
    road_course: clamp(skill + randInt(-20, 25), 60, 150),
  }));
}

// The series a driver races (Editor + driver card). Cup is by a seat (Move
// to Team / Promote); picking another series for a Cup driver frees his seat.
export function SeriesField({ currentKey, isPlayer, setEdits }) {
  const series = useSeriesInfo();
  const options = (series.info?.series || []).filter((row) => row.editor_pick);
  const [value, setValue] = useState(currentKey || '');
  if (isPlayer || !options.length) return null;
  const known = options.some((o) => o.key === currentKey) || currentKey === 'cup';
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>SERIES</div>
      <select value={value} style={{ width: '100%' }}
        onChange={(e) => {
          setValue(e.target.value);
          setEdits((p) => {
            const next = { ...p };
            if (e.target.value && e.target.value !== currentKey) next.series = e.target.value;
            else delete next.series;
            return next;
          });
        }}>
        {currentKey === 'cup' && <option value="cup">{seriesName('cup')}</option>}
        {!known && <option value={currentKey || ''}>{currentKey ? series.name(currentKey) : '—'}</option>}
        {options.map((o) => <option key={o.key} value={o.key}>{o.name}</option>)}
      </select>
      {currentKey === 'cup' && value && value !== 'cup' && (
        <p className="muted" style={{ fontSize: '0.9rem', margin: '0.25rem 0 0' }}>
          Saving takes this driver out of their Cup seat and makes them a free agent racing there.
        </p>
      )}
    </div>
  );
}

function DriverRow({ driver, teams, nameLists, onRefresh }) {
  const [expanded, setExpanded] = useState(false);
  const [edits, setEdits] = useState({});
  const [moveTeam, setMoveTeam] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [showRandomizeConfirm, setShowRandomizeConfirm] = useState(false);
  const merged = { ...driver, ...edits };

  const act = async (fn) => {
    setBusy(true); setError(null); setSuccess(null);
    try { await fn(); setSuccess('Saved.'); onRefresh(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); }
    finally { setBusy(false); }
  };

  const handleRandomizeRatingsClick = () => {
    if (isConfirmSkipped(RANDOMIZE_RATINGS_SKIP_KEY)) {
      randomizeDriverRatings(setEdits);
    } else {
      setShowRandomizeConfirm(true);
    }
  };

  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', cursor: 'pointer' }} onClick={() => setExpanded(!expanded)}>
        {driver.is_prospect
          ? <span className="tag">{driver.prospect_label === false ? (driver.series_label || 'DRIVER').toUpperCase() : 'PROSPECT'}</span>
          : <span className="pos-num">#{driver.number}</span>}
        <span style={{ flex: 1 }}><strong>{driver.name}</strong> <span className="muted">{driver.team}</span></span>
        <span className="muted" style={{ fontSize: '1.0rem' }}>Skill {driver.skill}</span>
        <span className="nav-btn" style={{ padding: '2px 8px', fontSize: '1.2rem' }}>{expanded ? '▲' : '▼'}</span>
      </div>
      {expanded && (
        <div style={{ marginTop: '0.625rem', padding: '0 8px' }}>
          {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
          {success && <p style={{ color: 'var(--green)', margin: '4px 0' }}>{success}</p>}
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>RENAME</div>
          <input type="text" value={merged.new_name ?? driver.name} style={{ width: '100%', marginBottom: '0.375rem' }}
            onChange={(e) => setEdits((p) => ({ ...p, new_name: e.target.value }))} />
          <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
            <button className="cta secondary" style={{ fontSize: '0.85rem', padding: '2px 8px' }}
              onClick={() => randomizeDriverName(setEdits, merged.gender || 'male', nameLists, merged.home)}>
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
            onConfirm={() => { randomizeDriverRatings(setEdits); setShowRandomizeConfirm(false); }}
            onCancel={() => setShowRandomizeConfirm(false)}
          />
          {driver.is_prospect && (
            <>
              <div className="section-heading" style={{ fontSize: '1.1rem' }}>AFFILIATE TEAM</div>
              <input type="text" defaultValue={driver.team} placeholder="Lower-series team (free text)"
                style={{ width: '100%', marginBottom: '0.5rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, team: e.target.value }))} />
              <div className="section-heading" style={{ fontSize: '1.1rem' }}>PROMOTE TO CUP</div>
              <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.5rem' }}>
                <select value={moveTeam} onChange={(e) => setMoveTeam(e.target.value)} style={{ flex: 1 }}>
                  <option value="">Select team...</option>
                  {teams.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
                </select>
                <button className="cta secondary"
                  onClick={() => { if (moveTeam) act(() => api.editorPromoteProspect(driver.name, moveTeam)); }}
                  disabled={!moveTeam || busy}>
                  PROMOTE
                </button>
              </div>
            </>
          )}
          {!driver.is_retired && (
            <SeriesField currentKey={driver.series_key} isPlayer={driver.is_player} setEdits={setEdits} />
          )}
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>GENDER</div>
          <select defaultValue={driver.gender || 'male'} style={{ width: '100%', marginBottom: '0.5rem' }}
            onChange={(e) => setEdits((p) => ({ ...p, gender: e.target.value }))}>
            <option value="male">Male</option>
            <option value="female">Female</option>
          </select>
          <HomeField initialValue={driver.home} setEdits={setEdits} />
          <SignatureCelebrationField initialValue={driver.signature_celebration} setEdits={setEdits} />
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>RATINGS</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
            {DRIVER_STATS.map(({ key, label, min, max }) => (
              <label key={key} style={{ fontSize: '1.0rem' }}>
                {label}: <input type="number" min={min} max={max} value={merged[key] ?? 70}
                  style={{ width: '3.75rem' }}
                  onChange={(e) => setEdits((p) => ({ ...p, [key]: e.target.value }))} />
              </label>
            ))}
            <label style={{ fontSize: '1.0rem' }}>
              {driver.is_prospect ? 'Development Yrs' : 'Contract Yrs'}: <input type="number" min={0} max={5} value={merged.contract_years ?? 1}
                style={{ width: '3.75rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, contract_years: e.target.value }))} />
            </label>
            <label style={{ fontSize: '1.0rem' }}>
              Age: <input type="number" min={16} max={60} value={merged.age ?? 25}
                style={{ width: '3.75rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, age: e.target.value }))} />
            </label>
          </div>
          {!driver.is_retired && <PersonalityFields values={merged} setEdits={setEdits} />}
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>FAMILY</div>
          <div style={{ marginBottom: '0.5rem' }}>
            <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.25rem' }}>
              Parent(s): <input type="text" defaultValue={driver.father || ''} placeholder="Driver name, or blank for none"
                style={{ width: '13.75rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, father: e.target.value }))} />
            </label>
            <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.25rem' }}>
              Sibling(s): <input type="text" defaultValue={(driver.brothers || []).join(', ')} placeholder="Comma-separated driver names"
                style={{ width: '20rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, brothers: e.target.value }))} />
            </label>
            {driver.sons && driver.sons.length > 0 && (
              <p className="muted" style={{ fontSize: '0.9rem', margin: '4px 0 0' }}>
                Sons: {driver.sons.join(', ')} <span style={{ fontStyle: 'italic' }}>(set via that driver's own Parent(s) field)</span>
              </p>
            )}
          </div>
          {driver.lower_series && (
            <>
              <div className="section-heading" style={{ fontSize: '1.1rem' }}>
                {driver.lower_series.toUpperCase()} CAR NUMBER
              </div>
              <p className="muted" style={{ fontSize: '0.9rem', marginTop: 0 }}>
                Leave blank to use their real-world number (if known) or an auto-assigned one.
              </p>
              <input type="text" inputMode="numeric" defaultValue={driver.lower_series_number ?? ''}
                placeholder="e.g. 07" style={{ width: '6.25rem', marginBottom: '0.5rem' }}
                onChange={(e) => setEdits((p) => ({ ...p, lower_series_number: e.target.value }))} />
              <NumberColorPicker
                carNumber={numberOr(merged.lower_series_number, numberOr(driver.lower_series_number, '45'))}
                colors={merged.lower_series_number_colors || driver.lower_series_number_colors}
                onChange={(preset) => setEdits((p) => ({ ...p, lower_series_number_colors: preset }))}
              />
            </>
          )}
          <div className="cta-row" style={{ marginBottom: '0.5rem' }}>
            <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driver.name, edits))} disabled={busy}>SAVE CHANGES</button>
          </div>
          {driver.is_retired && (
            <div className="cta-row">
              <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driver.name, { unretire: true }))} disabled={busy}>
                UNRETIRE
              </button>
            </div>
          )}
          {!driver.is_prospect && !driver.is_retired && (
            <>
              <div className="section-heading" style={{ fontSize: '1.1rem' }}>MOVE TO TEAM</div>
              <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.5rem' }}>
                <select value={moveTeam} onChange={(e) => setMoveTeam(e.target.value)} style={{ flex: 1 }}>
                  <option value="">Select team...</option>
                  {teams.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
                </select>
                <button className="cta secondary" onClick={() => { if (moveTeam) act(() => api.editorMoveDriver(driver.name, moveTeam)); }} disabled={!moveTeam || busy}>MOVE</button>
              </div>
              <div className="cta-row">
                <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driver.name, { make_free_agent: true }))} disabled={busy}>MAKE FREE AGENT</button>
                {!driver.is_player && (
                  <button className="cta danger" onClick={() => act(() => api.editorUpdateDriver(driver.name, { retire: true }))} disabled={busy}>RETIRE</button>
                )}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

let lastDriverGroup = 'cup';

function DriverEditor() {
  const { data: drivers, error, loading, refetch } = useApiData(() => api.editorDrivers(), []);
  const { data: teams } = useApiData(() => api.editorTeams(), []);
  const { data: nameLists } = useApiData(() => api.editorNameLists(), []);
  const [search, setSearch] = useState('');
  const [group, setGroup] = useState(lastDriverGroup);
  const seriesInfo = useSeriesInfo();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  // Split by series: the Cup Series, each other series (the game's order),
  // free agents, prospects and retired drivers.
  const counts = {};
  (drivers || []).forEach((d) => { counts[d.group] = (counts[d.group] || 0) + 1; });
  const seriesOrder = ['cup', ...((seriesInfo.info?.series || []).map((r) => r.key).filter((k) => k !== 'cup'))];
  const groups = [
    ...seriesOrder.filter((k) => counts[k]).map((k) => [k, seriesInfo.name(k)]),
    ...Object.keys(counts).filter((k) => !seriesOrder.includes(k) && !['free_agents', 'prospects', 'retired'].includes(k)).map((k) => [k, seriesInfo.name(k)]),
    ...[['free_agents', 'Free Agents'], ['prospects', 'Prospects'], ['retired', 'Retired']].filter(([k]) => counts[k]),
  ];
  const active = groups.some(([k]) => k === group) ? group : (groups[0]?.[0] || 'cup');
  const q = search.trim().toLowerCase();
  // A search looks through every group.
  const filtered = (drivers || []).filter((d) => (q
    ? d.name.toLowerCase().includes(q) || (d.team || '').toLowerCase().includes(q)
    : d.group === active));
  const label = Object.fromEntries(groups);
  return (
    <div className="box">
      <div className="box-title">DRIVER EDITOR</div>
      <div className="nav-row" style={{ gap: '0.4rem', marginBottom: '0.6rem' }}>
        {groups.map(([k, name]) => (
          <button key={k} className={`nav-btn${!q && active === k ? ' active' : ''}`}
            onClick={() => { lastDriverGroup = k; setGroup(k); setSearch(''); }}>
            {name} <span className="muted" style={{ fontSize: '0.85em' }}>{counts[k]}</span>
          </button>
        ))}
      </div>
      <input type="text" placeholder="Search every driver by name or team..." value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
      {q && <p className="muted" style={{ marginTop: 0 }}>{filtered.length} match{filtered.length === 1 ? '' : 'es'} in every series.</p>}
      {filtered.map((d) => (
        <div key={d.name}>
          {q && <div className="muted" style={{ fontSize: '0.8rem' }}>{label[d.group] || ''}</div>}
          <DriverRow driver={d} teams={teams || []} nameLists={nameLists} onRefresh={refetch} />
        </div>
      ))}
      {!filtered.length && <p className="muted">No drivers here.</p>}
    </div>
  );
}

/**
 * The editable fields for a team (name/short name/rating/manufacturer plus
 * per-seat number/charter/colors) -- shared between the standalone Editor
 * page's TeamRow and TeamCardModal's inline edit panel so the two don't
 * drift out of sync with each other.
 */
// A team's active cars (an inactive seat is just the placeholder for its
// next car, with no driver).
function activeSeats(team) {
  return (team?.seats || []).filter((s) => s.active !== false);
}

// A car number as the backend stores it: "00"/"08" keep the leading zero,
// anything else is its plain integer text.
function numberKey(raw) {
  const text = String(raw ?? '').trim();
  if (/^0\d+$/.test(text)) return text;
  const n = parseInt(text, 10);
  return Number.isNaN(n) ? text : String(n);
}

/**
 * Car numbers a pending team edit would duplicate, as { originalSeatNumber:
 * message } -- another team's active car (or a number one is about to
 * switch to), or another of this team's own cars. The backend runs the same
 * check and refuses the save.
 */
export function carNumberConflicts(team, edits, allTeams) {
  const changed = {};
  (edits?.seat_updates || []).forEach((u) => {
    if (u.new_number !== undefined && String(u.new_number).trim() !== '') changed[String(u.number)] = numberKey(u.new_number);
  });
  if (!Object.keys(changed).length) return {};
  const owners = {};
  (allTeams || []).forEach((t) => {
    if (t.is_closed) return;
    // This week's one-off cars hold their numbers too (this team's included).
    (t.daytona_one_offs || []).forEach((e) => {
      const k = numberKey(e.number); if (!(k in owners)) owners[k] = `the one-off for ${t.name}`;
    });
    if (t.name === team.name) return;
    activeSeats(t).forEach((s) => { const k = numberKey(s.number); if (!(k in owners)) owners[k] = t.name; });
    (t.reserved_numbers || []).forEach((n) => { const k = numberKey(n); if (!(k in owners)) owners[k] = t.name; });
  });
  const conflicts = {};
  const finals = {};
  activeSeats(team).forEach((s) => {
    const current = String(s.number);
    const final = changed[current] ?? numberKey(current);
    if (final in finals) {
      conflicts[current] = `#${final} is also on another of this team's cars.`;
      conflicts[finals[final]] = conflicts[finals[final]] || `#${final} is also on another of this team's cars.`;
    }
    finals[final] = current;
    if (current in changed && final !== numberKey(current) && final in owners) {
      conflicts[current] = `#${final} is already used by ${owners[final]}.`;
    }
  });
  return conflicts;
}

// The team's owners (as shown on its team card): name plus an optional
// "since" year. A driver racing for the team who is added here becomes its
// driver-owner, like ticking Owner on his car.
function TeamOwnersEditor({ team, edits, setEdits }) {
  const owners = edits.owners ?? (team.owners || []).map((o) => ({ name: o.name || '', since: o.since ?? '' }));
  const setOwners = (next) => setEdits((p) => ({ ...p, owners: next }));
  const update = (i, patch) => setOwners(owners.map((o, j) => (j === i ? { ...o, ...patch } : o)));
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>OWNERS</div>
      {owners.length === 0 && <p className="muted" style={{ margin: '0 0 0.375rem' }}>No owners listed.</p>}
      {owners.map((o, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.375rem' }}>
          <input type="text" value={o.name} placeholder="Owner name" style={{ flex: '1 1 12rem', minWidth: 0 }}
            onChange={(e) => update(i, { name: e.target.value })} />
          <label style={{ whiteSpace: 'nowrap' }}>Since:{' '}
            <input type="text" inputMode="numeric" maxLength={4} value={o.since ?? ''} placeholder="—" style={{ width: '4.5rem' }}
              onChange={(e) => update(i, { since: e.target.value.replace(/[^0-9]/g, '') })} /></label>
          <button className="cta secondary" style={{ fontSize: '0.8rem', padding: '2px 8px' }}
            onClick={() => setOwners(owners.filter((_, j) => j !== i))}>REMOVE</button>
        </div>
      ))}
      <button className="cta secondary" style={{ fontSize: '0.85rem', padding: '3px 10px' }}
        onClick={() => setOwners([...owners, { name: '', since: '' }])}>ADD OWNER</button>
    </div>
  );
}

// This season's one-off cars for a team (shown in the one-off race's week,
// before it's run): number and driver for each, up to two.
// Numbers other cars hold, as { number: who } -- what a team's one-off
// number and one-off cars can't use (the backend makes the same checks).
function oneOffTakenNumbers(team, allTeams) {
  const taken = {};
  (allTeams || []).forEach((t) => {
    if (t.is_closed) return;
    activeSeats(t).forEach((s) => { taken[numberKey(s.number)] = t.name === team.name ? 'another of this team’s cars' : t.name; });
    if (t.name !== team.name) {
      (t.reserved_numbers || []).forEach((n) => { taken[numberKey(n)] = taken[numberKey(n)] || t.name; });
      (t.daytona_one_offs || []).forEach((e) => { taken[numberKey(e.number)] = `the one-off for ${t.name}`; });
      if (t.one_off_number != null && t.one_off_number !== '') {
        const k = numberKey(t.one_off_number);
        taken[k] = taken[k] || `${t.name} (its one-off number)`;
      }
    }
  });
  return taken;
}

// Problems with a team's one-off edits: its one-off number, its one-off
// cars' numbers (the first car runs the one-off number), and the car limit.
export function oneOffProblems(team, edits, allTeams) {
  const taken = oneOffTakenNumbers(team, allTeams);
  const own = edits.one_off_number ?? (team.one_off_number != null ? String(team.one_off_number) : '');
  const numberProblem = own && numberKey(own) in taken ? `#${numberKey(own)} is already used by ${taken[numberKey(own)]}.` : null;
  const rows = edits.daytona_one_offs ?? [];
  const seen = own ? { [numberKey(own)]: true } : {};
  const byRow = rows.map((r, i) => {
    if (i === 0 || !r.number) return null;
    const k = numberKey(r.number);
    if (k in taken) return `#${k} is already used by ${taken[k]}.`;
    if (seen[k]) return `#${k} is on another of this team’s one-offs.`;
    seen[k] = true;
    return null;
  });
  const limit = team.max_cars ?? 4;
  const cars = activeSeats(team).length;
  const room = Math.max(0, limit - cars);
  const overLimit = edits.daytona_one_offs && rows.length > 0 && cars + rows.length > limit
    ? `${team.name} has ${cars} car${cars === 1 ? '' : 's'} and teams are capped at ${limit}, so it has room for ${room || 'no'} one-off${room === 1 ? '' : 's'}.`
    : null;
  return { numberProblem, byRow, overLimit, any: !!numberProblem || !!overLimit || byRow.some(Boolean) };
}

// A team's one-off car: the number it always runs (kept year to year
// unless a full-time car takes it), and in the one-off race's week the
// cars it's running, up to two (the first runs the one-off number).
function OneOffEditor({ team, edits, setEdits, allTeams }) {
  const week = Array.isArray(team.daytona_one_offs);
  const { data: pool } = useApiData(() => (week ? api.editorDaytonaOneOffDrivers() : Promise.resolve(null)), [week]);
  const own = edits.one_off_number ?? (team.one_off_number != null ? String(team.one_off_number) : '');
  const rows = edits.daytona_one_offs ?? (team.daytona_one_offs || []).map((e, i) => ({ number: i === 0 ? '' : String(e.number), driver: e.driver }));
  const setRows = (next) => setEdits((p) => ({ ...p, daytona_one_offs: next.map((r, i) => (i === 0 ? { ...r, number: '' } : r)) }));
  const update = (i, patch) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const drivers = pool?.drivers || [];
  const problems = oneOffProblems(team, { ...edits, daytona_one_offs: rows }, allTeams);
  const room = (team.max_cars ?? 4) - activeSeats(team).length;
  const race = pool?.race || 'Daytona 500';
  return (
    <div style={{ marginTop: '0.25rem', marginBottom: '0.5rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>ONE-OFF CAR</div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.25rem' }}>
        <NumberBadge number={own || '?'} size="sm" />
        <label>Car #: <input type="text" inputMode="numeric" pattern="[0-9]*" maxLength={3} value={own} placeholder="Auto"
          style={{ width: '3.75rem' }} onChange={(e) => setEdits((p) => ({ ...p, one_off_number: e.target.value.replace(/[^0-9]/g, '') }))} /></label>
      </div>
      <p className="muted" style={{ margin: '0 0 0.375rem', fontSize: '0.85rem' }}>
        The number this team runs when it enters a one-off. It stays the same each year unless a full-time car takes it.
      </p>
      {problems.numberProblem && (
        <p style={{ color: 'var(--red)', margin: '0 0 0.375rem', fontSize: '0.9rem' }}>{problems.numberProblem} Pick a different number to save.</p>
      )}
      {week && (
        <>
          <div style={{ fontWeight: 600, margin: '0.375rem 0 0.25rem' }}>{race}</div>
          {rows.length === 0 && <p className="muted" style={{ margin: '0 0 0.375rem' }}>No one-off in the {race}.</p>}
          {rows.map((r, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.375rem' }}>
              <NumberBadge number={(i === 0 ? own : r.number) || '?'} size="sm" />
              {i === 0 ? <span className="muted" style={{ fontSize: '0.9rem' }}>One-off #</span> : (
                <label>Car #: <input type="text" inputMode="numeric" pattern="[0-9]*" maxLength={3} value={r.number} placeholder="Auto"
                  style={{ width: '3.75rem' }} onChange={(e) => update(i, { number: e.target.value.replace(/[^0-9]/g, '') })} /></label>
              )}
              <select value={r.driver} style={{ flex: '1 1 12rem', minWidth: 0 }} onChange={(e) => update(i, { driver: e.target.value })}>
                <option value="">Select driver...</option>
                {[...new Set([r.driver, ...drivers].filter(Boolean))].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
              <button className="cta secondary" style={{ fontSize: '0.8rem', padding: '2px 8px' }}
                onClick={() => setRows(rows.filter((_, j) => j !== i))}>REMOVE</button>
              {problems.byRow[i] && (
                <p style={{ color: 'var(--red)', margin: 0, fontSize: '0.9rem', flexBasis: '100%' }}>
                  {problems.byRow[i]} Pick a different number to save.
                </p>
              )}
            </div>
          ))}
          {problems.overLimit && <p style={{ color: 'var(--red)', margin: '0 0 0.375rem', fontSize: '0.9rem' }}>{problems.overLimit}</p>}
          {rows.length === 0 && room <= 0 && (
            <p className="muted" style={{ margin: '0 0 0.375rem', fontSize: '0.9rem' }}>At the {team.max_cars ?? 4}-car limit: no room for a one-off.</p>
          )}
          {rows.length < Math.min(2, Math.max(0, room)) && (
            <button className="cta secondary" style={{ fontSize: '0.85rem', padding: '3px 10px' }}
              onClick={() => setRows([...rows, { number: '', driver: '' }])}>ADD ONE-OFF</button>
          )}
        </>
      )}
    </div>
  );
}

export function TeamEditFields({ team, edits, setEdits, charterSystemEnabled = true, onRemoveCar, allTeams }) {
  const makeNames = useMakeNames(team.manufacturer);
  const conflicts = carNumberConflicts(team, edits, allTeams);
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
        <label style={{ fontSize: '1.0rem' }}>Team Name:<br />
          <input type="text" defaultValue={team.name} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, new_name: e.target.value }))} /></label>
        <label style={{ fontSize: '1.0rem' }}>Short Name:<br />
          <input type="text" defaultValue={team.short_name} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, short_name: e.target.value }))} /></label>
        <label style={{ fontSize: '1.0rem' }}>Car Rating:<br />
          <input type="number" min={40} max={99} defaultValue={team.car_rating} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, car_rating: e.target.value }))} /></label>
        <label style={{ fontSize: '1.0rem' }}>Manufacturer:<br />
          <select defaultValue={team.manufacturer} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, manufacturer: e.target.value }))}>
            {makeNames.map((m) => <option key={m} value={m}>{m}</option>)}
          </select></label>
      </div>
      <TeamOwnersEditor team={team} edits={edits} setEdits={setEdits} />
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>SEATS</div>
      {activeSeats(team).map((seat, i) => {
        const seatEdit = (edits.seat_updates || []).find((u) => String(u.number) === String(seat.number));
        const activeColors = seatEdit?.colors || seat.number_colors;
        const updateSeat = (patch) => {
          const updated = [...(edits.seat_updates || [])];
          const idx = updated.findIndex((u) => String(u.number) === String(seat.number));
          if (idx >= 0) updated[idx] = { ...updated[idx], ...patch };
          else updated.push({ number: seat.number, ...patch });
          setEdits((p) => ({ ...p, seat_updates: updated }));
        };
        return (
          <div key={i} style={{ marginBottom: '0.625rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--panel-light)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '1.1rem', flexWrap: 'wrap' }}>
              <NumberBadge number={seat.number} colors={activeColors} size="sm" />
              <span style={{ flex: 1 }}>{seat.driver || '—'}</span>
              <label>Car #: <input type="text" inputMode="numeric" pattern="[0-9]*" defaultValue={seat.number} style={{ width: '3.75rem' }}
                onChange={(e) => updateSeat({ new_number: e.target.value.replace(/[^0-9]/g, '') })} /></label>
              <label><input type="checkbox" defaultChecked={seat.charter}
                onChange={(e) => updateSeat({ charter: e.target.checked })} /> {charterSystemEnabled ? 'Chartered' : 'Full-Time'}</label>
              <label title={!seat.driver ? 'Empty seats cannot be marked as owner' : undefined}>
                <input type="checkbox" defaultChecked={seat.driver_owner} disabled={!seat.driver}
                  onChange={(e) => updateSeat({ driver_owner: e.target.checked })} /> Owner</label>
              {onRemoveCar && (
                <button className="cta danger" style={{ fontSize: '0.8rem', padding: '2px 8px' }}
                  onClick={() => onRemoveCar(seat.number)}>
                  REMOVE
                </button>
              )}
            </div>
            {conflicts[String(seat.number)] && (
              <p style={{ color: 'var(--red)', margin: '0.25rem 0 0', fontSize: '0.9rem' }}>
                {conflicts[String(seat.number)]} Pick a different number to save.
              </p>
            )}
            <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginTop: '0.375rem', alignItems: 'center' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                Background
                <input type="color" value={activeColors?.bg || '#232845'}
                  onChange={(e) => updateSeat({ colors: { ...activeColors, bg: e.target.value } })} />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                Number
                <input type="color" value={activeColors?.text || '#ffffff'}
                  onChange={(e) => updateSeat({ colors: { ...activeColors, text: e.target.value } })} />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.3125rem', fontSize: '0.85rem' }}>
                Outline
                <input type="color" value={activeColors?.border || '#000000'}
                  onChange={(e) => updateSeat({ colors: { ...activeColors, border: e.target.value } })} />
              </label>
              <NumberBadge number={seat.number} colors={activeColors} size="sm" />
              {seatEdit?.colors && (
                <button className="cta secondary" style={{ fontSize: '0.8rem', padding: '2px 8px' }}
                  onClick={() => updateSeat({ colors: undefined })}>
                  RESET
                </button>
              )}
            </div>
          </div>
        );
      })}
      {!team.is_closed && <OneOffEditor team={team} edits={edits} setEdits={setEdits} allTeams={allTeams} />}
      {'development_car_number' in team && (
        <div style={{ marginTop: '0.25rem' }}>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>DEVELOPMENT SERIES CAR</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <NumberBadge number={numberOr(edits.development_car_number, team.development_car_number)} size="sm" />
            <label>Car #: <input key={team.development_car_number} type="text" inputMode="numeric" pattern="[0-9]*"
              maxLength={2} defaultValue={team.development_car_number ?? ''} style={{ width: '3.75rem' }}
              onChange={(e) => setEdits((p) => ({ ...p, development_car_number: e.target.value.replace(/[^0-9]/g, '') }))} /></label>
          </div>
        </div>
      )}
    </div>
  );
}

function TeamRow({ team, charterSystemEnabled, onRefresh, allTeams }) {
  const [expanded, setExpanded] = useState(false);
  const [edits, setEdits] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [confirmClose, setConfirmClose] = useState(false);

  const save = async () => {
    setBusy(true); setError(null); setSuccess(null);
    try {
      await api.editorUpdateTeam(team.name, edits);
      // The owners list reloads from the saved team (Owner checkboxes can change it too).
      setEdits(({ owners, daytona_one_offs, one_off_number, ...rest }) => rest);
      setSuccess('Saved.'); onRefresh();
    }
    catch (e) { setError(e?.detail || e?.message || 'Error'); }
    finally { setBusy(false); }
  };

  const closeTeam = async () => {
    setBusy(true); setError(null);
    try { await api.editorCloseTeam(team.name); onRefresh(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  const reopenTeam = async () => {
    setBusy(true); setError(null);
    try { await api.editorReopenTeam(team.name); onRefresh(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  const addCar = async () => {
    setBusy(true); setError(null); setSuccess(null);
    try { await api.editorAddCar(team.name); onRefresh(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  const removeCar = async (seatNumber) => {
    if (!window.confirm(`Remove car #${seatNumber} from ${team.name}? This can't be undone.`)) return;
    setBusy(true); setError(null); setSuccess(null);
    try { await api.editorRemoveCar(team.name, seatNumber); onRefresh(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', cursor: 'pointer' }} onClick={() => setExpanded(!expanded)}>
        <span style={{ flex: 1 }}>
          <strong>{team.name}</strong> <span className="muted">"{team.short_name}" · {team.manufacturer} · Rating {team.car_rating}</span>
          {team.is_closed && <span className="tag" style={{ marginLeft: '0.375rem' }}>CLOSED</span>}
        </span>
        <span className="nav-btn" style={{ padding: '2px 8px', fontSize: '1.2rem' }}>{expanded ? '▲' : '▼'}</span>
      </div>
      {expanded && (
        <div style={{ marginTop: '0.625rem', padding: '0 8px' }}>
          {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
          {success && <p style={{ color: 'var(--green)', margin: '4px 0' }}>{success}</p>}
          {team.is_closed && (
            <p className="muted" style={{ marginTop: 0 }}>
              This team is closed{team.closed_reason ? ` (${team.closed_reason})` : ''}. It's still fully
              editable, but adding a car requires reopening it first. If a leftover car is stuck on this
              closed team, use REMOVE below to clean it up.
            </p>
          )}
          <TeamEditFields team={team} edits={edits} setEdits={setEdits} charterSystemEnabled={charterSystemEnabled} onRemoveCar={removeCar} allTeams={allTeams} />
          <div className="cta-row" style={{ marginBottom: '0.5rem' }}>
            <button className="cta secondary" disabled={busy || team.is_closed || activeSeats(team).length >= (team.max_cars ?? 4)} onClick={addCar}>
              ADD CAR
            </button>
          </div>
          {!team.is_closed && activeSeats(team).length >= (team.max_cars ?? 4) && (
            <p className="muted" style={{ fontSize: '0.85rem', marginTop: 0 }}>Teams are capped at {team.max_cars ?? 4} cars (Commissioner setting).</p>
          )}
          <div className="cta-row" style={{ marginBottom: '0.5rem' }}>
            <button className="cta secondary" onClick={save} disabled={busy || Object.keys(carNumberConflicts(team, edits, allTeams)).length > 0
              || oneOffProblems(team, edits, allTeams).any}>SAVE CHANGES</button>
          </div>
          <div className="cta-row">
            {team.is_closed ? (
              <button className="cta secondary" disabled={busy} onClick={reopenTeam}>REOPEN TEAM</button>
            ) : !confirmClose ? (
              <button className="cta danger" disabled={busy} onClick={() => setConfirmClose(true)}>SHUT DOWN TEAM</button>
            ) : (
              <>
                <button className="cta danger" disabled={busy} onClick={closeTeam}>CONFIRM SHUT DOWN</button>
                <button className="cta secondary" disabled={busy} onClick={() => setConfirmClose(false)}>CANCEL</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CreateTeamForm({ onRefresh }) {
  const [team, setTeam] = useState({ name: '', manufacturer: 'Chevrolet', car_rating: 75 });
  const makeNames = useMakeNames();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const create = async () => {
    setBusy(true); setError(null);
    try {
      await api.editorCreateTeam(team);
      setTeam({ name: '', manufacturer: 'Chevrolet', car_rating: 75 });
      await onRefresh();
    } catch (e) {
      setError(e?.detail || e?.message || 'Error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ marginTop: '0.5rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.375rem' }}>
        <label style={{ fontSize: '0.95rem' }}>Team Name:<br />
          <input type="text" value={team.name} style={{ width: '100%' }}
            onChange={(e) => setTeam((p) => ({ ...p, name: e.target.value }))} /></label>
        <label style={{ fontSize: '0.95rem' }}>Manufacturer:<br />
          <select value={team.manufacturer} style={{ width: '100%' }}
            onChange={(e) => setTeam((p) => ({ ...p, manufacturer: e.target.value }))}>
            {makeNames.map((m) => <option key={m} value={m}>{m}</option>)}
          </select></label>
        <label style={{ fontSize: '0.95rem' }}>Car Rating:<br />
          <input type="number" min={40} max={99} value={team.car_rating} style={{ width: '100%' }}
            onChange={(e) => setTeam((p) => ({ ...p, car_rating: parseInt(e.target.value, 10) || 75 }))} /></label>
      </div>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
      <button className="cta secondary" disabled={busy || !team.name.trim()} onClick={create}>
        {busy ? 'CREATING...' : 'CREATE TEAM'}
      </button>
    </div>
  );
}

function TeamEditor() {
  const { data: teams, error, loading, refetch } = useApiData(() => api.editorTeams(), []);
  const { data: commissionerStatus } = useApiData(() => api.commissionerStatus(), []);
  const [search, setSearch] = useState('');
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const charterSystemEnabled = commissionerStatus?.charter_system_enabled !== false;
  const filtered = (teams || []).filter((t) => t.name.toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="box">
      <div className="box-title">TEAM EDITOR</div>
      <input type="text" placeholder="Search by team name..." value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
      {filtered.map((t) => <TeamRow key={t.name} team={t} charterSystemEnabled={charterSystemEnabled} onRefresh={refetch} allTeams={teams} />)}
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>START A NEW TEAM</div>
      <CreateTeamForm onRefresh={refetch} />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Manufacturers tab (NMBeta 0.0.14.5).
// ---------------------------------------------------------------------------

function MakeFields({ make, edits, setEdits }) {
  const merged = { ...make, ...edits };
  const field = (key, label, props = {}) => (
    <label style={{ fontSize: '1.0rem' }}>{label}<br />
      <input type="text" value={merged[key] ?? ''} style={{ width: '100%' }} {...props}
        onChange={(e) => setEdits((p) => ({ ...p, [key]: e.target.value }))} /></label>
  );
  return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.375rem', marginBottom: '0.5rem' }}>
        {field('name', 'Name:', { maxLength: 30 })}
        <label style={{ fontSize: '1.0rem' }}>Color:<br />
          <span style={{ display: 'flex', gap: '0.375rem', alignItems: 'center' }}>
            <input type="color" value={/^#[0-9a-fA-F]{6}$/.test(merged.color || '') ? merged.color : '#888888'}
              style={{ width: '2.4rem', height: '2rem', padding: 0, border: '1px solid var(--panel-light)', background: 'none' }}
              onChange={(e) => setEdits((p) => ({ ...p, color: e.target.value.toUpperCase() }))} />
            <input type="text" value={merged.color || ''} maxLength={7} style={{ width: '100%', fontFamily: 'monospace' }}
              onChange={(e) => setEdits((p) => ({ ...p, color: e.target.value }))} />
          </span></label>
        {field('factory_team', 'Factory Team:', { maxLength: 40 })}
        {field('number', 'Factory Team #:', { maxLength: 3, inputMode: 'numeric' })}
      </div>
      <div style={{ fontSize: '1.0rem' }}>Headquarters:</div>
      <HomeField key={make.name + ':' + make.hq} initialValue={merged.hq} setEdits={setEdits} field="hq" title={null}
        placeholder="Country (e.g. Japan)" />
    </>
  );
}

function ManufacturerRow({ make, onSaved }) {
  const [expanded, setExpanded] = useState(false);
  const [edits, setEdits] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const act = async (fn, after) => {
    setBusy(true); setError(null); setSuccess(null);
    try { onSaved(await fn()); after?.(); }
    catch (e) { setError(errText(e)); }
    finally { setBusy(false); }
  };
  const status = make.active ? `${seriesName('cup')} · ${make.teams.length} team${make.teams.length === 1 ? '' : 's'}`
    : make.left ? 'Left NASCAR' : make.can_join ? 'Not in NASCAR · can join' : 'Not in NASCAR · won\u2019t join';
  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', cursor: 'pointer' }} onClick={() => setExpanded(!expanded)}>
        <span style={{ width: '0.9rem', height: '0.9rem', borderRadius: 3, background: make.color, boxShadow: '0 0 0 1px rgba(255,255,255,0.35)', flex: 'none' }} />
        <span style={{ flex: 1 }}>
          <strong>{make.name}</strong> <span className="muted">{make.hq} · {status}</span>
        </span>
        <span className="nav-btn" style={{ padding: '2px 8px', fontSize: '1.2rem' }}>{expanded ? '▲' : '▼'}</span>
      </div>
      {expanded && (
        <div style={{ marginTop: '0.625rem', padding: '0 8px' }}>
          {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
          {success && <p style={{ color: 'var(--green)', margin: '4px 0' }}>{success}</p>}
          {make.renamed_from && <p className="muted" style={{ marginTop: 0 }}>Formerly {make.renamed_from}.</p>}
          <MakeFields make={make} edits={edits} setEdits={setEdits} />
          <p className="muted" style={{ fontSize: '0.85rem' }}>
            {make.active ? `Teams: ${make.teams.join(', ')}. ` : ''}
            The factory team and number are what {make.name} brings when it {make.active ? 'returns to' : 'joins'} NASCAR;
            the color is its cars' in the Manufacturers Challenge. Renaming changes every team and driver running {make.name}s.
          </p>
          {!make.active && !make.original && (
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
              <input type="checkbox" checked={edits.can_join ?? make.can_join}
                onChange={(e) => setEdits((p) => ({ ...p, can_join: e.target.checked }))} />
              Can join NASCAR in an offseason
            </label>
          )}
          <div className="cta-row" style={{ marginBottom: '0.5rem' }}>
            <button className="cta secondary" disabled={busy || !Object.keys(edits).length}
              onClick={() => act(() => api.editorUpdateManufacturer(make.name, edits), () => { setEdits({}); setSuccess('Saved.'); })}>
              SAVE CHANGES</button>
            {!make.active && (
              <button className="cta danger" disabled={busy}
                onClick={() => window.confirm(`Delete ${make.name}? It won't be able to join NASCAR.`)
                  && act(() => api.editorDeleteManufacturer(make.name))}>DELETE</button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CreateManufacturerForm({ onSaved }) {
  const blank = { name: '', color: '#888888', hq: 'Michigan, USA', factory_team: '', number: '' };
  const [edits, setEdits] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const create = async () => {
    setBusy(true); setError(null);
    try {
      const data = { ...edits };
      if (!data.factory_team.trim()) delete data.factory_team;
      if (!String(data.number).trim()) delete data.number;
      onSaved(await api.editorCreateManufacturer(data));
      setEdits(blank);
    } catch (e) { setError(errText(e)); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ marginTop: '0.5rem' }}>
      <MakeFields make={{ name: '', hq: 'Michigan, USA', color: '#888888' }} edits={edits} setEdits={setEdits} />
      <p className="muted" style={{ fontSize: '0.85rem' }}>It can join NASCAR in a future offseason, with its factory team (blank: "[Name] Racing").</p>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
      <button className="cta secondary" disabled={busy || !edits.name.trim()} onClick={create}>
        {busy ? 'CREATING...' : 'CREATE MANUFACTURER'}</button>
    </div>
  );
}

function ManufacturerEditor() {
  const { data, error, loading, refetch } = useApiData(() => api.editorManufacturers(), []);
  const [rows, setRows] = useState(null);
  const [search, setSearch] = useState('');
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const list = (rows || data?.manufacturers || []).filter((m) => m.name.toLowerCase().includes(search.toLowerCase()));
  const onSaved = (d) => { if (d?.manufacturers) { setRows(d.manufacturers); makeNamesCache = d.manufacturers.map((m) => m.name); } window.dispatchEvent(new Event('nm-data-changed')); };
  return (
    <div className="box">
      <div className="box-title">MANUFACTURER EDITOR</div>
      <input type="text" placeholder="Search manufacturers..." value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
      {list.map((m) => <ManufacturerRow key={m.name} make={m} onSaved={onSaved} />)}
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>ADD A MANUFACTURER</div>
      <CreateManufacturerForm onSaved={onSaved} />
    </div>
  );
}

const TRACK_TYPES = [
  { key: 'superspeedway', label: 'Superspeedway' },
  { key: 'intermediate', label: 'Intermediate' },
  { key: 'short_track', label: 'Short Track' },
  { key: 'road_course', label: 'Road Course' },
  { key: 'dirt_track', label: 'Dirt Track' },
];
const TRACK_TYPE_LABEL = Object.fromEntries(TRACK_TYPES.map((t) => [t.key, t.label]));
const errText = (err) => err?.detail || err?.message || 'Error';

// ---------------------------------------------------------------------------
// Schedule tab: one row per week.
// ---------------------------------------------------------------------------

// Checkbox columns after the series toggles: [key, header, tooltip].
const WEEK_FLAG_COLUMNS = [
  ['crown_jewel', 'Crown Jewel', 'A crown-jewel race (counts toward crown-jewel wins). Follows the race.'],
  ['untouchable', 'Untouchable', 'Never replaced and never changes dates in the offseason. Follows the race.'],
  ['protected', 'Protected', 'Always stays on the schedule, but can change dates in the offseason. Follows the race.'],
  ['patriotic', 'Patriotic', 'Patriotic paint schemes this week. Stays with the date.'],
  ['pink', 'Pink', 'Pink (breast cancer awareness) paint schemes this week. Stays with the date.'],
  ['throwback', 'Throwback', 'Throwback paint schemes this week. Stays with the date.'],
];
const WEEK_FIELDS = ['race_name', 'national', 'truck', 'arca', ...WEEK_FLAG_COLUMNS.map(([k]) => k)];
const MIN_SAME_TRACK_SPACING = 8;

function weekPayload(w) {
  return Object.fromEntries(WEEK_FIELDS.map((k) => [k, w[k]]));
}

function scheduleProblems(weeks, raceIndex, data) {
  const errors = [];
  const warnings = [];
  const counts = {};
  weeks.forEach((w, i) => {
    if (counts[w.race_name] !== undefined) errors.push(`${w.race_name} is on the schedule twice (Races ${counts[w.race_name] + 1} and ${i + 1}).`);
    counts[w.race_name] = i;
  });
  const last = weeks[weeks.length - 1];
  if (last && !last.locked && raceIndex[last.race_name]?.type === 'superspeedway') {
    errors.push(`${last.race_name} is at a superspeedway, which can't be the last race of the season.`);
  }
  const typeOf = (w) => raceIndex[w.race_name]?.type;
  const dirt = weeks.filter((w) => typeOf(w) === 'dirt_track').length;
  if (dirt > data.max_dirt_tracks) errors.push(`Only ${data.max_dirt_tracks} dirt track is allowed on the schedule.`);
  const road = weeks.filter((w) => typeOf(w) === 'road_course').length;
  if (road > data.max_road_courses) warnings.push(`${road} road courses — the offseason normally keeps it to ${data.max_road_courses}.`);
  const byTrack = {};
  weeks.forEach((w, i) => { const t = raceIndex[w.race_name]?.track; (byTrack[t] = byTrack[t] || []).push(i); });
  Object.entries(byTrack).forEach(([track, idx]) => {
    for (let k = 1; k < idx.length; k++) {
      if (idx[k] - idx[k - 1] < MIN_SAME_TRACK_SPACING) {
        warnings.push(`${track} races in Races ${idx[k - 1] + 1} and ${idx[k] + 1} — the offseason keeps the same track at least ${MIN_SAME_TRACK_SPACING} races apart.`);
      }
    }
  });
  if (weeks.length < 4) errors.push('A season needs at least 4 races.');
  return { errors, warnings };
}

export function ScheduleEditor() {
  const { data, error, loading, refetch } = useApiData(() => api.editorSchedule(), []);
  const [weeks, setWeeks] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [saved, setSaved] = useState(false);
  const [allstarPick, setAllstarPick] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;

  const rows = weeks ?? data.weeks;
  // All-Star Race: runs the weekend of Race `allstar`, before that race.
  const allstarLow = data.allstar_bounds[0];
  const allstarHigh = Math.max(allstarLow, Math.min(data.regular_season_races, rows.length));
  const allstarMin = Math.max(allstarLow, (data.current_race ?? 0) + 1);
  const allstar = Math.min(allstarPick ?? data.allstar_before_race, allstarHigh);
  const allstarChanged = allstarPick !== null && allstarPick !== data.allstar_before_race;
  const tracks = data.tracks;
  const trackByName = Object.fromEntries(tracks.map((t) => [t.name, t]));
  const raceIndex = {};
  tracks.forEach((t) => t.races.forEach((r) => { raceIndex[r.race_name] = { ...r, track: t.name, type: t.type }; }));
  const used = new Set(rows.map((w) => w.race_name));
  const dirty = (weeks !== null && JSON.stringify(weeks.map(weekPayload)) !== JSON.stringify(data.weeks.map(weekPayload))) || allstarChanged;
  const { errors, warnings } = scheduleProblems(rows, raceIndex, data);
  const lockedCount = data.weeks.filter((w) => w.locked).length;

  const update = (i, patch) => { setSaved(false); setWeeks(rows.map((w, j) => (j === i ? { ...w, ...patch } : w))); };
  const pickTrack = (i, trackName) => {
    const track = trackByName[trackName];
    const free = track.races.find((r) => !used.has(r.race_name)) || track.races[0];
    // ARCA never races on a street-course weekend.
    update(i, { race_name: free.race_name, track: trackName, ...(track.street ? { arca: false } : {}) });
  };
  const move = (i, dir) => {
    const j = i + dir;
    if (j < lockedCount || j >= rows.length) return;
    const next = [...rows];
    // Paint-scheme weekends stay with the date; the race (and its own
    // designations) moves.
    const weekKeys = ['patriotic', 'pink', 'throwback'];
    const a = { ...next[i] }; const b = { ...next[j] };
    weekKeys.forEach((k) => { [a[k], b[k]] = [b[k], a[k]]; });
    next[i] = b; next[j] = a;
    setSaved(false); setWeeks(next);
  };
  const remove = (i) => { setSaved(false); setWeeks(rows.filter((_, j) => j !== i)); };
  const addWeek = () => {
    const race = Object.values(raceIndex).find((r) => !used.has(r.race_name) && r.type !== 'superspeedway' && r.type !== 'dirt_track');
    if (!race) return;
    setSaved(false);
    setWeeks([...rows, {
      index: rows.length, race_name: race.race_name, track: race.track, national: true, truck: true, arca: false,
      crown_jewel: false, untouchable: false, protected: false, patriotic: false, pink: false, throwback: false, locked: false,
    }]);
  };
  const save = async () => {
    setBusy(true); setSaveError(null); setSaved(false);
    try {
      await api.editorSaveSchedule(rows.map(weekPayload), data.allstar_locked ? null : allstar);
      setWeeks(null);
      setAllstarPick(null);
      await refetch();
      setSaved(true);
    } catch (err) {
      setSaveError(errText(err));
    } finally {
      setBusy(false);
    }
  };

  const check = (i, key, extra = {}) => (
    <td style={{ textAlign: 'center' }}>
      <input type="checkbox" checked={!!rows[i][key]} aria-label={`${key} Race ${i + 1}`}
        onChange={(e) => update(i, { [key]: e.target.checked })} {...extra} />
    </td>
  );

  return (
    <div className="box">
      <div className="box-title">SCHEDULE EDITOR</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Pick each week's track (and race, for tracks with more than one), which series (National, Truck, ARCA) race that weekend, and its
        designations. Races already run are locked except for their designations. Paint-scheme weekends stay with
        the date when you move a race; crown jewel, untouchable and protected follow the race.
      </p>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <label htmlFor="allstar-week"><strong style={{ color: 'var(--gold)' }}>★ All-Star Race week:</strong></label>
        <select id="allstar-week" value={allstar} disabled={data.allstar_locked}
          onChange={(e) => { setSaved(false); setAllstarPick(parseInt(e.target.value, 10)); }}>
          {Array.from({ length: allstarHigh - allstarLow + 1 }, (_, k) => allstarLow + k).map((n) => (
            <option key={n} value={n} disabled={!data.allstar_locked && n < allstarMin}>
              Before Race {n}{rows[n - 1] ? ` — ${rows[n - 1].race_name}` : ''}{n === 13 ? ' (default)' : ''}
            </option>
          ))}
        </select>
        <span className="muted" style={{ fontSize: '0.85rem' }}>
          {data.allstar_locked
            ? "This season's All-Star Race has already run (or its week has passed); it can move again next season."
            : 'The non-points All-Star weekend (The Open, fan vote, All-Star Race) runs that week, before its points race. It stays on that week every season.'}
        </span>
      </div>
      <div className="table-scroll">
        <table className="schedule-editor-table">
          <thead>
            <tr>
              <th>#</th><th>Track</th><th>Race</th>
              <th title="National Series races this weekend">National</th>
              <th title="Truck Series races this weekend">Truck</th>
              <th title="ARCA Series races this weekend">ARCA</th>
              {WEEK_FLAG_COLUMNS.map(([k, label, tip]) => <th key={k} title={tip}>{label}</th>)}
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((w, i) => {
              const track = trackByName[w.track] || { races: [] };
              const rowStyle = w.locked ? { opacity: 0.65 } : undefined;
              return (
                <React.Fragment key={`${i}-${w.race_name}`}>
                  {i === allstar - 1 && (
                    <tr><td colSpan={13} style={{ fontSize: '0.8rem', letterSpacing: '0.08em', paddingTop: '0.5rem', color: 'var(--gold)' }}>★ ALL-STAR RACE (NON-POINTS)</td></tr>
                  )}
                  {i === data.regular_season_races && (
                    <tr><td colSpan={13} className="muted" style={{ fontSize: '0.8rem', letterSpacing: '0.08em', paddingTop: '0.5rem' }}>PLAYOFFS</td></tr>
                  )}
                  <tr style={rowStyle}>
                    <td className="pos-num">{i + 1}</td>
                    <td>
                      <select value={w.track} disabled={w.locked} onChange={(e) => pickTrack(i, e.target.value)} style={{ maxWidth: '11rem' }}>
                        {tracks.map((t) => {
                          const full = t.name !== w.track && t.races.every((r) => used.has(r.race_name));
                          return <option key={t.name} value={t.name}>{t.name}{t.street ? ' (street)' : ''}{full ? ' (on schedule)' : ''}</option>;
                        })}
                      </select>
                      <div className="muted" style={{ fontSize: '0.75rem' }}>{TRACK_TYPE_LABEL[raceIndex[w.race_name]?.type] || ''}</div>
                    </td>
                    <td>
                      {track.races.length > 1 && !w.locked ? (
                        <select value={w.race_name} onChange={(e) => update(i, { race_name: e.target.value })} style={{ maxWidth: '13rem' }}>
                          {track.races.map((r) => (
                            <option key={r.race_name} value={r.race_name} disabled={r.race_name !== w.race_name && used.has(r.race_name)}>
                              {r.race_name}{r.race_name !== w.race_name && used.has(r.race_name) ? ' (on schedule)' : ''}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span>{w.race_name}</span>
                      )}
                      {w.locked && <div className="muted" style={{ fontSize: '0.75rem' }}>{w.completed ? 'Run' : 'This week'}</div>}
                    </td>
                    {check(i, 'national', { disabled: w.locked })}
                    {check(i, 'truck', { disabled: w.locked })}
                    {check(i, 'arca', { disabled: w.locked || !!track.street, title: track.street ? 'ARCA never races on street-course weekends' : undefined })}
                    {check(i, 'crown_jewel')}
                    {check(i, 'untouchable')}
                    {check(i, 'protected', { disabled: !!w.untouchable, title: w.untouchable ? 'Untouchable races are already locked in place' : undefined })}
                    {check(i, 'patriotic')}
                    {check(i, 'pink')}
                    {check(i, 'throwback')}
                    <td style={{ whiteSpace: 'nowrap' }}>
                      {!w.locked && (
                        <>
                          <button className="cta secondary" style={{ padding: '1px 7px' }} disabled={i - 1 < lockedCount} onClick={() => move(i, -1)} aria-label={`Move Race ${i + 1} earlier`}>↑</button>{' '}
                          <button className="cta secondary" style={{ padding: '1px 7px' }} disabled={i + 1 >= rows.length} onClick={() => move(i, 1)} aria-label={`Move Race ${i + 1} later`}>↓</button>{' '}
                          <button className="cta danger" style={{ padding: '1px 7px', fontSize: '0.75rem' }} onClick={() => remove(i)}>REMOVE</button>
                        </>
                      )}
                    </td>
                  </tr>
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
      {errors.map((m) => <p key={m} style={{ color: 'var(--red)', margin: '4px 0' }}>{m}</p>)}
      {warnings.map((m) => <p key={m} className="muted" style={{ margin: '4px 0' }}>⚠ {m}</p>)}
      {saveError && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{saveError}</p>}
      <div className="cta-row" style={{ marginTop: '0.625rem' }}>
        <button className="cta" disabled={busy || !dirty || errors.length > 0} onClick={save}>{busy ? 'SAVING...' : 'SAVE SCHEDULE'}</button>
        <button className="cta secondary" disabled={busy || !dirty} onClick={() => { setWeeks(null); setSaveError(null); }}>UNDO CHANGES</button>
        <button className="cta secondary" disabled={busy || rows.length >= data.max_weeks} onClick={addWeek}>ADD WEEK</button>
        {saved && !dirty && <span className="muted" style={{ alignSelf: 'center' }}>Saved.</span>}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Tracks tab: every track in the game and the races held there.
// ---------------------------------------------------------------------------

function LowerSeriesFields({ label, value, onChange }) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 5.5rem', gap: '0.375rem' }}>
      <label style={{ fontSize: '0.9rem' }}>{label} race:<br />
        <input type="text" value={value?.race_name ?? ''} style={{ width: '100%' }}
          onChange={(e) => onChange({ ...(value || {}), race_name: e.target.value })} /></label>
      <label style={{ fontSize: '0.9rem' }}>Laps:<br />
        <input type="number" min={1} max={1000} value={value?.laps ?? ''} style={{ width: '100%' }}
          onChange={(e) => onChange({ ...(value || {}), laps: parseInt(e.target.value, 10) || '' })} /></label>
    </div>
  );
}

// Victory lane (NMBeta 0.0.9.7): a race's or track's own celebration, and a
// street course's local teams (the winner dons one's jersey).
function CelebrationField({ label, value, onChange }) {
  return (
    <label style={{ fontSize: '0.9rem', display: 'block', marginBottom: '0.375rem' }}>{label}<br />
      <input type="text" value={value} maxLength={200} placeholder="e.g. by posing with a lobster in victory lane."
        style={{ width: '100%' }} onChange={(e) => onChange(e.target.value)} />
      <span className="muted" style={{ fontSize: '0.8rem' }}>{'Replaces the usual celebration: “[Winner] celebrates the win …”. Fill-ins: {number} car number, {nth} first/second/… win here, {he} / {his} pronouns, {guitar} poorly → like a pro as wins here add up. Blank = none.'}</span>
    </label>
  );
}

function StreetTeamsField({ value, onChange }) {
  return (
    <label style={{ fontSize: '0.9rem', display: 'block', marginBottom: '0.375rem' }}>Local sports teams (comma separated, most likely first):<br />
      <input type="text" value={value} placeholder="e.g. Pittsburgh Steelers, Pittsburgh Penguins, Pittsburgh Pirates"
        style={{ width: '100%' }} onChange={(e) => onChange(e.target.value)} />
      <span className="muted" style={{ fontSize: '0.8rem' }}>The winner celebrates by donning one of their jerseys with the winning car's number — unless the track has its own celebration.</span>
    </label>
  );
}

function CatalogRaceRow({ race, onSaved, street }) {
  const [edits, setEdits] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const merged = { ...race, ...edits };
  const save = async () => {
    setBusy(true); setError(null);
    try { onSaved(await api.editorUpdateRaceInfo(race.race_name, edits)); setEdits({}); }
    catch (err) { setError(errText(err)); }
    finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setError(null);
    try { onSaved(await api.editorDeleteCatalogRace(race.race_name)); }
    catch (err) { setError(errText(err)); setBusy(false); }
  };
  return (
    <div style={{ padding: '0.5rem 0', borderTop: '1px solid var(--panel-light)' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 5.5rem', gap: '0.375rem', marginBottom: '0.375rem' }}>
        <label style={{ fontSize: '0.9rem' }}>Cup race:<br />
          <input type="text" value={merged.race_name} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, race_name: e.target.value }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Laps:<br />
          <input type="number" min={1} max={1000} value={merged.laps ?? ''} style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, laps: parseInt(e.target.value, 10) || '' }))} /></label>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(15rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        <LowerSeriesFields label={seriesName('national')} value={merged.national} onChange={(v) => setEdits((p) => ({ ...p, national: v }))} />
        <LowerSeriesFields label={seriesName('truck')} value={merged.truck} onChange={(v) => setEdits((p) => ({ ...p, truck: v }))} />
        {street ? (
          <div className="muted" style={{ fontSize: '0.85rem', alignSelf: 'center' }}>{seriesName('arca')}: never races on street courses.</div>
        ) : (
          <LowerSeriesFields label={seriesName('arca')} value={merged.arca} onChange={(v) => setEdits((p) => ({ ...p, arca: v }))} />
        )}
      </div>
      <CelebrationField label="Victory celebration (this race):" value={edits.celebration ?? race.celebration ?? ''}
        onChange={(v) => setEdits((p) => ({ ...p, celebration: v }))} />
      <p className="muted" style={{ fontSize: '0.85rem', margin: '0 0 0.375rem' }}>
        {race.on_schedule.length ? `On this season's schedule: Race ${race.on_schedule.join(', ')}.` : 'Not on this season\'s schedule.'}
        {race.crown_jewel ? ' Crown jewel.' : ''}
      </p>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
      <div className="cta-row">
        <button className="cta secondary" disabled={busy || Object.keys(edits).length === 0} onClick={save}>{busy ? 'SAVING...' : 'SAVE RACE'}</button>
        {!confirmDelete ? (
          <button className="cta danger" disabled={busy || race.on_schedule.length > 0} onClick={() => setConfirmDelete(true)}
            title={race.on_schedule.length ? 'Take it off the schedule first (Schedule tab)' : undefined}>DELETE RACE</button>
        ) : (
          <>
            <button className="cta danger" disabled={busy} onClick={remove}>CONFIRM DELETE</button>
            <button className="cta secondary" disabled={busy} onClick={() => setConfirmDelete(false)}>CANCEL</button>
          </>
        )}
      </div>
    </div>
  );
}

// A track's outline: the game's own, or a PNG of someone's own (optional).
function OutlineField({ outline, onChange }) {
  const [error, setError] = useState(null);
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    try { setError(null); onChange(await outlineFromFile(file)); }
    catch (err) { setError(err.message); }
  };
  return (
    <div className="outline-field">
      <span>Track outline (optional PNG):</span>
      <div>
        {outline ? <TrackOutline outline={outline} icon /> : <span className="muted">None yet</span>}
        <label className="cta secondary">{outline ? 'UPLOAD A DIFFERENT ONE' : 'UPLOAD A PNG'}<input type="file" accept="image/png" className="sr-only" onChange={pick} /></label>
        {outline?.png && <button type="button" className="cta secondary" onClick={() => onChange('')}>REMOVE</button>}
      </div>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
    </div>
  );
}

function AddRaceForm({ track, isNewTrack, onSaved, intlSeries = [] }) {
  const blank = { track: '', type: 'intermediate', track_length: 1.5, street: false, race_name: '', laps: 300, intl: '', addToSchedule: true, street_teams: '', outline: '' };
  const [form, setForm] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (patch) => setForm((p) => ({ ...p, ...patch }));
  const trackName = isNewTrack ? form.track : track.name;
  const add = async () => {
    setBusy(true); setError(null);
    try {
      onSaved(await api.editorAddCatalogRace(trackName, form.intl
        // A track for one International Series only.
        ? { intl_series: form.intl, race_name: form.race_name, type: form.type, track_length: form.track_length, add_to_schedule: form.addToSchedule, outline: form.outline }
        : { race_name: form.race_name, laps: form.laps, type: form.type, track_length: form.track_length, street: form.street, ...(isNewTrack ? { outline: form.outline } : {}),
            ...(isNewTrack && form.street ? { street_teams: form.street_teams } : {}) }));
      setForm(blank);
    } catch (err) { setError(errText(err)); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ marginTop: '0.5rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        {isNewTrack && intlSeries.length > 0 && (
          <label style={{ fontSize: '0.9rem' }}>Series:<br />
            <select value={form.intl} style={{ width: '100%' }} onChange={(e) => set({ intl: e.target.value, street: false })}>
              <option value="">{seriesName('cup')} (all NASCAR series)</option>
              {intlSeries.map((ser) => <option key={ser.key} value={ser.key}>{ser.name} only</option>)}
            </select></label>
        )}
        {isNewTrack && (
          <>
            <label style={{ fontSize: '0.9rem' }}>Track name:<br />
              <input type="text" value={form.track} style={{ width: '100%' }} onChange={(e) => set({ track: e.target.value })} /></label>
            <label style={{ fontSize: '0.9rem' }}>Type:<br />
              <select value={form.type} style={{ width: '100%' }} onChange={(e) => set({ type: e.target.value, street: e.target.value === 'road_course' && form.street })}>
                {TRACK_TYPES.map(({ key, label }) => <option key={key} value={key}>{label}</option>)}
              </select></label>
            <label style={{ fontSize: '0.9rem' }}>Length (mi):<br />
              <input type="number" step="0.001" min={0.1} max={5} value={form.track_length} style={{ width: '100%' }}
                onChange={(e) => set({ track_length: parseFloat(e.target.value) || '' })} /></label>
          </>
        )}
        <label style={{ fontSize: '0.9rem' }}>{form.intl ? 'Race name (optional):' : isNewTrack ? 'First Cup race:' : 'Cup race name:'}<br />
          <input type="text" value={form.race_name} style={{ width: '100%' }} onChange={(e) => set({ race_name: e.target.value })} /></label>
        {!form.intl && (
        <label style={{ fontSize: '0.9rem' }}>Laps:<br />
          <input type="number" min={1} max={1000} value={form.laps} style={{ width: '100%' }}
            onChange={(e) => set({ laps: parseInt(e.target.value, 10) || '' })} /></label>
        )}
      </div>
      {form.intl && (
        <label style={{ fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.375rem' }}>
          <input type="checkbox" checked={form.addToSchedule} onChange={(e) => set({ addToSchedule: e.target.checked })} />
          Add a race weekend there to its schedule
        </label>
      )}
      {isNewTrack && !form.intl && form.type === 'road_course' && (
        <label style={{ fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.375rem' }}>
          <input type="checkbox" checked={form.street} onChange={(e) => set({ street: e.target.checked })} />
          Street course (rotates through the schedule's street-race week)
        </label>
      )}
      {isNewTrack && !form.intl && form.type === 'road_course' && form.street && (
        <StreetTeamsField value={form.street_teams} onChange={(v) => set({ street_teams: v })} />
      )}
      {isNewTrack && <OutlineField outline={form.outline ? { png: form.outline } : null} onChange={(v) => set({ outline: v })} />}
      <p className="muted" style={{ fontSize: '0.85rem', margin: '0 0 0.375rem' }}>
        {form.intl
          ? 'Only that series races here (150 miles, or 150 laps on a short track) — never the Cup or U.S. series. Manage its schedule under Commissioner.'
          : 'National, Truck and ARCA Series races for it are named automatically; edit them after adding.'}
      </p>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
      <button className="cta secondary" disabled={busy || !trackName.trim() || (!form.intl && !form.race_name.trim())} onClick={add}>
        {busy ? 'ADDING...' : isNewTrack ? 'ADD TRACK' : 'ADD RACE'}
      </button>
    </div>
  );
}

// In or out of the reserve pool the Cup schedule (and so the companion
// series, which follow it) draws new races from.
function PoolToggle({ track, onSaved }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = async (include) => {
    setBusy(true); setError(null);
    try { onSaved(await api.editorTrackPool(track.name, include)); }
    catch (err) { setError(errText(err)); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      <label style={{ fontSize: '0.9rem' }}>
        <input type="checkbox" checked={track.in_pool !== false} disabled={busy} onChange={(e) => set(e.target.checked)} />
        {' '}In the Cup / Companion Series pool
      </label>
      <div className="muted" style={{ fontSize: '0.8rem' }}>
        {track.in_pool !== false
          ? 'Schedule changes can add races here (companion series race on Cup weekends).'
          : 'Kept out: schedule changes never add it (a race already on this season\'s schedule stays).'}
      </div>
      {error && <p style={{ color: 'var(--red)' }}>{error}</p>}
    </div>
  );
}

function TrackCard({ track, onSaved }) {
  const [open, setOpen] = useState(false);
  const [edits, setEdits] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const merged = { ...track, ...edits };
  const save = async () => {
    setBusy(true); setError(null);
    try { onSaved(await api.editorUpdateTrackInfo(track.name, edits)); setEdits({}); }
    catch (err) { setError(errText(err)); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ borderBottom: '1px solid var(--panel-light)', padding: '0.5rem 0' }}>
      <div className="clickable-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
        onClick={() => setOpen((o) => !o)}>
        <div>
          <strong>{track.name}</strong>{' '}
          <span className="muted">
            {track.location ? `${track.location} · ` : ''}{TRACK_TYPE_LABEL[track.type] || track.type}{track.street ? ' (street)' : ''} · {track.track_length} mi ·{' '}
            {track.road_course?.has_road_course ? `road course ${track.road_course.road_course_length} mi · ` : ''}
            {track.races.length} race{track.races.length === 1 ? '' : 's'}
            {track.on_schedule.length ? ` · Race ${track.on_schedule.join(', ')}` : ''}
            {(track.series || []).length ? ` · also ${track.series.join(', ')}` : ''}
            {track.in_pool === false ? ' · out of the Cup pool' : ''}
          </span>
        </div>
        <button className="cta secondary" style={{ padding: '1px 8px' }} aria-label={open ? 'Collapse' : 'Expand'}>{open ? '▲' : '▼'}</button>
      </div>
      {open && (
        <div style={{ padding: '0.5rem 0.5rem 0' }}>
          <PoolToggle track={track} onSaved={onSaved} />
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
            <label style={{ fontSize: '0.9rem' }}>Track name:<br />
              <input type="text" value={merged.name} style={{ width: '100%' }} onChange={(e) => setEdits((p) => ({ ...p, name: e.target.value }))} /></label>
            <label style={{ fontSize: '0.9rem' }}>Type:<br />
              <select value={merged.type} style={{ width: '100%' }}
                onChange={(e) => setEdits((p) => ({ ...p, type: e.target.value, ...(e.target.value !== 'road_course' && merged.street ? { street: false } : {}) }))}>
                {TRACK_TYPES.map(({ key, label }) => <option key={key} value={key}>{label}</option>)}
              </select></label>
            <label style={{ fontSize: '0.9rem' }}>Length (mi):<br />
              <input type="number" step="0.001" min={0.1} max={5} value={merged.track_length ?? ''} style={{ width: '100%' }}
                onChange={(e) => setEdits((p) => ({ ...p, track_length: parseFloat(e.target.value) || '' }))} /></label>
          </div>
          <div style={{ fontSize: '0.9rem', maxWidth: '22rem' }}>Location:</div>
          <HomeField key={`${track.name}:${track.location}`} initialValue={track.location} setEdits={setEdits} field="location" title={null}
            placeholder="Region, country (e.g. Ontario, Canada)" />
          <OutlineField outline={edits.outline === '' ? (track.outline?.png ? null : track.outline) : edits.outline ? { png: edits.outline } : track.outline}
            onChange={(v) => setEdits((p) => ({ ...p, outline: v }))} />
          {merged.type === 'road_course' && !track.series_only && (
            <label style={{ fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.375rem' }}>
              <input type="checkbox" checked={!!merged.street} onChange={(e) => setEdits((p) => ({ ...p, street: e.target.checked }))} />
              Street course (rotates through the schedule's street-race week)
            </label>
          )}
          {merged.type === 'road_course' && track.type === 'road_course' && !track.series_only && (
            <label style={{ fontSize: '0.9rem', display: 'block', marginBottom: '0.375rem', maxWidth: '22rem' }}>EV Series race:<br />
              <input type="text" value={edits.ev_race_name ?? track.ev_race_name ?? ''} style={{ width: '100%' }}
                onChange={(e) => setEdits((p) => ({ ...p, ev_race_name: e.target.value }))} /></label>
          )}
          {merged.type === 'short_track' && track.type === 'short_track' && !track.series_only && (
            <label style={{ fontSize: '0.9rem', display: 'block', marginBottom: '0.375rem', maxWidth: '22rem' }}>Junior Series race:<br />
              <input type="text" value={edits.junior_race_name ?? track.junior_race_name ?? ''} style={{ width: '100%' }}
                onChange={(e) => setEdits((p) => ({ ...p, junior_race_name: e.target.value }))} /></label>
          )}
          {merged.type !== 'road_course' && track.road_course && (() => {
            // Ovals: an infield road course (the EV Series races it there).
            const rc = {
              has_road_course: edits.has_road_course ?? track.road_course.has_road_course,
              road_course_length: edits.road_course_length ?? track.road_course.road_course_length ?? '',
              ev_race_name: edits.ev_race_name ?? track.road_course.ev_race_name ?? '',
            };
            return (
              <div style={{ marginBottom: '0.375rem' }}>
                <label style={{ fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.375rem' }}>
                  <input type="checkbox" checked={!!rc.has_road_course}
                    onChange={(e) => setEdits((p) => ({ ...p, has_road_course: e.target.checked }))} />
                  Has road course (the EV Series races it on this track's Cup weekends)
                </label>
                {rc.has_road_course && (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.375rem' }}>
                    <label style={{ fontSize: '0.9rem' }}>Road course length (mi):<br />
                      <input type="number" step="0.001" min={0.5} max={5} value={rc.road_course_length} style={{ width: '100%' }}
                        onChange={(e) => setEdits((p) => ({ ...p, road_course_length: parseFloat(e.target.value) || '' }))} /></label>
                    <label style={{ fontSize: '0.9rem' }}>EV Series race:<br />
                      <input type="text" value={rc.ev_race_name} style={{ width: '100%' }}
                        onChange={(e) => setEdits((p) => ({ ...p, ev_race_name: e.target.value }))} /></label>
                  </div>
                )}
              </div>
            );
          })()}
          <CelebrationField label="Victory celebration (every race here):" value={edits.celebration ?? track.celebration ?? ''}
            onChange={(v) => setEdits((p) => ({ ...p, celebration: v }))} />
          {merged.street && !track.series_only && (
            <StreetTeamsField value={edits.street_teams ?? track.street_teams ?? ''}
              onChange={(v) => setEdits((p) => ({ ...p, street_teams: v }))} />
          )}
          {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}
          <div className="cta-row" style={{ marginBottom: '0.5rem' }}>
            <button className="cta" disabled={busy || Object.keys(edits).length === 0} onClick={save}>{busy ? 'SAVING...' : 'SAVE TRACK'}</button>
          </div>
          {track.series_only ? (
            <p className="muted" style={{ margin: '0.25rem 0' }}>
              Raced by {(track.series || []).join(', ')}; their race names and distances are set under Commissioner. Tick
              the pool box above to give it Cup races too.
            </p>
          ) : (
            <>
              <div className="section-heading" style={{ fontSize: '1rem' }}>RACES AT {track.name.toUpperCase()}</div>
              {track.races.map((r) => <CatalogRaceRow key={r.race_name} race={r} street={!!track.street} onSaved={onSaved} />)}
              <div className="section-heading" style={{ fontSize: '1rem', marginTop: '0.5rem' }}>ADD A RACE HERE</div>
              <AddRaceForm track={track} onSaved={onSaved} />
            </>
          )}
        </div>
      )}
    </div>
  );
}

function TracksEditor() {
  const { data, error, loading, refetch } = useApiData(() => api.editorTrackCatalog(), []);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [fresh, setFresh] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const catalog = fresh || data;
  const q = search.trim().toLowerCase();
  const matches = catalog.tracks.filter((t) =>
    (!typeFilter || t.type === typeFilter)
    && (!q || t.name.toLowerCase().includes(q) || t.races.some((r) => r.race_name.toLowerCase().includes(q))
      || (t.series || []).some((n) => n.toLowerCase().includes(q))));
  const tracks = matches.filter((t) => !t.series_only);
  const seriesOnly = matches.filter((t) => t.series_only);
  return (
    <div className="box">
      <div className="box-title">TRACKS EDITOR</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Every track in the game and the races held there. Track details apply to all of its races; put races on the
        calendar in the Schedule tab.
      </p>
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
        <input type="text" placeholder="Search tracks or races..." value={search} onChange={(e) => setSearch(e.target.value)} style={{ flex: '1 1 14rem' }} />
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All types</option>
          {TRACK_TYPES.map(({ key, label }) => <option key={key} value={key}>{label}</option>)}
        </select>
      </div>
      {tracks.length === 0 && <p className="muted">No tracks match.</p>}
      {tracks.map((t) => <TrackCard key={t.name} track={t} onSaved={setFresh} />)}
      {seriesOnly.length > 0 && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem', marginTop: '0.75rem' }}>OTHER SERIES' TRACKS</div>
          <p className="muted" style={{ marginTop: 0 }}>
            Raced only by standalone and International series (their schedules are under Commissioner). Edit them here
            like any track; tick the pool box on one to add it to the Cup / Companion Series pool.
          </p>
          {seriesOnly.map((t) => <TrackCard key={t.name} track={t} onSaved={setFresh} />)}
        </>
      )}
      <div className="section-heading" style={{ fontSize: '1.1rem', marginTop: '0.75rem' }}>ADD A NEW TRACK</div>
      <AddRaceForm isNewTrack onSaved={setFresh} intlSeries={catalog.intl_series || []} />
    </div>
  );
}

function SillySeasonEditor() {
  const { data: driversData, refetch: refetchDrivers } = useApiData(() => api.editorDrivers(), []);
  const { data: teamsData } = useApiData(() => api.editorTeams(), []);
  const { data: ssData } = useApiData(() => api.editorSillySeason(), []);
  const { data: faData, refetch: refetchFAs } = useApiData(() => api.editorFreeAgents(), []);
  const [selectedDriver, setSelectedDriver] = useState('');
  const [targetTeam, setTargetTeam] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  if (!ssData?.editable) {
    return (
      <div className="box">
        <div className="box-title">SILLY SEASON EDITOR</div>
        <p className="muted">Only available after silly season but before the Daytona 500.</p>
      </div>
    );
  }

  const allDrivers = (driversData || []).map((d) => d.name);
  const allFAs = faData || [];

  const move = async () => {
    if (!selectedDriver || !targetTeam) return;
    setBusy(true); setMessage(null);
    try {
      await api.editorMoveDriver(selectedDriver, targetTeam);
      setMessage('Moved ' + selectedDriver + ' to ' + targetTeam + '.');
      refetchDrivers(); refetchFAs();
    } catch (e) { setMessage(e?.detail || 'Error'); }
    finally { setBusy(false); }
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">SILLY SEASON EDITOR</div>
        <p className="muted">Move drivers between teams or to free agency before the season begins.</p>
        {message && <p style={{ color: 'var(--green)' }}>{message}</p>}
        <div className="section-heading">MOVE DRIVER</div>
        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
          <select value={selectedDriver} onChange={(e) => setSelectedDriver(e.target.value)} style={{ flex: 1, minWidth: '11.25rem' }}>
            <option value="">Select driver...</option>
            {[...allDrivers, ...allFAs].sort().map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <select value={targetTeam} onChange={(e) => setTargetTeam(e.target.value)} style={{ flex: 1, minWidth: '11.25rem' }}>
            <option value="">Select team...</option>
            {(teamsData || []).map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
          </select>
          <button className="cta secondary" onClick={move} disabled={!selectedDriver || !targetTeam || busy}>MOVE</button>
        </div>
      </div>
      <div className="box">
        <div className="box-title">CURRENT ROSTERS</div>
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>Team</th><th>#</th><th>Driver</th><th>Charter</th></tr></thead>
            <tbody>
              {(teamsData || []).flatMap((t) =>
                activeSeats(t).map((s, i) => (
                  <tr key={t.name + '-' + i}>
                    {i === 0 && <td rowSpan={activeSeats(t).length}>{t.name}</td>}
                    <td>#{s.number}</td>
                    <td>{s.driver || <span className="muted">—</span>}</td>
                    <td>{s.charter ? '✓' : ''}</td>
                  </tr>
                ))
              )}
            </tbody>
          </SortTable>
        </div>
      </div>
      {allFAs.length > 0 && (
        <div className="box">
          <div className="box-title">FREE AGENTS ({allFAs.length})</div>
          <ul className="list-clean">{allFAs.map((n) => <li key={n}>{n}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

export default function EditorPage() {
  const [tab, setTab] = useState('Drivers');
  return (
    <div>
      <div className="nav-row">
        {TABS.map((t) => (
          <button key={t} className={'nav-btn' + (tab === t ? ' active' : '')} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === 'Drivers' && <DriverEditor />}
      {tab === 'Teams' && <TeamEditor />}
      {tab === 'Manufacturers' && <ManufacturerEditor />}
      {tab === 'Schedule' && <ScheduleEditor />}
      {tab === 'Tracks' && <TracksEditor />}
      {tab === 'Silly Season' && <SillySeasonEditor />}
      {tab === 'Throwback Lab' && <ThrowbackLab />}
    </div>
  );
}
