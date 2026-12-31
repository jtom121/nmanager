// The game's engine runs in this browser, in a background thread (see
// public/engine-worker.js): every request below goes to it instead of to
// a server. Same paths, same JSON as the old server version.

class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `Request failed (${status})`);
    this.status = status;
    this.detail = detail;
  }
}

// ---------------------------------------------------------------------------
// The engine worker
// ---------------------------------------------------------------------------

let worker = null;
let nextRequestId = 1;
const pending = new Map();
let engineStatus = { stage: 'starting', detail: 'Starting...' };
const statusListeners = new Set();

function setEngineStatus(next) {
  engineStatus = next;
  statusListeners.forEach((fn) => fn(engineStatus));
}

function startEngine() {
  if (worker) return worker;
  worker = new Worker('./engine-worker.js');
  worker.onmessage = (event) => {
    const msg = event.data || {};
    if (msg.type === 'memory') {
      const entry = pending.get(msg.id);
      if (entry) { pending.delete(msg.id); entry.resolve(msg.bytes); }
    } else if (msg.type === 'step') {
      noteStep(msg.step);
    } else if (msg.type === 'file') {
      const entry = pending.get(msg.id);
      if (!entry) return;
      pending.delete(msg.id);
      entry.resolve(msg.bytes);
    } else if (msg.type === 'response') {
      const entry = pending.get(msg.id);
      if (!entry) return;
      pending.delete(msg.id);
      let reply;
      try {
        reply = JSON.parse(msg.text);
      } catch (err) {
        entry.reject(new ApiError(500, 'The game sent back something unreadable.'));
        return;
      }
      if (reply.status >= 400) entry.reject(new ApiError(reply.status, reply.body?.detail));
      else entry.resolve(reply.body);
    } else if (msg.type === 'status') {
      setEngineStatus({ stage: msg.stage, detail: msg.detail });
    }
  };
  worker.onerror = (event) => {
    setEngineStatus({ stage: 'error', detail: event.message || 'The game engine stopped unexpectedly.' });
  };
  // Write the league in progress to storage right away when the app is
  // hidden or closed (switching apps, locking the phone, closing the tab).
  const flush = () => worker && worker.postMessage({ type: 'flush' });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flush();
  });
  window.addEventListener('pagehide', flush);
  return worker;
}

// If the app closes in the middle of Silly Season (a phone can shut it down),
// the last step it got to is kept, and shown the next time it opens.
const STEP_KEY = 'nmanager-silly-season-step';
function noteStep(step) {
  try {
    if (step) localStorage.setItem(STEP_KEY, step);
    else localStorage.removeItem(STEP_KEY);
  } catch (err) { /* no storage: no note */ }
}
let stoppedAt = null;
try {
  stoppedAt = localStorage.getItem(STEP_KEY);
  localStorage.removeItem(STEP_KEY);
} catch (err) { stoppedAt = null; }
/** The Silly Season step the app closed on last time, or null. */
export const lastStop = () => stoppedAt;
export const clearLastStop = () => { stoppedAt = null; };

/** Memory the engine has claimed, in bytes (for diagnosing big leagues). */
export function engineMemory() {
  return engineFileCall({ type: 'memory' });
}
if (typeof window !== 'undefined') window.nmEngineMemory = engineMemory;

/** Current engine start-up status, and a way to follow it. */
export function getEngineStatus() {
  return engineStatus;
}

export function onEngineStatus(fn) {
  statusListeners.add(fn);
  return () => statusListeners.delete(fn);
}

startEngine();

// ---------------------------------------------------------------------------
// App updates (see sw.js): a new version downloaded in the background
// ---------------------------------------------------------------------------

let waitingUpdate = null;
const updateListeners = new Set();

function setWaitingUpdate(sw) {
  waitingUpdate = sw;
  updateListeners.forEach((fn) => fn(Boolean(sw)));
}

export function onAppUpdate(fn) {
  updateListeners.add(fn);
  fn(Boolean(waitingUpdate));
  return () => updateListeners.delete(fn);
}

/** Switch to the downloaded update (saves the league in progress first). */
export function applyAppUpdate() {
  if (!waitingUpdate) return;
  if (worker) worker.postMessage({ type: 'flush' });
  const sw = waitingUpdate;
  // Give the save a moment, then hand over to the new version.
  setTimeout(() => sw.postMessage({ type: 'skip-waiting' }), 1500);
}

