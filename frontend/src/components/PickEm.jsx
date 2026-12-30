import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import { DriverNameLink } from './DriverCardModal';
import { ordinal } from '../format';

const SHOWN = 6;
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

function Options({ title, options, picked, onPick }) {
  const [all, setAll] = useState(false);
  const shown = all ? options : options.slice(0, SHOWN);
  const chosen = options.find((o) => o.driver === picked);
  const rows = chosen && !shown.includes(chosen) ? [...shown, chosen] : shown;
  return (
    <>
      <div className="section-heading">{title}</div>
      <div className="pickem-options">
        {rows.map((o) => (
          <button key={o.driver} type="button" className={`pickem-option${picked === o.driver ? ' active' : ''}`} aria-pressed={picked === o.driver} onClick={() => onPick(o.driver)}>
            <NumberBadge number={o.number} colors={o.number_colors} driverName={o.driver} size="sm" />
            <span className="market-main"><b>{o.driver}</b>{o.note && <span className="market-sub muted">{o.note}</span>}</span>
            <b className="gold pickem-points">+{o.points} pts</b>
          </button>
        ))}
      </div>
      {options.length > SHOWN && <button type="button" className="cta secondary small" onClick={() => setAll(!all)}>{all ? 'SHOW FEWER' : `SHOW ALL ${options.length}`}</button>}
    </>
  );
}

/** One of this week's locked picks, and how it did. */
function Pick({ label, pick, got, finish, ran, openDriver }) {
  return (
    <div className="pickem-pick">
      <span className="muted">{label}</span>
      <span><NumberBadge number={pick.number} colors={pick.number_colors} driverName={pick.driver} size="sm" /> <DriverNameLink name={pick.driver} onOpen={openDriver} /></span>
      <span className="muted">{ran ? (finish ? `Finished ${ordinal(finish)}` : 'Didn\u2019t start') : `+${pick.points} pts if you\u2019re right`}</span>
      {ran && <b className={got ? 'gold' : 'muted'}>{got ? `+${got}` : '0'}</b>}
    </div>
  );
}

function Board({ data, refetch, openDriver }) {
  const { week, ran, season, table } = data;
  const [changing, setChanging] = useState(false);
  const [win, setWin] = useState(week?.win.driver || null);
  const [long, setLong] = useState(week?.long.driver || null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const picking = !ran && (!week || changing);
  const lock = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.lockPicks(win, long);
      setChanging(false);
      await refetch();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  const toGo = data.streak_goal - (data.streak % data.streak_goal);
  const packs = (n) => (n === 1 ? '1 card pack' : `${n} card packs`);
  return (
    <>
      <div className="stat-strip">
        {[['Points', season.points], ['Rank', season.weeks ? ordinal(season.rank) : '\u2014'], ['Streak', data.streak], ['Winners', season.winners]].map(([l, v]) => (
          <div key={l}><div className="label">{l}</div><div className="value">{v}</div></div>
        ))}
      </div>
      {week && !picking && (
        <div className="pickem-week">
          <Pick label="Winner" pick={week.win} got={week.got?.[0]} finish={week.finish?.[0]} ran={!!week.got} openDriver={openDriver} />
          <Pick label="Top 10" pick={week.long} got={week.got?.[1]} finish={week.finish?.[1]} ran={!!week.got} openDriver={openDriver} />
          {week.packs > 0 && <p className="gold">You won {packs(week.packs)}! {week.packs === 1 ? 'It\u2019s' : 'They\u2019re'} in your Trophy Case.</p>}
          {!ran && <div className="cta-row"><button type="button" className="cta secondary" onClick={() => setChanging(true)}>CHANGE PICKS</button></div>}
        </div>
      )}
      {!week && ran && <p className="muted">You didn&apos;t make picks for this race. That doesn&apos;t count against you.</p>}
      {picking && (
        <>
          <Options title="WHO WINS?" options={data.winners} picked={win} onPick={setWin} />
          <Options title="LONGSHOT FOR THE TOP 10" options={data.longshots} picked={long} onPick={setLong} />
          <ErrorBox error={error} />
          <div className="cta-row" style={{ marginTop: '0.9rem' }}>
            <button type="button" className="cta" disabled={!win || !long || win === long || busy} onClick={lock}>{busy ? 'LOCKING IN...' : 'LOCK IN PICKS'}</button>
            {changing && <button type="button" className="cta secondary" onClick={() => setChanging(false)}>CANCEL</button>}
          </div>
        </>
      )}
      <div className="section-heading">THE EXPERTS</div>
      <div className="table-scroll">
        <table className="pickem-table">
          <thead><tr><th></th><th>Name</th><th>Points</th><th>This Week</th></tr></thead>
          <tbody>
            {table.map((r) => (
              <tr key={r.name || 'you'} className={r.name ? '' : 'own-row'}>
                <td className="pos-num">{r.rank}</td>
                <td>{!r.name ? <b>You</b> : r.page ? <DriverNameLink name={r.name} onOpen={openDriver} /> : r.name}</td>
                <td>{r.points}</td>
                <td>
                  <span className="pickem-badges">
                    {r.picks.map((p, i) => <NumberBadge key={i} number={p.number} colors={p.number_colors} driverName={p.driver} size="sm" />)}
                    {r.got != null && <b className={r.got ? 'gold' : 'muted'}>{r.got ? `+${r.got}` : '0'}</b>}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small-text">The first number is their winner, the second is their longshot. They sit out any week you skip.</p>
      <div className="section-heading">REWARDS</div>
      {data.packs_on && (
        <>
          <div className="pickem-reward"><span>Pick the winner</span><b className="gold">1 card pack</b></div>
          <div className="pickem-reward"><span>Get one right {data.streak_goal} weeks in a row{data.streak > 0 ? ` (${toGo} to go)` : ''}</span><b className="gold">{packs(data.streak_packs)}</b></div>
        </>
      )}
      <div className="pickem-reward"><span>Beat every expert this season (play at least {data.enough_weeks} weeks)</span><b className="gold">Crystal Ball</b></div>
      {data.past.length > 0 && (
        <>
          <div className="section-heading">PAST SEASONS</div>
          <div className="table-scroll">
            <table className="pickem-table">
              <thead><tr><th>Year</th><th>Rank</th><th>Points</th><th>Weeks</th><th>Winners</th></tr></thead>
              <tbody>{data.past.map((p) => <tr key={p.year}><td>{p.year}</td><td className={p.won ? 'gold' : ''}>{ordinal(p.rank)}</td><td>{p.points}</td><td>{p.weeks}</td><td>{p.winners}</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}

function PickEmBox({ refreshKey, openDriver }) {
  const { data, error, loading, refetch } = useApiData(() => api.pickem(), [refreshKey]);
  return (
    <div className="box pickem">
      <div className="box-title">PICK &apos;EM{data ? `: ${data.race.toUpperCase()}` : ''}</div>
      {loading && !data && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {/* (back to a clean slate once the lineup's set or the race is run) */}
      {data && <Board key={refreshKey} data={data} refetch={refetch} openDriver={openDriver} />}
    </div>
  );
}

/** Pick 'Em: only a button until it's opened. */
export default function PickEm({ refreshKey, openDriver }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="pickem-spot">
      <button type="button" className={`cta secondary${open ? ' active' : ''}`} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'HIDE PICK \'EM' : 'PICK \'EM'}</button>
      {open && <PickEmBox refreshKey={refreshKey} openDriver={openDriver} />}
    </div>
  );
}
