import { CrewChiefsTab } from '../components/CrewChiefs';
import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData, useSeriesInfo } from '../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { useNameCardModals } from '../components/useNameCardModals';
import NumberBadge from '../components/NumberBadge';
import StarRating from '../components/StarRating';
import { hasCarNumber } from '../format';
import { ManufacturerNameLink } from '../components/ManufacturerCardModal';
import SortTable from '../components/SortTable';

const TABS = ['Teams', 'Drivers', 'Crew Chiefs', 'Manufacturers', 'Ratings', 'Prospects', 'Free Agents'];

function TeamsTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.teams(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No teams found.</EmptyState>;

  return (
    <div>
      {data.map((team) => (
        <div className="box" key={team.name}>
          <div className="box-title">
            <TeamNameLink name={team.name} onOpen={openTeam} />
          </div>
          <p className="muted" style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', flexWrap: 'wrap' }}>
            <ManufacturerNameLink name={team.manufacturer} /> &middot; Car Rating: <StarRating value={team.car_rating} /> &middot; Team Strength: <StarRating value={team.rating} />
          </p>
          <div className="table-scroll">
            <SortTable>
              <thead>
                <tr><th>#</th><th>Driver</th><th>Status</th><th>Skill</th><th>Age</th></tr>
              </thead>
              <tbody>
                {team.seats.map((seat) => (
                  <tr key={seat.number}>
                    <td><NumberBadge number={seat.number} colors={seat.number_colors} driverName={seat.driver} size="sm" /></td>
                    <td>
                      {seat.driver
                        ? <DriverNameLink name={seat.driver} onOpen={openDriver} />
                        : <span className="muted">Open</span>}
                    </td>
                    <td><span className="tag">{seat.status}</span></td>
                    <td>{seat.skill !== null && seat.skill !== undefined ? <StarRating value={seat.skill} /> : '—'}</td>
                    <td>{seat.age ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      ))}
    </div>
  );
}

function DriverSeriesTable({ title, rows, lower, openDriver, openTeam, numbersPending }) {
  const college = rows.some((d) => d.college);
  return (
    <div className="box">
      <div className="box-title">{title} ({rows.length})</div>
      {numbersPending && (
        <p className="muted" style={{ marginTop: 0 }}>Drivers without a number yet get one at the series' next race.</p>
      )}
      {rows.length === 0 ? (
        <p className="muted">No full-time drivers this season.</p>
      ) : (
        <div className="table-scroll">
          <SortTable>
            <thead>
              <tr><th>#</th><th>Driver</th><th>{college ? 'College' : (lower ? 'Make' : 'Team')}</th><th>OVR</th><th>Age</th><th>Career Wins</th></tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.name}>
                  <td>{hasCarNumber(d.number) ? <NumberBadge number={d.number} colors={d.number_colors} driverName={d.name} size="sm" /> : '—'}</td>
                  <td>
                    <DriverNameLink name={d.name} onOpen={openDriver} />
                    {d.part_time && (
                      <span title="Races part-time" aria-label="Part-time" role="img"
                        style={{ display: 'inline-block', width: '0.55rem', height: '0.55rem', borderRadius: '50%', background: 'var(--yellow)', marginLeft: '0.4rem', verticalAlign: 'middle' }} />
                    )}
                  </td>
                  <td>{college ? d.college : lower ? <ManufacturerNameLink name={d.make} /> : <TeamNameLink name={d.team} onOpen={openTeam} />}</td>
                  <td><StarRating value={d.rating} /></td>
                  <td>{d.age}</td>
                  <td>{d.career_wins}</td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      )}
    </div>
  );
}

function DriversTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.drivers(), []);
  const series = useSeriesInfo();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return <EmptyState>No drivers found.</EmptyState>;

  return (
    <div>
      <DriverSeriesTable title={`${series.name('cup').toUpperCase()} DRIVERS`} rows={data.cup || []} openDriver={openDriver} openTeam={openTeam} />
      {series.lower.map((key) => (
        <DriverSeriesTable key={key} title={`${series.name(key).toUpperCase()} DRIVERS`} rows={data[key] || []} lower openDriver={openDriver}
          numbersPending={!series.ownCars(key) && (data[key] || []).length > 0 && !data[`${key}_numbers_set`]} />
      ))}
    </div>
  );
}

const RATING_TYPES = [
  { key: 'skill', label: 'Overall' },
  { key: 'intermediate', label: 'Intermediate' },
  { key: 'short_track', label: 'Short Track' },
  { key: 'superspeedway', label: 'Superspeedway' },
  { key: 'road_course', label: 'Road Course' },
];

function RatingsTab({ openDriver, openTeam }) {
  const [ratingKey, setRatingKey] = useState('skill');
  const { data, error, loading, refetch } = useApiData(() => api.ratingsByType(ratingKey), [ratingKey]);

  return (
    <div className="box">
      <div className="box-title">RATINGS</div>
      <div className="search-row">
        {RATING_TYPES.map((rt) => (
          <button
            key={rt.key}
            className={`cta ${ratingKey === rt.key ? '' : 'secondary'}`}
            onClick={() => setRatingKey(rt.key)}
          >
            {rt.label.toUpperCase()}
          </button>
        ))}
      </div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {data && (
        <div className="table-scroll">
          <SortTable>
            <thead>
              <tr><th>Pos</th><th>#</th><th>Driver</th><th>{data.title}</th><th>Team</th></tr>
            </thead>
            <tbody>
              {data.rows.map((row, idx) => (
                <tr key={row.driver}>
                  <td className="pos-num">{idx + 1}</td>
                  <td>{row.team !== 'Free Agent' ? <NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" /> : '—'}</td>
                  <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                  <td><StarRating value={row.rating} /></td>
                  <td><TeamNameLink name={row.team} onOpen={openTeam} /></td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      )}
    </div>
  );
}

function ProspectsTab({ openDriver, openTeam }) {
  const { data, error, loading, refetch } = useApiData(() => api.prospects(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No prospects currently available.</EmptyState>;

  return (
    <div className="box">
      <div className="box-title">PROSPECTS</div>
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>Name</th><th>OVR</th><th>Age</th><th>Team</th><th>Series</th><th>INT</th><th>ST</th><th>SS</th><th>RC</th></tr>
          </thead>
          <tbody>
            {data.map((p) => (
              <tr key={p.name}>
                <td><DriverNameLink name={p.name} onOpen={openDriver} /></td>
                <td><StarRating value={p.skill} /></td>
                <td>{p.age}</td>
                <td>{p.team ? <TeamNameLink name={p.team} onOpen={openTeam} /> : 'None'}</td>
                <td><span className="tag">{p.series}</span></td>
                <td><StarRating value={p.intermediate} /></td>
                <td><StarRating value={p.short_track} /></td>
                <td><StarRating value={p.superspeedway} /></td>
                <td><StarRating value={p.road_course} /></td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

function FreeAgentsTab({ openDriver }) {
  const { data, error, loading, refetch } = useApiData(() => api.freeAgents(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data || data.length === 0) return <EmptyState>No free agents currently available.</EmptyState>;

  return (
    <div className="box">
      <div className="box-title">FREE AGENTS</div>
      <div className="table-scroll">
        <SortTable>
          <thead>
            <tr><th>Name</th><th>OVR</th><th>Age</th><th>Manufacturer</th><th>Series</th><th>Career Wins</th><th>Starts</th></tr>
          </thead>
          <tbody>
            {data.map((fa) => (
              <tr key={fa.name}>
                <td><DriverNameLink name={fa.name} onOpen={openDriver} /></td>
                <td><StarRating value={fa.rating} /></td>
                <td>{fa.age}</td>
                <td><ManufacturerNameLink name={fa.manufacturer} /></td>
                <td><span className="tag">{fa.series}</span></td>
                <td>{fa.wins}</td>
                <td>{fa.starts}</td>
              </tr>
            ))}
          </tbody>
        </SortTable>
      </div>
    </div>
  );
}

function ManufacturersTab({ openDriver, openTeam, openManufacturer }) {
  const { data, error, loading } = useApiData(() => api.manufacturers(), []);
  const { data: commissionerStatus } = useApiData(() => api.commissionerStatus(), []);
  const charterSystemEnabled = commissionerStatus?.charter_system_enabled !== false;
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data || Object.keys(data).length === 0) return <EmptyState>No manufacturer data.</EmptyState>;
  return (
    <div>
      {Object.entries(data).map(([make, teams]) => (
        <div className="box" key={make}>
          <button className="box-title" onClick={() => openManufacturer(make)}>
            {make}
          </button>
          <div className="table-scroll">
          <SortTable>
            <thead><tr><th>#</th><th>Driver</th><th>Team</th><th>Status</th></tr></thead>
            <tbody>
              {teams.flatMap(t => t.cars.map((car, i) => (
                <tr key={`${t.team}-${car.number}`}>
                  <td className="pos-num"><NumberBadge number={car.number} colors={car.number_colors} driverName={car.driver} size="sm" /></td>
                  <td><DriverNameLink name={car.driver} onOpen={openDriver} /></td>
                  <td><TeamNameLink name={t.team} onOpen={openTeam} /></td>
                  <td className="muted">
                    {charterSystemEnabled
                      ? (car.chartered ? 'Chartered' : 'Open')
                      : (car.chartered || car.open_full_time ? 'Full-Time' : 'Part-Time')}
                  </td>
                </tr>
              )))}
            </tbody>
          </SortTable>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function TeamsDriversRatingsPage() {
  const [tab, setTab] = useState('Teams');
  const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();

  return (
    <div>
      <div className="nav-row">
        {TABS.map((t) => (
          <button
            key={t}
            className={`nav-btn${tab === t ? ' active' : ''}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 'Teams' && <TeamsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Drivers' && <DriversTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Crew Chiefs' && <CrewChiefsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Manufacturers' && <ManufacturersTab openDriver={openDriver} openTeam={openTeam} openManufacturer={openManufacturer} />}
      {tab === 'Ratings' && <RatingsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Prospects' && <ProspectsTab openDriver={openDriver} openTeam={openTeam} />}
      {tab === 'Free Agents' && <FreeAgentsTab openDriver={openDriver} />}
      <Modals />
    </div>
  );
}
