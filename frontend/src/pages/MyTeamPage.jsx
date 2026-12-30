import TakeOver from '../components/TakeOver';
import CrewChiefLink, { ChiefStars } from '../components/CrewChiefs';
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import StarRating from '../components/StarRating';
import { DriverNameLink } from '../components/DriverCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import { numberOr } from '../format';
import { useApiData } from '../api/useApiData';
import HighlightedText from '../components/HighlightedText';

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

const money = (n) => (n === null || n === undefined ? '—' : `${n < 0 ? '-' : ''}$${Math.abs(Math.round(n)).toLocaleString()}`);
const moneyShort = (n) => {
  if (n === null || n === undefined) return '—';
  const a = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (a >= 1e6) return `${sign}$${(a / 1e6).toFixed(a >= 1e7 ? 1 : 2).replace(/\.?0+$/, '')}M`;
  if (a >= 1e3) return `${sign}$${Math.round(a / 1e3)}K`;
  return `${sign}$${a}`;
};
const seasons = (y) => `${y} season${y === 1 ? '' : 's'}`;
const moraleClass = (m) => (m >= 65 ? 'good' : m >= 50 ? '' : 'bad');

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

/** The car numbers nobody's using: tap one to take it. */
function FreeNumbers({ free, value, onPick }) {
  const [all, setAll] = useState(false);
  if (!free) return null;
  if (!free.length) return <p className="muted" style={{ marginTop: 0 }}>Every number from 0 to 99 is taken. Try one from 100 to 199.</p>;
  return (
    <div style={{ marginBottom: '0.75rem' }}>
      <button type="button" className="tcase-link" onClick={() => setAll(!all)} aria-expanded={all}>
        {all ? 'Hide free numbers' : `Show the ${free.length} free numbers`}
      </button>
      {all && (
        <div className="free-numbers">
          {free.map((n) => (
            <button key={n} type="button" className={`chip${String(value) === String(n) ? ' active' : ''}`} onClick={() => onPick(String(n))}>{n}</button>
          ))}
        </div>
      )}
    </div>
  );
}

/** ADD A CAR: what it costs, and which number it runs. */
function AddCarModal({ cost, budget, onAdded, onClose }) {
  const { data, error: listError } = useApiData(() => api.freeNumbers(), []);
  const [number, setNumber] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const pick = number || data?.suggested || '';
  const taken = data && /^\d+$/.test(pick) && Number(pick) < 100 && !data.free.includes(Number(pick)) && pick !== data.suggested;
  const add = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.expandTeam(pick);
      await onAdded();
      onClose();
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  };
  return (
    <Modal title="ADD A CAR" onClose={onClose} narrow>
      <p style={{ marginTop: 0 }}>
        A new car costs <b className="gold">{money(cost)}</b>, leaving you {money(budget - cost)}. It comes with a pit crew, but you'll
        need to sign a driver and hire a crew chief for it.
      </p>
      {!data && !listError ? <Loading /> : (
        <>
          <div className="section-heading">CAR NUMBER</div>
          <input type="text" inputMode="numeric" value={pick} onChange={(e) => setNumber(e.target.value.trim())} aria-label="Car number"
            style={{ width: '100%', marginBottom: '0.35rem' }} />
          {taken && <p style={{ color: 'var(--red)', marginTop: 0 }}>That number is already in use.</p>}
          <FreeNumbers free={data?.free} value={pick} onPick={setNumber} />
        </>
      )}
      <ErrorBox error={error || listError} />
      <div className="cta-row">
        <button className="cta" disabled={busy || !pick || taken} onClick={add}>{busy ? 'ADDING...' : `ADD THE CAR FOR ${moneyShort(cost)}`}</button>
        <button className="cta secondary" disabled={busy} onClick={onClose}>CANCEL</button>
      </div>
    </Modal>
  );
}

