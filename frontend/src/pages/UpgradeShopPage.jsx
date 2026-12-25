import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import StarRating from '../components/StarRating';
import { DriverFlag } from '../components/DriverCardModal';
import SortTable from '../components/SortTable';

const TABS = ['Upgrade Team', 'Upgrade Driver'];


const moneyShort = (n) => {
  if (n === null || n === undefined) return '—';
  const a = Math.abs(n);
  if (a >= 1e6) return `$${(a / 1e6).toFixed(2).replace(/\.?0+$/, '')}M`;
  if (a >= 1e3) return `$${Math.round(a / 1e3)}K`;
  return `$${a}`;
};

function Bar({ label, value, min = 40, max = 100, note, text }) {
  const pct = Math.max(0, Math.min(100, ((value - min) / (max - min)) * 100));
  return (
    <div className="rating-bar car-bar">
      <span className="rb-label">{label}</span>
      <span className="rb-track"><span className="rb-fill" style={{ width: `${pct}%` }} /></span>
      <span className="rb-value">{text ?? Math.round(value * 10) / 10}</span>
      {note && <span className="rb-note muted">{note}</span>}
    </div>
  );
}

const PROJECT_AREAS = [['engine', 'Engine'], ['aero', 'Aero'], ['chassis', 'Chassis'], ['suspension', 'Suspension'], ['reliability', 'Reliability']];

function ProjectsBox({ car, budget, inDebt, busy, act }) {
  const [area, setArea] = useState('aero');
  const [size, setSize] = useState('medium');
  const [aggressive, setAggressive] = useState(false);
  const agg = aggressive && area !== 'reliability';
  const q = car.quotes[`${area}:${size}:${agg ? 1 : 0}`];
  const full = car.projects.length >= car.project_slots;
  const unit = area === 'reliability' ? 'reliability' : area;
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title" style={{ marginBottom: 0 }}>R&amp;D PROJECTS</div>
        <span className="muted">{car.projects.length}/{car.project_slots} running</span>
      </div>
      <p className="muted small-text">
        Bigger gains than parts, but they take race weeks and the result isn't guaranteed. Projects keep working
        through the winter (8 weeks).
      </p>
      {car.projects.map((p) => (
        <div key={p.id} className="project-row">
          <div className="project-head">
            <b>{p.size_label} {p.area_label.toLowerCase()}</b>{p.aggressive && <span className="tag small warn">AGGRESSIVE</span>}
            <span className="muted"> · aiming for +{p.target}</span>
          </div>
          <Bar label="PROGRESS" value={p.weeks_total - p.weeks_left} min={0} max={p.weeks_total} text={`${p.weeks_left} wk${p.weeks_left === 1 ? '' : 's'} left`} />
          <div className="person-actions">
            <button className="cta secondary small" disabled={busy} onClick={() => act(() => api.cancelCarProject(p.id))}>
              CANCEL{p.refund ? ` (${moneyShort(p.refund)} back)` : ''}
            </button>
          </div>
        </div>
      ))}
      <div className="section-heading">START A PROJECT</div>
      <div className="seg-toggle">
        {PROJECT_AREAS.map(([k, label]) => (
          <button key={k} className={area === k ? 'active' : ''} onClick={() => setArea(k)}>{label.toUpperCase()}</button>
        ))}
      </div>
      <div className="seg-toggle">
        {car.sizes.map((sz) => (
          <button key={sz.key} className={size === sz.key ? 'active' : ''} onClick={() => setSize(sz.key)}>{sz.label.toUpperCase()}</button>
        ))}
      </div>
      {area !== 'reliability' && (
        <label className="check-line">
          <input type="checkbox" checked={aggressive} onChange={(e) => setAggressive(e.target.checked)} />
          Aggressive: 40% more gain, more variance, and it costs reliability
        </label>
      )}
      {q && (
        <p className="project-quote">
          {q.weeks} race weeks · {moneyShort(q.cost)} up front · expected <b className="gold">+{q.expected_low} to +{q.expected_high}</b> {unit}
          {q.reliability_cost ? <span className="warn-text"> · about −{q.reliability_cost} reliability</span> : null}
        </p>
      )}
      <button className="cta" disabled={busy || full || inDebt || !q || budget < q.cost} onClick={() => act(() => api.startCarProject(area, size, agg))}>
        {full ? 'ALL SLOTS IN USE' : 'START PROJECT'}
      </button>
    </div>
  );
}

