import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import StarRating from './StarRating';
import SortTable from './SortTable';
import CrewChiefLink, { ChiefStars } from './CrewChiefs';
import { DriverNameLink } from './DriverCardModal';
import { useNameCardModals } from './useNameCardModals';

const full = (n) => `${n < 0 ? '-' : ''}$${Math.abs(Math.round(n)).toLocaleString()}`;
const short = (n) => {
  const a = Math.abs(n);
  return `${n < 0 ? '-' : ''}$${a >= 1e6 ? `${(a / 1e6).toFixed(1).replace(/\.0$/, '')}M` : `${Math.round(a / 1e3)}K`}`;
};

/** One team: what it costs, and who and what comes with it. */
function TeamRow({ team, free, blocked, open, onToggle, onTake, openDriver, openTeam }) {
  const cannot = team.cash < 0;
  const charters = team.cars.filter((c) => c.chartered).length;
  return (
    <div className={`takeover-team${open ? ' open' : ''}`}>
      <button type="button" className="takeover-head" onClick={onToggle} aria-expanded={open}>
        <span className="market-main">
          <span className="market-name">{team.name}</span> <StarRating value={team.rating} />
          <span className="takeover-cars">
            {team.cars.map((c) => <NumberBadge key={c.number} number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" />)}
          </span>
        </span>
        <span className="market-side">
          {!free && <span className={`market-ask ${cannot ? 'bad' : ''}`}>{short(team.price)}</span>}
          <span className="muted small-text">{open ? 'HIDE' : 'LOOK'}</span>
        </span>
      </button>
      {open && (
        <div className="takeover-body">
          <div className="table-scroll">
            <SortTable className="lineup-table">
              <thead><tr><th>#</th><th>Driver</th><th>Contract</th><th>Crew Chief</th></tr></thead>
              <tbody>
                {team.cars.map((c) => (
                  <tr key={c.number}>
                    <td><NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /></td>
                    <td>{c.driver ? <><DriverNameLink name={c.driver} onOpen={openDriver} />{c.skill != null && <div><StarRating value={c.skill} /></div>}</> : 'Open'}</td>
                    <td>{c.final_season ? 'Retiring' : c.through ? `Through ${c.through}` : '\u2014'}</td>
                    <td>{c.crew_chief ? <><CrewChiefLink chief={c.crew_chief} onOpenDriver={openDriver} /><div><ChiefStars value={c.crew_chief.overall} /></div></> : 'Open'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          <div className="driver-profile-row"><strong>Manufacturer</strong>: {team.manufacturer}</div>
          {team.founded && <div className="driver-profile-row"><strong>Founded</strong>: {team.founded}</div>}
          <div className="driver-profile-row"><strong>Charters</strong>: {charters || 'None'}</div>
          {team.prospects.length > 0 && (
            <div className="driver-profile-row">
              <strong>Prospects</strong>: {team.prospects.map((n, i) => <React.Fragment key={n}>{i > 0 && ', '}<DriverNameLink name={n} onOpen={openDriver} /></React.Fragment>)}
            </div>
          )}
          <div className="driver-profile-row"><strong>Payroll</strong>: {full(team.payroll)} a season</div>
          {!free && <div className="driver-profile-row"><strong>Price</strong>: {full(team.price)}</div>}
          <div className="driver-profile-row">
            <strong>{free ? 'Starting Money' : cannot ? 'You\u2019re Short' : 'You\u2019d Have Left'}</strong>: <span className={cannot ? 'bad' : ''}>{full(Math.abs(team.cash))}</span>
          </div>
          {team.part_time && <p className="muted small-text">This team only shows up now and then. With you in charge, the car runs every race.</p>}
          <div className="cta-row">
            <button className="cta" onClick={onTake} disabled={cannot || !!blocked}>TAKE OVER {team.name.toUpperCase()}</button>
            <button className="cta secondary" onClick={() => openTeam(team.name)}>TEAM HISTORY</button>
          </div>
        </div>
      )}
    </div>
  );
}

/** Take over a team that's already racing, instead of starting one. */
export default function TakeOver({ onDone, onCancel }) {
  const { data, error, loading } = useApiData(() => api.takeoverOptions(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [open, setOpen] = useState(null);
  const [asking, setAsking] = useState(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(null);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const { free, sale, blocked, teams } = data;
  const take = async () => {
    setBusy(true);
    setFailed(null);
    try {
      await api.takeOverTeam(asking.name);
      await onDone();
    } catch (err) {
      setFailed(err);
      setBusy(false);
    }
  };
  return (
    <>
      <p className="muted" style={{ marginTop: 0 }}>
        You get the drivers, crew chiefs, contracts, cars, charters and the team&apos;s whole history.
        {free ? ' It\u2019s free, since you\u2019re just getting started.' : ' You sell your team to pay for it, and it keeps racing without you.'}
      </p>
      {blocked && <p className="warn-text">{blocked}</p>}
      {sale && (
        <div className="takeover-sale">
          <div className="driver-profile-row"><strong>{sale.team} Sells For</strong>: {full(sale.value)}</div>
          <div className="driver-profile-row"><strong>In the Bank</strong>: {full(sale.cash)}</div>
          {sale.loan > 0 && <div className="driver-profile-row"><strong>Bank Loan to Pay Off</strong>: {full(sale.loan)}</div>}
          <div className="driver-profile-row"><strong>You Can Spend</strong>: <b className="gold">{full(sale.total)}</b></div>
        </div>
      )}
      <div className="takeover-list">
        {teams.map((t) => (
          <TeamRow key={t.name} team={t} free={free} blocked={blocked} open={open === t.name} onToggle={() => setOpen(open === t.name ? null : t.name)}
            onTake={() => { setFailed(null); setAsking(t); }} openDriver={openDriver} openTeam={openTeam} />
        ))}
      </div>
      {onCancel && <div className="cta-row"><button className="cta secondary" onClick={onCancel}>CANCEL</button></div>}
      {asking && (
        <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget && !busy) setAsking(null); }}>
          <div className="modal-card" style={{ maxWidth: '24rem' }}>
            <p style={{ marginTop: 0 }}>
              {free ? `Take over ${asking.name}? You'll start with ${full(asking.cash)}.`
                : `Sell ${sale.team} and buy ${asking.name} for ${full(asking.price)}? You'll have ${full(asking.cash)} left. There's no undoing it.`}
            </p>
            <ErrorBox error={failed} />
            <div className="cta-row">
              <button className="cta" onClick={take} disabled={busy}>{busy ? 'SIGNING...' : 'TAKE OVER'}</button>
              <button className="cta secondary" onClick={() => setAsking(null)} disabled={busy}>CANCEL</button>
            </div>
          </div>
        </div>
      )}
      <Modals />
    </>
  );
}
