"""Real-life history, on or off (Customize League > Settings).

engine.real_history is True in every league unless it was created without it.
Off, nobody has done anything yet when the league begins: no past champions,
wins, records, Hall of Famers, legends cards or throwbacks. The drivers and
teams are the same (with the same ratings), but their careers start at zero.

Everything the game knows about real life is in the tables below. apply()
empties them (in place, so whatever reads them sees it) for a league without
history and fills them again for one that has it. It runs whenever a league
is loaded.
"""
from . import engine

ENGINE = (
    "HOF_HISTORICAL_CLASSES", "HOF_SEED_CANDIDATES", "HOF_LEGEND_NUMBERS", "LEGEND_CAR_NUMBERS", "DRIVER_ACCOMPLISHMENT_SEEDS", "ACCOMPLISHMENTS_2026",
    "PRE_2026_CUP_CAREER_STATS", "CUP_STATS_2026", "CUP_WINNERS_2026", "REAL_LIFE_CHAMPIONS", "REAL_LIFE_ARCA_CHAMPIONS", "REAL_LIFE_CHAMPION_ICONS",
    "REAL_LIFE_ARCA_CHAMPION_ICONS", "ALL_TIME_WINS_BASELINE", "REAL_WORLD_DAYTONA_500_WINNERS", "REAL_CUP_NUMBER_STARTS", "SENIOR_SERIES_REAL_RETIREES",
    "REAL_CUP_WINNER_COUNTRIES", "REAL_DAYTONA_500_WIN_COUNTS", "REAL_SOUTHERN_500_WIN_COUNTS", "REAL_CAR_GENERATIONS", "REAL_MPD_HISTORY",
    "REAL_MPD_NUMBERS", "REAL_MPD_COLORS", "BASE_THROWBACKS", "CAREER_WIN_FIXES", "MANUFACTURER_FIRST_CUP_YEAR", "REAL_RACING_FAMILY_APPEAL",
)
API = (
    "SEED_WINS_NATIONAL", "SEED_WINS_TRUCK", "SEED_WINS_ARCA", "SEED_STARTS", "SEED_IRON_MAN_ALL_TIME", "SEED_IRON_MAN_ACTIVE", "LOWER_SERIES_HOF_LEGENDS",
    "SEED_TRACK_WINS", "SEED_TRACK_WINS_LATE_2026",
)
LEGENDS = ("MORE_WINNERS", "CARS", "CAREER_WINS")

_tables = []       # [(the live table, a copy of what's in it, what's left without history)]
_applied = True    # what the tables are set for


def _load():
    from . import api_adapters, legend_cars
    left = {
        "SEED_STARTS": {"cup": []},
        "REAL_CUP_WINNER_COUNTRIES": {"USA", "United States"},
        # (only the car they're racing now)
        "REAL_CAR_GENERATIONS": {7: engine.REAL_CAR_GENERATIONS[7]},
    }
    for module, names in ((engine, ENGINE), (api_adapters, API), (legend_cars, LEGENDS)):
        for name in names:
            table = getattr(module, name)
            _tables.append((table, table.copy(), left.get(name, type(table)())))


def _fill(table, content):
    table.clear()
    if isinstance(table, list):
        table.extend(content)
    else:
        table.update(content)


def apply(on):
    """Set the tables for a league with (or without) real-life history."""
    global _applied
    on = on is not False
    engine.real_history = on
    if on == _applied:
        return
    if not _tables:
        _load()
    for table, real, left in _tables:
        _fill(table, real if on else left)
    _applied = on
    from . import card_sets, collectibles, trading_cards
    trading_cards._legends_cache["key"] = None
    trading_cards._set_cache["key"] = None
    card_sets._cache["key"] = None
    collectibles._cache["key"] = None
    engine.clear_request_caches()


def clear_new_league(state):
    """A new league without history, before it's loaded: careers at zero, an
    empty Hall of Fame, and every team in its first season."""
    for row in (state.get("career_stats") or {}).values():
        for key, value in row.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                row[key] = 0
    state["hall_of_fame_inductees"] = []
    for team in state.get("teams") or []:
        team["founded_year"] = state["current_year"]


def finish_new_league():
    """Once it's set up: nobody has retired yet, and owners have no "since"
    from before the league."""
    engine.retired_drivers_history.clear()
    for team in engine.teams:
        for owner in team.get("owners") or []:
            if owner.get("since") and int(owner["since"]) < engine.league_start_year:
                owner["since"] = None