function registerOfflineSupport() {
  if (!('serviceWorker' in navigator)) return;
  if (navigator.storage && navigator.storage.persist) {
    navigator.storage.persist().catch(() => {});
  }
  let reloading = false;
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (reloading || !waitingUpdate) return;
    reloading = true;
    window.location.reload();
  });
  navigator.serviceWorker.register('./sw.js').then((reg) => {
    const watch = (sw) => {
      if (!sw) return;
      sw.addEventListener('statechange', () => {
        if (sw.state === 'installed' && navigator.serviceWorker.controller) setWaitingUpdate(sw);
      });
    };
    if (reg.waiting && navigator.serviceWorker.controller) setWaitingUpdate(reg.waiting);
    watch(reg.installing);
    reg.addEventListener('updatefound', () => watch(reg.installing));
    // Look for a new version now and then while the app stays open.
    setInterval(() => reg.update().catch(() => {}), 30 * 60 * 1000);
  }).catch(() => {});
}

// Set up offline support once the engine has started (or failed to), so
// the first visit's downloads aren't fetched twice at the same time.
if (typeof window !== 'undefined') {
  let registered = false;
  const stop = onEngineStatus((st) => {
    if (registered || (st.stage !== 'ready' && st.stage !== 'error')) return;
    registered = true;
    registerOfflineSupport();
    setTimeout(() => stop(), 0);
  });
}

// ---------------------------------------------------------------------------
// Requests
// ---------------------------------------------------------------------------

// The engine answers one request at a time, so they wait here and go to it
// one by one. A page that's been left before its turn came takes its
// lookups back out of the line (dropRequests): clicking through several
// pages of a long league doesn't make the last one wait for all of them.
const outbox = [];
let inEngine = false;
let currentOwner = null;

function sendNext() {
  if (inEngine || !outbox.length) return;
  const { message, transfer, resolve, reject } = outbox.shift();
  const id = nextRequestId++;
  inEngine = true;
  const finish = (settle) => (value) => { inEngine = false; settle(value); sendNext(); };
  pending.set(id, { resolve: finish(resolve), reject: finish(reject) });
  startEngine().postMessage({ ...message, id }, transfer || []);
}

/** Run fn(), marking the lookups it starts as `owner`'s. */
export function askAs(owner, fn) {
  const before = currentOwner;
  currentOwner = owner;
  try {
    return fn();
  } finally {
    currentOwner = before;
  }
}

/** Forget an owner's lookups that haven't gone to the engine yet. */
export function dropRequests(owner) {
  for (let i = outbox.length - 1; i >= 0; i -= 1) {
    if (outbox[i].owner === owner && outbox[i].message.method === 'GET') outbox.splice(i, 1);
  }
}

// Save files go to and from the engine as raw bytes.
function engineFileCall(message, transfer = []) {
  const sent = new Promise((resolve, reject) => {
    outbox.push({ message, transfer, resolve, reject });
    sendNext();
  });
  sent.then(announceChange, () => {});
  return sent;
}

// Anything that can change the league (new drivers, signings...) tells the
// page, so data it keeps loaded (the driver country flags) can refresh.
function announceChange() {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event('nm-data-changed'));
}

function request(path, options = {}) {
  const method = options.method || 'GET';
  const sent = new Promise((resolve, reject) => {
    outbox.push({ message: { type: 'request', method, path, body: options.body ?? null }, owner: currentOwner, resolve, reject });
    sendNext();
  });
  if (method !== 'GET') sent.then(announceChange, () => {});
  return sent;
}

