import { trackType } from '../../format';
import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, useSeriesInfo } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import RaceResultSummary from '../../components/RaceResultSummary';
import { CupWinnersTable, LowerWinnersTable, LowerRaceResultBox } from './RaceWinnerLookup';
import SortTable from '../../components/SortTable';

const typeLabel = trackType;

const SECTIONS = [
  { key: 'short_track', label: 'SHORT TRACK' },
  { key: 'dirt_track', label: 'DIRT TRACK' },
  { key: 'intermediate', label: 'INTERMEDIATE' },
  { key: 'superspeedway', label: 'SUPERSPEEDWAY' },
  { key: 'road_course', label: 'ROAD COURSE' },
  { key: 'street_race', label: 'STREET RACE' },
];

function Leaders({ leaders, openDriver }) {
  if (!leaders || leaders.length === 0) return <span className="muted">—</span>;
  return leaders.map((name, i) => (
    <span key={name}>{i > 0 && ', '}<DriverNameLink name={name} onOpen={openDriver} /></span>
  ));
}

function TrackDetail({ track, seriesKey, onBack, openDriver }) {
  const { data, error, loading, refetch } = useApiData(() => api.historyTrackDetail(track), [track]);
  const [openRace, setOpenRace] = useState(null);
  const [openLower, setOpenLower] = useState(null);
  const series = useSeriesInfo();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  // Only the series picked on the track list.
  const sections = [{ key: seriesKey, label: series.name(seriesKey).toUpperCase() }];
  let leaders = data.leaders;
  let wins = data.wins;
  if (seriesKey !== 'cup') {
    const per = {};
    (data[seriesKey] || []).forEach((r) => { if (r.driver) per[r.driver] = (per[r.driver] || 0) + 1; });
    wins = Math.max(0, ...Object.values(per));
    leaders = Object.keys(per).filter((d) => per[d] === wins).sort();
  }
  return (
    <div className="box">
      <div className="box-title">{data.track.toUpperCase()}</div>
      <div className="cta-row" style={{ marginTop: 0 }}>
        <button className="cta secondary" onClick={onBack}>ALL TRACKS</button>
      </div>
      <div className="stat-strip">
        <div><span className="label">TYPE</span><span className="value" style={{ textTransform: 'capitalize' }}>{typeLabel(seriesKey === 'ev' && data.type !== 'street_race' ? 'road_course' : data.type) || '—'}</span></div>
        <div><span className="label">MOST WINS</span><span className="value"><Leaders leaders={leaders} openDriver={openDriver} /></span></div>
        <div><span className="label">WINS</span><span className="value">{wins || '—'}</span></div>
      </div>
      {openRace && (
        <RaceResultSummary raceIndex={openRace.index} year={openRace.year} onClose={() => setOpenRace(null)} />
      )}
      {openLower && (
        <LowerRaceResultBox series={openLower.series_key} year={openLower.year} raceIndex={openLower.race_index}
          openDriver={openDriver} onClose={() => setOpenLower(null)} />
      )}
      {sections.map(({ key, label }) => (
        <div key={key}>
          <div className="section-heading">{label}</div>
          {(data[key] || []).length === 0
            ? <EmptyState>No {label.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())} races at {data.track} yet.</EmptyState>
            : key === 'cup'
              ? <CupWinnersTable rows={data.cup} openDriver={openDriver} onOpenRace={(n, year) => setOpenRace({ index: n - 1, year })} />
              : <LowerWinnersTable rows={data[key]} openDriver={openDriver} onOpenRace={(r) => { setOpenRace(null); setOpenLower(r); window.scrollTo(0, 0); }} />}
        </div>
      ))}
    </div>
  );
}

const SERIES_PICK_KEY = 'nmanager_track_history_series';

export default function TrackHistory() {
  const series = useSeriesInfo();
  const seriesOptions = ['cup', ...series.allLower.filter((key) => series.enabled(key))];
  const [picked, setPicked] = useState(() => { try { return localStorage.getItem(SERIES_PICK_KEY) || 'cup'; } catch { return 'cup'; } });
  const seriesKey = seriesOptions.includes(picked) ? picked : 'cup';
  const pickSeries = (key) => { setPicked(key); try { localStorage.setItem(SERIES_PICK_KEY, key); } catch { /* ignore */ } };
  const { data, error, loading, refetch } = useApiData(() => api.historyTracks(seriesKey), [seriesKey]);
  const { openDriver, Modals } = useNameCardModals();
  const [track, setTrack] = useState(null);
  const [filter, setFilter] = useState('');
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;

  if (track) {
    return (
      <>
        <TrackDetail track={track} seriesKey={seriesKey} onBack={() => setTrack(null)} openDriver={openDriver} />
        <Modals />
      </>
    );
  }
  const q = filter.trim().toLowerCase();
  const rows = (data || []).filter((t) => !q || t.track.toLowerCase().includes(q));
  const known = new Set(SECTIONS.map((s) => s.key));
  const sections = [
    ...SECTIONS,
    { key: '__other', label: 'OTHER' },
  ].map((s) => ({
    ...s,
    tracks: rows.filter((t) => (s.key === '__other' ? !known.has(t.category) : t.category === s.key)),
  })).filter((s) => s.tracks.length > 0);
  return (
    <div className="box">
      <div className="box-title">TRACK HISTORY</div>
      <select value={seriesKey} onChange={(e) => pickSeries(e.target.value)} style={{ width: '100%', marginBottom: '0.5rem' }}
        aria-label="Series">
        {seriesOptions.map((key) => <option key={key} value={key}>{series.name(key)}</option>)}
      </select>
      <input type="text" placeholder="Filter tracks..." value={filter} onChange={(e) => setFilter(e.target.value)}
        style={{ width: '100%', marginBottom: '0.75rem' }} />
      {sections.map((s) => (
        <div key={s.key} className="track-section">
          <div className="section-heading section-heading-lg">{s.label}</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th style={{ width: '32%' }}>Track</th><th>Most Wins</th><th style={{ width: '4.5rem' }}>Wins</th></tr></thead>
              <tbody>
                {s.tracks.map((t) => (
                  <tr key={t.track}>
                    <td><button className="driver-name-link" onClick={() => setTrack(t.track)}>{t.track}</button></td>
                    <td><Leaders leaders={t.leaders} openDriver={openDriver} /></td>
                    <td>{t.wins || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
      {rows.length === 0 && <EmptyState>{q ? 'No tracks match that filter.' : `No ${series.name(seriesKey)} races or scheduled tracks yet.`}</EmptyState>}
      <Modals />
    </div>
  );
}
