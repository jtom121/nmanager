"""
Game state management for NManager.

The original NManager game (engine.py) was written as a single-player CLI
script: all game data lives in ~50 module-level global variables that are
read and mutated directly by hundreds of functions throughout the file.

Rather than rewrite all 405 functions to pass state explicitly (a massive,
error-prone undertaking), this module takes a different approach: it treats
engine.py's module globals AS the "currently active game," and provides
load_state()/dump_state() to swap a saved game's data in and out of those
globals before/after each request is handled.

This means: one game is "live" in the engine module at a time per server
process. For a local single-user app this is the right tradeoff -- it
preserves the original game logic untouched while giving us clean,
serializable save/load.

STATE_VARS below is the verified, complete list of mutable game-state
variables in engine.py. It was derived by:
  1. Parsing the module for all top-level assignments (ast.parse)
  2. Cross-checking every `global X` declaration inside functions
  3. Classifying each as either a fixed constant (ALL_CAPS tuning numbers,
     name pools, etc. -- shared and never reassigned during play) or real
     mutable game state (lowercase, mutated or reassigned during play)

`schedule` is included here (not treated as a fixed constant) because the
offseason schedule-shuffling system reassigns it via `global schedule`.

`current_race` and `team` are included even though they aren't initialized
at module level in engine.py -- they're created inside main(), which we
don't call. We initialize them ourselves in new_state().

PENDING_RACE_SESSION is a related but separate concept: it's NOT one of
engine.py's module globals (the original CLI held its in-progress race
weekend `session` dict as a local variable inside race_weekend_menu(),
never as global state, since the whole menu loop ran in one Python call).
For the web app, viewing the entry list, running qualifying, and running
the race are three separate HTTP requests, so that in-progress session has
to be held somewhere between them -- and per-request testing confirmed the
player wants it to survive save/load too (so saving mid-race-weekend and
reloading later resumes exactly where they left off, not a fresh restart).
It's handled by the same load_state()/dump_state()/serialize_for_json()/
deserialize_from_json() functions as everything else, just stored under
its own key alongside the STATE_VARS dict rather than as a 51st engine
global, since it isn't one.
"""

import copy
import secrets
import copy as _copy_module
import random
from . import engine, real_history

# Capture the engine's pristine initial values once at import time, before any
# game has run. new_state_dict() uses this instead of getattr(engine, name) so
# that starting a new game always resets to 2026 defaults regardless of what
# the current session has done to the engine globals.
_ENGINE_INITIAL_SNAPSHOT: dict = {}  # populated below after STATE_VARS is defined

STATE_VARS = [
    "released_season_repair_years",
    "schedule",
    "race_history",
    "current_year",
    "standings_history",
    "race_winner_history",
    "lower_series_race_archive",
    "driver_yearly_stats",
    "season_recap_history",
    "schedule_change_history",
    "silly_season_history",
    "flip_database",
    "photo_finish_database",
    "current_offseason_events",
    "is_offseason_running",
    "offseason_locked_seats",
    "offseason_locked_drivers",
    "offseason_displaced_full_time_drivers",
    "pending_announced_retirement_moves",
    "nascar_news_cache",
    "nascar_news_history",
    "season_preview_cache",
    "manufacturer_change_history",
    "charter_transfer_history",
    "team_history",
    "team_manufacturer_history",
    "new_car_generation_years",
    "new_manufacturers_joined",
    "manufacturers_left_nascar",
    "current_car_generation",
    "current_car_generation_start_year",
    "chase_active",
    "chase_field",
    "regular_season_standings",
    "chase_eliminated_drivers",
    "championship_format",
    "playoff_round",
    "playoff_field",
    "playoff_eliminated_drivers",
    "playoff_round_start",
    "lower_series_qualifying_runs",
    "race_victory_celebrations",
    "track_victory_celebrations",
    "street_course_teams",
    "road_ringer_replaced",
    "daytona_one_off_plan",
    "road_ringer_deals",
    "announced_deals",
    "exhibition_settings",
    "exhibition_weeks",
    "special_event_results",
    "special_event_progress",
    "finish_log_archive",
    "driver_timeline_notes",
    "car_generation_features",
    "car_generation_names",
    "driver_popularity",
    "rumor_tracker_log",
    "player_contract_news",
    "driver_personality",
    "personality_changed",
    "driver_rivalries",
    "cup_crew_chiefs",
    "pickem",
    "season_feuds",
    "league_evolution",
    "renamed_cup_winners",
    "real_history",
    "personality_version",
    "trophy_case",
    "real_mpd_names",
    "most_popular_driver_history",
    "track_location_overrides",
    "track_outline_overrides",
    "manufacturers_challenge_tracks",
    "manufacturer_color_overrides",
    "manufacturer_records",
    "minor_signings_history",
    "charter_system_enabled",
    "silly_season_enabled",
    "stages_enabled",
    "national_series_standings",
    "truck_series_standings",
    "national_series_last_result",
    "truck_series_last_result",
    "national_series_results_history",
    "truck_series_results_history",
    # ARCA Series (below the Truck Series).
    "arca_series_standings",
    "arca_series_last_result",
    "arca_series_results_history",
    "national_part_time_assignments",
    "truck_part_time_assignments",
    "lower_series_sidelined_drivers",
    "league_start_year",
    "league_seed",
    "season_released_drivers",
    "lower_series_win_history",
    "drivers",
    "free_agents",
    "free_agent_unsigned_years",
    "prospects",
    "standings",
    "season_stats",
    "career_stats",
    "retired_drivers_history",
    "driver_injuries",
    "injury_history",
    "driver_suspensions",
    "suspension_history",
    "suspension_news",
    "recovery_news",
    "injury_substitute_drivers",
    "injury_substitute_assignments",
    "active_injury_substitutes",
    "teams",
    "current_race",
    "team",
    "allstar_result_cache",
    "allstar_result_cache_history",
    "clash_result_cache",
    "clash_result_cache_history",
    "duel_result_cache",
    "duel_result_cache_history",
    "allstar_track_history",
    "hall_of_fame_inductees",
    "hof_pending_vote",
    "hof_vote_dismissed",
    "first_female_cup_winner",
    "signature_celebrations",
    "signature_celebrations_seeded",
    "hof_classes_backfilled",
    "hof_dev_titles_backfilled",
    "league_charter_total",
    "lower_series_entry_lists",
    "stage_cautions_enabled",
    "chase_enabled",
    "parity_mode",
    "commissioner_constraints",
    "commissioner_rules",
    "commissioner_audit_log",
    "brother_pairs_evaluated",
    "number_color_history",
    "retired_team_names",
    # Normally an ALL_CAPS name here would mean a fixed shared constant (see
    # module docstring), but league customization at creation makes these
    # two per-league instead of global, so they need to save/load with the
    # rest of the league's state rather than staying fixed at 26/10.
    "REGULAR_SEASON_RACES",
    "CHASE_RACES",
    # Same story as REGULAR_SEASON_RACES/CHASE_RACES above: normally-constant
    # tuning values that league customization makes per-league.
    "CHASE_FIELD_SIZE",
    "MAX_RACE_FIELD_SIZE",
    "CHASE_SEED_POINTS",
    "POINTS_SYSTEM",
    "STAGE_POINTS_SYSTEM",
    # National/Truck Series Chase: each season's field, plus the editable
    # field sizes (Commissioner) and race counts.
    "national_series_chase",
    "truck_series_chase",
    "NATIONAL_SERIES_CHASE_FIELD_SIZE",
    "TRUCK_SERIES_CHASE_FIELD_SIZE",
    "NATIONAL_SERIES_CHASE_RACES",
    "TRUCK_SERIES_CHASE_RACES",
    # The reserve race pool schedule changes draw from, and the street-course
    # rotation -- per league, so tracks added in the Editor are saved.
    "potential_races",
    "street_courses",
    "owner_chase_settings_history",
    "owner_standings_history",
    "pool_excluded_tracks",
    "arca_series_chase",
    "track_pool_version",
    "crown_jewel_race_names",
    # Which real-world rosters the league opened with (2027 for leagues made
    # since the 2027 rosters; older saves get 2026 on load), and that
    # league's first-season part-timers.
    "opening_roster_year",
    "first_season_part_timers",
    # Commissioner: most cars / charters one team may have.
    "MAX_TEAM_CARS",
    "ALLSTAR_BEFORE_RACE_INDEX",
    "DEFAULT_CHARTER_LIMIT",
    "driver_team_ownership_history",
    # Series on/off and names (Commissioner), ovals' infield road courses
    # (Editor), and the EV Series.
    "series_names",
    "series_enabled",
    "series_enabled_next",
    "track_road_courses",
    "ev_series_standings",
    "ev_series_last_result",
    "ev_series_results_history",
    "ev_series_chase",
    "ev_series_crossovers",
    "ev_series_numbers",
    "junior_series_standings",
    "junior_series_last_result",
    "junior_series_results_history",
    "junior_series_chase",
    "junior_series_numbers",
    "junior_series_full_time",
    # International Series and Commissioner-made series (definitions and
    # season data).
    "extra_series_defs",
    "extra_series_state",
    # Commissioner -> Series: each series' settings, and the Cup Series'
    # playoff points this season.
    "series_settings",
    "cup_playoff_points",
]

