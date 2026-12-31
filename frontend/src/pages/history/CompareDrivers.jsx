import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, seriesName } from '../../api/useApiData';
import { Loading, ErrorBox } from '../../components/Common';
import { useNameCardModals } from '../../components/useNameCardModals';
import SortTable from '../../components/SortTable';
import { Compare, RivalryModal, Versus } from '../../components/Rivalries';

// Any two drivers side by side (backend/app/simulation/driver_stats.py).

const show = (v, suffix = '') => (v == null ? '—' : `${Number(v).toLocaleString('en-US')}${suffix}`);

function Bars({ row }) {
  const [a, b] = row.values;
  const top = Math.max(a || 0, b || 0) || 1;
  // Where lower is better, the better one still has the longer bar.
  const low = Math.min(...[a, b].filter((v) => v));
  const width = (v) => `${!v ? 0 : row.low ? (low / v) * 100 : (v / top) * 100}%`;
  const better = a == null || b == null || a === b ? -1 : (row.low ? a < b : a > b) ? 0 : 1;
  return (
    <div className="versus-stat">
      <div className="versus-label">{row.label}</div>
      <b className={better === 0 ? 'compare-best' : ''}>{show(a, row.suffix)}</b>
      <div className="versus-bar left"><i style={{ width: width(a) }} /></div>
      <div className="versus-bar"><i style={{ width: width(b) }} /></div>
      <b className={better === 1 ? 'compare-best' : ''}>{show(b, row.suffix)}</b>
    </div>
  );
}

function Picker({ names, a, b, onCompare }) {
  const [first, setFirst] = useState(a || '');
  const [second, setSecond] = useState(b || '');
  const match = (text) => names.find((n) => n.toLowerCase() === text.trim().toLowerCase());
  const ready = match(first) && match(second) && match(first) !== match(second);
  const input = (value, set, label) => (
    <label>{label}<br />
      <input type="text" list="compare-names" value={value} placeholder="Type a name" autoComplete="off"
        onChange={(e) => set(e.target.value)} onFocus={(e) => e.target.select()} />
    </label>
  );
  return (
    <form className="compare-picker" onSubmit={(e) => { e.preventDefault(); if (ready) onCompare(match(first), match(second)); }}>
      <datalist id="compare-names">{names.map((n) => <option key={n} value={n} />)}</datalist>
      {input(first, setFirst, 'Driver')}
      {input(second, setSecond, 'Against')}
      <button type="submit" className="cta" disabled={!ready}>COMPARE</button>
    </form>
  );
}

