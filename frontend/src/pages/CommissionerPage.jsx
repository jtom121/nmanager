import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { useApiData, useSeriesInfo, refreshSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import { useYearSort, sortByYear, YearSortToggle } from '../components/YearSort';
import { ScheduleEditor } from './EditorPage';
import SortTable from '../components/SortTable';

function RulesPanel({ status, onRefresh }) {
  const [rules, setRules] = useState(status.rules);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleSave = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.updateCommissionerRules(rules);
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">LEAGUE RULES</div>
      <p className="muted">
        Multipliers on the AI's normal frequency for each behavior. 1.0x is default; 0x turns a
        behavior off entirely; above 1x makes it more frequent.
      </p>
      <ErrorBox error={error} />
      {Object.entries(status.rule_labels).map(([key, label]) => (
        <div key={key} style={{ marginBottom: '0.625rem' }}>
          <div className="section-heading">{label.toUpperCase()} — {(rules[key] ?? 1.0).toFixed(2)}x</div>
          <input
            type="range"
            min="0"
            max="3"
            step="0.1"
            value={rules[key] ?? 1.0}
            onChange={(e) => setRules({ ...rules, [key]: parseFloat(e.target.value) })}
            style={{ width: '100%' }}
          />
        </div>
      ))}
      <div className="cta-row">
        <button className="cta" onClick={handleSave} disabled={busy}>{busy ? 'SAVING...' : 'SAVE RULES'}</button>
      </div>
    </div>
  );
}