# Added after saves already existed: a save without them starts from the
# engine's pristine defaults (not whatever the previously loaded game left
# in the module).
SNAPSHOT_DEFAULT_VARS = {
    "driver_popularity",
    "rumor_tracker_log",
    "player_contract_news",
    "driver_personality",
    "personality_changed",
    "driver_rivalries",
    "cup_crew_chiefs",
    "pickem",
    "season_feuds",
    "league_evolution",
    "renamed_cup_winners",
    "real_history",
    "personality_version",
    "trophy_case",
    "real_mpd_names",
    "most_popular_driver_history",
    "car_generation_features",
    "car_generation_names",
    "series_settings",
    "cup_playoff_points",
    "extra_series_defs",
    "extra_series_state",
    "lower_series_race_archive",
    "released_season_repair_years",
    "national_series_chase",
    "truck_series_chase",
    "NATIONAL_SERIES_CHASE_FIELD_SIZE",
    "TRUCK_SERIES_CHASE_FIELD_SIZE",
    "NATIONAL_SERIES_CHASE_RACES",
    "TRUCK_SERIES_CHASE_RACES",
    "potential_races",
    "street_courses",
    "owner_chase_settings_history",
    "owner_standings_history",
    "pool_excluded_tracks",
    "crown_jewel_race_names",
    "first_season_part_timers",
    "league_charter_total",
    "lower_series_entry_lists",
    "stage_cautions_enabled",
    "MAX_TEAM_CARS",
    "ALLSTAR_BEFORE_RACE_INDEX",
    "DEFAULT_CHARTER_LIMIT",
    "driver_team_ownership_history",
    "arca_series_standings",
    "arca_series_last_result",
    "arca_series_results_history",
    "arca_series_chase",
    "national_part_time_assignments",
    "truck_part_time_assignments",
    "lower_series_sidelined_drivers",
    "hof_dev_titles_backfilled",
    "series_names",
    "series_enabled",
    "series_enabled_next",
    "track_road_courses",
    "ev_series_standings",
    "ev_series_last_result",
    "ev_series_results_history",
    "ev_series_chase",
    "ev_series_crossovers",
    "ev_series_numbers",
    "junior_series_standings",
    "junior_series_last_result",
    "junior_series_results_history",
    "junior_series_chase",
    "junior_series_numbers",
    "junior_series_full_time",
}

# Now that STATE_VARS is defined, capture the engine's pristine defaults.
_ENGINE_INITIAL_SNAPSHOT = engine._capture_initial_state(STATE_VARS)

# Variables whose engine.py representation is a `set`, which JSON can't
# serialize directly. We convert set <-> list at the save/load boundary only.
SET_VARS = {
    "offseason_locked_seats",
    "offseason_locked_drivers",
    "chase_eliminated_drivers",
    "playoff_eliminated_drivers",
    "injury_substitute_drivers",
    "brother_pairs_evaluated",
    "retired_team_names",
}

# Variables that are dicts keyed by integer year. JSON object keys are
# always strings, so we convert int keys <-> str keys at the save/load
# boundary only.
#
# Note: driver_yearly_stats is NOT here even though it has year data inside
# it -- it's keyed by driver NAME at the top level (driver_yearly_stats[name][year]),
# with year as the *inner* key. It gets its own handling below.
INT_KEYED_DICT_VARS = {
    "standings_history",
    "race_winner_history",
    "lower_series_race_archive",
    "season_recap_history",
    "most_popular_driver_history",
    "real_mpd_names",
    "schedule_change_history",
    "silly_season_history",
    "manufacturer_change_history",
    "charter_transfer_history",
    "allstar_result_cache_history",
    "clash_result_cache_history",
    "duel_result_cache_history",
    "allstar_track_history",
    "national_series_standings",
    "truck_series_standings",
    "lower_series_win_history",
    "national_series_chase",
    "truck_series_chase",
    "owner_chase_settings_history",
    "owner_standings_history",
    "arca_series_standings",
    "arca_series_chase",
    "national_part_time_assignments",
    "truck_part_time_assignments",
    "lower_series_sidelined_drivers",
    "ev_series_standings",
    "ev_series_chase",
    "ev_series_crossovers",
    "ev_series_numbers",
    "junior_series_standings",
    "junior_series_chase",
    "junior_series_numbers",
    "junior_series_full_time",
}

