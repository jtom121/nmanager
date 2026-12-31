import React, { useState } from 'react';
import { OwnedCards, useTrophyCase } from './TradingCards';
import { WonTrophies } from './Trophies';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import LowerSeriesStatsSections from './LowerSeriesStatsSections';
import CareerTotalsLine from './CareerTotalsLine';
import LowerSeriesWinsSections from './LowerSeriesWinsSections';
import StarRating from './StarRating';
import { CollegeNameLink } from './CollegeCardModal';
import { DRIVER_STATS, PERSONALITY_LEVELS, PersonalityFields, randomizeDriverRatings, randomizeDriverName, SignatureCelebrationField, HomeField, SeriesField } from '../pages/EditorPage';
import ConfirmDialog, { isConfirmSkipped } from './ConfirmDialog';
import { getSettings } from '../settings';
import { ManufacturerNameLink } from './ManufacturerCardModal';
import CupYearlyStats from './CupYearlyStats';
import CrewChiefLink, { CrewChiefProfile } from './CrewChiefs';
import { ExpandStatsButton, useDriverExtra } from './ExtraStats';
import SortTable from './SortTable';

const RANDOMIZE_RATINGS_SKIP_KEY = 'nmanager_skip_randomize_ratings_confirm';

const RATING_ITEMS = [
  { key: 'skill', label: 'Overall Skill' },
  { key: 'consistency', label: 'Consistency' },
  { key: 'aggression', label: 'Aggression' },
  { key: 'intermediate', label: 'Intermediate' },
  { key: 'short_track', label: 'Short Track' },
  { key: 'superspeedway', label: 'Superspeedway' },
  { key: 'road_course', label: 'Road Course' },
];

/**
 * Compact grid of a driver's ratings (skill, consistency, aggression, and
 * the four track-type ratings). Only rendered when ratings are available --
 * the backend only computes them for currently-active drivers, so this is
 * naturally omitted for retired/historical-only lookups.
 */
