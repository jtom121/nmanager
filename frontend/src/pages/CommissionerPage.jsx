import React, { useEffect, useState } from 'react';
import { ordinal } from '../format';
import { api } from '../api/client';
import { useApiData, useSeriesInfo, refreshSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import { useYearSort, sortByYear, YearSortToggle } from '../components/YearSort';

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

const FORMAT_LABELS = {
  chase: 'CHASE (CURRENT)',
  full_season: 'FULL SEASON CHAMPIONSHIP',
  playoffs: 'PLAYOFFS (2017–2025 FORMAT)',
};

function FormatPanel({ status, onRefresh }) {
  const [format, setFormat] = useState(status.championship_format);
  const [raceFieldSize, setRaceFieldSize] = useState(status.race_field_size);
  const [chaseFieldSize, setChaseFieldSize] = useState(status.chase_field_size);
  const [nationalChaseFieldSize, setNationalChaseFieldSize] = useState(status.national_chase_field_size ?? 12);
  const [truckChaseFieldSize, setTruckChaseFieldSize] = useState(status.truck_chase_field_size ?? 10);
  const [pointsSystem, setPointsSystem] = useState(status.points_system);
  const [stagePointsSystem, setStagePointsSystem] = useState(status.stage_points_system);
  const [seedPoints, setSeedPoints] = useState(status.chase_seed_points || []);
  // Re-sync when the saved table changes (e.g. after the Chase field size
  // changes, which adds or removes seeds).
  const savedSeedKey = JSON.stringify(status.chase_seed_points || []);
  useEffect(() => { setSeedPoints(status.chase_seed_points || []); }, [savedSeedKey]);
  const [charterSystemEnabled, setCharterSystemEnabled] = useState(status.charter_system_enabled);
  const [maxTeamCars, setMaxTeamCars] = useState(status.max_team_cars ?? 4);
  const [maxTeamCharters, setMaxTeamCharters] = useState(status.max_team_charters ?? 3);
  const [carsRangeLo, carsRangeHi] = status.max_team_cars_range || [1, 8];
  const [teamLimitsError, setTeamLimitsError] = useState(null);
  const [teamLimitsSaved, setTeamLimitsSaved] = useState(false);
  const saveTeamLimits = async () => {
    setBusy(true);
    setTeamLimitsError(null);
    setTeamLimitsSaved(false);
    try {
      await api.updateCommissionerFormat({ max_team_cars: maxTeamCars, max_team_charters: maxTeamCharters });
      setTeamLimitsSaved(true);
      await onRefresh();
    } catch (err) {
      setTeamLimitsError(err);
    } finally {
      setBusy(false);
    }
  };
  const [sillySeasonEnabled, setSillySeasonEnabled] = useState(status.silly_season_enabled);
  const [stagesEnabled, setStagesEnabled] = useState(status.stages_enabled);
  const [stageCautions, setStageCautions] = useState(status.stage_cautions_enabled !== false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const formatLocked = status.chase_active;

  const save = async (payload) => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await api.updateCommissionerFormat(payload);
      setSuccess('Saved.');
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const patchPoint = (i, val) => {
    const next = [...pointsSystem];
    next[i] = parseInt(val, 10) || 0;
    setPointsSystem(next);
  };
  const patchSeed = (i, val) => {
    const next = [...seedPoints];
    next[i] = parseInt(val, 10) || 0;
    setSeedPoints(next);
  };
  const patchStage = (i, val) => {
    const next = [...stagePointsSystem];
    next[i] = parseInt(val, 10) || 0;
    setStagePointsSystem(next);
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">TOGGLE CHARTER SYSTEM</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${charterSystemEnabled ? ' active' : ''}`} onClick={() => setCharterSystemEnabled(true)}>ON</button>
          <button className={`nav-btn${!charterSystemEnabled ? ' active' : ''}`} onClick={() => setCharterSystemEnabled(false)}>OFF</button>
        </div>
        {charterSystemEnabled ? (
          <p className="muted" style={{ marginTop: 0 }}>
            Chartered cars are guaranteed a starting spot every race. Teams buy and sell charters, and a new
            team entering the series has to purchase one from an existing owner.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0 }}>
            No charters at all -- cars are simply full-time or part-time. The fastest 35 qualifiers lock into
            the race on speed alone; any remaining spots go to whichever drivers weren't already in that top 35,
            ranked by current points standing. A new team entering the series just starts racing, with no
            charter to buy.
          </p>
        )}
        <ErrorBox error={error} />
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || charterSystemEnabled === status.charter_system_enabled}
            onClick={() => save({ charter_system_enabled: charterSystemEnabled })}>
            {busy ? 'SAVING...' : 'SAVE CHARTER SYSTEM'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">TEAM LIMITS</div>
        <div className="section-heading">MAX CARS PER TEAM</div>
        <p className="muted" style={{ marginTop: 0 }}>The most cars one team may run ({carsRangeLo}–{carsRangeHi}).</p>
        <input type="number" min={carsRangeLo} max={carsRangeHi} value={maxTeamCars}
          onChange={(e) => setMaxTeamCars(parseInt(e.target.value, 10) || carsRangeLo)} style={{ width: '6.25rem' }} />
        <div className="section-heading" style={{ marginTop: '0.875rem' }}>MAX CHARTERS PER TEAM</div>
        <p className="muted" style={{ marginTop: 0 }}>
          The most charters one team may hold (no more than its max cars). Hendrick and Gibbs, as in real life,
          may keep one more than this until they sell a charter.
        </p>
        <input type="number" min={1} max={maxTeamCars} value={maxTeamCharters}
          onChange={(e) => setMaxTeamCharters(parseInt(e.target.value, 10) || 1)} style={{ width: '6.25rem' }} />
        <p className="muted" style={{ marginBottom: 0 }}>
          New cars and charter purchases follow these limits right away. Teams already over a lowered limit
          come down to it in the next offseason: extra charters are sold to teams with room (or become open
          cars if no one can buy them), and extra cars are shut down, with their drivers becoming free agents.
        </p>
        <ErrorBox error={teamLimitsError} />
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || (maxTeamCars === status.max_team_cars && maxTeamCharters === status.max_team_charters)}
            onClick={saveTeamLimits}>
            {busy ? 'SAVING...' : 'SAVE TEAM LIMITS'}
          </button>
          {teamLimitsSaved && <span className="muted" style={{ alignSelf: 'center' }}>Saved.</span>}
        </div>
      </div>

      <div className="box">
        <div className="box-title">TOGGLE SILLY SEASON</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${sillySeasonEnabled ? ' active' : ''}`} onClick={() => setSillySeasonEnabled(true)}>ON</button>
          <button className={`nav-btn${!sillySeasonEnabled ? ' active' : ''}`} onClick={() => setSillySeasonEnabled(false)}>OFF</button>
        </div>
        {sillySeasonEnabled ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Each offseason, the AI decides driver movement, prospect promotions and affiliations, manufacturer
            changes, the charter market, and team closures/new entries -- same as it always has.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            None of that happens automatically. Age-ups, contract-year countdowns, already-committed
            retirements, and contract expirations still occur, but nobody gets moved, signed, promoted, or
            reassigned by the AI. Instead of "Run Silly Season," the Offseason page shows "Customize Silly
            Season" -- completing the offseason and handing control to you, with the Editor's tools (move/edit/
            retire drivers, promote prospects, create/close/edit teams) to make whatever roster changes you want.
          </p>
        )}
        <ErrorBox error={error} />
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || sillySeasonEnabled === status.silly_season_enabled}
            onClick={() => save({ silly_season_enabled: sillySeasonEnabled })}>
            {busy ? 'SAVING...' : 'SAVE SILLY SEASON'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">TOGGLE STAGES</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${stagesEnabled ? ' active' : ''}`} onClick={() => setStagesEnabled(true)}>ON</button>
          <button className={`nav-btn${!stagesEnabled ? ' active' : ''}`} onClick={() => setStagesEnabled(false)}>OFF</button>
        </div>
        {stagesEnabled ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Every race is split into scored stages (two stage breaks, or three in the World 600's four 100-lap stages), with bonus points and a stage-win credit (the Stages column) for each stage
            winner, same as real NASCAR's current format.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            No stages at all -- races run start to finish with no stage breaks, no stage bonus points, and no
            stage-win credit. Stage results and columns disappear from race recaps and standings going forward.
          </p>
        )}
        <ErrorBox error={error} />
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || stagesEnabled === status.stages_enabled}
            onClick={() => save({ stages_enabled: stagesEnabled })}>
            {busy ? 'SAVING...' : 'SAVE STAGES'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">TOGGLE STAGE CAUTIONS</div>
        <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
          <button className={`nav-btn${stageCautions ? ' active' : ''}`} onClick={() => setStageCautions(true)}>ON</button>
          <button className={`nav-btn${!stageCautions ? ' active' : ''}`} onClick={() => setStageCautions(false)}>OFF</button>
        </div>
        {stageCautions ? (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            The caution comes out at the end of each stage: the field pits, bunches back up and restarts.
          </p>
        ) : (
          <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
            Stages are still scored at the line -- stage points and stage wins are paid out as usual -- but no caution
            comes out and the race stays green.
          </p>
        )}
        {!stagesEnabled && (
          <p className="muted" style={{ marginBottom: 0 }}>Stages are off, so this has no effect until they're turned back on.</p>
        )}
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || stageCautions === (status.stage_cautions_enabled !== false)}
            onClick={() => save({ stage_cautions_enabled: stageCautions })}>
            {busy ? 'SAVING...' : 'SAVE STAGE CAUTIONS'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">TOGGLE CHASE / CHAMPIONSHIP FORMAT</div>
        <p className="muted" style={{ marginTop: 0 }}>
          {formatLocked
            ? "The Chase/Playoffs is active for the current season -- the format can only be changed once this season ends."
            : 'Choose how the champion is decided each season.'}
        </p>
        <div className="cta-row" style={{ marginBottom: '0.625rem', flexWrap: 'wrap' }}>
          {Object.entries(FORMAT_LABELS).map(([key, label]) => (
            <button
              key={key}
              className={`nav-btn${format === key ? ' active' : ''}`}
              disabled={formatLocked}
              onClick={() => setFormat(key)}
            >
              {label}
            </button>
          ))}
        </div>
        {format === 'chase' && (
          <p className="muted" style={{ marginBottom: 0 }}>
            Top drivers make a playoff field that races for points over the final stretch of the season -- the highest point total when it ends wins.
          </p>
        )}
        {format === 'full_season' && (
          <p className="muted" style={{ marginBottom: 0 }}>
            No playoff at all -- the champion is simply whoever leads points after the final race of the year.
          </p>
        )}
        {format === 'playoffs' && (
          <p className="muted" style={{ marginBottom: 0 }}>
            The real 2017-2025 NASCAR format: the playoff field is cut in three elimination rounds, then the
            final four drivers race head-to-head in the last race of the season -- whoever finishes best among
            them wins the title outright, regardless of points.
          </p>
        )}
        <ErrorBox error={error} />
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" disabled={busy || formatLocked || format === status.championship_format}
            onClick={() => save({ championship_format: format })}>
            {busy ? 'SAVING...' : 'SAVE FORMAT'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">CHANGE FIELD SIZE</div>
        <p className="muted" style={{ marginTop: 0 }}>How many cars start each points race.</p>
        <input type="number" min={20} max={43} value={raceFieldSize}
          onChange={(e) => setRaceFieldSize(parseInt(e.target.value, 10) || 40)} style={{ width: '6.25rem' }} />
        <div className="section-heading" style={{ marginTop: '0.875rem' }}>
          CHASE / PLAYOFF FIELD SIZE {status.chase_active && <span className="muted">(locked while active)</span>}
        </div>
        <p className="muted" style={{ marginTop: 0 }}>How many drivers make the Chase/Playoff field.</p>
        <input type="number" min={4} max={40} value={chaseFieldSize} disabled={status.chase_active}
          onChange={(e) => setChaseFieldSize(parseInt(e.target.value, 10) || 16)} style={{ width: '6.25rem' }} />
        <div className="cta-row" style={{ marginTop: '0.875rem' }}>
          <button className="cta" disabled={busy}
            onClick={() => save({ race_field_size: raceFieldSize, chase_field_size: status.chase_active ? undefined : chaseFieldSize })}>
            {busy ? 'SAVING...' : 'SAVE FIELD SIZE'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">
          CHASE STARTING POINTS {status.chase_active && <span className="muted">(locked while active)</span>}
        </div>
        <p className="muted" style={{ marginTop: 0 }}>
          The points each Chase/Playoff seed is reset to when the regular season ends (1st through {ordinal(seedPoints.length)}).
          The National and Truck Series Chases use the same table for their seeds.
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(80px, 1fr))', gap: '0.375rem' }}>
          {seedPoints.map((pts, i) => (
            <label key={i} style={{ fontSize: '0.95rem', textAlign: 'center' }}>
              Seed {i + 1}<br />
              <input type="number" min={0} max={99999} value={pts} disabled={status.chase_active} style={{ width: '100%' }} onChange={(e) => patchSeed(i, e.target.value)} />
            </label>
          ))}
        </div>
        <div className="cta-row" style={{ marginTop: '0.875rem' }}>
          <button className="cta" disabled={busy || status.chase_active}
            onClick={() => save({ chase_seed_points: seedPoints })}>
            {busy ? 'SAVING...' : 'SAVE STARTING POINTS'}
          </button>
          <button className="cta secondary" disabled={busy || status.chase_active || !status.default_chase_seed_points}
            onClick={() => setSeedPoints(status.default_chase_seed_points)}>
            RESET TO DEFAULT
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">NATIONAL &amp; TRUCK SERIES CHASE</div>
        <p className="muted" style={{ marginTop: 0 }}>
          How many full-time drivers qualify for each series' Chase. The National Series Chase covers its
          last {status.national_chase_races ?? 9} races, the Truck Series Chase its last {status.truck_chase_races ?? 7}.
        </p>
        <div className="section-heading" style={{ marginTop: '0.5rem' }}>
          NATIONAL SERIES CHASE FIELD {status.national_chase_active && <span className="muted">(locked while active)</span>}
        </div>
        <input type="number" min={2} max={30} value={nationalChaseFieldSize} disabled={status.national_chase_active}
          onChange={(e) => setNationalChaseFieldSize(parseInt(e.target.value, 10) || 12)} style={{ width: '6.25rem' }} />
        <div className="section-heading" style={{ marginTop: '0.875rem' }}>
          TRUCK SERIES CHASE FIELD {status.truck_chase_active && <span className="muted">(locked while active)</span>}
        </div>
        <input type="number" min={2} max={30} value={truckChaseFieldSize} disabled={status.truck_chase_active}
          onChange={(e) => setTruckChaseFieldSize(parseInt(e.target.value, 10) || 10)} style={{ width: '6.25rem' }} />
        <div className="cta-row" style={{ marginTop: '0.875rem' }}>
          <button className="cta" disabled={busy}
            onClick={() => save({
              national_chase_field_size: status.national_chase_active ? undefined : nationalChaseFieldSize,
              truck_chase_field_size: status.truck_chase_active ? undefined : truckChaseFieldSize,
            })}>
            {busy ? 'SAVING...' : 'SAVE CHASE FIELDS'}
          </button>
        </div>
      </div>

      <div className="box">
        <div className="box-title">EDIT POINTS SYSTEM</div>
        <p className="muted" style={{ marginTop: 0 }}>Points awarded by finishing position (1st through {pointsSystem.length}th).</p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(70px, 1fr))', gap: '0.375rem' }}>
          {pointsSystem.map((pts, i) => (
            <label key={i} style={{ fontSize: '0.95rem', textAlign: 'center' }}>
              P{i + 1}<br />
              <input type="number" min={0} max={200} value={pts} style={{ width: '100%' }} onChange={(e) => patchPoint(i, e.target.value)} />
            </label>
          ))}
        </div>

        {stagesEnabled && (
          <>
            <div className="section-heading" style={{ marginTop: '0.875rem' }}>STAGE BONUS POINTS</div>
            <p className="muted" style={{ marginTop: 0 }}>Bonus points for the top {stagePointsSystem.length} finishers in each of the race's first two stages.</p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(70px, 1fr))', gap: '0.375rem' }}>
              {stagePointsSystem.map((pts, i) => (
                <label key={i} style={{ fontSize: '0.95rem', textAlign: 'center' }}>
                  P{i + 1}<br />
                  <input type="number" min={0} max={50} value={pts} style={{ width: '100%' }} onChange={(e) => patchStage(i, e.target.value)} />
                </label>
              ))}
            </div>
          </>
        )}
        <div className="cta-row" style={{ marginTop: '0.875rem' }}>
          <button className="cta" disabled={busy}
            onClick={() => save({ points_system: pointsSystem, stage_points_system: stagePointsSystem })}>
            {busy ? 'SAVING...' : 'SAVE POINTS SYSTEM'}
          </button>
        </div>
        {success && <p className="muted" style={{ marginTop: '0.5rem' }}>{success}</p>}
      </div>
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
        <table>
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
        </table>
      </div>
    </div>
  );
}