# Key used to store the in-progress race weekend session (entry list /
# qualifying / race-in-progress) inside the state dict. Not in STATE_VARS
# and not an engine.py attribute -- see the module docstring above for why.
# A value of None means "no race weekend currently in progress" (i.e. the
# player hasn't started viewing/qualifying/running the next race yet).
PENDING_RACE_SESSION_KEY = "pending_race_session"
PENDING_ALLSTAR_SESSION_KEY = "pending_allstar_session"


def _generate_missing_seat_drivers(state):
    """Customize League's Team Editor lets the user type any driver name
    into a seat, including one that doesn't exist yet in the driver list
    (they may not have gotten to the Drivers tab yet, or just typed a
    name they meant to add later). Rather than leaving that seat pointing
    at a ghost name with no actual driver record behind it -- which would
    break entry lists, standings, and pretty much everything else that
    looks a driver up by name -- generate a reasonable driver for each
    missing name at league creation, using the same spread engine.py's
    own generate_prospects() uses for a freshly generated driver.
    """
    teams_list = state.get("teams") or []
    drivers_list = state.get("drivers") or []
    known_names = {d.get("name") for d in drivers_list if d.get("name")}

    missing = []
    seen = set()
    for team in teams_list:
        for seat in team.get("seats", []):
            driver_name = str(seat.get("driver") or "").strip()
            if driver_name and driver_name not in known_names and driver_name not in seen:
                seen.add(driver_name)
                missing.append((driver_name, team.get("manufacturer") or "Chevrolet"))

    for driver_name, manufacturer in missing:
        skill = random.randint(65, 92)
        drivers_list.append({
            "name": driver_name,
            "age": random.randint(22, 40),
            "skill": skill,
            "consistency": random.randint(65, 92),
            "aggression": random.randint(65, 92),
            "intermediate": max(60, min(120, skill + random.randint(-10, 15))),
            "short_track": max(60, min(120, skill + random.randint(-10, 15))),
            "superspeedway": max(60, min(120, skill + random.randint(-10, 15))),
            "road_course": max(60, min(150, skill + random.randint(-20, 25))),
            "manufacturer": manufacturer,
            "contract_years": random.randint(1, 3),
        })

    state["drivers"] = drivers_list


def _seed_custom_driver_career_stats(state):
    """If Customize League's driver editor sets career_starts/career_wins
    for a driver, seed career_stats with those values so race recap text
    ("took his 3rd career win", "in his 45th career start") is accurate
    from the very first race -- without this, every custom driver would
    silently start at zero regardless of whether the player intended them
    to represent a rookie or a 15-year veteran."""
    drivers_list = state.get("drivers") or []
    stats = state.get("career_stats") or {}
    for d in drivers_list:
        raw_starts = d.get("career_starts")
        raw_wins = d.get("career_wins")
        if raw_starts is None and raw_wins is None:
            continue
        name = d.get("name")
        if not name:
            continue
        try:
            starts = max(0, int(raw_starts)) if raw_starts is not None else 0
        except (TypeError, ValueError):
            starts = 0
        try:
            wins = max(0, int(raw_wins)) if raw_wins is not None else 0
        except (TypeError, ValueError):
            wins = 0
        # A driver can't have won more races than they've started.
        wins = min(wins, starts) if starts > 0 else 0

        entry = stats.get(name, {})
        entry["wins"] = wins
        entry["starts"] = starts
        entry.setdefault("top5", 0)
        entry.setdefault("top10", 0)
        entry.setdefault("laps_led", 0)
        entry.setdefault("dnqs", 0)
        entry.setdefault("finish_total", 0)
        entry.setdefault("championships", 0)
        entry.setdefault("stage_wins", 0)
        entry.setdefault("avg_finish_starts", 0)
        stats[name] = entry
    state["career_stats"] = stats


