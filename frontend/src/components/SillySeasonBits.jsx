import React, { useState } from 'react';
import { api } from '../api/client';
import NumberBadge from './NumberBadge';
import { DriverNameLink } from './DriverCardModal';
import { Loading, ErrorBox } from './Common';
import { useNameCardModals } from './useNameCardModals';

// One driver line: number badge, name and a short note.
export function DriverLine({ row, onOpen }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.2rem 0' }}>
      <span style={{ minWidth: '2.4rem', display: 'inline-flex', justifyContent: 'center' }}>
        {row.number ? <NumberBadge number={row.number} colors={row.number_colors} size="sm" /> : null}
      </span>
      <span><DriverNameLink name={row.driver} onOpen={onOpen} /> <span className="muted">— {row.note}</span></span>
    </div>
  );
}

function Block({ title, rows, empty, onOpen }) {
  if (!rows?.length && !empty) return null;
  return (
    <div style={{ marginBottom: '0.75rem' }}>
      <div className="recap-section-title" style={{ fontSize: '1.05rem' }}>{title}</div>
      {rows?.length ? rows.map((r) => <DriverLine key={r.driver + r.note} row={r} onOpen={onOpen} />) : <p className="muted" style={{ margin: 0 }}>{empty}</p>}
    </div>
  );
}

export function SeriesMovesModal({ series, year, onClose, onOpen }) {
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-card wide">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div className="box-title">{series.name.toUpperCase()} — {year + 1} RIDES</div>
        {series.pending
          ? <p className="muted">The {year + 1} full-time lineup isn't set yet.</p>
          : (
            <>
              <Block title="NEW FULL-TIME DRIVERS" rows={series.new} empty="No new full-timers." onOpen={onOpen} />
              <Block title="LOST FULL-TIME RIDES" rows={series.lost} empty="Everyone kept their ride." onOpen={onOpen} />
            </>
          )}
        <Block title="PART-TIME PROGRAMS" rows={series.part_time} onOpen={onOpen} />
      </div>
    </div>
  );
}

// The recap's "OTHER SERIES" row: a button per series opening its popup.
export function OtherSeriesMoves({ year }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [open, setOpen] = useState(null);
  const { openDriver, Modals } = useNameCardModals();
  React.useEffect(() => {
    let live = true;
    api.seriesMoves(year).then((d) => live && setData(d)).catch((e) => live && setError(e));
    return () => { live = false; };
  }, [year]);
  if (error) return null;
  if (!data) return <Loading />;
  if (!data.series?.length) return null;
  return (
    <section className="recap-section recap-keep">
      <h3 className="recap-section-title">OTHER SERIES</h3>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.375rem' }}>
        {data.series.map((s) => (
          <button key={s.key} type="button" className="opt-btn active" onClick={() => setOpen(s)}>
            {s.name}{s.new?.length ? ` (${s.new.length} new)` : ''}
          </button>
        ))}
      </div>
      {open && <SeriesMovesModal series={open} year={year} onClose={() => setOpen(null)} onOpen={(n) => { setOpen(null); openDriver(n); }} />}
      <Modals />
    </section>
  );
}

const STATUS_STYLE = {
  'Open seat': 'var(--gold)', 'Final season': 'var(--red)', Leaving: 'var(--red)', 'Likely to move': 'var(--red)', 'Seat at risk': 'var(--red)', 'Charter could be sold': 'var(--red)', 'Wants a better ride': 'var(--gold)', 'Retirement watch': 'var(--gold)', Uncertain: 'var(--red)',
  'Expected to re-sign': 'var(--muted)', 'Likely to re-sign': 'var(--muted)', 'Re-signed': 'var(--green)',
};

export function RumorTracker() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const { openDriver, Modals } = useNameCardModals();
  React.useEffect(() => { api.rumorTracker().then(setData).catch(setError); }, []);
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  return (
    <div className="box">
      <div className="box-title">RUMOR TRACKER — {data.preseason ? `${data.year} PRESEASON` : `${data.year + 1} SEASON`}</div>
      {data.preseason && data.outcome?.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <div className="recap-section-title">HOW THE OFFSEASON TURNED OUT</div>
          {data.outcome.map((o, i) => <p key={i} style={{ margin: '0.2rem 0' }}>{o.text}</p>)}
        </div>
      )}
      {data.deals?.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <div className="recap-section-title">ANNOUNCED DEALS</div>
          {data.deals.map((d, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.2rem 0' }}>
              <span style={{ minWidth: '2.4rem', display: 'inline-flex', justifyContent: 'center' }}>
                {d.number ? <NumberBadge number={d.number} colors={d.number_colors} size="sm" /> : null}
              </span>
              <span>{d.text}{d.when && <span className="muted"> ({d.when})</span>}</span>
            </div>
          ))}
        </div>
      )}
      {data.announced_retirements?.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <div className="recap-section-title">ANNOUNCED RETIREMENTS</div>
          {data.announced_retirements.map((d, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.2rem 0' }}>
              <span style={{ minWidth: '2.4rem', display: 'inline-flex', justifyContent: 'center' }}>
                {d.number ? <NumberBadge number={d.number} colors={d.number_colors} size="sm" /> : null}
              </span>
              <span>{d.text}</span>
            </div>
          ))}
        </div>
      )}
      <div className="recap-section-title">CUP SERIES SEATS</div>
      {!data.cup?.length && <p className="muted">No Cup seats look likely to change hands.</p>}
      {data.cup?.map((c) => (
        <div key={`${c.team}-${c.number}`} style={{ padding: '0.4rem 0', borderBottom: '1px solid var(--line, rgba(255,255,255,0.08))' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <NumberBadge number={c.number} colors={c.number_colors} size="sm" />
            <strong>{c.team}</strong>
            <span>{c.driver ? <DriverNameLink name={c.driver} onOpen={openDriver} /> : <span className="muted">(no driver)</span>}</span>
            <span style={{ color: STATUS_STYLE[c.status] || 'inherit', fontWeight: 600 }}>{c.status}</span>
            {c.was && <span className="muted" style={{ fontSize: '0.9rem' }}>Was: {c.was}</span>}
            {c.is_new && <span className="muted" style={{ fontSize: '0.9rem' }}>New</span>}
          </div>
          {c.streak && (
            <div style={{ marginLeft: '2.9rem', fontSize: '0.9rem', color: c.streak.hot ? 'var(--green)' : 'var(--red)' }}>{c.streak.text}</div>
          )}
          {c.links?.length > 0 && (
            <div style={{ marginLeft: '2.9rem' }}>
              <span className="muted" style={{ fontSize: '0.9rem' }}>Linked: </span>
              {c.links.map((l, i) => (
                <span key={l.driver} style={{ fontSize: '0.95rem' }}>
                  {i ? ', ' : ''}<DriverNameLink name={l.driver} onOpen={openDriver} /> <span className="muted">({l.note})</span>
                </span>
              ))}
            </div>
          )}
        </div>
      ))}
      {data.series?.map((s) => (
        <div key={s.key} style={{ marginTop: '1rem' }}>
          <div className="recap-section-title">{s.name.toUpperCase()}</div>
          <Block title="Moving up?" rows={s.moving_up} onOpen={openDriver} />
          <Block title="Could lose their ride" rows={s.at_risk} onOpen={openDriver} />
          <Block title="Aging out" rows={s.aging_out} onOpen={openDriver} />
        </div>
      ))}
      <Modals />
    </div>
  );
}
