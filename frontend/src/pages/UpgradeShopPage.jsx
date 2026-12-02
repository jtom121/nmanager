import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import StarRating from '../components/StarRating';

const TABS = ['Upgrade Team', 'Upgrade Driver'];

function UpgradeTeamTab() {
  const { refreshTeamStatus, teamStatus } = useGame();
  const { data, error, loading, refetch } = useApiData(() => api.upgradeShopStatus(), []);
  const [busyKey, setBusyKey] = useState(null);
  const [actionError, setActionError] = useState(null);
  const cars = (teamStatus && teamStatus.cars) || [];
  const primaryNumber = teamStatus ? teamStatus.number : null;
  const [selectedCar, setSelectedCar] = useState(null);
  const activeCarNumber = selectedCar ?? primaryNumber;
  const activeCar = cars.find((c) => String(c.number) === String(activeCarNumber));

  const handleBuyUpgrade = async (key) => {
    setBusyKey(key);
    setActionError(null);
    try {
      await api.buyUpgrade(key);
      await refetch();
      await refreshTeamStatus();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusyKey(null);
    }
  };

  const handleBuyCharter = async () => {
    setBusyKey('charter');
    setActionError(null);
    try {
      await api.buyCharter(activeCarNumber !== primaryNumber ? activeCarNumber : undefined);
      await refetch();
      await refreshTeamStatus();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusyKey(null);
    }
  };

  if (loading) return <Loading />;
  if (error) {
    if (error.status === 404) return <NoTeamYet />;
    return <ErrorBox error={error} onRetry={refetch} />;
  }
  if (!data) return null;
  const { team, upgrades, charter_cost } = data;
  const carIsChartered = activeCar ? activeCar.is_chartered : team.is_chartered;

  return (
    <div>
      <div className="box">
        <div className="box-title">TEAM STATUS</div>
        <div className="stat-strip">
          <div><span className="label">BUDGET</span><span className="value">${team.budget.toLocaleString()}</span></div>
          <div><span className="label">CAR RATING</span><span className="value"><StarRating value={team.car_rating} /></span></div>
          <div><span className="label">STATUS</span><span className="value">{team.is_chartered ? 'CHARTERED' : 'OPEN'}</span></div>
        </div>
        <p className="muted" style={{ marginTop: '0.625rem' }}>
          Engine and Headquarters upgrades strengthen your whole organization (every car benefits).
          Charters are purchased per car -- pick which car below.
        </p>
      </div>

      <ErrorBox error={actionError} />

      <div className="box">
        <div className="box-title">CAR UPGRADES</div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th>Upgrade</th><th>Rating Gain</th><th>Cost</th><th></th></tr>
            </thead>
            <tbody>
              {upgrades.map((u) => (
                <tr key={u.key}>
                  <td>{u.label}</td>
                  <td>+{u.rating_gain}</td>
                  <td>${u.cost.toLocaleString()}</td>
                  <td>
                    <button
                      className="cta secondary"
                      onClick={() => handleBuyUpgrade(u.key)}
                      disabled={busyKey !== null || team.budget < u.cost}
                    >
                      {busyKey === u.key ? 'BUYING...' : 'BUY'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="box">
        <div className="box-title">CHARTER</div>
        {cars.length > 1 && (
          <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
            {cars.map((c) => (
              <button
                key={c.number}
                className={`nav-btn${String(activeCarNumber) === String(c.number) ? ' active' : ''}`}
                onClick={() => setSelectedCar(c.number)}
              >
                <NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /> {c.driver || '(open)'}{c.is_chartered ? ' — CHARTERED' : ''}
              </button>
            ))}
          </div>
        )}
        {carIsChartered ? (
          <p>Car #{activeCarNumber} already owns a charter — it's guaranteed a starting spot every race.</p>
        ) : (
          <div>
            <p className="muted">
              An open (uncharted) car isn't guaranteed a starting spot every week and races
              with a weaker car than a chartered teammate would. Buying a charter removes both
              penalties for good, for the selected car.
            </p>
            <div className="cta-row">
              <button
                className="cta"
                onClick={handleBuyCharter}
                disabled={busyKey !== null || team.budget < charter_cost}
              >
                {busyKey === 'charter' ? 'BUYING...' : `BUY CHARTER FOR #${activeCarNumber} — $${charter_cost.toLocaleString()}`}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function DriverStatRow({ stat, budget, driverName, onBuy, busy }) {
  const [quantity, setQuantity] = useState(1);
  const [quote, setQuote] = useState(null);
  const [quoting, setQuoting] = useState(false);
  const atMax = stat.current >= stat.max;

  useEffect(() => {
    if (atMax || quantity <= 0) {
      setQuote(null);
      return;
    }
    let cancelled = false;
    setQuoting(true);
    api.quoteDriverUpgrade(stat.key, quantity, driverName)
      .then((res) => { if (!cancelled) setQuote(res); })
      .catch(() => { if (!cancelled) setQuote(null); })
      .finally(() => { if (!cancelled) setQuoting(false); });
    return () => { cancelled = true; };
  }, [stat.key, quantity, atMax, driverName]);

  const canAfford = quote && quote.total_cost <= budget;

  return (
    <tr>
      <td>{stat.label}</td>
      <td>{stat.current} / {stat.max}</td>
      <td>{atMax ? '—' : `$${stat.next_point_cost.toLocaleString()}`}</td>
      <td>
        {!atMax && (
          <input
            type="number"
            min="1"
            max={stat.points_to_max || 1}
            value={quantity}
            onChange={(e) => setQuantity(Math.max(1, parseInt(e.target.value, 10) || 1))}
            style={{ width: '3.75rem' }}
          />
        )}
      </td>
      <td>
        {atMax ? (
          <span className="tag">MAX</span>
        ) : quoting ? (
          <span className="muted">...</span>
        ) : quote ? (
          <span>
            ${quote.total_cost.toLocaleString()}
            {quote.capped ? ` (only ${quote.points_buyable} left to max)` : ''}
          </span>
        ) : null}
      </td>
      <td>
        {!atMax && (
          <button
            className="cta secondary"
            onClick={() => onBuy(stat.key, quantity)}
            disabled={busy || !canAfford}
          >
            {busy ? 'BUYING...' : 'BUY'}
          </button>
        )}
      </td>
    </tr>
  );
}

function UpgradeDriverTab() {
  const { refreshTeamStatus, teamStatus } = useGame();
  const cars = (teamStatus && teamStatus.cars) || [];
  const driverOptions = cars.filter((c) => c.driver).map((c) => c.driver);
  const [selectedDriver, setSelectedDriver] = useState(null);
  const activeDriver = selectedDriver || (teamStatus && teamStatus.driver) || driverOptions[0] || null;

  const { data, error, loading, refetch } = useApiData(() => api.upgradeDriverStatus(activeDriver), [activeDriver]);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);

  const noDriver = teamStatus && !driverOptions.length;

  const handleBuy = async (statKey, points) => {
    setBusy(true);
    setActionError(null);
    try {
      await api.buyDriverUpgrade(statKey, points, activeDriver);
      await refetch();
      await refreshTeamStatus();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  if (noDriver) {
    return (
      <div className="box">
        <p className="muted" style={{ margin: 0 }}>None of your cars has a driver yet. Sign one on the My Team page.</p>
      </div>
    );
  }
  if (loading) return <Loading />;
  if (error) {
    if (error.status === 404) return <NoTeamYet />;
    return <ErrorBox error={error} onRetry={refetch} />;
  }
  if (!data) return null;

  const aggressionStat = data.stats.find((s) => s.key === 'aggression');

  return (
    <div>
      <div className="box">
        <div className="box-title">{data.driver_name?.toUpperCase()}</div>
        {driverOptions.length > 1 && (
          <div className="cta-row" style={{ marginBottom: '0.625rem' }}>
            {driverOptions.map((name) => (
              <button
                key={name}
                className={`nav-btn${activeDriver === name ? ' active' : ''}`}
                onClick={() => setSelectedDriver(name)}
              >
                {name}
              </button>
            ))}
          </div>
        )}
        <p className="muted">
          Budget: ${data.budget.toLocaleString()}. Each point costs more than the last —
          early gains are cheap, but pushing toward an elite rating takes real investment.
        </p>
      </div>

      <ErrorBox error={actionError} />

      <div className="box">
        <div className="box-title">DRIVER RATINGS</div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th>Stat</th><th>Rating</th><th>Next Point</th><th>Qty</th><th>Total</th><th></th></tr>
            </thead>
            <tbody>
              {data.stats.map((stat) => (
                <DriverStatRow
                  key={stat.key}
                  stat={stat}
                  budget={data.budget}
                  driverName={activeDriver}
                  onBuy={handleBuy}
                  busy={busy}
                />
              ))}
            </tbody>
          </table>
        </div>
        {aggressionStat && (
          <p className="muted" style={{ marginTop: '0.75rem' }}>
            Note: Aggression is a tradeoff, not a pure upgrade — a higher rating helps you pass
            and gain positions, but also raises your chances of a wreck or spin once it climbs
            high enough. The other six ratings have no downside.
          </p>
        )}
      </div>
    </div>
  );
}

function NoTeamYet() {
  return (
    <div className="box">
      <div className="box-title">UPGRADE SHOP</div>
      <p>You don't have a team yet.</p>
      <div className="cta-row">
        <Link to="/my-team" className="cta" style={{ textDecoration: 'none' }}>CREATE YOUR TEAM</Link>
      </div>
    </div>
  );
}

export default function UpgradeShopPage() {
  const [tab, setTab] = useState('Upgrade Team');

  return (
    <div>
      <div className="nav-row">
        {TABS.map((t) => (
          <button
            key={t}
            className={`nav-btn${tab === t ? ' active' : ''}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 'Upgrade Team' && <UpgradeTeamTab />}
      {tab === 'Upgrade Driver' && <UpgradeDriverTab />}
    </div>
  );
}
