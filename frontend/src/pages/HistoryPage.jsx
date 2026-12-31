import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import CompareDrivers from './history/CompareDrivers';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import { useNameCardModals } from '../components/useNameCardModals';
import RaceResultSummary from '../components/RaceResultSummary';
import { LowerRaceResultBox } from './history/RaceWinnerLookup';
import { ExhibitionResultsModal } from './history/MiscStats';
import DriverLookup from './history/DriverLookup';
import RaceWinnerLookup from './history/RaceWinnerLookup';
import SeasonRecapLookup from './history/SeasonRecapLookup';
import SeriesHistory from './history/SeriesHistory';
import MiscStats from './history/MiscStats';
import TeamLookup from './history/TeamLookup';
import AllTimeRecords from './history/AllTimeRecords';
import HallOfFame from './history/HallOfFame';
import ManufacturerHistory from './history/ManufacturerHistory';
import TrackHistory from './history/TrackHistory';
import DriverDocumentaries from './history/DriverDocumentaries';
import Documentaries from './history/Documentaries';

// ---------------------------------------------------------------------------
// NASCAR Classics: rows of races worth watching again. Clicking one opens its
// full results with the Race Events playing.
// ---------------------------------------------------------------------------

// Spoilers (who won, by how much...) stay hidden until asked for; the
// choice lasts until the page is reloaded.
let classicsSpoilersShown = false;

function ClassicTile({ item, seriesName, onOpen, spoilers }) {
  return (
    <button className="classic-tile" onClick={() => onOpen(item)} title={spoilers && item.winner ? `Winner: ${item.winner}` : undefined}>
      <span className="classic-tile-series">{seriesName(item.series || 'cup')}</span>
      <span className="classic-tile-label">{item.label}</span>
      {spoilers && item.detail && <span className="classic-tile-detail">{item.detail}</span>}
    </button>
  );
}

function ClassicsWatchPicker({ onOpen, seriesName }) {
  const { data: catalog } = useApiData(() => api.historyClassicsCatalog(), []);
  const [year, setYear] = useState('');
  const [series, setSeries] = useState('');
  const [races, setRaces] = useState(null);
  const [race, setRace] = useState('');
  const years = catalog?.years || [];
  const seriesOptions = year ? (catalog?.series?.[year] || catalog?.series?.[String(year)] || []) : [];

  useEffect(() => { if (!year && years.length) setYear(String(years[0])); }, [years.length]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (year && !seriesOptions.includes(series)) setSeries(seriesOptions[0] || '');
  }, [year, catalog]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    let cancelled = false;
    setRaces(null);
    setRace('');
    if (!year || !series) return undefined;
    api.historyClassicsRaces(year, series).then((rows) => {
      if (cancelled) return;
      setRaces(rows || []);
      setRace(rows && rows.length ? '0' : '');
    }).catch(() => { if (!cancelled) setRaces([]); });
    return () => { cancelled = true; };
  }, [year, series]);

  if (!catalog) return null;
  if (!years.length) return <EmptyState>No races with Race Events to watch yet.</EmptyState>;
  const chosen = races && race !== '' ? races[Number(race)] : null;
  return (
    <div className="classics-watch">
      <label>Year<br />
        <select value={year} onChange={(e) => setYear(e.target.value)}>
          {years.map((y) => <option key={y} value={String(y)}>{y}</option>)}
        </select>
      </label>
      <label>Series<br />
        <select value={series} onChange={(e) => setSeries(e.target.value)}>
          {seriesOptions.map((key) => <option key={key} value={key}>{seriesName(key)}</option>)}
        </select>
      </label>
      <label className="classics-watch-race">Race<br />
        <select value={race} onChange={(e) => setRace(e.target.value)} disabled={!races || !races.length}>
          {(races || []).map((r, i) => <option key={`${r.kind}-${r.race_index ?? r.exhibition}-${i}`} value={String(i)}>{r.race_name}</option>)}
        </select>
      </label>
      <button className="cta" disabled={!chosen} onClick={() => chosen && onOpen(chosen)}>WATCH</button>
    </div>
  );
}