def new_state_dict(settings: dict = None):
    """Build a brand-new game's state as a plain dict, before it's ever
    been loaded into engine.py. Mirrors what engine.py's module-level code
    already sets up, plus the two variables main() would otherwise set.

    `settings` (all optional, applied on top of the 2026/36-race default):
      - schedule_length: int, number of races (e.g. 26, 32, 36)
      - schedule_style: "default" | "modern" (modern swaps a few interior
        intermediate races for road/short tracks)
      - parity: "wide_open" | "default" | "dynasty"
      - chase_enabled: bool -- if False, the season is decided by points
        alone, no elimination playoff
      - start_year: int -- what year the league begins in. Note: some
        real-2025-carryover flavor (e.g. the one-time All-Star eligibility
        seed and real pre-2026 driver stats) is specifically tied to a
        2026 start and won't apply to a different start year.
      - custom_teams: list -- full replacement for the seed `teams` roster
        (same shape as engine.teams: name/manufacturer/car_rating/seats).
        Overrides schedule/parity-independent; skips nothing else.
      - custom_drivers: list -- full replacement for the seed `drivers`
        list (same shape as engine.drivers: name/age/skill/etc ratings).
      - custom_schedule: list -- full replacement for the season schedule
        (same shape as engine.schedule entries). When provided, this wins
        over schedule_length/schedule_style, and REGULAR_SEASON_RACES/
        CHASE_RACES scale off its length the same way schedule_length does.
      - real_history: bool -- if False, nothing that happened before the
        league exists (see real_history.py).
      - points_system: list[int] -- finishing-position race points, index 0
        = winner. Missing/short lists fall back to the engine default for
        the remaining positions.
      - stage_points_system: list[int] -- stage-finish bonus points, index
        0 = stage winner (top 10 only).
      - chase_field_size: int -- number of drivers who make the Chase /
        Playoff field. Only meaningful when chase_enabled.
    """
    settings = settings or {}
    state = {}
    for name in STATE_VARS:
        if name == "current_race":
            state[name] = 0
        elif name == "team":
            state[name] = None
        elif name in SET_VARS:
            state[name] = set()
        else:
            # Use the frozen initial snapshot so a new game always starts
            # at 2026 defaults, not at whatever the current session mutated.
            state[name] = copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get(name))
    state[PENDING_RACE_SESSION_KEY] = None
    state[PENDING_ALLSTAR_SESSION_KEY] = None
    state["real_history"] = settings.get("real_history") is not False
    real_history.apply(state["real_history"])

    start_year = settings.get("start_year")
    if isinstance(start_year, int) and start_year > 0:
        state["current_year"] = start_year
    # The year this league began in, kept separately from current_year
    # (which advances every season) so things that only apply to a
    # league's first season -- like a lower-series driver's known
    # real-world car number -- can tell which season that was.
    state["league_start_year"] = state["current_year"]
    # Each league's own random picks (see engine.league_seed).
    state["league_seed"] = secrets.token_hex(8)

    # These are read directly off the engine module by a lot of far-away
    # code (REGULAR_SEASON_RACES, CHASE_RACES, parity_mode), so a previous
    # league started in this same server process could have left them
    # somewhere other than the pristine default. Reset to defaults first,
    # then apply this league's settings on top -- never leave them stale.
    engine.REGULAR_SEASON_RACES = _ENGINE_INITIAL_SNAPSHOT.get("REGULAR_SEASON_RACES")
    engine.CHASE_RACES = _ENGINE_INITIAL_SNAPSHOT.get("CHASE_RACES")
    engine.parity_mode = "default"

    schedule_length = settings.get("schedule_length")
    if isinstance(schedule_length, int) and schedule_length > 0:
        state["schedule"] = engine.build_schedule_for_length(state["schedule"], schedule_length)
        # Chase field/regular-season length scale with a shorter or longer
        # schedule so the playoff still makes sense (roughly the same
        # proportion of the season as the 26-regular/10-chase/36-total
        # default), while always summing to exactly schedule_length.
        chase_races = max(4, round(schedule_length * (10 / 36)))
        regular_races = max(10, schedule_length - chase_races)
        if regular_races + chase_races > schedule_length:
            chase_races = max(4, schedule_length - regular_races)
        engine.REGULAR_SEASON_RACES = regular_races
        engine.CHASE_RACES = chase_races

    if settings.get("schedule_style") == "modern":
        state["schedule"] = engine.apply_modern_schedule_bias(state["schedule"])

    # A fully custom schedule (from the Customize League screen) replaces
    # whatever schedule_length/schedule_style built above, and re-derives
    # REGULAR_SEASON_RACES/CHASE_RACES from its own length the same way
    # schedule_length does.
    custom_schedule = settings.get("custom_schedule")
    if isinstance(custom_schedule, list) and len(custom_schedule) >= 4:
        state["schedule"] = copy.deepcopy(custom_schedule)
        length = len(custom_schedule)
        chase_races = max(4, round(length * (10 / 36)))
        regular_races = max(10, length - chase_races)
        if regular_races + chase_races > length:
            chase_races = max(4, length - regular_races)
        engine.REGULAR_SEASON_RACES = regular_races
        engine.CHASE_RACES = chase_races

    # A superspeedway never closes the season (a shortened or custom
    # schedule could end at one).
    engine.keep_superspeedway_out_of_finale(state["schedule"])
    # Each week's paint-scheme weekends (patriotic/pink/throwback) are
    # written onto it so they stay with the date.
    engine.ensure_schedule_week_flags(state["schedule"])

    # Every race gets its National/Truck entries (a custom schedule's races
    # may not have them).
    engine.ensure_lower_series_entries(state["schedule"], (state.get("potential_races"), state.get("street_courses")))

    custom_teams = settings.get("custom_teams")
    if isinstance(custom_teams, list) and len(custom_teams) >= 2:
        state["teams"] = copy.deepcopy(custom_teams)

    custom_drivers = settings.get("custom_drivers")
    if isinstance(custom_drivers, list) and len(custom_drivers) >= 2:
        state["drivers"] = copy.deepcopy(custom_drivers)
        # The default `prospects` pool is unrelated to a hand-curated custom
        # roster -- without this, the age-25/30 prospect cleanup a few lines
        # down would quietly graduate default-league prospects into a
        # driver list the user deliberately trimmed down.
        state["prospects"] = []

    if isinstance(custom_teams, list) and len(custom_teams) >= 2:
        _generate_missing_seat_drivers(state)

    if not state["real_history"]:
        real_history.clear_new_league(state)
    _seed_custom_driver_career_stats(state)

    parity = settings.get("parity")
    if parity in ("wide_open", "default", "dynasty"):
        engine.parity_mode = parity

    engine.chase_enabled = settings.get("chase_enabled") is not False
    state["chase_enabled"] = engine.chase_enabled
    state["parity_mode"] = engine.parity_mode
    state["commissioner_constraints"] = []
    state["commissioner_rules"] = {}
    state["commissioner_audit_log"] = []
    state["REGULAR_SEASON_RACES"] = engine.REGULAR_SEASON_RACES
    state["CHASE_RACES"] = engine.CHASE_RACES

    # Points payouts (finishing position + stage bonus) and the size of the
    # Chase/Playoff field are all per-league customizable. Reset to the
    # pristine default first (same reasoning as REGULAR_SEASON_RACES above),
    # then layer any override on top; a short custom points list keeps the
    # engine default for the positions it doesn't specify.
    default_points = _ENGINE_INITIAL_SNAPSHOT.get("POINTS_SYSTEM") or []
    default_stage_points = _ENGINE_INITIAL_SNAPSHOT.get("STAGE_POINTS_SYSTEM") or []
    default_field_size = _ENGINE_INITIAL_SNAPSHOT.get("CHASE_FIELD_SIZE") or 16

    points_system = settings.get("points_system")
    if isinstance(points_system, list) and points_system:
        merged = list(default_points)
        for i, val in enumerate(points_system):
            if i < len(merged) and isinstance(val, (int, float)):
                merged[i] = max(0, int(val))
        engine.POINTS_SYSTEM = merged
    else:
        engine.POINTS_SYSTEM = copy.deepcopy(default_points)

    stage_points_system = settings.get("stage_points_system")
    if isinstance(stage_points_system, list) and stage_points_system:
        merged = list(default_stage_points)
        for i, val in enumerate(stage_points_system):
            if i < len(merged) and isinstance(val, (int, float)):
                merged[i] = max(0, int(val))
        engine.STAGE_POINTS_SYSTEM = merged
    else:
        engine.STAGE_POINTS_SYSTEM = copy.deepcopy(default_stage_points)

    chase_field_size = settings.get("chase_field_size")
    if isinstance(chase_field_size, int) and 4 <= chase_field_size <= 40:
        engine.CHASE_FIELD_SIZE = chase_field_size
    else:
        engine.CHASE_FIELD_SIZE = default_field_size

    # CHASE_SEED_POINTS reseeds each Chase driver's points at the field's
    # size, so it must always have exactly CHASE_FIELD_SIZE entries -- the
    # default table's shape (leader +100, 2nd +75, then -5 per seed) is
    # regenerated at whatever size was chosen rather than sliced/padded.
    n = engine.CHASE_FIELD_SIZE
    seed_points = [2000] * n
    if n >= 1:
        seed_points[0] = 2100
    if n >= 2:
        seed_points[1] = 2075
    for i in range(2, n):
        seed_points[i] = max(2000, 2065 - 5 * (i - 2))
    engine.CHASE_SEED_POINTS = seed_points

    state["POINTS_SYSTEM"] = engine.POINTS_SYSTEM
    state["STAGE_POINTS_SYSTEM"] = engine.STAGE_POINTS_SYSTEM
    state["CHASE_FIELD_SIZE"] = engine.CHASE_FIELD_SIZE
    state["CHASE_SEED_POINTS"] = engine.CHASE_SEED_POINTS

    default_race_field_size = _ENGINE_INITIAL_SNAPSHOT.get("MAX_RACE_FIELD_SIZE") or 40
    race_field_size = settings.get("race_field_size")
    if isinstance(race_field_size, int) and 20 <= race_field_size <= 43:
        engine.MAX_RACE_FIELD_SIZE = race_field_size
    else:
        engine.MAX_RACE_FIELD_SIZE = default_race_field_size
    state["MAX_RACE_FIELD_SIZE"] = engine.MAX_RACE_FIELD_SIZE

    # Championship format: "chase" (default -- current 10-race
    # points-total playoff), "full_season" (chase_enabled False -- no
    # playoff, straight full-season points), or "playoffs" (the real
    # 2017-2025 NASCAR format -- 16 drivers, three 3-race elimination
    # rounds cutting to 12 then 8 then 4, and a winner-take-all
    # Championship 4 finale where whoever finishes best among the final
    # four wins the title regardless of points).
    championship_format = settings.get("championship_format")
    if championship_format not in ("chase", "full_season", "playoffs"):
        championship_format = "chase" if (settings.get("chase_enabled") is not False) else "full_season"
    engine.championship_format = championship_format
    engine.chase_enabled = championship_format in ("chase", "playoffs")
    state["championship_format"] = championship_format
    state["chase_enabled"] = engine.chase_enabled
    engine.playoff_round = 0
    engine.playoff_field = []
    engine.playoff_eliminated_drivers = set()
    state["playoff_round"] = 0
    state["playoff_field"] = []
    state["playoff_eliminated_drivers"] = set()

    # When False: no guaranteed race entries, no charter buying/selling --
    # see select_starting_field_no_charter_system() and
    # maybe_new_manufacturer_enters() for the alternate logic this drives.
    engine.charter_system_enabled = settings.get("charter_system_enabled") is not False
    state["charter_system_enabled"] = engine.charter_system_enabled

    # When False: the offseason completes without the AI-driven roster
    # restructuring (manufacturer changes, charter market, team closures,
    # and driver movement) -- see offseason()'s silly_season_enabled
    # branch, and api_run_silly_season() for how the Offseason page's
    # button changes to "Customize Silly Season."
    engine.silly_season_enabled = settings.get("silly_season_enabled") is not False
    state["silly_season_enabled"] = engine.silly_season_enabled

    # When False: no stages at all -- see run_race()'s stages_enabled branch.
    engine.stages_enabled = settings.get("stages_enabled") is not False
    state["stages_enabled"] = engine.stages_enabled
    engine.stage_cautions_enabled = settings.get("stage_cautions_enabled") is not False
    state["stage_cautions_enabled"] = engine.stage_cautions_enabled

    # The static seed `prospects` list includes some real Cup-experienced
    # veterans (up to age 40, some with 100+ real career starts) who were
    # never meant to be "prospects" -- engine.py already has
    # graduate_prospects_to_free_agents_age_25() / retire_unsigned_prospects_age_30()
    # to clean exactly this kind of entry out of the prospect pool, but
    # both only run once per OFFSEASON. A brand-new league would otherwise
    # let any team "promote" a 40-year-old veteran as an untested rookie
    # for the entire first season, since nothing enforces the age cutoff
    # before the first offseason ever runs. Run the same (already-tested)
    # cleanup here, once, at the moment of creation, by loading this draft
    # state into engine.py just long enough to call those functions, then
    # reading the corrected result back out.
    load_state(state)
    engine.graduate_prospects_to_free_agents_age_25()
    engine.retire_unsigned_prospects_age_30()
    # 2027 rosters: drivers retired before 2027, drivers off the 2027 sheets
    # racing part-time in the first season, and the Daytona 2027 one-offs
    # (settled right away in a league that doesn't start in 2027).
    engine.setup_2027_opening_league()
    # The first season's National/Truck Series numbers, known before race 1.
    engine.assign_lower_series_season_numbers()
    engine.ensure_team_owners()
    if not engine.real_history:
        real_history.finish_new_league()
    # A new league's charter count is what it starts with (load_state()
    # above treated it like an old save).
    engine.league_charter_total = None
    engine.init_league_charter_total()
    state = dump_state()
    state[PENDING_RACE_SESSION_KEY] = None
    state[PENDING_ALLSTAR_SESSION_KEY] = None

    return state


