import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import HofVoteModal from '../../components/HofVoteModal';
import NumberBadge from '../../components/NumberBadge';
import SortTable from '../../components/SortTable';
import CrewChiefLink from '../../components/CrewChiefs';

const ChiefTag = () => <span className="muted" style={{ fontSize: '0.85em' }}> (Crew Chief)</span>;

function Plaque({ entry, knownNames, openDriver, openTeam }) {
  const bio = entry.biography || {};
  const teams = Array.isArray(bio.teams) ? bio.teams : [];
  const accomplishments = Array.isArray(bio.accomplishments) ? bio.accomplishments : [];
  const hasDriverPage = knownNames.has(entry.driver);

  return (
    <div style={{
      background: 'var(--panel)',
      border: '1px solid var(--gold-dim)',
      borderRadius: '0.6rem',
      padding: '1.5rem',
      marginBottom: '1.5rem',
    }}>
      {/* Name banner */}
      <div className="hof-name-banner" style={{
        background: 'var(--gold)',
        color: '#1a1408',
        fontFamily: 'var(--font-pixel)',
        fontWeight: 700,
        fontSize: '1.5rem',
        letterSpacing: '0.05em',
        textAlign: 'center',
        padding: '10px 16px',
        borderRadius: '0.35em',
        marginBottom: '1rem',
      }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.6rem', justifyContent: 'center' }}>
          <NumberBadge number={entry.number} colors={entry.number_colors} driverName={entry.driver} />
          {entry.chief ? <CrewChiefLink chief={entry.chief} onOpenDriver={openDriver} onOpenTeam={openTeam} />
            : hasDriverPage ? <DriverNameLink name={entry.driver} onOpen={openDriver} /> : entry.driver}
        </span>
      </div>
      {entry.chief && <div className="muted" style={{ textAlign: 'center', margin: '-0.4rem 0 0.8rem' }}>Crew Chief</div>}

      {/* Stats row */}
      {(bio.starts || bio.wins || bio.titles !== undefined) && (
        <div style={{ display: 'flex', gap: '1.25rem', justifyContent: 'center', flexWrap: 'wrap', marginBottom: '1rem' }}>
          {bio.starts > 0 && <div style={{ textAlign: 'center' }}>
            <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '1.3rem', fontWeight: 700 }}>{bio.starts.toLocaleString()}</div>
            <div style={{ color: 'var(--blue-text)', fontSize: '0.85rem' }}>Starts</div>
          </div>}
          {bio.wins > 0 && <div style={{ textAlign: 'center' }}>
            <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '1.3rem', fontWeight: 700 }}>{bio.wins}</div>
            <div style={{ color: 'var(--blue-text)', fontSize: '0.85rem' }}>Wins</div>
          </div>}
          {bio.top10 > 0 && <div style={{ textAlign: 'center' }}>
            <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '1.3rem', fontWeight: 700 }}>{bio.top10}</div>
            <div style={{ color: 'var(--blue-text)', fontSize: '0.85rem' }}>Top-10s</div>
          </div>}
          {bio.titles > 0 && <div style={{ textAlign: 'center' }}>
            <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '1.3rem', fontWeight: 700 }}>{bio.titles}</div>
            <div style={{ color: 'var(--blue-text)', fontSize: '0.85rem' }}>Championships</div>
          </div>}
        </div>
      )}

      <div style={{ height: '0.0625rem', background: 'var(--gold-dim)', margin: '12px 0' }} />

      {/* Teams */}
      {teams.length > 0 && (
        <div style={{ marginBottom: '0.875rem' }}>
          <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '0.9rem', marginBottom: '0.5rem', letterSpacing: 1 }}>CAREER</div>
          {teams.filter(t => Array.isArray(t) && t.length === 2).map(([team, years], i) => (
            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 0', borderBottom: '1px solid var(--panel-light)', fontSize: '0.9rem' }}>
              <span>{team}</span>
              <span style={{ color: 'var(--blue-text)' }}>{years}</span>
            </div>
          ))}
        </div>
      )}

      {/* Accomplishments */}
      {accomplishments.length > 0 && (
        <div>
          <div style={{ color: 'var(--gold)', fontFamily: 'var(--font-pixel)', fontSize: '0.9rem', marginBottom: '0.5rem', letterSpacing: 1 }}>ACCOMPLISHMENTS</div>
          {accomplishments.map((a, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', padding: '3px 0', fontSize: '0.9rem', lineHeight: 1.4 }}>
              <span style={{ color: 'var(--gold)', flexShrink: 0 }}>★</span>
              <span>{a}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function HallOfFame() {
  const { data, error, loading } = useApiData(() => api.historyHallOfFame(), []);
  const { data: knownNamesList } = useApiData(() => api.knownDriverNames(), []);
  const { data: voteAvailable, refetch: refetchVoteAvailable } = useApiData(() => api.hofVoteAvailable(), []);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  const [selectedYear, setSelectedYear] = useState(null);
  const [voteOpen, setVoteOpen] = useState(false);

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;

  const canVote = voteAvailable && voteAvailable.available;
  const voteSection = canVote && (
    <div className="box" style={{ marginBottom: '1.25rem' }}>
      <p className="muted" style={{ marginTop: 0, marginBottom: '0.625rem' }}>
        You can vote for this year's Hall of Fame class any time before the All-Star race.
      </p>
      <div className="cta-row">
        <button className="cta" onClick={() => setVoteOpen(true)}>VOTE FOR HALL OF FAME</button>
      </div>
    </div>
  );

  if (!data || data.length === 0) return (
    <div className="box">
      <div className="box-title">HALL OF FAME</div>
      {voteSection}
      <EmptyState>No inductees yet.</EmptyState>
      <HofVoteModal open={voteOpen} onClose={() => { setVoteOpen(false); refetchVoteAvailable(); }} />
    </div>
  );

  const knownNames = new Set(knownNamesList || []);
  const years = data.map(c => c.year).sort((a, b) => b - a);
  // selectedYear: a class year, or 'all' for every Hall of Famer in one table.
  const showAll = selectedYear === 'all';
  const activeYear = showAll ? null : (selectedYear ?? years[0]);
  const activeClass = showAll ? null : data.find(c => c.year === activeYear);
  const allInductees = data
    .flatMap((c) => c.inductees.map((entry) => ({ ...entry, classYear: c.year })))
    .sort((a, b) => b.classYear - a.classYear || a.driver.localeCompare(b.driver));

  return (
    <div className="box">
      <div className="box-title">HALL OF FAME</div>
      {voteSection}

      {/* Year selector */}
      <label style={{ display: 'block', marginBottom: '1.25rem' }}>
        <span className="muted" style={{ display: 'block', fontSize: '0.85rem', marginBottom: '0.25rem' }}>Induction Class</span>
        <select value={showAll ? 'all' : activeYear} onChange={(e) => setSelectedYear(e.target.value === 'all' ? 'all' : Number(e.target.value))} style={{ width: '100%' }}>
          <option value="all">All Hall of Famers</option>
          {years.map(y => (
            <option key={y} value={y}>Class of {y}</option>
          ))}
        </select>
      </label>

      {showAll && (
        <div className="table-scroll">
          <SortTable>
            <thead>
              <tr>
                <th>#</th><th>Name</th><th>Class</th>
                <th>Cup Wins</th><th>Cup Titles</th><th>NNS Wins</th><th>NNS Titles</th>
                <th>NTS Wins</th><th>NTS Titles</th><th>ARCA Wins</th><th>ARCA Titles</th>
              </tr>
            </thead>
            <tbody>
              {allInductees.map((entry) => {
                const st = entry.series_stats || {};
                return (
                  <tr key={`${entry.classYear}-${entry.driver}`}>
                    <td><NumberBadge number={entry.number} colors={entry.number_colors} driverName={entry.driver} size="sm" /></td>
                    <td>{entry.chief ? <><CrewChiefLink chief={entry.chief} onOpenDriver={openDriver} onOpenTeam={openTeam} /><ChiefTag /></>
                      : knownNames.has(entry.driver) ? <DriverNameLink name={entry.driver} onOpen={openDriver} /> : entry.driver}</td>
                    <td>
                      <button className="driver-name-link" onClick={() => setSelectedYear(entry.classYear)}>{entry.classYear}</button>
                    </td>
                    <td>{st.cup_wins || 0}</td>
                    <td>{st.cup_titles || 0}</td>
                    <td>{st.nns_wins || 0}</td>
                    <td>{st.nns_titles || 0}</td>
                    <td>{st.nts_wins || 0}</td>
                    <td>{st.nts_titles || 0}</td>
                    <td>{st.arca_wins || 0}</td>
                    <td>{st.arca_titles || 0}</td>
                  </tr>
                );
              })}
            </tbody>
          </SortTable>
        </div>
      )}

      {activeClass && (
        <div>
          <div style={{
            fontFamily: 'var(--font-pixel)',
            fontSize: '1.4rem',
            color: 'var(--gold)',
            textAlign: 'center',
            marginBottom: '1.25rem',
            letterSpacing: 2,
          }}>
            CLASS OF {activeYear}
          </div>
          {activeClass.inductees.map(entry => (
            <Plaque key={entry.driver} entry={entry} knownNames={knownNames} openDriver={openDriver} openTeam={openTeam} />
          ))}
        </div>
      )}
      <Modals />
      <HofVoteModal open={voteOpen} onClose={() => { setVoteOpen(false); refetchVoteAvailable(); }} />
    </div>
  );
}
