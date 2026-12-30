import React, { useState } from 'react';
import { api } from '../../api/client';
import { Loading, ErrorBox, EmptyState, LookupIndex } from '../../components/Common';
import { useApiData } from '../../api/useApiData';
import { DriverSections } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';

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
          <DriverSections driver={driver} onOpenTeam={openTeam} onOpenDriver={loadDriver} />

          <Modals />
        </div>
      )}
    </div>
  );
}