function Comparison({ data, onOpenDriver }) {
  const [view, setView] = useState('career');
  const [rivalry, setRivalry] = useState(null);
  const { a, b, met } = data;
  const rows = (data.views.find((v) => v.key === view) || data.views[0]).rows;
  const heads = <><th>{a.last}</th><th>{b.last}</th></>;
  return (
    <>
      <div className="box">
        <Versus a={a} b={b} onOpenDriver={onOpenDriver} />
        <div className="box-title">CUP SERIES</div>
        <div className="nav-row">
          {data.views.map((v) => (
            <button key={v.key} type="button" className={`nav-btn${view === v.key ? ' active' : ''}`} onClick={() => setView(v.key)}>{v.label}</button>
          ))}
        </div>
        {rows.length ? rows.map((r) => <Bars key={r.label} row={r} />) : <p className="muted">Neither one has raced in the {seriesName('cup')}.</p>}
      </div>
      {data.league.length > 0 && (
        <div className="box">
          <div className="box-title">SINCE {data.since}</div>
          {data.league.map((r) => <Bars key={r.label} row={r} />)}
        </div>
      )}
      {data.types.length > 0 && (
        <div className="box">
          <div className="box-title">BY TRACK TYPE SINCE {data.since}</div>
          <div className="table-scroll">
            <SortTable>
              <thead>
                <tr><th>Track Type</th>{heads}</tr>
              </thead>
              <tbody>
                {data.types.map((t) => (
                  <tr key={t.label}>
                    <td>{t.label}</td>
                    {t.values.map((v, i) => (
                      <td key={i}>
                        <span className={v > t.values[1 - i] ? 'compare-best' : ''}>{v} {v === 1 ? 'win' : 'wins'}</span>
                        <div className="muted">{show(t.finish[i])} avg finish</div>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}
      {data.tracks.some((t) => t.length > 0) && (
        <div className="box">
          <div className="box-title">BEST TRACKS SINCE {data.since}</div>
          <div className="grid-2-even">
            {[a, b].map((d, i) => (
              <div key={d.driver}>
                <div className="section-heading">{d.last.toUpperCase()}</div>
                {data.tracks[i].length ? (
                  <ul className="list-clean">
                    {data.tracks[i].map((t) => <li key={t.track}>{t.track} <span className="muted">&middot; {t.wins} {t.wins === 1 ? 'win' : 'wins'}, {t.finish} average finish</span></li>)}
                  </ul>
                ) : <p className="muted">No track stands out yet.</p>}
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="box">
        <div className="box-title">HEAD TO HEAD</div>
        {met.races === 0 ? <p className="muted">They haven't raced each other in the {seriesName('cup')} since {data.since}.</p> : (
          <>
            <p>They've run {show(met.races)} Cup {met.races === 1 ? 'race' : 'races'} together, {met.from === met.to ? `all in ${met.from}` : `from ${met.from} to ${met.to}`}.</p>
            <table className="compare-table">
              <tbody>
                <Compare label="Finished ahead" values={met.ahead} />
                <Compare label="Won the race" values={met.wins} />
              </tbody>
            </table>
          </>
        )}
        {data.rivalry && <button type="button" className="opt-btn active" style={{ marginTop: '0.75rem' }} onClick={() => setRivalry(data.rivalry.id)}>See Their Rivalry</button>}
      </div>
      {data.others.length > 0 && (
        <div className="box">
          <div className="box-title">OTHER SERIES</div>
          {data.others.map((s) => (
            <div key={s.series} style={{ marginBottom: '1rem' }}>
              <div className="section-heading">{s.series.toUpperCase()}</div>
              <div className="table-scroll">
                <table>
                  <thead><tr><th></th>{heads}</tr></thead>
                  <tbody>
                    {[['Starts', s.starts], ['Wins', s.wins], ['Championships', s.titles]].map(([label, v]) => (
                      <tr key={label}><td>{label}</td>{v.map((x, i) => <td key={i} className={x > v[1 - i] ? 'compare-best' : ''}>{show(x)}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}
      {rivalry != null && <RivalryModal id={rivalry} onClose={() => setRivalry(null)} onOpenDriver={(n) => { setRivalry(null); onOpenDriver(n); }} />}
    </>
  );
}

export default function CompareDrivers({ start }) {
  // Opened from a driver's pop-up: he's filled in, waiting for the other one.
  const [pair, setPair] = useState(null);
  const { data: index } = useApiData(() => api.historyDriverIndex(), []);
  const { data, error, loading } = useApiData(() => api.compareDrivers(pair?.[0], pair?.[1]), [pair?.[0], pair?.[1]]);
  const { openDriver, Modals } = useNameCardModals();
  const names = (index || []).map((d) => d.name);
  const waiting = start && !pair;
  const shown = waiting ? null : data?.comparison;
  return (
    <div>
      <div className="box">
        <div className="box-title">COMPARE DRIVERS</div>
        {index ? (
          <Picker key={shown ? `${shown.a.driver}|${shown.b.driver}` : 'new'} names={start && !names.includes(start) ? [start, ...names] : names}
            a={waiting ? start : shown?.a.driver} b={shown?.b.driver} onCompare={(a, b) => setPair([a, b])} />
        ) : <Loading />}
        {data?.suggestions?.length > 0 && (
          <div className="compare-ideas">
            {data.suggestions.map(([a, b]) => <button key={a + b} type="button" className="opt-btn active" onClick={() => setPair([a, b])}>{a} vs {b}</button>)}
          </div>
        )}
      </div>
      {error && <ErrorBox error={error} />}
      {loading ? <Loading /> : shown && <Comparison data={shown} onOpenDriver={openDriver} />}
      <Modals />
    </div>
  );
}
