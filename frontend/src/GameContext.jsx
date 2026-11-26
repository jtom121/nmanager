import React, { createContext, useContext, useState, useCallback } from 'react';
import { api } from './api/client';

const GameContext = createContext(null);

export function GameProvider({ children }) {
  const [hasActiveLeague, setHasActiveLeague] = useState(null); // null = unknown yet
  const [menuState, setMenuState] = useState(null);
  const [checking, setChecking] = useState(true);
  const [teamStatus, setTeamStatus] = useState(null); // null = no player team yet

  const refreshMenuState = useCallback(async () => {
    try {
      const state = await api.menuState();
      setMenuState(state);
      setHasActiveLeague(true);
      return state;
    } catch (err) {
      if (err.status === 409) {
        setHasActiveLeague(false);
        setMenuState(null);
      }
      throw err;
    }
  }, []);

  // Separate from refreshMenuState because "no team yet" (404) is a normal,
  // expected state (spectator mode) -- not an error condition the way "no
  // active league" is, so this resolves to null rather than throwing.
  const refreshTeamStatus = useCallback(async () => {
    try {
      const status = await api.teamStatus();
      setTeamStatus(status);
      return status;
    } catch (err) {
      if (err.status === 404) {
        setTeamStatus(null);
        return null;
      }
      throw err;
    }
  }, []);

  const checkActiveLeague = useCallback(async () => {
    setChecking(true);
    try {
      await refreshMenuState();
      await refreshTeamStatus();
    } catch {
      // hasActiveLeague already set to false by refreshMenuState on 409;
      // any other error (e.g. backend unreachable) we just leave as unknown
      // and let pages surface their own connection errors.
    } finally {
      setChecking(false);
    }
  }, [refreshMenuState, refreshTeamStatus]);

  const startNewLeague = useCallback(async (settings) => {
    const state = await api.newLeague(settings);
    setMenuState(state);
    setHasActiveLeague(true);
    setTeamStatus(null);
    return state;
  }, []);

  const loadLeague = useCallback(async (slotName) => {
    const state = await api.loadGame(slotName);
    setMenuState(state);
    setHasActiveLeague(true);
    await refreshTeamStatus();
    return state;
  }, [refreshTeamStatus]);

  return (
    <GameContext.Provider
      value={{
        hasActiveLeague,
        menuState,
        checking,
        teamStatus,
        checkActiveLeague,
        refreshMenuState,
        refreshTeamStatus,
        startNewLeague,
        loadLeague,
      }}
    >
      {children}
    </GameContext.Provider>
  );
}

export function useGame() {
  const ctx = useContext(GameContext);
  if (!ctx) throw new Error('useGame must be used within a GameProvider');
  return ctx;
}
