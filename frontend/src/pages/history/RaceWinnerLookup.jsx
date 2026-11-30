import React, { useState } from 'react';
import { api } from '../../api/client';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import RaceResultSummary from '../../components/RaceResultSummary';
import NumberBadge from '../../components/NumberBadge';
import { useYearSort, sortByYear, YearSortToggle } from '../../components/YearSort';
import { useApiData } from '../../api/useApiData';
import { LowerSeriesResultView } from '../RaceWeekendPage';

// "NNS martinsville" / "NTS 2027" search the National / Truck Series.
// A team name finds that team's Cup wins.
// Comma-separated terms narrow the results: "Corey Heim, Daytona",
// "Denny Hamlin, 2026", "NTS Justin Haley, Daytona".
const LOWER_PREFIXES = { nns: { key: 'national', label: 'National Series' }, nts: { key: 'truck', label: 'Truck Series' }, arca: { key: 'arca', label: 'ARCA Series' }, ev: { key: 'ev', label: 'EV Series' }, jr: { key: 'junior', label: 'Junior Series' }, junior: { key: 'junior', label: 'Junior Series' } };

// One National/Truck/ARCA/EV/Junior race's results (this season's, or a
// finished season's kept race), in a box with a Close button.
export function LowerRaceResultBox({ series, year, raceIndex, onClose, openDriver, defaultShowFull = false, openEvents = false }) {
  const { data, error, loading } = useApiData(() => api.lowerSeriesRaceResult(series, raceIndex, year), [series, raceIndex, year]);
  return (
    <div className="box">
      <div className="box-title">{year} — RESULTS</div>
      {loading && <Loading />}
      <ErrorBox error={error} />
      {!loading && !data && !error && <EmptyState>This race's results weren't kept.</EmptyState>}
      {data && <LowerSeriesResultView result={data} openDriver={openDriver} defaultShowFull={defaultShowFull} openEvents={openEvents} />}
      {onClose && (
        <div className="cta-row">
          <button className="cta secondary" onClick={onClose}>CLOSE</button>
        </div>
      )}
    </div>
  );
}

function WinnerCell({ number, colors, name, openDriver }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.375rem' }}>
      <NumberBadge number={number} colors={colors} driverName={name} size="sm" />
      <DriverNameLink name={name} onOpen={openDriver} />
    </span>
  );
}

