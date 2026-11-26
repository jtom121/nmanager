import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import StarRating from '../components/StarRating';
import { numberOr } from '../format';

// A curated subset of the backend's NUMBER_BADGE_PALETTE, offered as
// ready-made presets so a player's chosen car number colors are
// guaranteed to look good (no raw color-picker combinations that could
// clash or read poorly).
const NUMBER_COLOR_PRESETS = [
  { bg: '#3ec142', border: '#1c5c22', text: '#1f6b2e' },
  { bg: '#16214f', border: '#e8c250', text: '#e8c250' },
  { bg: '#f5e642', border: '#1a1a1a', text: '#1a3fa0' },
  { bg: '#e8752a', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#e0a83a', border: '#1a1a1a', text: '#1a1a1a' },
  { bg: '#ffffff', border: '#1a3fa0', text: '#1a3fa0' },
  { bg: '#5b2a86', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#28348f', border: '#1a1a1a', text: '#e8c250' },
  { bg: '#c0272d', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#0b6e4f', border: '#1a1a1a', text: '#ffffff' },
  { bg: '#7a1f9c', border: '#e8c250', text: '#e8c250' },
  { bg: '#1a1a1a', border: '#f5e642', text: '#f5e642' },
];

export function NumberColorPicker({ carNumber, colors, onChange }) {
  return (
    <div style={{ marginBottom: '0.75rem' }}>
      <div className="section-heading">CAR NUMBER COLORS (OPTIONAL)</div>
      <div style={{ display: 'flex', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem' }}>
        <NumberBadge number={numberOr(carNumber, '45')} colors={colors} size="lg" />
        <span className="muted">Preview</span>
      </div>
      <div className="cta-row" style={{ flexWrap: 'wrap' }}>
        {NUMBER_COLOR_PRESETS.map((preset, i) => (
          <button
            key={i}
            onClick={() => onChange(preset)}
            style={{
              padding: '0.125rem', background: 'transparent',
              border: colors && colors.bg === preset.bg && colors.text === preset.text ? '2px solid #fff' : '2px solid transparent',
            }}
          >
            <NumberBadge number={numberOr(carNumber, '#')} colors={preset} size="sm" />
          </button>
        ))}
      </div>
      <p className="muted" style={{ marginTop: '0.375rem' }}>
        Leave unset for a randomly-assigned scheme instead.
      </p>
    </div>
  );
}

function TeamForm({ mode, onSubmit, onCancel }) {
  const [teamName, setTeamName] = useState('');
  const [carNumber, setCarNumber] = useState('');
  const [driverName, setDriverName] = useState('');
  const [numberColors, setNumberColors] = useState(null);
  const [numberCheck, setNumberCheck] = useState(null); // null | 'checking' | 'free' | 'taken'
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const checkNumber = async (value) => {
    setCarNumber(value);
    if (!value.trim()) {
      setNumberCheck(null);
      return;
    }
    setNumberCheck('checking');
    try {
      const res = await api.teamNumberTaken(value.trim());
      setNumberCheck(res.taken ? 'taken' : 'free');
    } catch {
      setNumberCheck(null);
    }
  };

  const canSubmit = teamName.trim() && carNumber.trim() && driverName.trim() && numberCheck !== 'taken' && !submitting;

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(teamName.trim(), carNumber.trim(), driverName.trim(), numberColors);
    } catch (err) {
      setError(err);
      setSubmitting(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">{mode === 'recreate' ? 'START A NEW TEAM' : 'CREATE YOUR TEAM'}</div>
      {mode === 'recreate' && (
        <p className="muted">
          Your current driver becomes a free agent and your old team's seat opens up for the AI to fill.
          Your new team starts fresh: $500,000 budget, car rating 70, no charter.
        </p>
      )}
      <div className="section-heading">TEAM NAME</div>
      <input
        type="text"
        placeholder="Team name"
        value={teamName}
        onChange={(e) => setTeamName(e.target.value)}
        style={{ width: '100%', marginBottom: '0.75rem' }}
      />

      <div className="section-heading">CAR NUMBER</div>
      <input
        type="text"
        placeholder="Car number"
        value={carNumber}
        onChange={(e) => checkNumber(e.target.value)}
        style={{ width: '100%', marginBottom: '0.25rem' }}
      />
      {numberCheck === 'checking' && <p className="muted" style={{ marginTop: 0 }}>Checking...</p>}
      {numberCheck === 'taken' && <p style={{ color: 'var(--red)', marginTop: 0 }}>That number is already in use.</p>}
      {numberCheck === 'free' && <p style={{ color: 'var(--green)', marginTop: 0 }}>Available.</p>}

      <div className="section-heading">DRIVER NAME</div>
      <input
        type="text"
        placeholder="Your name"
        value={driverName}
        onChange={(e) => setDriverName(e.target.value)}
        style={{ width: '100%', marginBottom: '0.75rem' }}
      />

      <NumberColorPicker carNumber={carNumber} colors={numberColors} onChange={setNumberColors} />

      <ErrorBox error={error} />
      <div className="cta-row">
        <button className="cta" onClick={handleSubmit} disabled={!canSubmit}>
          {submitting ? 'CREATING...' : (mode === 'recreate' ? 'START NEW TEAM' : 'CREATE TEAM')}
        </button>
        {onCancel && <button className="cta secondary" onClick={onCancel} disabled={submitting}>CANCEL</button>}
      </div>
    </div>
  );
}

function HireTeammatePanel({ seatNumber, onDone, onCancel }) {
  const [candidates, setCandidates] = useState(null);
  const [error, setError] = useState(null);
  const [hiring, setHiring] = useState(null);

  React.useEffect(() => {
    api.teammateCandidates().then(setCandidates).catch(setError);
  }, []);

  const handleHire = async (name) => {
    setHiring(name);
    setError(null);
    try {
      await api.hireTeammate(seatNumber, name);
      await onDone();
    } catch (err) {
      setError(err);
      setHiring(null);
    }
  };

  return (
    <div className="box">
      <div className="box-title">HIRE A TEAMMATE FOR CAR #{seatNumber}</div>
      <p className="muted">
        This car is AI-driven -- you're hiring a teammate to own and manage (upgrades, contract,
        charter), not a driver you'll personally race.
      </p>
      <ErrorBox error={error} />
      {!candidates ? <Loading /> : (
        <div className="table-scroll">
          <table>
            <thead><tr><th>Driver</th><th>Type</th><th>Skill</th><th>Age</th><th>Cost</th><th></th></tr></thead>
            <tbody>
              {[...candidates.free_agents, ...candidates.prospects].map((c) => (
                <tr key={c.name}>
                  <td>{c.name}</td>
                  <td>{c.type === 'prospect' ? 'Prospect' : 'Free Agent'}</td>
                  <td><StarRating value={c.skill} /></td>
                  <td>{c.age}</td>
                  <td>${c.cost.toLocaleString()}</td>
                  <td>
                    <button className="cta secondary" onClick={() => handleHire(c.name)} disabled={hiring !== null}>
                      {hiring === c.name ? 'HIRING...' : 'HIRE'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="cta-row" style={{ marginTop: '0.625rem' }}>
        <button className="cta secondary" onClick={onCancel}>CANCEL</button>
      </div>
    </div>
  );
}

function CarsPanel({ status, onRefresh }) {
  const [hiringSeat, setHiringSeat] = useState(null);
  const [busySeat, setBusySeat] = useState(null);
  const [error, setError] = useState(null);
  const [expanding, setExpanding] = useState(false);

  const handleExpand = async () => {
    setExpanding(true);
    setError(null);
    try {
      await api.expandTeam();
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setExpanding(false);
    }
  };

  const handleRelease = async (seatNumber) => {
    setBusySeat(seatNumber);
    setError(null);
    try {
      await api.releaseTeammate(seatNumber);
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusySeat(null);
    }
  };

  if (hiringSeat !== null) {
    return (
      <HireTeammatePanel
        seatNumber={hiringSeat}
        onCancel={() => setHiringSeat(null)}
        onDone={async () => { setHiringSeat(null); await onRefresh(); }}
      />
    );
  }

  return (
    <div className="box">
      <div className="box-title">YOUR CARS</div>
      <ErrorBox error={error} />
      <div className="table-scroll">
        <table>
          <thead><tr><th>Car</th><th>Driver</th><th>Status</th><th>Rating</th><th></th></tr></thead>
          <tbody>
            {status.cars.map((car) => (
              <tr key={car.number}>
                <td><NumberBadge number={car.number} colors={car.number_colors} driverName={car.driver} size="sm" />{car.is_primary ? ' (Primary)' : ''}</td>
                <td>{car.driver || <span className="muted">— open —</span>}</td>
                <td>{car.is_chartered ? 'CHARTERED' : 'OPEN'}</td>
                <td>{car.effective_rating ?? '—'}</td>
                <td>
                  {!car.driver ? (
                    <button className="cta secondary" onClick={() => setHiringSeat(car.number)}>HIRE DRIVER</button>
                  ) : !car.is_primary ? (
                    <button
                      className="cta secondary"
                      onClick={() => handleRelease(car.number)}
                      disabled={busySeat !== null}
                    >
                      {busySeat === car.number ? 'RELEASING...' : 'RELEASE'}
                    </button>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {status.can_expand ? (
        <div className="cta-row" style={{ marginTop: '0.625rem' }}>
          <button className="cta" onClick={handleExpand} disabled={expanding || status.budget < status.next_expansion_cost}>
            {expanding ? 'EXPANDING...' : `ADD A CAR — $${status.next_expansion_cost.toLocaleString()}`}
          </button>
        </div>
      ) : (
        <p className="muted" style={{ marginTop: '0.625rem' }}>You've reached the maximum of {status.max_cars ?? 4} cars.</p>
      )}
    </div>
  );
}

function TeamStatusView({ status, onRecreateClick, onRefresh }) {
  return (
    <div>
      <div className="box">
        <div className="box-title">{status.team_name.toUpperCase()}</div>
        <div className="stat-strip">
          <div><span className="label">CAR</span><span className="value"><NumberBadge number={status.number} colors={status.number_colors} size="sm" /></span></div>
          <div><span className="label">DRIVER</span><span className="value">{status.driver}</span></div>
          <div><span className="label">BUDGET</span><span className="value">${status.budget.toLocaleString()}</span></div>
          <div><span className="label">RATING</span><span className="value"><StarRating value={status.car_rating} /></span></div>
          <div><span className="label">STATUS</span><span className="value">{status.is_chartered ? 'CHARTERED' : 'OPEN'}</span></div>
        </div>
        {!status.is_chartered && (
          <p className="muted" style={{ marginTop: '0.625rem' }}>
            Your team doesn't own a charter yet, so you aren't guaranteed a starting spot every week.
            Visit the Upgrade Shop to buy one.
          </p>
        )}
        <div className="cta-row">
          <Link to="/upgrade-shop" className="cta" style={{ textDecoration: 'none' }}>GO TO UPGRADE SHOP</Link>
          <Link to="/race-weekend" className="cta secondary" style={{ textDecoration: 'none' }}>GO TO RACE WEEKEND</Link>
        </div>
      </div>

      <CarsPanel status={status} onRefresh={onRefresh} />

      <div className="box">
        <div className="box-title">START A DIFFERENT TEAM</div>
        <p className="muted">
          Not happy with how things are going? You can start over with a new team and driver.
          Your current driver will become a free agent and your old team's seat opens up for the AI.
        </p>
        <div className="cta-row">
          <button className="cta danger" onClick={onRecreateClick}>START A NEW TEAM</button>
        </div>
      </div>
    </div>
  );
}

export default function MyTeamPage() {
  const { teamStatus, refreshTeamStatus, checking } = useGame();
  const [recreating, setRecreating] = useState(false);

  const handleCreate = async (teamName, carNumber, driverName, numberColors) => {
    await api.createTeam(teamName, carNumber, driverName, numberColors);
    await refreshTeamStatus();
  };

  const handleRecreate = async (teamName, carNumber, driverName, numberColors) => {
    await api.recreateTeam(teamName, carNumber, driverName, numberColors);
    await refreshTeamStatus();
    setRecreating(false);
  };

  if (checking) return <Loading />;

  if (recreating) {
    return <TeamForm mode="recreate" onSubmit={handleRecreate} onCancel={() => setRecreating(false)} />;
  }

  if (!teamStatus) {
    return <TeamForm mode="create" onSubmit={handleCreate} />;
  }

  return <TeamStatusView status={teamStatus} onRecreateClick={() => setRecreating(true)} onRefresh={refreshTeamStatus} />;
}
