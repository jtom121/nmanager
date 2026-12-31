import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import NumberBadge from './NumberBadge';
import SortTable from './SortTable';
import { useNameCardModals } from './useNameCardModals';

// History -> Misc. Stats -> Rivalry Tracker: who can't stand who, in every series, and the
// whole story of each one (backend/app/simulation/rivalries.py).

export function LevelTag({ level }) {
  return level ? <span className={`level-tag ${level.toLowerCase()}`}>{level.toUpperCase()}</span> : null;
}

export function HeatBar({ value, rising }) {
  return (
    <div className="heat-row">
      <div className="heat-bar"><i style={{ width: `${value}%` }} className={value >= 75 ? 'feud' : value >= 50 ? 'rivalry' : ''} /></div>
      <span className="heat-value">{value}{rising != null && <span className={rising ? 'heat-up' : 'heat-down'} title={rising ? 'Heating up' : 'Cooling off'}>{rising ? ' ▲' : ' ▼'}</span>}</span>
    </div>
  );
}

const Badge = ({ car, size }) => <NumberBadge number={car.number} colors={car.number_colors} driverName={car.driver} size={size} />;

const span = (r) => `Since ${r.since}${r.seasons > 1 ? `, ${r.seasons} seasons` : ''}`;

export function Versus({ a, b, onOpenDriver, teams = true }) {
  const side = (car) => (
    <div className="versus-side">
      <Badge car={car} size="xl" />
      <button type="button" className="driver-name-link versus-name" onClick={() => onOpenDriver(car.driver)}>{car.driver}</button>
      {teams && car.team && <div className="muted versus-team">{car.team}</div>}
      {car.note && <div className="muted versus-team">{car.note}</div>}
    </div>
  );
  return <div className="versus">{side(a)}<div className="versus-vs">VS</div>{side(b)}</div>;
}

function HeatGraph({ points }) {
  const W = 520, H = 150, L = 62, R = 10, B = 22, T = 8;
  const pts = points.length > 1 ? points : [[points[0][0] - 0.05, 0], ...points];
  const first = pts[0][0];
  const last = Math.max(pts[pts.length - 1][0], first + 0.4);
  const x = (v) => L + ((v - first) / (last - first)) * (W - L - R);
  const y = (h) => T + (1 - h / 100) * (H - T - B);
  const line = pts.map(([t, h]) => `${x(t).toFixed(1)},${y(h).toFixed(1)}`).join(' ');
  const years = [];
  for (let v = Math.ceil(first); v <= last; v += 1) years.push(v);
  const every = Math.ceil(years.length / 7);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="heat-graph" role="img" aria-label="Heat over the years">
      {[[75, 'FEUD'], [50, 'RIVALRY'], [25, 'TENSION']].map(([v, t]) => (
        <g key={t}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} /><text x={L - 8} y={y(v) + 4} textAnchor="end">{t}</text></g>
      ))}
      {years.length === 0 && <text x={(L + W - R) / 2} y={H - 5} textAnchor="middle">{Math.floor(first)}</text>}
      {years.filter((_, i) => i % every === 0).map((v) => <text key={v} x={Math.min(x(v), W - R - 12)} y={H - 5} textAnchor="middle">{v}</text>)}
      <polygon points={`${x(pts[0][0])},${y(0)} ${line} ${x(pts[pts.length - 1][0])},${y(0)}`} />
      <polyline points={line} />
      {pts.map(([t, h], i) => (i && h > pts[i - 1][1] + 4 ? <circle key={i} cx={x(t)} cy={y(h)} r="3.5" /> : null))}
    </svg>
  );
}

export function Compare({ label, values }) {
  const [a, b] = values;
  return (
    <tr>
      <td className={a > b ? 'compare-best' : ''}>{a}</td>
      <th scope="row">{label}</th>
      <td className={b > a ? 'compare-best' : ''}>{b}</td>
    </tr>
  );
}