function PartsBox({ car, budget, inDebt, busy, act, teamDiscount }) {
  const groups = PROJECT_AREAS.map(([k, label]) => [k, label, car.parts.filter((p) => p.area === k)]);
  return (
    <div className="box">
      <div className="box-title">PARTS</div>
      <p className="muted small-text">
        Fitted right away. Each part can go on the car once per rules season; when the rules change in the
        offseason, you can fit them again. Some trade reliability for speed.
        {teamDiscount ? ` Prices include your ${Math.round(teamDiscount * 100)}% manufacturer discount.` : ''}
      </p>
      {groups.map(([k, label, parts]) => (
        <div key={k}>
          <div className="section-heading">{label.toUpperCase()}</div>
          {parts.map((p) => (
            <div key={p.key} className={`market-row${p.fitted ? ' blocked' : ''}`}>
              <div className="market-main">
                <div className="market-name">{p.label}</div>
                <div className="market-sub">
                  <span className="gold">+{p.gain} {k === 'reliability' ? 'reliability' : k}</span>
                  {p.reliability ? <span className={p.reliability < 0 ? 'warn-text' : 'good-text'}> · {p.reliability > 0 ? '+' : ''}{p.reliability} reliability</span> : null}
                </div>
                <div className="market-note">{p.description}</div>
              </div>
              <div className="market-side">
                {p.fitted ? <span className="tag small">FITTED</span> : (
                  <>
                    <div className="market-ask">{moneyShort(p.cost)}</div>
                    <button className="cta secondary small" disabled={busy || inDebt || budget < p.cost} onClick={() => act(() => api.buyCarPart(p.key))}>BUY</button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

function FacilitiesBox({ car, budget, inDebt, busy, act }) {
  return (
    <div className="box">
      <div className="box-title">FACILITIES</div>
      <p className="muted small-text">Long-term investments: they never wear off, but each level costs $100K a season to run.</p>
      {car.facilities.map((f) => (
        <div key={f.key} className="market-row">
          <div className="market-main">
            <div className="market-name">
              {f.label}{' '}
              <span className="level-dots">{Array.from({ length: f.max_level }, (_, i) => (i < f.level ? '●' : '○')).join('')}</span>
            </div>
            <div className="market-note">{f.description}</div>
            {f.upkeep > 0 && <div className="market-note">Upkeep {moneyShort(f.upkeep)} / season</div>}
          </div>
          <div className="market-side">
            {f.next_cost ? (
              <>
                <div className="market-ask">{moneyShort(f.next_cost)}</div>
                <button className="cta secondary small" disabled={busy || inDebt || budget < f.next_cost} onClick={() => act(() => api.buildFacility(f.key))}>
                  {f.level ? `LEVEL ${f.level + 1}` : 'BUILD'}
                </button>
              </>
            ) : <span className="tag small">MAX</span>}
          </div>
        </div>
      ))}
    </div>
  );
}

function UpgradeTeamTab() {
  const { refreshTeamStatus, teamStatus } = useGame();
  const { data, error, loading, refetch } = useApiData(() => api.upgradeShopStatus(), []);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [busyKey, setBusyKey] = useState(null);
  const cars = (teamStatus && teamStatus.cars) || [];
  const primaryNumber = teamStatus ? teamStatus.number : null;
  const [selectedCar, setSelectedCar] = useState(null);
  const activeCarNumber = selectedCar ?? primaryNumber;
  const activeCar = cars.find((c) => String(c.number) === String(activeCarNumber));

  const act = async (fn) => {
    setBusy(true);
    setActionError(null);
    try {
      await fn();
      await refetch();
      await refreshTeamStatus();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleBuyCharter = async () => {
    setBusyKey('charter');
    await act(() => api.buyCharter(activeCarNumber !== primaryNumber ? activeCarNumber : undefined));
    setBusyKey(null);
  };

  if (loading) return <Loading />;
  if (error) {
    if (error.status === 404) return <NoTeamYet />;
    return <ErrorBox error={error} onRetry={refetch} />;
  }
  if (!data) return null;
  const { team, car, charter_cost } = data;
  const carIsChartered = activeCar ? activeCar.is_chartered : team.is_chartered;
  const relFactor = car.reliability_factor;

  return (
    <div className="my-team">
      <div className="box">
        <div className="box-title">YOUR CAR</div>
        <div className="stat-strip">
          <div><span className="label">BUDGET</span><span className="value">{moneyShort(team.budget)}</span></div>
          <div><span className="label">OVERALL</span><span className="value">{Math.round(car.overall)}</span></div>
          <div><span className="label">RELIABILITY</span><span className="value">{Math.round(car.reliability)}</span></div>
        </div>
        <p className="muted small-text">
          Every car on your team shares this development. Your overall rating is the average of the four track types.
        </p>
        <div className="section-heading">BY TRACK TYPE</div>
        {car.tracks.map((t) => <Bar key={t.key} label={t.label.toUpperCase()} value={t.value} />)}
        <div className="section-heading">AREAS</div>
        {car.areas.map((a) => <Bar key={a.key} label={a.label.toUpperCase()} value={a.value} />)}
        <p className="muted small-text">
          Superspeedways lean on engine and aero; intermediates on aero and engine; short tracks on chassis and
          suspension; road courses on suspension and chassis.
        </p>
        <Bar label="RELIABILITY" value={car.reliability} />
        <p className="muted small-text">
          Mechanical failures happen {relFactor < 1 ? `${Math.round((1 - relFactor) * 100)}% less` : relFactor > 1 ? `${Math.round((relFactor - 1) * 100)}% more` : 'about as'} often {relFactor === 1 ? 'as' : 'than'} an average car's.
          Each offseason the rules change: you lose {Math.round(car.rules_reset_share * 100)}% of every area's gain above {car.baseline} (less with the right facility).
        </p>
      </div>

      <ErrorBox error={actionError} />
      {team.in_debt && <p style={{ color: 'var(--red)' }}>Your team is in debt. You can't buy anything until you're back above zero.</p>}

      <ProjectsBox car={car} budget={team.budget} inDebt={team.in_debt} busy={busy} act={act} />
      <PartsBox car={car} budget={team.budget} inDebt={team.in_debt} busy={busy} act={act} teamDiscount={team.mfr && team.mfr.discount} />
      <FacilitiesBox car={car} budget={team.budget} inDebt={team.in_debt} busy={busy} act={act} />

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
                <NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /> {c.driver || '(open)'}{c.driver && <DriverFlag name={c.driver} />}{c.is_chartered ? ' — CHARTERED' : ''}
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
                disabled={busy || team.in_debt || team.budget < charter_cost}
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
          Budget: {data.budget < 0 ? '-' : ''}${Math.abs(data.budget).toLocaleString()}. Each point costs more than the last —
          early gains are cheap, but pushing toward an elite rating takes real investment.
        </p>
      </div>

      <ErrorBox error={actionError} />

      <div className="box">
        <div className="box-title">DRIVER RATINGS</div>
        <div className="table-scroll">
          <SortTable>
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
          </SortTable>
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
