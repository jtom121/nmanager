// NASCAR News -> Paint Schemes (NMBeta 0.0.13.3): every number scheme each
// driver ran in a series' season, in a sideways row under the driver's name,
// sorted by car number.
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import NumberBadge from './NumberBadge';
import { DriverNameLink } from './DriverCardModal';
import { Loading, ErrorBox } from './Common';
import { useNameCardModals } from './useNameCardModals';

function SchemeCard({ s, driver }) {
  const [all, setAll] = useState(false);
  const more = (s.all_races || []).length > 3;
  return (
    <div style={{ flex: '0 0 auto', width: '4.6rem', textAlign: 'center' }}>
      <NumberBadge number={s.number} colors={s.number_colors} driverName={driver} />
      <div style={{ fontSize: '0.72rem', lineHeight: 1.25, marginTop: '0.25rem' }}>
        <div style={{ fontWeight: 600 }}>{s.label}</div>
        <div className="muted">
          {all ? s.all_races.join(', ') : s.note}
          {more && !all && (
            <button type="button" className="link-btn" style={{ fontSize: 'inherit', padding: 0, marginLeft: '0.2rem' }} onClick={() => setAll(true)}>all</button>
          )}
        </div>
      </div>
    </div>
  );
}

export default function PaintSchemes() {
  const [seasons, setSeasons] = useState(null);
  const [year, setYear] = useState(null);
  const [series, setSeries] = useState('cup');
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const { openDriver, Modals } = useNameCardModals();

  useEffect(() => {
    api.paintSchemeSeasons().then((d) => {
      setSeasons(d.years || []);
      if ((d.years || []).length) setYear(d.years[0].year);
    }).catch(setError);
  }, []);
  const yearInfo = (seasons || []).find((y) => y.year === year);
  const seriesList = yearInfo ? yearInfo.series : [];
  useEffect(() => {
    if (year == null) return;
    const key = seriesList.some((x) => x.key === series) ? series : (seriesList[0] || {}).key;
    if (!key) return;
    if (key !== series) { setSeries(key); return; }
    setData(null);
    api.paintSchemes(year, key).then(setData).catch(setError);
  }, [year, series]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <ErrorBox error={error} />;
  if (!seasons) return <Loading />;
  if (!seasons.length) return <div className="box"><p className="muted">No races have been run yet.</p></div>;
  return (
    <div className="box">
      <div className="box-title">{year} PAINT SCHEMES</div>
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.625rem' }}>
        <select value={year ?? ''} onChange={(e) => setYear(parseInt(e.target.value, 10))}>
          {seasons.map((y) => <option key={y.year} value={y.year}>{y.year}</option>)}
        </select>
      </div>
      <div style={{ display: 'flex', gap: '0.375rem', overflowX: 'auto', marginBottom: '0.5rem', paddingBottom: '0.25rem' }}>
        {seriesList.map((x) => (
          <button key={x.key} type="button" className={`opt-btn${series === x.key ? ' active' : ''}`} style={{ whiteSpace: 'nowrap' }}
            onClick={() => setSeries(x.key)}>{x.name}</button>
        ))}
      </div>
      {!data ? <Loading /> : (data.drivers || []).length === 0 ? <p className="muted">No races yet.</p> : data.drivers.map((d) => (
        <div key={d.driver} style={{ borderBottom: '1px solid var(--line, rgba(255,255,255,0.08))', padding: '0.55rem 0' }}>
          <div style={{ fontWeight: 600 }}><DriverNameLink name={d.driver} onOpen={openDriver} /></div>
          <div className="muted" style={{ fontSize: '0.78rem', marginBottom: '0.35rem' }}>
            {d.team ? `${d.team} · ` : ''}{d.starts} start{d.starts !== 1 ? 's' : ''}
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', overflowX: 'auto', paddingBottom: '0.25rem' }}>
            {d.schemes.map((s, i) => <SchemeCard key={i} s={s} driver={d.driver} />)}
          </div>
        </div>
      ))}
      <Modals />
    </div>
  );
}