function ClassicRaces() {
  const { data, error, loading, refetch } = useApiData(() => api.historyClassics(), []);
  const series = useSeriesInfo();
  const { openDriver, Modals } = useNameCardModals();
  const [open, setOpen] = useState(null);
  const [spoilers, setSpoilersState] = useState(classicsSpoilersShown);
  const setSpoilers = (on) => { classicsSpoilersShown = on; setSpoilersState(on); };
  const seriesName = (key) => series.name(key);
  const openItem = (item) => { setOpen(item); window.scrollTo(0, 0); };

  if (open) {
    const close = () => setOpen(null);
    return (
      <div>
        <div className="cta-row" style={{ marginTop: 0 }}>
          <button className="cta secondary" onClick={close}>BACK TO CLASSICS</button>
        </div>
        {open.kind === 'cup' && (
          <RaceResultSummary raceIndex={open.race_index} year={open.year} defaultShowFull watch onClose={close} />
        )}
        {open.kind === 'lower' && (
          <LowerRaceResultBox series={open.series} year={open.year} raceIndex={open.race_index}
            openDriver={openDriver} defaultShowFull openEvents onClose={close} />
        )}
        {open.kind === 'exhibition' && (
          <ExhibitionResultsModal kind={open.exhibition} year={open.year} autoEventsSection={open.section}
            openDriver={openDriver} onClose={close} />
        )}
        <Modals />
      </div>
    );
  }

  return (
    <div className="box">
      <div className="classics-head">
        <div className="box-title classics-title">CLASSIC RACES</div>
        <button className="year-sort-btn" onClick={() => setSpoilers(!spoilers)}>{spoilers ? 'Hide Spoilers' : 'Show Spoilers'}</button>
      </div>
      {loading && <Loading />}
      <ErrorBox error={error} onRetry={refetch} />
      {data && data.sections.map((section) => (
        <div key={section.key} className="classics-section">
          <div className="section-heading">{section.title.toUpperCase()}</div>
          {section.items.length === 0
            ? <p className="muted" style={{ marginTop: 0 }}>No races here yet.</p>
            : (
              <div className="classics-row">
                {section.items.map((item) => (
                  <ClassicTile key={`${item.series}-${item.year}-${item.race_index}`} item={item} seriesName={seriesName} onOpen={openItem} spoilers={spoilers} />
                ))}
              </div>
            )}
        </div>
      ))}
      <div className="classics-section">
        <div className="section-heading">WATCH A RACE</div>
        <ClassicsWatchPicker onOpen={openItem} seriesName={seriesName} />
      </div>
      <Modals />
    </div>
  );
}

// NASCAR Classics: races to watch again, and each season's documentary
// (documentary: the year to open it on).
function NascarClassics({ documentary = null, film = null }) {
  const [tab, setTab] = useState(film ? 'Driver Documentaries' : documentary ? 'Season Documentaries' : 'Classic Races');
  return (
    <div>
      <div className="nav-row">
        {['Classic Races', 'Season Documentaries', 'Driver Documentaries'].map((t) => (
          <button key={t} type="button" className={`nav-btn${tab === t ? ' active' : ''}`} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === 'Classic Races' ? <ClassicRaces /> : tab === 'Driver Documentaries' ? <DriverDocumentaries start={film} /> : <Documentaries start={documentary} />}
    </div>
  );
}

const TABS = {
  'NASCAR History': SeriesHistory,
  'Driver Lookup': DriverLookup,
  'Compare Drivers': CompareDrivers,
  'Team Lookup': TeamLookup,
  'Race Winners': RaceWinnerLookup,
  'Manufacturers': ManufacturerHistory,
  'Track History': TrackHistory,
  'Silly Seasons': SeasonRecapLookup,
  'All-Time Records': AllTimeRecords,
  'Misc. Stats': MiscStats,
  'NASCAR Classics': NascarClassics,
  'Hall of Fame': HallOfFame,
};

export default function HistoryPage() {
  const [params] = useSearchParams();
  const compare = params.get('compare');   // (COMPARE on a driver's pop-up)
  const [tab, setTab] = useState(compare ? 'Compare Drivers' : params.get('documentary') || params.get('film') ? 'NASCAR Classics' : 'NASCAR History');
  useEffect(() => { if (compare) setTab('Compare Drivers'); }, [params]);
  const Component = TABS[tab];

  return (
    <div>
      <div className="nav-row">
        {Object.keys(TABS).map((t) => (
          <button
            key={t}
            className={`nav-btn${tab === t ? ' active' : ''}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
      <Component {...(tab === 'Compare Drivers' ? { start: compare, key: `${compare}|${params.get('t')}` } : tab === 'NASCAR Classics' ? { documentary: Number(params.get('documentary')) || null, film: params.get('film') } : {})} />
    </div>
  );
}
