import React, { Fragment, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import { DriverNameLink, ChaseDriversContext } from './DriverCardModal';
import { TeamNameLink } from './TeamCardModal';
import { useNameCardModals } from './useNameCardModals';
import { ordinal, trackType } from '../format';
import { useOwnTeam, YourTeamFinishes } from './YourTeam';
import NumberBadge from './NumberBadge';
import StartingLineupButton from './StartingLineup';
import SortTable from './SortTable';

/**
 * Shows a past race the way the post-race screen in Race Weekend does:
 * truncated top-10 results + the full recap article first, with a
 * "View Full Results" button revealing the complete finishing order.
 * Backed by GET /api/schedule/{race_index} (current season) or
 * GET /api/history/race-result/{year}/{race_index} (any completed season,
 * when `year` is passed) -- both return the same build_saved_race_result
 * shape including the recap article, so this is purely a frontend
 * presentation choice, no new backend data needed beyond the year-aware
 * lookup itself.
 *
 * Used by SchedulePage (clicking a completed race, current season only)
 * and RaceWinnerLookup (clicking a race row, which can span any year),
 * so all three views land on the exact same component.
 *
 * Usage: <RaceResultSummary raceIndex={n} onClose={...} />
 *        <RaceResultSummary raceIndex={n} year={2026} onClose={...} />
 */
const EVENT_TAG_CLASS = {
  'Caution': 'chase',
  'Overtime': 'chase',
  'Penalty': 'chase-eliminated',
  'Fight': 'chase-eliminated',
  'Suspension': 'chase-eliminated',
  'Celebration': 'win',
  'Stage 1': 'win',
  'Stage 2': 'win',
  'Stage 3': 'win',
  'White flag': 'white-flag',
  'Red flag': 'red-flag',
  'Weather': 'weather',
  'Checkered flag': 'checkered',
};

// A yellow: the caution itself, a stage break or the overtime caution. Other
// cars caught up on a caution lap (Crash/Spin/Tire/Flip tags) belong to it;
// a road course spin on a green lap doesn't.
const YELLOW_TAGS = new Set(['Caution', 'Stage 1', 'Stage 2', 'Stage 3', 'Overtime']);
// A stage end without a caution (stage cautions turned off) stays green.
const isYellow = (ev) => YELLOW_TAGS.has(ev.tag) && !ev.no_caution;
const INCIDENT_TAGS = new Set(['Crash', 'Spin', 'Tire', 'Flip']);
const EVENT_FILTERS = [
  { key: 'all', label: 'All', test: () => true },
  { key: 'cautions', label: 'Cautions', test: (ev, yellowLaps) => isYellow(ev) || ev.tag === 'Red flag' || (INCIDENT_TAGS.has(ev.tag) && yellowLaps.has(ev.lap)) },
  { key: 'lead', label: 'Lead Changes', test: (ev) => ev.tag === 'Lead change' || ev.tag === 'Green flag' || ev.tag === 'White flag' || ev.tag === 'Checkered flag'
    || (ev.tag === 'Restart' && /takes the lead/.test(ev.text || ''))
    || (ev.tag === 'Pit Road' && /lead/.test(ev.text || '')) },
  { key: 'dnfs', label: 'DNFs', test: (ev) => ev.tag === 'Flip' || /out of the race|crashes out|car flips|flip!/i.test(ev.text || '') },
  { key: 'penalties', label: 'Penalties', test: (ev) => ev.tag === 'Penalty' || ev.tag === 'To the rear' || ev.tag === 'Suspension' || (ev.tag === 'Inspection' && /fail/i.test(ev.text || '')) },
  { key: 'pit', label: 'Pit Road', test: (ev) => ev.tag === 'Pit stop' || ev.tag === 'Weather' || /pit road|pit crew/i.test(ev.text || '') },
];

function eventTagClass(ev) {
  if (ev.tag === 'Inspection') return /fail/i.test(ev.text || '') ? 'chase-eliminated' : '';
  return EVENT_TAG_CLASS[ev.tag] || '';
}

function eventLapLabel(lap) {
  if (lap === 0) return 'Pre-race';
  if (lap == null) return 'Post-race';
  return lap;
}

/**
 * Every event of a Cup race in order (Race Events pop-up). Only races run
 * since the events were added carry `events`, so callers show the button
 * only when the list exists. `rows` (the race's results) supply each
 * driver's number and colors.
 */
// Playback: one event every EVENT_REVEAL_MS at normal speed; fast-forward
// cycles through these speeds.
const EVENT_REVEAL_MS = 1400;
// ...by track type, so races take about the same time to watch whatever the
// track: superspeedway races have the most events, road courses the fewest.
const EVENT_REVEAL_MS_BY_TYPE = {
  superspeedway: 950, short_track: 1300, dirt_track: 1300, intermediate: 1450, road_course: 1500, street_course: 1500,
};
export function eventRevealMs(trackType) {
  return EVENT_REVEAL_MS_BY_TYPE[trackType] || EVENT_REVEAL_MS;
}
// After a yellow (caution, stage break or the overtime caution) the next
// event waits this many times longer, like the field slowing under yellow.
const CAUTION_PAUSE_MULTIPLIER = 2.5;
// ...and the same suspense after the white flag, before the final lap plays out.
const LONG_PAUSE_TAGS = new Set([...YELLOW_TAGS, 'White flag', 'Red flag']);
const PLAYBACK_SPEEDS = [1, 2, 4, 8];

/**
 * VCR-style transport for the Race Events playback: play/pause, fast
 * forward (cycles 1x/2x/4x/8x) and skip to the end, with a lap counter.
 */
function EventPlaybackControls({ playing, speed, done, onPlayPause, onFastForward, onSkip }) {
  return (
    <div className="playback-buttons">
      <button className={`nav-btn playback-btn${playing && !done ? ' active' : ''}`} onClick={onPlayPause}
        aria-label={playing && !done ? 'Pause' : done ? 'Replay' : 'Play'} title={playing && !done ? 'Pause' : done ? 'Replay' : 'Play'}>
        <span className="playback-icon">{playing && !done ? '❚❚' : '▶'}</span>
      </button>
      <button className={`nav-btn playback-btn${speed > 1 && !done ? ' active' : ''}`} onClick={onFastForward} disabled={done}
        aria-label={speed > 1 ? `Fast forward (${speed}x)` : 'Fast forward'} title={speed > 1 ? `Fast forward (${speed}x)` : 'Fast forward'}>
        <span className="playback-icon">{'▶▶'}</span>
        {speed > 1 && !done && <span className="playback-speed">{speed}x</span>}
      </button>
      <button className="nav-btn playback-btn" onClick={onSkip} disabled={done} aria-label="Skip to end" title="Skip to end">
        <span className="playback-icon">{'▶▌'}</span>
      </button>
    </div>
  );
}

// The flag after each event: yellow under caution, red during a red flag,
// green from the restart, white on the last lap, checkered at the finish.
const FLAG_AFTER_TAG = {
  Caution: 'yellow', 'Stage 1': 'yellow', 'Stage 2': 'yellow', 'Stage 3': 'yellow', Overtime: 'yellow', 'Final-lap caution': 'yellow',
  'Red flag': 'red', Restart: 'green', 'White flag': 'white', 'Checkered flag': 'checkered',
};
const FLAG_LABEL = { green: 'GREEN FLAG', yellow: 'YELLOW FLAG', red: 'RED FLAG', white: 'WHITE FLAG', checkered: 'CHECKERED FLAG' };
const NAME_SUFFIXES = new Set(['JR.', 'JR', 'SR.', 'SR', 'II', 'III', 'IV']);

// "Ricky Stenhouse Jr." -> "STENHOUSE JR.", "Ryan McCall" -> "McCALL".
function leaderboardName(name) {
  const parts = String(name || '').trim().split(/\s+/);
  let start = parts.length - 1;
  if (parts.length > 2 && NAME_SUFFIXES.has(parts[start].toUpperCase())) start -= 1;
  // Keep surname particles: "Shane van Gisbergen" -> "VAN GISBERGEN".
  while (start > 1 && /^(van|von|de|da|del|della|di|la|le|du|der|den)$/i.test(parts[start - 1])) start -= 1;
  return parts.slice(start)
    .map((word) => (/^Mc[A-Z]/.test(word) ? `Mc${word.slice(2).toUpperCase()}` : word.toUpperCase()))
    .join(' ');
}

// An event's text with the Chase drivers' names in yellow.
function ChaseHighlightedText({ text, chaseDrivers }) {
  if (!text || !chaseDrivers || !chaseDrivers.size) return text || null;
  const names = [...chaseDrivers].filter((n) => n && text.includes(n)).sort((a, b) => b.length - a.length);
  if (!names.length) return text;
  const pattern = new RegExp(`(${names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'g');
  return text.split(pattern).map((part, i) => (
    chaseDrivers.has(part) ? <span key={i} className="chase-name">{part}</span> : <Fragment key={i}>{part}</Fragment>
  ));
}

// Heading across the top, then the cars down the left column and on down
// the right (1-5 | 6-10), so the two columns line up row for row.
function LeaderboardGrid({ heading, cars, byDriver }) {
  const chaseDrivers = useContext(ChaseDriversContext);
  const rows = Math.max(1, Math.ceil(cars.length / 2));
  return (
    <div>
      <div className="race-board-heading">{heading}</div>
      <div className="race-board-grid" style={{ gridTemplateRows: `repeat(${rows}, auto)` }}>
        {cars.map((cell) => {
          const row = byDriver[cell.driver] || {};
          return (
            <div key={cell.driver} className="race-board-car" title={cell.driver}>
              <span className="race-board-pos">{cell.pos}.</span>
              <NumberBadge number={row.number} colors={row.number_colors} driverName={cell.driver} alt={row.number_colors_alt} size="sm" />
              <span className={chaseDrivers && chaseDrivers.has(cell.driver) ? 'race-board-name chase-name' : 'race-board-name'}>
                {leaderboardName(cell.driver)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Live points: the top five at the moment (in the season's last race, the
// top five of those still in the title hunt), with where they're running.
function ChampionshipBoard({ champ, mode, label, byDriver }) {
  if (mode === 'bubble') return <BubbleBoard rows={champ} label={label} byDriver={byDriver} />;
  return <TitleBoard champ={champ} mode={mode} label={label} byDriver={byDriver} />;
}

// The last race before the Chase or Playoffs: everyone whose spot is still
// open, with the cutoff between those in and those out as they're running.
function BubbleBoard({ rows, label, byDriver }) {
  const inside = rows.filter((r) => r[4]).length;
  const hasGap = rows.some((r) => r[5] != null);
  return (
    <div className="race-champ-grid race-bubble">
      <div className="race-board-heading race-champ-title">{label}</div>
      <span className="race-champ-head">POS</span>
      <span className="race-champ-head">PTS</span>
      <span className="race-champ-head" title="Points ahead of or behind the cutoff">{hasGap ? '+/-' : ''}</span>
      {rows.map(([pos, driver, pts, absentBadge, , gap, standing], i) => {
        const row = byDriver[driver] || absentBadge || {};
        return (
          <Fragment key={driver}>
            {i === inside && <div className="race-bubble-cut"><span>CUTOFF</span></div>}
            <span className="race-board-pos">{standing ? `${standing}.` : ''}</span>
            <span className="race-board-car" title={driver}>
              <NumberBadge number={row.number} colors={row.number_colors} driverName={driver} alt={row.number_colors_alt} size="sm" />
              <span className="race-board-name">{leaderboardName(driver)}</span>
            </span>
            <span className="race-champ-num">{pos || '—'}</span>
            <span className="race-champ-num race-champ-pts">{Number(pts).toLocaleString('en-US')}</span>
            <span className="race-champ-num">{gap == null ? '' : typeof gap === 'number' ? (gap > 0 ? `+${gap}` : gap === 0 ? 'TIED' : gap) : gap}</span>
          </Fragment>
        );
      })}
    </div>
  );
}

function TitleBoard({ champ, mode, label, byDriver }) {
  const chaseDrivers = useContext(ChaseDriversContext);
  const leaderPts = champ.length ? champ[0][2] : 0;
  return (
    <div>
      <div className="race-champ-grid">
        {/* The column titles sit on the heading's own line. */}
        <div className="race-board-heading race-champ-title">
          {label || (mode === 'standings' ? 'STANDINGS' : 'CHAMPIONSHIP')}
          {mode === 'playoffs' && <span className="race-champ-note"> &middot; best finisher wins the title</span>}
        </div>
        <span className="race-champ-head">POS</span>
        <span className="race-champ-head">PTS</span>
        <span className="race-champ-head">GAP</span>
        {champ.slice(0, 5).map(([pos, driver, pts, absentBadge], i) => {
          // Someone not in this race (injured, suspended) brings their own
          // number with them.
          const row = byDriver[driver] || absentBadge || {};
          const gap = pts - leaderPts;
          return (
            <Fragment key={driver}>
              <span className="race-board-pos">{i + 1}.</span>
              <span className="race-board-car" title={driver}>
                <NumberBadge number={row.number} colors={row.number_colors} driverName={driver} alt={row.number_colors_alt} size="sm" />
                <span className={chaseDrivers && chaseDrivers.has(driver) ? 'race-board-name chase-name' : 'race-board-name'}>
                  {leaderboardName(driver)}
                </span>
              </span>
              <span className="race-champ-num">{pos || '—'}</span>
              <span className="race-champ-num race-champ-pts">{Number(pts).toLocaleString('en-US')}</span>
              <span className="race-champ-num">{i === 0 || mode === 'playoffs' ? '—' : (gap === 0 ? 'TIED' : gap)}</span>
            </Fragment>
          );
        })}
      </div>
    </div>
  );
}

export function RaceEventsModal({ title, events, rows, onClose, scheduledLaps, trackType, timed = false }) {
  // During the Chase its drivers' names are yellow here too.
  const chaseDrivers = useContext(ChaseDriversContext);
  const [filter, setFilter] = useState('all');
  // Events are revealed one at a time, like watching the race.
  const [revealed, setRevealed] = useState(events.length ? 1 : 0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const lastRowRef = useRef(null);
  const done = revealed >= events.length;
  // A clicked event: the header shows the race as of that event (click it
  // again, or let the next event come in, to go back to the latest).
  const [selected, setSelected] = useState(null);
  useEffect(() => { setSelected(null); }, [revealed]);

  useEffect(() => {
    if (!playing || done) return undefined;
    const lastShown = events[revealed - 1];
    const wait = (eventRevealMs(trackType) * (lastShown && LONG_PAUSE_TAGS.has(lastShown.tag) ? CAUTION_PAUSE_MULTIPLIER : 1)) / speed;
    const timer = setTimeout(() => setRevealed((n) => Math.min(events.length, n + 1)), wait);
    return () => clearTimeout(timer);
  }, [playing, done, speed, revealed, events.length, trackType]);

  useEffect(() => {
    // Keep the newest event in view while it plays.
    if (done || !lastRowRef.current) return;
    // On a short screen (phone sideways) the whole popup scrolls, so only
    // follow the events once they're scrolled into view -- otherwise the
    // board would be pulled off the screen.
    const row = lastRowRef.current;
    if (window.matchMedia && window.matchMedia('(max-height: 560px)').matches) {
      const prev = row.previousElementSibling || row;
      if (prev.getBoundingClientRect().top > window.innerHeight) return;
    }
    row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [revealed, done]);

  const byDriver = {};
  (rows || []).forEach((r) => { byDriver[r.driver] = r; });
  const active = EVENT_FILTERS.find((f) => f.key === filter) || EVENT_FILTERS[0];
  const yellowLaps = new Set(events.filter(isYellow).map((ev) => ev.lap));
  const visible = events.slice(0, revealed);
  const shown = visible.filter((ev) => active.test(ev, yellowLaps));
  const asOf = selected != null && selected < visible.length ? visible.slice(0, selected + 1) : visible;
  const current = asOf[asOf.length - 1];
  // Scheduled distance: given, else where the checkered flag fell.
  const checkered = events.find((ev) => ev.tag === 'Checkered flag');
  const distance = scheduledLaps || (checkered && checkered.lap) || null;
  let flag = null;
  let running = null;
  asOf.forEach((ev) => {
    if (ev.lap > 0 && !flag) flag = 'green';
    if (FLAG_AFTER_TAG[ev.tag] && !ev.no_caution) flag = FLAG_AFTER_TAG[ev.tag];
    if (ev.running) running = ev.running;
  });
  let lapText = '';
  if (current) {
    if (current.lap === 0) lapText = 'PRE-RACE';
    else if (current.lap == null || flag === 'checkered') lapText = 'FINAL';
    else if (distance && current.lap > distance) lapText = `LAP ${current.lap} - OVERTIME`;
    else if (distance && current.lap === distance) lapText = `LAP ${current.lap} - FINAL LAP`;
    // Counting the lap being run (lap 91 of 100: 10 to go).
    // A timed race (the 6 Hours of NASCAR) has no laps-to-go count.
    else lapText = distance && !timed ? `LAP ${current.lap} - ${distance - current.lap + 1} TO GO` : `LAP ${current.lap}`;
  }
  const topCars = running ? running.top.map((driver, i) => ({ driver, pos: i + 1 })) : [];
  const userCars = running ? (running.user || []).map(([pos, driver]) => ({ driver, pos })) : [];
  const champ = running && running.champ ? running.champ : [];

  const handlePlayPause = () => {
    if (done) { setRevealed(events.length ? 1 : 0); setSpeed(1); setPlaying(true); return; }
    setPlaying((p) => !p);
  };
  const handleFastForward = () => {
    setSpeed((s) => PLAYBACK_SPEEDS[(PLAYBACK_SPEEDS.indexOf(s) + 1) % PLAYBACK_SPEEDS.length]);
    setPlaying(true);
  };
  const handleSkip = () => { setRevealed(events.length); setPlaying(false); };

  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card race-events-card">
        {/* Lap, flag, controls and leaderboard stay in view while the
            events below scroll. */}
        <div className="race-events-top">
          <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
          <div className="race-events-title-row">
            <div className="race-events-title">{title || 'RACE EVENTS'}</div>
            <EventPlaybackControls
              playing={playing} speed={speed} done={done}
              onPlayPause={handlePlayPause} onFastForward={handleFastForward} onSkip={handleSkip}
            />
          </div>
          <div className="race-events-lapline">
            <span className="race-events-lap" aria-live="polite">{lapText}</span>
            {flag && <span className={`race-events-flag flag-${flag}`}>{FLAG_LABEL[flag]}</span>}
          </div>
          {topCars.length > 0 && (
            <div className="race-board">
              <LeaderboardGrid heading="RUNNING ORDER" cars={topCars} byDriver={byDriver} />
              {champ.length > 0 && (
                <>
                  <div className="race-board-divider" />
                  <ChampionshipBoard champ={champ} mode={running.champ_mode} label={running.champ_label} byDriver={byDriver} />
                </>
              )}
              {userCars.length > 0 && (
                <>
                  <div className="race-board-divider" />
                  <LeaderboardGrid heading="YOUR TEAM" cars={userCars} byDriver={byDriver} />
                </>
              )}
            </div>
          )}
          {/* The filters stay put with the board; only the events scroll. */}
          <div className="nav-row event-filters">
            {EVENT_FILTERS.map((f) => (
              <button
                key={f.key}
                className={`nav-btn${filter === f.key ? ' active' : ''}`}
                onClick={() => setFilter(f.key)}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>
        <div className="race-events-scroll">
        <div className="table-scroll">
          <table>
            <thead><tr><th>Lap</th><th>#</th><th>Event</th></tr></thead>
            <tbody>
              {shown.length === 0 && (
                <tr><td colSpan={3} className="muted">{done ? 'None in this race.' : 'None yet.'}</td></tr>
              )}
              {shown.map((ev, idx) => {
                const cars = (ev.drivers || (ev.driver ? [ev.driver] : [])).map((d) => byDriver[d]).filter(Boolean);
                // A line between the race and the post-race events.
                const firstPost = ev.lap == null && idx > 0 && shown[idx - 1].lap != null;
                return (
                  <Fragment key={idx}>
                  {firstPost && <tr className="event-divider"><td colSpan={3} /></tr>}
                  <tr ref={idx === shown.length - 1 ? lastRowRef : null}
                    onClick={() => { const at = events.indexOf(ev); setSelected((cur) => (cur === at ? null : at)); }}
                    title="Show the running order at this point"
                    className={`event-row${ev.tag === 'Checkered flag' ? ' lead-row' : ''}${!done && idx === shown.length - 1 ? ' event-new' : ''}${selected === events.indexOf(ev) ? ' event-selected' : ''}`}>
                    <td className="pos-num" style={{ whiteSpace: 'nowrap' }}>{eventLapLabel(ev.lap)}</td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                        {cars.map((car) => (
                          <NumberBadge key={car.driver} number={car.number} colors={car.number_colors} driverName={car.driver} alt={car.number_colors_alt} size="sm" />
                        ))}
                      </div>
                    </td>
                    <td>
                      <span className={`tag${eventTagClass(ev) ? ` ${eventTagClass(ev)}` : ''}`} style={{ marginRight: '0.5rem', whiteSpace: 'nowrap' }}>{ev.tag}</span>
                      <ChaseHighlightedText text={ev.text} chaseDrivers={chaseDrivers} />
                    </td>
                  </tr>
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
        </div>
      </div>
    </div>
  );
}

// Who earned each bonus the series had on (full results, between the stages
// and the standings). `results` is the full finishing order, for the badges.
export function RaceBonusPoints({ bonuses, results, openDriver }) {
  if (!bonuses || !bonuses.length) return null;
  const byDriver = Object.fromEntries((results || []).map((r) => [r.driver, r]));
  return (
    <div style={{ marginTop: '1rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>BONUS POINTS</div>
      <SortTable>
        <thead><tr><th>Bonus</th><th>Pts</th><th>Earned By</th></tr></thead>
        <tbody>
          {bonuses.map((b) => {
            const same = b.drivers.every((d) => d[1] === b.drivers[0][1]);
            return (
              <tr key={b.key}>
                <td>{b.label}</td>
                <td style={{ whiteSpace: 'nowrap' }}>{same ? `+${b.drivers[0][1]}` : '—'}</td>
                <td>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.375rem 1rem' }}>
                    {b.drivers.map(([name, points]) => {
                      const r = byDriver[name] || {};
                      return (
                        <span key={name} style={{ whiteSpace: 'nowrap' }}>
                          <NumberBadge number={r.number} colors={r.number_colors} driverName={name} alt={r.number_colors_alt} size="sm" />{' '}
                          <DriverNameLink name={name} onOpen={openDriver} />{!same && ` +${points}`}
                        </span>
                      );
                    })}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </SortTable>
    </div>
  );
}

// Points standings right after a race (top 10), with how many spots each
// driver moved in it.
export function PostRaceStandings({ rows, openDriver, label }) {
  if (!rows || !rows.length) return null;
  const move = (change) => {
    if (change == null) return <span className="muted">NEW</span>;
    if (change > 0) return <span className="standings-up">+{change}</span>;
    if (change < 0) return <span className="standings-down">{change}</span>;
    return <span className="muted">—</span>;
  };
  return (
    <div style={{ marginTop: '1rem' }}>
      <div className="section-heading" style={{ fontSize: '1.1rem' }}>{label ? `${label} — TOP 10` : 'POINTS STANDINGS — TOP 10'}</div>
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Pos</th><th>+/-</th><th>#</th><th>Driver</th><th>Wins</th><th>Points</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.driver}>
                <td className="pos-num">{r.position}</td>
                <td>{move(r.change)}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td>{r.wins}</td>
                <td>{r.points}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

export default function RaceResultSummary({ raceIndex, year, onClose, defaultShowFull = false, defaultShowEvents = false, watch = false }) {
  const { data, error, loading, refetch } = useApiData(
    () => (year != null ? api.raceResultDetailByYear(year, raceIndex) : api.raceResultDetail(raceIndex)),
    [raceIndex, year]
  );
  const [showFullResults, setShowFullResults] = useState(defaultShowFull);
  const [showEvents, setShowEvents] = useState(defaultShowEvents || watch);
  // Watching (NASCAR Classics): the results stay hidden until the Race
  // Events are closed, like Watch Races.
  const [watching, setWatching] = useState(watch);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const own = useOwnTeam();

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  if (watching && showEvents && data.race_events?.length > 0) {
    return (
      <RaceEventsModal title={data.race_name?.toUpperCase()} events={data.race_events} rows={data.results} trackType={data.playback_type || data.type}
        scheduledLaps={data.scheduled_laps} onClose={() => { setShowEvents(false); setWatching(false); }} />
    );
  }

  const top10 = data.results.slice(0, 10);
  const rows = showFullResults ? data.results : top10;

  return (
    <div className="box">
      <div className="box-title">{data.race_name?.toUpperCase() || `RACE ${raceIndex + 1}`} — RESULTS</div>
      <p className="muted">
        {trackType(data.type)} &middot; {data.race_laps} laps{data.scheduled_laps && data.race_laps > data.scheduled_laps ? ` (${data.scheduled_laps} scheduled)` : ''} &middot;{' '}
        {data.lead_changes} lead changes
        {data.weather_type && data.weather_type !== 'clear' ? ` \u00b7 ${data.weather_note || data.weather_type}` : ''}
      </p>

      <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          {!showFullResults
            ? <button className="cta secondary" onClick={() => setShowFullResults(true)}>VIEW FULL RESULTS</button>
            : <button className="cta secondary" onClick={() => setShowFullResults(false)}>HIDE FULL RESULTS</button>}
          <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>
          <StartingLineupButton title={data.race_name?.toUpperCase()} rows={data.results} dnq={data.dnq_results} rear={data.sent_to_rear} />
      </div>
      <YourTeamFinishes rows={year == null || own.name ? data.results.filter((r) => own.name && r.team === own.name).map((r) => ({ ...r, finish: r.position })) : []} />
      {showEvents && !(data.race_events?.length > 0) && (
        <p className="muted" style={{ marginTop: 0 }}>
          {data.replay_removed
            ? 'This race’s Race Events replay was deleted to save memory (Settings > Memory).'
            : 'No race events were recorded for this race — it was run before the game started keeping them.'}
        </p>
      )}

      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th>Started</th><th>Pts</th><th>Status</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.driver} className={`${r.position === 1 ? 'lead-row' : ''} ${own.rowClass(r.team)}`}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} />{r.rookie && <span className="tag" style={{ marginLeft: '0.3125rem' }}>R</span>}</td>
                <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                <td>{r.start ? ordinal(r.start) : '—'}</td>
                <td>{r.race_points ?? 0}</td>
                <td>{r.status || '—'}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>

      {!showFullResults && data.article && (
        <div style={{ marginTop: '1rem' }}>
          <div className="section-heading">RACE RECAP</div>
          <div className="article-text">{data.article}</div>
        </div>
      )}

      {showFullResults && [1, 2, 3].some((n) => data[`stage_${n}_results`]?.length > 0) && (
        <div style={{ marginTop: '1rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            {[1, 2, 3].filter((n) => data[`stage_${n}_results`]?.length > 0).map((n) => (
              <div key={n}>
                <div className="section-heading" style={{ fontSize: '1.1rem' }}>STAGE {n} TOP 10</div>
                <div className="table-scroll">
                <SortTable>
                  <thead><tr><th>Pos</th><th>#</th><th>Driver</th></tr></thead>
                  <tbody>
                    {data[`stage_${n}_results`].map((r) => (
                      <tr key={r.position}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} alt={r.number_colors_alt} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {showFullResults && <RaceBonusPoints bonuses={data.bonus_points} results={data.results} openDriver={openDriver} />}

      {showFullResults && <PostRaceStandings rows={data.standings_after} label={data.standings_label} openDriver={openDriver} />}

      {onClose && (
        <div className="cta-row">
          <button className="cta secondary" onClick={onClose}>CLOSE</button>
        </div>
      )}

      {showEvents && data.race_events?.length > 0 && (
        <RaceEventsModal title={data.race_name?.toUpperCase()} events={data.race_events} rows={data.results} trackType={data.playback_type || data.type} scheduledLaps={data.scheduled_laps} onClose={() => setShowEvents(false)} />
      )}
      <Modals />
    </div>
  );
}