export function DriverRatingsGrid({ ratings }) {
  if (!ratings) return null;
  return (
    <div>
      <div className="section-heading">RATINGS</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(110px, 1fr))', gap: '0.625rem' }}>
        {RATING_ITEMS.map(({ key, label }) => (
          <div key={key} style={{ textAlign: 'center' }}>
            <div className="muted" style={{ fontSize: '0.85rem' }}>{label}</div>
            <div style={{ fontSize: '1.3rem', fontWeight: 700 }}>
              {ratings[key] !== undefined && ratings[key] !== null ? <StarRating value={ratings[key]} /> : '—'}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

const PROFILE_RATING_ITEMS = [
  { key: 'skill', label: 'Overall' },
  { key: 'consistency', label: 'Consistency' },
  { key: 'aggression', label: 'Aggression' },
  { key: 'short_track', label: 'Short Track' },
  { key: 'intermediate', label: 'Intermediate' },
  { key: 'superspeedway', label: 'Superspeedway' },
  { key: 'road_course', label: 'Road Course' },
];

const NON_TEAM_VALUES = ['Free Agent', 'Retired', 'Retired/Inactive', 'Not active', 'Unsigned', 'Inactive'];

function carText(number, status) {
  if (number !== null && number !== undefined && number !== '') return status ? `#${number} \u2022 ${status}` : `#${number}`;
  return status || null;
}

// "High", in its level's color (settings.js fits them to the background).
function PersonalityLevel({ level }) {
  return <span className="personality-level" style={{ color: `var(--level-${level})` }}>{PERSONALITY_LEVELS[level]}</span>;
}

/**
 * Top of a driver's page/pop-up: number badge + name, then Biography
 * (team, manufacturer, car, series, born, home, family) beside Ratings.
 * Retired drivers have no ratings, so their biography runs full width.
 */
export function DriverProfileTop({ driver, onOpenTeam, onOpenDriver, onOpenCollege, belowHeader = null, hideDetails = false }) {
  const bio = driver.bio || {};
  const card = driver.card || {};
  const showRatings = !bio.is_retired && driver.ratings;
  // A prospect's team is his Cup affiliate; any other series driver's is
  // just his team ("Unsigned" without one).
  const teamLabel = bio.is_prospect && bio.shows_as_prospect !== false && bio.seat_status !== 'Injury Substitute' ? 'Affiliated Team' : 'Team';
  const teamClickable = onOpenTeam && bio.team && !NON_TEAM_VALUES.includes(bio.team);
  const car = carText(card.car_number, card.car_status);
  const cupCar = card.cup_number !== null && card.cup_number !== undefined ? carText(card.cup_number, card.cup_status) : null;
  const born = bio.birth_year ? `${bio.birth_year} (Age ${bio.age})` : (bio.age !== null && bio.age !== undefined ? `Age ${bio.age}` : null);

  // Retired drivers: when they retired and their Hall of Fame class in
  // place of team, manufacturer, car and series.
  const careerRows = bio.is_retired
    ? [
      ['Retired', bio.retired_year],
      ['Hall of Fame', bio.hall_of_fame],
    ]
    : [
      [teamLabel, teamClickable
        ? <button className="driver-name-link" onClick={() => onOpenTeam(bio.team)}>{bio.team}</button>
        : bio.team],
      ['Manufacturer', bio.manufacturer && bio.manufacturer !== 'Unknown' ? <ManufacturerNameLink name={bio.manufacturer} /> : null],
      ['Car', car],
      ['Series', card.series],
      ['Cup Car', cupCar],
    ];
  const ownerRow = bio.owner_team ? ['Owner', onOpenTeam
    ? <button className="driver-name-link" onClick={() => onOpenTeam(bio.owner_team)}>{bio.owner_team}</button>
    : bio.owner_team] : null;
  if (ownerRow && bio.is_retired) careerRows.unshift(ownerRow);
  else if (ownerRow && (bio.owner_team === bio.team || !teamClickable)) careerRows.splice(0, 1, ownerRow);
  else if (ownerRow) careerRows.splice(1, 0, ownerRow);
  if (bio.college) careerRows.splice(0, 1, ['College', <CollegeNameLink name={bio.college} colors={bio.college_colors} onOpen={onOpenCollege} />]);
  else if (bio.former_college) careerRows.push(['College', <CollegeNameLink name={bio.former_college} colors={bio.former_college_colors} onOpen={onOpenCollege} />]);
  const rows = [
    ...careerRows,
    ...(bio.crew_chief && !bio.is_retired ? [['Crew Chief', <CrewChiefLink chief={bio.crew_chief} onOpenDriver={onOpenDriver} onOpenTeam={onOpenTeam} />]] : []),
    ['Born', born],
    ['Home', bio.home],
    ...(bio.family || []).map((f) => [f.relation, onOpenDriver
      ? <button className="driver-name-link" onClick={() => onOpenDriver(f.name)}>{f.name}</button>
      : f.name]),
  ].filter(([, value]) => value !== null && value !== undefined && value !== '');

  return (
    <div className="driver-profile">
      <div className="driver-profile-header">
        {card.car_number !== null && card.car_number !== undefined && card.car_number !== '' && (
          <NumberBadge number={card.car_number} colors={card.car_colors} driverName={driver.name} size="xl" />
        )}
        <h2 className={bio.is_retired ? 'driver-profile-name inactive' : 'driver-profile-name'}>{driver.name}</h2>
      </div>
      {belowHeader}
      {!hideDetails && <div className={showRatings ? 'driver-profile-grid' : 'driver-profile-grid single'}>
        <div className="driver-profile-col">
          <div className="driver-profile-heading">BIOGRAPHY</div>
          {rows.map(([label, value]) => (
            <div key={label} className="driver-profile-row"><strong>{label}</strong>: {value}</div>
          ))}
        </div>
        {showRatings && (
          <div className="driver-profile-col ratings">
            <div className="driver-profile-heading">RATINGS</div>
            {PROFILE_RATING_ITEMS.map(({ key, label }) => (
              <div key={key} className="driver-profile-row">
                <strong>{label}</strong>:{' '}
                {driver.ratings[key] !== undefined && driver.ratings[key] !== null ? <StarRating value={driver.ratings[key]} /> : '\u2014'}
              </div>
            ))}
            {(driver.personality || []).length > 0 && (
              <>
                <div className="driver-profile-heading" style={{ marginTop: '0.75rem' }}>PERSONALITY</div>
                {driver.personality.map((p) => (
                  <div key={p.key} className="driver-profile-row">
                    <strong>{p.label}</strong>: <PersonalityLevel level={p.low} />
                    {p.high !== p.low && <> to <PersonalityLevel level={p.high} /></>}
                  </div>
                ))}
              </>
            )}
          </div>
        )}
      </div>}
    </div>
  );
}

const DRIVER_TABS = [['overview', 'Overview'], ['stats', 'Statistics'], ['wins', 'Wins'], ['history', 'History'], ['trophies', 'Trophy Case']];

function winLists(driver) {
  return Object.keys(driver).filter((k) => k.endsWith('_series_wins') && Array.isArray(driver[k]));
}

// Career tiles: the Cup Series, or (never in Cup) his busiest series.
function careerTiles(driver, seriesInfo) {
  if ((driver.career_totals?.starts || 0) > 0) return [driver.career_totals, 'CUP SERIES CAREER'];
  const others = Object.entries(driver.other_series_career_totals || {}).filter(([, t]) => (t?.starts || 0) > 0);
  others.sort((a, b) => (b[1].starts || 0) - (a[1].starts || 0));
  return others.length ? [others[0][1], `${seriesInfo.name(others[0][0]).toUpperCase()} CAREER`] : [null, ''];
}

function CareerTiles({ tiles, label }) {
  if (!tiles) return null;
  return (
    <>
      <div className="driver-tiles-label">{label}</div>
      <div className="driver-tiles">
        {[['STARTS', tiles.starts], ['WINS', tiles.wins], ['TOP 10S', tiles.top10], ['TITLES', tiles.championships]].map(([l, v]) => (
          <div key={l} className="driver-tile"><b>{v || 0}</b><i>{l}</i></div>
        ))}
      </div>
    </>
  );
}

function CupWinsList({ wins }) {
  if (!wins?.length) return null;
  return (
    <div>
      <div className="section-heading">CUP SERIES WINS ({wins.length})</div>
      <ul className="list-clean">
        {wins.map((w, idx) => <li key={idx}>{w.year} — {w.race_name || w.track}</li>)}
      </ul>
    </div>
  );
}

/** Under History: who's been his crew chief in the Cup Series, and how he did
 * with each one. */
function DriverCrewChiefs({ driver, onOpenDriver, onOpenTeam }) {
  const rows = driver.crew_chiefs;
  // (his real career from before the league isn't in here)
  const partial = (driver.career_totals?.starts || 0) > rows.reduce((n, r) => n + r.starts, 0);
  return (
    <div>
      <div className="section-heading">CREW CHIEFS{partial ? ` SINCE ${driver.league_start_year}` : ''}</div>
      {rows.length === 0 ? <p className="muted">None on record.</p> : (
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>Crew Chief</th><th>Years</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th><th>AVG</th><th>Titles</th></tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td><CrewChiefLink chief={r.chief} onOpenDriver={onOpenDriver} onOpenTeam={onOpenTeam} /></td>
                  <td>{r.from === r.to ? r.from : `${r.from}\u2013${r.to}`}</td>
                  <td>{r.starts}</td><td>{r.wins}</td><td>{r.top5}</td><td>{r.top10}</td>
                  <td>{typeof r.avg_finish === 'number' ? r.avg_finish.toFixed(1) : '--'}</td><td>{r.titles}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      )}
    </div>
  );
}

/**
 * A driver's page / pop-up, in sections picked by the tabs under the name:
 * Overview (biography, ratings, accomplishments), Stats, Wins and History. A
 * retired driver who became a crew chief has one page for both, which opens on
 * the Crew Chief tab when that's what was clicked (initialTab).
 */
export function DriverSections({ driver, onOpenTeam, onOpenDriver, onOpenCollege, initialTab = 'overview' }) {
  const seriesInfo = useSeriesInfo();
  const trophyCase = useTrophyCase();
  const [tab, setTab] = useState(initialTab);
  const [shownFor, setShownFor] = useState(driver.name);
  if (shownFor !== driver.name) { setShownFor(driver.name); setTab('overview'); }

  const extra = useDriverExtra(driver.name);
  const hasCup = driver.yearly_stats.length > 0 || (driver.career_totals?.starts || 0) > 0;
  const hasStats = hasCup || (driver.other_series_yearly_stats || []).length > 0;
  const bio = driver.bio || {};
  const card = driver.card || {};
  const winCount = (driver.career_wins || []).length + (driver.other_wins || []).length
    + winLists(driver).reduce((n, k) => n + driver[k].length, 0);
  const historyCount = (driver.history_events || []).length;

  // One line under the name: team, car, manufacturer, age.
  const team = bio.team && !['Free Agent', 'None', 'N/A', 'Unsigned', 'Retired'].includes(bio.team) ? bio.team : null;
  const hasCar = card.car_number !== null && card.car_number !== undefined && card.car_number !== '';
  const summary = (bio.is_retired
    ? [bio.retired_year ? `Retired ${bio.retired_year}` : 'Retired', bio.age != null ? `Age ${bio.age}` : null]
    : [bio.college || team || (bio.team === 'Free Agent' ? 'Free Agent' : null), hasCar ? `#${card.car_number}` : null,
      bio.manufacturer && bio.manufacturer !== 'Unknown' ? bio.manufacturer : null,
      card.series && card.series !== 'NASCAR Cup Series' ? card.series : null,
      bio.age != null ? `Age ${bio.age}` : null]).filter(Boolean).join(' \u00b7 ');

  const [tiles, tilesLabel] = careerTiles(driver, seriesInfo);

  const tabs = (
    <>
      {summary && <div className="driver-summary-line">{summary}</div>}
      <div className="driver-tabs" role="tablist">
        {(driver.crew_chief_id ? [...DRIVER_TABS.slice(0, -1), ['chief', 'Crew Chief'], ...DRIVER_TABS.slice(-1)] : DRIVER_TABS).map(([key, label]) => {
          const count = key === 'wins' ? winCount : 0;
          return (
            <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>
              {label}{count > 0 && <small>{count}</small>}
            </button>
          );
        })}
      </div>
      {tab === 'overview' && <CareerTiles tiles={tiles} label={tilesLabel} />}
    </>
  );

  return (
    <div>
      <DriverProfileTop driver={driver} onOpenTeam={onOpenTeam} onOpenDriver={onOpenDriver} onOpenCollege={onOpenCollege}
        belowHeader={tabs} hideDetails={tab !== 'overview'} />

      {tab === 'overview' && (driver.accomplishments || []).length > 0 && (
        <div>
          <div className="section-heading">ACCOMPLISHMENTS</div>
          <ul className="list-clean">
            {driver.accomplishments.map((a, idx) => <li key={idx}>{a}</li>)}
          </ul>
        </div>
      )}

      {tab === 'chief' && driver.crew_chief_id && <CrewChiefProfile id={driver.crew_chief_id} inDriver onOpenDriver={onOpenDriver} onOpenTeam={onOpenTeam} />}
      {tab === 'trophies' && <><WonTrophies driver={driver.name} />{trophyCase.on && <OwnedCards driver={driver.name} />}</>}
      {tab === 'stats' && (
        <>
          {hasStats && <ExpandStatsButton extra={extra} />}
          {extra.error && <ErrorBox error={extra.error} />}
          {hasCup && <CupYearlyStats driver={driver} onOpenTeam={onOpenTeam} extra={extra} />}
          <LowerSeriesStatsSections extra={extra} rows={driver.other_series_yearly_stats} totals={driver.other_series_career_totals} />
          {(driver.exhibition_results || []).length > 0 && (
            <div>
              <div className="section-heading">EXHIBITION RESULTS</div>
              <div className="table-scroll">
                <SortTable>
                  <thead><tr><th>Year</th><th>#</th><th>Race</th><th>Finish</th></tr></thead>
                  <tbody>
                    {driver.exhibition_results.map((r, i) => (
                      <tr key={i} className={r.finish === 1 ? 'lead-row' : ''}>
                        <td>{r.year}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} size="sm" /></td>
                        <td>{r.race}</td>
                        <td>{r.finish}{r.status && !['Running', 'Finished'].includes(r.status) && <span className="muted" style={{ fontSize: '0.85em' }}> ({r.status})</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          )}
          {!hasStats && !(driver.exhibition_results || []).length && <p className="muted">No starts yet.</p>}
        </>
      )}

      {tab === 'wins' && (
        <>
          <CupWinsList wins={driver.career_wins} />
          {(driver.other_wins || []).length > 0 && (
            <div>
              <div className="section-heading">EXHIBITION WINS ({driver.other_wins.length})</div>
              <ul className="list-clean">
                {driver.other_wins.map((w, idx) => (
                  <li key={idx}>{w.year} — {w.event}</li>
                ))}
              </ul>
            </div>
          )}
          <LowerSeriesWinsSections driver={driver} />
          {winCount === 0 && <p className="muted">No wins yet.</p>}
        </>
      )}

      {tab === 'history' && (
        historyCount > 0 ? (
          <div>
            <div className="section-heading">DRIVER HISTORY</div>
            <ul className="list-clean">
              {driver.history_events.map((e, idx) => (
                <li key={idx}>
                  {e.year}{e.race_number ? ` (Race ${e.race_number})` : ''} — {e.text}
                </li>
              ))}
            </ul>
          </div>
        ) : <p className="muted">Nothing here yet.</p>
      )}
      {tab === 'history' && driver.crew_chiefs && <DriverCrewChiefs driver={driver} onOpenDriver={onOpenDriver} onOpenTeam={onOpenTeam} />}
    </div>
  );
}

/**
 * Inline edit form shown inside DriverCardModal when the person clicks
 * EDIT. Same fields/actions as the Editor page's driver row (rename,
 * ratings, contract/age, move-to-team / free agent / retire for active
 * drivers, or just rename+ratings+affiliate-team for prospects), just
 * compact enough to fit in the card without navigating away.
 */
function DriverEditPanel({ driverName, isProspect, isRetired, initial, onSaved, onCancel }) {
  const { data: teams } = useApiData(() => api.editorTeams(), []);
  const { data: nameLists } = useApiData(() => api.editorNameLists(), []);
  const [edits, setEdits] = useState({});
  const [moveTeam, setMoveTeam] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [showRandomizeConfirm, setShowRandomizeConfirm] = useState(false);
  const merged = { ...initial, ...edits };

  const act = async (fn) => {
    setBusy(true); setError(null);
    try { await fn(); onSaved(); }
    catch (e) { setError(e?.detail || e?.message || 'Error'); setBusy(false); }
  };

  const handleRandomizeRatingsClick = () => {
    if (isConfirmSkipped(RANDOMIZE_RATINGS_SKIP_KEY)) {
      randomizeDriverRatings(setEdits);
    } else {
      setShowRandomizeConfirm(true);
    }
  };

  return (
    <div>
      <div className="section-heading">EDIT {isRetired ? 'RETIRED DRIVER' : isProspect && initial?.showsAsProspect !== false ? 'PROSPECT' : 'DRIVER'}</div>
      {error && <p style={{ color: 'var(--red)', margin: '4px 0' }}>{error}</p>}

      <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.375rem' }}>
        Name:<br />
        <input type="text" value={merged.new_name ?? driverName} style={{ width: '100%' }}
          onChange={(e) => setEdits((p) => ({ ...p, new_name: e.target.value }))} />
      </label>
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
        message={`Are you sure you want to randomize ratings for ${driverName}?`}
        skipStorageKey={RANDOMIZE_RATINGS_SKIP_KEY}
        onConfirm={() => { randomizeDriverRatings(setEdits); setShowRandomizeConfirm(false); }}
        onCancel={() => setShowRandomizeConfirm(false)}
      />

      {!isRetired && (
        <SeriesField currentKey={initial.seriesKey} isPlayer={initial.isPlayer} setEdits={setEdits} />
      )}
      {isProspect && (
        <>
          <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.5rem' }}>
            Affiliate Team:<br />
            <input type="text" defaultValue={initial.team} placeholder="Lower-series team (free text)" style={{ width: '100%' }}
              onChange={(e) => setEdits((p) => ({ ...p, team: e.target.value }))} />
          </label>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>PROMOTE TO CUP</div>
          <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.5rem' }}>
            <select value={moveTeam} onChange={(e) => setMoveTeam(e.target.value)} style={{ flex: 1 }}>
              <option value="">Select team...</option>
              {(teams || []).map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select>
            <button className="cta secondary"
              onClick={() => { if (moveTeam) act(() => api.editorPromoteProspect(driverName, moveTeam)); }}
              disabled={!moveTeam || busy}>
              PROMOTE
            </button>
          </div>
        </>
      )}

      <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.5rem' }}>
        Gender:<br />
        <select defaultValue={initial.gender || 'male'} style={{ width: '100%' }}
          onChange={(e) => setEdits((p) => ({ ...p, gender: e.target.value }))}>
          <option value="male">Male</option>
          <option value="female">Female</option>
        </select>
      </label>

      <HomeField initialValue={initial.home} setEdits={setEdits} />
      <SignatureCelebrationField initialValue={initial.signature_celebration} setEdits={setEdits} />

      {!isRetired && <PersonalityFields values={merged} setEdits={setEdits} />}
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
          {isProspect ? 'Development Yrs' : 'Contract Yrs'}: <input type="number" min={0} max={5} value={merged.contract_years ?? 1}
            style={{ width: '3.75rem' }}
            onChange={(e) => setEdits((p) => ({ ...p, contract_years: e.target.value }))} />
        </label>
        <label style={{ fontSize: '1.0rem' }}>
          Age: <input type="number" min={16} max={60} value={merged.age ?? 25}
            style={{ width: '3.75rem' }}
            onChange={(e) => setEdits((p) => ({ ...p, age: e.target.value }))} />
        </label>
      </div>

      <div className="section-heading" style={{ fontSize: '1.1rem' }}>FAMILY</div>
      <div style={{ marginBottom: '0.5rem' }}>
        <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.25rem' }}>
          Parent(s): <input type="text" defaultValue={initial.father || ''} placeholder="Driver name, or blank for none"
            style={{ width: '13.75rem' }}
            onChange={(e) => setEdits((p) => ({ ...p, father: e.target.value }))} />
        </label>
        <label style={{ fontSize: '1.0rem', display: 'block', marginBottom: '0.25rem' }}>
          Sibling(s): <input type="text" defaultValue={(initial.brothers || []).join(', ')} placeholder="Comma-separated driver names"
            style={{ width: '100%' }}
            onChange={(e) => setEdits((p) => ({ ...p, brothers: e.target.value }))} />
        </label>
        {initial.sons && initial.sons.length > 0 && (
          <p className="muted" style={{ fontSize: '0.9rem', margin: '4px 0 0' }}>
            Sons: {initial.sons.join(', ')} <span style={{ fontStyle: 'italic' }}>(set via that driver's own Parent(s) field)</span>
          </p>
        )}
      </div>

      <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
        <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driverName, edits))} disabled={busy}>SAVE CHANGES</button>
        <button className="cta secondary" onClick={onCancel} disabled={busy}>CANCEL</button>
      </div>

      {isRetired && (
        <div className="cta-row">
          <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driverName, { unretire: true }))} disabled={busy}>
            UNRETIRE
          </button>
        </div>
      )}

      {!isProspect && !isRetired && (
        <>
          <div className="section-heading" style={{ fontSize: '1.1rem' }}>MOVE TO TEAM</div>
          <div style={{ display: 'flex', gap: '0.375rem', marginBottom: '0.5rem' }}>
            <select value={moveTeam} onChange={(e) => setMoveTeam(e.target.value)} style={{ flex: 1 }}>
              <option value="">Select team...</option>
              {(teams || []).map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select>
            <button className="cta secondary" onClick={() => { if (moveTeam) act(() => api.editorMoveDriver(driverName, moveTeam)); }} disabled={!moveTeam || busy}>MOVE</button>
          </div>
          <div className="cta-row">
            <button className="cta secondary" onClick={() => act(() => api.editorUpdateDriver(driverName, { make_free_agent: true }))} disabled={busy}>MAKE FREE AGENT</button>
            <button className="cta danger" onClick={() => act(() => api.editorUpdateDriver(driverName, { retire: true }))} disabled={busy}>RETIRE</button>
          </div>
        </>
      )}
    </div>
  );
}

/**
 * Lightweight popup card showing a driver's bio, career totals, year-by-year
 * stats, and accomplishments -- the same data as History > Driver Lookup,
 * without navigating away from whatever page triggered it. Render
 * conditionally: <DriverCardModal driverName={x} onClose={...} /> only
 * when driverName is non-null.
 */
export default function DriverCardModal({ driverName, onClose, onOpenTeam, onOpenDriver, onOpenCollege, initialTab }) {
  const { data: driver, error, loading, refetch } = useApiData(
    () => api.historyDriver(driverName),
    [driverName]
  );
  const [editing, setEditing] = useState(false);

  const handleOverlayClick = (e) => {
    if (e.target === e.currentTarget) onClose();
  };

  // bio.editable: false only for a name with no driver record (free agents
  // and other unseated drivers are editable too).
  const editable = driver && (driver.bio.editable ?? driver.bio.seat_status !== 'Not active');

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-card driver-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>

        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}

        {driver && editing && (
          <DriverEditPanel
            driverName={driver.name}
            isProspect={!!driver.bio.is_prospect}
            isRetired={!!driver.bio.is_retired}
            initial={{
              ...driver.ratings,
              ...(driver.personality_values || {}),
              age: driver.bio.age,
              contract_years: driver.bio.contract_years,
              team: driver.bio.team,
              showsAsProspect: driver.bio.shows_as_prospect,
              seriesKey: driver.bio.series_key,
              isPlayer: !!driver.bio.is_player,
              gender: driver.bio.gender,
              home: driver.bio.home,
              signature_celebration: driver.bio.signature_celebration || '',
              father: (driver.bio.family || []).find((f) => f.relation === 'Father' || f.relation === 'Mother')?.name || '',
              brothers: (driver.bio.family || []).filter((f) => f.relation === 'Brother' || f.relation === 'Sister').map((f) => f.name),
              sons: (driver.bio.family || []).filter((f) => f.relation === 'Son' || f.relation === 'Daughter').map((f) => f.name),
            }}
            onSaved={onClose}
            onCancel={() => setEditing(false)}
          />
        )}

        {driver && !editing && (
          <div>
            <DriverSections driver={driver} onOpenTeam={onOpenTeam} onOpenDriver={onOpenDriver} onOpenCollege={onOpenCollege} initialTab={initialTab} />
          </div>
        )}

        <div className="cta-row">
          {editable && !editing && (
            <button className="cta secondary" onClick={() => setEditing(true)}>EDIT</button>
          )}
          {driver && !editing && (
            <button className="cta secondary" onClick={() => { onClose(); window.location.hash = `#/history?compare=${encodeURIComponent(driver.name)}&t=${Date.now()}`; }}>COMPARE</button>
          )}
          <button className="cta secondary" onClick={onClose}>CLOSE</button>
        </div>
      </div>
    </div>
  );
}

/**
 * Clickable driver name button that opens the DriverCardModal when clicked.
 */
// Drivers to show in yellow as Chase drivers (set by a race weekend page
// during a Chase; empty everywhere else).
export const ChaseDriversContext = React.createContext(null);

// ---- Settings -> Display Country: a flag before driver names -------------

const COUNTRY_CODES = {
  USA: 'US', Canada: 'CA', Mexico: 'MX', 'México': 'MX', Australia: 'AU', Brazil: 'BR', Brasil: 'BR',
  'New Zealand': 'NZ', Japan: 'JP', Germany: 'DE', France: 'FR', Italy: 'IT', Spain: 'ES', Netherlands: 'NL',
  Ireland: 'IE', Belgium: 'BE', Czechia: 'CZ', 'Czech Republic': 'CZ', 'Puerto Rico': 'PR', Argentina: 'AR',
  'South Africa': 'ZA', Sweden: 'SE', Austria: 'AT', Poland: 'PL', Finland: 'FI', Russia: 'RU', India: 'IN',
  China: 'CN', 'South Korea': 'KR', Greece: 'GR', Switzerland: 'CH', Denmark: 'DK', Norway: 'NO', Portugal: 'PT',
  Venezuela: 'VE', Colombia: 'CO', Chile: 'CL', Uruguay: 'UY', Thailand: 'TH', Malaysia: 'MY', Monaco: 'MC',
  Israel: 'IL', Hungary: 'HU', Philippines: 'PH', UAE: 'AE', 'United Arab Emirates': 'AE', 'Northern Ireland': 'GB',
  Ukraine: 'UA', Turkey: 'TR', Indonesia: 'ID', Peru: 'PE', Romania: 'RO', 'Saudi Arabia': 'SA', Iceland: 'IS',
  Slovakia: 'SK', Slovenia: 'SI', Croatia: 'HR', Serbia: 'RS', Luxembourg: 'LU', Estonia: 'EE', Latvia: 'LV',
  Lithuania: 'LT', 'Dominican Republic': 'DO', Cuba: 'CU', Jamaica: 'JM', 'Costa Rica': 'CR', Panama: 'PA',
  Guatemala: 'GT', Vietnam: 'VN', Singapore: 'SG', Taiwan: 'TW', Qatar: 'QA', Bahrain: 'BH', Egypt: 'EG',
  Morocco: 'MA', Nigeria: 'NG', Kenya: 'KE',
};
// England/Scotland/Wales use the subdivision-flag tag sequences.
const SUBDIVISION_FLAGS = { England: 'gbeng', Scotland: 'gbsct', Wales: 'gbwls' };

export function countryFlag(country) {
  if (!country) return null;
  const sub = SUBDIVISION_FLAGS[country];
  if (sub) {
    return String.fromCodePoint(0x1F3F4, ...[...sub].map((c) => 0xE0000 + c.charCodeAt(0)), 0xE007F);
  }
  const code = COUNTRY_CODES[country];
  if (!code) return null;
  return String.fromCodePoint(...[...code].map((c) => 0x1F1E6 + c.charCodeAt(0) - 65));
}

// Every driver's country, fetched once and again after moving to another
// page (new drivers turn up as the game goes on).
let countryMap = null;
let countryRequest = null;
const countryListeners = new Set();
function loadCountries() {
  if (countryRequest) return;
  const request = api.driverCountries()
    .then((map) => {
      if (request !== countryRequest) return; // a newer load replaced it
      countryMap = map || {};
      countryListeners.forEach((f) => f());
    })
    .catch(() => { if (request === countryRequest) countryRequest = null; });
  countryRequest = request;
}
// The map goes stale whenever the league changes (drivers generated by a
// race, Skip Ahead or the offseason; a loaded save). In-app page changes
// don't fire hashchange, so the engine's own change notice drives this:
// flags on screen reload it (once per burst of changes); otherwise the
// next flag to appear does.
let countryRefreshTimer = null;
function markCountriesStale() {
  if (!countryRequest) return;
  countryRequest = null;
  clearTimeout(countryRefreshTimer);
  countryRefreshTimer = setTimeout(() => { if (countryListeners.size) loadCountries(); }, 400);
}
if (typeof window !== 'undefined') {
  window.addEventListener('nm-data-changed', markCountriesStale);
  window.addEventListener('hashchange', markCountriesStale);
}

export function DriverFlag({ name }) {
  const on = !!getSettings().displayCountry;
  const [, refresh] = React.useState(0);
  React.useEffect(() => {
    if (!on) return undefined;
    const listener = () => refresh((x) => x + 1);
    countryListeners.add(listener);
    loadCountries();
    return () => { countryListeners.delete(listener); };
  }, [on]);
  if (!on || !countryMap || !name) return null;
  const country = countryMap[name] || countryMap._default;
  const flag = countryFlag(country);
  if (!flag) return null;
  return <span className="driver-flag" role="img" aria-label={country} title={country}>{flag}</span>;
}

export function DriverNameLink({ name, onOpen, children }) {
  const chaseDrivers = React.useContext(ChaseDriversContext);
  if (!name) return null;
  const chase = chaseDrivers && chaseDrivers.has(name);
  // The flag goes right after the name, kept with its last word so a
  // narrow column never wraps the flag onto a line by itself.
  let label = children ?? name;
  if (children == null && getSettings().displayCountry) {
    const words = String(name).split(' ');
    const last = words.pop();
    label = (
      <>
        {words.length ? `${words.join(' ')} ` : ''}
        <span className="driver-name-last">{last}<DriverFlag name={name} /></span>
      </>
    );
  } else {
    label = <>{label}<DriverFlag name={name} /></>;
  }
  return (
    <button className={chase ? 'driver-name-link chase-driver' : 'driver-name-link'} onClick={() => onOpen(name)}>
      {label}
    </button>
  );
}
