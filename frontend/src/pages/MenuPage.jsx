import OwnerNotice from '../components/OwnerNotice';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { DriverNameLink } from '../components/DriverCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import NumberBadge from '../components/NumberBadge';
import HofVoteModal from '../components/HofVoteModal';
import CustomizeLeaguePage from './CustomizeLeaguePage';
import { trackType } from '../format';
import SaveNamePrompt from '../components/SaveNamePrompt';

function StartScreen() {
  const { startNewLeague } = useGame();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);
  const [customizing, setCustomizing] = useState(false);
  // Settings waiting on a save name (undefined = defaults; null = no prompt).
  const [naming, setNaming] = useState(null);

  const handleStart = (settings) => {
    setError(null);
    setNaming({ settings });
  };

  const startNamed = async (saveName) => {
    setStarting(true);
    setError(null);
    try {
      await startNewLeague({ ...(naming?.settings || {}), save_name: saveName });
    } catch (err) {
      setError(err);
      setStarting(false);
      setNaming(null);
    }
  };

  const prompt = naming && (
    <SaveNamePrompt busy={starting} onConfirm={startNamed} onCancel={() => setNaming(null)} />
  );

  if (customizing) {
    return (
      <>
        <CustomizeLeaguePage
          starting={starting}
          startError={error}
          onStart={handleStart}
          onCancel={() => { setCustomizing(false); setError(null); }}
        />
        {prompt}
      </>
    );
  }

  return (
    <div className="box">
      <div className="box-title">WELCOME</div>
      {prompt}
      <p>
        No league is currently active. Start a new Cup Series league to seed
        a fresh field of teams and drivers and begin the season, or load a
        save from the Save / Load page.
      </p>

      <ErrorBox error={error} onRetry={() => handleStart(undefined)} />
      <div className="cta-row">
        <button className="cta" onClick={() => handleStart(undefined)} disabled={starting}>
          {starting ? 'STARTING...' : 'START NEW LEAGUE'}
        </button>
        <button className="cta secondary" onClick={() => setCustomizing(true)} disabled={starting}>
          CUSTOMIZE LEAGUE
        </button>
        <Link to="/saves" className="cta secondary" style={{ textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }}>
          LOAD A SAVE
        </Link>
      </div>
      <OwnerNotice />
    </div>
  );
}