def get_league_defaults() -> dict:
    """Everything the Customize League screen needs to seed its editors,
    read from the pristine initial snapshot / fixed engine pools -- never
    from whatever league happens to be live in this process right now.
    Safe to call with no active game."""
    return {
        "teams": copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get("teams")),
        "drivers": copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get("drivers")),
        "schedule": copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get("schedule")),
        # The default track pools -- not whichever league is loaded, since
        # potential_races/street_courses are now saved per league.
        "track_pool": copy.deepcopy(
            (_ENGINE_INITIAL_SNAPSHOT.get("schedule") or [])
            + (_ENGINE_INITIAL_SNAPSHOT.get("potential_races") or [])
            + (_ENGINE_INITIAL_SNAPSHOT.get("street_courses") or [])
        ),
        "points_system": copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get("POINTS_SYSTEM")),
        "stage_points_system": copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT.get("STAGE_POINTS_SYSTEM")),
        "chase_field_size": _ENGINE_INITIAL_SNAPSHOT.get("CHASE_FIELD_SIZE"),
        "race_field_size": _ENGINE_INITIAL_SNAPSHOT.get("MAX_RACE_FIELD_SIZE"),
        "manufacturers": ["Chevrolet", "Ford", "Toyota", "Honda", "Nissan", "Subaru", "Dodge"],
    }


TRACK_POOL_VERSION = 1