function TeamForm({ mode, onSubmit, onCancel, onTakenOver }) {
  const [way, setWay] = useState('new');
  const [teamName, setTeamName] = useState('');
  const [carNumber, setCarNumber] = useState('');
  const [numberColors, setNumberColors] = useState(null);
  const [makes, setMakes] = useState(null);
  const [make, setMake] = useState(null);
  const [numberCheck, setNumberCheck] = useState(null); // null | 'checking' | 'free' | 'taken'
  const [free, setFree] = useState(null);
  useEffect(() => {
    api.freeNumbers().then((r) => setFree(r.free)).catch(() => {});
    api.teamManufacturers().then((r) => {
      setMakes(r.manufacturers);
      setMake((r.manufacturers.find((m) => m.name === 'Chevrolet') || r.manufacturers[0] || {}).name || null);
    }).catch(() => setMakes([]));
  }, []);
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

  const canSubmit = teamName.trim() && carNumber.trim() && numberCheck !== 'taken' && !submitting;

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(teamName.trim(), carNumber.trim(), numberColors, make);
    } catch (err) {
      setError(err);
      setSubmitting(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">{mode === 'recreate' ? 'CHANGE TEAMS' : 'YOUR TEAM'}</div>
      <div className="seg-toggle">
        <button className={way === 'new' ? 'active' : ''} onClick={() => setWay('new')}>START A NEW TEAM</button>
        <button className={way === 'take' ? 'active' : ''} onClick={() => setWay('take')}>TAKE OVER A TEAM</button>
      </div>
      {way === 'take' ? <TakeOver onDone={onTakenOver} onCancel={onCancel} /> : <>
      <p className="muted" style={{ marginTop: 0 }}>
        {mode === 'recreate'
          ? 'Your drivers become free agents, your crew chiefs go back on the market, and your old cars open up for the AI. '
          : 'You run the front office: sign drivers, hire a crew chief for every car, build the pit crews and keep the books. '}
        A new team starts with $500,000, a car rating of 70 and no charter. Without a charter a car races about 2 points below its rating. After creating the team, sign a driver for your car.
      </p>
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
        inputMode="numeric"
        placeholder="Car number"
        value={carNumber}
        onChange={(e) => checkNumber(e.target.value)}
        style={{ width: '100%', marginBottom: '0.25rem' }}
      />
      {numberCheck === 'checking' && <p className="muted" style={{ marginTop: 0 }}>Checking...</p>}
      {numberCheck === 'taken' && <p style={{ color: 'var(--red)', marginTop: 0 }}>That number is already in use.</p>}
      {numberCheck === 'free' && <p style={{ color: 'var(--green)', marginTop: 0 }}>Available.</p>}
      <FreeNumbers free={free} value={carNumber} onPick={checkNumber} />

      <div className="section-heading">MANUFACTURER</div>
      {makes === null ? <Loading /> : (
        <>
          <div className="seg-toggle">
            {makes.map((m) => (
              <button key={m.name} className={make === m.name ? 'active' : ''} onClick={() => setMake(m.name)}>{m.name.toUpperCase()}</button>
            ))}
          </div>
          {make && (
            <p className="muted small-text" style={{ marginTop: 0 }}>
              {(() => {
                const m = makes.find((x) => x.name === make);
                const n = m ? m.teams : 0;
                return `${n} other team${n === 1 ? '' : 's'} run ${make}. Each make ranks its teams: the higher you sit, the more money, cheaper parts and factory data you get. A make with fewer teams is easier to climb.`;
              })()}
            </p>
          )}
        </>
      )}

      <NumberColorPicker carNumber={carNumber} colors={numberColors} onChange={setNumberColors} />

      <ErrorBox error={error} />
      <div className="cta-row">
        <button className="cta" onClick={handleSubmit} disabled={!canSubmit}>
          {submitting ? 'CREATING...' : (mode === 'recreate' ? 'START NEW TEAM' : 'CREATE TEAM')}
        </button>
        {onCancel && <button className="cta secondary" onClick={onCancel} disabled={submitting}>CANCEL</button>}
      </div>
      </>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Popups
// ---------------------------------------------------------------------------

function Modal({ title, onClose, children, narrow }) {
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card people-modal" style={narrow ? { maxWidth: '26rem' } : undefined}>
        <button className="modal-close" onClick={onClose} aria-label="Close">✕</button>
        <div className="box-title people-modal-title">{title}</div>
        {children}
      </div>
    </div>
  );
}

/** Offer a contract: salary + seasons; he accepts, counters or turns it down. */
function NegotiationModal({ driver, carNumber, askSalary, askYears, extending, note, onClose, onSigned, nextSeason, submit, maxYears = 5, stakeDemand = 0 }) {
  const [salary, setSalary] = useState(askSalary || 0);
  const [years, setYears] = useState(askYears || 2);
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState(null);
  const [error, setError] = useState(null);

  // Contracts other than his preferred length cost 5% more per season of difference.
  const askFor = (y) => Math.round((askSalary * (1 + 0.05 * Math.abs(y - askYears))) / 10000) * 10000;

  const offer = async (amount, stake = false) => {
    setBusy(true);
    setError(null);
    try {
      const res = await (submit || api.negotiateDriver)(driver, carNumber, amount, years, stake);
      setReply(res);
      if (res.result === 'accepted') await onSigned();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const done = reply && (reply.result === 'accepted' || reply.result === 'closed' || reply.result === 'refused'
    || (reply.result === 'rejected' && /until next week/.test(reply.message)));

  return (
    <Modal title={extending ? `RE-SIGN ${driver.toUpperCase()}` : `SIGN ${driver.toUpperCase()}`} onClose={onClose} narrow>
      <p className="muted" style={{ marginTop: 0 }}>
        For the #{carNumber}{nextSeason ? ' next season' : ''}. {extending ? 'He' : 'His agent'} is asking about <b className="gold">{money(askFor(years))}</b> a
        season for {seasons(years)}{years !== askYears && ` (he'd rather have ${seasons(askYears)})`}.
      </p>
      {note && <p className="muted">{note}</p>}
      {stakeDemand > 0 && (
        <p className="market-note warn-text">
          Wants a {stakeDemand}% ownership stake in the team. A part owner can't be released and drives this car until retirement.
        </p>
      )}
      <div className="people-form">
        <label>
          <span className="label">SALARY / SEASON</span>
          <input
            type="number"
            inputMode="numeric"
            step={10000}
            min={0}
            value={salary}
            onChange={(e) => setSalary(Number(e.target.value) || 0)}
            disabled={busy || done}
          />
        </label>
        <label>
          <span className="label">SEASONS</span>
          <select value={years} onChange={(e) => setYears(Number(e.target.value))} disabled={busy || done}>
            {[1, 2, 3, 4, 5].filter((y) => y <= maxYears).map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
      </div>
      <div className="quick-offers">
        {[0.85, 0.9, 0.95, 1].map((f) => (
          <button key={f} className="chip" disabled={busy || done} onClick={() => setSalary(Math.round((askFor(years) * f) / 10000) * 10000)}>
            {f === 1 ? 'Ask' : `${Math.round(f * 100)}%`}
          </button>
        ))}
      </div>
      {reply && (
        <p className={`negotiation-reply ${reply.result}`}>{reply.message}</p>
      )}
      <ErrorBox error={error} />
      <div className="cta-row">
        {done ? (
          <button className="cta" onClick={onClose}>{reply.result === 'accepted' ? 'DONE' : 'CLOSE'}</button>
        ) : (
          <>
            {reply && reply.result === 'stake_demand' && (
              <button className="cta" onClick={() => offer(salary, true)} disabled={busy}>
                GIVE {reply.stake}% STAKE
              </button>
            )}
            {reply && reply.result === 'counter' && (
              <button className="cta" onClick={() => { setSalary(reply.counter); offer(reply.counter); }} disabled={busy}>
                ACCEPT {moneyShort(reply.counter)}
              </button>
            )}
            <button className={`cta${reply && (reply.result === 'counter' || reply.result === 'stake_demand') ? ' secondary' : ''}`} onClick={() => offer(salary)} disabled={busy || salary <= 0}>
              {busy ? 'TALKING...' : 'MAKE OFFER'}
            </button>
            <button className="cta secondary" onClick={onClose} disabled={busy}>CANCEL</button>
          </>
        )}
      </div>
    </Modal>
  );
}

/** One line of a lower-series season: "Truck '27: 2 W · 6 T5 · avg 11.4 · 9th". */
function seasonText(line, year) {
  if (!line) return null;
  const short = line.label.replace(' Series', '');
  const bits = [`${line.starts} st`];
  if (line.wins) bits.push(`${line.wins} W`);
  if (line.top5) bits.push(`${line.top5} T5`);
  if (line.avg_finish) bits.push(`avg ${line.avg_finish}`);
  if (line.position) bits.push(ordinalShort(line.position));
  return `${short} '${String(year).slice(-2)}: ${bits.join(' · ')}`;
}
function ordinalShort(n) {
  const s = ['th', 'st', 'nd', 'rd'];
  const v = n % 100;
  return `${n}${s[(v - 20) % 10] || s[v] || s[0]}`;
}

/** The scouting report for a prospect, as two compact lines. */
export function ScoutingLines({ scouting, year }) {
  if (!scouting) return null;
  const sc = scouting;
  const season = seasonText(sc.this_season, year) || seasonText(sc.last_season, year - 1);
  const trend = sc.trend === null || sc.trend === undefined ? null : sc.trend > 0 ? `+${sc.trend} last offseason` : sc.trend < 0 ? `${sc.trend} last offseason` : 'no change last offseason';
  return (
    <>
      <div className="market-sub scout-line">
        {[sc.series, sc.development_team ? `with ${sc.development_team}` : 'unaffiliated'].filter(Boolean).join(' · ')}
        {season && <> · {season}</>}
      </div>
      {sc.potential_low !== null && sc.potential_low !== undefined && (
        <div className="market-sub scout-line">
          <span className="potential">Potential {sc.potential_low === sc.potential_high ? sc.potential_low : `${sc.potential_low}–${sc.potential_high}`}</span>
          {sc.at_ceiling && <span className="muted"> · scouts think he's peaked</span>}
          {trend && <span className="muted"> · {trend}</span>}
        </div>
      )}
    </>
  );
}

/** mode "cup": sign a driver for carNumber (negotiated). mode "dev": sign a
 * prospect to the development program at his terms. */
function DriverMarketModal({ carNumber, mode = 'cup', year, onClose, onSigned, openDriver }) {
  const [market, setMarket] = useState(null);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState(mode === 'dev' ? 'prospects' : 'interested');
  const [talking, setTalking] = useState(null);
  const [devPick, setDevPick] = useState(null);
  const signedRef = React.useRef(false);

  const load = () => api.driverMarket().then(setMarket).catch(setError);
  useEffect(() => { load(); }, []);

  if (talking) {
    return (
      <NegotiationModal
        driver={talking.name}
        carNumber={carNumber}
        stakeDemand={talking.stake_demand || 0}
        askSalary={talking.counter || talking.asking_salary}
        askYears={talking.asking_years}
        note={talking.note}
        onClose={() => { setTalking(null); if (signedRef.current) onClose(); else load(); }}
        onSigned={async () => { signedRef.current = true; await onSigned(); }}
      />
    );
  }
  if (devPick) {
    return (
      <ConfirmModal
        message={`Sign ${devPick.name} to your development program: ${money(devPick.dev_salary)} a season for ${seasons(devPick.dev_years)}? He'll run your development car in the lower series, and the AI can't sign him while he's yours.`}
        confirmLabel="SIGN"
        danger={false}
        onConfirm={async () => { await api.signDevProspect(devPick.name); await onSigned(); signedRef.current = true; }}
        onClose={() => { setDevPick(null); if (signedRef.current) onClose(); }}
      />
    );
  }

  const isDev = mode === 'dev';
  const pool = market ? market.drivers.filter((d) => (isDev ? d.type === 'prospect' && !d.in_program : true)) : [];
  const rows = isDev
    ? pool.filter((d) => (filter === 'interested' ? d.dev_salary : true))
    : pool.filter((d) => (filter === 'all' ? true : filter === 'prospects' ? d.type === 'prospect' : d.interested));
  const full = market && market.dev_count >= market.dev_max;
  const tabs = isDev ? [['prospects', 'ALL PROSPECTS'], ['interested', 'INTERESTED']] : [['interested', 'INTERESTED'], ['prospects', 'PROSPECTS'], ['all', 'ALL']];

  return (
    <Modal title={isDev ? 'SIGN A PROSPECT — DEVELOPMENT' : `SIGN A DRIVER — #${carNumber}`} onClose={onClose}>
      <p className="muted" style={{ marginTop: 0 }}>
        {isDev
          ? `Development deals are cheap and run 2–3 seasons. Your scouts' potential range narrows as a prospect gets older${market ? ` (program ${market.dev_count}/${market.dev_max}, team appeal ${market.appeal})` : ''}.`
          : `Free agents and prospects. Stars only talk to teams that can win${market ? ` (your team appeal: ${market.appeal})` : ''}. Tap a driver to make an offer.`}
      </p>
      <div className="seg-toggle">
        {tabs.map(([k, label]) => (
          <button key={k} className={filter === k ? 'active' : ''} onClick={() => setFilter(k)}>{label}</button>
        ))}
      </div>
      <ErrorBox error={error} />
      {!market ? <Loading /> : (
        <div className="market-list">
          {rows.length === 0 && <p className="muted">Nobody here right now.</p>}
          {rows.map((d) => {
            const blocked = isDev ? (!d.dev_salary || full) : (!d.interested || d.closed_this_week);
            const note = isDev ? (d.dev_salary ? null : d.dev_note) : (!d.interested ? d.note : null);
            return (
              <div key={d.name} className={`market-row${blocked ? ' blocked' : ''}`}>
                <div className="market-main">
                  <div className="market-name">
                    <DriverNameLink name={d.name} onOpen={openDriver} />
                    {d.type === 'prospect' && !isDev && <span className="tag small">{d.in_program ? 'YOUR PROGRAM' : 'PROSPECT'}</span>}
                    {d.injured && <span className="tag small dnf">HURT</span>}
                  </div>
                  <div className="market-sub">
                    Age {d.age} · <StarRating value={d.skill} size="sm" /> {d.skill}
                  </div>
                  {d.scouting && <ScoutingLines scouting={d.scouting} year={year} />}
                  {note && <div className="market-note">{note}</div>}
                  {!isDev && d.closed_this_week && <div className="market-note">Not taking calls until next week.</div>}
                </div>
                <div className="market-side">
                  {isDev ? (
                    <>
                      {d.dev_salary && <div className="market-ask">{moneyShort(d.dev_salary)}<span className="muted"> × {d.dev_years}</span></div>}
                      <button className="cta secondary small" disabled={blocked} onClick={() => setDevPick(d)}>SIGN</button>
                    </>
                  ) : (
                    <>
                      {d.interested && (
                        <div className="market-ask">
                          {moneyShort(d.counter || d.asking_salary)}<span className="muted"> × {d.asking_years}</span>
                          {d.counter && <div className="market-note">his counter</div>}
                          {d.stake_demand > 0 && <div className="market-note">+ {d.stake_demand}% stake</div>}
                        </div>
                      )}
                      <button className="cta secondary small" disabled={blocked} onClick={() => setTalking(d)}>OFFER</button>
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Modal>
  );
}

function PromoteModal({ car, person, onClose, onSigned }) {
  const [row, setRow] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    api.driverMarket()
      .then((m) => setRow(m.drivers.find((d) => d.name === person.name) || null))
      .catch(setError);
  }, []);
  if (error) return <Modal title="PROMOTE" onClose={onClose} narrow><ErrorBox error={error} /></Modal>;
  if (!row) return <Modal title="PROMOTE" onClose={onClose} narrow><Loading /></Modal>;
  return (
    <NegotiationModal
      driver={person.name}
      carNumber={car.number}
      stakeDemand={row.stake_demand || 0}
      askSalary={row.counter || row.asking_salary}
      askYears={row.asking_years}
      note={row.note}
      onClose={onClose}
      onSigned={onSigned}
    />
  );
}

function DevelopmentBox({ status, onRefresh, openDriver, onAction }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const rows = status.development || [];
  const emptyCar = status.cars.find((c) => !c.driver);
  const renew = async (name) => {
    setBusy(name);
    setError(null);
    try {
      await api.signDevProspect(name);
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title" style={{ marginBottom: 0 }}>DEVELOPMENT PROGRAM</div>
        <span className="muted">{rows.length}/{status.dev_max}</span>
      </div>
      <p className="muted small-text">
        Prospects on development deals run your development car in the lower series, get extra coaching each offseason,
        and can't be signed by anyone else. Promote one to a Cup car at 10% off his price.
      </p>
      <ErrorBox error={error} />
      {rows.map((r) => (
        <div key={r.name} className="market-row dev-row">
          <div className="market-main">
            <div className="market-name">
              <DriverNameLink name={r.name} onOpen={openDriver} />
              {r.expiring && <span className="tag small warn">EXPIRING</span>}
            </div>
            <div className="market-sub">Age {r.age} · <StarRating value={r.skill} size="sm" /> {r.skill} · {moneyShort(r.salary)} × {r.starts_next_season ? `${r.years} from next season` : `${r.years} left`}</div>
            <ScoutingLines scouting={r.scouting} year={status.year} />
            <div className="person-actions">
              <button
                className="cta small"
                disabled={!emptyCar || !r.cup_eligible}
                onClick={() => onAction('promote', emptyCar, r)}
                title={!emptyCar ? 'No empty Cup car' : ''}
              >
                PROMOTE TO CUP
              </button>
              {r.expiring && (
                <button className="cta secondary small" disabled={busy !== null} onClick={() => renew(r.name)}>
                  {busy === r.name ? '...' : `RE-SIGN ${moneyShort(r.renew_salary)}`}
                </button>
              )}
              <button className="cta secondary small" onClick={() => onAction('release_dev', null, r)}>RELEASE</button>
            </div>
            {!emptyCar && <div className="market-note">Promoting needs an empty Cup car: add one, or release a driver.</div>}
            {!r.cup_eligible && <div className="market-note">Too young for Cup until 18.</div>}
          </div>
        </div>
      ))}
      {rows.length === 0 && <p className="muted" style={{ margin: 0 }}>No one in your program yet.</p>}
      <div className="cta-row">
        <button className="cta secondary" disabled={rows.length >= status.dev_max || status.in_debt} onClick={() => onAction('dev_market')}>
          SIGN A PROSPECT
        </button>
      </div>
    </div>
  );
}

function PoachMarketModal({ car, onClose, onSigned, openDriver }) {
  const [market, setMarket] = useState(null);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState('interested');
  const [talking, setTalking] = useState(null);
  const signedRef = React.useRef(false);
  const load = () => api.poachMarket(car.number).then(setMarket).catch(setError);
  useEffect(() => { load(); }, []);

  if (talking) {
    return (
      <NegotiationModal
        driver={talking.name}
        carNumber={car.number}
        stakeDemand={talking.stake_demand || 0}
        askSalary={talking.counter || talking.asking_salary}
        askYears={talking.asking_years}
        note={[talking.note, talking.fee ? `His team wants a ${money(talking.fee)} release fee, paid at Silly Season.` : 'His contract ends this season: no release fee.'].join(' ')}
        nextSeason
        submit={api.poachOffer}
        onClose={() => { setTalking(null); if (signedRef.current) onClose(); else load(); }}
        onSigned={async () => { signedRef.current = true; await onSigned(); }}
      />
    );
  }
  const rows = market ? market.drivers.filter((d) => (filter === 'expiring' ? d.contract_years <= 1 : filter === 'interested' ? d.interested : true)) : [];
  return (
    <Modal title={`NEXT SEASON — #${car.number}`} onClose={onClose}>
      <p className="muted" style={{ marginTop: 0 }}>
        Drivers on other Cup teams. A deal you agree now is binding: he finishes this season with his team and joins you
        at Silly Season. Drivers still under contract cost a release fee. Leaving a better ride costs extra.
      </p>
      <div className="seg-toggle">
        {[['interested', 'INTERESTED'], ['expiring', 'CONTRACT ENDING'], ['all', 'ALL']].map(([k, label]) => (
          <button key={k} className={filter === k ? 'active' : ''} onClick={() => setFilter(k)}>{label}</button>
        ))}
      </div>
      <ErrorBox error={error} />
      {!market ? <Loading /> : (
        <div className="market-list">
          {rows.length === 0 && <p className="muted">Nobody here right now.</p>}
          {rows.map((d) => {
            const blocked = !d.interested || d.closed_this_week;
            return (
              <div key={d.name} className={`market-row${blocked ? ' blocked' : ''}`}>
                <div className="market-main">
                  <div className="market-name">
                    <DriverNameLink name={d.name} onOpen={openDriver} />
                  </div>
                  <div className="market-sub">
                    <NumberBadge number={d.number} colors={d.number_colors} driverName={d.name} size="sm" /> {d.team}
                  </div>
                  <div className="market-sub">
                    Age {d.age} · <StarRating value={d.skill} size="sm" /> {d.skill} ·{' '}
                    {d.contract_years <= 1 ? 'contract ends this season' : `${d.contract_years - 1} more season${d.contract_years - 1 === 1 ? '' : 's'} · fee ${moneyShort(d.fee)}`}
                  </div>
                  {!d.interested && <div className="market-note">{d.note}</div>}
                  {d.closed_this_week && <div className="market-note">Not taking calls until next week.</div>}
                </div>
                <div className="market-side">
                  {d.interested && (
                    <div className="market-ask">
                      {moneyShort(d.counter || d.asking_salary)}<span className="muted"> × {d.asking_years}</span>
                      {d.counter && <div className="market-note">his counter</div>}
                      {d.stake_demand > 0 && <div className="market-note">+ {d.stake_demand}% stake</div>}
                    </div>
                  )}
                  <button className="cta secondary small" disabled={blocked} onClick={() => setTalking(d)}>OFFER</button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Modal>
  );
}

function CrewChiefMarketModal({ car, onClose, onHired }) {
  const [market, setMarket] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [filter, setFilter] = useState('interested');

  useEffect(() => { api.crewChiefMarket().then(setMarket).catch(setError); }, []);

  const hire = async (cc) => {
    setBusy(cc.id);
    setError(null);
    try {
      await api.hireCrewChief(cc.id, car.number);
      await onHired();
      onClose();
    } catch (err) {
      setError(err);
      setBusy(null);
    }
  };

  const current = car.crew_chief && !car.crew_chief.interim ? car.crew_chief : null;
  const rows = (market?.crew_chiefs || []).filter((cc) => (filter === 'teams' ? cc.team : filter === 'all' || cc.interested));

  return (
    <Modal title={`HIRE A CREW CHIEF — #${car.number}`} onClose={onClose}>
      <p className="muted" style={{ marginTop: 0 }}>
        Setup helps qualifying and race pace, strategy helps on race day, and leadership keeps the driver happy
        and builds chemistry faster. Hired at his asking terms. One who works for another team costs a release fee, too.
        {current && ` ${current.name} would be let go (${money(current.buyout)} buyout).`}
      </p>
      <div className="seg-toggle">
        {[['interested', 'INTERESTED'], ['teams', 'OTHER TEAMS'], ['all', 'ALL']].map(([k, label]) => (
          <button key={k} className={filter === k ? 'active' : ''} onClick={() => setFilter(k)}>{label}</button>
        ))}
      </div>
      <ErrorBox error={error} />
      {!market ? <Loading /> : (
        <div className="market-list">
          {rows.length === 0 && <p className="muted">Nobody wants the job right now. New names come up during the season.</p>}
          {rows.map((cc) => (
            <div key={cc.id} className={`market-row${cc.interested ? '' : ' blocked'}`}>
              <div className="market-main">
                <div className="market-name">{cc.name} <ChiefStars value={cc.overall} /></div>
                <div className="market-sub">
                  {[cc.age && `Age ${cc.age}`, cc.experience != null && `${cc.experience} yrs exp`, cc.cup_wins > 0 && `${cc.cup_wins} Cup win${cc.cup_wins === 1 ? '' : 's'}`, cc.titles > 0 && `${cc.titles} title${cc.titles === 1 ? '' : 's'}`].filter(Boolean).join(' · ')}
                </div>
                <div className="chief-stars">
                  {[['Setup', cc.setup], ['Strategy', cc.strategy], ['Leadership', cc.leadership]].map(([l, v]) => <span key={l}>{l} <ChiefStars value={v} /></span>)}
                </div>
                {cc.team && <div className="market-sub muted">{cc.driver}'s #{cc.car} at {cc.team}</div>}
                {!cc.interested && <div className="market-note">{cc.note}</div>}
              </div>
              <div className="market-side">
                {cc.interested && <div className="market-ask">{moneyShort(cc.asking_salary)}<span className="muted"> × {cc.asking_years}</span></div>}
                {cc.interested && cc.fee > 0 && <div className="muted">+ {moneyShort(cc.fee)} fee</div>}
                <button className="cta secondary small" disabled={!cc.interested || busy !== null} onClick={() => hire(cc)}>
                  {busy === cc.id ? '...' : 'HIRE'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Modal>
  );
}

function ConfirmModal({ message, confirmLabel, onConfirm, onClose, danger = true }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const go = async () => {
    setBusy(true);
    setError(null);
    try {
      await onConfirm();
      onClose();
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  };
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget && !busy) onClose(); }}>
      <div className="modal-card" style={{ maxWidth: '22.5rem' }}>
        <p style={{ marginTop: 0 }}>{message}</p>
        <ErrorBox error={error} />
        <div className="cta-row">
          <button className={`cta${danger ? ' danger' : ''}`} onClick={go} disabled={busy}>{busy ? '...' : confirmLabel}</button>
          <button className="cta secondary" onClick={onClose} disabled={busy}>CANCEL</button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// The team
// ---------------------------------------------------------------------------

function RatingBar({ label, value }) {
  const pct = Math.max(0, Math.min(100, value || 0));
  return (
    <div className="rating-bar">
      <span className="rb-label">{label}</span>
      <span className="rb-track"><span className="rb-fill" style={{ width: `${pct}%` }} /></span>
      <span className="rb-value">{Math.round(value)}</span>
    </div>
  );
}

// What a sponsor pays and expects, on one or two lines.
function SponsorTerms({ d }) {
  return (
    <>
      <div className="person-line">
        {money(d.salary)} / season{d.win_bonus ? ` + ${moneyShort(d.win_bonus)} per win` : ''}
      </div>
      <div className="person-line muted">
        {d.goal ? `Expects an average finish of ${d.goal} or better` : 'Cares most about the driver\'s popularity'}
      </div>
    </>
  );
}

function SponsorBlock({ car, onAction }) {
  const { deal, offers = [], renewal_offer: renewal } = car.sponsor || {};
  if (deal) {
    return (
      <div className="person-block">
        <div className="person-role">SPONSOR</div>
        <div className="person-name">{deal.name} <span className="muted">· {deal.industry}</span></div>
        <SponsorTerms d={deal} />
        <div className="person-line">
          {seasons(deal.years)} left{deal.average_finish ? ` · averaging ${deal.average_finish} this season` : ''}
          {deal.years <= 1 && !deal.renewal && <span className="tag small warn">EXPIRING</span>}
        </div>
        <RatingBar label={deal.mood.toUpperCase()} value={deal.happiness} />
        {deal.renewal && <div className="person-line">Renewed: {money(deal.renewal.salary)} × {deal.renewal.years} from next season.</div>}
        {renewal && renewal.refused && <div className="market-note warn-text">Not interested in renewing. It leaves after this season unless things pick up.</div>}
        {renewal && !renewal.refused && (
          <div className="person-actions">
            <button className="cta small" onClick={() => onAction('renew_sponsor', car)}>
              RENEW — {moneyShort(renewal.salary)} × {renewal.years}
            </button>
          </div>
        )}
      </div>
    );
  }
  return (
    <div className="person-block">
      <div className="person-role">SPONSOR</div>
      {offers.length ? (
        <>
          <p className="muted person-empty">{offers.length} companies want to be on this car.</p>
          <div className="person-actions">
            <button className="cta small" onClick={() => onAction('sponsor', car)}>SEE SPONSOR OFFERS</button>
          </div>
        </>
      ) : (
        <p className="muted person-empty">{car.driver ? 'No sponsor. New offers come in next season.' : 'Sponsors want to know who\'s driving first.'}</p>
      )}
    </div>
  );
}

function SponsorModal({ car, onClose, onDone }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const sign = async (o) => {
    setBusy(o.name);
    setError(null);
    try {
      await api.signSponsor(car.number, o.name);
      await onDone();
      onClose();
    } catch (err) {
      setError(err);
      setBusy(null);
    }
  };
  return (
    <Modal title={`SPONSOR THE #${car.number}`} onClose={onClose} narrow>
      <p className="muted" style={{ marginTop: 0 }}>
        A popular driver, a good team and results bring bigger offers. Keep a sponsor happy and it will want to renew. New offers come in every six races.
      </p>
      <ErrorBox error={error} />
      <div className="market-list">
        {car.sponsor.offers.map((o) => (
          <div key={o.name} className="market-row">
            <div className="market-main">
              <div className="market-name">{o.name} <span className="tag small">{o.kind_label.toUpperCase()}</span></div>
              <div className="market-sub muted">{o.industry}</div>
              <SponsorTerms d={o} />
            </div>
            <div className="market-side">
              <div className="market-ask">{seasons(o.years)}</div>
              <button className="cta secondary small" disabled={busy !== null} onClick={() => sign(o)}>{busy === o.name ? '...' : 'SIGN'}</button>
            </div>
          </div>
        ))}
      </div>
    </Modal>
  );
}

function CarCard({ car, status, onAction, openDriver }) {
  const d = car.driver_info;
  const cc = car.crew_chief && !car.crew_chief.interim ? car.crew_chief : null;
  const pit = car.pit_crew;
  return (
    <div className="box car-card">
      <div className="car-card-head">
        <NumberBadge number={car.number} colors={car.number_colors} driverName={car.driver} size="md" />
        <div className="car-card-tags">
          <span className="tag small">{car.is_chartered ? 'CHARTERED' : 'OPEN'}</span>
          <span className="muted">Car rating {car.effective_rating ?? '—'}</span>
        </div>
      </div>

      <div className="person-block">
        <div className="person-role">DRIVER</div>
        {car.driver && d ? (
          <>
            <div className="person-name">
              <DriverNameLink name={car.driver} onOpen={openDriver} />
              <span className="muted"> · {d.age}</span>
            </div>
            <div className="person-line"><StarRating value={d.skill} size="sm" /> <span className="muted">{d.skill} overall</span></div>
            <div className="person-line">
              {money(d.salary)} / season · {d.starts_next_season ? `${seasons(d.years)} from next season` : `${seasons(d.years)} left`}
              {d.final_season ? <span className="tag small">FINAL SEASON</span> : d.expiring && <span className="tag small warn">EXPIRING</span>}
            </div>
            <div className="person-line">Morale <b className={`morale ${moraleClass(d.morale)}`}>{d.morale_label}</b> <span className="muted">({d.morale})</span></div>
            {d.final_season ? <div className="market-note">Retiring after this season.</div>
              : d.expiring && <div className="market-note warn-text">Leaves after this season unless you re-sign him.</div>}
            {d.owner_stake ? (
              <div className="person-line">
                <span className="tag small">{d.owner_stake}% OWNER</span>
                <span className="muted"> Drives the #{car.number} until retirement; the contract rolls over each season.</span>
              </div>
            ) : (
              <div className="person-actions">
                {!d.final_season && <button className="cta secondary small" onClick={() => onAction('extend', car)}>RE-SIGN</button>}
                <button className="cta secondary small" onClick={() => onAction('release', car)}>RELEASE</button>
              </div>
            )}
          </>
        ) : (
          <>
            <p className="muted person-empty">No driver. This car sits out races until you sign one.</p>
            <div className="person-actions">
              <button className="cta small" onClick={() => onAction('sign', car)}>SIGN A DRIVER</button>
            </div>
          </>
        )}
        {car.next_season_deal ? (
          <div className="next-season">
            <div className="person-role">NEXT SEASON</div>
            <div className="person-line">
              <b><DriverNameLink name={car.next_season_deal.name} onOpen={openDriver} /></b> joins from {car.next_season_deal.from_team}: {money(car.next_season_deal.salary)} × {car.next_season_deal.years}
              {car.next_season_deal.fee ? ` + ${moneyShort(car.next_season_deal.fee)} release fee` : ''}
            </div>
            <div className="person-actions">
              <button className="cta secondary small" onClick={() => onAction('cancel_poach', car)}>BACK OUT</button>
            </div>
          </div>
        ) : car.free_next_season && (
          <div className="person-actions">
            <button className="cta secondary small" onClick={() => onAction('poach', car)}>SIGN FROM ANOTHER TEAM FOR NEXT SEASON</button>
          </div>
        )}
      </div>

      <div className="person-block">
        <div className="person-role">CREW CHIEF</div>
        {cc ? (
          <>
            <div className="person-name"><CrewChiefLink chief={cc} onOpenDriver={openDriver} /> <ChiefStars value={cc.overall} />{cc.age ? <span className="muted"> · {cc.age}</span> : null}</div>
            <div className="chief-stars rows">
              {[['Setup', cc.setup], ['Strategy', cc.strategy], ['Leadership', cc.leadership]].map(([l, v]) => <span key={l}>{l} <ChiefStars value={v} /></span>)}
              {car.driver && cc.chemistry !== undefined && <span>Chemistry <StarRating value={cc.chemistry} /></span>}
            </div>
            <div className="person-line">
              {money(cc.salary)} / season · {cc.starts_next_season ? `${seasons(cc.years)} from next season` : `${seasons(cc.years)} left`}
              {cc.expiring && <span className="tag small warn">EXPIRING</span>}
            </div>
            {cc.expiring && <div className="market-note warn-text">Leaves after this season unless you re-sign him.</div>}
            <div className="person-actions">
              <button className="cta secondary small" onClick={() => onAction('resign_cc', car)}>RE-SIGN</button>
              <button className="cta secondary small" onClick={() => onAction('hire_cc', car)}>REPLACE</button>
              <button className="cta secondary small" onClick={() => onAction('fire_cc', car)}>LET GO</button>
            </div>
          </>
        ) : (
          <>
            <p className="muted person-empty">An interim crew chief (50s across the board) is filling in.</p>
            <div className="person-actions">
              <button className="cta small" onClick={() => onAction('hire_cc', car)}>HIRE A CREW CHIEF</button>
            </div>
          </>
        )}
      </div>

      <SponsorBlock car={car} onAction={onAction} />

      <div className="person-block">
        <div className="person-role">PIT CREW</div>
        <RatingBar label="RATING" value={pit.rating} />
        <div className="person-line">{money(pit.upkeep)} / season to keep</div>
        <div className="person-actions">
          {pit.upgrade_cost ? (
            <button className="cta secondary small" onClick={() => onAction('pit', car)} disabled={status.in_debt || status.budget < pit.upgrade_cost}>
              TRAIN +5 — {moneyShort(pit.upgrade_cost)}
            </button>
          ) : <span className="muted">As good as it gets.</span>}
        </div>
        {pit.upgrade_cost && <div className="person-line muted small-text">Upkeep after: {money(pit.next_upkeep)} / season</div>}
      </div>
    </div>
  );
}

function DecisionsBox({ status, onRefresh, onAction, openDriver }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const decide = async (name, decision) => {
    setBusy(name);
    setError(null);
    try {
      await api.offerDecision(name, decision);
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };
  const pv = status.preview || {};
  const leaving = pv.leaving || [];
  const arriving = pv.arriving || [];
  const ccLeaving = pv.cc_leaving || [];
  const devEnding = pv.dev_ending || [];
  if (!status.offers.length && !status.expiring.length && !leaving.length && !arriving.length && !ccLeaving.length && !devEnding.length) return null;
  return (
    <div className="box decisions-box">
      <div className="box-title">{status.season_over ? 'OFFSEASON DECISIONS' : 'CONTRACTS ENDING THIS SEASON'}</div>
      <p className="muted" style={{ marginTop: 0 }}>
        {status.season_over
          ? 'This is what happens to your team when Silly Season runs. Settle anything you want to change first.'
          : 'These people leave when Silly Season runs unless you re-sign them. You can do it any time this season.'}
      </p>
      <ErrorBox error={error} />
      {status.offers.map((o) => (
        <div key={o.driver} className="decision-row">
          <div>
            <b><DriverNameLink name={o.driver} onOpen={openDriver} /></b> has an offer from <b>{o.team}</b>: {money(o.salary)} for {seasons(o.years)}.
            {o.unhappy && ' He is unhappy and wants out.'}
            <div className="muted">
              Match it to keep him at {money(o.match_salary)} a season.
              {o.expiring ? ' His contract is up, so if you don\'t match, he goes.' : ' He\'s under contract: if you do nothing he stays, unhappier.'}
            </div>
          </div>
          <div className="person-actions">
            <button className={`cta small${o.decision === 'match' ? '' : ' secondary'}`} disabled={busy !== null} onClick={() => decide(o.driver, 'match')}>
              {o.decision === 'match' ? 'MATCHING ✓' : 'MATCH'}
            </button>
            <button className={`cta small${o.decision === 'decline' ? ' danger' : ' secondary'}`} disabled={busy !== null} onClick={() => decide(o.driver, 'decline')}>
              {o.decision === 'decline' ? 'LETTING GO ✓' : 'LET GO'}
            </button>
          </div>
        </div>
      ))}
      {status.expiring.map((name) => {
        const car = status.cars.find((c) => c.driver === name);
        return (
          <div key={name} className="decision-row">
            <div>
              <b><DriverNameLink name={name} onOpen={openDriver} /></b>'s contract ends {status.season_over ? 'now' : 'after this season'}. Re-sign him or he leaves at Silly Season.
              {car && car.driver_info && <div className="muted">He's asking about {money(car.driver_info.extension_salary)} for {seasons(car.driver_info.extension_years)}.</div>}
            </div>
            <div className="person-actions">
              {car && <button className="cta small" onClick={() => onAction('extend', car)}>RE-SIGN</button>}
            </div>
          </div>
        );
      })}
      {ccLeaving.map((c) => (
        <div key={c.name} className="decision-row">
          <div>
            Crew chief <b>{c.name}</b> (#{c.car})'s contract ends {status.season_over ? 'now' : 'after this season'}. Re-sign him or he goes back on the market.
            {(() => { const car = status.cars.find((x) => String(x.number) === String(c.car)); const cc = car && car.crew_chief; return cc && cc.resign_salary ? <div className="muted">He's asking about {money(cc.resign_salary)} for {seasons(cc.resign_years)}.</div> : null; })()}
          </div>
          <div className="person-actions">
            {(() => { const car = status.cars.find((x) => String(x.number) === String(c.car)); return car ? <button className="cta small" onClick={() => onAction('resign_cc', car)}>RE-SIGN</button> : null; })()}
          </div>
        </div>
      ))}
      {devEnding.map((n) => (
        <div key={n} className="decision-row">
          <div><b><DriverNameLink name={n} onOpen={openDriver} /></b>'s development deal ends. Re-sign him in the Development Program box.</div>
        </div>
      ))}
      {arriving.map((a) => (
        <div key={a.name} className="decision-row">
          <div><b><DriverNameLink name={a.name} onOpen={openDriver} /></b> joins from {a.from_team} in the #{a.car} next season{a.fee ? ` (${money(a.fee)} release fee at Silly Season)` : ''}.</div>
        </div>
      ))}
    </div>
  );
}

function ManufacturerBox({ status }) {
  const m = status.mfr;
  if (!m) return null;
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title" style={{ marginBottom: 0 }}>{m.make.toUpperCase()}</div>
        <span className="tag small">{m.label.toUpperCase()}</span>
      </div>
      <div className="stat-strip">
        <div><span className="label">SUPPORT / SEASON</span><span className="value">{moneyShort(m.support)}</span></div>
        <div><span className="label">PARTS &amp; R&amp;D</span><span className="value">−{Math.round(m.discount * 100)}%</span></div>
        <div><span className="label">RACE DAY</span><span className="value">+{m.race_bonus}</span></div>
      </div>
      {m.promise_until && <p className="muted small-text">Promised {m.label.toLowerCase()} status through {m.promise_until} by your deal.</p>}
      <div className="section-heading">{m.make.toUpperCase()} HIERARCHY</div>
      <ol className="hierarchy">
        {m.hierarchy.map((h) => (
          <li key={h.team} className={h.is_you ? 'you' : ''}>
            <span>{h.team}{h.is_you ? ' (you)' : ''}</span>
            <span className="muted">{h.label}</span>
          </li>
        ))}
      </ol>
      <p className="muted small-text">
        Teams are ranked by car rating, charters, wins and owner points, and the ranking is redone each offseason.
        The top team is the factory team; the next two are key partners; the rest are customers.
        {' '}{m.tiers.map((t) => `${t.label}: ${moneyShort(t.support)}, ${Math.round(t.discount * 100)}% off, +${t.race_bonus} on race day`).join(' · ')}.
      </p>
    </div>
  );
}

function ManufacturerOffersBox({ status, onRefresh }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const offers = status.mfr_offers || [];
  if (!status.season_over || !offers.length) return null;
  const decide = async (make) => {
    setBusy(true);
    setError(null);
    try {
      await api.manufacturerDecision(make);
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="box decisions-box">
      <div className="box-title">MANUFACTURER OFFERS</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Other makes want you. Accept one and you switch at Silly Season. A new make's engine takes time to learn
        (about −3 engine).
      </p>
      <ErrorBox error={error} />
      {offers.map((o) => {
        const chosen = status.mfr_decision === o.make;
        return (
          <div key={o.make} className="decision-row">
            <div>
              <b>{o.make}</b>: {o.tier_label.toLowerCase()} status promised for {o.years} seasons
              <div className="muted">
                {[o.cash ? `${money(o.cash)} investment` : null,
                  o.facility ? `a free ${o.facility.label.toLowerCase()} level` : null,
                  o.parts ? `+${o.parts.gain} ${o.parts.label.toLowerCase()} package` : null].filter(Boolean).join(' · ')}
              </div>
            </div>
            <div className="person-actions">
              <button className={`cta small${chosen ? '' : ' secondary'}`} disabled={busy} onClick={() => decide(chosen ? null : o.make)}>
                {chosen ? 'ACCEPTED ✓' : 'ACCEPT'}
              </button>
            </div>
          </div>
        );
      })}
      <p className="muted small-text" style={{ marginBottom: 0 }}>
        {status.mfr_decision ? `You switch to ${status.mfr_decision} at Silly Season. Tap it again to stay with ${status.mfr.make}.` : `Do nothing to stay with ${status.mfr.make}.`}
      </p>
    </div>
  );
}

function MoneyBox({ status }) {
  const [showLast, setShowLast] = useState(false);
  const ledger = showLast && status.last_ledger ? status.last_ledger : status.ledger;
  const c = status.costs;
  return (
    <div className="box">
      <div className="box-title">MONEY</div>
      <div className="stat-strip">
        <div><span className="label">PAYROLL / SEASON</span><span className="value">{moneyShort(c.total)}</span></div>
        <div><span className="label">PER RACE WEEK</span><span className="value">{moneyShort(c.per_week)}</span></div>
      </div>
      <div className="money-breakdown muted">
        Drivers {moneyShort(c.drivers)} · Crew chiefs {moneyShort(c.crew_chiefs)} · Pit crews {moneyShort(c.pit_crews)}{c.development ? ` · Development ${moneyShort(c.development)}` : ''}
      </div>
      <div className="box-title-row" style={{ marginTop: '0.875rem' }}>
        <div className="section-heading" style={{ margin: 0 }}>{ledger.year} BOOKS</div>
        {status.last_ledger && (
          <button className="small-toggle" onClick={() => setShowLast(!showLast)}>{showLast ? 'THIS SEASON' : 'LAST SEASON'}</button>
        )}
      </div>
      {ledger.rows.length === 0 ? <p className="muted">Nothing booked yet.</p> : (
        <table className="ledger-table">
          <tbody>
            {ledger.rows.map((r) => (
              <tr key={r.key}>
                <td>{r.label}</td>
                <td className={r.amount < 0 ? 'neg' : 'pos'}>{money(r.amount)}</td>
              </tr>
            ))}
            <tr className="ledger-total">
              <td>Net</td>
              <td className={ledger.net < 0 ? 'neg' : 'pos'}>{money(ledger.net)}</td>
            </tr>
          </tbody>
        </table>
      )}
      <p className="muted small-text">Salaries and pit crew upkeep are paid each Cup race week. Prize money is paid for every car; the points fund at season's end.</p>
    </div>
  );
}

function NewsBox({ news, openDriver }) {
  const { data: countries } = useApiData(() => api.driverCountries(), []);
  const names = React.useMemo(() => Object.keys(countries || {}), [countries]);
  if (!news || !news.length) return null;
  return (
    <div className="box">
      <div className="box-title">TEAM NEWS</div>
      <ul className="team-news">
        {news.map((n, i) => (
          <li key={i}><span className="muted">{n.year}{n.race ? ` · Wk ${n.race}` : ''}</span> <HighlightedText text={n.text} knownNames={names} onOpenDriver={openDriver} /></li>
        ))}
      </ul>
    </div>
  );
}

function TeamStatusView({ status, onRecreateClick, onRefresh }) {
  const { openDriver, Modals } = useNameCardModals();
  const [popup, setPopup] = useState(null); // {kind, car}
  const [error, setError] = useState(null);

  const [loanBusy, setLoanBusy] = useState(false);
  const handleLoan = async (what) => {
    setLoanBusy(true);
    setError(null);
    try {
      await (what === 'take' ? api.takeLoan() : api.repayLoan());
      await onRefresh();
    } catch (err) {
      setError(err);
    } finally {
      setLoanBusy(false);
    }
  };

  const onAction = async (kind, car, person) => {
    if (kind === 'pit' || kind === 'renew_sponsor') {
      setError(null);
      try {
        await (kind === 'pit' ? api.upgradePitCrew(car.number) : api.renewSponsor(car.number));
        await onRefresh();
      } catch (err) {
        setError(err);
      }
      return;
    }
    setPopup({ kind, car, person });
  };
  const close = () => setPopup(null);

  const emptyCars = status.cars.filter((c) => !c.driver).length;

  return (
    <div className="my-team">
      <div className="box">
        <div className="box-title">{status.team_name.toUpperCase()}</div>
        <div className="stat-strip">
          <div><span className="label">BUDGET</span><span className="value" style={status.in_debt ? { color: 'var(--red)' } : undefined}>{moneyShort(status.budget)}</span></div>
          <div><span className="label">CAR RATING</span><span className="value"><StarRating value={status.car_rating} /></span></div>
          <div><span className="label">APPEAL</span><span className="value">{status.appeal}</span></div>
          <div><span className="label">CARS</span><span className="value">{status.cars.length}</span></div>
        </div>
        {status.in_debt && (
          <>
            <p style={{ color: 'var(--red)', marginBottom: 0 }}>
              Your team is in debt, so you can't sign anyone or buy anything. The bank will lend you {moneyShort(status.loan_offer)} to
              clear it and keep racing. If you're still in debt when the season ends, it does so anyway.
            </p>
            <div className="cta-row">
              <button className="cta" onClick={() => handleLoan('take')} disabled={loanBusy}>TAKE THE LOAN</button>
            </div>
          </>
        )}
        {status.loan > 0 && (
          <>
            <p className="gold" style={{ marginBottom: 0 }}>
              Bank loan: {money(status.loan)}. {status.loan_repay_share}% of what you earn pays it back, and it grows 8% a season. You can't
              add a car, buy a charter or build facilities until it's paid off.
            </p>
            <div className="cta-row">
              <button className="cta secondary" onClick={() => handleLoan('repay')} disabled={loanBusy || status.budget <= 0}>
                {status.budget >= status.loan ? 'PAY IT OFF' : `PAY BACK ${moneyShort(Math.max(0, status.budget))}`}
              </button>
            </div>
          </>
        )}
        {emptyCars > 0 && (
          <p className="gold" style={{ marginBottom: 0 }}>
            {emptyCars === 1 ? 'One of your cars has' : `${emptyCars} of your cars have`} no driver and will sit out races.
          </p>
        )}
        <p className="muted small-text" style={{ marginBottom: 0 }}>
          {status.race_rating && Math.round(status.race_rating) < Math.round(status.car_rating) ? `Your car is rated ${Math.round(status.car_rating)}, but races at ${Math.round(status.race_rating)} because it has no charter. ` : ''}
          Appeal (0–100) is what drivers and crew chiefs see: car rating, a charter, results and the people you have.
          The best only talk to teams that can win.
        </p>
        <div className="cta-row">
          <Link to="/upgrade-shop" className="cta" style={{ textDecoration: 'none' }}>UPGRADE SHOP</Link>
          <Link to="/race-weekend" className="cta secondary" style={{ textDecoration: 'none' }}>RACE WEEKEND</Link>
        </div>
      </div>

      <DecisionsBox status={status} onRefresh={onRefresh} onAction={onAction} openDriver={openDriver} />
      <ManufacturerOffersBox status={status} onRefresh={onRefresh} />

      <ErrorBox error={error} />
      <div className="car-grid">
        {status.cars.map((car) => (
          <CarCard key={car.number} car={car} status={status} onAction={onAction} openDriver={openDriver} />
        ))}
      </div>

      <div className="box">
        {status.can_expand ? (
          <>
            <p className="muted" style={{ marginTop: 0 }}>
              A new car comes with a pit crew; it needs a driver and a crew chief.
            </p>
            <button className="cta" onClick={() => setPopup({ kind: 'add_car' })} disabled={status.in_debt || status.loan > 0 || status.budget < status.next_expansion_cost}>
              ADD A CAR — {moneyShort(status.next_expansion_cost)}
            </button>
          </>
        ) : (
          <p className="muted" style={{ margin: 0 }}>You've reached the maximum of {status.max_cars ?? 4} cars.</p>
        )}
      </div>

      <ManufacturerBox status={status} />

      <DevelopmentBox status={status} onRefresh={onRefresh} openDriver={openDriver} onAction={onAction} />

      <MoneyBox status={status} />
      <NewsBox news={status.news} openDriver={openDriver} />

      <div className="box">
        <div className="box-title">CHANGE TEAMS</div>
        {(status.past_teams || []).length > 0 && (
          <div className="past-teams">
            {status.past_teams.map((t, i) => <div key={i} className="driver-profile-row"><strong>{t.from === t.to ? t.from : `${t.from}\u2013${t.to}`}</strong>: {t.team} {t.sold ? <span className="muted">(sold for {moneyShort(t.sold)})</span> : null}</div>)}
            <div className="driver-profile-row"><strong>{`${status.since}\u2013now`}</strong>: {status.team_name}</div>
          </div>
        )}
        <p className="muted">Take over another team, or start over with a new one.</p>
        <div className="cta-row">
          <button className="cta secondary" onClick={onRecreateClick}>CHANGE TEAMS</button>
        </div>
      </div>

      {popup && popup.kind === 'add_car' && (
        <AddCarModal cost={status.next_expansion_cost} budget={status.budget} onAdded={onRefresh} onClose={close} />
      )}
      {popup && popup.kind === 'sponsor' && (
        <SponsorModal car={popup.car} onClose={close} onDone={onRefresh} />
      )}
      {popup && popup.kind === 'sign' && (
        <DriverMarketModal carNumber={popup.car.number} year={status.year} onClose={close} onSigned={onRefresh} openDriver={openDriver} />
      )}
      {popup && popup.kind === 'poach' && (
        <PoachMarketModal car={popup.car} onClose={close} onSigned={onRefresh} openDriver={openDriver} />
      )}
      {popup && popup.kind === 'cancel_poach' && popup.car.next_season_deal && (
        <ConfirmModal
          message={`Back out of ${popup.car.next_season_deal.name}'s move? He stays with ${popup.car.next_season_deal.from_team}, and the #${popup.car.number} is open for next season again.`}
          confirmLabel="BACK OUT"
          onConfirm={async () => { await api.cancelPoach(popup.car.next_season_deal.name); await onRefresh(); }}
          onClose={close}
        />
      )}
      {popup && popup.kind === 'dev_market' && (
        <DriverMarketModal mode="dev" year={status.year} onClose={close} onSigned={onRefresh} openDriver={openDriver} />
      )}
      {popup && popup.kind === 'promote' && (
        <PromoteModal car={popup.car} person={popup.person} onClose={close} onSigned={onRefresh} />
      )}
      {popup && popup.kind === 'release_dev' && (
        <ConfirmModal
          message={`Release ${popup.person.name} from your development program?${popup.person.buyout ? ` The buyout is ${money(popup.person.buyout)}.` : ''} He becomes an unaffiliated prospect anyone can sign.`}
          confirmLabel="RELEASE"
          onConfirm={async () => { await api.releaseDevProspect(popup.person.name); await onRefresh(); }}
          onClose={close}
        />
      )}
      {popup && popup.kind === 'extend' && popup.car.driver_info && (
        <NegotiationModal
          driver={popup.car.driver}
          carNumber={popup.car.number}
          stakeDemand={popup.car.driver_info.stake_demand || 0}
          askSalary={popup.car.driver_info.extension_salary}
          askYears={popup.car.driver_info.extension_years}
          extending
          note={popup.car.driver_info.morale < 35 ? "He's unhappy, and it shows in his price." : null}
          onClose={close}
          onSigned={onRefresh}
        />
      )}
      {popup && popup.kind === 'release' && (
        <ConfirmModal
          message={`Release ${popup.car.driver}? You pay half of what's left on his contract: ${money(popup.car.driver_info.buyout)}. His teammates won't love it.`}
          confirmLabel="RELEASE"
          onConfirm={async () => { await api.releaseDriver(popup.car.number); await onRefresh(); }}
          onClose={close}
        />
      )}
      {popup && popup.kind === 'resign_cc' && popup.car.crew_chief && (
        <NegotiationModal
          driver={popup.car.crew_chief.name}
          carNumber={popup.car.number}
          askSalary={popup.car.crew_chief.resign_salary}
          askYears={popup.car.crew_chief.resign_years}
          extending
          maxYears={4}
          note={popup.car.crew_chief.chemistry !== undefined && popup.car.driver ? `Chemistry with ${popup.car.driver}: ${popup.car.crew_chief.chemistry}. A new crew chief starts from scratch.` : null}
          submit={(name, carNumber, amount, years) => api.resignCrewChief(carNumber, amount, years)}
          onClose={close}
          onSigned={onRefresh}
        />
      )}
      {popup && popup.kind === 'hire_cc' && (
        <CrewChiefMarketModal car={popup.car} onClose={close} onHired={onRefresh} />
      )}
      {popup && popup.kind === 'fire_cc' && (
        <ConfirmModal
          message={`Let ${popup.car.crew_chief.name} go? The buyout is ${money(popup.car.crew_chief.buyout)}, and an interim crew chief takes over until you hire someone.`}
          confirmLabel="LET GO"
          onConfirm={async () => { await api.fireCrewChief(popup.car.number); await onRefresh(); }}
          onClose={close}
        />
      )}
      <Modals />
    </div>
  );
}

export default function MyTeamPage() {
  const { teamStatus, refreshTeamStatus, checking } = useGame();
  const [recreating, setRecreating] = useState(false);

  const handleCreate = async (teamName, carNumber, numberColors, make) => {
    await api.createTeam(teamName, carNumber, numberColors, make);
    await refreshTeamStatus();
  };

  const handleRecreate = async (teamName, carNumber, numberColors, make) => {
    await api.recreateTeam(teamName, carNumber, numberColors, make);
    await refreshTeamStatus();
    setRecreating(false);
  };

  if (checking) return <Loading />;

  if (recreating) {
    return <TeamForm mode="recreate" onSubmit={handleRecreate} onTakenOver={async () => { await refreshTeamStatus(); setRecreating(false); window.scrollTo(0, 0); }} onCancel={() => setRecreating(false)} />;
  }

  if (!teamStatus) {
    return <TeamForm mode="create" onSubmit={handleCreate} onTakenOver={async () => { await refreshTeamStatus(); window.scrollTo(0, 0); }} />;
  }

  return <TeamStatusView status={teamStatus} onRecreateClick={() => setRecreating(true)} onRefresh={refreshTeamStatus} />;
}
