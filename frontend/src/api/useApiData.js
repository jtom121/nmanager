import { useState, useEffect, useCallback, useRef } from 'react';
import { api, askAs, dropRequests } from './client';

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
    dropRequests(requestId);   // (an older one still waiting its turn)
    askAs(requestId, fetcher)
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
    return () => { dropRequests(requestId); };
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
const DEFAULT_KEY_BY_LABEL = {
  'National Series': 'national', 'Truck Series': 'truck', 'ARCA Series': 'arca', 'EV Series': 'ev', 'Junior Series': 'junior',
};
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

/** The player's name for a series, for a line of text (no need to redraw when it changes). */
export const seriesName = (key) => seriesCache?.series?.find((row) => row.key === key)?.name || SERIES_DEFAULT_NAMES[key] || key;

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
  const byLabel = {};
  (info?.series || []).forEach((row) => { byKey[row.key] = row; byLabel[row.label] = row.key; });
  // Every lower series in the game's order (the International and
  // Commissioner-made series come from the league).
  const order = info?.series ? info.series.map((row) => row.key).filter((key) => key !== 'cup') : LOWER_SERIES_ORDER;
  const isOn = (key) => (byKey[key] ? byKey[key].enabled : !OFF_BY_DEFAULT.includes(key));
  const lower = order.filter(isOn);
  const category = (key) => byKey[key]?.category || (key === 'cup' ? 'cup' : 'developmental');
  return {
    info,
    ready: !!info,
    // The player's name for a series ('cup', 'national', 'truck', 'arca', 'ev').
    name: (key) => byKey[key]?.name || SERIES_DEFAULT_NAMES[key] || key,
    // Whether it runs this season (the EV Series is off unless turned on).
    enabled: isOn,
    // Lower series running this season, in order.
    lower,
    // ...the U.S. development series and the International Series among them.
    development: lower.filter((key) => category(key) !== 'international'),
    international: lower.filter((key) => category(key) === 'international'),
    // Every lower series, running or not (their stats stay on drivers' pages).
    allLower: order,
    category,
    // Races its own tracks (International, or a Development Series set to).
    ownTracks: (key) => category(key) === 'international' || !!byKey[key]?.own_tracks,
    row: (key) => byKey[key],
    // The series whose results/stats are saved under this label.
    keyForLabel: (label) => byLabel[label] || DEFAULT_KEY_BY_LABEL[label] || null,
    // No stages: ARCA and the series without teams.
    noStages: (key) => (byKey[key] ? !!byKey[key].no_stages : ['arca', 'ev', 'junior'].includes(key)),
    ownCars: (key) => (byKey[key] ? !!byKey[key].own_cars : ['ev', 'junior'].includes(key)),
  };
}