def migrate_track_pool(state: dict):
    """One-time update (track_pool_version 0 -> 1) for saves from before
    dirt tracks were added and before dropped races went back into the
    reserve pool:
      - adds the new tracks (engine.ADDED_TRACKS_PACK_1) to the reserve pool;
      - puts back any original 2026 race (schedule or reserve pool) that a
        schedule change threw away, so a long-running save has ovals to
        add again. Untouchable races and street races are left out (the
        first never leave the schedule, the second have their own pool).
    A race whose track the save already knows (e.g. its type was changed in
    the Editor) takes that track's current type and length. Runs once: the
    version is stored in the save afterwards."""
    if state.get("track_pool_version", 0) >= TRACK_POOL_VERSION:
        return
    pools = [engine.schedule, engine.potential_races, engine.street_courses]
    known_race_names = {race.get("race_name") for pool in pools for race in pool}
    known_tracks = {}
    for pool in pools:
        for race in pool:
            known_tracks.setdefault(race.get("name"), race)
    originals = list(engine.ADDED_TRACKS_PACK_1)
    # The original 2026 lists (what this one-time repair was written for).
    originals += engine.SCHEDULE_2026
    originals += [r for r in engine.POTENTIAL_RACES_2026]
    for race in originals:
        if race.get("race_name") in known_race_names:
            continue
        if engine.is_untouchable_race(race) or engine.is_street_course(race):
            continue
        restored = dict(race)
        same_track = known_tracks.get(race.get("name"))
        if same_track:
            restored["type"] = same_track.get("type", restored.get("type"))
            if same_track.get("track_length") is not None:
                restored["track_length"] = same_track["track_length"]
        engine.potential_races.append(restored)
        known_race_names.add(race.get("race_name"))
    engine.track_pool_version = TRACK_POOL_VERSION
    state["track_pool_version"] = TRACK_POOL_VERSION


def release_state():
    """Drop the live league from the engine (its memory can be reused)
    before another one is loaded."""
    for name in STATE_VARS:
        setattr(engine, name, None)
    engine._CUP_WIN_NUMBERS_CACHE["key"] = None
    engine._CUP_WIN_NUMBERS_CACHE["index"] = {}
    try:
        engine._senior_cache.update(key=None, pool={})
        engine.lower_series_entry_lists = {}
    except Exception:
        pass


# The league load_state() last checked over, if nothing has changed it since:
# looking at pages one after another doesn't need the whole check (a third
# of a second in a long league, and several times that on a phone) again
# each time. Any request that can change the game forgets it first.
_LIVE_CHECKED = {"ok": False}


def forget_live_check():
    _LIVE_CHECKED["ok"] = False


def _already_live(state: dict):
    if not _LIVE_CHECKED["ok"]:
        return False
    missing = object()
    for name in STATE_VARS:
        ours, live = state.get(name, missing), getattr(engine, name, None)
        if ours is live:
            continue
        if isinstance(live, (int, float, str, bool)) and type(ours) is type(live) and ours == live:
            continue
        return False
    return True


def load_state(state: dict):
    if _already_live(state):
        engine.clear_request_caches()
        return
    _load_state(state)
    _LIVE_CHECKED["ok"] = True


