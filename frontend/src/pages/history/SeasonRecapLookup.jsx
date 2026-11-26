import React, { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { Loading, ErrorBox } from '../../components/Common';
import { SeasonRecapBoard } from '../OffseasonPage';

export default function SeasonRecapLookup() {
  const [year, setYear] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  // The year whose results are showing (the input can change before the
  // next search).
  const [shownYear, setShownYear] = useState(null);

  // Open on the most recent silly season, before anything's searched.
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api.historySeasonRecapLatest()
      .then((res) => {
        if (cancelled || !res) return;
        setResult((prev) => prev ?? res);
        setShownYear((prev) => prev ?? res.year);
        setYear((prev) => prev || String(res.year));
      })
      .catch(() => {})
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const search = async () => {
    const y = parseInt(year, 10);
    if (Number.isNaN(y)) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.historySeasonRecap(y);
      setResult(res);
      setShownYear(y);
    } catch (err) {
      setError(err);
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  const knownNames = result?.known_driver_names || [];
  const knownTeamNames = result?.known_team_names || [];
  const knownManufacturerNames = result?.known_manufacturer_names || [];

  return (
    <div className="box">
      <div className="box-title">SEASON RECAP LOOKUP</div>
      <div className="search-row">
        <input
          type="number"
          placeholder="Enter year (e.g. 2026)"
          value={year}
          onChange={(e) => setYear(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button className="cta" onClick={search} disabled={loading}>SEARCH</button>
      </div>

      {loading && <Loading />}
      <ErrorBox error={error} />

      {result?.offseason_recap && (
        <SeasonRecapBoard
          recap={result.offseason_recap}
          knownNames={knownNames}
          knownTeamNames={knownTeamNames}
          knownManufacturerNames={knownManufacturerNames}
        />
      )}

    </div>
  );
}