// League tab: Silly Season on/off (the other league-wide formats live with
// each series on the Series tab).
function SillySeasonPanel({ status, onRefresh }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const on = status.silly_season_enabled;
  const save = async (value) => {
    setBusy(true); setError(null);
    try { await api.updateCommissionerFormat({ silly_season_enabled: value }); await onRefresh(); }
    catch (err) { setError(err); }
    finally { setBusy(false); }
  };
  return (
    <div className="box">
      <div className="box-title">SILLY SEASON</div>
      <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
        <button className={`nav-btn${on ? ' active' : ''}`} disabled={busy} onClick={() => !on && save(true)}>ON</button>
        <button className={`nav-btn${!on ? ' active' : ''}`} disabled={busy} onClick={() => on && save(false)}>OFF</button>
      </div>
      {on ? (
        <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
          Each offseason, the AI decides driver movement, prospect promotions and affiliations, manufacturer
          changes, the charter market, and team closures/new entries.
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
      <ErrorBox error={error} />
    </div>
  );
}

function AuditLogPanel() {
  const { data, error, loading, refetch } = useApiData(() => api.commissionerAuditLog(), []);
  const [dir, setDir] = useYearSort();

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const entries = data?.entries || [];

  return (
    <div className="box">
      <div className="box-title">AUDIT LOG</div>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Year</th><th>Race</th><th>Action</th></tr></thead>
          <tbody>
            {entries.length === 0 && <tr><td colSpan={3} className="muted">No commissioner actions yet.</td></tr>}
            {sortByYear(entries, dir, { sourceNewestFirst: true }).map((e, i) => (
              <tr key={i}>
                <td>{e.year}</td>
                <td>{e.race_index + 1}</td>
                <td>{e.description}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

const TRACK_TYPE_LABELS = {
  short_track: 'Short Track', intermediate: 'Intermediate', road_course: 'Road Course',
  superspeedway: 'Superspeedway', dirt_track: 'Dirt Track',
};

// ---------------------------------------------------------------------------
// Series tab: every series' settings in a collapsible list (Commissioner ->
// Series). Each control saves as soon as it changes.
// ---------------------------------------------------------------------------

const FORMAT_OPTIONS = [['chase', 'Chase'], ['playoffs', 'Playoffs'], ['full_season', 'Full-Season']];
const WIN_AND_IN_OPTIONS = [['qualify', 'To Qualify'], ['advance', 'To Advance'], ['both', 'Both'], ['off', 'Disabled']];
const GENDER_OPTIONS = [['male', 'Male'], ['female', 'Female'], ['all', 'All']];

function OptionGroup({ options, value, onChange, disabled }) {
  return (
    <div className="opt-group">
      {options.map(([key, label]) => (
        <button key={key} type="button" className={`opt-btn${value === key ? ' active' : ''}`} disabled={disabled}
          aria-pressed={value === key} onClick={() => value !== key && onChange(key)}>{label}</button>
      ))}
    </div>
  );
}

// Heat race points, edited as "10, 9, 8, ..." and saved when the field loses focus.
function HeatPointsInput({ value, onCommit }) {
  const text = (value || []).join(', ');
  const [draft, setDraft] = useState(text);
  useEffect(() => { setDraft(text); }, [text]);
  return (
    <input type="text" className="setting-input" value={draft} style={{ width: '100%', maxWidth: '22rem' }}
      aria-label="Heat race points by finish" onChange={(e) => setDraft(e.target.value)}
      onBlur={() => { if (draft.trim() !== text) onCommit(draft); }} />
  );
}

function ToggleSetting({ value, onChange, disabled }) {
  return (
    <button type="button" className={`opt-btn${value ? ' active' : ''}`} disabled={disabled} aria-pressed={!!value}
      onClick={() => onChange(!value)}>{value ? 'Enabled' : 'Disabled'}</button>
  );
}

// A number with up/down arrows. Typing saves on Enter or leaving the box;
// the arrows save once you stop clicking.
function Stepper({ value, onCommit, min = 0, max = 999, disabled, label, step = 1 }) {
  const [draft, setDraft] = useState(String(value ?? 0));
  const timer = React.useRef(null);
  useEffect(() => { setDraft(String(value ?? 0)); }, [value]);
  const clamp = (n) => Math.max(min, Math.min(max, n));
  const commit = (text) => {
    const n = parseInt(text, 10);
    if (Number.isNaN(n)) { setDraft(String(value ?? 0)); return; }
    const v = clamp(n);
    setDraft(String(v));
    if (v !== value) onCommit(v);
  };
  const bump = (d) => {
    const v = clamp((parseInt(draft, 10) || 0) + d);
    setDraft(String(v));
    clearTimeout(timer.current);
    timer.current = setTimeout(() => commit(String(v)), 600);
  };
  return (
    <span className="stepper">
      <input type="number" inputMode="numeric" value={draft} min={min} max={max} disabled={disabled} aria-label={label}
        onChange={(e) => setDraft(e.target.value)} onBlur={(e) => commit(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }} />
      <span className="stepper-arrows">
        <button type="button" disabled={disabled} aria-label={`Raise ${label}`} onClick={() => bump(step)}>
          <svg viewBox="0 0 12 7" aria-hidden="true"><path d="M1 6l5-5 5 5" /></svg>
        </button>
        <button type="button" disabled={disabled} aria-label={`Lower ${label}`} onClick={() => bump(-step)}>
          <svg viewBox="0 0 12 7" aria-hidden="true"><path d="M1 1l5 5 5-5" /></svg>
        </button>
      </span>
    </span>
  );
}

function TextSetting({ value, onCommit, placeholder, label, maxLength = 60 }) {
  const [draft, setDraft] = useState(value || '');
  useEffect(() => { setDraft(value || ''); }, [value]);
  const commit = () => { if (draft.trim() !== (value || '').trim()) onCommit(draft.trim()); };
  return (
    <input type="text" className="setting-text" value={draft} maxLength={maxLength} placeholder={placeholder}
      aria-label={label} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
      onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }} />
  );
}

function SettingRow({ label, children, note }) {
  return (
    <div className="setting-row">
      <div className="setting-label">{label}:</div>
      <div className="setting-control">
        {children}
        {note && <div className="setting-note muted">{note}</div>}
      </div>
    </div>
  );
}

// The Playoffs' shape from the numbers on screen (same math as the game:
// elimination rounds of `length` races, then the rest of the races).
function playoffShape(q, races, length, elim) {
  let rounds = Math.max(0, Math.floor((races - 1) / Math.max(1, length)));
  const fits = q - rounds * elim >= 2;
  while (rounds && q - rounds * elim < 2) rounds -= 1;
  return { rounds, finalRaces: races - rounds * length, finalField: q - rounds * elim, fits };
}

function playoffDescription(st) {
  const q = st.playoff_qualifiers, races = st.playoff_races, len = st.round_length, elim = st.eliminations;
  const shape = playoffShape(q, races, len, elim);
  if (!shape.fits) return `Too many eliminations: ${q} drivers can't lose ${elim} in each round.`;
  return `${shape.finalRaces} race championship round of ${shape.finalField} drivers.`;
}

function Modal({ title, onClose, wide, children }) {
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`modal-card${wide ? ' wide' : ''}`}>
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div className="box-title">{title}</div>
        {children}
      </div>
    </div>
  );
}

// A table of points (or starting points) to edit: one box per position.
// "Import from" for a points editor: the other series whose table differs
// from the default ({ name, values } each); picking one copies its numbers.
function ImportFromSeries({ sources, onPick }) {
  if (!sources?.length) return null;
  return (
    <label className="import-from" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
      <span className="muted">Import from:</span>
      <select className="setting-select" value="" style={{ maxWidth: '22rem' }}
        onChange={(e) => { const src = sources[Number(e.target.value)]; if (src) onPick(src.values, src); }}>
        <option value="">Choose a series…</option>
        {sources.map((src, i) => (
          <option key={src.name} value={i}>{src.name} ({src.values.slice(0, 5).join(', ')}{src.values.length > 5 ? ', …' : ''})</option>
        ))}
      </select>
    </label>
  );
}

// Other series whose `field` differs from the default (flag: the row's
// "custom" flag for it), as ImportFromSeries sources.
function importSources(data, row, field, flag) {
  return (data?.series || [])
    .filter((r) => r.key !== row.key && (typeof flag === 'function' ? flag(r) : r[flag]) && Array.isArray(r.settings?.[field]) && r.settings[field].length)
    .map((r) => ({ name: r.name, values: r.settings[field], settings: r.settings }));
}

// A series' DQ penalty ranges, and whether they differ from the defaults.
const DQ_DEFAULTS = { dq_points_single: [20, 75], dq_points_team: [75, 150] };
const dqOf = (r) => Object.fromEntries(Object.entries(DQ_DEFAULTS).map(([k, d]) => [k, r.settings?.[k] || d]));
const customDq = (r) => Object.entries(DQ_DEFAULTS).some(([k, d]) => JSON.stringify(r.settings?.[k] || d) !== JSON.stringify(d));

const DEFAULT_HEAT_POINTS = [10, 9, 8, 7, 6, 5, 4, 3, 2, 1];

function NumberListEditor({ values, labels, defaults, resizable, max = 500, onSave, onCancel, busy, imports, importExtra }) {
  const [list, setList] = useState(values.map(String));
  // Other settings brought along with an import (the points system's DQ
  // penalties), saved with the list.
  const [extra, setExtra] = useState(null);
  // A fixed-length table (Chase/playoff starting points) keeps its length.
  const fit = (vals) => (resizable ? vals : Array.from({ length: list.length }, (_, i) => vals[Math.min(i, vals.length - 1)]));
  return (
    <div>
      <ImportFromSeries sources={imports} onPick={(vals, src) => { setList(fit(vals).map(String)); if (importExtra) setExtra(importExtra(src)); }} />
      {extra && <p className="muted" style={{ margin: '0 0 0.5rem', fontSize: '0.85rem' }}>Its DQ penalties come too: single car {extra.dq_points_single.join('–')}, team {extra.dq_points_team.join('–')}.</p>}
      <div className="points-grid">
        {list.map((v, i) => (
          <label key={i}>
            <span>{labels ? labels(i) : `P${i + 1}`}</span>
            <input type="number" min={0} max={max} value={v}
              onChange={(e) => setList((l) => l.map((x, k) => (k === i ? e.target.value : x)))} />
          </label>
        ))}
      </div>
      {resizable && (
        <div className="cta-row" style={{ marginTop: '0.5rem' }}>
          <button className="cta secondary" disabled={list.length >= 60} onClick={() => setList((l) => [...l, '0'])}>ADD POSITION</button>
          <button className="cta secondary" disabled={list.length <= 1} onClick={() => setList((l) => l.slice(0, -1))}>REMOVE LAST</button>
        </div>
      )}
      <div className="cta-row" style={{ marginTop: '0.75rem' }}>
        <button className="cta" disabled={busy} onClick={() => onSave(list.map((x) => parseInt(x, 10) || 0), extra)}>SAVE</button>
        {defaults && <button className="cta secondary" disabled={busy} onClick={() => setList(defaults.map(String))}>FILL IN DEFAULT</button>}
        <button className="cta secondary" onClick={onCancel}>CANCEL</button>
      </div>
    </div>
  );
}

const FOLLOW_LABELS = {
  superspeedway: 'Superspeedways', intermediate: 'Intermediates', short_track: 'Short Tracks',
  road_course: 'Road Courses', dirt_track: 'Dirt Tracks',
};

function mixSummary(mix) {
  if (!mix || !Object.keys(mix).length) return null;
  return Object.entries(mix).sort((a, b) => b[1] - a[1]).map(([c, v]) => `${c} ${Math.round(v * 10) / 10}%`).join(', ');
}

function NationalitiesEditor({ row, countries, usStates, defaultShare, onSave, onCancel, busy }) {
  const st = row.settings;
  const start = () => {
    if (st.nationality_mix && Object.keys(st.nationality_mix).length) return Object.entries(st.nationality_mix);
    if (row.category === 'international' && (st.countries || []).length) {
      return st.countries.map((c) => [c, Math.round((100 / st.countries.length) * 10) / 10]);
    }
    const share = st.foreign_share ?? defaultShare;
    const picked = st.nationalities || [];
    const rows = [['USA', Math.round((100 - share) * 10) / 10]];
    picked.forEach((c) => rows.push([c, Math.round((share / picked.length) * 10) / 10]));
    if (!picked.length && share > 0) rows.push(['Other countries (game mix)', share]);
    return rows.filter(([c]) => c !== 'Other countries (game mix)');
  };
  const [rows, setRows] = useState(start);
  const [adding, setAdding] = useState('');
  const [states, setStates] = useState(st.home_states || []);
  const [showStates, setShowStates] = useState((st.home_states || []).length > 0);
  const total = rows.reduce((t, [, v]) => t + (parseFloat(v) || 0), 0);
  const used = rows.map(([c]) => c);
  const options = ['USA', ...countries].filter((c) => !used.includes(c));
  const setPct = (i, v) => setRows((r) => r.map((x, k) => (k === i ? [x[0], v] : x)));
  return (
    <div>
      <p className="muted" style={{ marginTop: 0 }}>
        Where the {row.name}'s newly generated drivers come from, as a share of each country. The shares are
        scaled to 100% when you save.
      </p>
      <SortTable style={{ maxWidth: '24rem' }}>
        <thead><tr><th>Country</th><th>%</th><th /></tr></thead>
        <tbody>
          {rows.map(([c, v], i) => (
            <tr key={c}>
              <td>{c}</td>
              <td><input type="number" min={0} max={100} step="0.5" value={v} style={{ width: '5.5rem' }}
                onChange={(e) => setPct(i, e.target.value)} /></td>
              <td><button type="button" className="opt-btn" onClick={() => setRows((r) => r.filter((_, k) => k !== i))}>Remove</button></td>
            </tr>
          ))}
        </tbody>
      </SortTable>
      <p className={Math.abs(total - 100) < 0.05 ? 'muted' : ''} style={{ margin: '0.25rem 0' }}>Total: {Math.round(total * 10) / 10}%</p>
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <select value={adding} onChange={(e) => setAdding(e.target.value)}>
          <option value="">Add a country...</option>
          {options.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <button type="button" className="opt-btn active" disabled={!adding}
          onClick={() => { setRows((r) => [...r, [adding, 0]]); setAdding(''); }}>Add</button>
      </div>
      {used.includes('USA') && (
        <div style={{ marginTop: '0.75rem' }}>
          <label><input type="checkbox" checked={showStates} onChange={(e) => { setShowStates(e.target.checked); if (!e.target.checked) setStates([]); }} />
            {' '}Only from certain U.S. states</label>
          {showStates && (
            <div className="country-grid">
              {(usStates || []).map((sname) => (
                <label key={sname}>
                  <input type="checkbox" checked={states.includes(sname)}
                    onChange={(e) => setStates((p) => (e.target.checked ? [...p, sname] : p.filter((x) => x !== sname)))} />
                  {sname}
                </label>
              ))}
            </div>
          )}
        </div>
      )}
      <div className="cta-row" style={{ marginTop: '0.75rem' }}>
        <button className="cta" disabled={busy || total <= 0}
          onClick={() => onSave({
            nationality_mix: Object.fromEntries(rows.map(([c, v]) => [c, parseFloat(v) || 0])),
            home_states: showStates && states.length ? states : null,
          })}>SAVE</button>
        <button className="cta secondary" disabled={busy}
          onClick={() => onSave({ nationality_mix: null, home_states: null, nationalities: null, foreign_share: null })}>USE DEFAULT</button>
        <button className="cta secondary" onClick={onCancel}>CANCEL</button>
      </div>
    </div>
  );
}

function NationsEditor({ row, countries, onSave, onCancel, busy }) {
  const [picked, setPicked] = useState(row.countries || []);
  return (
    <div>
      <CountryPicker countries={countries} value={picked} onChange={setPicked} />
      <div className="cta-row" style={{ marginTop: '0.75rem' }}>
        <button className="cta" disabled={busy || !picked.length} onClick={() => onSave({ countries: picked })}>SAVE</button>
        <button className="cta secondary" onClick={onCancel}>CANCEL</button>
      </div>
    </div>
  );
}

// The EV / Junior Series' weekends: the Cup weekends it can race and
// whether it does.
function OwnCarScheduleEditor({ seriesKey, onClose }) {
  const { data, error, loading, refetch } = useApiData(() => api.ownCarSchedule(seriesKey), [seriesKey]);
  const [weeks, setWeeks] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const on = weeks ?? data.weeks.filter((w) => w.races).map((w) => w.week);
  const save = async () => {
    setBusy(true); setSaveError(null);
    try { await api.saveOwnCarSchedule(seriesKey, on); await refetch(); setWeeks(null); onClose(); }
    catch (e) { setSaveError(e); }
    finally { setBusy(false); }
  };
  return (
    <div>
      <p className="muted" style={{ marginTop: 0 }}>
        {seriesKey === 'ev'
          ? 'The EV Series can race any Cup weekend at a road or street course, or an oval with an infield road course.'
          : 'The Junior Series can race any Cup weekend at a short track.'}
        {' '}Untick a weekend to skip it (weekends already run stay as they were). Race names are set in the Editor's track editor.
      </p>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Race</th><th>Week</th><th>Cup Race</th><th>{data.name}</th></tr></thead>
          <tbody>
            {data.weeks.map((w) => (
              <tr key={w.week}>
                <td><input type="checkbox" checked={on.includes(w.week)} disabled={w.locked}
                  onChange={(e) => setWeeks(e.target.checked ? [...on, w.week] : on.filter((x) => x !== w.week))} /></td>
                <td>{w.week}</td>
                <td>{w.cup_race}</td>
                <td>{w.race_name}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <ErrorBox error={saveError} />
      <div className="cta-row" style={{ marginTop: '0.75rem' }}>
        <button className="cta" disabled={busy || weeks === null} onClick={save}>SAVE SCHEDULE</button>
        <button className="cta secondary" onClick={onClose}>CLOSE</button>
      </div>
    </div>
  );
}

function SeriesSettingsCard({ row, data, open, onToggle, onUpdate, onPopup }) {
  const st = row.settings;
  const isCup = row.key === 'cup';
  const intl = row.category === 'international';
  const fmt = st.format;
  const locked = row.postseason_running;
  const set = (patch) => onUpdate(row.key, patch);
  const willRun = row.next_season ?? row.enabled;
  const fmtLabel = fmt === 'playoffs' ? 'Playoffs' : 'Chase';

  const rules = (
    <>
      <div className="setting-section">RULES</div>
      {isCup && (
        <>
          <SettingRow label="Charter System"><ToggleSetting value={row.charter_system_enabled} onChange={(v) => set({ charter_system_enabled: v })} /></SettingRow>
          {row.charter_system_enabled && (
            <SettingRow label="Number of Charters" note={st.max_field_size < row.number_of_charters
              ? `Chartered cars always make the race, so the field will be ${row.number_of_charters} cars.` : null}>
              <Stepper label="number of charters" value={row.number_of_charters ?? 36} min={row.number_of_charters_range[0]} max={row.number_of_charters_range[1]}
                onCommit={(v) => set({ number_of_charters: v })} />
            </SettingRow>
          )}
          <SettingRow label="Max Cars per Team">
            <Stepper label="max cars per team" value={row.max_team_cars} min={row.max_team_cars_range[0]} max={row.max_team_cars_range[1]}
              onCommit={(v) => set({ max_team_cars: v })} />
          </SettingRow>
          <SettingRow label="Max Charters per Team">
            <Stepper label="max charters per team" value={row.max_team_charters} min={1} max={row.max_team_cars}
              onCommit={(v) => set({ max_team_charters: v })} />
          </SettingRow>
        </>
      )}
      <SettingRow label="Stages"><ToggleSetting value={st.stages} onChange={(v) => set({ stages: v })} /></SettingRow>
      {st.stages && (
        <>
          <SettingRow label="Stage Cautions"><ToggleSetting value={st.stage_cautions} onChange={(v) => set({ stage_cautions: v })} /></SettingRow>
          <SettingRow label="Stage Lengths" note={`Stage 3: the last ${100 - st.stage_lengths[0] - st.stage_lengths[1]}% of the race.`}>
            <span className="inline-pair">
              <StageLength value={st.stage_lengths[0]} label="Stage 1 length" onCommit={(v) => set({ stage_lengths: [v, st.stage_lengths[1]] })} />
              <StageLength value={st.stage_lengths[1]} label="Stage 2 length" onCommit={(v) => set({ stage_lengths: [st.stage_lengths[0], v] })} />
            </span>
          </SettingRow>
        </>
      )}
      <SettingRow label="Min/Max Age" note={`0 = the usual rules (min: ${row.default_min_age_note}; max: none).`}>
        <span className="inline-pair">
          <Stepper label="min age" value={row.key === 'cup' && st.min_age ? Math.max(18, st.min_age) : st.min_age}
            min={row.key === 'cup' ? 0 : 0} max={99}
            onCommit={(v) => set({ min_age: row.key === 'cup' && v > 0 && v < 18 ? 18 : v })} />
          <Stepper label="max age" value={st.max_age} min={0} max={99} onCommit={(v) => set({ max_age: v })} />
        </span>
      </SettingRow>
      <SettingRow label="Max Field Size">
        <Stepper label="max field size" value={st.max_field_size} min={isCup ? 20 : 4} max={isCup ? 43 : 50}
          onCommit={(v) => set({ max_field_size: v })} />
      </SettingRow>
      <SettingRow label="Qualifying Format"
        note={st.qualifying_format === 'heats'
          ? `The field is split into heats by ${isCup ? 'owner' : 'driver'} points; their results set the lineup${isCup ? ' and any DNQs' : ''}.`
          : st.qualifying_format === 'none'
            ? `The lineup is set by ${isCup ? 'owner' : 'driver'} points${isCup ? ' (open cars outside the field don\u2019t qualify)' : ''}.`
            : `Single-car runs set the lineup.${isCup ? ' The Daytona 500 always qualifies this way (its Duels set the grid).' : ''}`}>
        <select className="setting-select" value={st.qualifying_format || 'time_trials'}
          onChange={(e) => set({ qualifying_format: e.target.value })}>
          <option value="time_trials">Time Trials</option>
          <option value="heats">Heat Races</option>
          <option value="none">None</option>
        </select>
      </SettingRow>
      {st.qualifying_format === 'heats' && (
        <SettingRow label="Heat Races">
          <Stepper label="heat races" value={st.heat_races || 4} min={2} max={8} onCommit={(v) => set({ heat_races: v })} />
        </SettingRow>
      )}
      {st.qualifying_format === 'heats' && (
        <SettingRow label="Cars in the Main Event"
          note={isCup ? 'The same as the max field size: the rest of the cars don\u2019t qualify.'
            : 'The best of the heats make the main event; the rest don\u2019t qualify.'}>
          {isCup
            ? <Stepper label="cars in the main event" value={st.max_field_size} min={20} max={43} onCommit={(v) => set({ max_field_size: v })} />
            : <Stepper label="cars in the main event" value={Math.min(st.heat_main_cars || st.max_field_size, st.max_field_size)} min={4}
                max={st.max_field_size} onCommit={(v) => set({ heat_main_cars: v >= st.max_field_size ? null : v })} />}
        </SettingRow>
      )}
      {st.qualifying_format === 'heats' && (
        <SettingRow label="Heat Race Points" note={st.heat_points ? 'Added to drivers\u2019 and owners\u2019 points for the race, like stage points.' : null}>
          <ToggleSetting value={!!st.heat_points} onChange={(v) => set({ heat_points: v })} />
        </SettingRow>
      )}
      {st.qualifying_format === 'heats' && st.heat_points && (
        <SettingRow label="Heat Points by Finish" note="1st place first, comma separated. Finishes past the end of the list score 0.">
          <div style={{ width: '100%' }}>
            <ImportFromSeries
              sources={importSources(data, row, 'heat_points_table',
                (r) => JSON.stringify(r.settings?.heat_points_table || DEFAULT_HEAT_POINTS) !== JSON.stringify(DEFAULT_HEAT_POINTS))}
              onPick={(vals) => set({ heat_points_table: vals })} />
            <HeatPointsInput value={st.heat_points_table || []} onCommit={(v) => set({ heat_points_table: v })} />
          </div>
        </SettingRow>
      )}
      {isCup && (
        <SettingRow label="Road Course Ringers"
          note="On road courses, a car whose driver is weak overall and on road courses can put a road-racing specialist in for the weekend.">
          <ToggleSetting value={!!st.road_course_ringers} onChange={(v) => set({ road_course_ringers: v })} />
        </SettingRow>
      )}
      {isCup && (
        <SettingRow label="One-Offs"
          note="A team or two may run an extra car for one race with an accomplished driver who has no Cup ride.">
          <ToggleSetting value={!!st.one_offs} onChange={(v) => set({ one_offs: v })} />
        </SettingRow>
      )}
      {!isCup && row.custom && !intl && (
        <SettingRow label="Promotions"
          note="Each offseason, the series' best young driver (its champion first) can move up.">
          <ToggleSetting value={st.promotions !== false} onChange={(v) => set({ promotions: v })} />
        </SettingRow>
      )}
      {!isCup && row.custom && !intl && st.promotions !== false && (
        <SettingRow label="Promotes To">
          <select className="setting-select" value={st.promotion_dest || 'arca'}
            onChange={(e) => set({ promotion_dest: e.target.value })}>
            <option value="arca">ARCA Series</option>
            <option value="truck">Truck Series</option>
            <option value="national">National Series</option>
          </select>
        </SettingRow>
      )}
      {!isCup && row.custom && (
        <SettingRow label="6 Hours of NASCAR"
          note="The class this series' drivers race in at the 6 Hours of NASCAR (when it's on), and how many of its top drivers go.">
          <select className="setting-select" value={st.six_hours_class || 'none'}
            onChange={(e) => set({ six_hours_class: e.target.value })}>
            <option value="none">Not invited</option>
            <option value="nextgen">Cup car class (95)</option>
            <option value="stock">Stock (85)</option>
            <option value="truck">Truck (80)</option>
            <option value="international">International (80)</option>
            <option value="electric">Electric (77)</option>
            <option value="open_wheel">Open Wheel (70)</option>
            <option value="late_model">Late Model (65)</option>
          </select>
        </SettingRow>
      )}
      {!isCup && row.custom && (st.six_hours_class || 'none') !== 'none' && (
        <SettingRow label="6 Hours Drivers">
          <Stepper label="6 Hours of NASCAR drivers" value={st.six_hours_count || 2} min={1} max={20}
            onCommit={(v) => set({ six_hours_count: v })} />
        </SettingRow>
      )}
      {isCup && st.one_offs && (
        <SettingRow label="One-Off Race">
          <select className="setting-select" value={st.one_off_race || 'Daytona 500'}
            onChange={(e) => set({ one_off_race: e.target.value })}>
            {[...new Set([st.one_off_race || 'Daytona 500', ...(st.one_off_race_options || [])])].map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
        </SettingRow>
      )}
    </>
  );

  const points = (
    <>
      <div className="setting-section">POINTS</div>
      <SettingRow label="Points System">
        <OptionGroup
          options={row.default_points_iroc ? [['default', 'IROC'], ['custom', 'Custom']] : [['default', 'Default'], ['iroc', 'IROC'], ['custom', 'Custom']]}
          value={row.default_points_iroc ? (row.custom_points && row.points_mode !== 'iroc' ? 'custom' : 'default') : (row.points_mode || (row.custom_points ? 'custom' : 'default'))}
          onChange={(v) => (v === 'default' ? set({ points: null })
            : v === 'iroc' ? set({ points: row.iroc_points || [21, 17, 14, 12, 10, 9, 8, 7, 6, 5, 4, 3] })
            : onPopup({ kind: 'points', field: 'points', row }))} />
        {row.custom_points && row.points_mode !== 'iroc' && <button type="button" className="link-btn" onClick={() => onPopup({ kind: 'points', field: 'points', row })}>Edit</button>}
      </SettingRow>
      {st.stages && (
        <SettingRow label="Stage Points">
          <OptionGroup options={[['default', 'Default'], ['custom', 'Custom']]} value={row.custom_stage_points ? 'custom' : 'default'}
            onChange={(v) => (v === 'default' ? set({ stage_points: null }) : onPopup({ kind: 'points', field: 'stage_points', row }))} />
          {row.custom_stage_points && <button type="button" className="link-btn" onClick={() => onPopup({ kind: 'points', field: 'stage_points', row })}>Edit</button>}
        </SettingRow>
      )}
      {[['fastest_lap_bonus', 'Fastest Lap Bonus'], ['lap_leader_bonus', 'Lap Leader Bonus'],
        ['most_laps_led_bonus', 'Most Laps Led Bonus'], ['pole_bonus', 'Pole Award Bonus']].map(([k, label]) => (
        <SettingRow key={k} label={label}>
          <Stepper label={label.toLowerCase()} value={st[k]} min={0} max={50} onCommit={(v) => set({ [k]: v })} />
        </SettingRow>
      ))}
      {[['dq_points_single', 'DQ Penalty (Single Car)', [20, 75], 'Points docked when a disqualified car also loses points.'],
        ['dq_points_team', 'DQ Penalty (Team)', [75, 150], 'Points docked from each driver when a whole team is disqualified.']].map(([k, label, def, note]) => {
        const [lo, hi] = st[k] || def;
        return (
          <SettingRow key={k} label={label} note={note}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.375rem', flexWrap: 'wrap' }}>
              <Stepper label={`${label.toLowerCase()} low`} value={lo} min={0} max={1000} step={5} onCommit={(v) => set({ [k]: [v, Math.max(v, hi)] })} />
              <span className="muted">to</span>
              <Stepper label={`${label.toLowerCase()} high`} value={hi} min={0} max={1000} step={5} onCommit={(v) => set({ [k]: [Math.min(lo, v), v] })} />
            </span>
          </SettingRow>
        );
      })}
    </>
  );

  const identity = (
    <>
      <div className="setting-section">SERIES IDENTITY</div>
      <SettingRow label="Series Name">
        <TextSetting label="series name" value={row.name} maxLength={40} onCommit={(v) => v && set({ name: v })} />
      </SettingRow>
      <SettingRow label="Championship Trophy">
        <TextSetting label="championship trophy" value={st.trophy} placeholder={row.trophy_default || ''} onCommit={(v) => set({ trophy: v })} />
      </SettingRow>
      {!isCup && (
        <SettingRow label="Series Type" note={row.custom ? null : "A built-in series' type can't change."}>
          <select className="setting-select" value={row.category || 'developmental'} disabled={!row.custom}
            onChange={(e) => set({ category: e.target.value })}>
            <option value="developmental">Developmental Series</option>
            <option value="international">International Series</option>
            <option value="tournament">Tournament</option>
          </select>
        </SettingRow>
      )}
      {st.tournament && (
        <SettingRow label="Held Every" note={`Years between tournaments. Next: ${st.next_run}`}>
          <Stepper value={st.interval} min={1} max={20} label="years between" onCommit={(v) => set({ interval: v })} />
        </SettingRow>
      )}
      {st.tournament && !st.olympics && (() => {
        const custom = !!(st.feeders && st.feeders.length);
        const feeders = custom ? st.feeders : (st.default_feeders || []);
        const toggle = (k) => {
          const next = feeders.includes(k) ? feeders.filter((x) => x !== k) : [...feeders, k];
          set({ feeders: next.length ? next : null });
        };
        return (
          <SettingRow label="Drivers From"
            note={custom ? 'Invites the best of these (series: last season\'s champions and top finishers; * = drivers the game makes from that kind of racing).'
              : "IROC's mix: Cup champion and top 10, other series' champions, stars from other kinds of racing (* = generated)."}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
              {(data.feeder_options || []).map((o) => (
                <button key={o.key} type="button" className={`opt-btn${feeders.includes(o.key) ? ' active' : ''}`}
                  title={o.outside ? 'Generated drivers from this kind of racing' : undefined}
                  onClick={() => toggle(o.key)}>{o.label}{o.outside ? ' *' : ''}</button>
              ))}
            </div>
          </SettingRow>
        );
      })()}
      {st.olympics && (
        <SettingRow label="Field" note="Each country's two best drivers (up to 36), in a host country picked each Games, on four tracks built for it." />
      )}
      {intl && (
        <SettingRow label="Nation(s) Represented" note={row.countries.join(', ')}>
          <button type="button" className="opt-btn active" onClick={() => onPopup({ kind: 'nations', row })}>Edit</button>
        </SettingRow>
      )}
    </>
  );

  const championship = (
    <>
      <div className="setting-section">CHAMPIONSHIP</div>
      {locked && <p className="muted setting-lock">The {fmtLabel} is underway: these can change once the season ends.</p>}
      <SettingRow label="Championship Format">
        <OptionGroup options={FORMAT_OPTIONS} value={fmt} disabled={locked} onChange={(v) => set({ format: v })} />
      </SettingRow>
      {fmt !== 'full_season' && (
        <SettingRow label="Require Full-Time"
          note={st.require_full_time
            ? `Only full-time drivers can make the ${fmt === 'chase' ? 'Chase' : 'Playoffs'}${isCup ? ' (a driver who hands their car to a road course ringer isn\u2019t full-time that season)' : ''}.`
            : `Anyone who scores points can make the ${fmt === 'chase' ? 'Chase' : 'Playoffs'}.`}>
          <ToggleSetting value={!!st.require_full_time} disabled={locked} onChange={(v) => set({ require_full_time: v })} />
        </SettingRow>
      )}
      {fmt === 'chase' && (
        <>
          <SettingRow label="Chase Qualifiers"><Stepper label="Chase qualifiers" value={st.chase_qualifiers} min={2} max={40} disabled={locked} onCommit={(v) => set({ chase_qualifiers: v })} /></SettingRow>
          <SettingRow label="Chase Races"><Stepper label="Chase races" value={st.chase_races} min={1} max={Math.max(1, row.season_races - 1)} disabled={locked} onCommit={(v) => set({ chase_races: v })} /></SettingRow>
          <SettingRow label="Wild Cards" note={st.wild_cards ? `The top ${st.chase_qualifiers - st.wild_cards} in points, then the ${st.wild_cards} drivers outside them with the most wins.` : null}>
            <Stepper label="wild cards" value={st.wild_cards} min={0} max={Math.max(0, st.chase_qualifiers - 1)} disabled={locked} onCommit={(v) => set({ wild_cards: v })} />
          </SettingRow>
        </>
      )}
      {fmt !== 'playoffs' && (
        <SettingRow label="Double Points Finale"><ToggleSetting value={st.double_points_finale} onChange={(v) => set({ double_points_finale: v })} /></SettingRow>
      )}
      {fmt === 'chase' && (
        <SettingRow label="Starting Points">
          <OptionGroup options={[['default', 'Default'], ['custom', 'Custom']]} value={row.custom_chase_start_points ? 'custom' : 'default'}
            disabled={locked} onChange={(v) => (v === 'default' ? set({ chase_start_points: null }) : onPopup({ kind: 'chase_start', row }))} />
          {row.custom_chase_start_points && !locked && <button type="button" className="link-btn" onClick={() => onPopup({ kind: 'chase_start', row })}>Edit</button>}
        </SettingRow>
      )}
      {fmt === 'playoffs' && (
        <>
          <SettingRow label="Playoff Qualifiers"><Stepper label="playoff qualifiers" value={st.playoff_qualifiers} min={2} max={40} disabled={locked} onCommit={(v) => set({ playoff_qualifiers: v })} /></SettingRow>
          <SettingRow label="Playoff Races"><Stepper label="playoff races" value={st.playoff_races} min={1} max={Math.max(1, row.season_races - 1)} disabled={locked} onCommit={(v) => set({ playoff_races: v })} /></SettingRow>
          <SettingRow label="Round Length"><Stepper label="round length" value={st.round_length} min={1} max={20} disabled={locked} onCommit={(v) => set({ round_length: v })} /></SettingRow>
          <SettingRow label="Eliminations per Round"><Stepper label="eliminations per round" value={st.eliminations} min={1} max={30} disabled={locked} onCommit={(v) => set({ eliminations: v })} /></SettingRow>
          <p className="muted playoff-desc">{playoffDescription(st)}</p>
          <SettingRow label="Win-And-In">
            <OptionGroup options={WIN_AND_IN_OPTIONS} value={st.win_and_in} disabled={locked} onChange={(v) => set({ win_and_in: v })} />
          </SettingRow>
          <SettingRow label="Starting Points">
            <OptionGroup options={[['default', 'Default'], ['custom', 'Custom']]} value={row.custom_playoff_start_points ? 'custom' : 'default'}
              disabled={locked} onChange={(v) => (v === 'default' ? set({ playoff_start_points: null }) : onPopup({ kind: 'playoff_start', row }))} />
            {row.custom_playoff_start_points && !locked && <button type="button" className="link-btn" onClick={() => onPopup({ kind: 'playoff_start', row })}>Edit</button>}
          </SettingRow>
          <SettingRow label="Playoff Points"><ToggleSetting value={st.playoff_points} disabled={locked} onChange={(v) => set({ playoff_points: v })} /></SettingRow>
          {st.playoff_points && (
            <>
              <SettingRow label="P.O. Pts. per Win"><Stepper label="playoff points per win" value={st.po_per_win} min={0} max={50} disabled={locked} onCommit={(v) => set({ po_per_win: v })} /></SettingRow>
              {st.stages && <SettingRow label="P.O. Pts. per Stage"><Stepper label="playoff points per stage win" value={st.po_per_stage} min={0} max={50} disabled={locked} onCommit={(v) => set({ po_per_stage: v })} /></SettingRow>}
            </>
          )}
        </>
      )}
    </>
  );

  const schedule = (
    <>
      <div className="setting-section">SCHEDULE</div>
      {st.follows_cup && (() => {
        const kinds = st.follow_types || [];
        const toggle = (k) => {
          const next = kinds.includes(k) ? kinds.filter((x) => x !== k) : [...kinds, k];
          set({ follow_types: next.length ? next : null });
        };
        const pending = st.follow_types_pending !== false && st.follow_types_pending !== undefined;
        return (
          <SettingRow label="Races At"
            note={pending ? `From next season: ${(st.follow_types_pending || []).map((k) => FOLLOW_LABELS[k]).join(', ') || 'its usual weekends'}`
              : kinds.length ? 'Every Cup weekend at these kinds of track' : 'Its usual Cup weekends (pick kinds of track to change)'}>
            <div className="option-group" style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
              {Object.entries(FOLLOW_LABELS).map(([k, label]) => (
                <button key={k} type="button" className={`opt-btn${kinds.includes(k) ? ' active' : ''}`} onClick={() => toggle(k)}>{label}</button>
              ))}
            </div>
          </SettingRow>
        );
      })()}
      {!isCup && row.custom && !intl && (
        <SettingRow label="Tracks">
          <select className="setting-select" value={row.own_tracks ? 'own' : 'cup'}
            onChange={(e) => set({ own_tracks: e.target.value === 'own' })}>
            <option value="cup">Follows the Cup schedule</option>
            <option value="own">Its own tracks</option>
          </select>
        </SettingRow>
      )}
      {row.key === 'college' ? (
        <SettingRow label="Colleges & Schedule" note="Conferences, colleges (colors, locations, home tracks), the season's format and this season's races.">
          <button type="button" className="opt-btn active" onClick={() => onPopup({ kind: 'college', row })}>Edit</button>
        </SettingRow>
      ) : (
      <SettingRow label="Track Pool">
        <button type="button" className="opt-btn active" onClick={() => onPopup({ kind: 'track', row })}>Edit</button>
      </SettingRow>
      )}
      {row.roster_editable && row.key !== 'college' && (
        <SettingRow label="Starting Drivers" note="Optional: set up the series' drivers before its first race.">
          <button type="button" className="opt-btn active" onClick={() => onPopup({ kind: 'drivers', row })}>Edit</button>
        </SettingRow>
      )}
    </>
  );

  const driversSection = (
    <>
      <div className="setting-section">DRIVERS</div>
      <SettingRow label="Driver Genders">
        <OptionGroup options={GENDER_OPTIONS} value={st.genders} onChange={(v) => set({ genders: v })} />
      </SettingRow>
      <SettingRow label="Nationality Mix"
        note={mixSummary(st.nationality_mix) ? `${mixSummary(st.nationality_mix)}${(st.home_states || []).length ? ` (U.S.: ${st.home_states.length} states)` : ''}`
          : (!intl && ((st.nationalities || []).length || st.foreign_share != null))
            ? `${st.foreign_share ?? data.default_foreign_share}% foreign${(st.nationalities || []).length ? `: ${st.nationalities.join(', ')}` : ''}` : null}>
        <button type="button" className="opt-btn active" onClick={() => onPopup({ kind: 'nationalities', row })}>Edit</button>
      </SettingRow>
    </>
  );

  return (
    <div className={`series-card${open ? ' open' : ''}`}>
      <div className="series-card-head">
        <button type="button" className="series-card-title" aria-expanded={open} onClick={onToggle}>
          {row.name.toUpperCase()} SETTINGS
        </button>
        {row.can_disable && (
          <div className="series-card-toggle">
            <OptionGroup options={[['on', 'On'], ['off', 'Off']]} value={willRun ? 'on' : 'off'}
              onChange={(v) => set({ enabled: v === 'on' })} />
          </div>
        )}
        <button type="button" className={`series-card-chevron${open ? ' open' : ''}`} aria-label={open ? 'Collapse' : 'Expand'} onClick={onToggle}>
          <svg viewBox="0 0 24 14" aria-hidden="true"><path d="M2 2l10 10 10-10" /></svg>
        </button>
      </div>
      {row.next_season != null && (
        <p className="muted series-card-note">
          Turns {row.next_season ? 'on' : 'off'} next season (it's {row.enabled ? 'on' : 'off'} for the rest of this one).
        </p>
      )}
      {open && (
        <div className="series-card-body">
          <div className="series-card-col">
            {rules}
            {points}
            {!isCup && identity}
          </div>
          <div className="series-card-col">
            {championship}
            {schedule}
            {isCup && identity}
            {driversSection}
          </div>
        </div>
      )}
    </div>
  );
}

function StageLength({ value, onCommit, label }) {
  const [draft, setDraft] = useState(String(value));
  useEffect(() => { setDraft(String(value)); }, [value]);
  const commit = () => {
    const n = parseInt(draft, 10);
    if (Number.isNaN(n) || n === value) { setDraft(String(value)); return; }
    onCommit(n);
  };
  return (
    <span className="pct-input">
      <input type="number" min={5} max={80} value={draft} aria-label={label} onChange={(e) => setDraft(e.target.value)}
        onBlur={commit} onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }} />
      <span>%</span>
    </span>
  );
}

function SeriesTab() {
  const { data: loaded, error, loading, refetch } = useApiData(() => api.seriesSettings(), []);
  const [data, setData] = useState(null);
  const [open, setOpen] = useState({});
  const [errors, setErrors] = useState({});
  const [popup, setPopup] = useState(null);
  const [busy, setBusy] = useState(false);
  const [popupError, setPopupError] = useState(null);
  const current = data || loaded;

  if (loading && !current) return <Loading />;
  if (error && !current) return <ErrorBox error={error} onRetry={refetch} />;
  if (!current) return null;

  const update = async (key, patch) => {
    setErrors((e) => ({ ...e, [key]: null }));
    try {
      const res = await api.updateSeriesSettings(key, patch);
      setData(res);
      if ('name' in patch || 'enabled' in patch || 'category' in patch || 'countries' in patch) await refreshSeriesInfo();
      return true;
    } catch (e) {
      setErrors((x) => ({ ...x, [key]: e }));
      // Put the controls back to what was saved.
      try { setData(await api.seriesSettings()); } catch { /* keep what's shown */ }
      return false;
    }
  };
  const savePopup = async (patch) => {
    setBusy(true); setPopupError(null);
    try {
      const res = await api.updateSeriesSettings(popup.row.key, patch);
      setData(res);
      if ('countries' in patch) await refreshSeriesInfo();
      setPopup(null);
    } catch (e) { setPopupError(e); }
    finally { setBusy(false); }
  };
  const closePopup = async () => {
    const wasTrack = popup?.kind === 'track';
    setPopup(null); setPopupError(null);
    if (wasTrack) { try { setData(await api.seriesSettings()); } catch { /* ignore */ } }
  };

  const exportSeries = async (row) => {
    setErrors((e) => ({ ...e, [row.key]: null }));
    try {
      const file = await api.exportSeries(row.key);
      const safe = (row.name || 'series').replace(/[^A-Za-z0-9 _-]+/g, '').trim().replace(/\s+/g, '_') || 'series';
      downloadJson(`${safe}.nmseries.json`, file);
    } catch (e) { setErrors((x) => ({ ...x, [row.key]: e })); }
  };

  const renderPopup = () => {
    if (!popup) return null;
    const row = current.series.find((r) => r.key === popup.row.key) || popup.row;
    const st = row.settings;
    if (popup.kind === 'points') {
      const stage = popup.field === 'stage_points';
      return (
        <Modal title={`${row.name} — ${stage ? 'Stage Points' : 'Points System'}`} onClose={closePopup}>
          <p className="muted" style={{ marginTop: 0 }}>
            {stage ? 'Bonus points for the top finishers of each stage.' : 'Points for each finishing position (positions past the end score 0).'}
          </p>
          <NumberListEditor values={st[popup.field]} resizable busy={busy}
            imports={importSources(current, row, popup.field, stage ? 'custom_stage_points' : (r) => r.custom_points || customDq(r))}
            importExtra={stage ? null : dqOf}
            defaults={stage ? current.default_stage_points : current.default_points}
            onSave={(list, extra) => savePopup({ [popup.field]: list, ...(extra || {}) })} onCancel={closePopup} />
          <ErrorBox error={popupError} />
        </Modal>
      );
    }
    if (popup.kind === 'chase_start') {
      return (
        <Modal title={`${row.name} — Chase Starting Points`} onClose={closePopup}>
          <p className="muted" style={{ marginTop: 0 }}>The points each Chase seed is reset to when the regular season ends.</p>
          <NumberListEditor values={st.chase_start_points} max={99999} busy={busy} labels={(i) => `Seed ${i + 1}`}
            imports={importSources(current, row, 'chase_start_points', 'custom_chase_start_points')}
            onSave={(list) => savePopup({ chase_start_points: list })} onCancel={closePopup} />
          <ErrorBox error={popupError} />
        </Modal>
      );
    }
    if (popup.kind === 'playoff_start') {
      const shape = playoffShape(st.playoff_qualifiers, st.playoff_races, st.round_length, st.eliminations);
      const label = (i) => (i >= shape.rounds ? 'Championship round' : `Round of ${st.playoff_qualifiers - i * st.eliminations}`);
      return (
        <Modal title={`${row.name} — Playoff Starting Points`} onClose={closePopup}>
          <p className="muted" style={{ marginTop: 0 }}>
            What the drivers left are reset to at the start of each round (plus their playoff points, if on — except
            in the championship round).
          </p>
          <NumberListEditor values={st.playoff_start_points} max={99999} busy={busy} labels={label}
            imports={importSources(current, row, 'playoff_start_points', 'custom_playoff_start_points')}
            onSave={(list) => savePopup({ playoff_start_points: list })} onCancel={closePopup} />
          <ErrorBox error={popupError} />
        </Modal>
      );
    }
    if (popup.kind === 'nationalities') {
      return (
        <Modal title={`${row.name} — Nationality Mix`} onClose={closePopup}>
          <NationalitiesEditor row={row} countries={current.countries} usStates={current.us_states} defaultShare={current.default_foreign_share}
            busy={busy} onSave={savePopup} onCancel={closePopup} />
          <ErrorBox error={popupError} />
        </Modal>
      );
    }
    if (popup.kind === 'nations') {
      return (
        <Modal title={`${row.name} — Nation(s) Represented`} onClose={closePopup}>
          <NationsEditor row={row} countries={current.countries} busy={busy} onSave={savePopup} onCancel={closePopup} />
          <ErrorBox error={popupError} />
        </Modal>
      );
    }
    if (popup.kind === 'drivers') {
      return (
        <Modal title={`${row.name} — Starting Drivers`} onClose={closePopup} wide>
          <StartingDriversPopup seriesKey={row.key} />
        </Modal>
      );
    }
    if (popup.kind === 'college') {
      return (
        <Modal title={`${row.name} — Colleges & Schedule`} onClose={closePopup} wide>
          <CollegeEditor />
        </Modal>
      );
    }
    if (popup.kind === 'track') {
      const kind = row.schedule_editor;
      return (
        <Modal title={`${row.name} — Track Pool`} onClose={closePopup} wide>
          {kind === 'weekly' && (
            <p className="muted" style={{ marginTop: 0 }}>
              The {row.name} races on Cup weekends: tick its column for each weekend it races (the race's name and laps
              are set per track in the Editor).
            </p>
          )}
          {(kind === 'cup' || kind === 'weekly') && <ScheduleEditor />}
          {kind === 'own_car' && <OwnCarScheduleEditor seriesKey={row.key} onClose={closePopup} />}
          {kind === 'extra' && <ExtraSeriesEditor seriesKey={row.key} onClose={closePopup} />}
        </Modal>
      );
    }
    return null;
  };

  return (
    <div className="box">
      <div className="box-title">SERIES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Every series' rules, points, championship and drivers. Changes save as you make them.
        {current.applies_now ? '' : ' Turning a series on or off now takes effect next season.'}
      </p>
      {current.series.map((row) => (
        <div key={row.key}>
          <SeriesSettingsCard row={row} data={current} open={!!open[row.key]}
            onToggle={() => setOpen((o) => ({ ...o, [row.key]: !o[row.key] }))}
            onUpdate={update} onPopup={(p) => { setPopupError(null); setPopup(p); }} />
          {row.custom && open[row.key] && (
            <div className="cta-row" style={{ margin: '-0.25rem 0 0.75rem' }}>
              <button type="button" className="cta secondary" onClick={() => exportSeries(row)}>EXPORT THIS SERIES</button>
            </div>
          )}
          {errors[row.key] && <ErrorBox error={errors[row.key]} />}
        </div>
      ))}
      <CreateSeriesForm countries={current.countries || []} onCreated={async (key) => {
        try { setData(await api.seriesSettings()); } catch { /* ignore */ }
        setOpen((o) => ({ ...o, [key]: true }));
      }} />
      <ImportSeriesForm onImported={async (key) => {
        try { setData(await api.seriesSettings()); } catch { /* ignore */ }
        setOpen((o) => ({ ...o, [key]: true }));
      }} />
      {renderPopup()}
    </div>
  );
}

function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Adds a series exported from any league (EXPORT THIS SERIES) to this one.
function ImportSeriesForm({ onImported }) {
  const fileRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [note, setNote] = useState(null);
  const pick = async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true); setError(null); setNote(null);
    try {
      let data;
      try { data = JSON.parse(await file.text()); } catch { throw new Error("That file isn't a series file exported from NManager."); }
      const res = await api.importSeries(data);
      await refreshSeriesInfo();
      const left = [
        res.skipped_tracks?.length ? `tracks left out: ${res.skipped_tracks.join(', ')}` : '',
        res.skipped_settings?.length ? `settings this league couldn't take: ${res.skipped_settings.join(', ')}` : '',
      ].filter(Boolean).join('; ');
      setNote(`${res.name} added (off until you turn it on)${left ? ` — ${left}` : ''}.`);
      onImported(res.key);
    } catch (err) { setError(err); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ marginTop: '1rem' }}>
      <div className="section-heading">IMPORT A SERIES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Add a series exported from another save (open one of your own series and use EXPORT THIS SERIES): its
        tracks, schedule, race distances and settings come with it. Its drivers are made fresh for this league, and a
        track this league already has is shared instead of copied.
      </p>
      <input ref={fileRef} type="file" accept="application/json,.json" style={{ display: 'none' }} onChange={pick} />
      {note && <p className="muted">{note}</p>}
      <ErrorBox error={error} />
      <button className="cta" disabled={busy} onClick={() => fileRef.current && fileRef.current.click()}>
        {busy ? 'IMPORTING...' : 'IMPORT SERIES FILE'}
      </button>
    </div>
  );
}

function CreateSeriesForm({ countries, onCreated }) {
  const [form, setForm] = useState({ name: '', category: 'international', countries: [], races_per_weekend: 1, own_tracks: false });
  const ownTracks = form.category === 'international' || form.own_tracks;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (patch) => setForm((p) => ({ ...p, ...patch }));
  const create = async () => {
    setBusy(true); setError(null);
    try {
      const res = await api.extraSeries('create', null, { ...form, own_tracks: form.category !== 'international' && form.own_tracks });
      await refreshSeriesInfo();
      setForm((p) => ({ ...p, name: '' }));
      onCreated(res.detail.key);
    } catch (e) { setError(e); }
    finally { setBusy(false); }
  };
  return (
    <div style={{ marginTop: '1rem' }}>
      <div className="section-heading">CREATE A SERIES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        An International Series races its own tracks with drivers from the countries you pick; a
        Development Series races with its own U.S. drivers, either at the Cup track on the weekends you pick or, if you
        give it its own tracks, on a schedule of its own like an International Series. A Tournament is a short
        invitation-only series (like IROC) whose drivers come from other series, held every year or every few. All work like
        the EV and Junior Series: drivers in their own cars, no stages or Chase. A new series starts off — add its
        tracks and schedule, then turn it on.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        <label style={{ fontSize: '0.9rem' }}>Name:<br />
          <input type="text" maxLength={40} value={form.name} style={{ width: '100%' }} onChange={(e) => set({ name: e.target.value })} /></label>
        <label style={{ fontSize: '0.9rem' }}>Type:<br />
          <select value={form.category} style={{ width: '100%' }} onChange={(e) => set({ category: e.target.value })}>
            <option value="international">International Series</option>
            <option value="developmental">Development Series</option>
            <option value="tournament">Tournament</option>
          </select></label>
        {(form.category === 'developmental' || form.category === 'tournament') && (
          <label style={{ fontSize: '0.9rem' }}>Schedule:<br />
            <select value={form.own_tracks ? 'own' : 'cup'} style={{ width: '100%' }} onChange={(e) => set({ own_tracks: e.target.value === 'own' })}>
              <option value="cup">Follow the Cup schedule</option>
              <option value="own">Its own tracks</option>
            </select></label>
        )}
        {ownTracks && (
          <>
            <label style={{ fontSize: '0.9rem' }}>Races per weekend:<br />
              <select value={form.races_per_weekend} style={{ width: '100%' }} onChange={(e) => set({ races_per_weekend: parseInt(e.target.value, 10) })}>
                <option value={1}>One</option><option value={2}>Two (doubleheaders)</option>
              </select></label>
          </>
        )}
      </div>
      {form.category === 'international' && (
        <CountryPicker countries={countries} value={form.countries} onChange={(list) => set({ countries: list })} />
      )}
      <ErrorBox error={error} />
      <button className="cta" disabled={busy || !form.name.trim() || (form.category === 'international' && !form.countries.length)}
        onClick={create}>{busy ? 'CREATING...' : 'CREATE SERIES'}</button>
    </div>
  );
}

// Tick every country an International Series' drivers come from.
function CountryPicker({ countries, value, onChange }) {
  return (
    <div style={{ marginBottom: '0.5rem' }}>
      <div style={{ fontSize: '0.9rem', marginBottom: '0.25rem' }}>Drivers from (pick one or more):</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(9.5rem, 1fr))', gap: '0.25rem' }}>
        {countries.map((c) => (
          <label key={c} style={{ fontSize: '0.85rem', display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
            <input type="checkbox" checked={value.includes(c)}
              onChange={(e) => onChange(e.target.checked ? [...value, c] : value.filter((x) => x !== c))} />
            {c === 'Europe' ? 'Europe (all)' : c}
          </label>
        ))}
      </div>
    </div>
  );
}

// Optional: a new series' starting drivers, before it races (generate a
// roster now, or add, edit and remove drivers by hand).
function StartingDriversEditor({ detail, busy, call }) {
  const blank = { name: '', age: 22, skill: 60, gender: 'male', home: '', number: '' };
  const [edits, setEdits] = useState({});
  const [adding, setAdding] = useState(blank);
  const rows = detail.roster || [];
  const field = (name, k) => (edits[name] && k in edits[name] ? edits[name][k] : rows.find((r) => r.name === name)?.[k] ?? '');
  const setField = (name, k, v) => setEdits((p) => ({ ...p, [name]: { ...(p[name] || {}), [k]: v } }));
  const save = async (name) => {
    if (await call('roster_update', { driver: name, updates: edits[name] }, 'Driver saved.')) {
      setEdits((p) => { const { [name]: _x, ...rest } = p; return rest; });
    }
  };
  const cell = { padding: '2px 4px' };
  const input = (name, k, props = {}) => (
    <input value={field(name, k)} onChange={(e) => setField(name, k, e.target.value)} style={{ width: '100%', minWidth: 0 }} {...props} />
  );
  return (
    <div style={{ marginTop: '0.75rem' }}>
      <p className="muted" style={{ marginTop: 0 }}>
        {rows.length
          ? 'Edit, add or remove drivers before the series\u2019 first race. The best become its full-timers; the rest race part-time.'
          : 'Drivers are made for the series when it\u2019s turned on. To set them up yourself, generate a starting roster now or add drivers one at a time.'}
      </p>
      {!rows.length && (
        <div className="cta-row"><button className="cta secondary" disabled={busy} onClick={() => call('roster_generate', {}, 'Starting drivers generated.')}>GENERATE STARTING DRIVERS</button></div>
      )}
      {rows.length > 0 && (
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>Name</th><th>Age</th><th>Rating</th><th>Gender</th><th>Home</th><th>#</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name}>
                  <td style={{ ...cell, minWidth: '9rem' }}>{input(r.name, 'name', { maxLength: 40 })}</td>
                  <td style={{ ...cell, width: '3.5rem' }}>{input(r.name, 'age', { inputMode: 'numeric' })}</td>
                  <td style={{ ...cell, width: '3.5rem' }}>{input(r.name, 'skill', { inputMode: 'numeric' })}</td>
                  <td style={cell}>
                    <select value={field(r.name, 'gender')} onChange={(e) => setField(r.name, 'gender', e.target.value)}>
                      <option value="male">M</option><option value="female">F</option>
                    </select>
                  </td>
                  <td style={{ ...cell, minWidth: '8rem' }}>{input(r.name, 'home', { maxLength: 60 })}</td>
                  <td style={{ ...cell, width: '3.25rem' }}>{input(r.name, 'number', { inputMode: 'numeric', maxLength: 3, placeholder: 'Auto' })}</td>
                  <td style={{ ...cell, whiteSpace: 'nowrap' }}>
                    {edits[r.name] && <button className="cta" style={{ fontSize: '0.75rem', padding: '2px 8px' }} disabled={busy} onClick={() => save(r.name)}>SAVE</button>}{' '}
                    <button className="cta secondary" style={{ fontSize: '0.75rem', padding: '2px 8px' }} disabled={busy}
                      onClick={() => call('roster_remove', { driver: r.name }, `${r.name} removed.`)}>REMOVE</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      )}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.375rem', alignItems: 'flex-end', marginTop: '0.5rem' }}>
        <label style={{ fontSize: '0.85rem' }}>Name<br /><input value={adding.name} maxLength={40} onChange={(e) => setAdding((p) => ({ ...p, name: e.target.value }))} /></label>
        <label style={{ fontSize: '0.85rem' }}>Age<br /><input value={adding.age} inputMode="numeric" style={{ width: '3.5rem' }} onChange={(e) => setAdding((p) => ({ ...p, age: e.target.value }))} /></label>
        <label style={{ fontSize: '0.85rem' }}>Rating<br /><input value={adding.skill} inputMode="numeric" style={{ width: '3.5rem' }} onChange={(e) => setAdding((p) => ({ ...p, skill: e.target.value }))} /></label>
        <label style={{ fontSize: '0.85rem' }}>Gender<br />
          <select value={adding.gender} onChange={(e) => setAdding((p) => ({ ...p, gender: e.target.value }))}><option value="male">M</option><option value="female">F</option></select></label>
        <label style={{ fontSize: '0.85rem' }}>Home<br /><input value={adding.home} maxLength={60} placeholder="e.g. Ohio" onChange={(e) => setAdding((p) => ({ ...p, home: e.target.value }))} /></label>
        <label style={{ fontSize: '0.85rem' }}>#<br /><input value={adding.number} maxLength={3} placeholder="Auto" style={{ width: '3.25rem' }} onChange={(e) => setAdding((p) => ({ ...p, number: e.target.value }))} /></label>
        <button className="cta secondary" disabled={busy || !adding.name.trim()}
          onClick={async () => { if (await call('roster_add', adding, `${adding.name} added.`)) setAdding(blank); }}>ADD DRIVER</button>
      </div>
    </div>
  );
}

function StartingDriversPopup({ seriesKey }) {
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.extraSeries('get', seriesKey).then((r) => setDetail(r.detail)).catch(setError); }, [seriesKey]);
  const call = async (action, data, message) => {
    setBusy(true); setError(null); setNotice(null);
    try {
      const res = await api.extraSeries(action, seriesKey, data);
      setDetail(res.detail);
      if (message) setNotice(message);
    } catch (e) { setError(e); throw e; }
    finally { setBusy(false); }
  };
  if (!detail) return error ? <ErrorBox error={error} /> : <Loading />;
  return (
    <div>
      {!detail.roster_editable
        ? <p className="muted">This series has raced, so its drivers can't be set up here anymore.</p>
        : <StartingDriversEditor detail={detail} busy={busy} call={(...a) => call(...a).then(() => true).catch(() => false)} />}
      {notice && <p className="muted">{notice}</p>}
      <ErrorBox error={error} />
    </div>
  );
}

// College Series: conferences, colleges, the season's format and this
// season's races still to run.
const blankCollege = (conference) => ({ name: '', conference, location: '', home_track: '', bg: '#333333', fg: '#FFFFFF' });
const COLLEGE_TRACK_TYPES = [['short_track', 'Short Track'], ['dirt_track', 'Dirt Track'], ['road_course', 'Road Course'], ['intermediate', 'Intermediate'], ['superspeedway', 'Superspeedway']];

function CollegeEditor() {
  const [data, setData] = useState(null);
  const [colleges, setColleges] = useState([]);
  const [confs, setConfs] = useState([]);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState('All');
  const adopt = (d) => {
    setData(d);
    setColleges(d.colleges.map((c) => {
      const t = d.track_info[c.home_track] || {};
      return { ...c, old_name: c.name, track_type: t.type, track_length: t.track_length };
    }));
    setConfs(d.conferences.map((c) => ({ name: c, old: c })));
  };
  useEffect(() => { api.collegeSettings().then(adopt).catch(setError); }, []);
  const save = async (change, msg) => {
    setBusy(true); setError(null); setNotice(null);
    try { adopt(await api.setCollegeSettings(change)); setNotice(msg); } catch (e) { setError(e); }
    setBusy(false);
  };
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const setCol = (i, patch) => setColleges((cs) => cs.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const shown = colleges.map((c, i) => [c, i]).filter(([c]) => filter === 'All' || c.conference === filter);
  const saveConfs = () => {
    const renames = {};
    confs.forEach((c) => { if (c.old && c.name.trim() && c.old !== c.name.trim()) renames[c.old] = c.name.trim(); });
    save({ conferences: confs.map((c) => c.name.trim()).filter(Boolean), conference_renames: renames }, 'Conferences saved.');
  };
  const confNames = data.conferences;
  return (
    <div>
      {error && <ErrorBox error={error} />}
      {notice && <p className="gold">{notice}</p>}
      <div className="section-heading">FORMAT</div>
      <SettingRow label="Conference Races" note="Each conference's races at the start of the season; they decide the conference champions.">
        <Stepper value={data.conference_races} min={1} max={30} label="Conference races" disabled={busy}
          onCommit={(v) => save({ conference_races: v }, 'Saved.')} />
      </SettingRow>
      <SettingRow label="Playoff Races" note="Points reset; these races decide the national champion.">
        <Stepper value={data.playoff_races} min={0} max={15} label="Playoff races" disabled={busy}
          onCommit={(v) => save({ playoff_races: v }, 'Saved.')} />
      </SettingRow>
      <SettingRow label="Playoff Spots per Conference">
        <Stepper value={data.playoff_spots} min={1} max={40} label="Playoff spots" disabled={busy}
          onCommit={(v) => save({ playoff_spots: v }, 'Saved.')} />
      </SettingRow>
      <SettingRow label="At-Large Spots" note="The best drivers outside their conference's spots, on overall points.">
        <Stepper value={data.at_large} min={0} max={20} label="At-large spots" disabled={busy}
          onCommit={(v) => save({ at_large: v }, 'Saved.')} />
      </SettingRow>
      <SettingRow label="Road Course Length" note="Miles. Ovals run 200 laps under a mile, 200 miles otherwise.">
        <Stepper value={data.road_course_miles} min={25} max={600} step={25} label="Road course miles" disabled={busy}
          onCommit={(v) => save({ road_course_miles: v }, 'Saved.')} />
      </SettingRow>
      <SettingRow label="Seasons of Eligibility">
        <Stepper value={data.eligibility} min={1} max={8} label="Seasons of eligibility" disabled={busy}
          onCommit={(v) => save({ eligibility: v }, 'Saved.')} />
      </SettingRow>
      {data.season_started && <p className="muted">This season has started: format and college changes lay out next season's schedule.</p>}

      <div className="section-heading">CONFERENCES</div>
      {confs.map((c, i) => (
        <div key={i} style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.375rem' }}>
          <input type="text" className="setting-text" value={c.name} maxLength={20} aria-label="Conference name"
            onChange={(e) => setConfs((cs) => cs.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
          {confs.length > 1 && (
            <button type="button" className="link-btn" onClick={() => setConfs((cs) => cs.filter((_, j) => j !== i))}>Remove</button>
          )}
        </div>
      ))}
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <button type="button" className="opt-btn" onClick={() => setConfs((cs) => [...cs, { name: '', old: null }])}>Add Conference</button>
        <button type="button" className="opt-btn active" disabled={busy} onClick={saveConfs}>Save Conferences</button>
      </div>
      <p className="muted">A removed conference's colleges move to the first conference.</p>

      <div className="section-heading">COLLEGES ({colleges.length})</div>
      <div className="year-sort-row" style={{ gap: '0.375rem' }}>
        {['All', ...confNames].map((c) => (
          <button key={c} type="button" className={`year-sort-btn${filter === c ? ' active' : ''}`} onClick={() => setFilter(c)}>{c}</button>
        ))}
      </div>
      <datalist id="college-tracks">{data.tracks.map((t) => <option key={t} value={t} />)}</datalist>
      <div className="table-scroll" style={{ maxHeight: '24rem', overflowY: 'auto' }}>
        <SortTable>
          <thead><tr><th>Number</th><th>College</th><th>Conference</th><th>Location</th><th>Home Track</th><th>Type</th><th>Length (mi)</th><th>Color</th><th>Number Color</th><th /></tr></thead>
          <tbody>
            {shown.map(([c, i]) => (
              <tr key={i}>
                <td><span style={{ background: c.bg, color: c.fg, border: `2px solid ${c.fg}`, padding: '0 0.4rem', borderRadius: '0.25rem', fontWeight: 600 }}>17</span></td>
                <td><input type="text" className="setting-text" value={c.name} maxLength={30} aria-label="College name" style={{ minWidth: '9rem' }} onChange={(e) => setCol(i, { name: e.target.value })} /></td>
                <td>
                  <select className="setting-select" style={{ minWidth: '5.5rem' }} value={c.conference} onChange={(e) => setCol(i, { conference: e.target.value })}>
                    {confNames.map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </td>
                <td><input type="text" className="setting-text" value={c.location} placeholder="State, USA" aria-label="Location" style={{ minWidth: '9rem' }} onChange={(e) => setCol(i, { location: e.target.value })} /></td>
                <td><input type="text" className="setting-text" list="college-tracks" value={c.home_track} aria-label="Home track" style={{ minWidth: '9rem' }}
                  onChange={(e) => {
                    const t = data.track_info[e.target.value];
                    setCol(i, { home_track: e.target.value, ...(t ? { track_type: t.type, track_length: t.track_length } : {}) });
                  }} /></td>
                {(() => {
                  const t = data.track_info[c.home_track];
                  const known = data.tracks.includes(c.home_track);
                  const editable = t ? t.editable : !known;
                  if (!editable) {
                    const label = (COLLEGE_TRACK_TYPES.find(([k]) => k === c.track_type) || [null, known ? 'Set by the track' : ''])[1];
                    return (<><td className="muted">{label}</td><td className="muted">{c.track_length ?? ''}</td></>);
                  }
                  return (<>
                    <td>
                      <select className="setting-select" style={{ minWidth: '8rem' }} value={c.track_type || 'short_track'} onChange={(e) => setCol(i, { track_type: e.target.value })}>
                        {COLLEGE_TRACK_TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                      </select>
                    </td>
                    <td><input type="number" className="setting-text" style={{ width: '5rem' }} step="0.001" min="0.1" max="5"
                      value={c.track_length ?? ''} aria-label="Track length" onChange={(e) => setCol(i, { track_length: e.target.value })} /></td>
                  </>);
                })()}
                <td><input type="color" value={c.bg} aria-label="College color" onChange={(e) => setCol(i, { bg: e.target.value.toUpperCase() })} /></td>
                <td><input type="color" value={c.fg} aria-label="Number color" onChange={(e) => setCol(i, { fg: e.target.value.toUpperCase() })} /></td>
                <td><button type="button" className="link-btn" onClick={() => setColleges((cs) => cs.filter((_, j) => j !== i))}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}>
        <button type="button" className="opt-btn" onClick={() => setColleges((cs) => [...cs, blankCollege(filter === 'All' ? confNames[0] : filter)])}>Add College</button>
        <button type="button" className="opt-btn active" disabled={busy}
          onClick={() => save({ colleges }, 'Colleges saved.')}>Save Colleges</button>
      </div>
      <p className="muted">A home track the Cup or another series already uses keeps its real type and length; set them for the colleges' own tracks. Removed colleges' drivers leave the series next season.</p>

      {data.schedule.length > 0 && (
        <>
          <div className="section-heading">THIS SEASON</div>
          <div className="table-scroll" style={{ maxHeight: '22rem', overflowY: 'auto' }}>
            <SortTable>
              <thead><tr><th>Week</th><th>Conference</th><th>Race</th><th>Host</th></tr></thead>
              <tbody>
                {data.schedule.map((r) => (
                  <tr key={r.index} className={r.done ? 'muted' : ''}>
                    <td>{r.done ? r.week : (
                      <Stepper value={r.week} min={1} max={60} label="Week" disabled={busy}
                        onCommit={(v) => save({ schedule: [{ index: r.index, week: v }] }, 'Race moved.')} />
                    )}</td>
                    <td>{r.conference}</td>
                    <td>{r.race_name} <span className="muted">({r.track})</span></td>
                    <td>{r.done ? r.host : (
                      <select className="setting-select" value={r.host || ''} disabled={busy}
                        onChange={(e) => save({ schedule: [{ index: r.index, host: e.target.value }] }, 'Host changed.')}>
                        {data.colleges.filter((c) => r.conference === 'Playoffs' || c.conference === r.conference)
                          .map((c) => <option key={c.name} value={c.name}>{c.name} ({c.home_track})</option>)}
                      </select>
                    )}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          <p className="muted">Each season's schedule is drawn fresh from the colleges' home tracks; races already run can't change.</p>
        </>
      )}
    </div>
  );
}

function ExtraSeriesEditor({ seriesKey, onClose }) {
  const { info } = useSeriesInfo();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [rounds, setRounds] = useState([]);
  const [weeks, setWeeks] = useState([]);
  // Lengths set for single races: {track: [its 1st race of the season, 2nd, ...]}.
  const [lengths, setLengths] = useState({});
  const [settings, setSettings] = useState({});
  const [newTrack, setNewTrack] = useState({ mode: 'new', name: '', type: 'short_track', track_length: 0.5, existing: '' });
  const [addAt, setAddAt] = useState('');

  const adopt = (d) => {
    setDetail(d);
    setRounds(d.rounds || []);
    setWeeks(d.weeks || []);
    setLengths(d.race_lengths || {});
    setSettings({
      races_per_weekend: d.races_per_weekend, race_miles: d.race_miles, road_course_miles: d.road_course_miles, short_track_laps: d.short_track_laps,
      ft_low: (d.full_time_range || [15, 20])[0], ft_high: (d.full_time_range || [15, 20])[1], countries: d.countries || [],
    });
    setAddAt((d.tracks[0] || {}).name || '');
  };
  useEffect(() => {
    api.extraSeries('get', seriesKey).then((r) => adopt(r.detail)).catch(setError);
  }, [seriesKey]);

  const call = async (action, data, message) => {
    setBusy(true); setError(null); setNotice(null);
    try {
      const res = action === 'delete' ? await api.extraSeries('delete', seriesKey) : await api.extraSeries(action, seriesKey, data);
      if (action === 'delete') { await refreshSeriesInfo(); onClose(); return; }
      adopt(res.detail);
      if (message) setNotice(res.applies_now === false ? `${message} It takes effect next season (this season's races have started).` : message);
      await refreshSeriesInfo();
    } catch (e) { setError(e); }
    finally { setBusy(false); }
  };

  if (error && !detail) return <ErrorBox error={error} />;
  if (!detail) return <Loading />;
  const intl = detail.category === 'international';
  // Its own tracks and schedule (International, or a Development Series set to).
  const own = !!detail.own_tracks || intl;
  const move = (i, d) => setRounds((r) => {
    const next = [...r]; const j = i + d;
    if (j < 0 || j >= next.length) return r;
    [next[i], next[j]] = [next[j], next[i]];
    return next;
  });
  const per = settings.races_per_weekend || 1;
  // Which of its track's races this is (0 = the track's first that season).
  const visitOf = (list, i) => list.slice(0, i).filter((n) => n === list[i]).length;
  const lengthOf = (track, v) => (lengths[track] || [])[v] ?? '';
  const setLength = (track, v, value) => setLengths((p) => {
    const arr = [...(p[track] || [])];
    while (arr.length <= v) arr.push(null);
    arr[v] = value === '' ? null : value;
    return { ...p, [track]: arr };
  });
  // A plain function (not a component), so typing keeps the box focused.
  const lengthInput = (track, v, placeholder, unit) => (
    <span style={{ whiteSpace: 'nowrap' }}>
      <input type="number" min={10} max={1000} value={lengthOf(track, v)} placeholder={String(placeholder ?? '')}
        style={{ width: '4.5rem' }} aria-label={`${track} race length`}
        onChange={(e) => setLength(track, v, e.target.value === '' ? '' : parseInt(e.target.value, 10) || '')} />
      <span className="muted"> {unit}</span>
    </span>
  );

  return (
    <div className="box" style={{ marginBottom: '1rem' }}>
      <div className="box-title">{detail.name.toUpperCase()} — SCHEDULE & TRACKS</div>
      <ErrorBox error={error} />
      {notice && <p className="muted">{notice}</p>}

      <div className="section-heading">SETTINGS</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(9rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        {own && (
          <label style={{ fontSize: '0.9rem' }}>Races per weekend:<br />
            <select value={per} style={{ width: '100%' }} onChange={(e) => setSettings((p) => ({ ...p, races_per_weekend: parseInt(e.target.value, 10) }))}>
              <option value={1}>One</option><option value={2}>Two</option>
            </select></label>
        )}
        <label style={{ fontSize: '0.9rem' }}>Default race length (miles):<br />
          <input type="number" min={25} max={600} value={settings.race_miles ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, race_miles: parseInt(e.target.value, 10) || '' }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Road course length (miles):<br />
          <input type="number" min={25} max={600} value={settings.road_course_miles ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, road_course_miles: parseInt(e.target.value, 10) || '' }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Default short track laps:<br />
          <input type="number" min={25} max={600} value={settings.short_track_laps ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, short_track_laps: parseInt(e.target.value, 10) || '' }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Full-time drivers (fewest):<br />
          <input type="number" min={5} max={36} value={settings.ft_low ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, ft_low: parseInt(e.target.value, 10) || '' }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Full-time drivers (most):<br />
          <input type="number" min={5} max={36} value={settings.ft_high ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, ft_high: parseInt(e.target.value, 10) || '' }))} /></label>
      </div>
      {intl && !detail.builtin && (
        <CountryPicker countries={info?.countries || []} value={settings.countries || []}
          onChange={(list) => setSettings((p) => ({ ...p, countries: list }))} />
      )}
      {intl && detail.builtin && <p className="muted" style={{ marginTop: 0 }}>Drivers from: {detail.countries.join(', ')}</p>}
      <div className="cta-row">
        <button className="cta secondary" disabled={busy || (intl && !detail.builtin && !(settings.countries || []).length)} onClick={() => call('update', {
          ...(own ? { races_per_weekend: per } : {}), race_miles: settings.race_miles, road_course_miles: settings.road_course_miles, short_track_laps: settings.short_track_laps,
          full_time_range: [settings.ft_low, settings.ft_high],
          ...(intl && !detail.builtin ? { countries: settings.countries } : {}),
        }, 'Settings saved.')}>SAVE SETTINGS</button>
      </div>

      {own ? (
        <>
          <div className="section-heading">TRACKS</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Track</th><th>Type</th><th>Length</th><th>Race</th><th>Laps</th><th /></tr></thead>
              <tbody>
                {detail.tracks.length === 0 && <tr><td colSpan={6} className="muted">No tracks yet — add one below.</td></tr>}
                {detail.tracks.map((t) => (
                  <tr key={t.name}>
                    <td>{t.name}{t.shared && <span className="muted"> (shared)</span>}</td>
                    <td>{TRACK_TYPE_LABELS[t.type] || t.type}</td>
                    <td>{t.track_length} mi</td>
                    <td>{t.race_name}</td>
                    <td>{t.laps}</td>
                    <td><button className="cta secondary" disabled={busy} onClick={() => call('remove_track', { track: t.name }, `${t.name} removed.`)}>REMOVE</button></td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          <div style={{ display: 'flex', gap: '0.375rem', flexWrap: 'wrap', alignItems: 'flex-end', margin: '0.5rem 0' }}>
            <label style={{ fontSize: '0.9rem' }}>Add:<br />
              <select value={newTrack.mode} onChange={(e) => setNewTrack((p) => ({ ...p, mode: e.target.value }))}>
                <option value="new">A new track</option>
                <option value="existing">An existing track</option>
              </select></label>
            {newTrack.mode === 'new' ? (
              <>
                <label style={{ fontSize: '0.9rem' }}>Name:<br />
                  <input type="text" maxLength={40} value={newTrack.name} onChange={(e) => setNewTrack((p) => ({ ...p, name: e.target.value }))} /></label>
                <label style={{ fontSize: '0.9rem' }}>Type:<br />
                  <select value={newTrack.type} onChange={(e) => setNewTrack((p) => ({ ...p, type: e.target.value }))}>
                    {detail.track_types.map((k) => <option key={k} value={k}>{TRACK_TYPE_LABELS[k] || k}</option>)}
                  </select></label>
                <label style={{ fontSize: '0.9rem' }}>Length (mi):<br />
                  <input type="number" step="0.001" min={0.1} max={5} value={newTrack.track_length} style={{ width: '6rem' }}
                    onChange={(e) => setNewTrack((p) => ({ ...p, track_length: parseFloat(e.target.value) || '' }))} /></label>
              </>
            ) : (
              <label style={{ fontSize: '0.9rem' }}>Track:<br />
                <select value={newTrack.existing} onChange={(e) => setNewTrack((p) => ({ ...p, existing: e.target.value }))}>
                  <option value="">Pick a track...</option>
                  {[...detail.cup_tracks, ...detail.other_series_tracks].filter((n) => !detail.tracks.some((t) => t.name === n))
                    .map((n) => <option key={n} value={n}>{n}</option>)}
                </select></label>
            )}
            <button className="cta secondary" disabled={busy || (newTrack.mode === 'new' ? !newTrack.name.trim() : !newTrack.existing)}
              onClick={() => call('add_track', newTrack.mode === 'new'
                ? { name: newTrack.name, type: newTrack.type, track_length: newTrack.track_length }
                : { name: newTrack.existing, shared: true }, 'Track added — put it on the schedule below.')}>ADD TRACK</button>
          </div>

          <div className="section-heading">SCHEDULE</div>
          <p className="muted" style={{ marginTop: 0 }}>
            Races in order{per > 1 ? `, paired into race weekends (${per} races each)` : ''}. In its first season its race
            weekends are spread evenly across the Cup season; after that some of them move a few weeks each year. Leave a race's length blank to use the default from Settings.
          </p>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Track</th><th>Length</th><th /></tr></thead>
              <tbody>
                {rounds.length === 0 && <tr><td colSpan={4} className="muted">No races yet.</td></tr>}
                {rounds.map((name, i) => (
                  <tr key={`${i}-${name}`}>
                    <td className="pos-num">{i + 1}{per > 1 && <span className="muted"> (wknd {Math.floor(i / per) + 1})</span>}</td>
                    <td>{name}</td>
                    <td>
                      {lengthInput(name, visitOf(rounds, i),
                        (detail.track_defaults?.[name] || [])[Math.min(visitOf(rounds, i), 5)],
                        detail.track_units?.[name] || 'miles')}
                    </td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      <button className="nav-btn" onClick={() => move(i, -1)} disabled={i === 0}>▲</button>
                      <button className="nav-btn" onClick={() => move(i, 1)} disabled={i === rounds.length - 1}>▼</button>
                      <button className="nav-btn" onClick={() => setRounds((r) => r.filter((_x, k) => k !== i))}>✕</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          <div style={{ display: 'flex', gap: '0.375rem', flexWrap: 'wrap', alignItems: 'flex-end', margin: '0.5rem 0' }}>
            <select value={addAt} onChange={(e) => setAddAt(e.target.value)}>
              {detail.tracks.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select>
            <button className="cta secondary" disabled={!addAt} onClick={() => setRounds((r) => [...r, addAt])}>ADD RACE</button>
            <button className="cta" disabled={busy} onClick={() => call('update', { rounds, race_lengths: lengths }, 'Schedule saved.')}>SAVE SCHEDULE</button>
          </div>
        </>
      ) : (
        <>
          <div className="section-heading">RACE WEEKENDS</div>
          <p className="muted" style={{ marginTop: 0 }}>Pick the Cup weekends it races (at that weekend's Cup track).</p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(12rem, 1fr))', gap: '0.25rem' }}>
            {detail.cup_weeks.map((w) => (
              <label key={w.week} style={{ fontSize: '0.85rem', display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                <input type="checkbox" checked={weeks.includes(w.week)}
                  onChange={(e) => setWeeks((p) => (e.target.checked ? [...p, w.week] : p.filter((x) => x !== w.week)).sort((a, b) => a - b))} />
                {w.week}. {w.track}
              </label>
            ))}
          </div>
          {weeks.length > 0 && (
            <>
              <div className="section-heading">RACE LENGTHS</div>
              <p className="muted" style={{ marginTop: 0 }}>Leave a race blank to use the default length from Settings.</p>
              <div className="table-scroll">
                <SortTable>
                  <thead><tr><th>Week</th><th>Track</th><th>Length</th></tr></thead>
                  <tbody>
                    {(() => {
                      const picked = weeks.map((w) => detail.cup_weeks.find((c) => c.week === w)).filter(Boolean);
                      const names = picked.map((c) => c.track);
                      return picked.map((c, i) => (
                        <tr key={c.week}>
                          <td className="pos-num">{c.week}</td>
                          <td>{c.track}</td>
                          <td>{lengthInput(c.track, visitOf(names, i), c.default_length, c.unit)}</td>
                        </tr>
                      ));
                    })()}
                  </tbody>
                </SortTable>
              </div>
            </>
          )}
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta" disabled={busy} onClick={() => call('update', { weeks, race_lengths: lengths }, 'Race weekends saved.')}>SAVE RACE WEEKENDS</button>
          </div>
        </>
      )}

      <div className="section-heading">THIS SEASON</div>
      {detail.season.length === 0
        ? <p className="muted">No races this season.</p>
        : (
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Cup week</th><th>Race</th></tr></thead>
              <tbody>
                {detail.season.map((r) => (
                  <tr key={r.race_number}><td className="pos-num">{r.race_number}</td><td>{r.week}</td><td>{r.race_name}</td></tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        )}
      {!detail.builtin && !detail.has_raced && (
        <div className="cta-row" style={{ marginTop: '0.75rem' }}>
          <button className="cta secondary" disabled={busy} onClick={() => call('delete', null)}>DELETE THIS SERIES</button>
        </div>
      )}
    </div>
  );
}

const EXHIBITION_NOTES = {
  clash: 'Non-points race at Daytona before the Daytona 500.',
  allstar: 'The Open, the fan vote and the All-Star Race (its week can also be moved in the Editor).',
  rally: 'A time trial on a rally course in a different state each year (North Carolina first).',
  prelude: "Charity race at Eldora: 4 heats and a main event, 28 drivers in four charity teams.",
  six_hours: "Multi-class timed race (500-600 miles) on an oval's road course (Daytona first), with drivers from every series.",
  manufacturers: "Identical cars, an equal number from each Cup make (20-25 in all); the make with the most points (IROC system) wins. Michigan first, then the defending winner's home state or country.",
};

function MakeColor({ row, busy, save }) {
  const [text, setText] = useState(row.color);
  useEffect(() => setText(row.color), [row.color]);
  const commit = (value) => {
    const v = String(value || '').trim();
    if (/^#?[0-9a-fA-F]{6}$/.test(v) && ('#' + v.replace('#', '')).toUpperCase() !== String(row.color).toUpperCase()) {
      save({ make_colors: { [row.make]: v } });
    } else setText(row.color);
  };
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.2rem 0' }}>
      <input type="color" value={row.color} disabled={busy} aria-label={`${row.make} color`}
        style={{ width: '2.2rem', height: '1.7rem', padding: 0, border: '1px solid var(--panel-light)', background: 'none' }}
        onChange={(e) => setText(e.target.value)} onBlur={(e) => commit(e.target.value)} />
      <span style={{ flex: 1 }} className={row.active ? '' : 'muted'}>{row.make}</span>
      <input value={text} disabled={busy} maxLength={7} style={{ width: '7rem', fontFamily: 'monospace' }}
        onChange={(e) => setText(e.target.value)} onBlur={(e) => commit(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }} />
      <button className="nav-btn" style={{ visibility: row.custom ? 'visible' : 'hidden', padding: '0.15rem 0.5rem' }} disabled={busy}
        onClick={() => save({ make_colors: { [row.make]: null } })}>Reset</button>
    </div>
  );
}

function MakeColors({ rows, busy, save }) {
  const [open, setOpen] = useState(false);
  const active = rows.filter((r) => r.active);
  const others = rows.filter((r) => !r.active);
  return (
    <div style={{ margin: '0.25rem 0 0.5rem' }}>
      <button className="nav-btn" onClick={() => setOpen(!open)}>{open ? 'Hide' : 'Edit'} Manufacturer Colors</button>
      {open && (
        <div style={{ marginTop: '0.5rem', maxWidth: '26rem' }}>
          <p className="muted" style={{ fontSize: '0.85rem', margin: '0 0 0.4rem' }}>Each make's car color in the Manufacturers Challenge (from the next race on).</p>
          {active.map((r) => <MakeColor key={r.make} row={r} busy={busy} save={save} />)}
          {others.length > 0 && <div className="muted" style={{ fontSize: '0.85rem', margin: '0.6rem 0 0.2rem' }}>Not in the Cup Series right now:</div>}
          {others.map((r) => <MakeColor key={r.make} row={r} busy={busy} save={save} />)}
        </div>
      )}
    </div>
  );
}

function ExhibitionsPanel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.exhibitionSettings().then(setData).catch(setError); }, []);
  const save = async (payload) => {
    setBusy(true); setError(null);
    try { setData(await api.setExhibitionSettings(payload)); window.dispatchEvent(new Event('nm-data-changed')); }
    catch (err) { setError(err); } finally { setBusy(false); }
  };
  if (!data) return <div className="box"><ErrorBox error={error} />{!error && <p className="muted">Loading...</p>}</div>;
  return (
    <div className="box">
      <div className="box-title">EXHIBITION RACES</div>
      <p className="muted">Non-points events. Each runs the weekend of its week, before that week's Cup race.</p>
      <ErrorBox error={error} />
      {data.events.map((ev) => (
        <div key={ev.key} style={{ marginBottom: '0.75rem' }}>
          <SettingRow label={ev.name} note={EXHIBITION_NOTES[ev.key]}>
            <ToggleSetting value={ev.enabled} disabled={busy} onChange={(v) => save({ enabled: { [ev.key]: v } })} />
          </SettingRow>
          {ev.week != null && (
            <SettingRow label="Before Race"
              note={ev.week_locked ? "This season's has run (or its week has passed); it can move again next season." : null}>
              <Stepper label={`${ev.name} week`} value={ev.week} min={data.min_week}
                max={ev.key === 'allstar' ? data.allstar_max_week : data.max_week}
                disabled={busy || ev.week_locked} onCommit={(v) => save({ weeks: { [ev.key]: v } })} />
            </SettingRow>
          )}
          {ev.key === 'manufacturers' && <MakeColors rows={data.make_colors || []} busy={busy} save={save} />}
        </div>
      ))}
    </div>
  );
}

const COMMISSIONER_TABS = ['Series', 'Exhibitions', 'League'];
let lastCommissionerTab = 'Series';

export default function CommissionerPage() {
  const { data: status, error, loading, refetch } = useApiData(() => api.commissionerStatus(), []);
  const [tab, setTabState] = useState(lastCommissionerTab);
  const setTab = (t) => { lastCommissionerTab = t; setTabState(t); };

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!status) return null;

  return (
    <div>
      <div className="box">
        <div className="box-title">COMMISSIONER MODE</div>
        <div className="nav-row" style={{ gap: '0.5rem' }}>
          {COMMISSIONER_TABS.map((t) => (
            <button key={t} className={`nav-btn${tab === t ? ' active' : ''}`} onClick={() => setTab(t)}>{t.toUpperCase()}</button>
          ))}
        </div>
      </div>
      {tab === 'Series' && <SeriesTab />}
      {tab === 'Exhibitions' && <ExhibitionsPanel />}
      {tab === 'League' && (
        <>
          <SillySeasonPanel status={status} onRefresh={refetch} />
          <RulesPanel status={status} onRefresh={refetch} />
          <AuditLogPanel />
        </>
      )}
    </div>
  );
}