def _load_state(state: dict):
    """Push a state dict into engine.py's module globals, making it the
    'live' game that all of engine.py's functions will read/write.
    pending_race_session isn't an engine.py global, so it isn't touched
    here -- the API layer (main.py) reads it directly from the state dict
    it's holding, the same way it already holds CURRENT_STATE itself."""
    for name in STATE_VARS:
        if name in state:
            value = state[name]
        elif name in SNAPSHOT_DEFAULT_VARS and name in _ENGINE_INITIAL_SNAPSHOT:
            value = copy.deepcopy(_ENGINE_INITIAL_SNAPSHOT[name])
        else:
            # Key missing from an older save — use the engine's current default
            # (deep-copied so we don't share mutable state with the module default).
            value = copy.deepcopy(getattr(engine, name, None))
        setattr(engine, name, value)
    real_history.apply(engine.real_history)
    engine.fix_misspelled_driver_names()
    # International / Commissioner-made series: the built-in ones in older
    # saves, and the series lists matching this league's.
    engine.ensure_extra_series()
    engine.ensure_series_settings()
    # Daytona week: this season's one-off cars (so they show and can be edited).
    engine.daytona_one_off_entries()
    # A driver left in two Cup seats by the old career-ending-injury
    # replacement keeps only his full-time one.
    engine.repair_duplicate_seat_drivers()
    # A Cup-list driver with no seat who isn't a free agent (an injury
    # substitute who was never put back, a seat cleared without releasing
    # its driver) goes back to free agency or the prospects.
    engine.release_unseated_cup_drivers()
    # Drivers still showing a make that has left NASCAR.
    engine.refresh_driver_makes_after_exits()
    # The player's team: contracts, crew chiefs and pit crews match the
    # seats (and saves from before the people system are converted).
    engine.sync_player_people()
    engine.chief_hook("ensure")
    engine.ensure_prospect_potentials()
    engine.ensure_personalities()
    engine.affiliate_series_prospects()
    engine.repair_owner_bonus_points()
    engine.repair_owner_chase_seed_points()
    engine.align_extra_series_plans_on_load()
    engine.repair_three_digit_numbers()
    engine.repair_mansfield_dirt()
    engine.rename_old_default_race_names()
    if engine.player_team_exists():
        engine.ensure_crew_chief_market()
    # Caches built from the previous game's history don't carry over (ids
    # of freed lists can be reused by the new state's).
    engine._CUP_WIN_NUMBERS_CACHE["key"] = None
    engine._CUP_WIN_NUMBERS_CACHE["index"] = {}
    # Saves from before the 2027 rosters opened with the 2026 ones.
    if "opening_roster_year" not in state:
        engine.opening_roster_year = 2026
    # Saves where two teams' cars ended up sharing a number (see
    # engine.resolve_duplicate_car_numbers()); idempotent.
    if not engine.is_offseason_running:
        engine.resolve_duplicate_car_numbers()
    # Chip Ganassi Racing was removed from the game (dormant copy in older
    # saves); idempotent.
    engine.remove_retired_dormant_teams()
    # A save whose schedule ends at a superspeedway: the finale swaps with a
    # race that hasn't been run yet (idempotent; skipped mid-offseason).
    if not engine.is_offseason_running:
        engine.keep_superspeedway_out_of_finale(first_movable_index=engine.current_race + 1)
    # Older saves: write each week's default scheme weekends onto it
    # (idempotent -- only missing flags are added).
    engine.ensure_schedule_week_flags()

    # Cheap and idempotent -- catches any seat whose driver changed since
    # colors were last assigned, no matter which code path changed it.
    engine.sync_number_colors()
    # Real 2026 colors only on the real 2026 cars (heals older saves).
    engine.repair_real_number_colors()
    # A save sitting between seasons (no race run yet) from before numbers
    # were set at the start of the season gets them now.
    if engine.current_race == 0:
        engine.assign_lower_series_season_numbers()
    else:
        # Part-timers' numbers, for a save made mid-season before they were
        # assigned up front (same numbers on every load).
        engine.assign_missing_lower_series_numbers()
    # Injuries end with the season (older saves carried them over).
    engine.heal_injuries_at_season_end(only_before_year=engine.current_year)
    # Every team has an owners list (older saves, teams founded since).
    engine.ensure_team_owners()
    engine.cleanup_excluded_brother_pairs()
    # Deterministic and idempotent -- every active team needs a Development
    # Series Car number, including saves from before that field existed.
    engine.ensure_team_development_numbers()
    # Heals saves where a driver ended up both seated in Cup and on the
    # free-agent list (an old off-track-suspension release bug).
    engine.repair_seated_free_agents()
    # New tracks + races lost to the old schedule-change bug (once).
    migrate_track_pool(state)
    # Released drivers' completed seasons showed "Free Agent" / "??".
    engine.repair_released_driver_season_rows()
    # Under-25 drivers released mid-season had their season wiped.
    engine.restore_wiped_released_driver_seasons()
    engine.repair_teams_with_departed_manufacturers()
    # NASCAR News keeps past weeks from the current season only.
    engine.prune_nascar_news_history()
    # National/Truck race names and lap counts (2027 data) on every race;
    # a save keeps the weekends each series already races.
    engine.ensure_lower_series_entries(engine.schedule, (engine.potential_races, engine.street_courses))
    engine.migrate_placeholder_arca_schedule()
    engine.fix_san_diego_length()
    engine.apply_late_cup_career_seeds()
    engine.fix_real_career_wins()
    engine.fix_senior_retiree_stats()
    # Every driver's home state/country (added later; same value each load).
    engine.ensure_driver_homes()
    engine.normalize_family_links()
    # The league's charter count (added later), so lost charters come back.
    engine.init_league_charter_total(from_save=True)
    # ARCA Series (added later): results list sized to the schedule, and a
    # save from before it gets ARCA drivers (same ones on every load).
    engine.ensure_arca_series_ready()
    engine.fit_ev_series_results_history()
    engine.fit_junior_series_results_history()
    # Real drivers' signature win celebrations (once per save).
    engine.seed_real_signature_celebrations()
    # A Hall of Fame ballot left waiting after the All-Star race (before the
    # automatic induction was fixed) is inducted now.
    engine.repair_missed_hof_induction()
    # ...and every class year that was skipped entirely, once per save.
    engine.backfill_missed_hof_classes()
    engine.correct_plaques()
    # National/Truck Series: a save whose regular season already ended
    # gets its Chase points reset now (idempotent; see
    # maybe_start_lower_series_chase()).
    for _series in ("national", "truck"):
        try:
            engine.maybe_start_lower_series_chase(_series)
        except Exception:
            pass
    # Average finish in the National/Truck standings (this season's rows
    # from before it was tracked, filled in from the saved results).
    engine.backfill_lower_series_finish_totals()
    engine.repair_lower_series_chase_fields()
    # Past seasons' full results kept compressed in memory (phones).
    engine.pack_season_archives()
    engine.clear_request_caches()


def export_league_bundle(state: dict) -> dict:
    """Build the shareable "league mod" JSON for the currently active
    league: teams, drivers, schedule, and points/chase configuration, plus
    the top-level settings needed to recreate it via new_state_dict(). This
    is deliberately NOT the full save (no history/standings/results) -- it's
    the customization someone else could load to start their own league
    with the same teams/drivers/schedule/points rules."""
    return {
        "format": "nmanager_custom_league",
        "version": 1,
        "settings": {
            "start_year": state.get("current_year"),
            "parity": state.get("parity_mode"),
            "chase_enabled": state.get("chase_enabled"),
            "real_history": state.get("real_history") is not False,
        },
        "custom_teams": state.get("teams"),
        "custom_drivers": state.get("drivers"),
        "custom_schedule": state.get("schedule"),
        "points_system": state.get("POINTS_SYSTEM"),
        "stage_points_system": state.get("STAGE_POINTS_SYSTEM"),
        "chase_field_size": state.get("CHASE_FIELD_SIZE"),
    }


def dump_state() -> dict:
    """Pull the current values of engine.py's module globals back out into
    a plain dict that refers to the live game's own objects -- no copying.
    This runs after every request that changes the game, and deep-copying
    the whole save each time took longer and longer as a league's history
    grew (about half a second per request by the 2050s). It doesn't need to
    copy: load_state() already hands these same objects to engine.py, so
    the live game and CURRENT_STATE always share them anyway.

    Anything that needs a frozen, independent copy -- one that won't change
    as the game keeps going -- uses snapshot_state(), or serialize_for_json()
    (which writing a save goes through, and which makes its own full copy).

    Callers that need to preserve an in-progress race session across this
    call must carry PENDING_RACE_SESSION_KEY over themselves (dump_state
    has no engine.py global to read it from) -- see main.py's race weekend
    endpoints, which read it from CURRENT_STATE before calling load_state()
    and write it back into the freshly dumped dict afterward."""
    return {name: getattr(engine, name) for name in STATE_VARS}


def snapshot_state() -> dict:
    """Like dump_state(), but a deep copy that later play can't change."""
    return copy.deepcopy(dump_state())