// Each series' name, and (all but the Cup Series) whether it runs. A
// series turned off doesn't sign drivers, run races or show in NASCAR
// History; its past stats stay on drivers' pages. Turning one on or off
// mid-season takes effect next season.
function SeriesRow({ row, appliesNow, onSaved }) {
  const [name, setName] = useState(row.name);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  useEffect(() => { setName(row.name); }, [row.name]);
  const save = async (body) => {
    setBusy(true); setError(null);
    try { await api.updateSeries({ key: row.key, ...body }); await refreshSeriesInfo(); onSaved(); }
    catch (e) { setError(e); }
    finally { setBusy(false); }
  };
  const willRun = row.next_season ?? row.enabled;
  return (
    <div className="series-setting-row">
      <div className="series-setting-name">
        <input type="text" value={name} maxLength={40} onChange={(e) => setName(e.target.value)}
          aria-label={`${row.default_name} name`} />
        <button className="cta secondary" disabled={busy || !name.trim() || name.trim() === row.name}
          onClick={() => save({ name: name.trim() })}>RENAME</button>
      </div>
      <div className="series-setting-toggle">
        {row.can_disable ? (
          <>
            <button className={`nav-btn${willRun ? ' active' : ''}`} disabled={busy} onClick={() => !willRun && save({ enabled: true })}>ON</button>
            <button className={`nav-btn${!willRun ? ' active' : ''}`} disabled={busy} onClick={() => willRun && save({ enabled: false })}>OFF</button>
          </>
        ) : <span className="muted">Always runs</span>}
      </div>
      {row.next_season != null && (
        <p className="muted series-setting-note">
          Turns {row.next_season ? 'on' : 'off'} next season (it's {row.enabled ? 'on' : 'off'} for the rest of this one).
        </p>
      )}
      {row.name !== row.default_name && <p className="muted series-setting-note">Originally the {row.default_name}.</p>}
      <ErrorBox error={error} />
    </div>
  );
}

const TRACK_TYPE_LABELS = {
  short_track: 'Short Track', intermediate: 'Intermediate', road_course: 'Road Course',
  superspeedway: 'Superspeedway', dirt_track: 'Dirt Track',
};

function SeriesPanel() {
  const { info, ready } = useSeriesInfo();
  const [editing, setEditing] = useState(null);
  if (!ready) return <Loading />;
  const groups = [
    ['CUP & DEVELOPMENT SERIES', info.series.filter((r) => r.category !== 'international')],
    ['INTERNATIONAL SERIES', info.series.filter((r) => r.category === 'international')],
  ];
  return (
    <div className="box">
      <div className="box-title">SERIES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Rename any series, and turn the others on or off. A series that's off doesn't sign drivers,
        run races or show in NASCAR History (drivers' past stats in it stay on their pages).
        {info.applies_now ? ' Changes made now apply to this season.' : ' Turning one on or off now takes effect next season.'}
      </p>
      {groups.map(([title, rows]) => rows.length > 0 && (
        <div key={title}>
          <div className="section-heading">{title}</div>
          {rows.map((row) => (
            <div key={row.key}>
              <SeriesRow row={row} appliesNow={info.applies_now} onSaved={() => {}} />
              {(row.category === 'international' || row.custom) && (
                <div className="cta-row" style={{ marginTop: '-0.25rem', marginBottom: '0.75rem' }}>
                  <button className="cta secondary" onClick={() => setEditing(editing === row.key ? null : row.key)}>
                    {editing === row.key ? 'CLOSE' : 'SCHEDULE & TRACKS'}
                  </button>
                </div>
              )}
              {editing === row.key && <ExtraSeriesEditor seriesKey={row.key} onClose={() => setEditing(null)} />}
            </div>
          ))}
        </div>
      ))}
      <CreateSeriesForm countries={info.countries || []} onCreated={(key) => setEditing(key)} />
    </div>
  );
}

function CreateSeriesForm({ countries, onCreated }) {
  const [form, setForm] = useState({ name: '', category: 'international', countries: [], races_per_weekend: 1 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (patch) => setForm((p) => ({ ...p, ...patch }));
  const create = async () => {
    setBusy(true); setError(null);
    try {
      const res = await api.extraSeries('create', null, form);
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
        Development Series races at the Cup track on the weekends you pick, with its own U.S. drivers. Both work like
        the EV and Junior Series: drivers in their own cars, no stages or Chase. A new series starts off -- add its
        tracks and schedule, then turn it on.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        <label style={{ fontSize: '0.9rem' }}>Name:<br />
          <input type="text" maxLength={40} value={form.name} style={{ width: '100%' }} onChange={(e) => set({ name: e.target.value })} /></label>
        <label style={{ fontSize: '0.9rem' }}>Type:<br />
          <select value={form.category} style={{ width: '100%' }} onChange={(e) => set({ category: e.target.value })}>
            <option value="international">International Series</option>
            <option value="developmental">Development Series</option>
          </select></label>
        {form.category === 'international' && (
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

function ExtraSeriesEditor({ seriesKey, onClose }) {
  const { info } = useSeriesInfo();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [rounds, setRounds] = useState([]);
  const [weeks, setWeeks] = useState([]);
  const [settings, setSettings] = useState({});
  const [newTrack, setNewTrack] = useState({ mode: 'new', name: '', type: 'short_track', track_length: 0.5, existing: '' });
  const [addAt, setAddAt] = useState('');

  const adopt = (d) => {
    setDetail(d);
    setRounds(d.rounds || []);
    setWeeks(d.weeks || []);
    setSettings({
      races_per_weekend: d.races_per_weekend, race_miles: d.race_miles, short_track_laps: d.short_track_laps,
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
  const move = (i, d) => setRounds((r) => {
    const next = [...r]; const j = i + d;
    if (j < 0 || j >= next.length) return r;
    [next[i], next[j]] = [next[j], next[i]];
    return next;
  });
  const per = settings.races_per_weekend || 1;

  return (
    <div className="box" style={{ marginBottom: '1rem' }}>
      <div className="box-title">{detail.name.toUpperCase()} — SCHEDULE & TRACKS</div>
      <ErrorBox error={error} />
      {notice && <p className="muted">{notice}</p>}

      <div className="section-heading">SETTINGS</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(9rem, 1fr))', gap: '0.375rem', marginBottom: '0.375rem' }}>
        {intl && (
          <label style={{ fontSize: '0.9rem' }}>Races per weekend:<br />
            <select value={per} style={{ width: '100%' }} onChange={(e) => setSettings((p) => ({ ...p, races_per_weekend: parseInt(e.target.value, 10) }))}>
              <option value={1}>One</option><option value={2}>Two</option>
            </select></label>
        )}
        <label style={{ fontSize: '0.9rem' }}>Race length (miles):<br />
          <input type="number" min={25} max={600} value={settings.race_miles ?? ''} style={{ width: '100%' }}
            onChange={(e) => setSettings((p) => ({ ...p, race_miles: parseInt(e.target.value, 10) || '' }))} /></label>
        <label style={{ fontSize: '0.9rem' }}>Short track laps:<br />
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
          ...(intl ? { races_per_weekend: per } : {}), race_miles: settings.race_miles, short_track_laps: settings.short_track_laps,
          full_time_range: [settings.ft_low, settings.ft_high],
          ...(intl && !detail.builtin ? { countries: settings.countries } : {}),
        }, 'Settings saved.')}>SAVE SETTINGS</button>
      </div>

      {intl ? (
        <>
          <div className="section-heading">TRACKS</div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Track</th><th>Type</th><th>Length</th><th>Race</th><th>Laps</th><th /></tr></thead>
              <tbody>
                {detail.tracks.length === 0 && <tr><td colSpan={6} className="muted">No tracks yet -- add one below.</td></tr>}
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
            </table>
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
                : { name: newTrack.existing, shared: true }, 'Track added -- put it on the schedule below.')}>ADD TRACK</button>
          </div>

          <div className="section-heading">SCHEDULE</div>
          <p className="muted" style={{ marginTop: 0 }}>
            Races in order{per > 1 ? `, paired into race weekends (${per} races each)` : ''}. Its race weekends are spread
            evenly across the Cup season.
          </p>
          <div className="table-scroll">
            <table>
              <thead><tr><th>#</th><th>Track</th><th /></tr></thead>
              <tbody>
                {rounds.length === 0 && <tr><td colSpan={3} className="muted">No races yet.</td></tr>}
                {rounds.map((name, i) => (
                  <tr key={`${i}-${name}`}>
                    <td className="pos-num">{i + 1}{per > 1 && <span className="muted"> (wknd {Math.floor(i / per) + 1})</span>}</td>
                    <td>{name}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      <button className="nav-btn" onClick={() => move(i, -1)} disabled={i === 0}>▲</button>
                      <button className="nav-btn" onClick={() => move(i, 1)} disabled={i === rounds.length - 1}>▼</button>
                      <button className="nav-btn" onClick={() => setRounds((r) => r.filter((_x, k) => k !== i))}>✕</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ display: 'flex', gap: '0.375rem', flexWrap: 'wrap', alignItems: 'flex-end', margin: '0.5rem 0' }}>
            <select value={addAt} onChange={(e) => setAddAt(e.target.value)}>
              {detail.tracks.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select>
            <button className="cta secondary" disabled={!addAt} onClick={() => setRounds((r) => [...r, addAt])}>ADD RACE</button>
            <button className="cta" disabled={busy} onClick={() => call('update', { rounds }, 'Schedule saved.')}>SAVE SCHEDULE</button>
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
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta" disabled={busy} onClick={() => call('update', { weeks }, 'Race weekends saved.')}>SAVE RACE WEEKENDS</button>
          </div>
        </>
      )}

      <div className="section-heading">THIS SEASON</div>
      {detail.season.length === 0
        ? <p className="muted">No races this season.</p>
        : (
          <div className="table-scroll">
            <table>
              <thead><tr><th>#</th><th>Cup week</th><th>Race</th></tr></thead>
              <tbody>
                {detail.season.map((r) => (
                  <tr key={r.race_number}><td className="pos-num">{r.race_number}</td><td>{r.week}</td><td>{r.race_name}</td></tr>
                ))}
              </tbody>
            </table>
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

export default function CommissionerPage() {
  const { data: status, error, loading, refetch } = useApiData(() => api.commissionerStatus(), []);

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!status) return null;

  return (
    <div>
      <div className="box">
        <div className="box-title">COMMISSIONER MODE</div>
      </div>
      <SeriesPanel />
      <FormatPanel status={status} onRefresh={refetch} />
      <RulesPanel status={status} onRefresh={refetch} />
      <AuditLogPanel />
    </div>
  );
}
