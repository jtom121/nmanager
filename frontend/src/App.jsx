import React, { useEffect } from 'react';
import { HashRouter, Routes, Route, useLocation } from 'react-router-dom';
import { GameProvider, useGame } from './GameContext';
import Layout from './components/Layout';
import { Loading } from './components/Common';
import PopupKeys from './components/PopupKeys';
import ManufacturerModalHost from './components/ManufacturerModalHost';

import MenuPage from './pages/MenuPage';
import NascarNewsPage from './pages/NascarNewsPage';
import AllStarPage from './pages/AllStarPage';
import EditorPage from './pages/EditorPage';
import CommissionerPage from './pages/CommissionerPage';
import MyTeamPage from './pages/MyTeamPage';
import UpgradeShopPage from './pages/UpgradeShopPage';
import TeamsDriversRatingsPage from './pages/TeamsDriversRatingsPage';
import RaceWeekendPage from './pages/RaceWeekendPage';
import SkipAheadPage from './pages/SkipAheadPage';
import StandingsPage from './pages/StandingsPage';
import SchedulePage from './pages/SchedulePage';
import OffseasonPage from './pages/OffseasonPage';
import HistoryPage from './pages/HistoryPage';
import TrophyCasePage from './pages/TrophyCasePage';
import SavesPage from './pages/SavesPage';
import SettingsPage from './pages/SettingsPage';
import { getEngineStatus, onEngineStatus, onAppUpdate, applyAppUpdate, lastStop, clearLastStop } from './api/client';

function RequireLeague({ children }) {
  const { hasActiveLeague, checking } = useGame();

  if (checking || hasActiveLeague === null) return <Loading label="CHECKING LEAGUE STATUS..." />;

  if (!hasActiveLeague) {
    return (
      <div className="box">
        <div className="box-title">NO ACTIVE LEAGUE</div>
        <p>Start a new league or load a save from the Menu page first.</p>
      </div>
    );
  }

  return children;
}

function AppRoutes() {
  const { checkActiveLeague, hasActiveLeague, refreshMenuState, refreshTeamStatus } = useGame();
  const location = useLocation();

  // Initial check, once, on app load.
  useEffect(() => {
    checkActiveLeague();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // On every subsequent navigation, quietly re-sync menuState/teamStatus
  // (header badge, Menu page budget, etc.) with whatever the backend
  // actually has -- a budget/race-progress change made on one page (Race
  // Weekend, Skip Ahead, Upgrade Shop) should never look stale just
  // because the user navigated to a different page afterward, without
  // requiring every single action handler to remember to call
  // refreshTeamStatus() itself.
  useEffect(() => {
    if (hasActiveLeague) {
      refreshMenuState().catch(() => {});
      refreshTeamStatus().catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  return (
    <Layout>
      <PopupKeys />
      <Routes>
        <Route path="/" element={<MenuPage />} />
        <Route path="/news" element={<RequireLeague><NascarNewsPage /></RequireLeague>} />
        <Route path="/allstar" element={<RequireLeague><AllStarPage /></RequireLeague>} />
        <Route path="/editor" element={<RequireLeague><EditorPage /></RequireLeague>} />
        <Route path="/commissioner" element={<RequireLeague><CommissionerPage /></RequireLeague>} />
        <Route path="/my-team" element={<RequireLeague><MyTeamPage /></RequireLeague>} />
        <Route path="/upgrade-shop" element={<RequireLeague><UpgradeShopPage /></RequireLeague>} />
        <Route path="/teams" element={<RequireLeague><TeamsDriversRatingsPage /></RequireLeague>} />
        <Route path="/race-weekend" element={<RequireLeague><RaceWeekendPage /></RequireLeague>} />
        <Route path="/skip-ahead" element={<RequireLeague><SkipAheadPage /></RequireLeague>} />
        <Route path="/standings" element={<RequireLeague><StandingsPage /></RequireLeague>} />
        <Route path="/schedule" element={<RequireLeague><SchedulePage /></RequireLeague>} />
        <Route path="/offseason" element={<RequireLeague><OffseasonPage /></RequireLeague>} />
        <Route path="/trophy-case" element={<RequireLeague><TrophyCasePage /></RequireLeague>} />
        <Route path="/history" element={<RequireLeague><HistoryPage /></RequireLeague>} />
        <Route path="/saves" element={<SavesPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Routes>
    </Layout>
  );
}

// The game engine starts in the browser (see api/client.js): this screen
// shows while it loads -- a few seconds normally, longer the very first
// time while the game downloads -- and the app appears once it's ready.
function EngineGate({ children }) {
  const [status, setStatus] = React.useState(getEngineStatus());
  React.useEffect(() => onEngineStatus(setStatus), []);
  if (status.stage === 'ready') return children;
  const failed = status.stage === 'error';
  const steps = ['python', 'game', 'saves'];
  const at = Math.max(0, steps.indexOf(status.stage));
  return (
    <div className="engine-gate">
      <div className="engine-gate-card">
        <div className="engine-gate-title">NMANAGER</div>
        {failed ? (
          <>
            <p className="engine-gate-text">The game couldn't start.</p>
            <p className="engine-gate-detail">
              If this is your first visit, check your internet connection — the game needs to download once
              before it can play offline.
            </p>
            <pre className="engine-gate-error">{String(status.detail || '').slice(0, 600)}</pre>
            <div className="cta-row" style={{ justifyContent: 'center' }}>
              <button className="cta" onClick={() => window.location.reload()}>TRY AGAIN</button>
            </div>
          </>
        ) : (
          <>
            <div className="engine-gate-bar"><span style={{ width: `${((at + 0.5) / steps.length) * 100}%` }} /></div>
            <p className="engine-gate-text">{typeof status.detail === 'string' ? status.detail : 'Starting...'}</p>
            <p className="engine-gate-detail">The first visit downloads the game (about 15 MB); after that it starts offline.</p>
          </>
        )}
      </div>
    </div>
  );
}

function UpdateBanner() {
  const [available, setAvailable] = React.useState(false);
  const [applying, setApplying] = React.useState(false);
  React.useEffect(() => onAppUpdate(setAvailable), []);
  if (!available) return null;
  return (
    <div className="update-banner">
      <span>A new version of NManager is ready.</span>
      <button className="cta" disabled={applying} onClick={() => { setApplying(true); applyAppUpdate(); }}>
        {applying ? 'UPDATING...' : 'UPDATE NOW'}
      </button>
    </div>
  );
}

// The app closed during Silly Season last time: say where, and what to do.
const STOPPED = {
  running: ['while Silly Season was running', "Your league is safe. It's back before Silly Season, so you can run it again."],
  storing: ['while the new season was being stored', 'Your league is safe. If it\'s still last season, run Silly Season again.'],
  showing: ['while showing the recap', 'Silly Season is done and your league is safe. The recap is under History > Silly Seasons.'],
};
function StoppedBanner() {
  const [stop, setStop] = React.useState(lastStop());
  if (!STOPPED[stop]) return null;
  return (
    <div className="update-banner">
      <span>NManager closed {STOPPED[stop][0]}. {STOPPED[stop][1]}</span>
      <button className="cta secondary" onClick={() => { clearLastStop(); setStop(null); }}>OK</button>
    </div>
  );
}

export default function App() {
  return (
    <EngineGate>
      <GameProvider>
        <HashRouter>
          <UpdateBanner />
          <StoppedBanner />
          <AppRoutes />
          <ManufacturerModalHost />
        </HashRouter>
      </GameProvider>
    </EngineGate>
  );
}