// Cup Series race winners (rows from the by-track / by-driver searches).
// Clicking a row opens that race's results.
export function CupWinnersTable({ rows, openDriver, onOpenRace }) {
  const [dir, setDir] = useYearSort();
  return (
    <>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <table className="freeze-year">
          <thead>
            <tr><th>Year</th><th>Race</th><th>Winner</th><th>Pole</th></tr>
          </thead>
          <tbody>
            {sortByYear(rows, dir).map((r, idx) => (
              <tr key={idx} className="clickable-row" onClick={() => onOpenRace(r.race_number, r.year)}>
                <td>{r.year}</td>
                <td>({r.race_number}) {r.race_name}</td>
                <td onClick={(e) => e.stopPropagation()}>
                  <WinnerCell number={r.winner_number} colors={r.winner_number_colors} name={r.winner_name} openDriver={openDriver} />
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  {r.pole && r.pole !== 'N/A'
                    ? <WinnerCell number={r.pole_number} colors={r.pole_number_colors} name={r.pole} openDriver={openDriver} />
                    : r.pole}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

// National / Truck / ARCA / EV / Junior Series race winners. A race whose
// results were kept opens them when clicked.
export function LowerWinnersTable({ rows, openDriver, onOpenRace }) {
  const [dir, setDir] = useYearSort();
  return (
    <>
      <YearSortToggle dir={dir} onChange={setDir} />
      <div className="table-scroll">
        <table className="freeze-year">
          <thead>
            <tr><th>Year</th><th>Week</th><th>Race</th><th>Winner</th></tr>
          </thead>
          <tbody>
            {sortByYear(rows, dir).map((r) => (
              <tr key={`${r.year}-${r.week}`} className={r.has_result && onOpenRace ? 'clickable-row' : ''}
                onClick={() => r.has_result && onOpenRace && onOpenRace(r)}>
                <td>{r.year}</td>
                <td>{r.week}</td>
                <td>{r.race_name || r.track}</td>
                <td onClick={(e) => e.stopPropagation()}><WinnerCell number={r.number} colors={r.number_colors} name={r.driver} openDriver={openDriver} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function RaceWinnerLookup() {
  const [query, setQuery] = useState('');
  const [yearRows, setYearRows] = useState(null);
  const [searchedYear, setSearchedYear] = useState(null);
  const [trackRows, setTrackRows] = useState(null);
  const [lowerResult, setLowerResult] = useState(null); // { label, rows }
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [openRaceIndex, setOpenRaceIndex] = useState(null);
  const [openRaceYear, setOpenRaceYear] = useState(null);
  const [openLower, setOpenLower] = useState(null); // {series_key, year, race_index}
  const { openDriver, Modals } = useNameCardModals();

  const search = async () => {
    const q = query.trim();
    if (!q) return;
    setLoading(true);
    setError(null);
    setYearRows(null);
    setTrackRows(null);
    setLowerResult(null);
    setOpenRaceIndex(null);
    setOpenRaceYear(null);
    setOpenLower(null);
    try {
      const prefix = q.match(/^(nns|nts|arca|ev|jr|junior)\b\s*(.*)$/i);
      if (q.includes(',')) {
        // Several terms, all of which must match ("Corey Heim, Daytona").
        const result = await api.historyRaceWinnerMulti(q);
        if (result.series === 'cup') {
          setTrackRows(result.rows || []);
        } else {
          setLowerResult({ label: { national: 'National Series', truck: 'Truck Series', arca: 'ARCA Series', ev: 'EV Series', junior: 'Junior Series' }[result.series] || 'Truck Series', rows: result.rows || [] });
        }
      } else if (prefix) {
        const series = LOWER_PREFIXES[prefix[1].toLowerCase()];
        const rows = await api.historyRaceWinnerLower(series.key, prefix[2]);
        setLowerResult({ label: series.label, rows: rows || [] });
      } else if (/^\d+$/.test(q)) {
        const year = parseInt(q, 10);
        const result = await api.historyRaceWinnerByYear(year);
        setYearRows(result);
        setSearchedYear(year);
      } else {
        // Track, race name, driver, or team (races they won).
        const result = await api.historyRaceWinnerMulti(q);
        setTrackRows(result.rows || []);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const openRace = (raceNumber, year) => {
    setOpenRaceIndex(raceNumber - 1);
    setOpenRaceYear(year);
  };

  return (
    <div className="box">
      <div className="box-title">RACE WINNER LOOKUP</div>
      <div className="search-row">
        <input
          type="text"
          placeholder="Year, track, race, driver, or team; separate terms with commas (NNS / NTS / ARCA / EV / JR for the other series)..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button className="cta" onClick={search} disabled={loading}>SEARCH</button>
      </div>

      {loading && <Loading />}
      <ErrorBox error={error} />

      {openRaceIndex !== null && (
        <RaceResultSummary
          raceIndex={openRaceIndex}
          year={openRaceYear}
          onClose={() => { setOpenRaceIndex(null); setOpenRaceYear(null); }}
        />
      )}

      {openLower && (
        <LowerRaceResultBox series={openLower.series_key} year={openLower.year} raceIndex={openLower.race_index}
          openDriver={openDriver} onClose={() => setOpenLower(null)} />
      )}

      {yearRows && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr><th>#</th><th>Race</th><th>Winner</th><th>Pole</th><th>Most Led</th></tr>
            </thead>
            <tbody>
              {yearRows.map((r) => (
                <tr
                  key={r.is_clash ? 'clash' : r.race_number}
                  className={r.completed && !r.is_clash ? 'clickable-row' : ''}
                  onClick={() => r.completed && !r.is_clash && openRace(r.race_number, searchedYear)}
                >
                  <td className="pos-num">{r.is_clash ? '—' : r.race_number}</td>
                  <td>{r.race_name}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {r.completed
                      ? <WinnerCell number={r.winner_number} colors={r.winner_number_colors} name={r.winner_name} openDriver={openDriver} />
                      : <span className="muted">Not run</span>}
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {r.is_clash
                      ? <span className="muted">Exhibition</span>
                      : r.pole
                        ? <WinnerCell number={r.pole_number} colors={r.pole_number_colors} name={r.pole} openDriver={openDriver} />
                        : '—'}
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {!r.is_clash && r.most_laps_led_driver ? (
                      <>
                        <DriverNameLink name={r.most_laps_led_driver} onOpen={openDriver} /> ({r.most_laps_led})
                      </>
                    ) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {trackRows && trackRows.length === 0 && <EmptyState>No race winner history found for that search.</EmptyState>}
      {trackRows && trackRows.length > 0 && (
        <CupWinnersTable rows={trackRows} openDriver={openDriver} onOpenRace={openRace} />
      )}

      {lowerResult && (
        <>
          <div className="section-heading">{lowerResult.label.toUpperCase()}</div>
          {lowerResult.rows.length === 0
            ? <EmptyState>No {lowerResult.label} race winners found for that search.</EmptyState>
            : <LowerWinnersTable rows={lowerResult.rows} openDriver={openDriver} onOpenRace={(r) => { setOpenLower(r); window.scrollTo(0, 0); }} />}
        </>
      )}

      <Modals />
    </div>
  );
}
