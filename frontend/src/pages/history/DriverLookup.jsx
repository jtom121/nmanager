import React, { useState } from 'react';
import { api } from '../../api/client';
import { Loading, ErrorBox, EmptyState, LookupIndex } from '../../components/Common';
import { useApiData } from '../../api/useApiData';
import { TeamNameLink } from '../../components/TeamCardModal';
import { DriverProfileTop } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import NumberBadge from '../../components/NumberBadge';
import LowerSeriesStatsSections from '../../components/LowerSeriesStatsSections';
import CareerTotalsLine from '../../components/CareerTotalsLine';
import LowerSeriesWinsSections from '../../components/LowerSeriesWinsSections';

export default function DriverLookup() {
  const [query, setQuery] = useState('');
  const [matches, setMatches] = useState(null);
  const [driver, setDriver] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { openTeam, Modals } = useNameCardModals();
  const { data: index } = useApiData(() => api.historyDriverIndex(), []);

  const search = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setDriver(null);
    try {
      const results = await api.historyDriverSearch(query.trim());
      if (results.length === 0) {
        setMatches([]);
      } else if (results.length === 1) {
        await loadDriver(results[0]);
      } else {
        setMatches(results);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const loadDriver = async (name) => {
    setLoading(true);
    setError(null);
    setMatches(null);
    try {
      const result = await api.historyDriver(name);
      setDriver(result);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">DRIVER LOOKUP</div>
      <div className="search-row">
        <input
          type="text"
          placeholder="Enter driver name..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button className="cta" onClick={search} disabled={loading}>SEARCH</button>
      </div>

      {loading && <Loading />}
      <ErrorBox error={error} />

      {matches && matches.length === 0 && <EmptyState>No driver found.</EmptyState>}
      {matches && matches.length > 1 && (
        <ul className="list-clean">
          {matches.map((name) => (
            <li key={name}>
              <button className="cta secondary" onClick={() => loadDriver(name)}>{name}</button>
            </li>
          ))}
        </ul>
      )}

      {!driver && !matches && !loading && (
        <LookupIndex items={index} filter={query} onPick={loadDriver} />
      )}

      {driver && (
        <div>
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta secondary" onClick={() => { setDriver(null); setQuery(''); }}>ALL DRIVERS</button>
          </div>
          <DriverProfileTop driver={driver} onOpenTeam={openTeam} onOpenDriver={loadDriver} />

          {(driver.yearly_stats.length > 0 || (driver.career_totals?.starts || 0) > 0) && (
            <div>
              <div className="section-heading">CUP SERIES STATS</div>
              <CareerTotalsLine totals={driver.career_totals} />
              {driver.yearly_stats.length > 0 && (
              <div className="table-scroll">
                <table className="freeze-year">
                  <thead>
                    <tr>
                      <th>Year</th><th>#</th><th>Team</th><th>Pts</th><th>Starts</th>
                      <th>Wins</th><th>T5</th><th>T10</th>{driver.stages_enabled !== false && <th>Stages</th>}<th>AVG</th><th>Pos</th>
                    </tr>
                  </thead>
                  <tbody>
                    {driver.yearly_stats.map((y) => (
                      <tr key={y.year}>
                        <td>{y.year}{y.in_progress ? '*' : ''}</td>
                        <td><NumberBadge number={y.number} colors={y.number_colors} size="sm" /></td>
                        <td><TeamNameLink name={y.team} onOpen={openTeam} /></td>
                        <td>{y.points}</td>
                        <td>{y.starts}</td>
                        <td>{y.wins}</td>
                        <td>{y.top5}</td>
                        <td>{y.top10}</td>
                        {driver.stages_enabled !== false && <td>{y.stage_wins ?? 0}</td>}
                        <td>{typeof y.avg_finish === 'number' ? y.avg_finish.toFixed(1) : '--'}</td>
                        <td className="pos-num">{y.standings_position}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {driver.yearly_stats.some((y) => y.in_progress) && (
                  <p className="muted" style={{ fontSize: '0.85rem', margin: '0.25rem 0 0' }}>* season in progress</p>
                )}
              </div>
              )}
            </div>
          )}

          <LowerSeriesStatsSections rows={driver.other_series_yearly_stats} totals={driver.other_series_career_totals} />

          {(driver.accomplishments.length > 0 || driver.career_wins.length > 0) && (
            <div>
              <div className="section-heading">ACCOMPLISHMENTS</div>
              {driver.accomplishments.length > 0 && (
                <ul className="list-clean">
                  {driver.accomplishments.map((a, idx) => <li key={idx}>{a}</li>)}
                </ul>
              )}

              {driver.career_wins.length > 0 && (
                <div>
                  <div className="section-heading" style={{ fontSize: '1.1rem' }}>CUP SERIES WINS ({driver.career_wins.length})</div>
                  <ul className="list-clean">
                    {driver.career_wins.map((w, idx) => (
                      <li key={idx}>{w.year} — {w.race_name || w.track}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {driver.other_wins && driver.other_wins.length > 0 && (
            <div>
              <div className="section-heading">EXHIBITION WINS ({driver.other_wins.length})</div>
              <ul className="list-clean">
                {driver.other_wins.map((w, idx) => (
                  <li key={idx}>{w.year} — {w.event}</li>
                ))}
              </ul>
            </div>
          )}

          <LowerSeriesWinsSections driver={driver} />

          {driver.history_events && driver.history_events.length > 0 && (
            <div>
              <div className="section-heading">DRIVER HISTORY</div>
              <ul className="list-clean">
                {driver.history_events.map((e, idx) => (
                  <li key={idx}>
                    {e.year}{e.race_number ? ` (Race ${e.race_number})` : ''} — {e.text}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <Modals />
        </div>
      )}
    </div>
  );
}