function NewsBox() {
  const { data, error, loading, refetch } = useApiData(() => api.nascarNews(), []);

  return (
    <div className="box">
      <div className="box-title">NASCAR NEWS</div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {data && (
        <div>
          <p className="muted" style={{ marginTop: 0 }}>{data.heading}</p>
          <ul className="list-clean">
            {data.stories.map((story, idx) => (
              <li key={idx}>{story.headline ?? story}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function MiniStandingsBox() {
  const { data, error, loading, refetch } = useApiData(() => api.standings(), []);
  const { openDriver, Modals } = useNameCardModals();
  const rows = data?.rows?.slice(0, 5) || [];

  return (
    <div className="box">
      <div className="box-title">STANDINGS</div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {data && rows.length === 0 && <p className="muted">No standings yet — run a race weekend first.</p>}
      {data && rows.length > 0 && (
        <div>
          <div className="table-scroll">
          <table>
            <tbody>
              {rows.map((row) => (
                <tr key={row.driver} className={row.position === 1 ? 'lead-row' : ''}>
                  <td className="pos-num">{row.position}</td>
                  <td><NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /></td>
                  <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                  <td>{row.points} pts</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          <div className="cta-row">
            <Link to="/standings" className="cta secondary" style={{ textDecoration: 'none' }}>FULL STANDINGS</Link>
          </div>
          <Modals />
        </div>
      )}
    </div>
  );
}

function MiniScheduleBox() {
  const { data, error, loading, refetch } = useApiData(() => api.schedule(), []);
  const { openDriver, Modals } = useNameCardModals();
  // Show a small window centered on "next race": a couple completed races
  // for context, plus the upcoming ones.
  let rows = [];
  if (data && data.length > 0) {
    const nextIndex = data.findIndex((r) => r.is_next);
    const centerIndex = nextIndex === -1 ? data.length - 1 : nextIndex;
    const start = Math.max(0, centerIndex - 1);
    rows = data.slice(start, start + 5);
  }

  return (
    <div className="box">
      <div className="box-title">SCHEDULE</div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {data && rows.length > 0 && (
        <div>
          <div className="table-scroll">
          <table>
            <tbody>
              {rows.map((race) => (
                <tr key={race.race_number} className={race.is_next ? 'lead-row' : ''}>
                  <td className="pos-num">{race.race_number}</td>
                  <td>{race.name}</td>
                  <td>
                    {race.completed
                      ? <DriverNameLink name={race.winner_name} onOpen={openDriver}>{race.winner}</DriverNameLink>
                      : race.is_next
                        ? <span className="tag win">NEXT</span>
                        : <span className="muted">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          <Modals />
          <div className="cta-row">
            <Link to="/schedule" className="cta secondary" style={{ textDecoration: 'none' }}>FULL SCHEDULE</Link>
          </div>
        </div>
      )}
    </div>
  );
}

function HofVoteButton() {
  const { data: available, refetch } = useApiData(() => api.hofVoteAvailable(), []);
  const [open, setOpen] = useState(false);
  if (!available || !available.available) return null;
  return (
    <>
      <div className="box">
        <div className="box-title">★ HALL OF FAME ★</div>
        <p className="muted" style={{ marginTop: 0 }}>
          You can vote for this year's Hall of Fame class any time before the All-Star race.
        </p>
        <div className="cta-row">
          <button className="cta" onClick={() => setOpen(true)}>VOTE FOR HALL OF FAME</button>
        </div>
      </div>
      <HofVoteModal open={open} onClose={() => { setOpen(false); refetch(); }} />
    </>
  );
}

function Dashboard() {
  const { menuState, teamStatus } = useGame();
  if (!menuState) return <Loading />;

  const { current_year, current_race_index, total_races, season_complete, chase_active, next_race, allstar_available, allstar_completed } = menuState;

  return (
    <>
    <HofVoteButton />
    <div className="grid-2">
      <div>
        {!teamStatus && (
          <div className="box">
            <div className="box-title">OWN A TEAM</div>
            <p className="muted">
              You're currently spectating this league. Create your own team to compete for real,
              with a budget, a car to upgrade, and a driver of your own.
            </p>
            <div className="cta-row">
              <Link to="/my-team" className="cta" style={{ textDecoration: 'none' }}>CREATE YOUR TEAM</Link>
            </div>
          </div>
        )}

        <div className="box">
          <div className="box-title">LEAGUE STATUS</div>
          <div className="stat-strip">
            <div><span className="label">YEAR</span><span className="value">{current_year}</span></div>
            <div><span className="label">RACE</span><span className="value">{current_race_index}/{total_races}</span></div>
            <div><span className="label">CHASE</span><span className="value">{chase_active ? 'YES' : 'NO'}</span></div>
          </div>
        </div>

        <div className="box">
          <div className="box-title">QUICK LINKS</div>
          <ul className="list-clean">
            {teamStatus && <li><Link to="/my-team">My Team</Link></li>}
            {teamStatus && <li><Link to="/upgrade-shop">Upgrade Shop</Link></li>}
            <li><Link to="/teams">View Teams, Drivers, Ratings</Link></li>
            <li><Link to="/skip-ahead">Skip Ahead</Link></li>
            <li><Link to="/standings">View Standings</Link></li>
            <li><Link to="/schedule">View Schedule / Results</Link></li>
            <li><Link to="/history">League History</Link></li>
          </ul>
        </div>

        <NewsBox />
      </div>

      <div>
        {season_complete ? (
          <div className="box">
            <div className="box-title">SEASON COMPLETE</div>
            <p>The {current_year} season has wrapped up. Head to the Offseason page to run Silly Season and advance the league to {current_year + 1}.</p>
            <div className="cta-row">
              <Link to="/offseason" className="cta" style={{ textDecoration: 'none' }}>GO TO OFFSEASON</Link>
            </div>
          </div>
        ) : allstar_available ? (
          <div>
            <div className="box" style={{ borderColor: 'var(--gold)' }}>
              <div className="box-title" style={{ color: 'var(--gold)' }}>★ ALL-STAR RACE THIS WEEK</div>
              <p>
                The All-Star Race is this week — a non-points race alongside the {next_race?.name || 'next race'}.
                Run The Open, cast your fan vote, and crown an All-Star winner on Race Weekend.
              </p>
              <div className="cta-row">
                <Link to="/race-weekend" className="cta" style={{ textDecoration: 'none' }}>GO TO RACE WEEKEND</Link>
              </div>
            </div>
            {next_race && (
              <div className="box">
                <div className="box-title">UP NEXT — {next_race.name.toUpperCase()}</div>
                <p className="muted">{next_race.track_note}</p>
              </div>
            )}
          </div>
        ) : next_race ? (
          <div className="box">
            <div className="box-title">NEXT RACE — {next_race.name.toUpperCase()}</div>
            <div className="stat-strip">
              <div><span className="label">TRACK</span><span className="value">{next_race.track}</span></div>
              <div><span className="label">TYPE</span><span className="value">{trackType(next_race.type)}</span></div>
              <div><span className="label">LAPS</span><span className="value">{next_race.laps}</span></div>
              <div><span className="label">DISTANCE</span><span className="value">{next_race.distance_miles}mi</span></div>
            </div>
            {next_race.track_note && (
              <p className="muted">{next_race.track_note}</p>
            )}
            {next_race.past_winners && next_race.past_winners.length > 0 && (
              <div>
                <div className="section-heading" style={{ fontSize: '1.1rem', marginTop: '0.5rem' }}>PAST WINNERS HERE</div>
                <ul className="list-clean">
                  {next_race.past_winners.slice(0, 4).map((w, i) => (
                    <li key={i}>{w.year} — {w.driver}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="cta-row">
              <Link to="/race-weekend" className="cta" style={{ textDecoration: 'none' }}>GO TO RACE WEEKEND</Link>
            </div>
          </div>
        ) : null}

        <MiniStandingsBox />
        <MiniScheduleBox />
      </div>
    </div>
    </>
  );
}

export default function MenuPage() {
  const { hasActiveLeague, checking, menuState } = useGame();

  if (checking || hasActiveLeague === null) return <Loading label="CHECKING LEAGUE STATUS..." />;
  if (!hasActiveLeague) return <StartScreen />;
  return <Dashboard />;
}