def _convert_sets_recursive(value):
    """Recursively convert any set found anywhere in a nested structure into
    a sorted list. Some state (e.g. team_history[...]['numbers']/['years'])
    contains sets nested inside dicts/lists that aren't top-level state
    variables, so a shallow, top-level-only conversion isn't enough."""
    if isinstance(value, set):
        try:
            return sorted(value)
        except TypeError:
            return list(value)
    if isinstance(value, dict):
        return {k: _convert_sets_recursive(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_convert_sets_recursive(v) for v in value]
    if isinstance(value, tuple):
        return tuple(_convert_sets_recursive(v) for v in value)
    if isinstance(value, (bytes, bytearray)):
        # Packed past-race blobs (engine._z_text reads either form).
        import base64
        return base64.b64encode(value).decode("ascii")
    return value


def serialize_for_json(state: dict) -> dict:
    """Convert a state dict (as produced by dump_state) into something
    json.dumps can handle directly: sets -> sorted lists (recursively, since
    sets can appear nested inside dicts/lists too), int dict keys -> str
    dict keys. Used right before writing to SQLite."""
    # _convert_sets_recursive rebuilds every dict/list/tuple it walks, so its
    # result is already a full copy, independent of the live game -- a
    # deepcopy first (as this used to do) just copied everything twice, and
    # was most of the time a save took.
    out = _convert_sets_recursive(state)
    for name in INT_KEYED_DICT_VARS:
        if name in out and isinstance(out[name], dict):
            out[name] = {str(k): v for k, v in out[name].items()}

    # driver_yearly_stats[driver_name][year] -> year is the *inner* key here,
    # not the top-level key, so it needs its own conversion pass.
    if "driver_yearly_stats" in out and isinstance(out["driver_yearly_stats"], dict):
        out["driver_yearly_stats"] = {
            driver: {str(year): year_stats for year, year_stats in yearly.items()}
            for driver, yearly in out["driver_yearly_stats"].items()
        }

    return out


def _restore_set_element(element):
    """JSON flattens tuples to lists. If a set's elements were tuples
    (e.g. offseason_locked_seats holds (team_name, seat_number) pairs),
    rebuild them as tuples so they're hashable again."""
    if isinstance(element, list):
        return tuple(_restore_set_element(e) for e in element)
    return element


def deserialize_from_json(state: dict, copy: bool = True) -> dict:
    """Reverse of serialize_for_json: turn the JSON-safe dict back into the
    shapes engine.py expects (sets, int-keyed dicts). copy=False reworks
    `state` itself (for a dict just read from a file, which nothing else
    uses) instead of copying it first -- half the memory for a big save."""
    out = _copy_module.deepcopy(state) if copy else state
    for name in SET_VARS:
        if name in out and isinstance(out[name], list):
            out[name] = {_restore_set_element(item) for item in out[name]}
    for name in INT_KEYED_DICT_VARS:
        if name in out and isinstance(out[name], dict):
            converted = {}
            for k, v in out[name].items():
                try:
                    converted[int(k)] = v
                except (TypeError, ValueError):
                    converted[k] = v
            out[name] = converted

    # Packed past-race blobs: base64 text in JSON, zlib bytes in the game.
    import base64 as _b64

    def _blobs(node, depth, whole=False):
        if depth > 5:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str) and (whole or (isinstance(k, str) and k.endswith("_z"))) and len(v) > 16:
                    try:
                        node[k] = _b64.b64decode(v, validate=True)
                    except Exception:
                        pass
                elif isinstance(v, (dict, list)):
                    _blobs(v, depth + 1, whole)
        elif isinstance(node, list):
            for v in node:
                if isinstance(v, (dict, list)):
                    _blobs(v, depth + 1, whole)
    for name in ("race_winner_history", "lower_series_race_archive", "special_event_results"):
        _blobs(out.get(name), 0)
    for by_year in (out.get("finish_log_archive") or {}).values():
        _blobs(by_year, 0, whole=True)

    # team_history[team]["drivers"][driver]["numbers"/"years"] are sets in
    # engine.py (mutated with .add() in record_team_history_from_completed_season),
    # but get flattened to lists by serialize_for_json. Restore them here so
    # a loaded save doesn't crash the next time that function runs.
    if "team_history" in out and isinstance(out["team_history"], dict):
        for team_record in out["team_history"].values():
            drivers = team_record.get("drivers") if isinstance(team_record, dict) else None
            if not isinstance(drivers, dict):
                continue
            for driver_record in drivers.values():
                if not isinstance(driver_record, dict):
                    continue
                if isinstance(driver_record.get("numbers"), list):
                    driver_record["numbers"] = set(driver_record["numbers"])
                if isinstance(driver_record.get("years"), list):
                    driver_record["years"] = set(driver_record["years"])

    # team_manufacturer_history is {team_name: {year: manufacturer}} -- the
    # year keys are nested one level below the team name, so they're not
    # covered by INT_KEYED_DICT_VARS above (that only restores top-level
    # keys). Restore them here the same way.
    if "team_manufacturer_history" in out and isinstance(out["team_manufacturer_history"], dict):
        for team_name, yearly in list(out["team_manufacturer_history"].items()):
            if not isinstance(yearly, dict):
                continue
            converted = {}
            for k, v in yearly.items():
                try:
                    converted[int(k)] = v
                except (TypeError, ValueError):
                    converted[k] = v
            out["team_manufacturer_history"][team_name] = converted

    # extra_series_state[key][field] is {year: ...} (engine.ensure_extra_series
    # fixes it on load too; restored here so the round trip is lossless).
    if isinstance(out.get("extra_series_state"), dict):
        for series_state in out["extra_series_state"].values():
            if not isinstance(series_state, dict):
                continue
            for field in ("standings", "chase", "numbers", "full_time", "plans"):
                yearly = series_state.get(field)
                if isinstance(yearly, dict):
                    converted = {}
                    for k, v in yearly.items():
                        try:
                            converted[int(k)] = v
                        except (TypeError, ValueError):
                            converted[k] = v
                    series_state[field] = converted

    # hall_of_fame_inductees[i]["biography"]["teams"] is a list of
    # (team_name, year_range) tuples in engine.py's hardcoded HOF data, but
    # JSON flattens tuples to lists just like everywhere else. Nothing
    # currently depends on these specifically being tuples (they're only
    # ever read for display), but restore them anyway so the round-trip is
    # actually lossless rather than silently changing element type.
    if "hall_of_fame_inductees" in out and isinstance(out["hall_of_fame_inductees"], list):
        for inductee in out["hall_of_fame_inductees"]:
            if not isinstance(inductee, dict):
                continue
            biography = inductee.get("biography")
            if not isinstance(biography, dict):
                continue
            teams = biography.get("teams")
            if isinstance(teams, list):
                biography["teams"] = [
                    tuple(entry) if isinstance(entry, list) else entry
                    for entry in teams
                ]

    # driver_yearly_stats[driver_name][year] -- year is the inner key here.
    # engine.py code (e.g. get_previous_cup_season_starts) compares this key
    # against an int year, so it must come back as an int, not a JSON string.
    if "driver_yearly_stats" in out and isinstance(out["driver_yearly_stats"], dict):
        for driver, yearly in out["driver_yearly_stats"].items():
            if not isinstance(yearly, dict):
                continue
            converted = {}
            for year_key, year_stats in yearly.items():
                try:
                    converted[int(year_key)] = year_stats
                except (TypeError, ValueError):
                    converted[year_key] = year_stats
            out["driver_yearly_stats"][driver] = converted

    return out
