import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useGame } from '../GameContext';

const BASE_NAV = [
  { to: '/', label: 'Home', end: true },
  { to: '__SEASON_ITEM__', label: '' }, // swapped based on season state
  { to: '/my-team', label: 'My Team' },
  { to: '/teams', label: 'Teams / Drivers' },
  { to: '/news', label: 'NASCAR News' },
  { to: '/standings', label: 'Standings' },
  { to: '/schedule', label: 'Schedule' },
  { to: '/history', label: 'History' },
  { to: '/trophy-case', label: 'Trophy Case' },
  { to: '/skip-ahead', label: 'Skip Ahead' },
  { to: '/saves', label: 'Save / Load' },
  { to: '/settings', label: 'Settings' },
  { to: '/editor', label: 'Editor' },
  { to: '/commissioner', label: 'Commissioner' },
];

export default function Layout({ children }) {
  const { menuState, teamStatus } = useGame();
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 4);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // Show "Race Weekend" during the season, "Offseason" when the season is
  // complete. Before any league is loaded (menuState is null) default to
  // Race Weekend so the slot isn't blank on first paint.
  const packs = menuState?.trophy_case?.on ? menuState.trophy_case.packs : 0;
  const seasonComplete = menuState?.season_complete ?? false;

  const navItems = BASE_NAV.map((item) =>
    item.to === '__SEASON_ITEM__'
      ? seasonComplete
        ? { to: '/offseason', label: 'Offseason' }
        : { to: '/race-weekend', label: 'Race Weekend' }
      : item
  );

  return (
    <div className="frame">
      <div className={`header${scrolled ? ' scrolled' : ''}`}>
        <h1>NManager Cup Series</h1>
        <div className="header-badges" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          {teamStatus && (
            <div className="badge badge-team">
              #{teamStatus.number} {teamStatus.team_name} — {teamStatus.budget < 0 ? '-' : ''}${Math.abs(teamStatus.budget).toLocaleString()}
            </div>
          )}
          {menuState && (
            <div className="badge">
              {menuState.season_complete
                ? `${menuState.current_year} — SEASON COMPLETE`
                : `${menuState.current_year} — RACE ${menuState.current_race_index + 1}/${menuState.total_races}`}
            </div>
          )}
        </div>
      </div>

      <nav className="nav-row main-nav">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) => `nav-btn${isActive ? ' active' : ''}`}
          >
            {item.label}
            {item.to === '/trophy-case' && packs > 0 && <span className="nav-count" title={`${packs} card pack${packs === 1 ? '' : 's'} to open`}>{packs}</span>}
          </NavLink>
        ))}
      </nav>

      {children}
    </div>
  );
}