const get = (path) => request(path, { method: 'GET' });
const post = (path, body) => request(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
const del = (path) => request(path, { method: 'DELETE' });

async function runSkipAhead(params, onProgress) {
  const started = await post('/api/skip-ahead/start', params);
  if (onProgress && started?.progress) onProgress(started.progress);
  let autosave = null;
  for (;;) {
    const step = await post('/api/skip-ahead/step', {});
    if (step?.autosave) autosave = step.autosave;
    // The step's race winners come along as the second argument.
    if (onProgress && step?.progress) onProgress(step.progress, step.winners || []);
    if (step?.done) return autosave ? { ...step.summary, autosave } : step.summary;
  }
}

// Whose trophies: {kind: 'driver' or 'team', name}, or nobody for the player's team.
const holderQuery = (holder, start) => (holder ? `${start}${holder.kind}=${encodeURIComponent(holder.name)}` : '');

export const api = {
  // League lifecycle
  newLeague: (settings) => post('/api/new-league', settings || {}),
  leagueDefaults: () => get('/api/league-defaults'),
  leagueExport: () => get('/api/league-export'),
  menuState: () => get('/api/menu-state'),
  nascarNews: () => get('/api/nascar-news'),
  nascarNewsFull: () => get('/api/nascar-news/full'),
  nascarNewsHistory: () => get('/api/nascar-news/history'),
  nascarNewsHistoryEntry: (key) => get(`/api/nascar-news/history/${encodeURIComponent(key)}`),
  // A POST: the first view generates the season's preview, and it's kept.
  seasonPreview: () => post('/api/season-preview', {}),
  allTimeRecords: () => get('/api/history/all-time-records'),
  // All-Star Race
  allstarStatus: () => get('/api/allstar/status'),
  allstarRunOpen: () => post('/api/allstar/run-open', {}),
  allstarFanVote: (chosenDriver) => post('/api/allstar/fan-vote', { chosen_driver: chosenDriver }),
  allstarRunRace: () => post('/api/allstar/run-race', {}),
  allstarOverview: () => get('/api/allstar/overview'),
  allstarFinish: () => post('/api/allstar/finish', {}),
  // Editor
  editorDrivers: () => get('/api/editor/drivers'),
  editorNameLists: () => get('/api/editor/name-lists'),
  editorTeams: () => get('/api/editor/teams'),
  editorManufacturers: () => get('/api/editor/manufacturers'),
  editorCreateManufacturer: (data) => post('/api/editor/manufacturers/create', { data }),
  editorUpdateManufacturer: (make, data) => post(`/api/editor/manufacturers/update/${encodeURIComponent(make)}`, { data }),
  editorDeleteManufacturer: (make) => post(`/api/editor/manufacturers/delete/${encodeURIComponent(make)}`, {}),
  college: (name) => get(`/api/college/${encodeURIComponent(name)}`),
  collegeSettings: () => get('/api/commissioner/college'),
  setCollegeSettings: (data) => post('/api/commissioner/college', { data }),
  seriesMoves: (year) => get(`/api/history/series-moves/${year}`),
  rumorTracker: () => get('/api/rumor-tracker'),
  paintSchemeSeasons: () => get('/api/paint-schemes/seasons'),
  paintSchemes: (year, series) => get(`/api/paint-schemes/${year}/${series}`),
  specialEventField: (key) => get(`/api/special-event/${key}/field`),
  runSpecialEvent: (key) => post(`/api/special-event/${key}/run`),
  preludeHeats: () => post('/api/special-event/prelude/heats'),
  specialEventResults: (key, year) => get(`/api/special-event/${key}/results/${year}`),
  historySpecialEvent: (key) => get(`/api/history/special-event/${key}`),
  exhibitionSettings: () => get('/api/commissioner/exhibitions'),
  setExhibitionSettings: (data) => post('/api/commissioner/exhibitions', { data }),
  editorDaytonaOneOffDrivers: () => get('/api/editor/daytona-one-off-drivers'),
  editorTracks: () => get('/api/editor/tracks'),
  editorUpdateTrack: (pool, index, updates) => post('/api/editor/tracks/update', { pool, index, updates }),
  editorAddTrack: (pool, track) => post('/api/editor/tracks/add', { pool, track }),
  editorDeleteTrack: (pool, index) => post('/api/editor/tracks/delete', { pool, index }),
  editorSchedule: () => get('/api/editor/schedule'),
  editorSaveSchedule: (weeks, allstarBeforeRace) => post('/api/editor/schedule', { weeks, allstar_before_race: allstarBeforeRace }),
  editorTrackCatalog: () => get('/api/editor/track-catalog'),
  editorTrackPool: (track, include) => post('/api/editor/track-pool', { key: null, data: { track, include } }),
  editorUpdateTrackInfo: (track, updates) => post('/api/editor/track-catalog/track', { track, updates }),
  editorUpdateRaceInfo: (race_name, updates) => post('/api/editor/track-catalog/race', { race_name, updates }),
  editorAddCatalogRace: (track, race) => post('/api/editor/track-catalog/race/add', { track, race }),
  editorDeleteCatalogRace: (race_name) => post('/api/editor/track-catalog/race/delete', { race_name }),
  editorFreeAgents: () => get('/api/editor/free-agents'),
  editorUpdateDriver: (driverName, updates) => post(`/api/editor/driver/${encodeURIComponent(driverName)}`, { updates }),
  editorUpdateTeam: (teamName, updates) => post(`/api/editor/team/${encodeURIComponent(teamName)}`, { updates }),
  editorMoveDriver: (driverName, teamName, seatNumber) => post(`/api/editor/move-driver/${encodeURIComponent(driverName)}`, { team_name: teamName, seat_number: seatNumber }),
  editorPromoteProspect: (prospectName, teamName, seatNumber) => post(`/api/editor/promote-prospect/${encodeURIComponent(prospectName)}`, { team_name: teamName, seat_number: seatNumber }),
  editorCreateTeam: (team) => post('/api/editor/teams/create', { team }),
  editorCloseTeam: (teamName) => post(`/api/editor/teams/close/${encodeURIComponent(teamName)}`, {}),
  editorReopenTeam: (teamName) => post(`/api/editor/teams/reopen/${encodeURIComponent(teamName)}`, {}),
  editorAddCar: (teamName) => post(`/api/editor/teams/add-car/${encodeURIComponent(teamName)}`, {}),
  editorRemoveCar: (teamName, seatNumber) => post(`/api/editor/teams/remove-car/${encodeURIComponent(teamName)}`, { seat_number: String(seatNumber) }),
  editorSillySeason: () => get('/api/editor/silly-season'),

  // Teams / Drivers / Ratings
  teams: () => get('/api/teams'),
  drivers: () => get('/api/drivers'),
  prospects: () => get('/api/prospects'),
  freeAgents: () => get('/api/free-agents'),
  ratingsByType: (ratingKey) => get(`/api/ratings/by-type/${encodeURIComponent(ratingKey)}`),
  ratingsForDriver: (driverName) => get(`/api/ratings/driver/${encodeURIComponent(driverName)}`),
  ratingsSearch: (q) => get(`/api/ratings/search?q=${encodeURIComponent(q)}`),

  // Player team
  teamStatus: () => get('/api/team-status'),
  teamNumberTaken: (number) => get(`/api/team-number-taken?number=${encodeURIComponent(number)}`),
  createTeam: (teamName, carNumber, numberColors, manufacturer) =>
    post('/api/team/create', { team_name: teamName, car_number: carNumber, number_colors: numberColors, manufacturer }),
  recreateTeam: (teamName, carNumber, numberColors, manufacturer) =>
    post('/api/team/recreate', { team_name: teamName, car_number: carNumber, number_colors: numberColors, manufacturer }),
  documentary: (year) => get(`/api/history/documentary${year ? `?year=${year}` : ''}`),
  driverDocumentary: (id) => get(`/api/history/driver-documentary${id ? `?id=${encodeURIComponent(id)}` : ''}`),
  driverDocumentaries: () => get('/api/history/driver-documentary?list_only=true'),
  leagueEvolution: () => get('/api/league-evolution'),
  updateLeagueEvolution: (changes) => post('/api/league-evolution', { changes }),
  pickem: () => get('/api/pickem'),
  lockPicks: (win, longshot) => post('/api/pickem', { win, longshot }),
  takeoverOptions: () => get('/api/team/takeover'),
  takeOverTeam: (teamName) => post('/api/team/takeover', { team_name: teamName }),
  teamManufacturers: () => get('/api/team/manufacturers'),
  manufacturerDecision: (make) => post('/api/team/manufacturer-decision', { make }),
  driverMarket: () => get('/api/team/driver-market'),
  negotiateDriver: (driverName, carNumber, salary, years, stake = false) =>
    post('/api/team/negotiate-driver', { driver_name: driverName, car_number: String(carNumber), salary: Math.round(salary), years, stake }),
  releaseDriver: (carNumber) => post('/api/team/release-driver', { car_number: String(carNumber) }),
  offerDecision: (driverName, decision) => post('/api/team/offer-decision', { driver_name: driverName, decision }),
  crewChiefMarket: () => get('/api/team/crew-chief-market'),
  resignCrewChief: (carNumber, salary, years) =>
    post('/api/team/resign-crew-chief', { car_number: String(carNumber), salary: Math.round(salary), years }),
  hireCrewChief: (ccId, carNumber) => post('/api/team/hire-crew-chief', { cc_id: ccId, car_number: String(carNumber) }),
  fireCrewChief: (carNumber) => post('/api/team/fire-crew-chief', { car_number: String(carNumber) }),
  poachMarket: (carNumber) => get(`/api/team/poach-market?car_number=${encodeURIComponent(carNumber)}`),
  poachOffer: (driverName, carNumber, salary, years, stake = false) =>
    post('/api/team/poach-offer', { driver_name: driverName, car_number: String(carNumber), salary: Math.round(salary), years, stake }),
  cancelPoach: (driverName) => post('/api/team/cancel-poach', { driver_name: driverName }),
  signDevProspect: (driverName) => post('/api/team/sign-dev-prospect', { driver_name: driverName }),
  releaseDevProspect: (driverName) => post('/api/team/release-dev-prospect', { driver_name: driverName }),
  upgradePitCrew: (carNumber) => post('/api/team/upgrade-pit-crew', { car_number: String(carNumber) }),
  takeLoan: () => post('/api/team/take-loan', {}),
  repayLoan: () => post('/api/team/repay-loan', {}),
  signSponsor: (carNumber, name) => post('/api/team/sign-sponsor', { car_number: String(carNumber), name }),
  renewSponsor: (carNumber) => post('/api/team/renew-sponsor', { car_number: String(carNumber) }),
  expandTeam: (number) => post('/api/team/expand', number ? { number: String(number) } : {}),
  freeNumbers: () => get('/api/team/free-numbers'),
  teammateCandidates: () => get('/api/team/teammate-candidates'),
  hireTeammate: (seatNumber, driverName) => post('/api/team/hire-teammate', { seat_number: String(seatNumber), driver_name: driverName }),
  releaseTeammate: (seatNumber) => post('/api/team/release-teammate', { seat_number: String(seatNumber) }),
  upgradeShopStatus: () => get('/api/upgrade-shop'),
  buyUpgrade: (upgradeKey) => post('/api/upgrade-shop/buy', { upgrade_key: upgradeKey }),
  buyCarPart: (key) => post('/api/upgrade-shop/buy-part', { key }),
  startCarProject: (area, size, aggressive) => post('/api/upgrade-shop/start-project', { area, size, aggressive: !!aggressive }),
  cancelCarProject: (projectId) => post('/api/upgrade-shop/cancel-project', { project_id: projectId }),
  buildFacility: (key) => post('/api/upgrade-shop/build-facility', { key }),
  buyCharter: (carNumber) => post('/api/upgrade-shop/buy-charter', (carNumber !== undefined && carNumber !== null && carNumber !== '') ? { car_number: String(carNumber) } : {}),
  upgradeDriverStatus: (driverName) => get(`/api/upgrade-driver${driverName ? `?driver_name=${encodeURIComponent(driverName)}` : ''}`),
  quoteDriverUpgrade: (statKey, points, driverName) => post('/api/upgrade-driver/quote', { stat_key: statKey, points, driver_name: driverName }),
  buyDriverUpgrade: (statKey, points, driverName) => post('/api/upgrade-driver/buy', { stat_key: statKey, points, driver_name: driverName }),

  // Commissioner Mode
  commissionerStatus: () => get('/api/commissioner/status'),
  addCommissionerConstraint: (type, driver, team) => post('/api/commissioner/constraint', { type, driver, team }),
  removeCommissionerConstraint: (type, driver, team) =>
    request('/api/commissioner/constraint', { method: 'DELETE', body: JSON.stringify({ type, driver, team }) }),
  updateCommissionerRules: (rules) => post('/api/commissioner/rules', { rules }),
  updateCommissionerFormat: (payload) => post('/api/commissioner/format', payload),
  commissionerAuditLog: () => get('/api/commissioner/audit-log'),

  // Race weekend
  raceWeekendInfo: () => get('/api/race-weekend'),
  raceWeekendEntryList: () => post('/api/race-weekend/entry-list'),
  raceWeekendRunQualifying: () => post('/api/race-weekend/qualifying'),
  raceWeekendRunRace: (hold = false) => post(`/api/race-weekend/race${hold ? '?hold=true' : ''}`),
  raceWeekendOverview: (history = 'cup') => get(`/api/race-weekend/overview?history=${encodeURIComponent(history)}`),
  raceWeekendNextWeekend: () => post('/api/race-weekend/next-weekend', {}),
  lowerSeriesEntryList: (series, slot) => get(`/api/race-weekend/lower-series/${series}/entry-list${slot != null ? `?slot=${slot}` : ''}`),
  lowerSeriesQualify: (series, slot) => post(`/api/race-weekend/lower-series/${series}/qualify${slot != null ? `?slot=${slot}` : ''}`, {}),
  lowerSeriesStatus: (series) => get(`/api/race-weekend/lower-series/${series}/status`),
  lowerSeriesRun: (series, slot) => post(`/api/race-weekend/lower-series/${series}/run${slot != null ? `?slot=${slot}` : ''}`, {}),
  lowerSeriesLastResult: (series) => get(`/api/race-weekend/lower-series/${series}/last-result`),
  lowerSeriesStandings: (series) => get(`/api/history/lower-series/${series}/standings`),
  lowerSeriesSchedule: (series) => get(`/api/history/lower-series/${series}/schedule`),
  racePastWinners: (series, raceName) => get(`/api/history/race-winners/${series}?race_name=${encodeURIComponent(raceName)}`),
  lowerSeriesRaceResult: (series, raceIndex, year) => get(`/api/history/lower-series/${series}/race/${raceIndex}${year != null ? `?year=${year}` : ''}`),

  speedweeksStatus: () => get('/api/race-weekend/speedweeks/status'),
  speedweeksClashField: () => get('/api/race-weekend/speedweeks/clash-field'),
  speedweeksRunClash: () => post('/api/race-weekend/speedweeks/run-clash', {}),
  speedweeksRunQualifying: () => post('/api/race-weekend/speedweeks/run-qualifying', {}),
  speedweeksRunDuel1: () => post('/api/race-weekend/speedweeks/run-duel-1', {}),
  speedweeksRunDuel2: () => post('/api/race-weekend/speedweeks/run-duel-2', {}),
  speedweeksStartingLineup: () => get('/api/race-weekend/speedweeks/starting-lineup'),
  speedweeksRunRace: (hold = false) => post(`/api/race-weekend/speedweeks/run-race${hold ? '?hold=true' : ''}`, {}),

  // Standings / Schedule
  standings: () => get('/api/standings'),
  standingsExtra: (kind, year) => get(`/api/standings/extra?kind=${kind}${year ? `&year=${year}` : ''}`),
  nonChaseStandings: () => get('/api/standings/non-chase'),
  chaseStats: () => get('/api/standings/chase-stats'),
  schedule: () => get('/api/schedule'),
  clashResults: () => get('/api/clash-results'),
  raceResultDetail: (raceIndex) => get(`/api/schedule/${raceIndex}`),
  raceResultDetailByYear: (year, raceIndex) => get(`/api/history/race-result/${year}/${raceIndex}`),

  // Offseason / Silly Season
  offseasonStatus: () => get('/api/offseason-status'),
  runSillySeason: async () => {
    try {
      return await post('/api/silly-season/run');
    } finally {
      // (the recap has been on screen a while: all's well)
      setTimeout(() => noteStep(null), 6000);
    }
  },

  // Skip Ahead
  // Skip Ahead runs in short steps (each a fraction of a second), so the
  // screen can show progress and Stop Sim can get in between steps.
  // onProgress (optional) gets {year, race_number, season_races,
  // races_simulated, seasons_completed} after each step.
  skipAheadRaces: (races, onProgress) => runSkipAhead({ mode: 'races', races }, onProgress),
  skipAheadYears: (years, onProgress) => runSkipAhead({ mode: 'years', years }, onProgress),
  skipAheadTo: (year, race, onProgress) => runSkipAhead({ mode: 'to', year, race }, onProgress),
  skipAheadStop: () => post('/api/skip-ahead/stop', {}),

  // History
  historyDriverSearch: (q) => get(`/api/history/driver/search?q=${encodeURIComponent(q)}`),
  historyDriverIndex: () => get('/api/history/driver-index'),
  historyTeamIndex: () => get('/api/history/team-index'),
  historyDriverExtra: (driverName) => get(`/api/history/driver/${encodeURIComponent(driverName)}/extra`),
  historyDriver: (driverName) => get(`/api/history/driver/${encodeURIComponent(driverName)}`),
  historyStandings: (year) => get(`/api/history/standings/${year}`),
  historyStandingsTabs: (year) => get(`/api/history/standings-tabs/${year}`),
  historyManufacturers: () => get('/api/history/manufacturers'),
  throwbackLab: () => get('/api/throwback-lab'),
  throwbackLabAdd: (item) => post('/api/throwback-lab/add', item),
  throwbackLabUpdate: (item) => post('/api/throwback-lab/update', item),
  throwbackLabDelete: (id) => post('/api/throwback-lab/delete', { id }),
  throwbackLabImport: (data) => post('/api/throwback-lab/import', { data }),
  historyMiscPointsLeaders: () => get('/api/history/misc/points-leaders'),
  historyMiscOtherFormatChampions: () => get('/api/history/misc/other-format-champions'),
  historyMiscDefunctSeries: () => get('/api/history/misc/defunct-series'),
  historyMiscColleges: () => get('/api/history/misc/colleges'),
  historyMiscMostPopularDriver: () => get('/api/history/misc/most-popular-driver'),
  historyMiscCarGenerations: () => get('/api/history/misc/car-generations'),
  renameCarGeneration: (gen, name) => post(`/api/history/misc/car-generations/${gen}/name`, { data: { name } }),
  historyMiscScheduleChanges: () => get('/api/history/misc/schedule-changes'),
  historyMiscRookieClasses: () => get('/api/history/misc/rookie-classes'),
  historyMiscRazzies: () => get('/api/history/misc/razzies'),
  historyMiscCrownJewels: () => get('/api/history/misc/crown-jewels'),
  historySeries: () => get('/api/history/series'),
  historyRaceWinnerByYear: (year) => get(`/api/history/race-winner/by-year/${year}`),
  historyRaceWinnerByTrack: (q) => get(`/api/history/race-winner/by-track?q=${encodeURIComponent(q)}`),
  historyRaceWinnerByRaceName: (q) => get(`/api/history/race-winner/by-race-name?q=${encodeURIComponent(q)}`),
  historyRaceWinnerByDriver: (q) => get(`/api/history/race-winner/by-driver?q=${encodeURIComponent(q)}`),
  historyRaceWinnerMulti: (q) => get(`/api/history/race-winner/multi?q=${encodeURIComponent(q)}`),
  historyRaceWinnerLower: (series, q) => get(`/api/history/race-winner/lower/${series}?q=${encodeURIComponent(q || '')}`),
  historyTracks: (series = 'cup') => get(`/api/history/tracks?series=${encodeURIComponent(series)}`),
  historyTrackDetail: (track) => get(`/api/history/tracks/${encodeURIComponent(track)}`),
  historySeasonRecap: (year) => get(`/api/history/season-recap/${year}`),
  historySeasonRecapLatest: () => get('/api/history/season-recap-latest'),
  historyTeam: (teamName) => get(`/api/history/team/${encodeURIComponent(teamName)}`),
  historyMiscFlips: (allSeries = false) => get(`/api/history/misc/flips${allSeries ? '?all_series=1' : ''}`),
  historyMiscPhotoFinishes: (allSeries = false) => get(`/api/history/misc/photo-finishes${allSeries ? '?all_series=1' : ''}`),
  historyMiscInjuries: (allSeries = false) => get(`/api/history/misc/injuries${allSeries ? '?all_series=1' : ''}`),
  historyMiscSuspensions: (allSeries = false) => get(`/api/history/misc/suspensions${allSeries ? '?all_series=1' : ''}`),
  historyMiscWinStreaks: () => get('/api/history/misc/win-streaks'),
  historyMiscIronManStreaks: () => get('/api/history/misc/iron-man-streaks'),
  historyMiscRookiesOfTheYear: () => get('/api/history/misc/rookies-of-the-year'),
  historyMiscWinlessStreaks: () => get('/api/history/misc/winless-streaks'),
  historyAllstarWinners: () => get('/api/history/allstar-winners'),
  historyClashWinners: () => get('/api/history/clash-winners'),
  historyDuelWinners: () => get('/api/history/duel-winners'),
  historyExhibitionResults: (kind, year) => get(`/api/history/exhibition-results/${kind}/${year}`),
  historyClassics: () => get('/api/history/classics'),
  historyClassicsCatalog: () => get('/api/history/classics/catalog'),
  historyClassicsRaces: (year, series) => get(`/api/history/classics/races?year=${year}&series=${series}`),
  historyRegularSeasonChamps: () => get('/api/history/regular-season-champs'),
  historyHallOfFame: () => get('/api/history/hall-of-fame'),
  hofPendingVote: () => get('/api/hof/pending-vote'),
  hofVoteAvailable: () => get('/api/hof/vote-available'),
  hofVote: (drivers) => post('/api/hof/vote', { drivers }),
  hofAutoInduct: () => post('/api/hof/auto-induct', {}),
  hofDismiss: () => post('/api/hof/dismiss', {}),

  // Manufacturers
  manufacturers: () => get('/api/manufacturers'),
  manufacturerStandings: () => get('/api/standings/manufacturer'),
  ownerStandings: () => get('/api/standings/owner'),
  manufacturerLookup: (manufacturer) => get(`/api/manufacturer/${encodeURIComponent(manufacturer)}`),
  rotyStandings: () => get('/api/standings/roty'),
  historyMiscTransfers: () => get('/api/history/misc/transfers'),
  historyMiscFirstTimeWinners: () => get('/api/history/misc/first-time-winners'),
  historyMiscGrandSlams: () => get('/api/history/misc/grand-slams'),
  historyMiscWeekendSweeps: () => get('/api/history/misc/weekend-sweeps'),
  historyMiscDisqualifications: (allSeries = false) => get(`/api/history/misc/disqualifications${allSeries ? '?all_series=1' : ''}`),
  historyMiscOneTwoFinishes: () => get('/api/history/misc/one-two-finishes'),
  historySixDegrees: (first, second) => get(`/api/history/misc/six-degrees${first || second ? `?first=${encodeURIComponent(first)}&second=${encodeURIComponent(second)}` : ''}`),
  compareDrivers: (a, b) => get(`/api/history/compare${a && b ? `?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}` : ''}`),
  recordWatch: () => get('/api/history/record-watch'),
  crewChiefs: () => get('/api/crew-chiefs'),
  crewChief: (id) => get(`/api/crew-chiefs/${encodeURIComponent(id)}`),
  rivalries: () => get('/api/rivalries'),
  rivalry: (id) => get(`/api/rivalries/${id}`),
  historyMiscFamilies: () => get('/api/history/misc/families'),
  historyMiscFemaleDrivers: () => get('/api/history/misc/female-drivers'),
  historyMiscPostRaceFights: (allSeries = false) => get(`/api/history/misc/post-race-fights${allSeries ? '?all_series=1' : ''}`),
  historyMiscPoleAwards: () => get('/api/history/misc/pole-awards'),
  historyMiscDominantRaces: () => get('/api/history/misc/dominant-races'),
  seriesInfo: () => get('/api/series'),
  updateSeries: (body) => post('/api/commissioner/series', body),
  seriesSettings: () => get('/api/commissioner/series-settings'),
  driverCountries: () => get('/api/driver-countries'),
  updateSeriesSettings: (key, data) => post(`/api/commissioner/series-settings/${key}`, { data }),
  ownCarSchedule: (key) => get(`/api/commissioner/own-car-schedule/${key}`),
  saveOwnCarSchedule: (key, weeks) => post(`/api/commissioner/own-car-schedule/${key}`, { weeks }),
  // International / player-made series: create, get, update, add_track,
  // update_track, remove_track, delete.
  extraSeries: (action, key, data) => post(`/api/commissioner/extra-series/${action}`, { key: key ?? null, data: data || {} }),
  olympicMedals: () => get('/api/history/olympic-medals'),
  minigame: () => get('/api/team/minigame'),
  playMinigame: (data) => post('/api/team/minigame', { key: null, data }),
  exportSeries: (key) => get(`/api/commissioner/series-export/${encodeURIComponent(key)}`),
  importSeries: (data) => post('/api/commissioner/series-import', { key: null, data }),
  knownDriverNames: () => get('/api/known-driver-names'),

  // Save / Load
  saveGame: (slotName) => post('/api/save', { slot_name: slotName }),
  listSaves: () => get('/api/saves'),
  loadGame: (slotName) => post('/api/load', { slot_name: slotName }),
  deleteSave: (slotName) => del(`/api/saves/${encodeURIComponent(slotName)}`),
  // exportSave resolves to the save file (a Blob, or its bytes); importSave
  // takes the File.
  exportSave: (slotName) => engineFileCall({ type: 'export', slot: slotName }),
  saveStatus: () => get('/api/save-status'),
  importSave: (slotName, file) => engineFileCall({ type: 'import', slot: slotName, file }),

  // App-wide settings (autosave)
  appSettings: () => get('/api/app-settings'),
  trophyCase: () => get('/api/trophy-case'),
  trophies: (holder) => get(`/api/trophy-case/trophies${holderQuery(holder, '?')}`),
  trophy: (race, holder) => get(`/api/trophy-case/trophy?race=${encodeURIComponent(race)}${holderQuery(holder, '&')}`),
  collectibles: (holder) => get(`/api/trophy-case/collectibles${holderQuery(holder, '?')}`),
  collectible: (id, holder) => get(`/api/trophy-case/collectible?id=${encodeURIComponent(id)}${holderQuery(holder, '&')}`),
  trophyHolders: () => get('/api/trophy-case/holders'),
  tradingCardSet: (year) => get(`/api/trophy-case/set/${year}`),
  myTradingCards: ({ driver, team } = {}) => get(`/api/trophy-case/cards${driver ? `?driver=${encodeURIComponent(driver)}` : team ? `?team=${encodeURIComponent(team)}` : ''}`),
  tradingCard: (id) => get(`/api/trophy-case/card?id=${encodeURIComponent(id)}`),
  openPacks: (count = 1, index = null) => post('/api/trophy-case/open', { count, index }),
  pickTradingCard: (id) => post('/api/trophy-case/pick', { id }),
  sellCard: (id, count = 1) => post('/api/trophy-case/sell', { id, count }),
  sellCards: (cards) => post('/api/trophy-case/sell-many', { cards }),
  sellDuplicateCards: () => post('/api/trophy-case/sell-duplicates', {}),
  buyCardPack: (year, type, count = 1) => post('/api/trophy-case/buy-pack', { year, type, count }),
  buyCard: (id) => post('/api/trophy-case/buy-card', { id }),
  updateAppSettings: (payload) => post('/api/app-settings', payload),
};

export { ApiError };