export function RivalryModal({ id, onClose, onOpenDriver }) {
  const { data, error, loading } = useApiData(() => api.rivalry(id), [id]);
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card" style={{ maxWidth: '40rem' }}>
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        {loading && <Loading />}
        {error && <ErrorBox error={error} />}
        {data && (
          <>
            <Versus a={data.a} b={data.b} onOpenDriver={onOpenDriver} />
            <div className="versus-note">
              <LevelTag level={data.end ? data.peak_level : data.level} />
              <span className="muted">{data.end ? `${data.since}–${data.until}. ${data.end}.` : span(data)}</span>
            </div>
            <div className="section-heading">HEAT</div>
            <HeatGraph points={data.graph} />
            <div className="section-heading">HEAD TO HEAD ({data.met} {data.met === 1 ? 'RACE' : 'RACES'} SINCE {data.since})</div>
            <table className="compare-table">
              <tbody>
                <Compare label="Finished ahead" values={data.ahead} />
                <Compare label="Won the race" values={data.wins} />
                <Compare label="Wrecked the other" values={data.wrecks} />
              </tbody>
            </table>
            <div className="section-heading">HOW IT GOT HERE</div>
            {data.events.map((ev, i) => (
              <div className="story-event" key={i}>
                <div className="story-year">{ev.year}</div>
                <div>
                  <div className="story-title">
                    {ev.race}{ev.series && <span className="muted"> {ev.series}</span>}
                    {ev.plus !== 0 && <span className={ev.plus > 0 ? 'heat-up' : 'heat-down'}>{ev.plus > 0 ? '+' : ''}{ev.plus}</span>}
                  </div>
                  <div>{ev.text}</div>
                  {ev.quotes.map((q, j) => (
                    <blockquote className="story-quote" key={j}>“{q.text}{/[?!]$/.test(q.text) ? '' : '.'}” <cite>{q.by}</cite></blockquote>
                  ))}
                </div>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}

export default function Rivalries() {
  const { data, error, loading } = useApiData(() => api.rivalries(), []);
  const [open, setOpen] = useState(null);
  const { openDriver, Modals } = useNameCardModals();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  const { hottest, series, greatest } = data;
  const storyButton = (id) => <button type="button" className="opt-btn active" onClick={() => setOpen(id)}>See the Whole Story</button>;
  return (
    <div>
      <div className="box">
        <div className="box-title">HOTTEST RIVALRY</div>
        {!hottest ? <p className="muted">Everybody's getting along so far. Give it a few races.</p> : (
          <>
            <Versus a={hottest.a} b={hottest.b} onOpenDriver={openDriver} />
            <HeatBar value={hottest.heat} rising={hottest.rising} />
            <div className="rival-line"><LevelTag level={hottest.level} /><span className="muted">{hottest.series} &middot; {span(hottest)}</span></div>
            {storyButton(hottest.id)}
          </>
        )}
      </div>
      {series.map((s) => (
        <div className="box" key={s.key}>
          <div className="box-title">{s.label.toUpperCase()}</div>
          {s.rows.map((r) => (
            <div className="rival-row" key={r.id}>
              <div className="rival-line">
                <span className="rival-names">
                  <Badge car={r.a} size="sm" /><button type="button" className="driver-name-link" onClick={() => openDriver(r.a.driver)}>{r.a.last}</button>
                  <span className="muted">vs</span>
                  <Badge car={r.b} size="sm" /><button type="button" className="driver-name-link" onClick={() => openDriver(r.b.driver)}>{r.b.last}</button>
                </span>
                <LevelTag level={r.level} />
              </div>
              <HeatBar value={r.heat} rising={r.rising} />
              {storyButton(r.id)}
            </div>
          ))}
        </div>
      ))}
      {greatest.length > 0 && (
        <div className="box">
          <div className="box-title">GREATEST OF ALL TIME</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Rivalry</th><th>Years</th><th>Peak</th><th>How It Ended</th></tr></thead>
              <tbody>
                {greatest.map((r) => (
                  <tr key={r.id}>
                    <td><button type="button" className="driver-name-link" onClick={() => setOpen(r.id)}>{r.a.last} vs {r.b.last}</button></td>
                    <td>{r.since === r.until ? r.since : `${r.since}–${r.until}`}</td>
                    <td className="pos-num">{r.peak}</td>
                    <td>{r.end || <span className="muted">Still going</span>}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}
      {open != null && <RivalryModal id={open} onClose={() => setOpen(null)} onOpenDriver={(n) => { setOpen(null); openDriver(n); }} />}
      <Modals />
    </div>
  );
}
