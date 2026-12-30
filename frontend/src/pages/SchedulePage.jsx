import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import RaceResultSummary, { RaceEventsModal } from '../components/RaceResultSummary';
import NumberBadge from '../components/NumberBadge';
import { LowerSeriesResultView } from './RaceWeekendPage';
import { SpecialEventResultsModal } from '../components/SpecialEvents';
import StartingLineupButton from '../components/StartingLineup';
import SortTable from '../components/SortTable';

function ClashResultsSummary({ onClose }) {
  const { data, error, loading, refetch } = useApiData(() => api.clashResults(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [showEvents, setShowEvents] = useState(false);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  const hasStatus = data.results.some((r) => r.status);

  return (
    <div className="box">
      <div className="box-title">THE CLASH — RESULTS</div>
      {(data.race_events || []).length > 0 && (
        <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
          <button className="cta secondary" onClick={() => setShowEvents(true)}>RACE EVENTS</button>
          <StartingLineupButton title="THE CLASH" rows={data.results} />
        </div>
      )}
      {showEvents && (
        <RaceEventsModal title="THE CLASH" trackType={data.track_type} events={data.race_events} rows={data.results} scheduledLaps={data.laps} onClose={() => setShowEvents(false)} />
      )}
      <div className="table-scroll">
        <SortTable>
          <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th>{hasStatus && <th>Status</th>}</tr></thead>
          <tbody>
            {data.results.map((r) => (
              <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                <td className="pos-num">{r.position}</td>
                <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                {hasStatus && <td className="muted">{r.status || '—'}</td>}
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      <div className="cta-row">
        {onClose && <button className="cta secondary" onClick={onClose}>CLOSE</button>}
      </div>
      <Modals />
    </div>
  );
}

/**
 * Pop-up listing every league-history winner of one race (matched by race
 * name within a series), newest first.
 */
function PastWinnersModal({ series, raceName, onClose, onOpenDriver, onOpenTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.racePastWinners(series, raceName), [series, raceName]);
  const handleOverlayClick = (e) => { if (e.target === e.currentTarget) onClose(); };
  const winners = data?.winners || [];
  const showTeam = winners.some((w) => w.team);
  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div className="section-heading">{raceName.toUpperCase()} — PAST WINNERS</div>
        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}
        {data && winners.length === 0 && <p className="muted">This race hasn't been won yet in this league.</p>}
        {winners.length > 0 && (
          <div className="table-scroll" style={{ maxHeight: '60vh', overflowY: 'auto' }}>
            <SortTable>
              <thead><tr><th>Year</th><th>#</th><th>Driver</th>{showTeam && <th>Team</th>}</tr></thead>
              <tbody>
                {winners.map((w, i) => (
                  <tr key={`${w.year}-${i}`}>
                    <td>{w.year}</td>
                    <td><NumberBadge number={w.number} colors={w.number_colors} driverName={w.driver} size="sm" /></td>
                    <td><DriverNameLink name={w.driver} onOpen={onOpenDriver} /></td>
                    {showTeam && <td>{w.team ? <TeamNameLink name={w.team} onOpen={onOpenTeam} /> : null}</td>}
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        )}
        <div className="cta-row">
          <button className="cta secondary" onClick={onClose}>CLOSE</button>
        </div>
      </div>
    </div>
  );
}

function RaceNameButton({ name, onOpen }) {
  return (
    <button className="driver-name-link" onClick={(e) => { e.stopPropagation(); onOpen(name); }}>{name}</button>
  );
}

function LowerSeriesSchedule({ series }) {
  const { data, error, loading, refetch } = useApiData(() => api.lowerSeriesSchedule(series), [series]);
  const [openRaceIndex, setOpenRaceIndex] = useState(null);
  const [raceResult, setRaceResult] = useState(null);
  const [resultError, setResultError] = useState(null);
  const [showOffWeeks, setShowOffWeeks] = useState(false);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [pastWinnersRace, setPastWinnersRace] = useState(null);
  const [conference, setConference] = useState('All');
  const seriesLabel = useSeriesInfo().name(series);

  const handleOpenRace = async (raceIndex) => {
    setOpenRaceIndex(raceIndex);
    setRaceResult(null);
    setResultError(null);
    try {
      const res = await api.lowerSeriesRaceResult(series, raceIndex);
      setRaceResult(res);
    } catch (err) {
      setResultError(err);
    }
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No {seriesLabel} schedule found.</EmptyState>;
  // Off weeks are hidden unless the toggle is on.
  // College Series: each race's conference, and buttons to show one.
  const conferences = [...new Set(data.map((race) => race.conference).filter(Boolean))];
  const rows = (showOffWeeks ? data : data.filter((race) => !race.off_week))
    .filter((race) => conference === 'All' || race.conference === conference);

  return (
    <div>
      {openRaceIndex !== null && (
        <div className="box">
          <div className="box-title">{seriesLabel.toUpperCase()} — RESULTS</div>
          <ErrorBox error={resultError} />
          {!raceResult && !resultError && <Loading />}
          {raceResult && <LowerSeriesResultView key={`${raceResult.year}-${raceResult.race_number}`} result={raceResult} openDriver={openDriver} />}
          <div className="cta-row" style={{ marginTop: '0.625rem' }}>
            <button className="cta secondary" onClick={() => setOpenRaceIndex(null)}>CLOSE</button>
          </div>
        </div>
      )}
      {conferences.length > 0 && (
        <div className="year-sort-row" style={{ gap: '0.375rem' }}>
          {['All', ...conferences].map((c) => (
            <button key={c} className={`year-sort-btn${conference === c ? ' active' : ''}`} onClick={() => setConference(c)}>{c}</button>
          ))}
        </div>
      )}
      {data.some((race) => race.off_week) && (
      <div className="year-sort-row">
        <button className="year-sort-btn" onClick={() => setShowOffWeeks((v) => !v)}>
          {showOffWeeks ? 'Hide off weeks' : 'Show off weeks'}
        </button>
      </div>
      )}
      <div className="table-scroll">
        <SortTable className="schedule-table">
          <ScheduleColumns conference={conferences.length > 0} />
          <thead>
            <tr><th>#</th><th>Race</th>{conferences.length > 0 && <th>Conference</th>}<th>Laps/Miles</th><th>Status</th></tr>
          </thead>
          <tbody>
            {rows.map((race) => (
              <tr
                key={race.race_index}
                className={`${race.is_next ? 'lead-row' : ''} ${race.completed ? 'clickable-row' : ''}`}
                style={{ opacity: race.off_week ? 0.5 : 1 }}
                onClick={() => race.completed && handleOpenRace(race.race_index)}
              >
                <td className="pos-num">{race.race_number ?? '—'}</td>
                <td>
                  {race.off_week ? (race.race_name || race.name) : <RaceNameButton name={race.race_name || race.name} onOpen={setPastWinnersRace} />}
                  {race.race_name && (
                    <div className="muted" style={{ fontSize: '0.85em' }}>
                      {race.name}
                      {/* International / player-made series: the Cup weekend it runs on. */}
                      {race.week != null && ` · Week ${race.week}`}
                    </div>
                  )}
                </td>
                {conferences.length > 0 && <td>{race.conference === 'Playoffs' ? <span className="gold">Playoffs</span> : race.conference}</td>}
                <td>{lapsMiles(race)}</td>
                <td>
                  {race.off_week
                    ? <span className="muted">{seriesLabel} off this week</span>
                    : race.completed
                      ? (
                        <span onClick={(e) => e.stopPropagation()}>
                          Winner: <NumberBadge number={race.winner_number} colors={race.winner_number_colors} driverName={race.winner_name} size="sm" /> <DriverNameLink name={race.winner_name} onOpen={openDriver} />
                        </span>
                      )
                      : race.is_next
                        ? <span className="tag win">NEXT RACE</span>
                        : <span className="muted">Not run</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
      {pastWinnersRace && (
        <PastWinnersModal series={series} raceName={pastWinnersRace} onClose={() => setPastWinnersRace(null)} onOpenDriver={openDriver} onOpenTeam={openTeam} />
      )}
      <Modals />
    </div>
  );
}

// Same column widths on all three series' schedules.
function ScheduleColumns({ conference = false }) {
  return (
    <colgroup>
      <col className="sched-col-num" />
      <col className="sched-col-race" />
      {conference && <col style={{ width: '8rem' }} />}
      <col className="sched-col-laps" />
      <col className="sched-col-status" />
    </colgroup>
  );
}

// "200/500" -- a race's scheduled laps and miles.
function lapsMiles(race) {
  if (race.laps == null) return <span className="muted">—</span>;
  return race.miles != null ? `${race.laps}/${race.miles}` : `${race.laps}`;
}

// The track, muted under the race name (same as the National/Truck tables).
function TrackLine({ track, name }) {
  if (!track || track === name) return null;
  return <div className="muted" style={{ fontSize: '0.85em' }}>{track}</div>;
}

// Every week of the season, one row each, with what each series runs that
// week (the race name, or — on an off week). The exhibition weeks have only
// the Cup race.
function ScheduleGrid({ rows, lower, seriesName }) {
  return (
    <div className="table-scroll">
      <SortTable className="schedule-grid">
        <thead>
          <tr>
            <th>Week</th>
            <th>{seriesName('cup')}</th>
            {lower.map((key) => <th key={key}>{seriesName(key)}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((race, idx) => (
            <tr key={idx} className={race.is_next ? 'lead-row' : ''}>
              <td className="pos-num">{race.race_number ?? '—'}</td>
              <td>{race.name}</td>
              {lower.map((key) => {
                const name = race.lower_series?.[key];
                return <td key={key} className={name ? '' : 'muted'}>{name || '—'}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </SortTable>
    </div>
  );
}

export default function SchedulePage() {
  const { data, error, loading, refetch } = useApiData(() => api.schedule(), []);
  const [openRaceIndex, setOpenRaceIndex] = useState(null);
  const [showClash, setShowClash] = useState(false);
  const [showSpecial, setShowSpecial] = useState(null);
  const [seriesTab, setSeriesTab] = useState('cup');
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [pastWinnersRace, setPastWinnersRace] = useState(null);

  const series = useSeriesInfo();
  const seriesToggle = (
    <div className="nav-row" style={{ marginBottom: '0.75rem' }}>
      {['cup', ...series.lower].map((key) => (
        <button key={key} className={`nav-btn${seriesTab === key ? ' active' : ''}`} onClick={() => setSeriesTab(key)}>{series.name(key)}</button>
      ))}
      <button className={`nav-btn${seriesTab === 'grid' ? ' active' : ''}`} onClick={() => setSeriesTab('grid')}>Schedule Grid</button>
    </div>
  );

  if (seriesTab === 'grid') {
    return (
      <div>
        {seriesToggle}
        <div className="box">
          <div className="box-title">SCHEDULE GRID</div>
          {loading && <Loading />}
          <ErrorBox error={error} onRetry={refetch} />
          {data && <ScheduleGrid rows={data} lower={series.lower} seriesName={series.name} />}
        </div>
      </div>
    );
  }

  if (seriesTab !== 'cup' && series.lower.includes(seriesTab)) {
    return (
      <div>
        {seriesToggle}
        <div className="box">
          <div className="box-title">SCHEDULE / RESULTS</div>
          <LowerSeriesSchedule series={seriesTab} />
        </div>
      </div>
    );
  }

  if (loading) return <div>{seriesToggle}<Loading /></div>;
  if (error) return <div>{seriesToggle}<ErrorBox error={error} onRetry={refetch} /></div>;
  if (!data || data.length === 0) return <div>{seriesToggle}<EmptyState>No schedule found.</EmptyState></div>;

  return (
    <div>
      {seriesToggle}
      {openRaceIndex !== null && (
        <RaceResultSummary raceIndex={openRaceIndex} onClose={() => setOpenRaceIndex(null)} />
      )}
      {showClash && (
        <ClashResultsSummary onClose={() => setShowClash(false)} />
      )}
      {showSpecial && (
        <SpecialEventResultsModal eventKey={showSpecial.key} year={showSpecial.year} onClose={() => setShowSpecial(null)} openDriver={openDriver} />
      )}
      <div className="box">
        <div className="box-title">SCHEDULE / RESULTS</div>
        <div className="table-scroll">
          <SortTable className="schedule-table">
            <ScheduleColumns />
            <thead>
              <tr><th>#</th><th>Race</th><th>Laps/Miles</th><th>Status</th></tr>
            </thead>
            <tbody>
              {data.map((race, idx) => {
                if (race.is_clash) {
                  return (
                    <tr
                      key="clash"
                      className={`${race.is_next ? 'lead-row' : ''} ${race.completed ? 'clickable-row' : ''}`}
                      style={{ opacity: race.completed || race.is_next ? 1 : 0.5 }}
                      onClick={() => race.completed && setShowClash(true)}
                    >
                      <td className="pos-num">—</td>
                      <td>
                        <span style={{ color: race.is_next ? 'var(--gold)' : undefined }}>{race.name}</span>
                        <TrackLine track={race.track} name={race.name} />
                      </td>
                      <td>{lapsMiles(race)}</td>
                      <td>
                        {race.completed
                          ? <span onClick={(e) => e.stopPropagation()}>Winner: <NumberBadge number={race.winner_number} colors={race.winner_number_colors} driverName={race.winner_name} size="sm" /> <DriverNameLink name={race.winner_name} onOpen={openDriver} /></span>
                          : race.is_next
                            ? <Link to="/race-weekend" className="tag win" style={{ textDecoration: 'none' }}>THIS WEEK</Link>
                            : <span className="muted">Not run</span>
                        }
                      </td>
                    </tr>
                  );
                }
                if (race.is_special) {
                  return (
                    <tr key={`special-${race.is_special}`}
                      className={race.completed ? 'clickable-row' : ''}
                      style={{ opacity: race.completed ? 1 : 0.5 }}
                      onClick={() => race.completed && setShowSpecial({ key: race.is_special, year: race.year })}>
                      <td className="pos-num">◆</td>
                      <td>
                        <span>{race.name}</span>
                        <TrackLine track={race.track} name={race.name} />
                      </td>
                      <td>{race.laps ? `${race.laps} laps` : '—'}</td>
                      <td>
                        {race.completed
                          ? <span onClick={(e) => e.stopPropagation()}>Winner: <NumberBadge number={race.winner_number} colors={race.winner_number_colors} driverName={race.winner_name} size="sm" /> <DriverNameLink name={race.winner_name} onOpen={openDriver} /></span>
                          : <span className="muted">Not run</span>}
                      </td>
                    </tr>
                  );
                }
                if (race.is_allstar) {
                  return (
                    <tr
                      key="allstar"
                      className={`${race.is_next ? 'lead-row' : ''} ${race.completed ? 'clickable-row' : ''}`}
                      style={{ opacity: race.completed || race.is_next ? 1 : 0.5 }}
                    >
                      <td className="pos-num">★</td>
                      <td>
                        {race.completed
                          ? <Link to="/allstar" style={{ textDecoration: 'none', color: 'var(--gold)' }}>{race.name}</Link>
                          : <span style={{ color: race.is_next ? 'var(--gold)' : undefined }}>{race.name}</span>
                        }
                        <TrackLine track={race.track} name={race.name} />
                      </td>
                      <td>{lapsMiles(race)}</td>
                      <td>
                        {race.completed
                          ? <span>Winner: <NumberBadge number={race.winner_number} colors={race.winner_number_colors} driverName={race.winner_name} size="sm" /> <DriverNameLink name={race.winner_name} onOpen={openDriver} /></span>
                          : race.is_next
                            ? <Link to="/race-weekend" className="tag win" style={{ textDecoration: 'none' }}>THIS WEEK</Link>
                            : <span className="muted">Not run</span>
                        }
                      </td>
                    </tr>
                  );
                }
                return (
                  <tr
                    key={race.race_number}
                    className={`${race.is_next ? 'lead-row' : ''} ${race.completed ? 'clickable-row' : ''}`}
                    onClick={() => race.completed && setOpenRaceIndex(race.race_number - 1)}
                  >
                    <td className="pos-num">{race.race_number}</td>
                    <td>
                      <RaceNameButton name={race.name} onOpen={setPastWinnersRace} />
                      <TrackLine track={race.track} name={race.name} />
                    </td>
                    <td>{lapsMiles(race)}</td>
                    <td>
                      {race.completed
                        ? (
                          <span onClick={(e) => e.stopPropagation()}>
                            Winner: <NumberBadge number={race.winner_number} colors={race.winner_number_colors} driverName={race.winner_name} size="sm" /> <DriverNameLink name={race.winner_name} onOpen={openDriver} />
                          </span>
                        )
                        : race.is_next
                          ? <span className="tag win">NEXT RACE</span>
                          : <span className="muted">Not run</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </SortTable>
        </div>
        {pastWinnersRace && (
          <PastWinnersModal series="cup" raceName={pastWinnersRace} onClose={() => setPastWinnersRace(null)} onOpenDriver={openDriver} onOpenTeam={openTeam} />
        )}
        <Modals />
      </div>
    </div>
  );
}
