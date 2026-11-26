import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from './client';

/**
 * Runs an async fetcher on mount (and whenever deps change), tracking
 * loading/error/data state. `fetcher` should be a stable-ish function
 * (e.g. wrapped in useCallback by the caller, or defined inline -- this
 * hook re-runs it whenever the deps array changes, same as useEffect).
 */
export function useApiData(fetcher, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const requestId = useRef(0);

  const run = useCallback(() => {
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    fetcher()
      .then((result) => {
        if (id === requestId.current) {
          setData(result);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (id === requestId.current) {
          setError(err);
          setLoading(false);
        }
      });
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    run();
  }, [run]);

  return { data, error, loading, refetch: run };
}


// --- Series names and on/off (Commissioner) --------------------------------
// Shared by every page that lists the series: fetched once and refreshed on
// demand (refreshSeriesInfo()), so a rename or toggle shows everywhere.
const SERIES_DEFAULT_NAMES = {
  cup: 'Cup Series', national: 'National Series', truck: 'Truck Series', arca: 'ARCA Series', ev: 'EV Series',
  junior: 'Junior Series',
};
export const LOWER_SERIES_ORDER = ['national', 'truck', 'arca', 'ev', 'junior'];
// Off until the player turns them on.
const OFF_BY_DEFAULT = ['ev', 'junior'];
let seriesCache = null;
let seriesCacheJson = null;
let seriesFetchedAt = 0;
let seriesInflight = null;
const seriesListeners = new Set();
const SERIES_REFRESH_MS = 15000;

// Fetch the series info; listeners hear about it only if it changed (so a
// refresh never re-renders a page for nothing -- a re-render can remount
// that page's pop-ups, which would refresh again on mount).
export function refreshSeriesInfo() {
  if (seriesInflight) return seriesInflight;
  seriesInflight = api.seriesInfo()
    .then((info) => {
      seriesFetchedAt = Date.now();
      const json = JSON.stringify(info);
      if (json !== seriesCacheJson) {
        seriesCache = info;
        seriesCacheJson = json;
        seriesListeners.forEach((listener) => listener(info));
      }
      return seriesCache;
    })
    .catch(() => seriesCache)
    .finally(() => { seriesInflight = null; });
  return seriesInflight;
}

export function useSeriesInfo() {
  const [info, setInfo] = useState(seriesCache);
  useEffect(() => {
    seriesListeners.add(setInfo);
    if (seriesCache && seriesCache !== info) setInfo(seriesCache);
    // Re-check now and then (a new league, a new season), not on every mount.
    if (!seriesCache || Date.now() - seriesFetchedAt > SERIES_REFRESH_MS) refreshSeriesInfo();
    return () => { seriesListeners.delete(setInfo); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const byKey = {};
  (info?.series || []).forEach((row) => { byKey[row.key] = row; });
  return {
    info,
    ready: !!info,
    // The player's name for a series ('cup', 'national', 'truck', 'arca', 'ev').
    name: (key) => byKey[key]?.name || SERIES_DEFAULT_NAMES[key] || key,
    // Whether it runs this season (the EV Series is off unless turned on).
    enabled: (key) => (byKey[key] ? byKey[key].enabled : !OFF_BY_DEFAULT.includes(key)),
    // Lower series running this season, in order.
    lower: LOWER_SERIES_ORDER.filter((key) => (byKey[key] ? byKey[key].enabled : !OFF_BY_DEFAULT.includes(key))),
  };
}
