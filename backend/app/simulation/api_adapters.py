"""
API adapter layer for NManager.

engine.py's simulation logic (race sim, silly season, history data builders,
etc.) is untouched and reused as-is. The ~17 functions in engine.py that used
input()/print() as a CLI menu loop are NOT called directly by the API --
instead, this module provides api_* functions that call the same underlying
data-building logic (create_race_session, run_qualifying, run_race,
build_season_recap, get_all_time_wins_leaderboard, etc.) and return plain
dicts/lists instead of printing formatted text.

Every function here assumes a game state has already been loaded into
engine.py's module globals via state.load_state() -- see main.py for where
that happens (once per request, via a dependency).
"""

import copy
import random
import time
import re
import uuid
from . import engine
from . import trading_cards


def _attach_saved_race_colors(saved, year, race_index):
    """Attach number badge colors to an already-completed saved race
    result dict, in place. Idempotent: a row/field that already has
    colors is left untouched. This matters for historical accuracy --
    without this guard, re-viewing an old race later would silently
    replace its colors with whatever the driver's car looks like *today*
    (colors drift over time via offseason rerolls and driver moves).
    Colors are meant to be captured once, at the moment the race was
    actually run, and stay frozen from then on."""
    if not saved:
        return saved
    seed_key = f"{year}-{race_index}"
    is_southern = engine.is_throwback_race(race_index)
    # Southern 500 keeps its throwback treatment even though it's also a
    # Chase race in the real (and this game's) schedule -- the specific
    # crown-jewel rule wins over the general Chase rule for that one race.
    # Race 32's pink schemes likewise win over the Chase rule.
    pink = engine.is_pink_race(race_index) and not is_southern and not engine.is_daytona_500(race_index)
    force_primary = (engine.is_daytona_500(race_index) or engine.chase_active) and not is_southern and not pink
    patriotic = engine.is_patriotic_race(race_index) and not force_primary and not is_southern
    throwback = is_southern
    _attach_race_result_number_colors(saved.get("results", []), year, race_index)
    _attach_race_result_number_colors(saved.get("stage_1_results", []), year, race_index)
    _attach_race_result_number_colors(saved.get("stage_2_results", []), year, race_index)
    _attach_race_result_number_colors(saved.get("stage_3_results", []), year, race_index)
    for row in saved.get("dnq_results", []):
        if "number_colors" not in row:
            row["number_colors"] = engine.get_number_colors_for_driver(row.get("driver")) if row.get("driver") else None
    for driver_key, number_key in [
        ("winner", "winner_number_colors"), ("pole", "pole_number_colors"),
        ("stage_1_winner", "stage_1_winner_number_colors"), ("stage_2_winner", "stage_2_winner_number_colors"),
        ("stage_3_winner", "stage_3_winner_number_colors"),
    ]:
        if number_key in saved:
            continue  # already frozen from a previous view/completion
        driver_name = saved.get(driver_key)
        if driver_name and driver_name != "N/A":
            if force_primary:
                saved[number_key] = engine.get_number_colors_for_driver(driver_name)
            elif pink and engine.race_uses_pink_colors(driver_name, seed_key):
                saved[number_key] = engine.get_pink_number_colors(driver_name, seed_key)
            elif patriotic and engine.race_uses_patriotic_colors(driver_name, seed_key):
                saved[number_key] = engine.get_patriotic_number_colors(driver_name, seed_key)
            elif throwback and engine.race_uses_throwback_colors(driver_name, seed_key):
                number = saved.get(f"{driver_key}_number")
                throwback_colors = engine.get_throwback_number_colors(number, seed_key)
                saved[number_key] = throwback_colors or engine.get_number_colors_for_driver(driver_name)
            elif engine.race_uses_alt_number_colors(driver_name, seed_key):
                saved[number_key] = engine.get_alt_number_colors(driver_name, seed_key)
            else:
                saved[number_key] = engine.get_number_colors_for_driver(driver_name)
        else:
            saved[number_key] = None
    return saved


def _attach_current_number_colors(rows, driver_key="driver"):
    """Attach each row's persistent (non-alt) number badge colors. Used
    for anything that isn't a specific race's results -- standings,
    rosters, entry lists, team status, etc. Always reflects the CURRENT
    color (unlike _attach_saved_race_colors, deliberately not frozen,
    since these represent "right now" state, not a historical snapshot).
    Rows without an actual car number (free agents, prospects) get None
    -- there's nothing to color."""
    for row in rows:
        driver_name = row.get(driver_key)
        has_number = "number" not in row or row.get("number") not in (None, "?", "")
        row["number_colors"] = engine.get_number_colors_for_driver(driver_name) if driver_name and has_number else None
    return rows


def _attach_race_result_number_colors(rows, year, race_index):
    """Attach number badge colors to a specific race's result rows.
    Special-race rules, in priority order:
      - Daytona 500 or any Chase race: every car shows its primary
        (current) colors -- no alt/patriotic/throwback overrides.
      - World 600: ~70% chance of a patriotic red/white/blue scheme.
      - Race 32: ~80% chance of a pink breast cancer awareness scheme
        (overrides the Chase rule, like the Southern 500).
      - Southern 500: ~80% chance of a throwback scheme actually worn by
        that car number in the past (falls back to current colors if no
        history exists for that number yet).
      - Every other race: the usual ~1/3 chance of an alternate scheme.
    Idempotent -- a row that already has colors attached (from when the
    race actually happened) is left alone, so historical results stay
    historically accurate rather than drifting to reflect today's colors
    on every future view."""
    seed_key = f"{year}-{race_index}"
    is_southern = engine.is_throwback_race(race_index)
    # Southern 500 keeps its throwback treatment even though it's also a
    # Chase race in the real (and this game's) schedule -- the specific
    # crown-jewel rule wins over the general Chase rule for that one race.
    # Race 32's pink schemes likewise win over the Chase rule.
    pink = engine.is_pink_race(race_index) and not is_southern and not engine.is_daytona_500(race_index)
    force_primary = (engine.is_daytona_500(race_index) or engine.chase_active) and not is_southern and not pink
    patriotic = engine.is_patriotic_race(race_index) and not force_primary and not is_southern
    throwback = is_southern
    for row in rows:
        if "number_colors" in row:
            continue  # already frozen
        driver_name = row.get("driver")
        if not driver_name:
            row["number_colors"] = None
            row["number_colors_alt"] = False
            continue
        if force_primary:
            row["number_colors"] = engine.get_number_colors_for_driver(driver_name)
            row["number_colors_alt"] = False
        elif pink and engine.race_uses_pink_colors(driver_name, seed_key):
            row["number_colors"] = engine.get_pink_number_colors(driver_name, seed_key)
            row["number_colors_alt"] = True
        elif patriotic and engine.race_uses_patriotic_colors(driver_name, seed_key):
            row["number_colors"] = engine.get_patriotic_number_colors(driver_name, seed_key)
            row["number_colors_alt"] = True
        elif throwback and engine.race_uses_throwback_colors(driver_name, seed_key):
            throwback_colors, throwback_info = engine.get_throwback_pick(row.get("number"), seed_key)
            if throwback_colors:
                row["number_colors"] = throwback_colors
                row["number_colors_alt"] = True
                row["number_colors_throwback"] = True
                if throwback_info:
                    row["throwback_info"] = throwback_info
            else:
                row["number_colors"] = engine.get_number_colors_for_driver(driver_name)
                row["number_colors_alt"] = False
        elif engine.race_uses_alt_number_colors(driver_name, seed_key):
            row["number_colors"] = engine.get_alt_number_colors(driver_name, seed_key)
            row["number_colors_alt"] = True
        else:
            row["number_colors"] = engine.get_number_colors_for_driver(driver_name)
            row["number_colors_alt"] = False
    return rows


# ---------------------------------------------------------------------------
# Menu state / league overview
# ---------------------------------------------------------------------------

def api_menu_state():
    season_complete = engine.current_race >= len(engine.schedule)
    next_race = None
    if not season_complete:
        track = engine.schedule[engine.current_race]
        track_name = track.get("name", "")
        race_display = engine.get_race_display_name(track)
        track_type = track.get("type", "intermediate")
        distance = engine.get_race_distance_miles(track)
        laps = track.get("laps", 0)
        track_length = track.get("track_length", 0)

        # Past winners at this specific track (from completed seasons)
        past_winners = []
        seen_winners = set()
        for year in sorted(engine.race_winner_history.keys(), reverse=True):
            for race in engine.race_winner_history[year]:
                if not race:
                    continue
                if race.get("track") == track_name or race.get("race_name") == race_display:
                    winner = race.get("winner")
                    if winner and winner not in seen_winners:
                        past_winners.append({"driver": winner, "year": year})
                        seen_winners.add(winner)
            if len(past_winners) >= 5:
                break

        # Short track-type context note
        type_notes = {
            "superspeedway": f"A {track_length}-mile superspeedway where drafting and track position decide everything.",
            "road_course": f"A technical road course of {track_length} miles where braking zones and setup variety separate the field.",
            "short_track": f"A {track_length}-mile short track that rewards mechanical grip and nerve under late restarts.",
            "dirt_track": f"A {track_length}-mile dirt track where short-track racers shine and car speed matters far less than car control.",
        }
        track_note = type_notes.get(track_type, f"A {track_length}-mile intermediate that rewards long-run speed and pit strategy.")
        if distance >= 500:
            track_note += f" At {distance} miles, endurance and fuel management will factor in."

        next_race = {
            "race_number": engine.current_race + 1,
            "name": race_display,
            "track": track_name,
            "type": track_type,
            "track_length": track_length,
            "laps": laps,
            "distance_miles": distance,
            "track_note": track_note,
            "past_winners": past_winners,
        }
    return {
        "current_year": engine.current_year,
        "current_race_index": engine.current_race,
        "total_races": len(engine.schedule),
        "regular_season_races": engine.REGULAR_SEASON_RACES,
        "season_complete": season_complete,
        "chase_active": engine.chase_active,
        "next_race": next_race,
        "allstar_available": api_allstar_is_available(),
        "allstar_completed": (
            engine.allstar_result_cache is not None
            and engine.allstar_result_cache.get("year") == engine.current_year
        ),
    }


# ---------------------------------------------------------------------------
# Teams / Drivers / Ratings
# ---------------------------------------------------------------------------

def api_view_teams():
    visible_team_rows = []
    for team_data in engine.teams:
        visible_seats = [
            seat for seat in team_data.get("seats", [])
            if engine.get_seat_status(seat) != "inactive"
        ]
        if not visible_seats:
            continue
        visible_seats = sorted(
            visible_seats,
            key=lambda seat: engine.sort_car_number_value(seat.get("number", "?")),
        )
        rows = []
        for seat in visible_seats:
            driver_name = seat.get("driver", "")
            driver_data = engine.get_driver_data(driver_name) if driver_name else None
            rows.append({
                "number": seat.get("number", "?"),
                "driver": driver_name or None,
                "status": engine.get_view_team_seat_status_label(seat),
                "skill": driver_data.get("skill") if driver_data else None,
                "age": driver_data.get("age") if driver_data else None,
            })
        for e in engine.team_daytona_one_offs(team_data.get("name")):
            driver_data = engine.get_driver_data(e["driver"]) or {}
            rows.append({"number": e["number"], "driver": e["driver"], "status": engine.one_off_race_name().upper(),
                         "skill": driver_data.get("skill"), "age": driver_data.get("age")})
        visible_team_rows.append({
            "name": team_data.get("name"),
            "manufacturer": team_data.get("manufacturer", "Unknown"),
            "car_rating": team_data.get("car_rating"),
            "rating": engine.get_team_view_rating(team_data, visible_seats),
            "seats": _attach_current_number_colors(rows),
        })
    visible_team_rows.sort(key=lambda row: (-row["rating"], row["name"] or ""))
    return visible_team_rows


# Real all-time National / Truck Series win totals from before the league
# began (top 10 in each); in-game wins are added on top.
SEED_WINS_NATIONAL = [
    {"driver": "Kyle Busch",       "wins": 102},
    {"driver": "Mark Martin",      "wins": 49},
    {"driver": "Kevin Harvick",    "wins": 47},
    {"driver": "Brad Keselowski",  "wins": 39},
    {"driver": "Carl Edwards",     "wins": 38},
    {"driver": "Jack Ingram",      "wins": 31},
    {"driver": "Joey Logano",      "wins": 30},
    {"driver": "Matt Kenseth",     "wins": 29},
    {"driver": "Justin Allgaier",  "wins": 28},
    {"driver": "Jeff Burton",      "wins": 27},
]
SEED_WINS_TRUCK = [
    {"driver": "Kyle Busch",       "wins": 69},
    {"driver": "Ron Hornaday Jr.", "wins": 51},
    {"driver": "Mike Skinner",     "wins": 28},
    {"driver": "Jack Sprague",     "wins": 28},
    {"driver": "Johnny Sauter",    "wins": 24},
    {"driver": "Corey Heim",       "wins": 23},
    {"driver": "Todd Bodine",      "wins": 22},
    {"driver": "Dennis Setzer",    "wins": 18},
    {"driver": "Greg Biffle",      "wins": 17},
    {"driver": "Ted Musgrave",     "wins": 17},
]


# Real-life all-time starts leaders before the league began (user-supplied).
# Cup totals merge with career_stats (already seeded with real-life Cup
# careers for drivers in the game); National/Truck totals are added to every
# start in this save.
# Real-life all-time ARCA wins leaders going into 2027 (user-supplied).
SEED_WINS_ARCA = [
    {"driver": "Frank Kimmel",   "wins": 80},
    {"driver": "Iggy Katona",    "wins": 79},
    {"driver": "Jack Bowsher",   "wins": 53},
    {"driver": "Nelson Stacy",   "wins": 43},
    {"driver": "Tim Steele",     "wins": 41},
    {"driver": "Les Snow",       "wins": 35},
    {"driver": "Ramo Stott",     "wins": 27},
    {"driver": "Bob Keselowski", "wins": 24},
    {"driver": "Harold Smith",   "wins": 23},
    {"driver": "Jack Farris",    "wins": 21},
]


SEED_STARTS = {
    "cup": [
        ("Richard Petty", 1184), ("Ricky Rudd", 906), ("Terry Labonte", 890), ("Dave Marcis", 883),
        ("Mark Martin", 882), ("Kyle Petty", 829), ("Bill Elliott", 828), ("Kevin Harvick", 826),
        ("Darrell Waltrip", 809), ("Jeff Gordon", 805),
    ],
    "national": [
        ("Jeremy Clements", 563), ("Kenny Wallace", 547), ("Justin Allgaier", 537), ("Jeff Green", 535),
        ("Jason Keller", 520), ("Mike Wallace", 497), ("Joe Nemechek", 453), ("Morgan Shepherd", 453),
        ("Ryan Sieg", 433), ("Tommy Houston", 417),
    ],
    "truck": [
        ("Matt Crafton", 593), ("Ron Hornaday Jr.", 360), ("Rick Crawford", 336), ("Johnny Sauter", 326),
        ("David Starr", 317), ("Terry Cook", 314), ("Dennis Setzer", 314), ("Jack Sprague", 297),
        ("Norm Benning", 260), ("Timothy Peters", 258),
    ],
}

# Iron Man streaks (consecutive Cup points-race starts). Real-life all-time
# top 5 (driver, races, from, through), and each driver's real active streak
# going into the league's first season -- the in-game streak counts on from it.
SEED_IRON_MAN_ALL_TIME = [
    ("Jeff Gordon", 797, 1992, 2015), ("Ricky Rudd", 788, 1981, 2005), ("Kevin Harvick", 784, 2002, 2023),
    ("Bobby Labonte", 704, 1993, 2013), ("Rusty Wallace", 697, 1984, 2005),
]
SEED_IRON_MAN_ACTIVE = {
    "Kyle Larson": 94, "Christopher Bell": 252, "Denny Hamlin": 56, "Ryan Blaney": 397, "Tyler Reddick": 252,
    "William Byron": 324, "Bubba Wallace": 146, "Austin Cindric": 180, "Daniel Suarez": 251, "Noah Gragson": 108,
    "Michael McDowell": 367, "Ty Gibbs": 144, "Josh Berry": 108, "Zane Smith": 108, "Austin Hill": 24,
    "Alex Bowman": 29, "Joey Logano": 648, "Todd Gilliland": 180, "Connor Zilisch": 36, "Erik Jones": 96,
    "Justin Haley": 1, "Carson Hocevar": 0, "Chase Elliott": 129, "A.J. Allmendinger": 72, "Chris Buescher": 165,
    "Ryan Preece": 144, "Austin Dillon": 229, "Ross Chastain": 216, "Brad Keselowski": 616, "Cole Custer": 72,
    "John Hunter Nemechek": 108, "Ty Dillon": 72, "Ricky Stenhouse Jr.": 436, "Riley Herbst": 10,
    "Shane van Gisbergen": 72, "Cody Ware": 72, "J.J. Yeley": 1, "Casey Mears": 1, "Chad Finchum": 1,
    "Chase Briscoe": 216, "Corey Heim": 1,
}


def get_most_starts(series_key, limit=10):
    """All-time starts leaders for a series: [{driver, starts}]. Cup: the
    real-life leaders merged with every Cup career on record (career_stats,
    retired drivers' saved stats), taking the larger total per driver.
    National/Truck: real-life totals plus every start in this save."""
    totals = {}
    if series_key == "cup":
        totals = {name: starts for name, starts in SEED_STARTS["cup"]}
        for name, stats in engine.career_stats.items():
            totals[name] = max(totals.get(name, 0), stats.get("starts", 0))
        for retired in engine.retired_drivers_history:
            name = retired.get("name")
            if name:
                totals[name] = max(totals.get(name, 0), (retired.get("stats") or {}).get("starts", 0))
    else:
        totals = {name: starts for name, starts in SEED_STARTS.get(series_key, [])}
        for year_rows in engine.lower_series_standings_dict(series_key).values():
            for name, stats in (year_rows or {}).items():
                totals[name] = totals.get(name, 0) + (stats.get("starts", 0) or 0)
    ranked = sorted(((n, s) for n, s in totals.items() if s > 0), key=lambda item: -item[1])
    return [{"driver": n, "starts": s} for n, s in ranked[:limit]]


def api_misc_rookies_of_the_year():
    """Each completed league season's Cup Rookie of the Year (newest first):
    number and team that season, and their final standings position,
    points, wins, top 5s and top 10s."""
    rows = []
    for year in sorted(engine.standings_history.keys(), reverse=True):
        name = (engine.season_recap_history.get(year) or {}).get("rookie_of_year")
        if not name or name == "N/A":
            continue
        standings_list = engine.standings_history.get(year) or []
        entry = next((e for e in standings_list if e.get("driver") == name), {}) or {}
        number = entry.get("number")
        rows.append({
            "year": year,
            "driver": name,
            "number": number,
            "number_colors": entry.get("number_colors") or (engine.get_historical_number_colors(number) if number not in (None, "") else None),
            "team": entry.get("team"),
            "position": entry.get("position"),
            "points": entry.get("points"),
            "wins": entry.get("wins", 0),
            "top5": entry.get("top5", 0),
            "top10": entry.get("top10", 0),
        })
    return rows


def api_misc_iron_man_streaks():
    """Consecutive Cup points-race starts. Walks every completed Cup race in
    order: a start extends the driver's streak, missing a race (not entered,
    DNQ, injured...) ends it. Real-life active streaks are each driver's
    count going into the league's first race. Returns the top 5 all-time
    (real-life records plus every in-game streak, active ones included) and
    the top 5 active streaks."""
    first_year = engine.league_start_year
    races = engine.get_completed_race_stream()
    retired = {r.get("name") for r in engine.retired_drivers_history if r.get("name")}
    # driver -> [count, start_year, start_is_estimate]
    current = {}
    for name, count in SEED_IRON_MAN_ACTIVE.items():
        if count > 0:
            # Seasons back to the streak's start, at a full 36-race season
            # each (an estimate: the real start isn't known).
            current[name] = [count, first_year - -(-count // 36), True]
    ended = []
    last_year = {}
    for item in races:
        starters = {r.get("driver") for r in item["race"].get("results", []) if r.get("driver")}
        for name in list(current):
            if name not in starters:
                count, since, estimated = current.pop(name)
                ended.append({"driver": name, "races": count, "from": since, "through": last_year.get(name, first_year - 1), "estimated": estimated})
        for name in starters:
            if name in current:
                current[name][0] += 1
            else:
                current[name] = [1, item["year"], False]
            last_year[name] = item["year"]
    # A retired driver's streak is over even before the next race is run.
    active = []
    for name, (count, since, estimated) in current.items():
        row = {"driver": name, "races": count, "from": since, "through": last_year.get(name, first_year - 1), "estimated": estimated}
        if name in retired:
            ended.append(row)
        else:
            active.append(dict(row, active=True))
    all_time = [
        {"driver": d, "races": n, "from": a, "through": b, "estimated": False, "real_life": True}
        for d, n, a, b in SEED_IRON_MAN_ALL_TIME
    ]
    best = {}
    for row in all_time + ended + active:
        if row["driver"] not in best or row["races"] > best[row["driver"]]["races"]:
            best[row["driver"]] = row
    all_time_top = sorted(best.values(), key=lambda r: -r["races"])[:5]
    active_top = sorted(active, key=lambda r: -r["races"])[:5]
    return {"all_time": all_time_top, "active": active_top}


def get_lower_series_career_wins(series_key):
    """{driver: career wins} in the National ("national") or Truck ("truck")
    Series: the real pre-league totals above plus every win in this save
    (lower_series_win_history, plus this season's results). Insertion order
    keeps the real list's order first, so ties sort the same way."""
    won = {}   # (year, race_index) -> winner, one per race
    for year, year_wins in engine.lower_series_win_history.items():
        for w in year_wins:
            if w.get("series") == series_key:
                won[(year, w.get("race_index"))] = w.get("driver")
    history = engine.lower_series_results_history_list(series_key)
    for race_index, result in enumerate(history):
        if result and result.get("results"):
            won.setdefault((result.get("year", engine.current_year), race_index), result["results"][0]["driver"])
    seed_rows = {"national": SEED_WINS_NATIONAL, "truck": SEED_WINS_TRUCK, "arca": SEED_WINS_ARCA}.get(series_key, [])
    totals = {row["driver"]: row["wins"] for row in seed_rows}
    for driver in won.values():
        if driver:
            totals[driver] = totals.get(driver, 0) + 1
    return totals


def _car_number_sort_key(number):
    """Car-number order: 0, 00, 1, 2, ... 99; no number last."""
    text = str(number) if number not in (None, "", "?", "??") else ""
    if text.isdigit():
        return (0, int(text), len(text))
    return (1, 0, 0) if not text else (0, 999, len(text))


def api_view_drivers():
    """The Teams/Drivers page's Drivers tab, split by series and sorted by
    car number:
      - cup: everyone in a Cup car this season, Career Wins = Cup wins.
      - national / truck: that series' full-time drivers this season, with
        the car number and make they run there, Career Wins = wins in that
        series. Numbers are set when the season begins; only a driver who
        joins a series after that (e.g. added in the Editor) shows none
        until that series' next race.
    """
    cup_rows = []
    for team_data in engine.teams:
        if team_data.get("closed"):
            continue
        for seat in team_data.get("seats", []):
            driver_name = seat.get("driver")
            if not driver_name or engine.is_inactive_seat(seat):
                continue
            driver_data = engine.get_driver_data(driver_name) or {}
            cup_rows.append({
                "name": driver_name,
                "number": seat.get("number"),
                "team": team_data.get("name"),
                "rating": driver_data.get("skill"),
                "age": driver_data.get("age"),
                "career_wins": engine.career_stats.get(driver_name, {}).get("wins", 0),
            })
    cup_rows.sort(key=lambda r: (_car_number_sort_key(r["number"]), r["name"]))
    _attach_current_number_colors(cup_rows, driver_key="name")

    def lower_rows(series_key):
        wins = get_lower_series_career_wins(series_key)
        year_key = str(engine.current_year)
        rows = []
        members = [(name, source, None) for name, source in engine.get_lower_series_regular_entries(series_key).items()]
        if series_key in engine.PART_TIME_SERIES:
            # Part-timers who share their team's development car.
            for name, team_name in engine.get_part_time_assignment_map(series_key).items():
                source = engine.get_lower_series_source(name)
                if source:
                    members.append((name, source, team_name or ""))
        elif series_key == "arca":
            # ARCA drivers under 18 race part-time.
            for p in engine.prospects:
                if 15 <= p.get("age", 99) < 18 and engine.get_driver_lower_series(p.get("name")) == "ARCA Series":
                    members.append((p["name"], p, ""))
        for name, source, part_time_team in members:
            if not isinstance(source, dict):
                continue
            if source.get("age", 99) < engine.LOWER_SERIES_MIN_RACING_AGE:
                # Too young to race any series yet.
                continue
            entry = (source.get("lower_series_number_history") or {}).get(year_key) or {}
            if entry.get("series") != series_key:
                entry = {}
            number = source.get("lower_series_number") if engine.has_car_number(source.get("lower_series_number")) else entry.get("number")
            colors = source.get("lower_series_number_colors") or entry.get("colors")
            if engine.has_car_number(number) and not colors:
                colors = engine.get_lower_series_fallback_colors(number, name)
            dev_team = engine.get_driver_development_team(name, source)
            make = (dev_team or {}).get("manufacturer") or source.get("manufacturer")
            if series_key in engine.OWN_CAR_SERIES:
                # EV / Junior numbers are their own (no teams there).
                if engine.extra_series_roster(series_key) == "iroc":
                    number, colors = engine.iroc_field_numbers(list(engine.get_iroc_field(series_key)), series_key).get(name, (None, None))
                else:
                    own_numbers = engine.own_car_numbers_dict(series_key)
                    ev_entry = (own_numbers.get(engine.current_year) or {}).get(name) or {}
                    number, colors = ev_entry.get("number"), ev_entry.get("colors")
                make = source.get("manufacturer")
            if part_time_team:
                # Runs the team's Development Series Car number.
                number = engine.get_team_development_number(engine.get_team_by_name(part_time_team))
                colors = engine.get_lower_series_fallback_colors(number, f"devcar:{part_time_team}")
            rows.append({
                "name": name,
                "part_time": part_time_team is not None,
                "number": number,
                "number_colors": colors if engine.has_car_number(number) else None,
                "make": make or "—",
                **({"college": source.get("college")} if source.get("series_only") == "college" and source.get("college") else {}),
                "rating": source.get("skill"),
                "age": source.get("age"),
                "career_wins": wins.get(name, 0),
            })
        rows.sort(key=lambda r: (_car_number_sort_key(r["number"]), r["name"]))
        return rows

    national, truck, arca = lower_rows("national"), lower_rows("truck"), lower_rows("arca")
    ev = lower_rows("ev") if engine.is_series_enabled("ev") else []
    extra = {key: lower_rows(key) for key in engine.EXTRA_SERIES_KEYS if engine.is_series_enabled(key)}
    junior = lower_rows("junior") if engine.is_series_enabled("junior") else []
    return {
        "cup": cup_rows,
        "national": national,
        "truck": truck,
        "arca": arca,
        "ev": ev,
        "junior": junior,
        "national_numbers_set": all(r["number"] for r in national if not r["part_time"]),
        "truck_numbers_set": all(r["number"] for r in truck if not r["part_time"]),
        "arca_numbers_set": all(r["number"] for r in arca if not r["part_time"]),
        **extra,
    }


def api_view_prospects():
    # Prospects are 17-25. The W Series', International Series' and the
    # Commissioner's series' drivers live in the same pool at any age (they
    # aren't graduated at 25), so the older ones aren't listed here.
    visible_prospects = [p for p in engine.prospects if 17 <= p.get("age", 99) <= 25 and not engine.is_series_free_agent(p)]
    visible_prospects.sort(
        key=lambda p: (p.get("skill", 0), p.get("age", 99), p.get("name", "")),
        reverse=True,
    )
    return [
        {
            "name": p.get("name", "Unknown"),
            "skill": p.get("skill"),
            "age": p.get("age"),
            "team": p.get("team", "None"),
            "series": _prospect_series_label(p),
            "intermediate": p.get("intermediate"),
            "short_track": p.get("short_track"),
            "superspeedway": p.get("superspeedway"),
            "road_course": p.get("road_course"),
        }
        for p in visible_prospects
    ]


def _prospect_series_label(p):
    """The series a prospect races in: his own series for a W Series /
    International / Commissioner-series driver, else the usual one for his
    rating."""
    key = p.get("series_only")
    if key:
        return engine.get_series_name(key)
    return engine.get_driver_lower_series(p.get("name")) or "No ride"


def api_view_free_agents():
    seen = set()
    rows = []
    # With the 25-and-ups of the development series (ARCA East and so on).
    for driver_name in list(engine.free_agents) + [p.get("name") for p in engine.prospects if engine.is_series_free_agent(p)]:
        if not driver_name or driver_name in seen:
            continue
        seen.add(driver_name)
        # A free agent's record can be in the prospect pool (a lower-series
        # regular who's on the market).
        driver_data = engine.get_driver_data(driver_name) or engine.get_driver_or_prospect_record(driver_name)[0]
        if not driver_data:
            continue
        rows.append({
            "name": driver_name,
            "rating": driver_data.get("skill"),
            "age": driver_data.get("age"),
            "manufacturer": driver_data.get("manufacturer", "N/A"),
            "series": _prospect_series_label(driver_data),
            "wins": engine.career_stats.get(driver_name, {}).get("wins", 0),
            "starts": engine.career_stats.get(driver_name, {}).get("starts", 0),
        })
    rows.sort(
        key=lambda row: (
            row["rating"] if isinstance(row["rating"], int) else -1,
            row["wins"],
            row["name"],
        ),
        reverse=True,
    )
    return rows


RATING_ALIASES = {
    "overall": ("skill", "Overall"),
    "skill": ("skill", "Overall"),
    "intermediate": ("intermediate", "Intermediate"),
    "short": ("short_track", "Short Track"),
    "short track": ("short_track", "Short Track"),
    "short_track": ("short_track", "Short Track"),
    "superspeedway": ("superspeedway", "Superspeedway"),
    "plate": ("superspeedway", "Superspeedway"),
    "road": ("road_course", "Road Course"),
    "road course": ("road_course", "Road Course"),
    "road_course": ("road_course", "Road Course"),
}


def api_view_ratings_by_type(rating_key: str, title: str):
    rows = []
    for driver_name in engine.get_current_driver_display_names(include_free_agents=True):
        driver_data = engine.get_driver_data(driver_name)
        if not driver_data:
            continue
        rows.append({
            "rating": driver_data.get(rating_key, 0),
            "driver": driver_name,
            "number": engine.get_driver_number(driver_name),
            "team": engine.get_driver_team_name(driver_name),
        })
    rows.sort(key=lambda row: row["rating"], reverse=True)
    return {"title": title, "rating_key": rating_key, "rows": _attach_current_number_colors(rows)}


def api_driver_full_ratings(driver_name: str):
    driver_data = engine.get_driver_data(driver_name)
    if not driver_data:
        return None
    return {
        "name": driver_data["name"],
        "team": engine.get_driver_team_name(driver_name),
        "number": engine.get_driver_number(driver_name)
        if engine.get_driver_team_name(driver_name) != "Free Agent" else None,
        "age": driver_data.get("age"),
        "skill": driver_data.get("skill"),
        "consistency": driver_data.get("consistency"),
        "aggression": driver_data.get("aggression"),
        "intermediate": driver_data.get("intermediate"),
        "short_track": driver_data.get("short_track"),
        "superspeedway": driver_data.get("superspeedway"),
        "road_course": driver_data.get("road_course"),
        "manufacturer": driver_data.get("manufacturer"),
        "contract_years": driver_data.get("contract_years"),
    }


def api_search_drivers_by_name(query: str):
    query = query.strip().lower()
    matches = []
    for driver_name in engine.get_current_driver_display_names(include_free_agents=True):
        if query in driver_name.lower():
            matches.append(driver_name)
    return matches


# ---------------------------------------------------------------------------
# Race weekend
# ---------------------------------------------------------------------------

def api_race_weekend_info():
    if engine.current_race >= len(engine.schedule):
        return None
    track = engine.schedule[engine.current_race]
    return {
        "race_number": engine.current_race + 1,
        "name": engine.get_race_display_name(track),
        "track": track.get("name"),
        "type": track.get("type"),
        "track_length": track.get("track_length"),
        "laps": track.get("laps"),
        "distance_miles": engine.get_race_distance_miles(track),
        "is_speedweeks": engine.is_daytona_500(engine.current_race),
        # The Cup Chase field, eliminated drivers included (shown in
        # yellow on this week's entry list, qualifying and results). Empty
        # outside the Chase.
        "chase_drivers": _cup_chase_driver_names(),
    }


def _cup_chase_driver_names(race_index=None):
    """Every Cup Chase driver, eliminated or not (none before it starts).
    For a regular-season race -- including the last one, whose results stay
    up after the Chase field is set -- none."""
    if not engine.chase_active:
        return []
    idx = engine.current_race if race_index is None else race_index
    if idx < engine.REGULAR_SEASON_RACES:
        return []
    return list(engine.chase_field)


def _lower_series_chase_driver_names(series):
    """A National/Truck Series' Chase field this season (none before it
    starts; ARCA has no Chase)."""
    info = engine.get_lower_series_chase_info(series) if series != "arca" else None
    return list((info or {}).get("field") or [])


def _session_to_dict(session, race_index):
    """Strip the session down to JSON-safe, frontend-useful fields."""
    return {
        "race_index": race_index,
        "track": {
            "name": session["track"].get("name"),
            "display_name": engine.get_race_display_name(session["track"]),
            "type": session["track"].get("type"),
            "laps": session["track"].get("laps"),
            "track_length": session["track"].get("track_length"),
        },
        "qualifying_done": session["qualifying_done"],
        "race_done": session["race_done"],
        "qualifying_results": _attach_race_result_number_colors([dict(r) for r in session.get("qualifying_results", [])], engine.current_year, race_index),
        "dnq_results": _attach_race_result_number_colors([dict(r) for r in session.get("dnq_results", [])], engine.current_year, race_index),
        "race_results": _attach_race_result_number_colors(session.get("race_results", []), engine.current_year, race_index),
        "stage_1_results": _attach_race_result_number_colors(session.get("stage_1_results", []), engine.current_year, race_index),
        "stage_2_results": _attach_race_result_number_colors(session.get("stage_2_results", []), engine.current_year, race_index),
        "stage_3_results": _attach_race_result_number_colors(session.get("stage_3_results", []) or [], engine.current_year, race_index),
        "incidents": session.get("incidents", []),
        "cautions": session.get("cautions", 0),
        "weather_note": session.get("weather_note", ""),
        "weather_type": session.get("weather_type", "clear"),
        "lead_changes": session.get("lead_changes", 0),
        "race_events": engine.compact_race_events(session.get("race_events")),
        "overtime": session.get("overtime", False),
        "rookie_of_race": session.get("rookie_of_race"),
        "article": session.get("article", ""),
    }


def is_current_race_session(session):
    """True if a held race weekend session is for this week's race of this
    season (one left over from another week or season is stale)."""
    return bool(session) and session.get("race_index") == engine.current_race \
        and session.get("year", engine.current_year) == engine.current_year


def cup_qualifying_done(pending_session):
    """Whether this week's Cup qualifying has run: the held session says so,
    or the race itself is already in the books."""
    week = engine.current_race
    if is_current_race_session(pending_session) and pending_session.get("qualifying_done"):
        return True
    return bool(week < len(engine.race_history) and engine.race_history[week])


def api_get_or_create_pending_session(pending_session: dict):
    """Returns the in-progress race weekend session, creating a fresh one
    for the next scheduled race if none exists yet (or if the previously
    pending session is for a race that's already been completed some other
    way, e.g. via Skip Ahead -- in which case it's stale and discarded).

    pending_session is whatever main.py is currently holding in
    CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] -- this function doesn't
    touch global state itself (there's nowhere in engine.py for it to
    live), so the caller is responsible for persisting whatever this
    returns back into that slot afterward. race_index is stored directly
    on the session dict (create_race_session doesn't use that key).
    """
    if engine.current_race >= len(engine.schedule):
        return None

    if (pending_session and pending_session.get("race_index") == engine.current_race
            and pending_session.get("year", engine.current_year) == engine.current_year):
        return pending_session

    race_index = engine.current_race
    track = engine.schedule[race_index]
    # Pass the real player team (None if no team exists yet, e.g. pure
    # spectator mode) so session["team"] actually reflects who's racing --
    # this is what run_race() uses to credit prize money to the player's
    # budget. Previously hardcoded to None even after team creation existed,
    # silently breaking prize money for every player race.
    session = engine.create_race_session(track, engine.team)
    session["race_index"] = race_index
    session["year"] = engine.current_year
    return session


def _throwback_key(number, colors):
    if not colors:
        return None
    return (str(number), colors.get("bg"), colors.get("border"), colors.get("text"))


def _build_throwback_honoree_index(before_year=None):
    """{(number, colors): {"year", "driver"}} -- for every color scheme a
    car number has raced in a completed season, the most recent season it
    ran that scheme and the driver who drove it most that year. Southern
    500s are skipped (their throwbacks are copies of older schemes, not
    the scheme's own history). Built from saved race results, which keep
    each car's colors as they looked that day."""
    index = {}
    limit = engine.current_year if before_year is None else before_year
    for year in sorted((y for y in engine.race_winner_history if isinstance(y, int) and y < limit), reverse=True):
        found_this_year = {}
        for race in engine.race_winner_history.get(year) or []:
            if not race or race.get("race_name") == "Southern 500":
                continue
            for r in race.get("results", []):
                key = _throwback_key(r.get("number"), r.get("number_colors"))
                if key is None or key in index:
                    continue
                drivers = found_this_year.setdefault(key, {})
                drivers[r.get("driver")] = drivers.get(r.get("driver"), 0) + 1
        for key, drivers in found_this_year.items():
            driver = max(drivers.items(), key=lambda item: item[1])[0]
            index[key] = {"year": year, "driver": driver}
    return index


def _lower_series_weekend_entry_lists():
    """[{series, label, race_name, entries}] for each lower series racing
    this week. A series that already ran shows the field it ran."""
    track = engine.schedule[engine.current_race] if 0 <= engine.current_race < len(engine.schedule) else None
    lists = []
    for key in engine.ALL_LOWER_SERIES_KEYS:
        field = engine.get_lower_series_entry_list(key)
        if not field:
            continue
        info = engine.lower_series_race_info(track, key) if track else {}
        rows = [
            {
                "number": entry.get("number"),
                "number_colors": entry.get("number_colors"),
                "driver": entry.get("driver"),
                # Full-time regular, part-timer, or a one-off guest (Cup
                # regulars and drivers from another series; no points).
                "status": "Full-time" if entry.get("full_time") else ("Part-time" if entry.get("scores_points") else "Guest"),
                "make": entry.get("make"),
            }
            for entry in field
        ]
        rows.sort(key=lambda r: engine.sort_car_number_value(r["number"]))
        lists.append({
            "series": key,
            "label": engine.extra_series_weekend_label(key) if key in engine.EXTRA_SERIES_KEYS else engine.get_series_name(key),
            "international": engine.is_international_series(key),
            "race_name": (info or {}).get("race_name") or engine.get_series_name(key),
            "entries": rows,
            # That series' Chase field, shown in yellow during its Chase.
            "chase_drivers": _lower_series_chase_driver_names(key),
        })
    return lists


def api_race_weekend_entry_list(pending_session: dict):
    """Step 1: View Entry List. Builds (and caches, via build_race_entry_list's
    own session-level caching) the field for the next race without running
    qualifying yet."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session

    entries = engine.build_race_entry_list(session)
    entry_rows = [
        {
            "number": e.get("number", "?"),
            "driver": e.get("driver"),
            "team": e.get("team"),
            "entry_status": e.get("entry_status", "open"),
            "replacement_for": e.get("replacement_for") or None,
        }
        for e in entries
    ]
    entry_rows.sort(key=lambda r: engine.sort_car_number_value(r["number"]))
    # Every race: show the scheme each car will run that day (the same one
    # its lineup/results badge uses -- alternate, patriotic, pink, throwback
    # or primary).
    _attach_race_result_number_colors(entry_rows, engine.current_year, session["race_index"])
    if engine.is_throwback_race(session["race_index"]):
        # Throwback weekend: also say who/when each throwback honors.
        honorees = _build_throwback_honoree_index()
        for row in entry_rows:
            info = row.pop("throwback_info", None)
            if row.pop("number_colors_throwback", False):
                honoree = info or honorees.get(_throwback_key(row.get("number"), row.get("number_colors")))
                row["throwback"] = honoree or {"year": None, "driver": None}
    else:
        for row in entry_rows:
            row.pop("throwback_info", None)
            row.pop("number_colors_throwback", None)

    result = {
        "race_index": session["race_index"],
        "track": {
            "name": session["track"].get("name"),
            "display_name": engine.get_race_display_name(session["track"]),
            "type": session["track"].get("type"),
            "laps": session["track"].get("laps"),
            "track_length": session["track"].get("track_length"),
        },
        "qualifying_done": session["qualifying_done"],
        "race_done": session["race_done"],
        "entries": entry_rows,
        "max_field_size": engine.MAX_RACE_FIELD_SIZE,
        # The National/Truck/ARCA entry lists for the same weekend -- the
        # exact fields those races will run.
        "lower_series": _lower_series_weekend_entry_lists(),
    }
    return result, session


# Watch Races: qualifying plays out car by car. A typical pole speed by
# track type (mph); a car's lap is slower than the pole by
# QUAL_GAP_PER_POINT_PER_MILE (times the track's length) for each point of
# qualifying speed it gives up to the fastest car.
QUAL_BASE_MPH = {"superspeedway": 188.0, "intermediate": 182.0, "road_course": 96.0, "dirt_track": 88.0}
QUAL_GAP_PER_POINT_PER_MILE = 0.009
QUAL_SUPERSPEEDWAY_GAP_FACTOR = 0.2
# Pole speeds at tracks where a generic one would look wrong (mph).
QUAL_TRACK_MPH = {
    "Bristol": 127, "Martinsville": 97, "Richmond": 122, "Phoenix": 134, "New Hampshire": 130, "Iowa": 135,
    "North Wilkesboro": 118, "Bowman Gray": 62, "LA Coliseum": 70, "Dover": 160, "Darlington": 170,
    "Daytona": 182, "Talladega": 180, "Atlanta": 178, "Charlotte": 182, "Las Vegas": 182, "Kansas": 180,
    "Texas": 185, "Homestead-Miami": 170, "Pocono": 172, "Michigan": 188, "Nashville": 162,
    "Indianapolis": 180, "Gateway": 140, "Sonoma": 95, "Watkins Glen": 126, "CoTA": 93, "Chicago": 86,
    "Charlotte ROVAL": 105, "Road America": 112, "Mexico City": 85, "Daytona RC": 113,
}


def _qualifying_run_order(session):
    """Every qualifying car in the order it went out -- reverse order of
    this season's owner points (fewest first; cars without points first of
    all) -- with its final qualifying rank, lap time and speed."""
    results = list(session.get("all_qualifying_results") or [])
    if not results:
        return []
    track = session["track"]
    length = float(track.get("track_length") or 1.5)
    kind = track.get("type")
    if track.get("name") in QUAL_TRACK_MPH:
        base_mph = float(QUAL_TRACK_MPH[track["name"]])
    elif kind == "short_track":
        base_mph = max(80.0, min(140.0, 70.0 + 55.0 * length))
    else:
        base_mph = QUAL_BASE_MPH.get(kind, 175.0)
    pole_time = length / base_mph * 3600.0
    # Seconds a car gives up per point of qualifying speed: in proportion to
    # the track's length, and far less in the draft at a superspeedway.
    qual_gap_per_point = QUAL_GAP_PER_POINT_PER_MILE * length * (QUAL_SUPERSPEEDWAY_GAP_FACTOR if kind == "superspeedway" else 1.0)
    best = max(r.get("qualifying_speed", 0) for r in results)
    owner_points = {}
    try:
        for row in api_owner_standings().get("rows") or []:
            owner_points[str(row.get("number"))] = row.get("points", 0) or 0
    except Exception:
        owner_points = {}
    rows = []
    for rank, r in enumerate(results, start=1):
        lap = pole_time + qual_gap_per_point * (best - (r.get("qualifying_speed") or 0))
        rows.append({
            "rank": rank, "driver": r.get("driver"), "number": r.get("number"), "team": r.get("team"),
            "lap_time": round(lap, 3), "mph": round(length / lap * 3600.0, 3),
            "points": owner_points.get(str(r.get("number")), 0),
        })
    import random as _random
    tiebreak = _random.Random(f"{engine.league_salt()}qual-order:{engine.current_year}:{session.get('race_index')}")
    for row in rows:
        row["_tie"] = tiebreak.random()
    rows.sort(key=lambda row: (row["points"], row["_tie"]))
    for row in rows:
        row.pop("_tie", None)
    # The scheme each car runs this race (patriotic, pink, throwback...).
    _attach_race_result_number_colors(rows, engine.current_year, session.get("race_index"))
    return rows


def api_race_weekend_run_qualifying(pending_session: dict):
    """Step 2: Run Qualifying. Produces the starting lineup + DNQs."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session

    if not session["qualifying_done"]:
        engine.run_qualifying(session)

    # For Daytona, this generic endpoint is only a fallback for callers that
    # aren't using the dedicated Speedweeks flow (see api_speedweeks_* below)
    # -- the real UI always uses those instead. qualifying_results stays
    # empty here until the Duels actually run and build the grid, so fall
    # back to the full qualifying order (still correctly pole-sitter-first)
    # rather than showing nothing.
    starting_lineup = session.get("qualifying_results") or session.get("all_qualifying_results", [])

    # The lineup and DNQ list need number colors too (they had none, so the
    # badges fell back to a placeholder look). Use the same per-race rules as
    # this race's results (alternate / patriotic / throwback schemes), so a
    # car's badge in the lineup matches its badge in the race results. Work
    # on copies so the race session's own rows aren't touched.
    def _colored(rows):
        copies = []
        for row in rows or []:
            row = dict(row)
            row.pop("number_colors", None)
            row.pop("number_colors_alt", None)
            copies.append(row)
        return _attach_race_result_number_colors(copies, engine.current_year, session["race_index"])

    starting_lineup = _colored(starting_lineup)
    dnq_rows = _colored(session.get("dnq_results", []))

    result = {
        "race_index": session["race_index"],
        "track": {
            "name": session["track"].get("name"),
            "display_name": engine.get_race_display_name(session["track"]),
            "type": session["track"].get("type"),
            "laps": session["track"].get("laps"),
            "track_length": session["track"].get("track_length"),
        },
        "qualifying_done": session["qualifying_done"],
        "race_done": session["race_done"],
        "starting_lineup": starting_lineup,
        "dnq_results": dnq_rows,
        "max_field_size": engine.MAX_RACE_FIELD_SIZE,
        # Watch Races: each car's run, in the order they went out (none
        # when rain washed qualifying out).
        "qualifying_run": [] if session.get("qualifying_rained_out") or session.get("qualifying_format", "time_trials") != "time_trials"
                          else _qualifying_run_order(session),
        "rained_out": bool(session.get("qualifying_rained_out")),
        "qualifying_format": session.get("qualifying_format", "time_trials"),
        "heats": _heat_rows(session.get("heat_results"), race_index=session.get("race_index")),
    }
    return result, session


def _heat_rows(heats, race_index=None, colors_by_driver=None):
    """Heat races for the page: each heat's finishing order, with badges
    in the colors each car runs that weekend (a lower series' own colors,
    or the Cup race's schemes)."""
    out = []
    for heat in heats or []:
        rows = [dict(r) for r in heat.get("results") or []]
        if colors_by_driver is not None:
            for r in rows:
                hit = colors_by_driver.get(r.get("driver"))
                if hit:
                    r["number"], r["number_colors"] = hit
            _attach_current_number_colors([r for r in rows if not r.get("number_colors")])
        elif race_index is not None:
            for r in rows:
                r.pop("number_colors", None)
            _attach_race_result_number_colors(rows, engine.current_year, race_index)
        else:
            _attach_current_number_colors(rows)
        out.append({"heat": heat.get("heat"), "results": rows})
    return out


def _lower_series_key(series):
    return series if series in engine.ALL_LOWER_SERIES_KEYS else "truck"


def api_lower_series_status(series):
    """Whether this series races this week, and whether this week's race
    has already been run (so the frontend can show RUN RACE vs VIEW
    RESULTS without re-simulating on every status check)."""
    series = _lower_series_key(series)
    if series in engine.EXTRA_SERIES_KEYS:
        return _extra_series_status(series)
    races_this_week = engine.is_lower_series_race_week(series)
    last_result = engine.lower_series_last_result(series)
    already_run = bool(
        last_result
        and last_result.get("year") == engine.current_year
        and last_result.get("race_number") == engine.current_race + 1
    )
    return {
        "series": engine.get_series_name(series),
        "enabled": engine.is_series_enabled(series),
        "races_this_week": races_this_week,
        "already_run": already_run,
        # This week's race ends the series' season.
        "season_final": bool(races_this_week) and (engine.lower_series_season_slots(series) or [None])[-1] == engine.current_race,
        "chase_drivers": _lower_series_chase_driver_names(series),
    }


def _extra_series_status(series):
    """An International/Commissioner-made series' races this weekend (it
    can have two), each with whether it's been run."""
    plan = engine.extra_series_plan(series)
    history = engine.lower_series_results_history_list(series)
    enabled = engine.is_series_enabled(series)
    races = []
    last_slot = len(plan) - 1
    for slot in (engine.extra_series_week_slots(series) if enabled else []):
        info = plan[slot]
        races.append({
            "slot": slot,
            "race_number": slot + 1,
            "track": info["track"],
            "race_name": info["race_name"],
            "race_in_weekend": info["race_in_weekend"],
            "weekend_races": info["weekend_races"],
            "already_run": bool(slot < len(history) and history[slot]),
            "season_final": slot == last_slot,
        })
    return {
        "series": engine.get_series_name(series),
        "category": engine.extra_series_defs[series].get("category"),
        "enabled": enabled,
        "races_this_week": bool(races),
        "already_run": bool(races) and all(r["already_run"] for r in races),
        "races": races,
        "label": engine.extra_series_weekend_label(series) if races else engine.get_series_name(series),
        "chase_drivers": [],
    }


def api_run_lower_series_race(series, slot=None):
    """Run this week's race for the given series. Idempotent for the
    current week -- if it's already been run this week, just returns the
    same cached result instead of re-simulating (and double-counting
    standings stats). An International/Commissioner-made series: `slot` is
    which of its races this weekend (default: the next one not yet run)."""
    series = _lower_series_key(series)
    if series in engine.EXTRA_SERIES_KEYS:
        status = _extra_series_status(series)
        if not status["races_this_week"]:
            return None, f"The {status['series']} doesn't race this week."
        races = {r["slot"]: r for r in status["races"]}
        if slot is not None and int(slot) not in races:
            return None, "That race isn't on this weekend."
        if slot is None:
            open_slots = [r["slot"] for r in status["races"] if not r["already_run"]]
            slot = open_slots[0] if open_slots else status["races"][-1]["slot"]
        slot = int(slot)
        if races[slot]["already_run"]:
            return college_tag(series, engine.lower_series_results_history_list(series)[slot]), None
        # A doubleheader's races run in order.
        for earlier in status["races"]:
            if earlier["slot"] < slot and not earlier["already_run"]:
                engine.run_lower_series_race(series, earlier["slot"])
        result = engine.run_lower_series_race(series, slot)
        if not result:
            return None, f"Couldn't build a {status['series']} field this week."
        return college_tag(series, result), None
    status = api_lower_series_status(series)
    if not status["races_this_week"]:
        return None, f"The {status['series']} doesn't race this week."
    if status["already_run"]:
        cached = engine.lower_series_last_result(series)
        return cached, None
    result = engine.run_lower_series_race(series)
    if not result:
        return None, f"Couldn't build a {status['series']} field this week."
    return result, None


def api_run_all_lower_series_this_week():
    """Every series' race(s) this week not run yet (idempotent). Returns
    [(series key, result)] for the races this week, in series order."""
    ran = []
    for key in engine.ALL_LOWER_SERIES_KEYS:
        if key in engine.EXTRA_SERIES_KEYS:
            if not engine.is_series_enabled(key):
                continue
            for _slot in engine.extra_series_week_slots(key):
                result, _err = api_run_lower_series_race(key, _slot)
                if result:
                    ran.append((key, result))
        else:
            result, _err = api_run_lower_series_race(key)
            if result:
                ran.append((key, result))
    return ran


def api_lower_series_last_result(series):
    """The most recently run result for this series (top 10, plus the full
    finishing order in full_results for races run since that was added), or
    None if none has been run yet this week/season."""
    series = _lower_series_key(series)
    return college_tag(series, engine.lower_series_last_result(series))


def _mark_lower_series_chase_eliminated(series, rows):
    """Live Chase standings: mark Chase drivers who can no longer catch the
    leader (further behind than the series' points system can still pay)."""
    for row in rows:
        row["chase_eliminated"] = False
    if not engine.is_lower_series_chase_active(series):
        return
    info = engine.get_lower_series_chase_info(series) or {}
    if info.get("format") == "playoffs":
        # Playoffs: out once cut at the end of a round.
        out = set(info.get("eliminated") or [])
        for row in rows:
            row["chase_eliminated"] = row["driver"] in out
            row["playoff_points"] = (engine.lower_series_standings_dict(series).get(engine.current_year) or {}).get(
                row["driver"], {}).get("playoff_points", 0)
        return
    chase_rows = [r for r in rows if r.get("chase_seed") and r.get("full_time")]
    if len(chase_rows) < 2:
        return
    history = engine.lower_series_results_history_list(series)
    races_left = sum(
        1 for i in engine.lower_series_season_slots(series)
        if i >= len(history) or not history[i]
    )
    leader_points = max(r["points"] for r in chase_rows)
    for row in chase_rows:
        row["chase_eliminated"] = leader_points - row["points"] > engine.series_most_points_left(series, races_left)


def api_lower_series_standings(series):
    """This season's standings for the series plus its Chase status."""
    series = _lower_series_key(series)
    chase_races, field_size = engine.get_lower_series_chase_settings(series)
    rows = engine.get_lower_series_standings_rows(series)
    _mark_lower_series_chase_eliminated(series, rows)
    return {
        "rows": rows,
        "chase_enabled": engine.series_postseason(series)[0] != "full_season" and engine.get_lower_series_chase_start_index(series) is not None,
        "championship_format": engine.series_postseason(series)[0],
        "chase_active": engine.is_lower_series_chase_active(series),
        "chase_field_size": field_size,
        "chase_races": chase_races,
        "regular_season_races_left": engine.get_lower_series_regular_season_races_left(series),
        "stages_enabled": engine.series_has_stages(series),
        "race_grid": _lower_race_grid(series),
        **(_college_standings_extras(rows) if series == "college" else {}),
    }


def _college_of_names(year=None):
    """{driver: college} for the College Series season (this one: now)."""
    if year is not None and year != engine.current_year:
        return engine.college_driver_college_history(year)
    return {p["name"]: p.get("college") for p in engine.college_drivers() if p.get("college")}


def college_tag(series, obj, year=None):
    """College Series: each driver row in a result, entry list or lineup
    gets "college" (that season's), shown where the Cup shows a team. A
    copy; anything else passes through."""
    if series != "college" or not obj:
        return obj
    if isinstance(obj, dict) and obj.get("year") and year is None:
        year = obj.get("year")
    college_of = _college_of_names(year)
    if not college_of and year not in (None, engine.current_year):
        college_of = _college_of_names(None)

    def walk(x):
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, dict):
            out = {k: walk(v) if isinstance(v, (list, dict)) else v for k, v in x.items()}
            if isinstance(out.get("driver"), str) and out["driver"] in college_of:
                out["college"] = college_of[out["driver"]]
            return out
        return x
    return walk(obj)


def _college_standings_extras(rows, year=None):
    """College Series standings: each row's college and conference; the
    conferences and their regular-season leaders."""
    college_of = _college_of_names(year)
    for r in rows:
        c = engine.college_by_name(college_of.get(r["driver"])) or {}
        r["college"] = c.get("name") or college_of.get(r["driver"])
        r["conference"] = c.get("conference")
        r["college_colors"] = engine.college_colors(c) if c else None
        r["conference_points"] = r.get("regular_season_points") or r.get("points") or 0
    leaders = {}
    for r in sorted(rows, key=lambda r: -r["conference_points"]):
        if r.get("conference") and r["conference"] not in leaders:
            leaders[r["conference"]] = r["driver"]
    d = engine.college_def()
    spots = int(d.get("playoff_spots") or engine.COLLEGE_PLAYOFF_SPOTS)
    left = 0
    if year in (None, engine.current_year) and engine.is_series_enabled("college"):
        history = engine.lower_series_results_history_list("college")
        weeks = {s["week"] for i, s in enumerate(engine.extra_series_plan("college"))
                 if s.get("conference") != "Playoffs" and not (i < len(history) and history[i])}
        left = len(weeks)
        if engine.get_lower_series_chase_info("college") is None:
            # During the conference season: where each driver would be
            # seeded if the playoffs started now (like a Top 25).
            order = [r["driver"] for r in rows if r.get("scores_points")]
            for seed, name in enumerate(engine.college_playoff_field(order), start=1):
                row = next((r for r in rows if r["driver"] == name), None)
                if row:
                    row["projected_seed"] = seed
    at_large = engine.college_at_large_spots()
    return {"conferences": engine.college_conferences(), "conference_leaders": leaders,
            "college_note": {"playoff_spots": spots, "at_large": at_large,
                             "field_size": spots * len(engine.college_conferences()) + at_large,
                             "playoff_races": int(d.get("playoff_races") or 0),
                             "conference_weeks_left": left}}


def _lower_series_week_race_name(series, track, saved, off_week):
    """The name of this series' race that week: what the run race was
    called (races from before race names were added were saved as
    "National Series @ Track", so those show the race's name now), else
    the race on the schedule; None on an off week."""
    if off_week:
        return None
    saved_name = (saved or {}).get("race_name") or ""
    if saved_name and " Series @ " not in saved_name:
        return saved_name
    return engine.lower_series_race_info(track, series)["race_name"]


def api_lower_series_schedule(series):
    """Full current-season schedule for the given series, mirroring
    api_schedule()'s Cup Series shape closely enough for the frontend to
    reuse the same kind of table: one row per week, with off-weeks
    marked instead of treated as just-not-run-yet, and a winner once
    that week's race has actually happened. The displayed number only
    counts actual race weeks for this series (off weeks are shown but
    don't get their own number), and the name shown is just the track,
    not the Cup race's own name for that week."""
    series = _lower_series_key(series)
    history = engine.lower_series_results_history_list(series)
    if series in engine.EXTRA_SERIES_KEYS:
        return _extra_series_schedule_rows(series, history)
    rows = []
    race_count = 0
    for i, track in enumerate(engine.schedule):
        saved = history[i] if i < len(history) else None
        off_week = not engine.is_lower_series_week(series, i)
        if not off_week:
            race_count += 1
        winner_entry = saved["results"][0] if saved and saved.get("results") else None
        rows.append({
            "race_number": None if off_week else race_count,
            "race_index": i,
            "name": track.get("name", "Unknown"),
            # This series' own race name that weekend (e.g. "Daytona 300").
            "race_name": _lower_series_week_race_name(series, track, saved, off_week),
            "laps": None if off_week else engine.lower_series_race_info(track, series)["laps"],
            # The EV Series races an oval's infield road course.
            "track_length": (engine.get_series_track(series, i).get("track_length") if series in engine.OWN_CAR_SERIES and not off_week
                             else track.get("track_length")),
            "type": track.get("type"),
            "off_week": off_week,
            "completed": bool(saved),
            "winner_name": winner_entry["driver"] if winner_entry else None,
            "winner_number": winner_entry.get("number") if winner_entry else None,
            "winner_number_colors": winner_entry.get("number_colors") if winner_entry else None,
            "is_next": (engine.current_race == i) and not saved and not off_week,
        })
        rows[-1]["miles"] = _race_miles(rows[-1]["laps"], rows[-1]["track_length"])
    return rows


def _extra_series_schedule_rows(series, history):
    """An International/Commissioner-made series' season: one row per race
    (its own tracks; "week" is the Cup weekend it runs on)."""
    plan = engine.extra_series_plan(series)
    next_slot = next((i for i, _s in enumerate(plan) if not (i < len(history) and history[i])), None)
    rows = []
    for i, slot in enumerate(plan):
        saved = history[i] if i < len(history) else None
        winner_entry = saved["results"][0] if saved and saved.get("results") else None
        week_race = engine.schedule[slot["week"]] if 0 <= slot["week"] < len(engine.schedule) else {}
        rows.append({
            "race_number": i + 1,
            "race_index": i,
            "name": slot["track"],
            "race_name": (saved or {}).get("race_name") or slot["race_name"],
            "laps": slot["laps"],
            "track_length": slot["track_length"],
            "type": slot["type"],
            "off_week": False,
            "week": slot["week"] + 1,
            "cup_race": engine.get_race_display_name(week_race) if week_race else None,
            "race_in_weekend": slot["race_in_weekend"],
            "weekend_races": slot["weekend_races"],
            "conference": slot.get("conference"),
            "host": slot.get("host"),
            "completed": bool(saved),
            "winner_name": winner_entry["driver"] if winner_entry else None,
            "winner_number": winner_entry.get("number") if winner_entry else None,
            "winner_number_colors": winner_entry.get("number_colors") if winner_entry else None,
            "is_next": i == next_slot and slot["week"] == engine.current_race,
        })
        rows[-1]["miles"] = _race_miles(rows[-1]["laps"], rows[-1]["track_length"])
    return rows


def api_race_past_winners(series: str, race_name: str):
    """Every winner of a race (by its name) in the league's history, newest
    first: {"series", "race_name", "winners": [{"year", "driver", "number",
    "number_colors", "team"}]}. Cup races come from the saved results;
    National/Truck/ARCA races from the permanent lower-series win record."""
    winners = []
    if series == "cup":
        for item in engine.get_completed_race_stream():
            race = item["race"]
            if race.get("race_name") != race_name or not race.get("winner") or race.get("winner") == "N/A":
                continue
            row = next((r for r in race.get("results") or [] if r.get("driver") == race["winner"]), {})
            winners.append({
                "year": item["year"], "driver": race["winner"],
                "number": race.get("winner_number") or row.get("number"),
                "number_colors": race.get("winner_number_colors") or row.get("number_colors")
                or engine.get_number_colors_for_driver(race["winner"]),
                "team": row.get("team"),
            })
    elif series in engine.ALL_LOWER_SERIES_KEYS:
        for year in sorted(engine.lower_series_win_history):
            for win in engine.lower_series_win_history.get(year) or []:
                if win.get("series") != series:
                    continue
                name = win.get("race_name")
                if not name or " Series @ " in name:
                    # Wins saved before race names were recorded: name the
                    # race from the schedule week it was run on (or that
                    # track's week if the schedule has since moved).
                    idx = win.get("race_index")
                    track = engine.schedule[idx] if isinstance(idx, int) and 0 <= idx < len(engine.schedule) else None
                    if not track or track.get("name") != win.get("track"):
                        track = next((t for t in engine.schedule if t.get("name") == win.get("track")), None)
                    name = engine.lower_series_race_info(track, series)["race_name"] if track else None
                if name != race_name:
                    continue
                winners.append({
                    "year": year, "driver": win.get("driver"), "number": win.get("number"),
                    "number_colors": win.get("number_colors"), "team": None,
                })
    winners.sort(key=lambda w: -int(w["year"]))
    return {"series": series, "race_name": race_name, "winners": winners}


def lower_series_saved_race(series, year, race_index):
    """A run National/Truck/ARCA/EV/Junior race: this season's, or a
    finished season's from the race archive (None if not kept)."""
    if year is None or year == engine.current_year:
        history = engine.lower_series_results_history_list(series)
    else:
        history = ((engine.lower_series_race_archive or {}).get(year) or {}).get(series) or []
    if 0 <= race_index < len(history):
        return engine.unpack_race_events(history[race_index])
    return None


def api_lower_series_race_result(series, race_index: int, year=None):
    """One specific past race's result (top 10, plus full_results when
    saved) for the given series, or
    None if that week hasn't been run (or was an off week)."""
    series = _lower_series_key(series)
    if year is not None and year != engine.current_year:
        return college_tag(series, _with_playback_type(series, lower_series_saved_race(series, year, race_index)), year)
    history = engine.lower_series_results_history_list(series)
    if 0 <= race_index < len(history):
        return college_tag(series, _with_playback_type(series, history[race_index]), engine.current_year)
    return None


def _with_playback_type(series, result):
    """A lower-series result with its track type for Race Events playback
    (races saved before it was kept get it from the track; a copy, so
    viewing doesn't change the saved race)."""
    if not result or result.get("playback_type"):
        return result
    if series == "ev":
        kind = "road_course"
    elif series == "junior":
        kind = "short_track"
    else:
        track = next((t for t in engine.schedule + engine.potential_races + engine.street_courses
                      if t.get("name") == result.get("track")), None)
        kind = engine.playback_track_type(track) if track else None
    return {**result, "playback_type": kind} if kind else result


def api_race_weekend_run_race(pending_session: dict, hold=False):
    """Step 3: Run Race. Runs qualifying first if it somehow hasn't
    happened yet (matches run_race()'s own safety check), then the race
    itself, saves race history, advances current_race, and clears the
    pending session since this race weekend is now complete."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, None

    race_index = session["race_index"]
    if session.get("race_saved"):
        # Already run this week (held for NEXT WEEKEND): just show it again.
        result = _session_to_dict(session, race_index)
        result["season_complete"] = False
        result["held"] = True
        return result, session
    if not session["race_done"]:
        ensure_week_news()
        engine.run_race(session)

    engine.race_history[race_index] = engine.build_saved_race_result(session, race_index)
    _attach_saved_race_colors(engine.race_history[race_index], engine.current_year, race_index)
    engine.apply_daytona_2027_special_changes()
    trading_cards.award_race_pack(race_index)

    if race_index == engine.REGULAR_SEASON_RACES - 1 and engine.chase_enabled:
        if engine.championship_format == "playoffs":
            engine.apply_playoffs_reset()
        else:
            engine.apply_chase_reset()

    if hold:
        # The Race Weekend page: the week stays open until NEXT WEEKEND
        # (api_race_weekend_next_weekend()). Running the Cup race runs the
        # weekend's other races not run yet too (idempotent).
        api_run_all_lower_series_this_week()
        session["race_saved"] = True
        result = _session_to_dict(session, race_index)
        result["season_complete"] = False
        result["held"] = True
        return result, session

    # Catch any National/Truck Series race for this week the player didn't
    # already run manually via the Race Weekend page's own buttons --
    # api_run_lower_series_race() is idempotent (a no-op if it's already
    # been run this week) and self-guards on off weeks, so it's always
    # safe to call here regardless of what the player already did.
    api_run_all_lower_series_this_week()

    engine.current_race = race_index + 1

    result = _session_to_dict(session, race_index)
    result["season_complete"] = engine.current_race >= len(engine.schedule)
    # Race weekend is complete -- nothing left pending.
    return result, None



# ---------------------------------------------------------------------------
# Speedweeks (Daytona 500 only)
# ---------------------------------------------------------------------------
# Mirrors the same "session dict passed in, (result, session) passed back"
# shape as the api_race_weekend_* functions above -- main.py threads it
# through CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] the exact same way.
#
# Each step's ensure_* helper cascades backward through any steps that
# haven't run yet, so e.g. running Duel 1 before The Clash silently runs
# The Clash first -- the results stay internally consistent no matter what
# order the person clicks buttons in.

def _track_info(session):
    return {
        "name": session["track"].get("name"),
        "display_name": engine.get_race_display_name(session["track"]),
        "type": session["track"].get("type"),
        "playback_type": engine.playback_track_type(session["track"]),
        "laps": session["track"].get("laps"),
        "track_length": session["track"].get("track_length"),
    }


def _ensure_clash(session):
    if not session.get("clash_done"):
        engine.run_speedweeks_clash(session)


def _ensure_qualifying(session):
    _ensure_clash(session)
    if not session.get("qualifying_done"):
        engine.run_qualifying(session)
        engine.build_daytona_duel_fields(session)


def _ensure_duel(session, duel_number):
    _ensure_qualifying(session)
    if duel_number == 2:
        _ensure_duel(session, 1)
    if not session.get(f"duel{duel_number}_done"):
        engine.run_daytona_duel(session, duel_number)


def _ensure_grid(session):
    _ensure_duel(session, 2)
    if not session.get("grid_assembled"):
        engine.build_daytona_starting_lineup(session)


def _clash_entry_row(entry):
    return {
        "number": entry.get("number", "?"),
        "driver": entry.get("driver"),
        "team": entry.get("team"),
        "qualified_via": entry.get("qualified_via", []),
    }


def _duel_result_row(r):
    """transfer_status is exposed so the frontend can show a TRANSFERRED,
    ON SPEED or DNQ tag for open cars only -- chartered cars (and whichever
    driver already owns the front-row spot) get no tag at all. duel_points
    is the real-life points (top-10 finishers, DUEL_POINTS_SYSTEM) this
    finish earned toward the season standings."""
    return {
        "position": r.get("position"),
        "number": r.get("number", "?"),
        "driver": r.get("driver"),
        "team": r.get("team"),
        "entry_status": r.get("entry_status", "open"),
        "transfer_status": r.get("transfer_status"),
        "duel_points": r.get("duel_points", 0),
        "status": r.get("status") or "",
    }


def api_speedweeks_status(pending_session: dict):
    """Read-only: what's already been simulated this Daytona week, without
    running anything. Used so the frontend can restore its button/step
    state correctly if the person navigates away and back mid-Speedweeks,
    instead of it looking like everything reset."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "clash_done": bool(session.get("clash_done")),
        "clash_enabled": engine.exhibition_enabled("clash") or bool(session.get("clash_results")),
        "qualifying_done": bool(session.get("qualifying_done")),
        "duel1_done": bool(session.get("duel1_done")),
        "duel2_done": bool(session.get("duel2_done")),
        "grid_assembled": bool(session.get("grid_assembled")),
        "race_done": bool(session.get("race_done")),
        "race_saved": bool(session.get("race_saved")),
    }
    # Who won each event so far (the Race Weekend page's Cup card).
    def winner(rows):
        top = next((r for r in rows or [] if r.get("position") == 1), None)
        if not top:
            return None
        badge = {"driver": top.get("driver"), "number": top.get("number", "?")}
        _attach_current_number_colors([badge])
        return badge
    result["clash_winner"] = winner(session.get("clash_results"))
    result["duel_winners"] = [w for w in (winner(session.get("duel1_results")), winner(session.get("duel2_results"))) if w]
    return result, session


def api_speedweeks_clash_field(pending_session: dict):
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    field = engine.build_speedweeks_clash_field(session)
    rows = [_clash_entry_row(e) for e in field]
    rows.sort(key=lambda r: engine.sort_car_number_value(r["number"]))
    _attach_current_number_colors(rows)
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "clash_done": bool(session.get("clash_done")),
        "entries": rows,
    }
    return result, session


def api_speedweeks_run_clash(pending_session: dict):
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    _ensure_clash(session)
    rows = [
        {"position": r["position"], "number": r.get("number", "?"), "driver": r.get("driver"), "team": r.get("team"),
         "status": r.get("status", "")}
        for r in session["clash_results"]
    ]
    _attach_current_number_colors(rows)
    cache = engine.clash_result_cache or {}
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "clash_done": True,
        "results": rows,
        "race_events": cache.get("race_events") or [] if cache.get("year") == engine.current_year else [],
        "laps": engine.EXHIBITIONS_2027["The Clash"]["laps"],
        "track_type": session["track"].get("type"),
    }
    return result, session


def api_speedweeks_run_qualifying(pending_session: dict):
    """Front row only -- the rest of the field is set by the Duels. Returns
    the FULL qualifying order (not just P1/P2) so the person can see every
    car's speed and which Duel it feeds into."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    _ensure_qualifying(session)
    duel1_field, duel2_field = session["duel1_field"], session["duel2_field"]
    plan = engine.daytona_open_plan(session)
    duel_of = {}
    for r in duel1_field:
        duel_of[r["driver"]] = 1
    for r in duel2_field:
        duel_of[r["driver"]] = 2

    rows = []
    for r in session["all_qualifying_results"]:
        rank = r["qualifying_rank"]
        rows.append({
            "rank": rank,
            "number": r.get("number", "?"),
            "driver": r.get("driver"),
            "team": r.get("team"),
            "locked": "front_row" if r["driver"] in plan["front"] else "speed" if r["driver"] in plan["speed"] else None,
            "duel": duel_of.get(r.get("driver")), "entry_status": r.get("entry_status", "open"),
        })
    _attach_current_number_colors(rows)
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "qualifying_done": True,
        "qualifying_order": rows,
        "rule": engine.daytona_rule_text(session),
        "qualifying_run": _qualifying_run_order(session),
    }
    return result, session


def api_speedweeks_run_duel(pending_session: dict, duel_number: int):
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    _ensure_duel(session, duel_number)
    rows = [_duel_result_row(r) for r in session[f"duel{duel_number}_results"]]
    _attach_current_number_colors(rows)
    cache = engine.duel_result_cache or {}
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "duel_number": duel_number,
        "race_events": (cache.get(f"duel{duel_number}_events") or []) if cache.get("year") == engine.current_year else [],
        "laps": engine.DUEL_LAPS,
        f"duel{duel_number}_done": True,
        "results": rows,
    }
    return result, session


def api_speedweeks_starting_lineup(pending_session: dict):
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, pending_session
    _ensure_grid(session)
    rows = []
    for i, r in enumerate(session["qualifying_results"], start=1):
        rows.append({
            "pos": i,
            "number": r.get("number", "?"),
            "driver": r.get("driver"),
            "team": r.get("team"),
            "set_by": r.get("set_by", ""),
            "sent_to_rear": bool(r.get("sent_to_rear")),
            "entry_status": r.get("entry_status"),
        })
    _attach_current_number_colors(rows)
    result = {
        "race_index": session["race_index"],
        "track": _track_info(session),
        "grid_assembled": True,
        "starting_lineup": rows,
        "dnq_results": _attach_current_number_colors([
            {"number": r.get("number", "?"), "driver": r.get("driver"), "team": r.get("team")}
            for r in session.get("dnq_results", [])
        ]),
    }
    return result, session


def api_speedweeks_run_race(pending_session: dict, hold=False):
    """Same finish line as api_race_weekend_run_race -- ensures the grid is
    fully assembled (cascading through Clash/Qualifying/Duels if needed),
    then hands off to the exact same run_race()/history-saving/current_race-
    advancing logic every other race weekend uses."""
    session = api_get_or_create_pending_session(pending_session)
    if session is None:
        return None, None
    _ensure_grid(session)
    return api_race_weekend_run_race(session, hold=hold)


# ---------------------------------------------------------------------------
# Standings / Schedule
# ---------------------------------------------------------------------------

def api_chase_stats():
    """Chase-only stats table (Total Points, Points during Chase, Chase Avg.,
    Wins, Top-5, Top-10, Stage W -- all counted from just the 10 Chase races,
    not the whole season) plus each Chase driver's finish in every Chase
    race so far, with '-' for any race they didn't start (not yet run, or
    they missed it for any reason). Returns None outside the Chase."""
    if not engine.chase_active or not engine.chase_field:
        return None

    chase_race_indices = list(range(engine.REGULAR_SEASON_RACES, len(engine.schedule)))
    races = []
    for idx in chase_race_indices:
        saved = engine.race_history[idx] if idx < len(engine.race_history) else None
        races.append({
            "race_index": idx,
            "race_number": idx + 1,
            "race_name": saved.get("race_name") if saved else engine.get_race_display_name(engine.schedule[idx]),
            "completed": bool(saved),
        })

    sorted_items = engine.sort_standings_items(
        [(driver, engine.standings.get(driver, 0)) for driver in engine.chase_field]
    )

    rows = []
    for driver, total_points in sorted_items:
        seed = engine.chase_field.index(driver) + 1
        seed_points = engine.CHASE_SEED_POINTS[seed - 1] if seed - 1 < len(engine.CHASE_SEED_POINTS) else 0
        chase_points = total_points - seed_points

        wins = top5 = top10 = stage_wins = 0
        finishes = []
        for idx in chase_race_indices:
            saved = engine.race_history[idx] if idx < len(engine.race_history) else None
            if not saved:
                finishes.append(None)
                continue
            result = next((r for r in saved.get("results", []) if r.get("driver") == driver), None)
            if not result or not isinstance(result.get("position"), int):
                finishes.append(None)
                continue
            pos = result["position"]
            finishes.append(pos)
            if pos == 1:
                wins += 1
            if pos <= 5:
                top5 += 1
            if pos <= 10:
                top10 += 1
            if saved.get("stage_1_winner") == driver:
                stage_wins += 1
            if saved.get("stage_3_winner") == driver:
                stage_wins += 1
            if saved.get("stage_2_winner") == driver:
                stage_wins += 1

        rows.append({
            "seed": seed,
            "chase_label": engine.get_chase_label(driver).strip(),
            "driver": driver,
            "number": engine.get_driver_number(driver),
            "team": engine.get_driver_team_name(driver),
            "eliminated": driver in engine.chase_eliminated_drivers,
            "total_points": total_points,
            "chase_points": chase_points,
            "chase_avg_finish": engine.format_chase_avg_finish(driver),
            "starts": sum(1 for f in finishes if f is not None),
            "wins": wins,
            "top5": top5,
            "top10": top10,
            "stage_wins": stage_wins,
            "finishes": finishes,
        })

    _attach_current_number_colors(rows)
    return {"races": races, "drivers": rows, "stages_enabled": engine.stages_enabled}


def _cup_poles_by_driver(races):
    """{driver: poles} from a season's saved Cup races (each records its
    pole sitter)."""
    poles = {}
    for race in races or []:
        pole = (race or {}).get("pole")
        if pole and pole != "N/A":
            poles[pole] = poles.get(pole, 0) + 1
    return poles


def _cup_race_grid(races, schedule=None, key="driver"):
    """A Cup season's race-by-race finishes for the standings pages'
    Results view: {"races": [{"race_number", "race_name", "completed"}],
    "finishes": {driver (or car number): [finish per race]}}. The current
    season lists every scheduled race (not-yet-run ones empty)."""
    count = len(schedule) if schedule is not None else len(races or [])
    columns, finishes = [], {}
    for idx in range(count):
        saved = races[idx] if idx < len(races or []) else None
        name = (saved or {}).get("race_name") or (
            engine.get_race_display_name(schedule[idx]) if schedule is not None else f"Race {idx + 1}")
        columns.append({"race_number": idx + 1, "race_name": name, "completed": bool(saved)})
        for row in (saved or {}).get("results") or []:
            k = row.get(key) if key == "driver" else str(row.get(key))
            cell = engine.standings_finish_cell(row)
            if k and cell is not None:
                finishes.setdefault(k, [None] * count)[idx] = cell
        for row in (saved or {}).get("dnq_results") or []:
            k = row.get(key) if key == "driver" else str(row.get(key))
            if k and k not in ("N/A", "?"):
                cells = finishes.setdefault(k, [None] * count)
                if cells[idx] is None:
                    cells[idx] = "DNQ"
    return {"races": columns, "finishes": finishes}


def _lower_race_grid(series, year=None):
    """The same race-by-race view for a National/Truck/ARCA/EV/Junior
    season. The current season comes from its saved results (every race
    week on the schedule); a finished one from the finishes kept with each
    standings row and that year's winners (None if that season predates
    them)."""
    if (year is None or year == engine.current_year) and series in engine.EXTRA_SERIES_KEYS:
        history = engine.lower_series_results_history_list(series)
        plan = engine.extra_series_plan(series)
        columns, finishes = [], {}
        for col, slot in enumerate(plan):
            saved = history[col] if col < len(history) else None
            columns.append({"race_number": col + 1, "completed": bool(saved),
                            "race_name": (saved or {}).get("race_name") or slot["race_name"]})
            for row in (saved or {}).get("full_results") or (saved or {}).get("results") or []:
                cell = engine.standings_finish_cell(row)
                if row.get("driver") and cell is not None:
                    finishes.setdefault(row["driver"], [None] * len(plan))[col] = cell
        return {"races": columns, "finishes": finishes}
    if year is None or year == engine.current_year:
        history = engine.lower_series_results_history_list(series)
        weeks = [i for i in range(len(engine.schedule))
                 if engine.is_lower_series_week(series, i) or (i < len(history) and history[i])]
        columns, finishes = [], {}
        for col, i in enumerate(weeks):
            saved = history[i] if i < len(history) else None
            columns.append({"race_number": col + 1, "completed": bool(saved),
                            "race_name": _lower_series_week_race_name(series, engine.schedule[i], saved, False)})
            for row in (saved or {}).get("full_results") or (saved or {}).get("results") or []:
                cell = engine.standings_finish_cell(row)
                if row.get("driver") and cell is not None:
                    finishes.setdefault(row["driver"], [None] * len(weeks))[col] = cell
        return {"races": columns, "finishes": finishes}
    season = engine.lower_series_standings_dict(series).get(year) or {}
    packed = {} if any((entry or {}).get("finish_log") for entry in season.values()) \
        else engine.archived_finish_logs(series, year)
    if packed:
        # A finished season's logs are packed: read them back for this page.
        season = {name: dict(entry or {}, finish_log=packed.get(name)) for name, entry in season.items()}
    if not any((entry or {}).get("finish_log") for entry in season.values()):
        return None
    wins = sorted((w for w in engine.lower_series_win_history.get(year) or [] if w.get("series") == series),
                  key=lambda w: w.get("race_index", 0))
    indices = [w.get("race_index") for w in wins]
    for entry in season.values():
        for idx, _cell in (entry or {}).get("finish_log") or []:
            if idx not in indices:
                indices.append(idx)
    indices.sort()
    names = {w.get("race_index"): w.get("race_name") for w in wins}
    columns = [{"race_number": col + 1, "race_name": names.get(idx) or f"Race {col + 1}", "completed": True}
               for col, idx in enumerate(indices)]
    position = {idx: col for col, idx in enumerate(indices)}
    finishes = {}
    for driver, entry in season.items():
        log = (entry or {}).get("finish_log") or []
        if log:
            cells = [None] * len(indices)
            for idx, cell in log:
                cells[position[idx]] = cell
            finishes[driver] = cells
    return {"races": columns, "finishes": finishes}


def _standings_car(driver):
    """A driver's car number and team for this season's standings: his
    seat, else (a road course ringer, a Daytona 500 one-off) the car he
    last raced this season."""
    number, team = engine.get_driver_number(driver), engine.get_driver_team_name(driver)
    if str(number) == "??" or team in ("Free Agent", "", None):
        ride = engine.last_season_cup_ride(driver)
        if ride:
            number, team = ride[0], ride[1] or team
    return number, team


def api_standings():
    # Standings for the CURRENT season should include anyone who actually
    # started a race this season, regardless of whether they're still on
    # an active roster right now -- a driver who suffers a career-ending
    # injury (or retires, or loses their ride) mid-season genuinely raced
    # those races and earned those points, and disappearing from the
    # season's own standings is wrong even though they're no longer
    # active going forward. (Previously also required the driver to be in
    # get_active_driver_names(), which incorrectly hid exactly this case.)
    active_standings = {
        driver: points
        for driver, points in engine.standings.items()
        if engine.season_stats.get(driver, {}).get("starts", 0) > 0
    }
    sorted_standings = engine.sort_standings_items(active_standings.items())
    poles = _cup_poles_by_driver(engine.race_history)
    rows = []
    for position, (driver, points) in enumerate(sorted_standings, start=1):
        stats = engine.season_stats.get(driver, {
            "wins": 0, "top5": 0, "top10": 0, "starts": 0, "laps_led": 0,
        })
        number, team = _standings_car(driver)
        rows.append({
            "position": position,
            "driver": driver,
            "number": number,
            "team": team,
            "points": points,
            "avg_finish": engine.format_avg_finish(stats),
            "chase_avg_finish": engine.format_chase_avg_finish(driver) if engine.chase_active else None,
            "chase_label": engine.get_chase_label(driver).strip(),
            "chase_eliminated": driver in engine.chase_eliminated_drivers,
            "starts": stats["starts"],
            "wins": stats["wins"],
            "top5": stats["top5"],
            "top10": stats["top10"],
            "stage_wins": stats.get("stage_wins", 0),
            "poles": poles.get(driver, 0),
            "rookie": engine.is_rookie_driver(driver),
        })
    races_left = max(0, engine.REGULAR_SEASON_RACES - engine.current_race)
    _fmt, _q, chase_races = engine.series_postseason("cup")
    if chase_races and not engine.chase_active and len(engine.schedule) > chase_races:
        races_left = max(0, len(engine.schedule) - chase_races - engine.current_race)
    _attach_current_number_colors(rows)
    return {
        "chase_active": engine.chase_active,
        # The explainer line follows the league's settings.
        **_cup_chase_explainer(),
        "chase_wild_cards": int(engine.get_series_setting("cup", "wild_cards") or 0),
        "regular_season_races_left": races_left,
        "rows": rows,
        "stages_enabled": engine.stages_enabled,
        "race_grid": _cup_race_grid(engine.race_history, engine.schedule),
    }


def api_non_chase_standings():
    """Standings as if the Chase format didn't exist -- continuous points
    accumulation all season, open to every driver who's started a race
    this season, not just the 16-driver Chase field. Identical to the
    regular Cup Series standings before the Chase starts; diverges once
    apply_chase_reset() would otherwise overwrite the 16 Chase drivers'
    running totals."""
    active_standings = {
        driver: engine.get_non_chase_points(driver)
        for driver in engine.standings
        if engine.season_stats.get(driver, {}).get("starts", 0) > 0
    }
    sorted_standings = engine.sort_standings_items(active_standings.items())
    poles = _cup_poles_by_driver(engine.race_history)
    rows = []
    for position, (driver, points) in enumerate(sorted_standings, start=1):
        stats = engine.season_stats.get(driver, {
            "wins": 0, "top5": 0, "top10": 0, "starts": 0, "laps_led": 0,
        })
        number, team = _standings_car(driver)
        rows.append({
            "position": position,
            "driver": driver,
            "number": number,
            "team": team,
            "points": points,
            "avg_finish": engine.format_avg_finish(stats),
            "starts": stats["starts"],
            "wins": stats["wins"],
            "top5": stats["top5"],
            "top10": stats["top10"],
            "stage_wins": stats.get("stage_wins", 0),
            "poles": poles.get(driver, 0),
            "rookie": engine.is_rookie_driver(driver),
        })
    _attach_current_number_colors(rows)
    return {
        "chase_active": engine.chase_active,
        "rows": rows,
        "stages_enabled": engine.stages_enabled,
        "race_grid": _cup_race_grid(engine.race_history, engine.schedule),
    }


def _cup_chase_explainer():
    """The Cup standings' "Top N qualify" line: the Cup Series' postseason
    settings in effect (the Commissioner's, else the league's)."""
    fmt, qualifiers, _races = engine.series_postseason("cup")
    return {
        "chase_enabled": fmt != "full_season" and bool(qualifiers),
        "chase_field_size": qualifiers or engine.CHASE_FIELD_SIZE,
        "chase_name": "Playoffs" if fmt == "playoffs" else "Chase",
    }


def _saved_race_stage_points(race):
    """{driver: stage points} for one saved race (disqualified cars'
    stage finishes don't count). Computed once per race, then looked up
    for each car -- rebuilding it per car made History slow."""
    disqualified = {res.get("driver") for res in race.get("results", []) if res.get("disqualified")}
    totals = {}
    for key in engine.STAGE_RESULT_KEYS:
        stage = [r for r in (race.get(key) or []) if r.get("driver") not in disqualified]
        for i, r in enumerate(stage[:len(engine.STAGE_POINTS_SYSTEM)]):
            driver = r.get("driver")
            totals[driver] = totals.get(driver, 0) + engine.STAGE_POINTS_SYSTEM[i]
    return totals


def _saved_result_owner_points(race, row, stage_points=None):
    """Owner points one car earned in one saved race. Races saved since
    owner standings were added carry "owner_points" (including Daytona
    Duel points); older ones are rebuilt from the finishing position and
    the saved stage results (Duel points weren't kept for those).
    stage_points: that race's _saved_race_stage_points(), if already built."""
    if "owner_points" in row:
        return row.get("owner_points") or 0
    if row.get("disqualified"):
        return 0
    position = row.get("position")
    points = 0
    if isinstance(position, int) and 1 <= position <= len(engine.POINTS_SYSTEM):
        points = engine.POINTS_SYSTEM[position - 1]
    if stage_points is None:
        stage_points = _saved_race_stage_points(race)
    return points + stage_points.get(row.get("driver"), 0)


def _owner_playoff_boundaries(chase_races):
    """Same round cut points as engine.get_playoff_round_boundaries(), for
    a given Chase length (so a past season uses its own)."""
    total = max(4, chase_races)
    r1 = max(0, round(total * 0.3) - 1)
    r2 = max(r1 + 1, round(total * 0.6) - 1)
    r3 = max(r2 + 1, round(total * 0.9) - 1)
    return r1, r2, r3, total - 1


def _build_owner_standings_rows(races, colors_for_car, chase=None):
    """Owner standings by car number from a season's saved races (a list
    that may contain None for races not yet run). Each car keeps its
    points no matter who drove it.

    chase: that season's Chase settings (see engine.get_current_owner_
    chase_settings) or None for a full-season points race. Owners get the
    same Chase as drivers: once the regular season ends, the top
    field_size full-time cars (by owner points) are reset to seed points.
    "chase" -- most points after the final race wins, cars that can no
    longer catch the leader are marked eliminated. "playoffs" -- the same
    round cuts/reseeds as drivers, and the best finisher of the final 4 in
    the last race is champion. Ties: wins, average finish, top 5s, top 10s.
    colors_for_car(number, team, drivers, latest_row) -> colors.
    Returns (rows, chase_started)."""
    cars = {}
    total_races = len(races)

    def sort_key(number):
        car = cars[number]
        avg = car["finish_total"] / car["starts"] if car["starts"] else 999.0
        return (-car["points"], -car["wins"], avg, -car["top5"], -car["top10"], engine.sort_car_number_value(car["number"]))

    reg_races = chase["regular_season_races"] if chase else None
    field_size = chase["field_size"] if chase else 0
    # The same rules as the drivers' Chase/Playoffs (older seasons' stored
    # settings lack the newer options; today's settings stand in).
    new_playoffs = bool(chase) and chase.get("format") == "playoffs" and chase.get("rounds") is not None
    def _opt(name, fallback):
        return chase.get(name, fallback) if chase else fallback
    wild_cards = _opt("wild_cards", int(engine.get_series_setting("cup", "wild_cards") or 0))
    wi_qualify = _opt("win_and_in_qualifies", engine.win_and_in_qualifies("cup"))
    wi_advance = _opt("win_and_in_advances", engine.win_and_in_advances("cup"))
    use_pp = _opt("playoff_points", bool(engine.get_series_setting("cup", "playoff_points")))
    po_win = _opt("po_per_win", int(engine.get_series_setting("cup", "po_per_win") or 0))
    po_stage = _opt("po_per_stage", int(engine.get_series_setting("cup", "po_per_stage") or 0))
    qualifiers = _opt("qualifiers", field_size)
    # The Chase starting points that season used (the table can be edited
    # later in the Commissioner; a past season keeps its own).
    stored_seeds = list((chase or {}).get("seed_points") or [])
    def seed_table(n):
        if len(stored_seeds) >= n:
            return stored_seeds[:n]
        return engine.build_seed_points_table(n)
    playoff_pts = {}          # car number -> playoff points (Playoffs format)
    round_start_idx = None
    chase_started = False
    chase_field = []          # numbers, by seed
    alive = []                # playoffs: numbers still in contention
    playoff_round = 0
    round_start = {}          # see engine.playoff_round_start
    eliminated = set()
    regular_season = {}

    for idx, race in enumerate(races):
        if not race:
            continue
        penalties = {}
        for dq in race.get("disqualifications") or []:
            if dq.get("points_penalty"):
                key = str(dq.get("number"))
                penalties[key] = penalties.get(key, 0) + dq["points_penalty"]
        stage_points = None
        # A car that ran a one-off number that week (Daytona 2027) scores
        # for its season-long number ("owner_number").
        owner_key = {
            str(row.get("number")): str(row["owner_number"])
            for row in race.get("results", []) if row.get("owner_number") not in (None, "")
        }
        for row in race.get("results", []):
            if stage_points is None and "owner_points" not in row:
                stage_points = _saved_race_stage_points(race)
            run_number = str(row.get("number", "?"))
            if run_number in ("?", ""):
                continue
            number = owner_key.get(run_number, run_number)
            car = cars.setdefault(number, {
                "number": row.get("owner_number") or row.get("number"), "team": row.get("team"), "points": 0,
                "starts": 0, "wins": 0, "top5": 0, "top10": 0, "stage_wins": 0,
                "finish_total": 0, "drivers": {}, "latest_row": row, "full_time": False,
            })
            car["team"] = row.get("team") or car["team"]
            car["latest_row"] = row
            if not chase_started:
                car["full_time"] = row.get("entry_status") == "chartered" or bool(row.get("open_full_time"))
            car["points"] += _saved_result_owner_points(race, row, stage_points) - penalties.pop(run_number, 0)
            position = row.get("position")
            if isinstance(position, int):
                car["starts"] += 1
                car["finish_total"] += position
                car["wins"] += position == 1
                car["top5"] += position <= 5
                car["top10"] += position <= 10
            driver = row.get("driver")
            if driver:
                car["drivers"][driver] = car["drivers"].get(driver, 0) + 1
        for key in ("stage_1_winner_number", "stage_2_winner_number", "stage_3_winner_number"):
            number = str(race.get(key, "?"))
            number = owner_key.get(number, number)
            if number in cars and race.get(key.replace("_number", "")) not in (None, "N/A"):
                cars[number]["stage_wins"] += 1
                if new_playoffs and use_pp and po_stage:
                    playoff_pts[number] = playoff_pts.get(number, 0) + po_stage
        if new_playoffs and use_pp and po_win:
            results = race.get("results") or []
            if results and not results[0].get("disqualified"):
                n0 = str(results[0].get("number"))
                n0 = owner_key.get(n0, n0)
                playoff_pts[n0] = playoff_pts.get(n0, 0) + po_win

        if not chase:
            continue
        is_final = idx == total_races - 1
        if chase_started and chase["format"] == "playoffs" and chase.get("rounds") is not None:
            # The season's own Playoffs shape (Commissioner -> Series): cut
            # at the end of each round, reset to its points; a one-race
            # final goes to the best finisher of the cars left.
            length, cut, rounds = chase["round_length"], chase["eliminations"], chase["rounds"]
            bases = chase.get("round_bases") or [2000 + 1000 * i for i in range(rounds + 1)]
            if playoff_round <= rounds and idx - reg_races == playoff_round * length - 1:
                target = max(2, qualifiers - playoff_round * cut)
                winners = []
                if wi_advance:
                    first = reg_races + (playoff_round - 1) * length
                    for j in range(first, idx + 1):
                        rr = races[j] if j < len(races) else None
                        res = (rr or {}).get("results") or []
                        if res:
                            w = str(res[0].get("number"))
                            w = owner_key.get(w, w) if j == idx else w
                            if w in alive and w not in winners:
                                winners.append(w)
                by_points = sorted(alive, key=sort_key)
                advancing = winners[:target] + [n for n in by_points if n not in winners][:max(0, target - len(winners[:target]))]
                eliminated.update(n for n in alive if n not in advancing)
                for number in alive:
                    track = round_start.setdefault(number, {"start": cars[number]["points"], "earned": 0})
                    track["earned"] += cars[number]["points"] - track["start"]
                    if number not in advancing:
                        # Back to the first round's points plus all it's scored since.
                        cars[number]["points"] = bases[0] + (playoff_pts.get(number, 0) if use_pp else 0) + track["earned"]
                playoff_round += 1
                final_round = playoff_round > rounds
                base = bases[min(playoff_round - 1, len(bases) - 1)]
                for number in advancing:
                    cars[number]["points"] = base + (playoff_pts.get(number, 0) if use_pp and not final_round else 0)
                    round_start[number]["start"] = cars[number]["points"]
                alive = sorted(advancing, key=lambda n: -cars[n]["points"])
            if is_final and playoff_round > rounds and chase.get("final_races", 1) == 1:
                # As the drivers': final-round points plus this race's
                # finishing points only, always in finishing order.
                results = race.get("results", [])
                finish = [owner_key.get(str(r.get("number")), str(r.get("number"))) for r in results]
                finish = [n for n in finish if n in alive]
                finish += [n for n in alive if n not in finish]
                pos = {owner_key.get(str(r.get("number")), str(r.get("number"))): i for i, r in enumerate(results, start=1)}
                table = engine.series_points_table("cup")
                base = bases[-1]
                values = engine.strict_title_order(finish, lambda n: base + (
                    table[pos[n] - 1] if n in pos and pos[n] <= len(table) else 0))
                for n, pts in values.items():
                    cars[n]["points"] = pts
        elif chase_started and chase["format"] == "playoffs":
            # Round cutoffs and reseeds, then the Championship 4 finale.
            r1, r2, r3, _final = _owner_playoff_boundaries(chase["chase_races"])
            boundary = {1: r1, 2: r2, 3: r3}.get(playoff_round)
            if playoff_round < 4 and idx - reg_races == boundary:
                ratio = {1: 0.75, 2: 0.5, 3: 0.25}[playoff_round]
                target = max(4, round(field_size * ratio))
                ranked = sorted(alive, key=sort_key)
                eliminated.update(ranked[target:])
                alive = ranked[:target]
                playoff_round += 1
                if playoff_round < 4:
                    for seed_points, number in zip(seed_table(len(alive)), alive):
                        cars[number]["points"] = seed_points
            if is_final and playoff_round == 4:
                finish = [str(r.get("number")) for r in race.get("results", []) if str(r.get("number")) in alive]
                if finish:
                    champ = finish[0]
                    highest_other = max((c["points"] for n, c in cars.items() if n != champ), default=0)
                    cars[champ]["points"] = highest_other + 1000
        if chase_started and not is_final and chase_field:
            # Mathematical elimination, same check as the drivers' recap.
            leader_points = max(cars[n]["points"] for n in chase_field)
            max_points_left = engine.series_most_points_left("cup", max(0, total_races - (idx + 1)))
            for number in chase_field:
                if leader_points - cars[number]["points"] > max_points_left:
                    eliminated.add(number)
        if idx == reg_races - 1 and not chase_started:
            ranked = sorted(cars, key=sort_key)
            for position, number in enumerate(ranked, start=1):
                regular_season[number] = {"position": position, "points": cars[number]["points"]}
            eligible = [n for n in ranked if cars[n]["full_time"]]
            wins = {n: cars[n]["wins"] for n in eligible}
            if new_playoffs:
                chase_field = engine.choose_postseason_field(eligible, wins, qualifiers, win_and_in=wi_qualify)
                if use_pp:
                    for i, n in enumerate(eligible[:len(engine.PLAYOFF_REGULAR_SEASON_BONUS)]):
                        playoff_pts[n] = playoff_pts.get(n, 0) + engine.PLAYOFF_REGULAR_SEASON_BONUS[i]
                rank = {n: i for i, n in enumerate(eligible)}
                for number in chase_field:
                    cars[number]["points"] = chase["round_bases"][0] + (playoff_pts.get(number, 0) if use_pp else 0)
                chase_field = sorted(chase_field, key=lambda n: (-cars[n]["points"], rank[n]))
            elif chase.get("format") == "playoffs" and chase.get("round_bases"):
                chase_field = eligible[:field_size]
                for number in chase_field:
                    cars[number]["points"] = chase["round_bases"][0]
            else:
                chase_field = engine.choose_postseason_field(eligible, wins, field_size, wild_cards=wild_cards)
                for seed_points, number in zip(seed_table(len(chase_field)), chase_field):
                    cars[number]["points"] = seed_points
            alive = list(chase_field)
            round_start = {n: {"start": cars[n]["points"], "earned": 0} for n in chase_field}
            playoff_round = 1
            chase_started = True

    rows = []
    for number in sorted(cars, key=sort_key):
        car = cars[number]
        drivers = sorted(car["drivers"].items(), key=lambda item: -item[1])
        seed = chase_field.index(number) + 1 if number in chase_field else None
        rows.append({
            "number": car["number"],
            "team": car["team"],
            "drivers": [{"driver": name, "starts": starts} for name, starts in drivers],
            "points": car["points"],
            "avg_finish": round(car["finish_total"] / car["starts"], 1) if car["starts"] else None,
            "starts": car["starts"],
            "wins": car["wins"],
            "top5": car["top5"],
            "top10": car["top10"],
            "stage_wins": car["stage_wins"],
            "chase_seed": seed,
            "chase_eliminated": number in eliminated,
            # Charter status of the car's latest race (the yellow open-car dot).
            "entry_status": car["latest_row"].get("entry_status"),
            "regular_season_position": (regular_season.get(number) or {}).get("position"),
            "regular_season_points": (regular_season.get(number) or {}).get("points"),
            "number_colors": colors_for_car(number, car["team"], [d for d, _ in drivers], car["latest_row"]),
        })
    for position, row in enumerate(rows, start=1):
        row["position"] = position
    return rows, chase_started


def api_owner_standings():
    """Current season Cup Series owner standings, by car number."""
    def colors_for_car(number, team_name, drivers, latest_row):
        team_data = engine.get_team_by_name(team_name)
        for seat in (team_data or {}).get("seats", []):
            if str(seat.get("number")) == number and seat.get("driver"):
                return engine.get_number_colors_for_driver(seat["driver"])
        if latest_row.get("number_colors"):
            return latest_row["number_colors"]
        return engine.get_number_colors_for_driver(drivers[0]) if drivers else None

    # Once the Chase is on, use the settings recorded when it started;
    # before that, the current settings decide what's coming.
    upcoming = engine.get_current_owner_chase_settings()
    chase = upcoming
    if engine.chase_active:
        chase = engine.owner_chase_settings_history.get(engine.current_year) or upcoming
    rows, chase_started = _build_owner_standings_rows(engine.race_history, colors_for_car, chase)
    return {
        "rows": rows,
        "stages_enabled": engine.stages_enabled,
        "chase_active": chase_started,
        "chase_enabled": chase is not None,
        "chase_format": (chase or {}).get("format"),
        "chase_field_size": (chase or {}).get("field_size"),
        "regular_season_races_left": max(0, engine.REGULAR_SEASON_RACES - engine.current_race),
        "race_grid": _cup_race_grid(engine.race_history, engine.schedule, key="number"),
    }


def api_clash_results():
    """Full Clash finishing order for the CURRENT season, if it's been run.
    api_schedule() only exposes the winner for the schedule row itself --
    this is the complete field, for the schedule page's clickable Clash
    row to show in a results popup (same idea as clicking a normal race)."""
    cache = engine.clash_result_cache
    if not cache or cache.get("year") != engine.current_year or not cache.get("results"):
        return None
    rows = [dict(r) for r in cache["results"]]
    _attach_current_number_colors(rows)
    return {
        "year": cache["year"],
        "field_size": cache.get("field_size", len(rows)),
        "results": rows,
        "race_events": cache.get("race_events") or [],
        "laps": cache.get("laps") or engine.EXHIBITIONS_2027["The Clash"]["laps"],
        "track_type": cache.get("track_type") or "superspeedway",
    }


def _race_miles(laps, track_length):
    """Scheduled race distance in miles (laps x track length), to 0.1 mi;
    None when either is unknown."""
    try:
        miles = float(laps) * float(track_length)
    except (TypeError, ValueError):
        return None
    if miles <= 0:
        return None
    miles = round(miles, 1)
    return int(miles) if miles == int(miles) else miles


def api_schedule():
    rows = []
    allstar_index = engine.ALLSTAR_BEFORE_RACE_INDEX  # index of the race AFTER which All-Star runs
    allstar_cache = engine.allstar_result_cache
    allstar_year_matches = allstar_cache and allstar_cache.get("year") == engine.current_year
    clash_cache = engine.clash_result_cache
    clash_year_matches = clash_cache and clash_cache.get("year") == engine.current_year
    lower_keys = [key for key in engine.ALL_LOWER_SERIES_KEYS if engine.is_series_enabled(key)]
    lower_saved = {key: engine.lower_series_results_history_list(key) for key in lower_keys}

    clash_next = False   # (one NEXT at a time: The Clash, then the Daytona 500)
    for i, race in enumerate(engine.schedule):
        # Inject The Clash immediately before the Daytona 500 (always race 0).
        if i == 0 and (engine.exhibition_enabled("clash") or (clash_year_matches and clash_cache.get("results"))):
            completed = clash_year_matches and bool(clash_cache.get("results"))
            winner_entry = clash_cache["results"][0] if completed else None
            clash_next = engine.current_race == 0 and not completed and not any(engine.race_history[:1])
            rows.append({
                "race_number": None,
                "name": "The Clash",
                "track": engine.EXHIBITIONS_2027["The Clash"]["track"],
                "type": "exhibition",
                "track_length": engine.schedule[0].get("track_length") if engine.schedule else None,
                "laps": engine.EXHIBITIONS_2027["The Clash"]["laps"],
                "completed": completed,
                "winner": f"#{winner_entry['number']} {winner_entry['driver']}" if completed and winner_entry else None,
                "winner_name": winner_entry["driver"] if completed and winner_entry else None,
                "winner_number": winner_entry.get("number") if completed and winner_entry else None,
                "winner_number_colors": engine.get_number_colors_for_driver(winner_entry["driver"]) if completed and winner_entry else None,
                "is_next": clash_next,
                "is_clash": True,
                "is_allstar": False,
            })

        # Inject the All-Star row before its week's race (the World 600 by
        # default; the Editor's Schedule tab can move it).
        if i == engine.ALLSTAR_BEFORE_RACE_INDEX - 1 and (engine.exhibition_enabled("allstar") or (allstar_year_matches and allstar_cache.get("allstar_results"))):
            completed = allstar_year_matches and bool(allstar_cache.get("allstar_results"))
            available = api_allstar_is_available()
            allstar_track = engine.get_allstar_track() or {}
            winner_entry = allstar_cache["allstar_results"][0] if completed else None
            rows.append({
                "race_number": None,
                "name": allstar_cache.get("allstar_track", "All-Star Race") if allstar_year_matches else engine.get_open_track().get("race_name", "All-Star Race").replace("The Open at", "All-Star Race at"),
                "type": "all_star",
                "track": allstar_track.get("name"),
                "track_length": allstar_track.get("track_length"),
                "laps": allstar_track.get("laps"),
                "completed": completed,
                "winner": f"#{winner_entry['number']} {winner_entry['driver']}" if completed and winner_entry else None,
                "winner_name": winner_entry["driver"] if completed and winner_entry else None,
                "winner_number": winner_entry.get("number") if completed and winner_entry else None,
                "winner_number_colors": engine.get_number_colors_for_driver(winner_entry["driver"]) if completed and winner_entry else None,
                "is_next": available and not completed,
                "is_allstar": True,
            })

        # Exhibition events (Prelude, 6 Hours, Rally) that weekend.
        for key in engine.SPECIAL_EVENT_KEYS:
            res = engine.special_event_result(key)
            if engine.special_event_week(key) - 1 != i or not (engine.exhibition_enabled(key) or res):
                continue
            w = (res or {}).get("winner")
            wrow = next((r for r in (res or {}).get("results") or [] if r.get("driver") == w), {}) if w else {}
            rows.append({
                "race_number": None, "name": engine.SPECIAL_EVENT_NAMES[key], "type": "exhibition",
                "track": (res or {}).get("track") or _special_event_place(key),
                "track_length": None, "laps": (res or {}).get("laps"),
                "completed": bool(res),
                "winner": f"#{wrow.get('number')} {w}" if w else None,
                "winner_name": w, "winner_number": wrow.get("number"), "winner_number_colors": wrow.get("number_colors"),
                "is_next": False, "is_allstar": False, "is_clash": False, "is_special": key, "year": engine.current_year,
            })

        saved = engine.race_history[i] if i < len(engine.race_history) else None
        winner_name = saved.get("winner") if saved else None
        rows.append({
            "race_number": i + 1,
            "name": engine.get_race_display_name(race),
            "track": race.get("name"),
            "type": race.get("type"),
            "track_length": race.get("track_length"),
            "laps": race.get("laps"),
            "completed": bool(saved),
            "winner": engine.format_saved_winner(saved) if saved else None,
            "winner_name": winner_name,
            "winner_number": saved.get("winner_number") if saved else None,
            "winner_number_colors": engine.get_number_colors_for_driver(winner_name) if winner_name and winner_name != "N/A" else None,
            "is_next": (i == engine.current_race) and not saved and not api_allstar_is_available() and not (i == 0 and clash_next),
            "is_allstar": False,
            "is_clash": False,
            # The Schedule Grid: each enabled lower series' race that week
            # (None on its off weeks).
            "lower_series": {
                key: ((engine.lower_series_race_info(race, key) or {}).get("race_name")
                      if key in engine.EXTRA_SERIES_KEYS else
                      _lower_series_week_race_name(key, race, lower_saved[key][i] if i < len(lower_saved[key]) else None, False))
                if engine.is_lower_series_week(key, i) else None
                for key in lower_keys
            },
        })
    for row in rows:
        row["miles"] = _race_miles(row.get("laps"), row.get("track_length"))
    return rows


def api_race_result_detail(race_index: int):
    if race_index < 0 or race_index >= len(engine.race_history):
        return None
    saved = engine.race_history[race_index]
    if not saved:
        return None
    return _attach_saved_race_colors(saved, engine.current_year, race_index)


def _manufacturer_for_team_year(team_name, year):
    """The manufacturer a team ran in a given season (team_manufacturer_
    history, whose inner year keys may be ints or strings after a save/
    load), falling back to the team's current make."""
    names = engine.get_team_name_aliases(engine.get_current_team_name_for(team_name) or team_name) | {team_name}
    # Also every team (closed ones included) that has gone by this name: a
    # team renamed and later closed or merged keeps its history under its
    # last name, which the active-team lookup above can't see.
    for other in engine.teams:
        if team_name == other.get("name") or team_name in (other.get("former_names") or []):
            names.add(other.get("name"))
            names.update(other.get("former_names") or [])
    for name in names:
        yearly = engine.team_manufacturer_history.get(name) or {}
        make = yearly.get(year, yearly.get(str(year)))
        if make:
            return make
    team_data = engine.get_team_by_name(team_name)
    return team_data.get("manufacturer") if team_data else None


def manufacturer_points_for_finish(position):
    """Real-life NASCAR manufacturer points: 40 for a win, 35 for 2nd, then
    one fewer per spot (34 for 3rd, 33 for 4th ...), never below 1."""
    try:
        position = int(position)
    except (TypeError, ValueError):
        return 0
    if position <= 0:
        return 0
    if position == 1:
        return 40
    return max(1, 37 - position)


def _manufacturer_rows_from_races(races, make_for_team):
    """Manufacturer standings the real-life way: in each race only each
    make's highest-finishing car scores, on finishing position alone (no
    stage points, no other bonuses). Ranked by points, then wins."""
    from collections import defaultdict
    make_wins, make_points = defaultdict(int), defaultdict(int)
    for race in races:
        if not race:
            continue
        best = {}
        for r in race.get("results", []) or []:
            try:
                pos = int(r.get("position"))
            except (TypeError, ValueError):
                continue
            make = make_for_team(r.get("team")) or "Unknown"
            if make not in best or pos < best[make]:
                best[make] = pos
        for make, pos in best.items():
            make_points[make] += manufacturer_points_for_finish(pos)
            if pos == 1:
                make_wins[make] += 1
    rows = sorted(
        [{"manufacturer": m, "wins": make_wins[m], "points": make_points[m]}
         for m in set(make_wins) | set(make_points) if m != "Unknown"],
        key=lambda r: (-r["points"], -r["wins"], r["manufacturer"]),
    )
    for i, r in enumerate(rows, start=1):
        r["position"] = i
    return rows


def _season_manufacturer_rows(year, entries, races):
    """A completed season's manufacturer standings, from its saved race
    results (each car counts for the make its team ran that year)."""
    cache = {}

    def make_for(team_name):
        if team_name not in cache:
            cache[team_name] = _manufacturer_for_team_year(team_name, year)
        return cache[team_name]

    return _manufacturer_rows_from_races(races, make_for)


def _format_year_ranges(years):
    """[2026, 2027, 2028, 2031] -> "2026–2028, 2031"."""
    years = sorted(set(years))
    parts, start, prev = [], None, None
    for y in years:
        if start is None:
            start = prev = y
        elif y == prev + 1:
            prev = y
        else:
            parts.append(f"{start}–{prev}" if prev != start else str(start))
            start = prev = y
    if start is not None:
        parts.append(f"{start}–{prev}" if prev != start else str(start))
    return ", ".join(parts)


def api_manufacturer_history():
    """History -> Manufacturers: every make that has raced in the Cup Series
    in this league (a season counts if one of its cars started a race),
    with the seasons it competed, its Cup wins and manufacturer titles, plus
    the manufacturer champion of every completed season."""
    from collections import defaultdict
    seasons = defaultdict(set)
    wins = defaultdict(int)
    titles = defaultdict(int)
    make_cache = {}

    def make_for(team_name, year):
        key = (team_name, year)
        if key not in make_cache:
            make_cache[key] = _manufacturer_for_team_year(team_name, year) or "Unknown"
        return make_cache[key]

    def tally_races(year, races):
        for race in races:
            if not race:
                continue
            for r in race.get("results", []):
                make = make_for(r.get("team"), year)
                seasons[make].add(year)
                if r.get("position") == 1:
                    wins[make] += 1

    champions = []
    for year in sorted(engine.race_winner_history):
        races = engine.race_winner_history.get(year) or []
        tally_races(year, races)
        entries = engine.standings_history.get(year)
        if not entries:
            continue
        rows = _season_manufacturer_rows(year, entries, races)
        if rows:
            champ = rows[0]
            titles[champ["manufacturer"]] += 1
            champions.append({
                "year": year,
                "manufacturer": champ["manufacturer"],
                "wins": champ["wins"],
                "points": champ["points"],
                "runner_up": rows[1]["manufacturer"] if len(rows) > 1 else None,
            })
    current_year = engine.current_year
    if current_year not in engine.race_winner_history:
        tally_races(current_year, engine.race_history)

    current_makes = {
        t.get("manufacturer") for t in engine.teams
        if not t.get("closed") and any(not engine.is_inactive_seat(s) for s in t.get("seats", []))
    }
    manufacturers = []
    for make, years in seasons.items():
        if make == "Unknown":
            continue
        manufacturers.append({
            "manufacturer": make,
            "years": _format_year_ranges(years),
            "first_year": min(years),
            "last_year": max(years),
            "seasons": len(years),
            "wins": wins[make],
            "titles": titles[make],
            "active": make in current_makes,
        })
    manufacturers.sort(key=lambda r: (-r["titles"], -r["wins"], r["first_year"], r["manufacturer"]))
    champions.sort(key=lambda r: -r["year"])
    return {
        "current_year": current_year,
        "season_in_progress": current_year not in engine.race_winner_history and any(engine.race_history),
        "manufacturers": manufacturers,
        "champions": champions,
    }


def _past_season_owner_rows(year, entries, races):
    """A completed season's owner standings (by car number), with that
    season's owner Chase settings. Returns (rows, chase_started, chase_settings)."""
    kept = (engine.owner_standings_history or {}).get(year)
    if kept:
        return kept["rows"], kept["chase_started"], kept["chase"]
    rows, chase_started, chase = _build_past_season_owner_rows(year, entries, races)
    # Kept for good once the season is over (every race run and the final
    # standings recorded), so it's built at most once.
    if races and all(races) and year in engine.standings_history:
        if not isinstance(engine.owner_standings_history, dict):
            engine.owner_standings_history = {}
        engine.owner_standings_history[year] = {
            "rows": rows, "chase_started": chase_started, "chase": copy.deepcopy(chase)}
    return rows, chase_started, chase


def _build_past_season_owner_rows(year, entries, races):
    chase_entries = [e for e in entries if e.get("made_chase")]
    def past_colors_for_car(number, team_name, drivers, latest_row):
        for driver in drivers:
            entry = next((e for e in entries if e.get("driver") == driver), None)
            if entry and str(entry.get("number")) == number and entry.get("number_colors"):
                return entry["number_colors"]
        return latest_row.get("number_colors")

    owner_chase = engine.owner_chase_settings_history.get(year)
    if owner_chase is None and chase_entries:
        # A season finished before owner Chase settings were recorded: its
        # driver Chase field size is known; the format is assumed to be the
        # league's current one.
        owner_chase = {
            "format": "playoffs" if engine.championship_format == "playoffs" else "chase",
            "field_size": len(chase_entries),
            "regular_season_races": engine.REGULAR_SEASON_RACES,
            "chase_races": max(1, len(races) - engine.REGULAR_SEASON_RACES),
        }
    owner_rows, owner_chase_started = _build_owner_standings_rows(races, past_colors_for_car, owner_chase)
    return owner_rows, owner_chase_started, owner_chase


def api_season_standings_tabs(year: int):
    """Every standings tab for a completed season, rebuilt from what that
    season saved: its final Cup standings (standings_history -- including
    each driver's Chase qualification, regular-season position/points and
    rookie flag), every race's full results (race_winner_history), and the
    National/Truck Series standings and Chase records for that year.
    Returns None if the season has no saved standings."""
    entries = engine.standings_history.get(year)
    if not entries:
        return None
    races = engine.race_winner_history.get(year) or []
    stages_enabled = engine.stages_enabled

    cup_rows = [dict(e) for e in entries]
    season_poles = _cup_poles_by_driver(races)
    for row in cup_rows:
        row["poles"] = season_poles.get(row.get("driver"), 0)

    # --- Chase Stats (only if that season had a Chase field) ---
    chase_entries = sorted(
        [e for e in entries if e.get("made_chase")],
        key=lambda e: (e.get("regular_season_position") or 999),
    )
    chase = None
    if chase_entries and len(races) > engine.REGULAR_SEASON_RACES:
        chase_indices = list(range(engine.REGULAR_SEASON_RACES, len(races)))
        chase_races = [
            {
                "race_index": idx,
                "race_number": idx + 1,
                "race_name": (races[idx] or {}).get("race_name") or f"Race {idx + 1}",
                "completed": bool(races[idx]),
            }
            for idx in chase_indices
        ]
        chase_rows = []
        for seed, e in enumerate(chase_entries, start=1):
            driver = e.get("driver")
            finishes, chase_points = [], 0
            wins = top5 = top10 = stage_wins = 0
            for idx in chase_indices:
                race = races[idx] or {}
                result = next((r for r in race.get("results", []) if r.get("driver") == driver), None)
                if not result or not isinstance(result.get("position"), int):
                    finishes.append(None)
                    continue
                pos = result["position"]
                finishes.append(pos)
                chase_points += result.get("race_points", 0) or 0
                wins += pos == 1
                top5 += pos <= 5
                top10 += pos <= 10
                stage_wins += sum(race.get(k) == driver for k in ("stage_1_winner", "stage_2_winner", "stage_3_winner"))
            started = [f for f in finishes if f is not None]
            chase_rows.append({
                "seed": seed,
                "chase_label": str(seed),
                "driver": driver,
                "number": e.get("number"),
                "number_colors": e.get("number_colors"),
                "team": e.get("team"),
                "eliminated": False,
                "total_points": e.get("points", 0),
                "chase_points": chase_points,
                "chase_avg_finish": f"{sum(started) / len(started):.1f}" if started else "--",
                "starts": len(started),
                "wins": wins,
                "top5": top5,
                "top10": top10,
                "stage_wins": stage_wins,
                "finishes": finishes,
            })
        chase_rows.sort(key=lambda r: (-r["total_points"], -r["wins"], r["seed"]))
        chase = {"races": chase_races, "drivers": chase_rows, "stages_enabled": stages_enabled}

    # --- Non-Chase standings: everyone's real points all season ---
    chase_points_by_driver = {r["driver"]: r["chase_points"] for r in (chase or {}).get("drivers", [])}
    non_chase_rows = []
    for e in entries:
        row = dict(e)
        row["poles"] = season_poles.get(row.get("driver"), 0)
        if e.get("made_chase") and e.get("regular_season_points") is not None and e.get("driver") in chase_points_by_driver:
            row["points"] = e["regular_season_points"] + chase_points_by_driver[e["driver"]]
        non_chase_rows.append(row)
    # Ties keep that season's final Cup order -- the same tiebreakers the
    # live standings used.
    non_chase_rows.sort(key=lambda r: (-r.get("points", 0), r.get("position", 999)))
    for position, row in enumerate(non_chase_rows, start=1):
        row["position"] = position

    # --- Manufacturer standings: full-time entries' points and wins ---
    manufacturer_rows = _season_manufacturer_rows(year, entries, races)

    # --- Rookie of the Year ---
    roty_rows = [dict(e) for e in entries if e.get("rookie")]
    roty_rows.sort(key=lambda r: (-r.get("points", 0), r.get("position", 999)))
    for i, r in enumerate(roty_rows, start=1):
        r["position"] = i

    # --- Owner standings (by car number) ---
    owner_rows, owner_chase_started, owner_chase = _past_season_owner_rows(year, entries, races)

    # --- National / Truck Series ---
    def lower(series_key):
        rows = engine.get_lower_series_standings_rows(series_key, year=year)
        chase_races, field_size = engine.get_lower_series_chase_settings(series_key)
        info = engine.get_lower_series_chase_info(series_key, year)
        return {
            "rows": rows,
            "chase_enabled": info is not None,
            "chase_active": info is not None,
            "chase_field_size": len(info["field"]) if info else field_size,
            "chase_races": chase_races,
            "regular_season_races_left": 0,
            "stages_enabled": engine.series_has_stages(series_key),
            "race_grid": _lower_race_grid(series_key, year),
        }

    cup_grid = _cup_race_grid(races) if any(races) else None
    return {
        "year": year,
        "stages_enabled": stages_enabled,
        "cup": {"rows": cup_rows, "chase_active": bool(chase_entries), "regular_season_races_left": 0, "stages_enabled": stages_enabled,
                "race_grid": cup_grid},
        "chase_stats": chase,
        "non_chase": {"rows": non_chase_rows, "chase_active": bool(chase_entries), "stages_enabled": stages_enabled,
                      "race_grid": cup_grid},
        "owner": {
            "rows": owner_rows, "stages_enabled": stages_enabled,
            "race_grid": _cup_race_grid(races, key="number") if any(races) else None,
            "chase_active": owner_chase_started,
            "chase_format": (owner_chase or {}).get("format"),
            "chase_field_size": (owner_chase or {}).get("field_size"),
        },
        "manufacturer": manufacturer_rows,
        "roty": roty_rows,
        "national": lower("national"),
        "truck": lower("truck"),
        "arca": lower("arca"),
        "ev": lower("ev"),
        "junior": lower("junior"),
        # The International, W, Senior, IROC and player-made series.
        **{key: lower(key) for key in engine.EXTRA_SERIES_KEYS},
    }


def api_race_result_detail_by_year(year: int, race_index: int):
    """Like api_race_result_detail, but for any completed season, not just
    the current one in progress -- race_history resets every offseason, so
    looking up a past year's race needs race_winner_history instead, which
    keeps a full copy of each season's race_history at the moment it
    completed (same build_saved_race_result shape, including the recap
    article). Falls back to the current season's race_history if the
    requested year IS the current year (which isn't in race_winner_history
    yet, since that only gets written once a season fully completes)."""
    if year == engine.current_year:
        return api_race_result_detail(race_index)
    season_results = engine.race_winner_history.get(year)
    if not season_results or race_index < 0 or race_index >= len(season_results):
        return None
    # A finished season's Race Events are kept compressed.
    race = season_results[race_index]
    _attach_saved_race_colors(race, year, race_index)
    return engine.unpack_race_events(race)


def _quoted_recap(year):
    """The season recap stories, with fresh versions of their quotes."""
    recent = engine._recent_news_text()
    return [engine.add_news_quotes(s, "build_season_recap_news_stories", recent) if isinstance(s, dict) else s
            for s in engine.build_season_recap_news_stories(year)]


def api_nascar_news(full=False):
    race_index = engine.current_race
    cache_key = "stories_full" if full else "stories"

    total_races = len(engine.schedule)
    season_complete = race_index >= total_races
    prev_year = engine.current_year - 1

    # Four distinct states, in priority order:
    # 1. Post-season recap: season just finished, silly season hasn't run yet
    #    (race_index >= total_races, no silly_season_history for current year yet)
    # 2. Post-silly-season offseason: year has advanced, race_index back to 0,
    #    silly_season_history exists for the previous year
    # 3. Pre-Daytona: race_index == 0 but no offseason events yet (new season)
    # 4. Normal in-season: everything else
    is_post_season_recap = (
        season_complete
        and not engine.silly_season_history.get(engine.current_year)
    )
    # Also show a recap during the early offseason (after silly season has run,
    # current_year has advanced, race_index is back to 0). Use prev_year data.
    is_offseason_recap = (
        race_index == 0
        and engine.silly_season_history.get(prev_year)
        and not engine.current_offseason_events
    )
    in_offseason = (
        race_index == 0
        and (engine.silly_season_history.get(prev_year) or engine.current_offseason_events)
    )
    offseason_year = prev_year if in_offseason else None

    # All-Star week: the race week before the All-Star Race has run gets
    # its own edition previewing it; once it's run, the next edition leads
    # with its result.
    allstar_pending = (not in_offseason and not season_complete and api_allstar_is_available())
    allstar_done = (
        not in_offseason
        and race_index == engine.ALLSTAR_BEFORE_RACE_INDEX - 1
        and engine.allstar_result_cache is not None
        and engine.allstar_result_cache.get("year") == engine.current_year
    )
    mode = ("recap" if is_post_season_recap else "offseason_recap" if is_offseason_recap else "offseason" if in_offseason
            else "allstar" if allstar_pending else "allstar_done" if allstar_done else "normal")
    cache = engine.nascar_news_cache
    is_new_week = (
        cache.get("year") != engine.current_year
        or cache.get("race_index") != race_index
        or cache.get("mode") != mode
        or not cache.get(cache_key)
    )
    if is_new_week:
        if is_post_season_recap:
            recap_stories = _quoted_recap(engine.current_year) + engine.news_event_stories()
            engine.nascar_news_cache = {
                "year": engine.current_year,
                "race_index": race_index,
                "mode": mode,
                "stories": recap_stories[:3],
                "stories_full": recap_stories,
            }
        elif is_offseason_recap:
            recap_stories = _quoted_recap(prev_year) + engine.contract_news_stories()
            engine.nascar_news_cache = {
                "year": engine.current_year,
                "race_index": race_index,
                "mode": mode,
                "stories": recap_stories[:3],
                "stories_full": recap_stories,
            }
        else:
            stories = engine.generate_weekly_nascar_news(count=6, offseason_year=offseason_year)
            events = sum(1 for s in stories if s.get("event"))
            allstar_quotes = lambda s, builder: engine.add_news_quotes(engine.polish_news_story(s, "ALL-STAR"), builder, engine._recent_news_text())
            if allstar_pending:
                preview = [allstar_quotes(s, "build_allstar_week_stories") for s in engine.build_allstar_week_stories()]
                stories = preview + stories
            if allstar_done:
                recap = [allstar_quotes(s, "build_allstar_recap_stories") for s in engine.build_allstar_recap_stories(engine.allstar_result_cache)]
                stories = (recap + stories)[:max(6, len(recap) + events + 2)]
            # Ensure the top headline is always the most recent race winner (if mid-season)
            if not in_offseason and race_index > 0 and not allstar_done:
                last_race = None
                for saved in reversed(engine.race_history):
                    if saved:
                        last_race = saved
                        break
                if last_race:
                    winner = last_race.get("winner", "")
                    winner_note = last_race.get("winner_note", "")
                    if winner_note:
                        headline_str = winner_note
                    else:
                        race_name_str = last_race.get("race_name") or last_race.get("track", "")
                        winner_num = last_race.get("winner_number", "")
                        num_str = f" (#{winner_num})" if winner_num else ""
                        headline_str = f"{winner}{num_str} wins the {race_name_str}."
                    # Reuse the race's own generated report (already built at
                    # race-completion time) as the Read More article, rather
                    # than a generic keyword-matched subhead.
                    report = last_race.get("article") or None
                    if report and winner:
                        report = report.rstrip() + "\n\n" + engine.race_winner_quote(winner)
                    top = engine.polish_news_story({"headline": headline_str, "article": report}, "RACE RESULTS")
                    stories = [s for s in stories if s.get("event") or winner not in s.get("headline", "")]
                    stories = [top] + stories
            engine.nascar_news_cache = {
                "year": engine.current_year,
                "race_index": race_index,
                "mode": mode,
                "stories": stories[:3],
                "stories_full": stories,
            }

    if is_post_season_recap:
        heading = f"{engine.current_year} Season Recap"
    elif is_offseason_recap:
        heading = f"{prev_year} Season Recap"
    elif race_index < total_races:
        race_name = engine.get_race_display_name(engine.schedule[race_index])
        if in_offseason:
            heading = f"{engine.current_year} Offseason — {prev_year} Season Recap"
        elif mode == "allstar":
            heading = f"{engine.current_year} All-Star Week: {engine.get_allstar_track()['race_name']}"
        else:
            heading = f"{engine.current_year} Race Week {race_index + 1}: {race_name}"
    else:
        heading = f"{engine.current_year} Offseason"

    if is_new_week:
        # Archive this week so it can be revisited later from the NASCAR
        # News "past week" dropdown -- the live cache above only ever holds
        # the current week, so without this, older weeks' news would be
        # gone for good the moment the game moves on.
        history_key = f"{engine.current_year}:{race_index}:{mode}"
        engine.prune_nascar_news_history()
        engine.nascar_news_history[history_key] = {
            "key": history_key,
            "label": heading,
            "year": engine.current_year,
            "race_index": race_index,
            "mode": mode,
            "heading": heading,
            "stories": engine.nascar_news_cache["stories_full"],
        }
        if mode in ("normal", "recap", "allstar"):
            engine.rivalry_hook("capture_news", engine.nascar_news_cache["stories_full"])

    return {
        "heading": heading,
        "stories": engine.nascar_news_cache.get(cache_key, []),
        "has_season_preview": not is_post_season_recap,
        "show_preview_in_news": race_index == 0 and not is_post_season_recap,
    }


def api_nascar_news_history_list():
    """List every week's NASCAR News that's been generated so far, for the
    'past week' dropdown -- newest first. Includes the current week too
    (harmless if selected; the frontend defaults to 'This Week' instead)."""
    entries = [
        {"key": e["key"], "label": e["label"], "year": e["year"], "race_index": e["race_index"]}
        for e in engine.nascar_news_history.values()
        if e.get("year") == engine.current_year
    ]
    # Newest first: sort by year then race_index, both descending.
    entries.sort(key=lambda e: (e["year"], e["race_index"]), reverse=True)
    return {"weeks": entries}


def api_nascar_news_history_entry(key: str):
    """Return one archived week's news by its history key (see
    api_nascar_news_history_list)."""
    entry = engine.nascar_news_history.get(key)
    if not entry or entry.get("year") != engine.current_year:
        raise KeyError(f"No archived NASCAR News found for '{key}'.")
    return {
        "heading": entry["heading"],
        "stories": entry["stories"],
        "has_season_preview": False,
        "show_preview_in_news": False,
    }


def api_season_preview():
    """Return the cached season preview (Chase prediction) for the current year."""
    return engine.get_or_generate_season_preview()


def api_allstar_is_available():
    """The All-Star weekend is available to enter when we're at its week
    (the race it comes before: ALLSTAR_BEFORE_RACE_INDEX - 1), AND we
    haven't completed it yet."""
    if not engine.exhibition_enabled("allstar"):
        return False
    if engine.current_race != engine.ALLSTAR_BEFORE_RACE_INDEX - 1:
        return False
    completed = (
        engine.allstar_result_cache is not None
        and engine.allstar_result_cache.get("year") == engine.current_year
    )
    return not completed


def api_allstar_status(pending_allstar: dict):
    """Current state of the All-Star weekend. Returns all the info the
    frontend needs to render the multi-step flow."""
    available = api_allstar_is_available()
    completed = engine.allstar_result_cache is not None and \
        engine.allstar_result_cache.get("year") == engine.current_year

    open_track = engine.get_open_track()
    allstar_track = engine.get_allstar_track()

    before_index = engine.ALLSTAR_BEFORE_RACE_INDEX - 1
    before_race = engine.schedule[before_index] if 0 <= before_index < len(engine.schedule) else {}
    result = {
        "available": available,
        "completed": completed,
        # The points race the All-Star weekend comes before.
        "before_race_name": before_race.get("race_name"),
        "before_race_number": before_index + 1,
        "year": engine.current_year,
        "open_track": open_track.get("race_name"),
        "allstar_track": allstar_track.get("race_name"),
        "open_laps": open_track.get("laps"),
        "allstar_laps": allstar_track.get("laps"),
        "open_track_type": open_track.get("type"),
        "allstar_track_type": allstar_track.get("type"),
        "open_events": [],
        "allstar_events": [],
        "step": None,
        "open_field": [],
        "allstar_field": [],
        "open_results": None,
        "open_transferees": [],
        "fan_vote_candidates": [],
        "fan_vote_winner": None,
        "allstar_results": None,
    }

    if pending_allstar:
        result["step"] = pending_allstar.get("step", "open_field")
        result["open_field"] = _allstar_entry_rows(pending_allstar.get("open_field", []), "allstar-open")
        result["allstar_field"] = _allstar_entry_rows(pending_allstar.get("allstar_field", []), "allstar")
        result["open_results"] = pending_allstar.get("open_results")
        result["open_events"] = pending_allstar.get("open_events") or []
        result["allstar_events"] = pending_allstar.get("allstar_events") or []
        result["open_transferees"] = pending_allstar.get("open_transferees", [])
        result["fan_vote_candidates"] = pending_allstar.get("fan_vote_candidates", [])
        result["fan_vote_winner"] = pending_allstar.get("fan_vote_winner")
        result["allstar_results"] = pending_allstar.get("allstar_results")
    elif available and not completed:
        result["step"] = "open_field"
        result["open_field"] = _allstar_entry_rows(engine.build_open_entry_list(), "allstar-open")
        result["allstar_field"] = _allstar_entry_rows(engine.build_allstar_entry_list(), "allstar")

    if completed:
        cached = engine.allstar_result_cache
        result["open_results"] = cached.get("open_results")
        result["open_events"] = cached.get("open_events") or []
        result["allstar_events"] = cached.get("allstar_events") or []
        result["open_transferees"] = cached.get("open_transferees", [])
        result["fan_vote_winner"] = cached.get("fan_vote_winner")
        result["allstar_results"] = cached.get("allstar_results")

    return result


def _allstar_entry_rows(field, race_key):
    """All-Star Open / All-Star Race entry list for display: sorted by car
    number, with the scheme each car will run in that race. Works on
    copies, so the saved field (and its order) is untouched."""
    rows = [dict(e) if isinstance(e, dict) else {"driver": e, "number": engine.get_driver_number(e)} for e in field or []]
    for row in rows:
        row.pop("number_colors", None)
        row.pop("number_colors_alt", None)
        row.setdefault("team", engine.get_driver_team_name(row.get("driver")))
    rows.sort(key=lambda r: engine.sort_car_number_value(r.get("number", "?")))
    return _attach_race_result_number_colors(rows, engine.current_year, race_key)


def api_allstar_run_open(pending_allstar: dict):
    session = pending_allstar or {}
    open_field = session.get("open_field") or engine.build_open_entry_list()
    allstar_field = session.get("allstar_field") or engine.build_allstar_entry_list()

    open_track = engine.get_open_track()
    results = engine.run_allstar_special_race(open_field, open_track)
    open_events = engine.build_exhibition_race_events(results, open_track, open_track.get("laps"))
    _attach_race_result_number_colors(results, engine.current_year, "allstar-open")

    # Transferees and fan vote candidates keep the full {driver, number} shape
    transferees = [{"driver": r["driver"], "number": r["number"]} for r in results[:2]]
    fan_vote_candidates = [{"driver": r["driver"], "number": r["number"]} for r in results[2:min(8, len(results))]]

    updated = dict(session)
    updated["year"] = engine.current_year
    updated["step"] = "fan_vote"
    updated["open_field"] = open_field
    updated["allstar_field"] = allstar_field
    updated["open_results"] = results
    updated["open_events"] = open_events
    updated["open_transferees"] = transferees
    updated["fan_vote_candidates"] = fan_vote_candidates
    updated["fan_vote_winner"] = None
    updated["allstar_results"] = None
    return updated


def api_allstar_cast_fan_vote(pending_allstar: dict, chosen_driver: str):
    """chosen_driver is a plain driver name string from the frontend."""
    session = dict(pending_allstar or {})
    candidates = session.get("fan_vote_candidates", [])  # list of {driver, number}
    candidate_names = [c["driver"] if isinstance(c, dict) else c for c in candidates]

    if chosen_driver not in candidate_names:
        chosen_driver = candidate_names[0] if candidate_names else None

    # Find the full {driver, number} entry for the chosen driver
    fan_vote_entry = next(
        (c for c in candidates if (c["driver"] if isinstance(c, dict) else c) == chosen_driver),
        {"driver": chosen_driver, "number": engine.get_driver_number(chosen_driver)} if chosen_driver else None
    )

    transferees = session.get("open_transferees", [])  # list of {driver, number}
    base_field = list(session.get("allstar_field", []))  # list of {driver, number}

    existing_names = [e["driver"] if isinstance(e, dict) else e for e in base_field]
    for entry in transferees + ([fan_vote_entry] if fan_vote_entry else []):
        name = entry["driver"] if isinstance(entry, dict) else entry
        if name and name not in existing_names:
            base_field.append(entry)
            existing_names.append(name)

    session["fan_vote_winner"] = fan_vote_entry
    session["allstar_field"] = base_field
    session["step"] = "allstar_field"
    return session


def api_allstar_run_race(pending_allstar: dict, auto_induct_hof: bool = True):
    """Run the All-Star Race proper. No points awarded, no race_history entry.
    Caches the result so the page can show it even after navigation."""
    ensure_week_news()
    session = dict(pending_allstar or {})
    allstar_field = session.get("allstar_field", [])

    allstar_track = engine.get_allstar_track()
    results = engine.run_allstar_special_race(allstar_field, allstar_track)
    allstar_events = engine.build_exhibition_race_events(results, allstar_track, allstar_track.get("laps"))
    _attach_race_result_number_colors(results, engine.current_year, "allstar")

    session["allstar_results"] = results
    session["allstar_events"] = allstar_events
    session["step"] = "complete"

    engine.allstar_result_cache = {
        "year": engine.current_year,
        "open_results": session.get("open_results"),
        "open_events": session.get("open_events") or [],
        "allstar_events": allstar_events,
        "open_laps": engine.get_open_track().get("laps"),
        "allstar_laps": allstar_track.get("laps"),
        "open_track_type": engine.get_open_track().get("type"),
        "allstar_track_type": allstar_track.get("type"),
        "open_transferees": session.get("open_transferees", []),
        "fan_vote_winner": session.get("fan_vote_winner"),
        "allstar_results": results,
        "allstar_track": allstar_track.get("race_name"),
        "open_track": engine.get_open_track().get("race_name"),
    }
    # Hall of Fame voting closes at the All-Star race: anyone who didn't
    # vote early gets the top 2 candidates inducted automatically.
    engine.induct_hall_of_fame(auto_induct=auto_induct_hof)
    return session


# ---------------------------------------------------------------------------
# Offseason / Silly Season
# ---------------------------------------------------------------------------

def api_offseason_status():
    return {
        "season_complete": engine.current_race >= len(engine.schedule),
        "is_offseason_running": engine.is_offseason_running,
        "current_year": engine.current_year,
        "silly_season_enabled": engine.silly_season_enabled,
        "player_team": engine.player_offseason_preview() if engine.team and engine.current_race >= len(engine.schedule) else None,
    }


def api_run_silly_season():
    """Mirrors the offseason_menu's 'Silly Season' option:
    save_completed_season_history() -> offseason() -> reset state -> advance year.
    Returns the season recap + this year's silly season events for display.
    """
    completed_year = engine.current_year

    engine.save_completed_season_history()
    engine.rivalry_hook("season_end")
    engine.documentary_hook("season_end")
    owner_rows = (api_owner_standings() or {}).get("rows") if engine.team else None
    season_payout = engine.pay_player_season_points_fund(engine.team, completed_year, owner_rows)
    # The player's team: crew chiefs credited, rival offers matched or
    # lost, and expiring contracts end -- before the AI's Silly Season,
    # so drivers who leave are on the market for it.
    engine.take_team_loan()   # (only if it's in debt)
    engine.crew_chief_season_results(completed_year)
    engine.player_people_season_end(completed_year)
    engine.resolve_poach_deals()
    engine.resolve_manufacturer_switch()
    from . import evolution
    evolution.before_offseason()   # (field size, charters, series, if the league lets them change)
    player_seats = engine.snapshot_player_seats()
    engine.offseason()
    engine.restore_player_seats(player_seats)
    engine.player_rival_protected.clear()
    engine.sync_number_colors()
    engine.maybe_refresh_number_colors_offseason(completed_year)

    recap = engine.season_recap_history.get(completed_year)
    events = engine.silly_season_history.get(completed_year, list(engine.current_offseason_events))
    # silly_season_history is populated at end of offseason(); fall back to
    # current_offseason_events if this year's bucket isn't there yet.
    if completed_year not in engine.silly_season_history:
        engine.silly_season_history[completed_year] = list(engine.current_offseason_events)
        events = engine.silly_season_history[completed_year]

    engine.current_race = 0
    engine.reset_race_history()
    engine.reset_chase_state()
    engine.advance_to_next_year()
    evolution.after_offseason()
    engine.chief_hook("season_start")
    engine.player_people_new_season()
    engine.rivalry_hook("season_start")
    engine.record_minor_signings(completed_year)

    return {
        "completed_year": completed_year,
        "new_year": engine.current_year,
        "season_recap": recap,
        "silly_season_events": engine.recap_offseason_events(events),
        "offseason_recap": build_offseason_recap(completed_year, events, recap),
        "known_driver_names": sorted(_get_all_known_driver_names()),
        "known_team_names": sorted(_get_all_known_team_names()),
        "known_manufacturer_names": sorted(_get_all_known_manufacturer_names()),
        "player_season_payout": season_payout,
        "silly_season_enabled": engine.silly_season_enabled,
    }


# ---------------------------------------------------------------------------
# Skip Ahead
# ---------------------------------------------------------------------------
# These reuse the exact same building blocks as the race weekend step
# functions above (create_race_session/run_qualifying/run_race, via
# _run_one_race_quietly) and api_run_silly_season() (create_race_session/
# run_qualifying/run_race, and the save->offseason->reset->advance
# sequence), just looped, so a Skip Ahead run produces identical state to
# clicking through every race and offseason manually -- nothing here is a
# separate/shortcut simulation path.

MAX_SKIP_YEARS = 100  # matches the original CLI's "Skip Way Ahead" cap


def _run_allstar_quietly():
    """Simulate the full All-Star weekend (Open + fan vote + race) without
    any user interaction. Called by _run_one_race_quietly when skip ahead
    reaches the All-Star week and the event hasn't been run yet."""
    if engine.allstar_result_cache and engine.allstar_result_cache.get("year") == engine.current_year:
        return  # Already done this year
    ensure_week_news()
    pending = api_allstar_run_open(None)
    candidates = pending.get("fan_vote_candidates", [])
    # Pick fan vote winner randomly from the candidates
    fan_vote_name = None
    if candidates:
        entry = random.choice(candidates)
        fan_vote_name = entry["driver"] if isinstance(entry, dict) else entry
    pending = api_allstar_cast_fan_vote(pending, fan_vote_name)
    api_allstar_run_race(pending, auto_induct_hof=True)


# The other series' races of the week _run_one_race_quietly() just ran
# (Skip Ahead's winners list).
_QUIET_WEEK = {"lower": []}


def ensure_week_news():
    """Before each race: note where the Rumor Tracker stands, and write this
    week's NASCAR News if nobody has opened it yet, so every
    week has an edition even when it's raced past."""
    try:
        api_nascar_news(full=True)
    except Exception:
        pass
    try:
        api_rumor_tracker()   # so it can tell what's changed since
    except Exception:
        pass


def _run_one_race_quietly():
    """One race weekend, advancing current_race by one. Returns the saved
    race result dict (same shape as api_race_result_detail), or None if the
    season is already complete."""
    if engine.current_race >= len(engine.schedule):
        return None
    race_index = engine.current_race
    if race_index < len(engine.race_history) and engine.race_history[race_index]:
        # The Race Weekend page already ran this week's Cup race (it waits
        # for NEXT WEEKEND): finish the week instead of running it again.
        _QUIET_WEEK["lower"] = api_run_all_lower_series_this_week()
        engine.current_race = race_index + 1
        return engine.race_history[race_index]
    track = engine.schedule[race_index]
    ensure_week_news()
    session = engine.create_race_session(track, engine.team)
    engine.run_qualifying(session)
    engine.run_race(session)
    engine.race_history[race_index] = engine.build_saved_race_result(session, race_index)
    _attach_saved_race_colors(engine.race_history[race_index], engine.current_year, race_index)
    engine.apply_daytona_2027_special_changes()
    trading_cards.award_race_pack(race_index)
    # Skip-ahead bypasses the Race Weekend page entirely, so nothing else
    # ever triggers these -- run them here so a skipped week's National/
    # Truck Series races (and their standings) aren't silently missed.
    # api_run_lower_series_race() (not the raw engine function) specifically
    # because it's idempotent for the current week: if the player already
    # manually ran one of these via the Race Weekend page before triggering
    # skip-ahead, this returns the cached result instead of re-simulating
    # and double-counting that week's standings stats.
    _QUIET_WEEK["lower"] = api_run_all_lower_series_this_week()
    if race_index == engine.REGULAR_SEASON_RACES - 1 and engine.chase_enabled:
        if engine.championship_format == "playoffs":
            engine.apply_playoffs_reset()
        else:
            engine.apply_chase_reset()
    engine.current_race = race_index + 1
    return engine.race_history[race_index]


def _run_one_race_or_allstar_quietly():
    """Like _run_one_race_quietly, but also auto-simulates the All-Star
    weekend if we're at the All-Star week and it hasn't run yet. Used only
    by skip-ahead paths, never by the interactive race weekend flow."""
    if engine.current_race == engine.ALLSTAR_BEFORE_RACE_INDEX - 1 and engine.exhibition_enabled("allstar"):
        _run_allstar_quietly()
        # allstar_result_cache is now set; api_allstar_is_available() returns False.
        # current_race is still ALLSTAR_BEFORE_RACE_INDEX - 1, so _run_one_race_quietly
        # below runs the Charlotte race (index 12) correctly.
    return _run_one_race_quietly()


# "Stop Sim": set by the stop request (which doesn't wait for the game lock
# the running sim holds); every skip-ahead loop checks it before each race
# and each offseason, and stops there.
_skip_ahead_stop_requested = False


def request_skip_ahead_stop():
    global _skip_ahead_stop_requested
    _skip_ahead_stop_requested = True


def _skip_ahead_begin():
    global _skip_ahead_stop_requested
    _skip_ahead_stop_requested = False


def _skip_ahead_stopped():
    return _skip_ahead_stop_requested


def _skip_player_summary(races_simulated):
    """Where the player's cars stand after a Skip Ahead: this season's
    results so far (or last season's, right after an offseason)."""
    if engine.team is None:
        return None
    name = engine.team.get("team_name")
    year, races = engine.current_year, [r for r in engine.race_history or [] if r]
    if not races:
        year, races = year - 1, [r for r in (engine.race_winner_history or {}).get(engine.current_year - 1) or [] if r]
    cars = {}
    for race in races:
        for row in player_race_rows(race):
            car = cars.setdefault(str(row["number"]), {"number": row["number"], "finishes": []})
            car.update(driver=row["driver"], number_colors=row["number_colors"] or car.get("number_colors"))
            car["finishes"].append(row["finish"])
    rows = [{"number": c["number"], "number_colors": c["number_colors"], "driver": c["driver"], "races": len(c["finishes"]),
             "wins": c["finishes"].count(1), "top10": sum(1 for f in c["finishes"] if f <= 10), "best": min(c["finishes"]),
             "average": round(sum(c["finishes"]) / len(c["finishes"]), 1)} for c in cars.values()]
    last = races[-1] if races and races_simulated else None
    return {"team_name": name, "year": year, "cars": rows, "budget": engine.team.get("budget"),
            "last_race": {"race_name": last.get("race_name") or last.get("track"), "rows": player_race_rows(last)} if last else None}


def _build_skip_ahead_summary(races_simulated, season_recaps, starting_year, starting_race_index):
    """Shared result shape for every Skip Ahead variant (race-count, to end
    of season, to chase, or multi-year). season_recaps is a list of
    {year, recap} for each season that was fully completed during this run,
    in chronological order -- the frontend shows these newest-first."""
    standings = api_standings()
    current_leader = standings["rows"][0] if standings["rows"] else None

    recent_winners = []
    for i in range(engine.current_race - 1, max(-1, engine.current_race - 6), -1):
        if i < 0 or i >= len(engine.race_history):
            continue
        saved = engine.race_history[i]
        if saved:
            winner_name = saved.get("winner")
            recent_winners.append({
                "race_number": i + 1,
                "race_name": saved.get("race_name"),
                "winner": engine.format_saved_winner(saved),
                "winner_name": winner_name,
                "winner_number": saved.get("winner_number"),
                "winner_number_colors": saved.get("winner_number_colors"),
            })

    champions = []
    for entry in reversed(season_recaps):
        recap = entry["recap"] or {}
        champions.append({
            "year": entry["year"],
            "champion": recap.get("champion"),
            "champion_number": None,  # filled in below if available
            "champion_number_colors": None,
            "champion_team": recap.get("champion_team"),
            "champion_wins": recap.get("most_wins") if recap.get("most_wins_driver") == recap.get("champion") else None,
        })
        # standings_history has the number; recap doesn't carry it directly
        year_standings = engine.standings_history.get(entry["year"], [])
        if year_standings:
            champions[-1]["champion_number"] = year_standings[0].get("number")
            champions[-1]["champion_wins"] = year_standings[0].get("wins")
            champions[-1]["champion_number_colors"] = (
                year_standings[0].get("number_colors")
                or engine.get_historical_number_colors(year_standings[0].get("number"))
            )

    done = engine.current_race >= len(engine.schedule)
    # The season it ended on counts once its last race is in, even though
    # its offseason hasn't run.
    if done and standings["rows"] and races_simulated and not any(e["year"] == engine.current_year for e in season_recaps):
        top = standings["rows"][0]
        champions.insert(0, {"year": engine.current_year, "champion": top.get("driver"), "champion_number": top.get("number"),
                             "champion_number_colors": top.get("number_colors"), "champion_team": top.get("team"), "champion_wins": top.get("wins")})
    return {
        "player": _skip_player_summary(races_simulated),
        "starting_year": starting_year,
        "starting_race_number": starting_race_index + 1,
        "ending_year": engine.current_year,
        "ending_race_number": engine.current_race,
        "races_simulated": races_simulated,
        "seasons_completed": len(champions),
        "season_complete": engine.current_race >= len(engine.schedule),
        "champions": champions,
        "current_leader": current_leader,
        "recent_winners": recent_winners,
        "stopped": _skip_ahead_stopped(),
    }


# ---------------------------------------------------------------------------
# Skip Ahead, one race (or offseason) at a time
# ---------------------------------------------------------------------------
# Every Skip Ahead runs as a "session": api_skip_ahead_start() sets it up,
# api_skip_ahead_step() runs races/offseasons for a fraction of a second and
# reports progress, until it's done (or stopped) and returns the summary.
# The browser version calls step over and over, so the screen can show
# progress and Stop Sim can get in between steps; the one-call versions
# below just run a session to the end. Same races, same order either way.

_skip_session = None


def _skip_new_session(mode, **target):
    return {
        "mode": mode, **target,
        "starting_year": engine.current_year,
        "starting_race_index": engine.current_race,
        "races_simulated": 0,
        "season_recaps": [],
    }


def auto_staff_player_team():
    """Skip Ahead, once a new season starts: an empty car gets the best
    driver the team can afford, and a car without a crew chief gets one."""
    if engine.team is None or not engine.player_team_exists():
        return
    cap = engine.auto_salary_cap()
    for seat in list(engine.player_active_seats()):
        budget = engine.team.get("budget", 0)
        if not seat.get("driver") and budget > 0:
            market = [d for d in (api_driver_market() or {}).get("drivers") or []
                      if d["type"] == "free_agent" and d["interested"] and d["cup_eligible"] and not d["injured"]
                      and not d["stake_demand"] and d["age"] < 43
                      and d["asking_salary"] <= cap and d["asking_salary"] // 4 <= budget]
            if market:
                best = max(market, key=lambda d: (d["skill"] or 0, -d["asking_salary"], d["name"]))
                years = min(2, best["asking_years"])
                salary = engine._round_money(best["asking_salary"] * engine._years_premium(years, best["asking_years"]))
                result, _err = api_negotiate_driver(best["name"], seat.get("number"), salary, years)
                if (result or {}).get("result") == "accepted":
                    engine.add_team_news(f"Skip Ahead signed {best['name']} for the empty #{seat.get('number')}.")
        if seat.get("driver") and not (engine.team.get("crew_chiefs") or {}).get(engine._car_key(seat)):
            options = []
            for cc in engine.ensure_crew_chief_market():
                salary, _years, _note = engine.crew_chief_asking_terms(cc)
                if salary and salary <= max(200000, cap // 2):
                    options.append((engine.crew_chief_overall(cc), cc["id"]))
            if options:
                api_hire_crew_chief(max(options, key=lambda o: (o[0], str(o[1])))[1], seat.get("number"))


def _skip_run_offseason(session):
    year_completed = engine.current_year
    # Nobody's at the desk during Skip Ahead: keep the player's team
    # together where the money allows.
    engine.auto_keep_player_people()
    engine.auto_handle_sponsors()
    result = api_run_silly_season()
    auto_staff_player_team()
    engine.auto_handle_sponsors(new_season=True)
    session["season_recaps"].append({"year": year_completed, "recap": result["season_recap"]})


def _skip_winner_row(series_key, race_name, driver, number, colors):
    name = engine.get_series_name(series_key)
    race_name = str(race_name or "")
    # "National Series @ Dover" -> "Dover" (the series has its own column).
    if race_name.startswith(f"{name} @ "):
        race_name = race_name[len(name) + 3:]
    return {"series": name, "series_key": series_key, "race_name": race_name,
            "driver": driver, "number": number, "number_colors": colors}


def _skip_run_race(session):
    """One week of Skip Ahead, noting every race's winner for the list
    under STOP SIM (api_skip_ahead_step hands out the new ones)."""
    allstar_before = bool(engine.allstar_result_cache and engine.allstar_result_cache.get("year") == engine.current_year)
    _QUIET_WEEK["lower"] = []
    race = _run_one_race_or_allstar_quietly()
    session["races_simulated"] += 1
    week = []  # top to bottom as the week should read: Cup first
    cache = engine.allstar_result_cache
    if not allstar_before and cache and cache.get("year") == engine.current_year and cache.get("allstar_results"):
        top = cache["allstar_results"][0]
        week.append(_skip_winner_row("cup", "All-Star Race", top.get("driver"), top.get("number"), top.get("number_colors")))
    if race and race.get("winner"):
        week.insert(0, _skip_winner_row("cup", race.get("race_name") or engine.get_race_display_name(race),
                                        race["winner"], race.get("winner_number"), race.get("winner_number_colors")))
    for key, result in _QUIET_WEEK["lower"]:
        top = (result.get("full_results") or result.get("results") or [{}])[0]
        if top.get("driver"):
            week.append(_skip_winner_row(key, result.get("race_name") or result.get("track"),
                                         top.get("driver"), top.get("number"), top.get("number_colors")))
    # The list puts each new winner on top, so the week goes out bottom row
    # first and its Cup race lands above the other series.
    session.setdefault("winners", []).extend(reversed(week))


def _skip_next(session):
    """Run the session's next race or offseason. False when it's finished
    (or Stop Sim was pressed)."""
    if _skip_ahead_stopped():
        return False
    season_over = engine.current_race >= len(engine.schedule)
    mode = session["mode"]
    if mode == "races":
        # A fixed number of races, running offseasons along the way.
        if session["remaining"] <= 0:
            return False
        if season_over:
            _skip_run_offseason(session)
        else:
            _skip_run_race(session)
            session["remaining"] -= 1
        return True
    if mode == "years":
        # N full seasons: each season's remaining races, then its offseason.
        if session["years_left"] <= 0:
            return False
        if season_over:
            _skip_run_offseason(session)
            session["years_left"] -= 1
        else:
            _skip_run_race(session)
        return True
    # mode == "to": a specific year and race.
    target_year, target_index = session["target_year"], session["target_race_index"]
    if engine.current_year > target_year:
        return False
    if engine.current_year == target_year and engine.current_race >= target_index:
        return False
    if session["races_simulated"] > 5000:  # safety: don't sim forever
        return False
    if season_over:
        _skip_run_offseason(session)
    else:
        _skip_run_race(session)
    return True


def _skip_progress(session):
    return {
        "year": engine.current_year,
        "race_number": engine.current_race,
        "season_races": len(engine.schedule),
        "races_simulated": session["races_simulated"],
        "seasons_completed": len(session["season_recaps"]),
    }


def _skip_summary(session):
    return _build_skip_ahead_summary(session["races_simulated"], session["season_recaps"],
                                     session["starting_year"], session["starting_race_index"])


def api_skip_ahead_start(mode, races=None, years=None, year=None, race=None):
    """Set up a Skip Ahead: mode "races" (races=N), "years" (years=N, capped
    at MAX_SKIP_YEARS) or "to" (year, race 1-indexed)."""
    global _skip_session
    if mode == "races":
        session = _skip_new_session("races", remaining=max(0, int(races or 0)))
    elif mode == "years":
        session = _skip_new_session("years", years_left=max(0, min(int(years or 0), MAX_SKIP_YEARS)))
    elif mode == "to":
        session = _skip_new_session("to", target_year=int(year), target_race_index=max(0, int(race or 1) - 1))
    else:
        return None, f"Unknown Skip Ahead mode '{mode}'."
    _skip_ahead_begin()
    _skip_session = session
    return {"started": True, "progress": _skip_progress(session)}, None


def api_skip_ahead_step(seconds=0.35):
    """Run the current Skip Ahead for about `seconds` (always at least one
    race or offseason). Returns {"done", "progress"} and, once it's done,
    the summary."""
    global _skip_session
    session = _skip_session
    if session is None:
        return None, "No Skip Ahead is running."
    deadline = time.monotonic() + max(0.0, seconds)
    finished = False
    while True:
        if not _skip_next(session):
            finished = True
            break
        if time.monotonic() >= deadline:
            break
    result = {"done": finished, "progress": _skip_progress(session),
              # The winners of the races run in this step, in order.
              "winners": session.get("winners") or []}
    session["winners"] = []
    if finished:
        result["summary"] = _skip_summary(session)
        _skip_session = None
    return result, None


def _skip_run_to_end(session):
    global _skip_session
    _skip_ahead_begin()
    _skip_session = None
    while _skip_next(session):
        pass
    return _skip_summary(session)


def api_skip_ahead_races(races_to_sim: int):
    """Simulate forward by a fixed number of races, running full offseasons
    (and starting fresh seasons) along the way if the count crosses a
    season boundary. 'Sim to End of Season' / 'Sim to Chase' are just
    specific race counts that happen to land exactly on a boundary."""
    return _skip_run_to_end(_skip_new_session("races", remaining=max(0, races_to_sim)))


def api_skip_ahead_years(years_to_sim: int):
    """Simulate forward by N full seasons (race weekends + offseason each),
    capped at MAX_SKIP_YEARS for the same reason the original CLI capped
    'Skip Way Ahead' at 100 -- an unbounded year count from a web request
    has no natural stopping point otherwise."""
    years_to_sim = max(0, min(int(years_to_sim), MAX_SKIP_YEARS))
    return _skip_run_to_end(_skip_new_session("years", years_left=years_to_sim))


def api_skip_ahead_to(target_year: int, target_race: int):
    """Simulate forward to a specific year and race number (1-indexed)."""
    return _skip_run_to_end(_skip_new_session("to", target_year=target_year,
                                              target_race_index=max(0, target_race - 1)))


def _cup_pole_teams():
    """[(year, team)] for every completed Cup race's pole winner: the team
    on his row of that race's results."""
    rows = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        pole = race.get("pole")
        if not pole or pole == "N/A":
            continue
        row = next((r for r in race.get("results") or [] if r.get("driver") == pole), None)
        if row and row.get("team"):
            rows.append((item.get("year"), row["team"]))
    return rows


def _team_pole_count(team_names):
    names = set(team_names)
    return sum(1 for _year, team in _cup_pole_teams() if team in names)


def _manufacturer_pole_count(manufacturer):
    current_makes = {t.get("name"): t.get("manufacturer") for t in engine.teams}
    count = 0
    for year, team in _cup_pole_teams():
        make = engine.team_manufacturer_history.get(team, {}).get(year)
        if make is None and year == engine.current_year:
            make = current_makes.get(team)
        if make == manufacturer:
            count += 1
    return count


def api_manufacturer_lookup(manufacturer: str):
    """All-time stats, championships, current/past teams, and current
    drivers for a single manufacturer -- powers the Manufacturer page
    opened by clicking a name on the Manufacturer standings tab.

    All-time stats/championships are attributed by cross-referencing each
    year's standings_history entry against that team's manufacturer THAT
    YEAR (team_manufacturer_history), not the team's current manufacturer
    -- so a championship won while a team ran a different make than it
    does today is correctly credited to the make it actually raced under.
    Like other new dashboards, this only covers simulated seasons (the
    real-world pre-2026 era isn't tracked per-team-per-year anywhere in
    the game, so it can't be attributed to a manufacturer retroactively).
    """
    known_makes = {
        m for team_data in engine.teams for m in [team_data.get("manufacturer")] if m
    }
    for yearly in engine.team_manufacturer_history.values():
        known_makes.update(yearly.values())
    if manufacturer not in known_makes:
        return None

    total_wins = total_starts = total_top5 = total_top10 = 0
    championships = []
    for year, entries in engine.standings_history.items():
        for entry in entries:
            team_name = entry.get("team")
            if not team_name:
                continue
            make_that_year = engine.team_manufacturer_history.get(team_name, {}).get(year)
            if make_that_year != manufacturer:
                continue
            total_wins += entry.get("wins", 0)
            total_starts += entry.get("starts", 0)
            total_top5 += entry.get("top5", 0)
            total_top10 += entry.get("top10", 0)
            if entry.get("position") == 1:
                championships.append({
                    "year": year,
                    "driver": entry.get("driver"),
                    "team": team_name,
                    "number": entry.get("number"),
                    "number_colors": entry.get("number_colors"),
                })
    championships.sort(key=lambda c: -c["year"])

    current_teams = []
    past_team_names = set()
    for team_data in engine.teams:
        team_name = team_data.get("name")
        if not team_name:
            continue
        if team_data.get("manufacturer") == manufacturer and not team_data.get("closed"):
            cars = []
            for seat in team_data.get("seats", []):
                if engine.is_inactive_seat(seat):
                    continue
                cars.append({
                    "number": seat.get("number", "?"),
                    "driver": seat.get("driver", ""),
                    "number_colors": engine.get_number_colors_for_driver(seat.get("driver")) if seat.get("driver") else None,
                    "chartered": engine.is_chartered_seat(seat),
                })
            # A team that's technically not closed but has no active
            # (non-inactive) seats at all is effectively dormant -- e.g. a
            # dormant expansion slot that's never been staffed with a
            # charter yet. Matches the same "if cars:" guard
            # api_manufacturer_teams() already uses; without it, a
            # driverless team would show up with nothing to actually
            # display next to its name.
            if cars:
                current_teams.append({"team": team_name, "cars": cars, "car_rating": team_data.get("car_rating")})
        years_run = engine.team_manufacturer_history.get(team_name, {})
        if manufacturer in years_run.values() and team_data.get("manufacturer") != manufacturer:
            past_team_names.add(team_name)

    # Best-rated team first.
    current_teams.sort(key=lambda t: (-(t["car_rating"] or 0), t["team"]))
    # The make's hierarchy (same ranking as My Team): factory team first.
    try:
        ranks = {name: (i, tier) for i, (name, _, tier) in enumerate(engine.manufacturer_hierarchy(manufacturer, engine.current_year - 1))}
    except Exception:
        ranks = {}
    player_name = (engine.team or {}).get("team_name")
    for t in current_teams:
        rank, tier = ranks.get(t["team"], (None, None))
        t["rank"] = rank + 1 if rank is not None else None
        t["tier_label"] = engine.MFR_TIERS[tier]["label"] if tier else None
        t["is_player"] = t["team"] == player_name
    current_teams.sort(key=lambda t: (t["rank"] is None, t["rank"] or 0, -(t["car_rating"] or 0), t["team"]))
    # The make's car rating: its teams' ratings weighted by how many cars
    # each fields.
    weighted = [(t["car_rating"], len(t["cars"])) for t in current_teams if t["car_rating"] is not None]
    total_cars = sum(n for _r, n in weighted)
    car_rating = round(sum(r * n for r, n in weighted) / total_cars) if total_cars else None
    active = manufacturer in engine.get_active_manufacturers()

    past_teams = []
    for team_name in sorted(past_team_names):
        years_for_make = sorted(
            year for year, make in engine.team_manufacturer_history.get(team_name, {}).items()
            if make == manufacturer
        )
        if not years_for_make:
            continue
        past_teams.append({
            "team": team_name,
            "start_year": years_for_make[0],
            "end_year": years_for_make[-1],
        })
    past_teams.sort(key=lambda t: -t["end_year"])

    current_drivers = []
    for team_data in engine.teams:
        if team_data.get("manufacturer") != manufacturer or team_data.get("closed"):
            continue
        for seat in team_data.get("seats", []):
            if not engine.is_full_time_seat(seat):
                continue
            driver_name = seat.get("driver", "")
            if not driver_name:
                continue
            current_drivers.append({
                "driver": driver_name,
                "team": team_data.get("name"),
                "number": seat.get("number", "?"),
                "number_colors": engine.get_number_colors_for_driver(driver_name),
                "points": engine.standings.get(driver_name, 0),
                "wins": engine.season_stats.get(driver_name, {}).get("wins", 0),
            })
    current_drivers.sort(key=lambda d: -d["points"])

    return {
        "manufacturer": manufacturer,
        "car_rating": car_rating if active else None,
        "is_active": active,
        "joined_year": engine.get_manufacturer_joined_year(manufacturer),
        "left_year": None if active else engine.get_manufacturer_left_year(manufacturer),
        "headquarters": engine.get_manufacturer_headquarters(manufacturer),
        "poles": _manufacturer_pole_count(manufacturer),
        "wins": total_wins,
        "starts": total_starts,
        "top5": total_top5,
        "top10": total_top10,
        "championships": len(championships),
        "championship_log": championships,
        "current_teams": current_teams,
        "past_teams": past_teams,
        "current_drivers": current_drivers,
    }


def api_manufacturer_standings():
    """Current season manufacturer standings (real-life rules: each make's
    top finisher per race scores 40/35/34/... points)."""
    return _season_manufacturer_rows(engine.current_year, None, engine.race_history)


def api_manufacturer_teams():
    """All active manufacturers and which teams/cars they field."""
    from collections import defaultdict
    result = defaultdict(list)
    for team_data in engine.teams:
        if team_data.get("closed"):
            continue
        mfr = team_data.get("manufacturer", "Unknown")
        cars = []
        for seat in team_data.get("seats", []):
            if engine.is_inactive_seat(seat):
                continue
            cars.append({
                "number": seat.get("number", "?"),
                "driver": seat.get("driver", ""),
                "chartered": engine.is_chartered_seat(seat),
                "open_full_time": bool(seat.get("open_full_time")),
                "number_colors": seat.get("number_colors") if seat.get("driver") else None,
            })
        if cars:
            result[mfr].append({"team": team_data.get("name"), "cars": cars})
    return dict(result)


def api_roty_standings():
    """Current Rookie of the Year standings."""
    rows = []
    total_races = len(engine.schedule)
    sorted_standings = sorted(engine.standings.items(), key=lambda x: -x[1])
    position = 0
    for driver, pts in sorted_standings:
        if not engine.is_rookie_driver(driver):
            continue
        stats = engine.season_stats.get(driver, {})
        position += 1
        rows.append({
            "position": position,
            "driver": driver,
            "number": engine.get_driver_number(driver),
            "team": engine.get_driver_team_name(driver),
            "points": pts,
            "starts": stats.get("starts", 0),
            "wins": stats.get("wins", 0),
            "top5": stats.get("top5", 0),
            "top10": stats.get("top10", 0),
        })
    return _attach_current_number_colors(rows)


def api_race_winner_lookup_by_race_name(query: str):
    """Search race winners by race name substring."""
    name_query = query.strip().lower()
    matches = []
    for item in engine.get_completed_race_stream():
        race = item.get("race", {})
        race_name = str(race.get("race_name", race.get("track", "")))
        if name_query in race_name.lower():
            year = item.get("year")
            race_index = (item.get("race_number") or 1) - 1
            _attach_saved_race_colors(race, year, race_index)
            matches.append({
                "year": year,
                "race_number": item.get("race_number"),
                "race_name": race_name,
                "winner": engine.format_saved_winner(race),
                "winner_name": race.get("winner"),
                "winner_number": race.get("winner_number"),
                "winner_number_colors": race.get("winner_number_colors"),
                "pole": race.get("pole", "N/A"),
                "pole_number": race.get("pole_number"),
                "pole_number_colors": race.get("pole_number_colors"),
                "full_result": race,
            })
    return matches


def api_regular_season_champs():
    """List of regular season champions (most points after 26 races) per
    year -- wins shown here are regular-season wins ONLY (the first
    REGULAR_SEASON_RACES races of that year), not the driver's full-season
    total, since a Chase win they racked up after already clinching the
    regular-season title isn't part of what they won the regular season
    with. Counted directly from that year's saved per-race winners
    (race_winner_history) rather than trusting a stored season-wins field,
    since that field is season-total by definition."""
    rows = []
    for year in sorted(engine.standings_history.keys()):
        entries = engine.standings_history[year]
        champ = next(
            (e for e in entries if e.get("regular_season_position") == 1),
            None
        )
        if champ:
            driver_name = champ.get("driver")
            season_races = engine.race_winner_history.get(year, [])
            regular_season_wins = sum(
                1 for race in season_races[:engine.REGULAR_SEASON_RACES]
                if race and race.get("winner") == driver_name
            )
            rows.append({
                "year": year,
                "driver": driver_name,
                "number": champ.get("number"),
                "number_colors": champ.get("number_colors") or engine.get_historical_number_colors(champ.get("number")),
                "team": champ.get("team"),
                "wins": regular_season_wins,
                "points": champ.get("regular_season_points") or champ.get("points", 0),
                "final_position": champ.get("position"),
            })
    return rows


def api_allstar_winners():
    """All-Star Race winners per year, with that year's Open winner and the
    track (name only)."""
    def row_for(year, result):
        top = result["allstar_results"][0]
        open_top = (result.get("open_results") or [None])[0] or {}
        track = (result.get("allstar_track") or "").replace("All-Star Race at ", "").strip()
        return {
            "year": year,
            "driver": top.get("driver", ""),
            "number": top.get("number", ""),
            "number_colors": top.get("number_colors"),
            "open_driver": open_top.get("driver"),
            "open_number": open_top.get("number"),
            "open_number_colors": open_top.get("number_colors"),
            "track": track,
        }

    years = dict(getattr(engine, "allstar_result_cache_history", {}) or {})
    cache = engine.allstar_result_cache
    if cache and cache.get("year") and cache["year"] not in years:
        years[cache["year"]] = cache
    rows = [row_for(year, result) for year, result in sorted(years.items())
            if result and result.get("allstar_results")]
    return rows


def api_history_clash_winners():
    """List of The Clash winners per year (Speedweeks, Daytona 500 week)."""
    rows = []
    for year in sorted(engine.clash_result_cache_history.keys()):
        result = engine.clash_result_cache_history[year]
        results = result.get("results") or []
        if not results:
            continue
        winner = results[0]
        rows.append({
            "year": year,
            "driver": winner.get("driver", ""),
            "number": winner.get("number", ""),
            "number_colors": engine.get_number_colors_for_driver(winner.get("driver", "")),
            "team": winner.get("team", ""),
            "field_size": result.get("field_size"),
        })
    # Fall back to clash_result_cache for the current (not-yet-archived) year
    cache = engine.clash_result_cache
    if cache and cache.get("year") and cache.get("results"):
        year = cache["year"]
        if not rows or rows[-1]["year"] != year:
            winner = cache["results"][0]
            rows.append({
                "year": year,
                "driver": winner.get("driver", ""),
                "number": winner.get("number", ""),
                "number_colors": engine.get_number_colors_for_driver(winner.get("driver", "")),
                "team": winner.get("team", ""),
                "field_size": cache.get("field_size"),
            })
    return rows


def api_history_duel_winners():
    """List of Duel 1 / Duel 2 winners per year (Speedweeks, Daytona 500 week)."""
    def _row(year, duel_result):
        d1 = duel_result.get("duel1_winner") or {}
        d2 = duel_result.get("duel2_winner") or {}
        return {
            "year": year,
            "duel1_driver": d1.get("driver", ""),
            "duel1_number": d1.get("number", ""),
            "duel1_number_colors": engine.get_number_colors_for_driver(d1.get("driver", "")) if d1.get("driver") else None,
            "duel1_team": d1.get("team", ""),
            "duel2_driver": d2.get("driver", ""),
            "duel2_number": d2.get("number", ""),
            "duel2_number_colors": engine.get_number_colors_for_driver(d2.get("driver", "")) if d2.get("driver") else None,
            "duel2_team": d2.get("team", ""),
        }

    rows = []
    for year in sorted(engine.duel_result_cache_history.keys()):
        result = engine.duel_result_cache_history[year]
        if result.get("duel1_winner") or result.get("duel2_winner"):
            rows.append(_row(year, result))
    # Fall back to duel_result_cache for the current (not-yet-archived) year
    cache = engine.duel_result_cache
    if cache and cache.get("year") and (cache.get("duel1_winner") or cache.get("duel2_winner")):
        year = cache["year"]
        if not rows or rows[-1]["year"] != year:
            rows.append(_row(year, cache))
    return rows


def _exhibition_rows(rows):
    out = []
    for r in rows or []:
        row = {
            "position": r.get("position"),
            "number": r.get("number"),
            "driver": r.get("driver", ""),
            "team": r.get("team"),
            "number_colors": r.get("number_colors") or (engine.get_number_colors_for_driver(r.get("driver")) if r.get("driver") else None),
            "number_colors_alt": bool(r.get("number_colors_alt")),
        }
        for key in ("status", "entry_status", "transfer_status", "duel_points"):
            if key in r:
                row[key] = r[key]
        out.append(row)
    return out


def api_exhibition_results(kind: str, year: int):
    """One year's full results for an exhibition race listed on Misc.
    Stats: kind is "allstar" (the All-Star Race plus that year's Open),
    "clash" (The Clash) or "duel" (both Daytona Duels). Returns
    {"year", "title", "sections": [{"title", "rows", "kind", "note"}]},
    or None if that year has no result on record."""
    if kind == "allstar":
        result = (getattr(engine, "allstar_result_cache_history", {}) or {}).get(year)
        cache = engine.allstar_result_cache
        if not result and cache and cache.get("year") == year:
            result = cache
        if not result or not result.get("allstar_results"):
            return None
        sections = [{
            "title": result.get("allstar_track") or "All-Star Race",
            "kind": "allstar",
            "rows": _exhibition_rows(result.get("allstar_results")),
            "race_events": result.get("allstar_events") or [],
            "laps": result.get("allstar_laps"),
            "track_type": result.get("allstar_track_type"),
        }]
        if result.get("open_results"):
            rows = _exhibition_rows(result.get("open_results"))
            sections.append({"title": result.get("open_track") or "The Open", "kind": "open", "rows": rows,
                             "race_events": result.get("open_events") or [], "laps": result.get("open_laps"),
                             "track_type": result.get("open_track_type")})
        return {"year": year, "title": f"{year} All-Star Race", "sections": sections}
    if kind == "clash":
        result = engine.clash_result_cache_history.get(year)
        cache = engine.clash_result_cache
        if not result and cache and cache.get("year") == year:
            result = cache
        if not result or not result.get("results"):
            return None
        return {"year": year, "title": f"{year} Clash", "sections": [
            {"title": "The Clash", "kind": "clash", "rows": _exhibition_rows(result.get("results")),
             "race_events": result.get("race_events") or [], "laps": result.get("laps"),
             "track_type": result.get("track_type") or "superspeedway"},
        ]}
    if kind == "duel":
        result = engine.duel_result_cache_history.get(year)
        cache = engine.duel_result_cache
        if not result and cache and cache.get("year") == year:
            result = cache
        if not result or not (result.get("duel1_winner") or result.get("duel2_winner")):
            return None
        sections = []
        for n, lane in ((1, "inside lane"), (2, "outside lane")):
            rows = result.get(f"duel{n}_results")
            winner = result.get(f"duel{n}_winner")
            if rows:
                sections.append({"title": f"Duel {n} ({lane})", "kind": "duel", "rows": _exhibition_rows(rows),
                                 "race_events": result.get(f"duel{n}_events") or [], "laps": engine.DUEL_LAPS,
                                 "track_type": result.get("track_type") or "superspeedway"})
            elif winner:
                # Seasons run before full Duel results were saved only kept
                # the winner.
                sections.append({
                    "title": f"Duel {n} ({lane})", "kind": "duel",
                    "rows": _exhibition_rows([{**winner, "position": 1}]),
                    "note": "Only the winner was recorded for this year's Duel.",
                })
        return {"year": year, "title": f"{year} Duels", "sections": sections}
    return None


# Hall of Famers inducted for Truck / National Series careers: their plaque
# stats are from that series, not Cup (none of them won in Cup).
LOWER_SERIES_HOF_LEGENDS = {"Ron Hornaday Jr.", "Jack Sprague", "Jack Ingram"}


def _series_title_counts(driver_name):
    """{"national", "truck", "arca"} championships: the league's plus
    real-life ones from before it, each season once."""
    titles = {"national": set(), "truck": set(), "arca": set()}
    for year, recap in engine.season_recap_history.items():
        for key, field in (("national", "oreilly_series_champion"), ("truck", "truck_series_champion"),
                           ("arca", "arca_series_champion")):
            if recap.get(field) == driver_name:
                titles[key].add(int(year))
    for year, data in engine.REAL_LIFE_CHAMPIONS.items():
        if not engine.is_real_life_history_year(year):
            continue
        for key in ("national", "truck"):
            entry = data.get(key)
            if entry and entry[1] == driver_name:
                titles[key].add(int(year))
    titles["arca"].update(engine.real_life_arca_title_years(driver_name))
    return {key: len(years) for key, years in titles.items()}


def api_hall_of_fame():
    """Return all Hall of Fame inductees, grouped by class year, with full
    biographies, their most-used number, and wins/titles in each series."""
    by_year = {}
    series_wins = {key: get_lower_series_career_wins(key) for key in ("national", "truck", "arca")}
    for entry in engine.hall_of_fame_inductees:
        year = entry["year"]
        if year not in by_year:
            by_year[year] = []
        # Championships: real-life Cup titles count too (older plaques only
        # counted the league's). A copy -- the saved plaque isn't changed.
        bio = dict(entry.get("biography") or {})
        bio["titles"] = max(bio.get("titles", 0) or 0, len(engine.cup_title_years(entry["driver"])))
        # Every series' titles, including ones won after induction.
        bio["accomplishments"] = engine.merge_title_lines(entry["driver"], bio.get("accomplishments"))
        name = entry["driver"]
        chief = engine.chief_hook("hof_chief", name)
        number, colors = (chief["number"], chief["number_colors"]) if chief and bio.get("crew_chief") else engine.get_hof_number(name)
        if chief and not bio.get("crew_chief"):   # (a driver who won on the pit box too)
            bio["accomplishments"] = engine.popular_last(list(bio["accomplishments"] or []) + (chief["lines"] if chief["wins"] else []))
        titles = _series_title_counts(name)
        if name in LOWER_SERIES_HOF_LEGENDS:
            # Their plaque's stats are their Truck/National career.
            cup_wins, cup_titles = 0, len(engine.cup_title_years(name))
        else:
            cup_wins, cup_titles = bio.get("wins", 0) or 0, bio["titles"]
        series_stats = {
            "cup_wins": cup_wins, "cup_titles": cup_titles,
            "nns_wins": series_wins["national"].get(name, 0), "nns_titles": titles["national"],
            "nts_wins": series_wins["truck"].get(name, 0), "nts_titles": titles["truck"],
            "arca_wins": series_wins["arca"].get(name, 0), "arca_titles": titles["arca"],
        }
        by_year[year].append(dict(entry, biography=bio, number=number, number_colors=colors, series_stats=series_stats,
                                  chief={k: chief[k] for k in ("id", "name", "former_driver")} if chief and bio.get("crew_chief") else None))

    return [
        {"year": year, "inductees": by_year[year]}
        for year in sorted(by_year.keys())
    ]


def api_hof_pending_vote():
    """Return the pending HOF vote ballot if one is active. If the early
    voting window is open (any time before the All-Star race) and this
    year's ballot hasn't been prepared yet, prepares it now -- so simply
    checking status (from the home screen button or the Hall of Fame
    screen) is enough to make voting available, without needing to wait
    for the All-Star race to actually run."""
    engine.ensure_hof_ballot_ready_if_eligible()
    vote = engine.hof_pending_vote
    if not vote:
        return None
    return {
        "class_year": vote["class_year"],
        "candidates": [
            {"driver": c["driver"], "biography": c["biography"], "score": c["score"]}
            for c in vote.get("candidates", [])
        ],
        "dismissed": engine.hof_vote_dismissed,
    }


def api_hof_vote_available():
    """Lightweight check for whether the home screen should show a "Vote
    for Hall of Fame" button -- true whenever there's something to vote
    on right now, whether that ballot was already prepared (e.g. at
    All-Star week) or becomes available via this same early-window check."""
    engine.ensure_hof_ballot_ready_if_eligible()
    return bool(engine.hof_pending_vote)


def api_hof_cast_vote(voted_drivers: list):
    """Cast the user's HOF votes (up to 2 drivers) and execute induction."""
    vote = engine.hof_pending_vote
    if not vote:
        return {"inducted": [], "error": "No active HOF vote"}
    inducted = engine.execute_hof_induction(vote["class_year"], voted_drivers=voted_drivers)
    return {"inducted": inducted, "class_year": vote["class_year"]}


def api_hof_auto_induct():
    """Auto-induct the top 2 HOF candidates (used when user doesn't vote)."""
    vote = engine.hof_pending_vote
    if not vote:
        return {"inducted": []}
    inducted = engine.execute_hof_induction(vote["class_year"])
    return {"inducted": inducted, "class_year": vote["class_year"]}


def api_hof_dismiss():
    """Dismiss the HOF pop-up for this year (doesn't induct — just hides until next visit)."""
    engine.hof_vote_dismissed = True


# ---------------------------------------------------------------------------
# History menu
# ---------------------------------------------------------------------------

def api_driver_lookup(driver_name: str):
    """Looks up a driver by exact name. Must find active, retired, AND
    historical (driver_yearly_stats-only) drivers -- a driver who retired
    or left the league should never disappear from lookup, only from the
    active-roster views (Teams/Drivers/Free Agents). This previously only
    matched engine.get_driver_data() (active drivers), which silently
    broke lookup for anyone retired -- fixed by checking the same three
    sources api_search_drivers_for_lookup() already searches."""
    is_known_driver = (
        engine.get_driver_data(driver_name) is not None
        or any(r.get("name") == driver_name for r in engine.retired_drivers_history)
        or driver_name in engine.driver_yearly_stats
        or driver_name in engine.career_stats
        or any(p.get("name") == driver_name for p in engine.prospects)
        or any(d.get("name") == driver_name for d in engine.iroc_outsiders())
    )
    if not is_known_driver:
        return None

    bio = engine.get_driver_bio_info(driver_name)
    if isinstance(bio, dict):
        bio["signature_celebration"] = engine.signature_celebrations.get(driver_name, "")
    total = engine.career_stats.get(driver_name)
    if not total:
        for retired in engine.retired_drivers_history:
            if retired["name"] == driver_name:
                total = retired.get("stats", {})
                break

    yearly = engine.driver_yearly_stats.get(driver_name, {})
    yearly_rows = []
    for year in sorted(yearly.keys()):
        stats = dict(yearly[year])
        stats["year"] = year
        if not stats.get("number_colors"):
            stats["number_colors"] = engine.get_historical_number_colors(stats.get("number"))
        yearly_rows.append(stats)

    # The current, still-in-progress season never has a driver_yearly_stats
    # entry -- that only gets written once a season fully completes (see
    # save_completed_season_history()) -- so without this, a driver's
    # year-by-year table would just skip straight from last year to
    # whatever year comes after this one, silently omitting the season
    # actually being played. Built live from season_stats/standings instead,
    # only once the driver has actually started a race this year (no
    # phantom "0 starts" row before the season begins).
    current_season_stats = engine.season_stats.get(driver_name, {})
    if engine.current_year not in yearly and current_season_stats.get("starts", 0) > 0:
        live_standings = engine.get_current_sorted_standings(eligible_only=False, require_start=True)
        standings_position = next(
            (i + 1 for i, e in enumerate(live_standings) if e.get("driver") == driver_name), None
        )
        season_team, season_number, season_colors = engine.get_driver_season_team_and_number(driver_name)
        yearly_rows.append({
            "year": engine.current_year,
            "team": season_team,
            "number": season_number,
            "number_colors": season_colors,
            "points": engine.standings.get(driver_name, 0),
            "wins": current_season_stats.get("wins", 0),
            "top5": current_season_stats.get("top5", 0),
            "top10": current_season_stats.get("top10", 0),
            "starts": current_season_stats.get("starts", 0),
            "laps_led": current_season_stats.get("laps_led", 0),
            "dnqs": current_season_stats.get("dnqs", 0),
            "finish_total": current_season_stats.get("finish_total", 0),
            "stage_wins": current_season_stats.get("stage_wins", 0),
            "avg_finish": engine.get_avg_finish_from_stats(current_season_stats),
            "rookie": engine.is_rookie_driver(driver_name, engine.current_year),
            "standings_position": standings_position,
            "made_chase": driver_name in engine.chase_field,
            "regular_season_position": None,
            "regular_season_points": None,
            "in_progress": True,
        })

    career_wins = engine.get_driver_career_race_wins(driver_name)
    # get_driver_career_race_wins() only reads race_winner_history, which is
    # populated once a season completes (save_completed_season_history()).
    # Mid-season, the current year's wins live in race_history instead --
    # without this, a driver's win list would silently omit any race they
    # won so far in the season currently in progress. Guarded by checking
    # current_year isn't already in race_winner_history, so this can't
    # double-count if ever called in a state where both happen to be
    # populated for the same year.
    if engine.current_year not in engine.race_winner_history:
        current_year_wins = [
            {
                "year": engine.current_year,
                "race_number": saved.get("race_number", i + 1),
                "track": saved.get("track", "Unknown"),
                "race_name": saved.get("race_name"),
            }
            for i, saved in enumerate(engine.race_history)
            if saved and saved.get("winner") == driver_name
        ]
        career_wins = career_wins + current_year_wins
    accomplishments = engine.get_driver_accomplishments(driver_name)

    # Scouting report: a 1-2 sentence plain-English summary of the driver's
    # strengths based on their actual ratings.
    driver_data = (
        engine.get_driver_data(driver_name)
        or next((p for p in engine.prospects if p.get("name") == driver_name), None)
        or next((r for r in engine.retired_drivers_history if r.get("name") == driver_name and "skill" in r), None)
    )
    scouting_report = None
    ratings = None
    if driver_data:
        skill = driver_data.get("skill", 70)
        consistency = driver_data.get("consistency", 70)
        aggression = driver_data.get("aggression", 70)
        inter = driver_data.get("intermediate", 75)
        short = driver_data.get("short_track", 75)
        ss = driver_data.get("superspeedway", 75)
        road = driver_data.get("road_course", 75)
        ratings = {
            "skill": skill,
            "consistency": consistency,
            "aggression": aggression,
            "intermediate": inter,
            "short_track": short,
            "superspeedway": ss,
            "road_course": road,
        }
        # Identify standout track type
        track_scores = {
            "intermediate": inter,
            "short track": short,
            "superspeedway": ss,
            "road course": road,
        }
        best_track = max(track_scores, key=track_scores.get)
        worst_track = min(track_scores, key=track_scores.get)

        # Build report — thresholds designed against the actual skill distribution
        # (top 4 drivers run 95-97, next tier 90-94 is competitive but not generational,
        # 82-89 are regular front-runners, 74-81 are solid mid-packers, <74 are back-markers).
        poss = engine.get_pronoun(driver_name, "possessive")
        subj = engine.get_pronoun(driver_name, "subject")
        obj = engine.get_pronoun(driver_name, "object")
        if skill >= 95:
            base = random.choice([
                "A generational talent, one of the best in the sport today.",
                "Among the very best drivers in the field, can be a legitimate threat every week.",
                "A championship-caliber force who can dominate races.",
            ])
        elif skill >= 90:
            base = random.choice([
                "A bona fide contender who can win on any type of track.",
                "One of the better drivers in the field, consistently running near the front.",
                "A front-runner capable of winning races and competing for the championship in the right equipment.",
                "A high-level performer who makes life difficult for the field every weekend.",
            ])
        elif skill >= 85:
            base = random.choice([
                "A talented driver who can contend for top-10 finishes.",
                "A consistent front-half driver with the ability to steal a win on the right day.",
                f"A quality competitor who can put {obj}self in position to win under the right circumstances.",
            ])
        elif skill >= 78:
            base = random.choice([
                "A reliable mid-pack driver capable of capitalizing on attrition.",
                "A solid Cup-level performer who can run top-20 consistently with the right team.",
                f"A capable driver who earns {poss} keep. Rarely spectacular, rarely embarrassing.",
            ])
        elif skill >= 70:
            base = random.choice([
                "A journeyman driver who fills out the field and occasionally surprises.",
                "A serviceable Cup driver who tends to run in the mid-to-back portion of the field.",
                "A grinder — fights hard for every position but rarely threatens for top-10s.",
            ])
        else:
            base = random.choice([
                "Isn't the fastest, but can bring the car home in one piece.",
                "Learning on the job — the raw speed isn't quite there yet.",
                f"Unproven at this level, but teams see enough upside to keep {obj} in a car.",
            ])

        if consistency >= 87:
            c_note = " Rarely makes mistakes — one of the cleanest drivers in the field."
        elif consistency <= 75:
            c_note = f" Prone to errors under pressure, which can cost {obj} positions."
        else:
            c_note = ""

        track_gap = track_scores[best_track] - track_scores[worst_track]
        if track_gap >= 10:
            t_note = f" Notably stronger on {best_track}s; struggles more on {worst_track}s."
        elif track_scores[best_track] >= 85:
            t_note = f" Particularly dangerous on {best_track}s."
        else:
            t_note = ""

        scouting_report = base + c_note + t_note

    other_series_rows = engine.get_driver_other_series_yearly_stats(driver_name)
    number_colors = engine.get_number_colors_for_driver(driver_name) if bio.get("number") not in (None, "??") else None
    if isinstance(bio, dict):
        bio["home"] = engine.get_driver_home(driver_name)
        owned = engine.get_driver_owned_active_team(driver_name)
        if owned:
            bio["owner_team"] = owned.get("name")
        src = engine.get_lower_series_source(driver_name) or {}
        college = src.get("college") if src.get("series_only") == "college" and not src.get("college_done") else None
        former = None if college else (src.get("former_college") or next(
            (rec.get("college_of", {}).get(driver_name) for _y, rec in sorted(
                (engine.college_def().get("history") or {}).items(), reverse=True)
             if rec.get("college_of", {}).get(driver_name)), None))
        for key, value in (("college", college), ("former_college", former)):
            c = engine.college_by_name(value) if value else None
            if c:
                bio[key] = c["name"]
                bio[f"{key}_colors"] = engine.college_colors(c)
        if college:
            bio["manufacturer"] = None   # none until he leaves the series
        if bio.get("is_retired"):
            bio["retired_year"] = engine.get_driver_retirement_year(driver_name)
            hof_class = engine.get_driver_hof_class(driver_name)
            bio["hall_of_fame"] = f"Class of {hof_class}" if hof_class else "No"
    return {
        "name": driver_name,
        "bio": {**bio, "crew_chief": engine.chief_hook("for_driver", driver_name), "series_key": engine.driver_series_key(driver_name),
                "is_player": bool((engine.get_lower_series_source(driver_name) or {}).get("is_player"))} if isinstance(bio, dict) else bio,
        "card": _driver_card_series_info(driver_name, bio, number_colors),
        "number_colors": number_colors,
        "career_totals": total or {},
        "yearly_stats": yearly_rows,
        "other_series_yearly_stats": other_series_rows,
        "other_series_career_totals": engine.get_driver_lower_series_career_totals(driver_name, other_series_rows),
        "career_wins": career_wins,
        "other_wins": engine.get_driver_exhibition_wins(driver_name),
        "national_series_wins": engine.get_driver_lower_series_wins(driver_name, "national"),
        "truck_series_wins": engine.get_driver_lower_series_wins(driver_name, "truck"),
        "arca_series_wins": engine.get_driver_lower_series_wins(driver_name, "arca"),
        "ev_series_wins": engine.get_driver_lower_series_wins(driver_name, "ev"),
        "junior_series_wins": engine.get_driver_lower_series_wins(driver_name, "junior"),
        **{f"{key}_series_wins": engine.get_driver_lower_series_wins(driver_name, key) for key in engine.EXTRA_SERIES_KEYS},
        "history_events": driver_history_events(driver_name),
        "exhibition_results": engine.get_driver_exhibition_results(driver_name),
        "crew_chief_id": engine.chief_hook("of_driver", driver_name),
        "crew_chiefs": (engine.chief_hook("of_cup_driver", driver_name) or []) if (total or {}).get("starts") else None,
        "league_start_year": engine.league_start_year,
        "accomplishments": accomplishments,
        "personality": engine.personality_view(driver_name),
        "personality_values": engine.personality_values(driver_name) if engine.get_driver_or_prospect_record(driver_name)[0] else None,
        "scouting_report": scouting_report,
        "ratings": ratings,
        "stages_enabled": engine.stages_enabled,
    }


def _lower_series_card_status(driver_name, series_key):
    """'Full-Time' or 'Part-Time' in a lower series this season."""
    if engine.is_first_season_part_timer(driver_name):
        return "Part-Time"
    if series_key in engine.PART_TIME_SERIES and driver_name in engine.get_part_time_assignment_map(series_key):
        return "Part-Time"
    if series_key == "arca":
        source = engine.get_lower_series_source(driver_name) or {}
        if source.get("age", 99) < 18:
            return "Part-Time"
    if series_key in (engine.extra_series_defs or {}):
        try:
            if driver_name not in engine.get_extra_series_regulars(series_key):
                return "Part-Time"
        except Exception:
            pass
    return "Full-Time"


# Youngest age that races any series (ARCA's minimum, at short tracks and road courses).
LOWER_SERIES_CARD_MIN_AGE = 15


def _driver_card_series_info(driver_name, bio, cup_colors):
    """The driver card's Series / Car lines: the series they race full-time
    (Cup, or their National/Truck/ARCA series) and the car they run there,
    plus their part-time Cup car if they also have one."""
    empty = {"series": None, "car_number": None, "car_colors": None, "car_status": None,
             "cup_number": None, "cup_colors": None, "cup_status": None}
    if not isinstance(bio, dict):
        return empty
    outsider = next((d for d in engine.iroc_outsiders() if d.get("name") == driver_name), None)
    if outsider:
        # A star from another kind of racing, invited to IROC.
        field = list(engine.get_iroc_field())
        number, colors = engine.iroc_field_numbers(field).get(driver_name, (None, None)) if driver_name in field else (None, None)
        return {**empty, "series": f"{outsider.get('discipline', 'Racing')} · IROC invitee",
                "car_number": number, "car_colors": colors}
    if bio.get("is_retired"):
        # The number they used most in their career (or, for one who's a crew
        # chief now, his car's).
        number, colors = engine.chief_hook("car_of", driver_name) or engine.get_driver_career_number(driver_name)
        return {**empty, "car_number": number, "car_colors": colors}
    info = dict(empty)
    team_data, seat = engine.find_team_and_seat(driver_name)
    cup_seat = seat if (team_data and seat and not engine.is_inactive_seat(seat) and not team_data.get("closed")) else None
    cup_status_label = "Part-Time"
    if cup_seat is None:
        # An injury substitute drives the injured regular's car for now.
        _sub_team, sub_seat, injured = engine.get_active_injury_sub_assignment(driver_name)
        if sub_seat:
            cup_seat = sub_seat
            cup_colors = sub_seat.get("number_colors") or cup_colors
            cup_status_label = f"Sub for {injured}"
    cup_full_time = bool(cup_seat and cup_status_label == "Part-Time" and engine.is_full_time_seat(cup_seat))
    if cup_full_time:
        info.update(series="NASCAR Cup Series", car_number=cup_seat.get("number"), car_colors=cup_colors,
                    car_status="Chartered" if engine.is_chartered_seat(cup_seat) else "Open")
        return info
    info = _card_lower_series(driver_name, info, cup_seat, cup_colors, cup_status_label)
    if not info.get("car_number") and (engine.get_lower_series_source(driver_name) or {}).get("former_college"):
        # Out of college without a ride yet: the number he last raced.
        number, colors = engine.get_driver_career_number(driver_name)
        info.update(car_number=number, car_colors=colors)
    return info


def _card_lower_series(driver_name, info, cup_seat, cup_colors, cup_status_label):
    label = engine.get_driver_lower_series(driver_name)
    series_key = engine.LOWER_SERIES_KEY_BY_LABEL.get(label) if label else None
    source = engine.get_lower_series_source(driver_name) or {}
    if series_key and source.get("age", 99) < LOWER_SERIES_CARD_MIN_AGE:
        # Too young to race any series yet.
        series_key = None
    if series_key:
        number_series, number, colors = engine.get_driver_current_lower_series_number(driver_name)
        if number_series and number_series != series_key:
            # A young part-timer rated for one series who races another
            # (e.g. ARCA while rated for Trucks) shows the one they race.
            series_key = number_series
            label = engine.LOWER_SERIES_LABELS[series_key]
        info.update(series=f"NASCAR {label}", car_number=number, car_colors=colors,
                    car_status=_lower_series_card_status(driver_name, series_key))
        if cup_seat:
            info.update(cup_number=cup_seat.get("number"), cup_colors=cup_colors, cup_status=cup_status_label)
        return info
    if cup_seat:
        info.update(series="NASCAR Cup Series", car_number=cup_seat.get("number"), car_colors=cup_colors,
                    car_status=cup_status_label)
    return info


def _get_all_known_driver_names():
    """Every driver name that could plausibly appear anywhere in the UI:
    active drivers, prospects (who show up in offseason promotion/loan
    text before they're full Cup drivers), retired drivers, and anyone
    with historical year-by-year stats. Shared by search and by the
    offseason-events driver-name highlighting (silly_season_events'
    known_driver_names field)."""
    all_driver_names = set()
    for driver in engine.drivers:
        all_driver_names.add(driver["name"])
    for prospect in engine.prospects:
        all_driver_names.add(prospect["name"])
    for retired in engine.retired_drivers_history:
        all_driver_names.add(retired["name"])
    for name in engine.driver_yearly_stats:
        all_driver_names.add(name)
    for name in engine.career_stats:
        all_driver_names.add(name)
    return all_driver_names


def _get_all_known_team_names():
    """Every team name that could plausibly appear in offseason move text:
    every currently active/closed team on record, plus any name that's
    ever appeared in a season's final standings history (covers teams
    that have since merged away or closed, e.g. an old "X and Y merge to
    form Z" note still naming X and Y). Shared with driver-name
    highlighting so offseason event text can link both at once."""
    all_team_names = set()
    for team in engine.teams:
        if team.get("name"):
            all_team_names.add(team["name"])
    for year_entries in engine.standings_history.values():
        for entry in year_entries:
            if entry.get("team"):
                all_team_names.add(entry["team"])
    return all_team_names


def _get_all_known_manufacturer_names():
    """Every manufacturer name that could plausibly appear in offseason
    move text ("X joins NASCAR...", "Y switches manufacturers from A to
    B...") -- every currently active manufacturer, plus any make that's
    ever appeared in a team's manufacturer history (covers ones that have
    since left NASCAR). Shared with driver/team-name highlighting so
    offseason event text can link all three at once."""
    all_makes = set()
    for team in engine.teams:
        if team.get("manufacturer"):
            all_makes.add(team["manufacturer"])
    for yearly in engine.team_manufacturer_history.values():
        all_makes.update(yearly.values())
    all_makes.update(engine.new_manufacturers_joined)
    all_makes.update(engine.manufacturers_left_nascar)
    return all_makes


def api_search_drivers_for_lookup(query: str):
    """Search across active drivers, retired drivers, and historical stats --
    matches the search scope driver_lookup() used in the original CLI."""
    search = query.strip().lower()
    all_driver_names = _get_all_known_driver_names()
    return sorted(name for name in all_driver_names if search in name.lower())


def api_driver_lookup_index():
    """Driver Lookup's index: every name the lookup can find, with a status
    and the letter it's filed under (last name, skipping Jr./Sr.)."""
    active = {d.get("name") for d in engine.drivers}
    prospects = {p.get("name") for p in engine.prospects if engine.is_true_prospect(p)}
    series_drivers = {p.get("name") for p in engine.prospects if not engine.is_true_prospect(p)}
    active |= series_drivers  # racing in their own series
    rows = []
    for name in _get_all_known_driver_names():
        if not name:
            continue
        parts = name.split(" ")
        if len(parts) > 2 and parts[-1].isdigit():   # old saves' "Name 2"
            parts = parts[:-1]
        last = engine.get_family_last_name(" ".join(parts)) or name
        status = "Active" if name in active else ("Prospect" if name in prospects else "Retired")
        rows.append({"name": name, "last": last, "letter": (last[:1] or "#").upper(), "status": status})
    rows.sort(key=lambda r: (r["last"].lower(), r["name"].lower()))
    return rows


def api_team_lookup_index():
    """Team Lookup's index: current teams plus closed/historical teams
    (a renamed team's old names lead to it, so they aren't listed)."""
    rows = {}
    former = set()
    for team_data in engine.teams:
        name = team_data.get("name")
        if not name:
            continue
        former.update(team_data.get("former_names") or [])
        rows[name] = "Closed" if team_data.get("closed") else "Active"
    for name in (engine.team_history or {}).keys():
        if name and name not in rows and name not in former:
            rows[name] = "Closed"
    out = [{"name": n, "status": st, "letter": n[:1].upper() if n[:1].isalpha() else "#"} for n, st in rows.items()]
    out.sort(key=lambda r: r["name"].lower())
    return out


def api_standings_lookup(year: int):
    rows = engine.standings_history.get(year)
    if not rows:
        return rows
    rows = [dict(row) for row in rows]
    for row in rows:
        if not row.get("number_colors"):
            row["number_colors"] = engine.get_historical_number_colors(row.get("number"))
    return rows


def _history_number_fields(prefix, number, colors):
    """The "<prefix>_number"/"<prefix>_number_colors" pair for a Series
    History row, falling back to the deterministic historical color scheme
    for that number if the season's own saved colors are missing (same
    fallback the Cup champion's badge uses)."""
    if number in (None, "", "?", "??"):
        return {f"{prefix}_number": None, f"{prefix}_number_colors": None}
    return {
        f"{prefix}_number": number,
        f"{prefix}_number_colors": colors or engine.get_historical_number_colors(number),
    }


def _lower_series_season_number(series_key, year, driver_name):
    """(number, colors) a National/Truck Series driver ran that season,
    from that year's own saved standings row -- so it's the number they
    actually raced under then, not whatever they run now. (None, None) for
    a season with no row (e.g. a save from before these series had real
    standings)."""
    if not driver_name or driver_name == "N/A":
        return None, None
    standings = engine.lower_series_standings_dict(series_key)
    row = (standings.get(year) or {}).get(driver_name)
    if not row:
        return None, None
    return row.get("number"), row.get("number_colors")


def _cup_season_number(standings_list, driver_name):
    """(number, colors) a driver ran in that season's saved Cup standings
    (used for the Rookie of the Year). (None, None) if they aren't in it."""
    if not driver_name:
        return None, None
    entry = next((e for e in standings_list if e.get("driver") == driver_name), None)
    if not entry:
        return None, None
    return entry.get("number"), entry.get("number_colors")


def _lower_series_season_wins(series_key, year, driver_name):
    """Wins a National/Truck Series driver had that season, or None."""
    if not driver_name or driver_name == "N/A":
        return None
    standings = engine.lower_series_standings_dict(series_key)
    season = standings.get(year) or standings.get(str(year)) or {}
    row = season.get(driver_name)
    return row.get("wins", 0) if row else None


def _owner_champion_fields(year, entries):
    """That season's owner champion (car number, team, wins, drivers)."""
    empty = {"owner_champion_number": None, "owner_champion_number_colors": None,
             "owner_champion_team": None, "owner_champion_wins": None, "owner_champion_drivers": []}
    races = engine.race_winner_history.get(year) or []
    if not entries or not any(races):
        return empty
    # A finished season's owner champion never changes, so it's worked out
    # once (rebuilding every season's owner standings on each NASCAR History
    # visit got slow in long leagues) and kept with that season's recap --
    # where driver renames reach it too. Idempotent.
    recap = engine.season_recap_history.get(year)
    stored = recap.get("owner_champion_fields") if isinstance(recap, dict) else None
    if isinstance(stored, dict):
        return {**empty, **stored}
    rows, _, _ = _past_season_owner_rows(year, entries, races)
    if not rows:
        return empty
    top = rows[0]
    fields = {
        "owner_champion_number": top.get("number"),
        "owner_champion_number_colors": top.get("number_colors"),
        "owner_champion_team": top.get("team"),
        "owner_champion_wins": top.get("wins", 0),
        "owner_champion_drivers": [d["driver"] for d in top.get("drivers", [])],
    }
    if isinstance(recap, dict) and year < engine.current_year:
        recap["owner_champion_fields"] = fields
    return fields


def _owner_car_colors(year, owner):
    """Icon for a real-life owner champion whose car wasn't the Cup
    champion's: the icon of any champion that year driving that number
    (an owner named after its driver, e.g. Herb Thomas, matches by name);
    else the plain fallback."""
    number, name = str(owner[0]), owner[1]
    for (y, driver), item in engine.REAL_LIFE_CHAMPION_ICONS.items():
        if driver == name and str(item[0]) == number:
            return engine.real_life_champion_number_colors(year, driver, number)
    for (y, driver), item in engine.REAL_LIFE_CHAMPION_ICONS.items():
        if y == year and str(item[0]) == number:
            return engine.real_life_champion_number_colors(year, driver, number)
    return dict(engine.REAL_LIFE_CHAMPION_NUMBER_COLORS)


def _real_life_champion_rows():
    """NASCAR History rows for the real-life seasons before the league's
    first simulated one (1949 through 2025, or 2026 for leagues that open
    with the 2027 rosters). Badges use the champions' number icons
    (engine.real_life_champion_number_colors); names link only to
    drivers/teams the game knows."""
    first_sim_year = getattr(engine, "opening_roster_year", None) or 2026
    known_drivers = set(_get_all_known_driver_names())
    known_teams = {t.get("name") for t in engine.teams} | set((engine.team_history or {}).keys())
    icon = engine.real_life_champion_number_colors
    rows = []
    for year, data in engine.REAL_LIFE_CHAMPIONS.items():
        if year >= first_sim_year or year in engine.standings_history:
            continue
        cup, owner, national, truck = data["cup"], data["owner"], data["national"], data["truck"]
        row = {
            "year": year,
            "real_life": True,
            "champion": cup[1],
            "champion_number": cup[0],
            "champion_number_colors": icon(year, cup[1], cup[0]),
            "champion_team": None,
            "champion_wins": cup[2],
            "champion_linkable": cup[1] in known_drivers,
            "owner_champion_team": owner[1],
            "owner_champion_number": owner[0],
            # The owner champion's car: the Cup champion's icon when it's
            # the same car, else that car's own icon if there is one
            # (1954's #92 is Herb Thomas's).
            "owner_champion_number_colors": icon(year, cup[1], cup[0]) if owner[0] == cup[0] else _owner_car_colors(year, owner),
            "owner_champion_wins": owner[2],
            "owner_champion_drivers": [],
            "owner_champion_linkable": owner[1] in known_teams,
            "rookie_of_year": None,
        }
        # Real-life ARCA champions (1974 had co-champions: both listed).
        arca = [c for c in (engine.REAL_LIFE_ARCA_CHAMPIONS.get(year) or []) if c[1]]
        row["arca_series_champions"] = [
            {"name": c[1], "number": c[0], "number_colors": icon(year, c[1], c[0], "arca") if c[0] is not None else None,
             "wins": c[2], "linkable": c[1] in known_drivers}
            for c in arca
        ]
        first = arca[0] if arca else None
        row["arca_series_champion"] = first[1] if first else None
        row["arca_series_champion_number"] = first[0] if first else None
        row["arca_series_champion_number_colors"] = icon(year, first[1], first[0], "arca") if first and first[0] is not None else None
        row["arca_series_champion_wins"] = first[2] if first else None
        row["arca_series_champion_linkable"] = bool(first) and first[1] in known_drivers
        for key, entry in (("oreilly_series_champion", national), ("truck_series_champion", truck)):
            row[key] = entry[1] if entry else None
            row[f"{key}_number"] = entry[0] if entry else None
            row[f"{key}_number_colors"] = icon(year, entry[1], entry[0]) if entry else None
            row[f"{key}_wins"] = entry[2] if entry else None
            row[f"{key}_linkable"] = bool(entry) and entry[1] in known_drivers
        rows.append(row)
    return rows


def _extra_series_history_fields_champions(year, recap):
    """[(series key, champion)] of the International/Commissioner-made
    series for a season, in the game's series order."""
    out = []
    saved = (recap or {}).get("lower_series_champions") or {}
    for key in engine.EXTRA_SERIES_KEYS:
        champion = saved.get(key)
        if champion is None and any((engine.lower_series_standings_dict(key).get(year) or {}).values()) \
                and engine.is_lower_series_season_complete(year):
            champion = engine.get_lower_series_champion(key, year=year)
        if champion not in (None, "N/A", "No Champion"):
            out.append((key, champion))
    return out


def _extra_series_history_fields(year, recap):
    """International/Commissioner-made series' champions for a season."""
    out = {}
    saved = (recap or {}).get("lower_series_champions") or {}
    for key in engine.EXTRA_SERIES_KEYS:
        champion = saved.get(key)
        if champion is None and any((engine.lower_series_standings_dict(key).get(year) or {}).values()) \
                and engine.is_lower_series_season_complete(year):
            champion = engine.get_lower_series_champion(key, year=year)
        if champion in (None, "N/A"):
            continue
        field = f"{key}_series_champion"
        out[field] = champion
        out[f"{field}_wins"] = _lower_series_season_wins(key, year, champion)
        out.update(_history_number_fields(field, *_lower_series_season_number(key, year, champion)))
    return out


def api_series_history():
    rows = []
    for year in sorted(engine.standings_history.keys()):
        standings_list = engine.standings_history.get(year, [])
        recap = engine.season_recap_history.get(year, {})
        champion_entry = standings_list[0] if standings_list else None
        champion_colors = None
        if champion_entry:
            champion_colors = champion_entry.get("number_colors") or engine.get_historical_number_colors(champion_entry.get("number"))
        rows.append({
            "year": year,
            "champion": champion_entry.get("driver") if champion_entry else None,
            "champion_number": champion_entry.get("number") if champion_entry else None,
            "champion_number_colors": champion_colors,
            "champion_team": champion_entry.get("team") if champion_entry else None,
            "champion_wins": champion_entry.get("wins") if champion_entry else None,
            **_owner_champion_fields(year, standings_list),
            "oreilly_series_champion_wins": _lower_series_season_wins("national", year, recap.get("oreilly_series_champion")),
            "truck_series_champion_wins": _lower_series_season_wins("truck", year, recap.get("truck_series_champion")),
            "oreilly_series_champion": recap.get("oreilly_series_champion", "N/A"),
            **_history_number_fields("oreilly_series_champion", *_lower_series_season_number(
                "national", year, recap.get("oreilly_series_champion"))),
            "truck_series_champion": recap.get("truck_series_champion", "N/A"),
            **_history_number_fields("truck_series_champion", *_lower_series_season_number(
                "truck", year, recap.get("truck_series_champion"))),
            # ARCA Series champion (seasons from before ARCA was added: none).
            "arca_series_champion": recap.get("arca_series_champion") if recap.get("arca_series_champion") not in (None, "N/A") else None,
            "arca_series_champion_wins": _lower_series_season_wins("arca", year, recap.get("arca_series_champion")),
            **_history_number_fields("arca_series_champion", *_lower_series_season_number(
                "arca", year, recap.get("arca_series_champion"))),
            "ev_series_champion": recap.get("ev_series_champion") if recap.get("ev_series_champion") not in (None, "N/A") else None,
            "ev_series_champion_wins": _lower_series_season_wins("ev", year, recap.get("ev_series_champion")),
            **_history_number_fields("ev_series_champion", *_lower_series_season_number(
                "ev", year, recap.get("ev_series_champion"))),
            "junior_series_champion": recap.get("junior_series_champion") if recap.get("junior_series_champion") not in (None, "N/A") else None,
            "junior_series_champion_wins": _lower_series_season_wins("junior", year, recap.get("junior_series_champion")),
            **_history_number_fields("junior_series_champion", *_lower_series_season_number(
                "junior", year, recap.get("junior_series_champion"))),
            **_extra_series_history_fields(year, recap),
            "rookie_of_year": recap.get("rookie_of_year"),
            **_history_number_fields("rookie_of_year", *_cup_season_number(
                standings_list, recap.get("rookie_of_year"))),
        })
    # Real-life champions for the seasons before the league began.
    rows = _real_life_champion_rows() + rows
    return rows


def api_race_winner_lookup_by_year(year: int):
    if year not in engine.race_winner_history:
        return None
    season_results = engine.race_winner_history[year]
    rows = []

    clash_cache = engine.clash_result_cache if engine.clash_result_cache and engine.clash_result_cache.get("year") == year \
        else engine.clash_result_cache_history.get(year)
    clash_winner = clash_cache["results"][0] if clash_cache and clash_cache.get("results") else None
    rows.append({
        "race_number": None,
        "race_name": "The Clash",
        "type": "exhibition",
        "completed": bool(clash_winner),
        "winner": f"#{clash_winner['number']} {clash_winner['driver']}" if clash_winner else None,
        "winner_name": clash_winner["driver"] if clash_winner else None,
        "winner_number": clash_winner.get("number") if clash_winner else None,
        "winner_number_colors": engine.get_number_colors_for_driver(clash_winner["driver"]) if clash_winner else None,
        "pole": None,
        "pole_number": None,
        "pole_number_colors": None,
        "most_laps_led_driver": None,
        "most_laps_led": None,
        "lead_changes": None,
        "stage_1_winner": None,
        "stage_2_winner": None,
        "is_clash": True,
    })

    for i, race in enumerate(engine.schedule):
        saved_result = season_results[i] if i < len(season_results) else None
        if saved_result:
            _attach_saved_race_colors(saved_result, year, i)
        rows.append({
            "race_number": i + 1,
            "race_name": (saved_result.get("race_name") if saved_result else None)
                or engine.get_race_display_name(race),
            "type": race.get("type"),
            "completed": bool(saved_result),
            "winner": engine.format_saved_winner(saved_result) if saved_result else None,
            "winner_name": saved_result.get("winner") if saved_result else None,
            "winner_number": saved_result.get("winner_number") if saved_result else None,
            "winner_number_colors": saved_result.get("winner_number_colors") if saved_result else None,
            "pole": saved_result.get("pole") if saved_result else None,
            "pole_number": saved_result.get("pole_number") if saved_result else None,
            "pole_number_colors": saved_result.get("pole_number_colors") if saved_result else None,
            "most_laps_led_driver": saved_result.get("most_laps_led_driver") if saved_result else None,
            "most_laps_led": saved_result.get("most_laps_led") if saved_result else None,
            "lead_changes": saved_result.get("lead_changes") if saved_result else None,
            "stage_1_winner": saved_result.get("stage_1_winner") if saved_result else None,
            "stage_2_winner": saved_result.get("stage_2_winner") if saved_result else None,
            "stage_3_winner": saved_result.get("stage_3_winner") if saved_result else None,
            "is_clash": False,
        })
    return rows


def api_race_winner_lookup_by_track(query: str):
    track_query = query.strip().lower()
    matches = []
    for item in engine.get_completed_race_stream():
        race = item.get("race", {})
        track = str(race.get("track", ""))
        race_name = str(race.get("race_name", ""))
        if track_query in track.lower() or track_query in race_name.lower():
            year = item.get("year")
            race_index = (item.get("race_number") or 1) - 1
            _attach_saved_race_colors(race, year, race_index)
            matches.append({
                "year": year,
                "race_number": item.get("race_number"),
                "race_name": race.get("race_name", race.get("track", "Unknown")),
                "winner": engine.format_saved_winner(race),
                "winner_name": race.get("winner"),
                "winner_number": race.get("winner_number"),
                "winner_number_colors": race.get("winner_number_colors"),
                "pole": race.get("pole", "N/A"),
                "pole_number": race.get("pole_number"),
                "pole_number_colors": race.get("pole_number_colors"),
                "full_result": race,
            })
    return matches


# ---------------------------------------------------------------------------
# Season Recap (offseason screen + Silly Seasons history lookup)
# ---------------------------------------------------------------------------
# The raw offseason event log, turned into recap "cards": a headline, a
# one-line detail and the car's number badge, grouped into the sections the
# recap shows. Signings come from comparing the full-time Cup lineup at the
# end of the season with the lineup for the next one, so each card can say
# what happened to the driver who had the car before.

import re as _re

RECAP_SEASON_RACES = 36


def _recap_no_hash(text):
    return _re.sub(r"#(?=\w)", "", text or "").strip()


def _recap_split(text):
    """(headline, detail): the first sentence and the rest. A period inside
    a team's name ("Church Bros. Racing") doesn't end the sentence."""
    text = " ".join(_recap_no_hash(text).split())
    dot = "\0"
    for name in sorted((n for n in _get_all_known_team_names() if n and ". " in n), key=len, reverse=True):
        # (Not the last period of a name that ends in one: that can also
        # be the end of the sentence.)
        text = text.replace(name, name[:-1].replace(".", dot) + name[-1])
    # Teams the game no longer knows by name.
    text = _re.sub(r"\b(Bros|Co|St|Mt|Ft|Dr|No)\. (?=[A-Z0-9])", lambda m: m.group(1) + dot + " ", text)
    parts = _re.split(r"(?<=[a-z0-9\)])\.+ (?=[A-Z0-9])", text, maxsplit=1)
    head = parts[0].rstrip(".") + "."
    detail = parts[1].strip() if len(parts) > 1 else ""
    return head.replace(dot, "."), detail.replace(dot, ".")


def _recap_last_name(name):
    """(Every use starts a sentence: "Van Gisbergen becomes...")"""
    last = engine.get_driver_last_name(name or "")
    return last[:1].upper() + last[1:]


def _recap_plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _recap_full_time_lineup(races, first_only=False):
    """{(team, number): {"driver", "colors"}} for a season's full-time Cup
    cars (chartered or full-time open, in at least half the races): the
    driver who raced it most over the last five races (or, with
    first_only, the driver in its first race)."""
    races = [r for r in races or [] if r and r.get("results")]
    if not races:
        return {}
    counts, recent, first, colors = {}, {}, {}, {}
    for i, race in enumerate(races):
        for row in race.get("results") or []:
            if row.get("entry_status") not in ("chartered", "charter") and not row.get("open_full_time"):
                continue
            key = (row.get("team"), str(row.get("number")))
            counts[key] = counts.get(key, 0) + 1
            first.setdefault(key, row.get("driver"))
            colors[key] = row.get("number_colors") or colors.get(key)
            if i >= len(races) - 5:
                tally = recent.setdefault(key, {})
                tally[row.get("driver")] = tally.get(row.get("driver"), 0) + 1 + i / 1000.0
    lineup = {}
    need = 1 if first_only else max(1, len(races) // 2)
    for key, n in counts.items():
        if n < need or not key[0]:
            continue
        if first_only:
            driver = first[key]
        else:
            tally = recent.get(key) or {first[key]: 1}
            driver = max(tally, key=tally.get)
        lineup[key] = {"driver": driver, "colors": colors.get(key)}
    return lineup


def _recap_after_lineup(year):
    """The full-time Cup lineup that started the season after `year`."""
    nxt = year + 1
    races = engine.race_winner_history.get(nxt)
    if not races and nxt == engine.current_year:
        races = engine.race_history
    if races and any(r and r.get("results") for r in races):
        return _recap_full_time_lineup(races[:1], first_only=True)
    lineup = {}
    if nxt != engine.current_year:
        return lineup
    for team_data in engine.teams:
        for seat in team_data.get("seats", []) or []:
            if not seat.get("driver"):
                continue
            if not (engine.is_chartered_seat(seat) or seat.get("open_full_time")):
                continue
            lineup[(team_data.get("name"), str(seat.get("number")))] = {
                "driver": seat.get("driver"), "colors": seat.get("number_colors")}
    return lineup


def _recap_seasons_in_car(driver, team, number, year, first_year):
    """Consecutive seasons through `year` the driver ran this team's car
    (league seasons, plus a real driver's pre-league seasons in that number
    when the run reaches back to the league's first season)."""
    yearly = engine.driver_yearly_stats.get(driver) or {}
    seasons, y = 0, year
    while True:
        row = yearly.get(y) or yearly.get(str(y))
        if not row or row.get("team") != team or str(row.get("number")) != str(number):
            break
        seasons += 1
        y -= 1
    if seasons and y < first_year:
        real = (engine.REAL_CUP_NUMBER_STARTS.get(driver) or {}).get(str(number), 0)
        seasons += int(round(real / RECAP_SEASON_RACES))
    return max(seasons, 1)


def _recap_lower_series_next(driver, year):
    """Label of the lower series a driver runs full-time the season after
    `year`, or None."""
    nxt = year + 1
    for key in engine.ALL_LOWER_SERIES_KEYS:
        if nxt == engine.current_year:
            try:
                if not engine.is_series_enabled(key):
                    continue
                if driver in engine.get_lower_series_regular_entries(key):
                    return engine.get_series_name(key)
            except Exception:
                continue
        else:
            row = (engine.lower_series_standings_dict(key).get(nxt) or {}).get(driver)
            if row and row.get("full_time"):
                return engine.get_series_name(key)
    return None


def _recap_lower_series_last(driver, year):
    """(series label, row) of the lower series a driver raced most in
    `year`, or (None, None)."""
    best = (None, None, 0)
    for key in engine.ALL_LOWER_SERIES_KEYS:
        row = (engine.lower_series_standings_dict(key).get(year) or {}).get(driver)
        if row and (row.get("starts") or 0) > best[2]:
            best = (engine.get_series_name(key), row, row.get("starts") or 0)
    return best[0], best[1]


def _recap_badge(number, colors):
    if not engine.has_car_number(number):
        return {"number": None, "number_colors": None}
    return {"number": str(number), "number_colors": colors or engine.get_historical_number_colors(str(number))}


def _recap_last_number(driver, year):
    """A driver's number badge from his last season raced through `year`:
    Cup first, then the lower series."""
    yearly = engine.driver_yearly_stats.get(driver) or {}
    years = sorted((int(y) for y in yearly if int(y) <= year and (yearly[y].get("starts") or 0) > 0), reverse=True)
    if years:
        row = yearly.get(years[0]) or yearly.get(str(years[0]))
        return _recap_badge(row.get("number"), row.get("number_colors"))
    for y in range(year, year - 6, -1):
        _label, row = _recap_lower_series_last(driver, y)
        if row:
            return _recap_badge(row.get("number"), row.get("number_colors"))
    number, colors = engine.get_display_number_and_colors(driver)
    return _recap_badge(number, colors)


def _recap_car_badge(team, number, lineups):
    for lineup in lineups:
        car = lineup.get((team, str(number)))
        if car and car.get("colors"):
            return _recap_badge(number, car["colors"])
    team_data = next((t for t in engine.teams if t.get("name") == team), None)
    for seat in (team_data or {}).get("seats", []) or []:
        if str(seat.get("number")) == str(number) and seat.get("number_colors"):
            return _recap_badge(number, seat["number_colors"])
    return _recap_badge(number, None)


def _recap_cup_champion_years(driver):
    years = {y for y, by in (engine.REAL_LIFE_CHAMPIONS or {}).items() if (by.get("cup") or (None, None))[1] == driver}
    for y, rows in (engine.standings_history or {}).items():
        if rows and rows[0].get("driver") == driver and y not in engine.REAL_LIFE_CHAMPIONS:
            years.add(int(y))
    return sorted(years)


def _recap_join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _recap_retirement_is_notable(driver):
    """A retiring driver worth listing: one who raced in the Cup Series, or
    won a championship in another series (in the league or, for real
    drivers, before it began)."""
    if (_driver_career_totals(driver) or {}).get("starts") or _recap_cup_champion_years(driver):
        return True
    if any((years or {}).get("starts") for years in (engine.driver_yearly_stats.get(driver) or {}).values()
           if isinstance(years, dict)):
        return True
    try:
        lower = engine.get_driver_lower_series_career_totals(driver) or {}
    except Exception:
        lower = {}
    if any((t or {}).get("championships") for t in lower.values()):
        return True
    for data in (getattr(engine, "REAL_LIFE_CHAMPIONS", {}) or {}).values():
        for value in (data or {}).values():
            if isinstance(value, (tuple, list)) and driver in value:
                return True
    return False


def _recap_career_line(driver, crown_jewels):
    """One line on a retiring driver's career."""
    last = _recap_last_name(driver)
    titles = _recap_cup_champion_years(driver)
    if titles:
        return f"{last} was the {_recap_join(str(y) for y in titles)} Cup Series champion."
    stats = _driver_career_totals(driver)
    starts, wins = stats.get("starts", 0) or 0, stats.get("wins", 0) or 0
    if starts:
        jewels = sorted(((y, race) for race, years in (crown_jewels.get(driver) or {}).items() for y in years))
        if wins and jewels:
            listed = _recap_join(f"{y} {race}" for y, race in jewels[:2])
            more = f" among {len(jewels)} crown jewel wins" if len(jewels) > 2 else ""
            return f"{last} won {_recap_plural(wins, 'Cup Series race')}, including the {listed}{more}."
        if not wins:
            return f"{last} made {_recap_plural(starts, 'Cup Series start')}."
        return f"{last} won {wins} Cup Series race{'' if wins == 1 else 's'} in {_recap_plural(starts, 'career start')}."
    real_titles = sorted(
        (y, key) for y, data in (getattr(engine, "REAL_LIFE_CHAMPIONS", {}) or {}).items()
        for key, value in (data or {}).items()
        if key in ("national", "truck", "arca") and isinstance(value, (tuple, list)) and driver in value)
    lower = engine.get_driver_lower_series_career_totals(driver)
    if real_titles and not any((t or {}).get("championships") for t in (lower or {}).values()):
        y, key = real_titles[-1]
        return f"{last} was the {_recap_join(str(t[0]) for t in real_titles if t[1] == key)} {engine.get_series_name(key)} champion."
    if lower:
        series, t = max(lower.items(), key=lambda kv: (kv[1].get("starts", 0), kv[1].get("wins", 0)))
        if t.get("championships"):
            return f"{last} won {_recap_plural(t['championships'], f'{series} championship')} in {_recap_plural(t['seasons'], 'season')}."
        if not t.get("wins"):
            return f"{last} made {_recap_plural(t.get('starts', 0), f'{series} start')}."
        return f"{last} won {t.get('wins', 0)} {series} race{'' if t.get('wins', 0) == 1 else 's'} in {_recap_plural(t.get('starts', 0), 'career start')}."
    return ""


_RECAP_ORDINALS = ("second", "third", "fourth")


def _recap_charter_card(text, lineups, extra_charters=None):
    """`extra_charters` counts each new team's extra charters so far in this
    recap: older saves call every one of them the "second"."""
    t = " ".join(_recap_no_hash(text).split())
    head, detail, team, number = None, None, None, None
    m = _re.match(r"CHARTER SALE: (.+?) buys a charter for the (\w+) car\. (.+?) (?:shuts down|keeps) the (\w+)(?: car)? (.*)$", t)
    if m:
        team, number = m.group(1), m.group(2)
        head = f"{team} buys a charter for the {number} car."
        rest = m.group(5)
        if "part-time" in rest:
            detail = f"{m.group(3)} keeps the {m.group(4)} car as a part-time open entry."
        elif "full-time open" in rest:
            detail = f"{m.group(3)} keeps the {m.group(4)} car as a full-time open entry."
        else:
            detail = f"{m.group(3)} shuts down the {m.group(4)} car."
    if head is None:
        m = _re.match(r"(.+?) shuts down its remaining (\w+) open car after running without a charter\.$", t)
        if m:
            team, number = m.group(1), m.group(2)
            head = f"{team} shuts down the {number} car."
            detail = "The open car ran without a charter."
    if head is None:
        m = _re.match(r"(.+?) starts (.+?), buys a charter from (.+?), and takes the (\w+) with (?:him|her) as an owner-driver\. ?(.*)$", t)
        if m:
            team, number = m.group(2), m.group(4)
            head = f"{m.group(1)} starts {team} as a driver-owner."
            detail = f"{_recap_last_name(m.group(1))} takes the {number} with {engine.get_pronoun(m.group(1), 'object')} and buys a charter from {m.group(3)}."
            if m.group(5):
                detail += " " + m.group(5)
    if head is None:
        m = _re.match(r"(.+?) with \d+ career wins? starts (.+?) as an owner-driver, running the (\w+) as a full-time open entry\.$", t)
        if m:
            team, number = m.group(2), m.group(3)
            head = f"{m.group(1)} starts {team} as a driver-owner."
            detail = f"{_recap_last_name(m.group(1))} runs the {number} as a full-time open entry."
    if head is None:
        m = _re.match(r"After (\d+) seasons, (.+?) winds down its Cup Series operation\.$", t)
        if m:
            head = f"{m.group(2)} closes its doors."
            detail = f"The team is shutting down after {m.group(1)} seasons in the Cup Series."
    if head is None:
        m = _re.match(r"(.+?) closes its Cup operation and sells the (\w+) charter to (.+?), which keeps the \w+ car number\.$", t)
        if m:
            team, number = m.group(3), m.group(2)
            head = f"{team} buys the {number} charter."
            detail = f"{m.group(1)} sells the charter as it closes, and the car keeps the {number}."
    if head is None:
        m = _re.match(r"(.+?) stays with the (\w+) as it continues as a full-time open car\.$", t)
        if m:
            number = m.group(2)
            head = f"{m.group(1)} stays with the {number} car."
            detail = f"The {number} carries on as a full-time open car."
            stays = _recap_last_number(m.group(1), engine.current_year)
            if stays.get("number") == number:
                return {"headline": head, "detail": detail, **stays}
    if head is None:
        m = _re.match(r"(.+?) and (.+?) merge to form (.+?), keeping (\d+) charters?\.$", t)
        if m:
            head = f"{m.group(1)} and {m.group(2)} merge to form {m.group(3)}."
            detail = f"The new team keeps {_recap_plural(int(m.group(4)), 'charter')}."
    if head is None:
        m = _re.match(r"(.+?) buys a stake in (.+?) and becomes locked into the (\w+) car as a driver-owner\.$", t)
        if m:
            team, number = m.group(2), m.group(3)
            head = f"{m.group(1)} buys a stake in {team}."
            detail = f"{_recap_last_name(m.group(1))} becomes a driver-owner, locked into the {number} car."
    if head is None:
        m = _re.match(r"(.+?) purchases a (\w+) charter \((\w+)\) from (.+), expanding to an? [\w-]+ operation\.$", t)
        if m:
            team, number = m.group(1), m.group(3)
            nth = m.group(2)
            if extra_charters is not None and nth in _RECAP_ORDINALS:
                bought = extra_charters.get(team, 0)
                nth = _RECAP_ORDINALS[min(max(bought, _RECAP_ORDINALS.index(nth)), 2)]
                extra_charters[team] = bought + 1
            head = f"{team} buys a {nth} charter."
            detail = f"{m.group(4)} sells the charter, and it goes to the new {number} car."
    if head is None:
        m = _re.match(r"Retired star (.+?) starts (.+?), using (\w+) after purchasing a charter from (.+)$", t)
        if m:
            team, number = m.group(2), m.group(3)
            head = f"Retired star {m.group(1)} starts {team}."
            seller, rest = _recap_split(m.group(4))
            detail = f"{seller[:-1]} sells the charter, and it goes to the new {number} car."
            if rest:
                detail += " " + rest
    if head is None:
        head, detail = _recap_split(text)
        m = _re.search(r"the (\w+) car", head)
        number = m.group(1) if m else None
        team = next((t_.get("name") for t_ in engine.teams if t_.get("name") and head.startswith(t_.get("name"))), None)
    badge = _recap_car_badge(team, number, lineups) if team and number else {"number": None, "number_colors": None}
    return {"headline": head, "detail": detail or "", **badge}


def _recap_manufacturer_card(text):
    t = " ".join(_recap_no_hash(text).split())
    m = _re.match(r"(.+?) switches from (\w+) to (\w+) in a factory deal, receiving a significant investment after \w+ looked to strengthen its Cup Series presence\.$", t)
    if m:
        return {"headline": f"{m.group(1)} switches from {m.group(2)} to {m.group(3)}.",
                "detail": f"A factory deal brings a significant investment as {m.group(3)} looks to strengthen its Cup Series presence.",
                "number": None, "number_colors": None}
    head, detail = _recap_split(text)
    return {"headline": head, "detail": detail, "number": None, "number_colors": None}


def _recap_promotion_card(text, year):
    t = " ".join(_recap_no_hash(text).split())
    driver, series, detail = None, None, ""
    # Every line reads "[Driver] moves up to the [series]." (a champion's
    # line used to lead with the series -- and only "... Series" champions
    # were caught, so the CARS Tour's and Modified Tour's still did).
    m = _re.match(r"(.+?) champion (.+?) moves up to the (.+?)\.$", t)
    m_from = _re.match(r"(.+?) moves up from the (.+?) to the (.+?)\.$", t)
    if m:
        driver, series = m.group(2), m.group(3)
        detail = f"The {m.group(1)} champion makes the jump."
    elif m_from:
        driver, series = m_from.group(1), m_from.group(3)
        detail = f"Moves up from the {m_from.group(2)}."
    else:
        m = _re.match(r"(.+?) moves up to the (.+?) after (.+?)\.$", t)
        if m:
            driver, series, why = m.group(1), m.group(2), m.group(3)
            p = _re.match(r"finishing P(\d+) in (.+?) points$", why)
            w = _re.match(r"an? (\d+)-win (.+?) season$", why)
            if p:
                detail = f"Finished {ordinal_text(int(p.group(1)))} in {p.group(2)} points."
            elif w:
                label = w.group(2) if w.group(2).endswith("Series") else f"{w.group(2)} Series"
                detail = f"Won {_recap_plural(int(w.group(1)), label + ' race')} last season."
            else:
                detail = why[0].upper() + why[1:] + "."
    if not driver:
        head, detail = _recap_split(text)
        return {"headline": head, "detail": detail, "number": None, "number_colors": None}
    _label, row = _recap_lower_series_last(driver, year)
    badge = _recap_badge(row.get("number"), row.get("number_colors")) if row else {"number": None, "number_colors": None}
    return {"headline": f"{driver} moves up to the {series}.", "detail": detail, **badge}


def ordinal_text(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _recap_schedule_item(change):
    text = (change or "").strip()
    m = _re.match(r"([^:]{3,60}): (.+)$", text)
    if m:
        title = m.group(1).strip()
        title = " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in title.split())
        detail = m.group(2).strip().rstrip(".")
        return {"title": title, "detail": detail[:1].upper() + detail[1:]}
    return {"title": "Schedule Change", "detail": text.rstrip(".")}


def build_offseason_recap(year, events, recap):
    """The Season Recap screen's sections for the season `year` and the
    offseason after it."""
    events = engine.recap_offseason_events(events)
    first_year = min((int(y) for y in (engine.standings_history or {})), default=year)
    before = _recap_full_time_lineup(engine.race_winner_history.get(year))
    after = _recap_after_lineup(year)
    seat_after = {car["driver"]: key for key, car in after.items()}
    texts_by_cat = {}
    for ev in events:
        texts_by_cat.setdefault(ev.get("category", "other"), []).append(ev)

    # Champions
    champions = []
    cup_rows = engine.standings_history.get(year) or []
    if recap and recap.get("champion") not in (None, "", "N/A", "No Champion"):
        row = cup_rows[0] if cup_rows and cup_rows[0].get("driver") == recap["champion"] else {}
        champions.append({"key": "cup", "series": engine.get_series_name("cup"), "driver": recap["champion"],
                          **_recap_badge(row.get("number"), row.get("number_colors"))})
    for key, field in (("national", "oreilly_series_champion"), ("truck", "truck_series_champion"),
                       ("arca", "arca_series_champion"), ("ev", "ev_series_champion"),
                       ("junior", "junior_series_champion")):
        name = (recap or {}).get(field)
        if not name or name in ("N/A", "No Champion"):
            continue
        row = (engine.lower_series_standings_dict(key).get(year) or {}).get(name) or {}
        champions.append({"key": key, "series": engine.get_series_name(key), "driver": name,
                          **_recap_badge(row.get("number"), row.get("number_colors"))})
    # The International and Commissioner-made series.
    for key, name in _extra_series_history_fields_champions(year, recap):
        row = (engine.lower_series_standings_dict(key).get(year) or {}).get(name) or {}
        champions.append({"key": key, "series": engine.get_series_name(key), "driver": name,
                          **_recap_badge(row.get("number"), row.get("number_colors"))})
    champions.sort(key=lambda c: _series_rank(c.pop("key")))

    # Retirements
    # Drivers who retired in this offseason (a record from that offseason,
    # or a retirement event naming them).
    retired_names = {r.get("name") for r in engine.retired_drivers_history or []
                     if r.get("retired_year") in (year, year + 1)}
    crown_jewels = engine.get_crown_jewel_wins_by_driver()
    retirements = []
    announced = set()
    for ev in texts_by_cat.get("retirement", []) + texts_by_cat.get("prospect_retirement", []):
        text = " ".join((ev.get("text") or "").split())
        m = _re.match(r"(.+?) announces (\d{4}) will be (?:his|her|their) final season, (.+)$", text)
        if m:
            driver = m.group(1)
            announced.add(driver)
            detail = _recap_no_hash(m.group(3)[:1].upper() + m.group(3)[1:])
            # His replacement may have signed somewhere else for the season
            # in between.
            heir = _re.search(r"announces (.+?) will drive the", m.group(3))
            spot = seat_after.get(heir.group(1)) if heir else None
            if spot and int(m.group(2)) == year + 1:
                detail += f" First, {engine.get_driver_last_name(heir.group(1))} drives the {spot[1]} car for {spot[0]} in {year + 1}."
            retirements.append({"driver": driver, "headline": f"{driver} announces {m.group(2)} will be {engine.get_pronoun(driver, 'possessive')} final season.",
                                "detail": detail,
                                "sort": (1, 0, driver), **_recap_last_number(driver, year)})
            continue
        m = _re.match(r"(.+?) has retired\b", text)
        driver = (ev.get("driver") or (m.group(1) if m else None))
        if not driver:
            head, detail = _recap_split(text)
            retirements.append({"headline": head, "detail": detail, "sort": (3, 0, head), "number": None, "number_colors": None})
            continue
        retired_names.add(driver)
        cup = (_driver_career_totals(driver) or {})
        retirements.append({"driver": driver, "headline": f"{driver} has retired.", "detail": _recap_career_line(driver, crown_jewels),
                            "sort": (0 if cup.get("starts") else 2, -(cup.get("championships", 0) * 1000 + cup.get("wins", 0)), driver),
                            **_recap_last_number(driver, year)})
    # Cup drivers retired this offseason without an event of their own.
    cup_season = {e.get("driver"): e for e in engine.standings_history.get(year) or []}
    listed = {c["headline"][:-len(" has retired.")] for c in retirements if c["headline"].endswith(" has retired.")}
    # A record dated next year belongs to next offseason's recap when that
    # offseason has its own retirement note for the driver (no double
    # listing across two recaps).
    next_offseason = " ".join(str(ev.get("text") or "") for ev in (engine.silly_season_history or {}).get(year + 1) or []
                              if ev.get("category") in ("retirement", "prospect_retirement"))
    earlier_offseasons = " ".join(str(ev.get("text") or "") for y, evs in (engine.silly_season_history or {}).items()
                                  if isinstance(y, int) and y < year for ev in evs or []
                                  if ev.get("category") in ("retirement", "prospect_retirement"))
    for record in engine.retired_drivers_history or []:
        driver = record.get("name")
        if record.get("retired_year") not in (year, year + 1) or not driver or driver in listed:
            continue
        if record.get("retired_year") == year + 1 and f"{driver} has retired" in next_offseason:
            continue
        if f"{driver} has retired" in earlier_offseasons:
            continue  # already listed in an earlier offseason's recap
        if driver in announced or driver in seat_after:
            continue
        if record.get("reason") == "Stepped away from racing" or not (cup_season.get(driver) or {}).get("starts"):
            continue
        cup = _driver_career_totals(driver) or {}
        retirements.append({"driver": driver, "headline": f"{driver} has retired.", "detail": _recap_career_line(driver, crown_jewels),
                            "sort": (0, -(cup.get("championships", 0) * 1000 + cup.get("wins", 0)), driver),
                            **_recap_last_number(driver, year)})
    # Only drivers who raced in the Cup Series or won a championship in
    # another series make the list.
    retirements = [c for c in retirements if c.get("driver") and _recap_retirement_is_notable(c["driver"])]
    for c in retirements:
        c.pop("driver", None)
    retirements.sort(key=lambda c: c.pop("sort"))

    free_agent_names = set()
    for ev in texts_by_cat.get("free_agent", []):
        m = _re.match(r"(.+?) becomes a free agent", ev.get("text") or "")
        if m:
            free_agent_names.add(m.group(1))

    def fate(old, team, number):
        """What became of the driver who had this car."""
        seasons = _recap_seasons_in_car(old, team, number, year, first_year)
        new_key = seat_after.get(old)
        if new_key and new_key != (team, str(number)):
            if new_key[0] == team:
                return f"{old} moves to the {new_key[1]} car."
            return f"{old} departs for {new_key[0]} after {_recap_plural(seasons, 'season')} in the {number} car."
        if old in retired_names:
            cup_seasons = sum(1 for r in (engine.driver_yearly_stats.get(old) or {}).values() if (r.get("starts") or 0) > 0)
            real = sum((engine.REAL_CUP_NUMBER_STARTS.get(old) or {}).values())
            cup_seasons += int(round(real / RECAP_SEASON_RACES))
            # (Never fewer than his starts would take.)
            starts = (_driver_career_totals(old) or {}).get("starts") or 0
            cup_seasons = max(cup_seasons, -(-starts // RECAP_SEASON_RACES))
            return f"{old} retires after {_recap_plural(max(cup_seasons, 1), 'season')} in the Cup Series."
        lower = _recap_lower_series_next(old, year)
        if lower:
            return f"{old} will race in the {lower} next season."
        if old in free_agent_names:
            return f"{old} becomes a free agent after {_recap_plural(seasons, 'season')} in the {number} car."
        return f"{old} is out of the {number} car after {_recap_plural(seasons, 'season')}."

    def background(new):
        """Where a driver taking over a new car came from."""
        for key, car in before.items():
            if car["driver"] == new:
                return f"{new} leaves {key[0]}'s {key[1]} car."
        label, _row = _recap_lower_series_last(new, year)
        if ((_driver_career_totals(new) or {}).get("starts") or 0) >= 2 * RECAP_SEASON_RACES:
            return f"{new} returns to a full-time Cup Series ride" + (f" from the {label}." if label else ".")
        if label:
            return f"{new} moves up from the {label}."
        if (_driver_career_totals(new) or {}).get("starts"):
            return f"{new} returns to a full-time Cup Series ride."
        return f"{new} makes {engine.get_pronoun(new, 'possessive')} Cup Series debut."

    # Silly season: every full-time car with a new driver.
    signings = []
    team_order = {t.get("name"): i for i, t in enumerate(engine.teams)}
    for key in sorted(after, key=lambda k: (team_order.get(k[0], 999), k[1].zfill(3))):
        team, number = key
        new = after[key]["driver"]
        old_car = before.get(key)
        if old_car and old_car["driver"] == new:
            continue
        detail = fate(old_car["driver"], team, number) if old_car else background(new)
        signings.append({"headline": f"{team} signs {new}.", "detail": detail,
                         **_recap_badge(number, after[key].get("colors") or (old_car or {}).get("colors"))})

    # Contract extensions
    extensions = []
    for ev in texts_by_cat.get("extension", []):
        text = ev.get("text") or ""
        m = _re.match(r"(.+?) re-signs with (.+?) in the #?(\w+) car for (\d+) years?", text)
        if not m:
            head, detail = _recap_split(text)
            extensions.append({"headline": head, "detail": detail, "number": None, "number_colors": None})
            continue
        driver, team, number, years = m.group(1), m.group(2), m.group(3), int(m.group(4))
        data = engine.get_driver_data(driver) or next(
            (r for r in engine.retired_drivers_history or [] if r.get("name") == driver), {})
        age = None
        if isinstance(data.get("age"), int):
            age = data["age"] - max(0, engine.current_year - (year + 1))
        elif isinstance(data.get("birth_year"), int):
            age = year + 1 - data["birth_year"]
        who = f"The {age}-year-old" if isinstance(age, int) else _recap_last_name(driver)
        extensions.append({"headline": f"{driver} re-signs with {team}.",
                           "detail": (f"{who} signs a contract extension to stay in the {number} car through {year + years}."
                                      + (" Loyalty won out over the open market." if ev.get("loyalty") else "")),
                           **_recap_car_badge(team, number, (after, before))})

    # Extensions announced during the season (the offseason honours them,
    # so they have no offseason event of their own).
    listed = {x["headline"].split(" re-signs with ")[0] for x in extensions}
    for deal in getattr(engine, "announced_deals", None) or []:
        if deal.get("year") != year or deal.get("kind") != "extension" or deal.get("status") == "fell_through":
            continue
        driver, team, number, years = deal.get("driver"), deal.get("team"), deal.get("number"), int(deal.get("years") or 1)
        if not driver or driver in listed:
            continue
        data = engine.get_driver_data(driver) or next(
            (r for r in engine.retired_drivers_history or [] if r.get("name") == driver), {})
        age = None
        if isinstance(data.get("age"), int):
            age = data["age"] - max(0, engine.current_year - (year + 1))
        who = f"The {age}-year-old" if isinstance(age, int) else _recap_last_name(driver)
        extensions.append({"headline": f"{driver} re-signs with {team}.",
                           "detail": f"{who} signed a contract extension during the season to stay in the {number} car through {year + years}.",
                           **_recap_car_badge(team, number, (after, before))})

    minor = []
    for row in (engine.minor_signings_history or {}).get(str(year)) or []:
        driver, team, number = row.get("driver"), row.get("team"), row.get("number")
        last = _recap_last_name(driver)
        if row.get("kind") == "one_off":
            c = engine.career_stats.get(driver) or {}
            wins = c.get("wins") or 0
            detail = (f"{last} ({_recap_plural(wins, 'career win')}) runs a one-off in the {number} car "
                      f"in the {row.get('race') or 'Daytona 500'}.")
        elif row.get("kind") == "ringer":
            detail = (f"The road-racing specialist drives the {number} car on road courses, "
                      f"in place of {row.get('replacing')}.")
        else:
            detail = f"{last} will run a part-time schedule in the {number} car."
        minor.append({"headline": f"{team} signs {driver}.", "detail": detail,
                      **_recap_car_badge(team, number, (after, before))})

    lineups = (after, before)
    extra_charters = {}
    charter = [_recap_charter_card(ev.get("text"), lineups, extra_charters)
               for ev in texts_by_cat.get("charter", []) + texts_by_cat.get("ownership", [])]
    manufacturer = [_recap_manufacturer_card(ev.get("text")) for ev in texts_by_cat.get("manufacturer", [])]
    development = [_recap_promotion_card(ev.get("text"), year) for ev in texts_by_cat.get("lower_series_promotion", [])
                   if ev.get("driver") not in seat_after]   # (he's going to Cup instead: SILLY SEASON has it)
    for ev in texts_by_cat.get("free_agent", []):
        if (ev.get("event_type") or "") == "prospect_affiliation" or "development rights" in (ev.get("text") or "") \
                or "unaffiliated prospect" in (ev.get("text") or ""):
            text = " ".join(_recap_no_hash(ev.get("text")).split()).rstrip(".")
            top = text.startswith("Top prospect ")
            if top:
                # Driver first, like every other line here.
                text = text[len("Top prospect "):]
            m = _re.match(r"(.+?) after (.+)$", text)
            if m:
                head, detail = m.group(1) + ".", m.group(2)[:1].upper() + m.group(2)[1:] + "."
            else:
                head, detail = _recap_split(text)
            if top:
                who = _re.match(r"(.+?) (?:leaves|signs|joins|moves) ", text)
                rank = engine.top_prospect_rank(who.group(1)) if who else None
                lead = (f"{engine._ln(who.group(1))} is ranked {ordinal_text(rank)} on the NASCAR top prospects list."
                        if rank else "A top prospect.")
                detail = (lead + " " + detail).strip()
            who = ev.get("driver") or (lambda m2: m2.group(1) if m2 else None)(
                _re.match(r"(.+?)(?:'s development rights| becomes| leaves| signs| joins| moves| shifts| is)\b", head))
            badge = _recap_last_number(who, year) if who and engine.get_lower_series_source(who) or (who and engine.get_driver_data(who)) \
                else {"number": None, "number_colors": None}
            development.append({"headline": head, "detail": detail, **badge})

    # International Series drivers leaving for the U.S. series.
    for ev in texts_by_cat.get("international_move", []):
        driver = ev.get("driver")
        text = " ".join((ev.get("text") or "").split())
        key = ev.get("series") or next((k for k in engine.EXTRA_SERIES_KEYS
                                        if f"leaves the {engine.get_series_name(k)} " in text), None)
        rows = engine.get_lower_series_standings_rows(key, year=year) if key and driver else []
        row = next((r for r in rows if r.get("driver") == driver), None)
        if row:
            # Their last season there, and the car they ran.
            wins = row.get("wins", 0)
            last = _recap_last_name(driver)
            record = f"{_recap_plural(wins, 'win')}" if wins else "no wins"
            starts = _recap_plural(row.get("starts", 0), "start")
            if engine.get_lower_series_champion(key, year=year) == driver:
                detail = f"{last} won the {year} {engine.get_series_name(key)} title with {record} in {starts}."
            elif row.get("position"):
                detail = f"{last} finished {ordinal_text(row['position'])} in points in {year}, with {record} in {starts}."
            else:
                detail = f"{last} had {record} in {starts} in {year}."
            badge = _recap_badge(row.get("number"), row.get("number_colors"))
        else:
            detail, badge = "", (_recap_last_number(driver, year) if driver else {"number": None, "number_colors": None})
        development.append({"headline": text, "detail": detail, **badge})

    # College Series drivers signing development deals (their college car's number).
    college_rows = {r.get("driver"): r for r in (engine.get_lower_series_standings_rows("college", year=year)
                                                 if texts_by_cat.get("college_move") else [])}
    college_champ = engine.get_lower_series_champion("college", year=year) if college_rows else None
    for ev in texts_by_cat.get("college_move", []):
        driver = ev.get("driver")
        text = " ".join((ev.get("text") or "").split())
        m = _re.match(r"(.+?) signs a development deal with (.+?) (?:after .+? at (.+?)|out of the College Series) and moves up to the (.+?)\.?$", text)
        row = college_rows.get(driver)
        if m:
            head = f"{m.group(1)} signs a development deal with {m.group(2)}."
            where = f" at {m.group(3)}" if m.group(3) else ""
            stats = ""
            if row:
                wins = row.get("wins", 0)
                record = _recap_plural(wins, "win") if wins else "no wins"
                if college_champ == driver:
                    stats = f" {_recap_last_name(driver)} won the {year} {engine.get_series_name('college')} title with {record}."
                elif row.get("position"):
                    stats = f" {_recap_last_name(driver)} finished {ordinal_text(row['position'])} in points in {year}, with {record}."
            detail = f"Moves up to the {m.group(4)} from the {engine.get_series_name('college')}{where}.{stats}"
        else:
            head, detail = _recap_split(text)
        badge = _recap_badge(row.get("number"), row.get("number_colors")) if row else \
            (_recap_last_number(driver, year) if driver else {"number": None, "number_colors": None})
        development.append({"headline": head, "detail": detail, **badge})

    # Cup drivers still without a full-time ride: they lost a full-time car
    # or raced in the Cup Series this season. (Lower-series drivers coming
    # free aren't listed.)
    cup_rows = {e.get("driver"): e for e in engine.standings_history.get(year) or []}
    free_agents = []
    for ev in texts_by_cat.get("free_agent", []):
        m = _re.match(r"(.+?) becomes a free agent(.*)$", " ".join((ev.get("text") or "").split()))
        if not m or m.group(1) in seat_after or m.group(1) in retired_names:
            continue
        driver = m.group(1)
        old_key = next((k for k, car in before.items() if car["driver"] == driver), None)
        why = _recap_no_hash(m.group(2)).strip(" .")
        if not old_key and not (cup_rows.get(driver) or {}).get("starts"):
            continue
        label, row = _recap_lower_series_last(driver, year)
        if old_key:
            detail = f"Leaves the {old_key[1]} car at {old_key[0]}."
        elif why.startswith("after leaving "):
            detail = "Leaves " + why[len("after leaving "):] + "."
        elif why.startswith("after "):
            detail = why[6:7].upper() + why[7:] + "."
        elif why:
            detail = why[:1].upper() + why[1:] + "."
        elif row:
            detail = f"Ran {_recap_plural(row.get('starts') or 0, label + ' race')} in {year}."
        else:
            detail = ""
        badge = _recap_badge(old_key[1], before[old_key].get("colors")) if old_key else _recap_last_number(driver, year)
        free_agents.append({"headline": f"{driver} becomes a free agent.", "detail": detail, **badge})

    other = []
    for cat, evs in texts_by_cat.items():
        if cat in ("charter", "ownership", "manufacturer", "lower_series_promotion", "free_agent", "extension",
                   "retirement", "prospect_retirement", "signing", "move", "international_move",
                   "regional_move", "college_move"):
            continue
        for ev in evs:
            head, detail = _recap_split(ev.get("text"))
            other.append({"headline": head, "detail": detail, "number": None, "number_colors": None})

    return {
        "year": year,
        "champions": champions,
        "charter": charter,
        "manufacturer": manufacturer,
        "retirements": retirements,
        "signings": signings,
        "extensions": extensions,
        "minor_signings": minor,
        "development": development,
        "free_agents": free_agents,
        "other": other,
        "schedule": [_recap_schedule_item(c) for c in (recap or {}).get("schedule_changes") or []],
    }


def api_season_recap_lookup(year: int):
    recap = engine.season_recap_history.get(year)
    silly_events = engine.silly_season_history.get(year, [])
    if recap is None and not silly_events:
        return None
    return {
        "season_recap": recap,
        "silly_season_events": engine.recap_offseason_events(silly_events),
        "offseason_recap": build_offseason_recap(year, silly_events, recap),
        "known_driver_names": sorted(_get_all_known_driver_names()),
        "known_team_names": sorted(_get_all_known_team_names()),
        "known_manufacturer_names": sorted(_get_all_known_manufacturer_names()),
    }


def api_season_recap_latest():
    """The most recent completed silly season's lookup (same shape as
    api_season_recap_lookup() plus "year"), or None before the league's
    first offseason. Shown on the Silly Seasons page before any search."""
    years = [y for y, events in engine.silly_season_history.items() if events]
    if not years:
        years = list(engine.season_recap_history.keys())
    if not years:
        return None
    year = max(years)
    result = api_season_recap_lookup(year)
    if result is None:
        return None
    return {"year": year, **result}


def get_team_win_and_championship_log(team_name):
    """Every individual race win and championship credited to this team,
    with the driver and car number who earned it -- for the Team Lookup
    page/card. Built the same way build_team_history_record() attributes
    wins/championships to a team in the first place (via standings_history,
    which anchors "this driver drove for this team in this year"), cross-
    referenced with race_winner_history for the specific race each win
    came in. Matches that same existing completed-seasons-only scope --
    the aggregate win/championship counts shown elsewhere already only
    reflect finished seasons, so this stays consistent with that rather
    than mixing in a partial in-progress season.
    """
    driver_years = set()
    championships = []
    # Includes any name the team raced under before a rename.
    history_names = engine.get_team_name_aliases(team_name)
    for year, entries in engine.standings_history.items():
        for entry in entries:
            if entry.get("team") not in history_names:
                continue
            driver_name = entry.get("driver", "Unknown")
            driver_years.add((driver_name, year))
            if entry.get("position") == 1:
                championships.append({
                    "year": year,
                    "driver": driver_name,
                    "number": entry.get("number"),
                    "number_colors": entry.get("number_colors") or engine.get_historical_number_colors(entry.get("number")),
                })

    wins = []
    for year, races in engine.race_winner_history.items():
        for race in races:
            if not race:
                continue
            winner = race.get("winner")
            if winner and (winner, year) in driver_years:
                number = race.get("winner_number")
                wins.append({
                    "year": year,
                    "race_name": race.get("race_name", race.get("track", "Unknown")),
                    "driver": winner,
                    "number": number,
                    "number_colors": race.get("winner_number_colors") or engine.get_historical_number_colors(number),
                })

    wins.sort(key=lambda w: (w["year"], w["race_name"]), reverse=True)
    championships.sort(key=lambda c: c["year"], reverse=True)
    return wins, championships


def _is_known_driver(name):
    """Same test api_driver_lookup() uses -- True when the driver popup can
    show this name."""
    return bool(name) and (
        engine.get_driver_data(name) is not None
        or any(r.get("name") == name for r in engine.retired_drivers_history)
        or name in engine.driver_yearly_stats
        or name in engine.career_stats
        or any(p.get("name") == name for p in engine.prospects)
    )


def _team_owner_rows(team_data):
    owners = team_data.get("owners")
    if not isinstance(owners, list):
        owners = engine.get_default_team_owners(team_data)
    return [
        {"name": o.get("name"), "since": o.get("since"), "is_driver": _is_known_driver(o.get("name"))}
        for o in owners if o.get("name")
    ]


def _team_prospect_rows(team_data):
    """A team's prospects (17+, the age prospects become visible), with the
    car number and series each one is running this season and their
    overall rating, sorted by rating (best first)."""
    rows = []
    for p in engine.prospects:
        if p.get("age", 99) < 17 or not engine.is_true_prospect(p) or not engine.prospect_team_matches(p, team_data):
            continue
        name = p.get("name")
        series_key, number, colors = engine.get_driver_current_lower_series_number(name)
        if p.get("series_only"):
            series = engine.get_series_name(p["series_only"])
        elif series_key in engine.LOWER_SERIES_KEYS:
            series = engine.LOWER_SERIES_LABELS[series_key]
        else:
            series = engine.get_driver_lower_series(name) or "No ride"
        has_number = engine.has_car_number(number)
        rows.append({
            "name": name,
            "age": p.get("age"),
            "number": number if has_number else None,
            "number_colors": (colors or engine.get_historical_number_colors(number)) if has_number else None,
            "series": series,
            "skill": p.get("skill"),
        })
    # Best-rated first.
    rows.sort(key=lambda r: (-(r["skill"] or 0), r["name"]))
    return rows


def api_team_lookup(query: str):
    search = query.strip().lower()
    # Exact match first (case-insensitive) -- this is what click-through
    # uses, passing the team's real name verbatim, and must be
    # deterministic even if that name happens to be a substring of another
    # team's name (e.g. a newly-created manufacturer team during silly
    # season). Substring search below is the fallback for the manual
    # Team Lookup search box, where the user may type a partial name.
    current_match = next(
        (team_data for team_data in engine.teams if team_data.get("name", "").lower() == search),
        None,
    )
    if not current_match:
        current_match = next(
            (team_data for team_data in engine.teams if search in team_data.get("name", "").lower()),
            None,
        )
    if not current_match:
        # A team's old name (e.g. a link from a past season's standings)
        # leads to the renamed team, whose history includes those seasons.
        former_matches = [
            team_data for team_data in engine.teams
            if any(search == str(n).lower() for n in (team_data.get("former_names") or []))
        ] or [
            team_data for team_data in engine.teams
            if any(search in str(n).lower() for n in (team_data.get("former_names") or []))
        ]
        if former_matches:
            current_match = former_matches[0]
    history_name = None
    if current_match:
        history_name = current_match["name"]
    else:
        exact_history_matches = [name for name in engine.team_history.keys() if name.lower() == search]
        if exact_history_matches:
            history_name = exact_history_matches[0]
        else:
            matches = [name for name in engine.team_history.keys() if search in name.lower()]
            if matches:
                history_name = matches[0]
    if not history_name:
        return None

    record = engine.build_team_history_record(history_name)
    current_team = current_match or next(
        (team_data for team_data in engine.teams if team_data.get("name") == history_name),
        None,
    )

    driver_history_rows = []
    for driver_name, info in record.get("drivers", {}).items():
        years = sorted(info.get("years", []))
        numbers = sorted(
            info.get("numbers", []),
            key=lambda value: int(value) if str(value).isdigit() else 999,
        )
        number_colors_by_number = info.get("number_colors_by_number", {})
        driver_history_rows.append({
            "driver": driver_name,
            "numbers": numbers,
            "number_colors_list": [
                number_colors_by_number.get(str(n)) or engine.get_historical_number_colors(n)
                for n in numbers
            ],
            "years": years,
            "starts": info.get("starts", 0),
            "wins": info.get("wins", 0),
            "top5": info.get("top5", 0),
            "top10": info.get("top10", 0),
            "championships": info.get("championships", 0),
        })
    # Sort by first year with the team (chronological), then driver name as
    # tiebreaker for drivers who joined in the same year.
    driver_history_rows.sort(key=lambda row: (min(row["years"]) if row["years"] else 9999, row["driver"]))

    current_lineup = []
    if current_team:
        for seat in current_team.get("seats", []):
            if engine.is_inactive_seat(seat):
                continue
            current_lineup.append({
                "number": seat.get("number", "?"),
                "driver": seat.get("driver") or "Open",
                "status": engine.get_seat_status(seat),
                "skill": (engine.get_driver_data(seat.get("driver")) or {}).get("skill") if seat.get("driver") else None,
            })
        current_lineup.sort(key=lambda row: engine.sort_car_number_value(row["number"]))
        if not current_team.get("closed"):
            for e in engine.team_daytona_one_offs(current_team.get("name")):
                current_lineup.append({
                    "number": e["number"], "driver": e["driver"], "status": engine.one_off_race_name().upper(),
                    "skill": (engine.get_driver_data(e["driver"]) or {}).get("skill"),
                })

    cup_order = [name for name, _points in engine.cup_standings_order()]
    win_log, championship_log = get_team_win_and_championship_log(history_name)

    return {
        "name": history_name,
        "manufacturer": current_team.get("manufacturer") if current_team else None,
        "manufacturer_history": engine.get_team_manufacturer_history(history_name),
        "car_rating": current_team.get("car_rating") if current_team else None,
        "founded_year": current_team.get("founded_year") if current_team else None,
        "headquarters": engine.get_team_headquarters(current_team) if current_team else engine.TEAM_DEFAULT_HEADQUARTERS,
        "closed_year": engine.get_team_closed_year(current_team, history_name) if (not current_team or current_team.get("closed")) else None,
        "poles": _team_pole_count([history_name] + list((current_team or {}).get("former_names") or [])),
        "owners": _team_owner_rows(current_team) if current_team else [],
        "is_active": current_team is not None and not current_team.get("closed"),
        "starts": record.get("starts", 0),
        "wins": record.get("wins", 0),
        "top5": record.get("top5", 0),
        "top10": record.get("top10", 0),
        "championships": record.get("championships", 0),
        "driver_history": driver_history_rows,
        "win_log": win_log,
        "championship_log": championship_log,
        "prospects": _team_prospect_rows(current_team) if current_team else [],
        "current_lineup": [
            {**row, "number_colors": engine.get_number_colors_for_driver(row["driver"]) if row["driver"] != "Open" else None,
             "crew_chief": _lineup_crew_chief(current_team, row["number"]),
             # This Cup season so far, once he has started a race.
             **({"position": cup_order.index(row["driver"]) + 1, "points": engine.standings.get(row["driver"], 0),
                 "wins": engine.season_stats.get(row["driver"], {}).get("wins", 0)} if row["driver"] in cup_order else {})}
            for row in current_lineup
        ],
    }


def _lineup_crew_chief(team_data, number):
    """{"name", "overall"} of this car's crew chief, if the team has one."""
    cc = engine.chief_hook("on_car", (team_data or {}).get("name"), number)
    return {"id": cc.get("id"), "name": cc.get("name"), "overall": engine.crew_chief_overall(cc),
            "former_driver": engine.chief_hook("has_driver_page", cc)} if cc else None


def api_known_driver_names():
    """Standalone endpoint for the full known-driver-names list, for any
    frontend view that needs to highlight driver names inside free text
    (HighlightedText) but doesn't already get the list bundled into its
    main response the way silly season results / season recap do."""
    return sorted(_get_all_known_driver_names())


def _completed_races_by_year_and_number():
    """{(year, race number): saved race} for every completed race."""
    return {
        (item.get("year"), item.get("race_number")): item.get("race") or {}
        for item in engine.get_completed_race_stream()
    }


def _driver_number_in_race(races_by_key, year, race_number, driver):
    """The number (and that race's colors) a driver ran in one saved race,
    for the number icons on Misc. Stats tables."""
    race = races_by_key.get((year, race_number)) or {}
    row = next((r for r in race.get("results", []) if r.get("driver") == driver), None)
    if not row:
        return {"number": None, "number_colors": None, "number_colors_alt": None}
    number = row.get("number")
    return {
        "number": number,
        "number_colors": row.get("number_colors") or engine.get_historical_number_colors(number),
        "number_colors_alt": row.get("number_colors_alt"),
    }


def _with_number(row, prefix, number_info):
    for key, value in number_info.items():
        row[f"{prefix}{key}"] = value
    return row


# A race counts as dominant when one driver led more than this share of it.
DOMINANT_RACE_SHARE = 0.67


def api_misc_dominant_races():
    """Cup races where one driver led more than 67% of the laps: year, race,
    driver, laps led, share and where they finished (chronological; the
    page can also sort by share)."""
    out = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        laps = race.get("race_laps") or race.get("scheduled_laps") or 0
        if not laps:
            continue
        for row in race.get("results") or []:
            led = row.get("laps_led") or 0
            if led / laps > DOMINANT_RACE_SHARE:
                out.append({
                    "year": item["year"],
                    "race_number": item["race_number"],
                    "race_index": item["race_number"] - 1,
                    "race_name": race.get("race_name") or race.get("track"),
                    "driver": row.get("driver"),
                    "number": row.get("number"),
                    "number_colors": row.get("number_colors") or engine.get_number_colors_for_driver(row.get("driver")),
                    "number_colors_alt": row.get("number_colors_alt", False),
                    "laps_led": led,
                    "race_laps": laps,
                    "percent": round(100.0 * led / laps, 1),
                    "finish": row.get("position"),
                    "status": row.get("status") or "",
                })
    out.sort(key=lambda r: (r["year"], r["race_number"]))
    return out


def api_misc_pole_awards():
    """Each Cup season's pole leader(s) -- the driver(s) with the most poles
    -- newest first, with every pole that season (race by race) for the
    season's pop-up."""
    seasons = {}
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        pole = race.get("pole")
        if not pole or pole == "N/A":
            continue
        row = next((r for r in race.get("results") or [] if r.get("driver") == pole), {})
        number = row.get("number")
        seasons.setdefault(item["year"], []).append({
            "race_number": item["race_number"],
            "race_index": item["race_number"] - 1,
            "race_name": race.get("race_name") or race.get("track"),
            "track": race.get("track"),
            "driver": pole,
            "number": number,
            "number_colors": row.get("number_colors") or engine.get_number_colors_for_driver(pole),
            "team": row.get("team"),
        })
    out = []
    for year in sorted(seasons, reverse=True):
        poles = sorted(seasons[year], key=lambda p: p["race_number"])
        counts = {}
        for p in poles:
            counts[p["driver"]] = counts.get(p["driver"], 0) + 1
        most = max(counts.values())
        leaders = []
        for name in [d for d, c in counts.items() if c == most]:
            last = [p for p in poles if p["driver"] == name][-1]
            leaders.append({"driver": name, "number": last["number"], "number_colors": last["number_colors"], "team": last["team"]})
        out.append({"year": year, "poles": most, "races": len(poles), "leaders": leaders, "pole_list": poles,
                    "complete": year != engine.current_year})
    return out


def _misc_series_rows(rows, all_series):
    """Misc. Stats incident lists are Cup-only unless Show All Series is on;
    then every row says its series (series_label, series_key)."""
    out = []
    for row in rows:
        key = row.get("series")
        if key and not all_series:
            continue
        if all_series:
            row["series_key"] = key or "cup"
            row["series_label"] = engine.get_series_name(key) if key else engine.get_series_name("cup")
            row["series_rank"] = _series_rank(key)
        out.append(row)
    return out


def _series_rank(key):
    """Where a series sorts in lists (SERIES_DISPLAY_ORDER)."""
    order = engine.series_display_order()
    key = key or "cup"
    return order.index(key) if key in order else len(order)


def _lower_series_saved_races():
    """(year, series, race_index, result) for every other-series race kept:
    finished seasons' (the archive) and this season's."""
    for year in sorted(engine.lower_series_race_archive or {}):
        for key, races in (engine.lower_series_race_archive[year] or {}).items():
            for idx, race in enumerate(races or []):
                if race:
                    yield year, key, idx, race
    for key in engine.ALL_LOWER_SERIES_KEYS:
        for idx, race in enumerate(engine.lower_series_results_history_list(key) or []):
            if race:
                yield engine.current_year, key, idx, race


def api_misc_flips(all_series=False):
    races_by_key = _completed_races_by_year_and_number()
    rows = []
    for entry in engine.flip_database:
        row = dict(entry)
        if row.get("series"):
            rows.append(row)
            continue
        rows.append(_with_number(row, "", _driver_number_in_race(
            races_by_key, row.get("year"), row.get("race_number"), row.get("driver"))))
    return _misc_series_rows(rows, all_series)


def api_misc_photo_finishes(all_series=False):
    races_by_key = _completed_races_by_year_and_number()
    rows = []
    for entry in sorted(engine.photo_finish_database, key=lambda finish: finish.get("margin", 999)):
        row = dict(entry)
        if row.get("series"):
            rows.append(row)
            continue
        for role in ("winner", "runner_up", "third"):
            if row.get(role):
                _with_number(row, f"{role}_", _driver_number_in_race(
                    races_by_key, row.get("year"), row.get("race_number"), row[role]))
        rows.append(row)
    return _misc_series_rows(rows, all_series)


def api_misc_injury_history(all_series=False):
    rows = [dict(entry) for entry in engine.injury_history]
    for row in rows:
        if not row.get("number_colors"):
            row["number_colors"] = engine.get_historical_number_colors(row.get("number"))
    return _misc_series_rows(rows, all_series)


def api_misc_suspension_history(all_series=False):
    rows = [dict(entry) for entry in engine.suspension_history]
    for row in rows:
        if not row.get("number_colors"):
            row["number_colors"] = engine.get_historical_number_colors(row.get("number"))
    return _misc_series_rows(rows, all_series)


def api_misc_win_streaks():
    races = engine.get_completed_race_stream()
    streaks = []
    current_driver = None
    current_streak = []
    for item in races:
        winner = item["race"].get("winner")
        if not winner:
            continue
        if winner == current_driver:
            current_streak.append(item)
        else:
            if current_driver and len(current_streak) >= 2:
                streaks.append((current_driver, list(current_streak)))
            current_driver = winner
            current_streak = [item]
    if current_driver and len(current_streak) >= 2:
        streaks.append((current_driver, list(current_streak)))
    streaks.sort(key=lambda item: len(item[1]), reverse=True)

    rows = []
    for driver, streak in streaks:
        first, last = streak[0], streak[-1]
        # The number(s) he won with during the streak, in order.
        numbers = []
        for item in streak:
            race = item["race"]
            row = next((r for r in race.get("results", []) if r.get("driver") == driver), {})
            number = race.get("winner_number", row.get("number"))
            if number in (None, "", "?") or any(str(n["number"]) == str(number) for n in numbers):
                continue
            numbers.append({
                "number": number,
                "number_colors": race.get("winner_number_colors") or row.get("number_colors")
                or engine.get_historical_number_colors(number),
            })
        rows.append({
            "driver": driver,
            "numbers": numbers,
            "length": len(streak),
            "start_year": first["year"],
            "start_race_number": first["race_number"],
            "start_race_name": first["race"].get("race_name", first["race"].get("track", "Unknown")),
            "end_year": last["year"],
            "end_race_number": last["race_number"],
            "end_race_name": last["race"].get("race_name", last["race"].get("track", "Unknown")),
        })
    return rows


def api_misc_winless_streaks():
    races = engine.get_completed_race_stream()
    if not races:
        return []
    active_names = engine.get_active_driver_names()
    previous_winners = {item["race"].get("winner") for item in races if item["race"].get("winner")}
    eligible = [name for name in active_names if name in previous_winners]
    total_races = len(races)
    rows = []
    for driver_name in eligible:
        last_win_position = None
        last_win_item = None
        for position, item in enumerate(races, start=1):
            if item["race"].get("winner") == driver_name:
                last_win_position = position
                last_win_item = item
        if last_win_position is None:
            continue
        number = engine.get_driver_number(driver_name)
        rows.append({
            "driver": driver_name,
            # Active drivers: their current car.
            "number": number,
            "number_colors": engine.get_number_colors_for_driver(driver_name),
            "races_since_win": total_races - last_win_position,
            "last_win_year": last_win_item["year"],
            "last_win_race_number": last_win_item["race_number"],
            "last_win_race_name": last_win_item["race"].get(
                "race_name", last_win_item["race"].get("track", "Unknown")
            ),
        })
    rows.sort(key=lambda row: row["races_since_win"], reverse=True)
    return rows[:10]


def api_misc_transfer_history():
    years = sorted(set(engine.charter_transfer_history.keys()) | set(engine.manufacturer_change_history.keys()))
    return [
        {
            "year": year,
            "charter_transfers": engine.charter_transfer_history.get(year, []),
            "manufacturer_changes": engine.manufacturer_change_history.get(year, []),
        }
        for year in years
    ]


def api_misc_first_time_winners():
    races = engine.get_completed_race_stream()
    if not races:
        return []

    known_driver_names = set()
    known_driver_names.update(d.get("name") for d in engine.drivers if d.get("name"))
    known_driver_names.update(r.get("name") for r in engine.retired_drivers_history if r.get("name"))
    known_driver_names.update(engine.driver_yearly_stats.keys())
    known_driver_names.update(engine.career_stats.keys())
    for item in races:
        winner_name = item.get("race", {}).get("winner")
        if winner_name and winner_name != "N/A":
            known_driver_names.add(winner_name)

    known_win_totals = {
        name: engine.get_pre_2026_cup_stats(name).get("wins", 0) for name in known_driver_names
    }
    # Cumulative career starts entering each race, seeded from real pre-2026
    # career starts (same seeding pattern as known_win_totals above) then
    # incremented by one for every race a driver actually appears in --
    # so "this was their Nth career start" stays accurate across the whole
    # save, not just starts since some arbitrary tracking point.
    known_start_totals = {
        name: engine.get_pre_2026_cup_stats(name).get("starts", 0) for name in known_driver_names
    }

    first_time_winners = []
    for item in races:
        race = item.get("race", {})
        winner = race.get("winner")
        results = race.get("results", [])
        if not winner or winner == "N/A":
            for r in results:
                driver_name = r.get("driver")
                if driver_name:
                    known_start_totals[driver_name] = known_start_totals.get(driver_name, 0) + 1
            continue
        previous_wins = known_win_totals.get(winner, engine.get_pre_2026_cup_stats(winner).get("wins", 0))
        is_first_time_winner = race.get("first_time_winner")
        if is_first_time_winner is None:
            is_first_time_winner = previous_wins == 0
        winner_start_number = known_start_totals.get(winner, 0) + 1
        if is_first_time_winner:
            winner_result = next(
                (r for r in results if r.get("driver") == winner), {}
            )
            first_time_winners.append({
                "driver": winner,
                "number": race.get("winner_number", winner_result.get("number", "?")),
                "number_colors": race.get("winner_number_colors"),
                "team": winner_result.get("team", engine.get_driver_team_name(winner)),
                "year": item.get("year", "?"),
                "race_number": item.get("race_number", race.get("race_number", "?")),
                "race_name": race.get("race_name", race.get("track", "Unknown")),
                "track": race.get("track", "Unknown"),
                "start_number": winner_start_number,
            })
        known_win_totals[winner] = previous_wins + 1
        for r in results:
            driver_name = r.get("driver")
            if driver_name:
                known_start_totals[driver_name] = known_start_totals.get(driver_name, 0) + 1
    return first_time_winners


def api_misc_grand_slams():
    """A 'Grand Slam' weekend: the same driver wins the pole, both stages
    and the race, leads the most laps and turns the fastest lap. Scans every completed race across every season
    via get_completed_race_stream() -- pole/stage_1_winner/stage_2_winner/
    winner are all saved on every race result (build_saved_race_result()),
    so this is a simple exact-match scan, no separate tracking needed."""
    races = engine.get_completed_race_stream()
    if not races:
        return []

    grand_slams = []
    for item in races:
        race = item.get("race", {})
        winner = race.get("winner")
        pole = race.get("pole")
        stage_1_winner = race.get("stage_1_winner")
        stage_2_winner = race.get("stage_2_winner")
        if not winner or winner in (None, "N/A"):
            continue
        if not (winner == pole == stage_1_winner == stage_2_winner):
            continue
        if race.get("stage_3_winner") not in (None, "N/A", winner):
            continue  # the World 600's third stage too
        winner_result = next(
            (r for r in race.get("results", []) if r.get("driver") == winner), {}
        )
        # ...and led the most laps (no one led more) and turned the fastest lap.
        most_led = max((r.get("laps_led") or 0 for r in race.get("results", [])), default=0)
        if not most_led or (winner_result.get("laps_led") or 0) < most_led:
            continue
        fastest = (race.get("fastest_lap") or {}).get("driver") or next(
            (r.get("driver") for r in race.get("results", []) if r.get("fastest_lap")), None)
        if fastest != winner:
            continue
        grand_slams.append({
            "driver": winner,
            "number": race.get("winner_number", winner_result.get("number", "?")),
            "number_colors": race.get("winner_number_colors"),
            "team": winner_result.get("team", engine.get_driver_team_name(winner)),
            "year": item.get("year", "?"),
            "race_number": item.get("race_number", race.get("race_number", "?")),
            "race_name": race.get("race_name", race.get("track", "Unknown")),
            "track": race.get("track", "Unknown"),
        })
    return grand_slams


WEEKEND_SWEEP_SERIES = (("cup", "Cup"), ("national", "National"), ("truck", "Truck"), ("arca", "ARCA"))


def _weekend_sweep_series():
    """Every series, in display order, as (key, short label)."""
    out = [("cup", "Cup")]
    for key in engine.ALL_LOWER_SERIES_KEYS:
        label = dict(WEEKEND_SWEEP_SERIES).get(key) or engine.get_series_name(key)
        if label.endswith(" Series") and label != "W Series":
            label = label[:-len(" Series")]
        out.append((key, label))
    return out


def _sweep_week(series_key, year, race_index):
    """The Cup week (0-based) a race ran in: the same index for the
    weekly series; an International/Commissioner series' race is a slot in
    its own schedule, so look up that slot's week."""
    if series_key in (engine.extra_series_defs or {}):
        plan = engine._extra_state(series_key)["plans"].get(year) or []
        if 0 <= race_index < len(plan):
            return plan[race_index].get("week")
        return None
    return race_index


def api_misc_weekend_sweeps():
    """Every weekend where one driver won races in two or more series --
    any of Cup, National, Truck, ARCA, EV, W, Senior, Junior, IROC, the
    International and Commissioner-made series run that same Cup week --
    oldest first. Cup winners come from each season's saved race
    results (get_completed_race_stream()), National/Truck winners from
    lower_series_win_history plus this season's results. One row per
    sweep, with the series won listed in Cup / National / Truck / ARCA order and
    the car number for each of those wins in the same order."""
    wins = {}   # (year, race_index) -> {series_key: win dict}
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        winner = race.get("winner")
        if not winner or winner == "N/A":
            continue
        race_index = (item.get("race_number") or race.get("race_number") or 1) - 1
        wins.setdefault((item["year"], race_index), {})["cup"] = {
            "driver": winner,
            "number": race.get("winner_number"),
            "number_colors": race.get("winner_number_colors") or engine.get_historical_number_colors(race.get("winner_number")),
            "track": race.get("track"),
            "race_name": race.get("race_name"),
        }

    def lower_number(series_key, year, driver):
        standings = engine.lower_series_standings_dict(series_key)
        row = (standings.get(year) or {}).get(driver) or {}
        return row.get("number"), row.get("number_colors")

    for year, year_wins in engine.lower_series_win_history.items():
        for w in year_wins:
            week = _sweep_week(w["series"], year, w["race_index"])
            if week is None:
                continue
            number, colors = w.get("number"), w.get("number_colors")
            if number in (None, ""):
                number, colors = lower_number(w["series"], year, w["driver"])
            entry = wins.setdefault((year, week), {})
            if w["series"] in entry:
                continue  # a two-race weekend: its first win counts
            entry[w["series"]] = {
                "driver": w["driver"], "number": number,
                "number_colors": colors or engine.get_lower_series_fallback_colors(number, w["driver"]),
                "track": w.get("track"),
            }
    # This season's results too (covers a save from before the permanent
    # win record existed).
    for series_key in engine.ALL_LOWER_SERIES_KEYS:
        try:
            history = engine.lower_series_results_history_list(series_key)
        except Exception:
            continue
        for race_index, result in enumerate(history or []):
            if not result or not result.get("results"):
                continue
            top = result["results"][0]
            year = result.get("year", engine.current_year)
            week = _sweep_week(series_key, year, race_index)
            if week is None:
                continue
            key = (year, week)
            wins.setdefault(key, {}).setdefault(series_key, {
                "driver": top["driver"], "number": top.get("number"),
                "number_colors": top.get("number_colors"), "track": result.get("track"),
            })

    rows = []
    sweep_series = _weekend_sweep_series()
    for (year, race_index), by_series in wins.items():
        by_driver = {}
        for series_key, label in sweep_series:
            win = by_series.get(series_key)
            if win:
                by_driver.setdefault(win["driver"], []).append((series_key, label, win))
        for driver, won in by_driver.items():
            if len(won) < 2:
                continue
            track = next((w.get("track") for key, _, w in won if key == "cup" and w.get("track")), None) or won[0][2].get("track")
            rows.append({
                "driver": driver,
                "year": year,
                "week": race_index + 1,
                "track": track or "Unknown",
                "series": [label for _, label, _ in won],
                "numbers": [{"series": label, "number": w.get("number"), "number_colors": w.get("number_colors")} for _, label, w in won],
                "series_count": len(won),
            })
    rows.sort(key=lambda r: (r["year"], r["week"], r["driver"]))
    return rows


def _race_row_colors(row):
    return row.get("number_colors") or engine.get_historical_number_colors(row.get("number"))


def _season_chase_setup(year, races):
    """(format, chase field in seed order, regular-season race count) for a
    season, or (None, [], None) if it had no Chase. The current season
    reads the live Chase field; completed seasons read standings_history."""
    settings = engine.owner_chase_settings_history.get(year)
    if year == engine.current_year and year not in engine.race_winner_history:
        if not engine.chase_active:
            return None, [], None
        field = list(engine.chase_field)
    else:
        entries = [e for e in (engine.standings_history.get(year) or []) if e.get("made_chase")]
        entries.sort(key=lambda e: e.get("regular_season_position") or 999)
        field = [e.get("driver") for e in entries]
        if not field:
            return None, [], None
    fmt = (settings or {}).get("format") or ("playoffs" if engine.championship_format == "playoffs" else "chase")
    reg = (settings or {}).get("regular_season_races") or engine.REGULAR_SEASON_RACES
    return fmt, field, reg


def _rebuild_points_leaders(year, races):
    """Points leader after each race of a season, rebuilt from the saved
    results (for races saved before the leader itself was recorded): race
    points, Daytona Duel points where the race kept them, post-race points
    penalties, and the Chase reset / Playoffs round reseeds, ranked with the
    standings' tiebreakers (wins, average finish, top 5s, top 10s)."""
    fmt, field, reg = _season_chase_setup(year, races)
    stored_seeds = list((engine.owner_chase_settings_history.get(year) or {}).get("seed_points") or [])
    def seed_table(n):
        return stored_seeds[:n] if len(stored_seeds) >= n else engine.build_seed_points_table(n)
    points, wins, top5, top10, fin, starts = {}, {}, {}, {}, {}, {}
    alive, playoff_round = list(field), 1
    chase_races = max(1, len(races) - (reg or 0))
    leaders = []

    def ranked(names):
        return sorted(names, key=lambda d: (
            -points.get(d, 0), -wins.get(d, 0),
            (fin[d] / starts[d]) if starts.get(d) else 999.0,
            -top5.get(d, 0), -top10.get(d, 0), d))

    for idx, race in enumerate(races):
        if not race:
            leaders.append(None)
            continue
        for r in race.get("results", []):
            d = r.get("driver")
            pos = r.get("position")
            race_points = r.get("race_points", 0) or 0
            points[d] = points.get(d, 0) + race_points
            if idx == 0 and "owner_points" in r and race_points > 0:
                points[d] += max(0, (r.get("owner_points") or 0) - race_points)  # Duel points
            if isinstance(pos, int):
                starts[d] = starts.get(d, 0) + 1
                fin[d] = fin.get(d, 0) + pos
                wins[d] = wins.get(d, 0) + (pos == 1)
                top5[d] = top5.get(d, 0) + (pos <= 5)
                top10[d] = top10.get(d, 0) + (pos <= 10)
        for dq in race.get("disqualifications") or []:
            if dq.get("points_penalty"):
                points[dq.get("driver")] = points.get(dq.get("driver"), 0) - dq["points_penalty"]
        if fmt == "playoffs" and reg is not None and idx >= reg and playoff_round < 4:
            r1, r2, r3, _ = _owner_playoff_boundaries(chase_races)
            if idx - reg == {1: r1, 2: r2, 3: r3}[playoff_round]:
                target = max(4, round(len(field) * {1: 0.75, 2: 0.5, 3: 0.25}[playoff_round]))
                alive = ranked(alive)[:target]
                playoff_round += 1
                if playoff_round < 4:
                    for seed_points, d in zip(seed_table(len(alive)), alive):
                        points[d] = seed_points
        if fmt == "playoffs" and playoff_round == 4 and idx == len(races) - 1:
            finish = [r.get("driver") for r in race.get("results", []) if r.get("driver") in alive]
            if finish:
                points[finish[0]] = max((v for k, v in points.items() if k != finish[0]), default=0) + 1000
        leader = ranked([d for d in points if starts.get(d)])[0] if starts else None
        leaders.append({"driver": leader, "points": points.get(leader)} if leader else None)
        if fmt and reg is not None and idx == reg - 1:
            # Chase reset happens after this race's leader is decided.
            for seed_points, d in zip(seed_table(len(field)), field):
                points[d] = seed_points
    return leaders


def api_misc_points_leaders():
    """Misc. Stats -> Points Leaders: for every season, each driver who led
    the Cup standings after at least one race, and which races."""
    seasons = {year: engine.race_winner_history.get(year) or [] for year in engine.race_winner_history}
    if engine.current_year not in seasons and any(engine.race_history):
        seasons[engine.current_year] = engine.race_history
    out = []
    for year in sorted(seasons):
        races = seasons[year]
        rebuilt = None
        drivers = {}
        last_index = max((i for i, r in enumerate(races) if r), default=None)
        for idx, race in enumerate(races):
            if not race:
                continue
            leader = race.get("points_leader")
            if leader is None:
                if rebuilt is None:
                    rebuilt = _rebuild_points_leaders(year, races)
                leader = rebuilt[idx]
            if not leader or not leader.get("driver"):
                continue
            name = leader["driver"]
            row = next((r for r in race.get("results", []) if r.get("driver") == name), {})
            entry = drivers.setdefault(name, {
                "driver": name, "races": [], "number": None, "number_colors": None, "first_race": idx + 1,
            })
            entry["races"].append({"race_number": idx + 1, "race_name": race.get("race_name") or race.get("track")})
            if row:
                entry["number"] = row.get("number")
                entry["number_colors"] = _race_row_colors(row)
            entry["led_after_last_race"] = idx == last_index
        if not drivers:
            continue
        leaders = sorted(drivers.values(), key=lambda e: e["first_race"])
        for e in leaders:
            e["races_led"] = len(e["races"])
            e.setdefault("led_after_last_race", False)
        out.append({
            "year": year,
            "in_progress": year == engine.current_year and year not in engine.race_winner_history,
            "races_run": sum(1 for r in races if r),
            "leaders": leaders,
        })
    return out


def _driver_career_totals(name):
    total = engine.career_stats.get(name)
    if not total:
        for retired in engine.retired_drivers_history:
            if retired.get("name") == name:
                total = retired.get("stats", {})
                break
    return total or {}


def api_misc_crown_jewels():
    """Misc. Stats -> Crown Jewels: drivers who've won every crown jewel
    (real-world history + this league; a 1970-1993 Talladega 500 counts as
    one), and active drivers one crown jewel away."""
    races = list(engine.crown_jewel_race_names)
    wins = engine.get_crown_jewel_wins_by_driver()
    active = {d.get("name") for d in engine.drivers}
    known = set(engine.career_stats) | set(engine.driver_yearly_stats) | {r.get("name") for r in engine.retired_drivers_history} | active
    complete, one_away = [], []
    for driver, by_race in wins.items():
        status = engine.get_driver_crown_jewel_status(by_race)
        won = [{"race": race, "years": years, "label": f"{engine.format_year_list(years)} {race}"} for race, years in status["won"]]
        if status["needed"] and status["count"] >= status["needed"]:
            complete.append({"driver": driver, "year": status["completed_year"], "won": won, "linkable": driver in known})
        elif status["needed"] >= 2 and status["count"] == status["needed"] - 1 and driver in active:
            number, colors = engine.get_display_number_and_colors(driver)
            one_away.append({
                "driver": driver, "won": won, "missing": status["missing"], "linkable": True,
                "number": number if engine.has_car_number(number) else None,
                "number_colors": colors if engine.has_car_number(number) else None,
            })
    complete.sort(key=lambda r: (r["year"] or 0, r["driver"]))
    one_away.sort(key=lambda r: r["driver"])
    return {"races": races, "complete": complete, "one_away": one_away}


RAZZIE_MIN_STARTS_FOR_AVG = 100


def api_misc_razzies():
    """Misc. Stats -> Razzies: all-time top-10 lists of dubious Cup Series
    distinctions, from every driver's career totals (active and retired,
    including pre-2026 careers)."""
    from collections import Counter
    careers = {}
    for name, stats in (engine.career_stats or {}).items():
        careers[name] = stats or {}
    for retired in engine.retired_drivers_history:
        name = retired.get("name")
        if name and name not in careers:
            careers[name] = retired.get("stats", {}) or {}

    runner_up = Counter()
    for year, entries in (engine.standings_history or {}).items():
        if entries and len(entries) > 1 and entries[1].get("driver"):
            runner_up[entries[1]["driver"]] += 1
    dq_count = Counter(r.get("driver") for r in api_misc_disqualifications() if r.get("driver"))

    def g(stats, key):
        return stats.get(key, 0) or 0

    def avg_finish(stats):
        n = stats.get("avg_finish_starts", 0) or 0
        return round(stats.get("finish_total", 0) / n, 1) if n else None

    def top10(title, label, value_fn, keep_fn=lambda n, st: True):
        rows = []
        for name, st in careers.items():
            value = value_fn(name, st)
            if value is None or not keep_fn(name, st):
                continue
            if value <= 0:
                continue
            rows.append((name, value, st))
        rows.sort(key=lambda r: (-r[1], -g(r[2], "starts"), r[0]))
        out = []
        for name, value, st in rows[:10]:
            number, colors = engine.get_display_number_and_colors(name)
            out.append({
                "driver": name, "value": value,
                "number": number if engine.has_car_number(number) else None,
                "number_colors": colors if engine.has_car_number(number) else None,
                "starts": g(st, "starts"),
            })
        return {"title": title, "label": label, "rows": out}

    no_win = lambda n, st: g(st, "wins") == 0
    no_title = lambda n, st: g(st, "championships") == 0
    return [
        top10("Most Starts Without a Win", "Starts", lambda n, st: g(st, "starts"), no_win),
        top10("Most Wins Without a Title", "Wins", lambda n, st: g(st, "wins"), no_title),
        top10("Most DNQ's", "DNQs", lambda n, st: g(st, "dnqs")),
        top10("Most Top 5s Without a Win", "Top 5s", lambda n, st: g(st, "top5"), no_win),
        top10("Most Laps Led Without a Win", "Laps Led", lambda n, st: g(st, "laps_led"), no_win),
        top10("Most Starts Without a Top 10", "Starts", lambda n, st: g(st, "starts"), lambda n, st: g(st, "top10") == 0),
        top10("Most Runner-Up Points Finishes Without a Title", "Runner-Ups", lambda n, st: runner_up.get(n, 0), no_title),
        top10("Most Disqualifications", "DQs", lambda n, st: dq_count.get(n, 0)),
        top10(f"Worst Career Average Finish (min. {RAZZIE_MIN_STARTS_FOR_AVG} starts)", "Avg Fin", lambda n, st: avg_finish(st),
              lambda n, st: (st.get("avg_finish_starts", 0) or 0) >= RAZZIE_MIN_STARTS_FOR_AVG),
    ]


def api_misc_rookie_classes():
    """Misc. Stats -> Rookie Classes: every season's Cup rookie class (from
    the rookie flag on each season's stats row; the season in progress uses
    the live rookie check) with each member's Cup career stats and the
    class totals. A driver belongs to the first season he or she was a
    rookie. class_rank: 1 = greatest class (most championships, then wins,
    then top 5s, then top 10s); the season in progress is unranked."""
    first_rookie_year = {}
    season_info = {}
    for name, yearly in (engine.driver_yearly_stats or {}).items():
        for year, row in (yearly or {}).items():
            try:
                year = int(year)
            except (TypeError, ValueError):
                continue
            if row.get("rookie") and (name not in first_rookie_year or year < first_rookie_year[name]):
                first_rookie_year[name] = year
                season_info[name] = row
    current = engine.current_year
    for name in engine.get_full_time_driver_names():
        if name in first_rookie_year:
            continue
        if engine.season_stats.get(name, {}).get("starts", 0) > 0 and engine.is_rookie_driver(name):
            team, number, colors = engine.get_driver_season_team_and_number(name)
            first_rookie_year[name] = current
            season_info[name] = {"team": team, "number": number, "number_colors": colors}

    classes = {}
    for name, year in first_rookie_year.items():
        t = _driver_career_totals(name)
        info = season_info.get(name) or {}
        starts = t.get("starts", 0) or 0
        avg_starts = t.get("avg_finish_starts", starts) or 0
        number = info.get("number")
        classes.setdefault(year, []).append({
            "driver": name,
            "team": info.get("team"),
            "number": number,
            "number_colors": info.get("number_colors") or (engine.get_historical_number_colors(number) if number else None),
            "starts": starts,
            "wins": t.get("wins", 0) or 0,
            "top5": t.get("top5", 0) or 0,
            "top10": t.get("top10", 0) or 0,
            "championships": t.get("championships", 0) or 0,
            "avg_finish": round(t.get("finish_total", 0) / avg_starts, 1) if avg_starts else None,
        })
    out = []
    for year, drivers in classes.items():
        drivers.sort(key=lambda d: (-d["championships"], -d["wins"], -d["top5"], -d["top10"], d["driver"]))
        totals = {k: sum(d[k] for d in drivers) for k in ("starts", "wins", "top5", "top10", "championships")}
        out.append({"year": year, "in_progress": year == current, "size": len(drivers), "totals": totals, "drivers": drivers})
    # The season in progress isn't ranked -- its rookies have barely raced.
    for c in out:
        c["class_rank"] = None
    ranked = sorted([c for c in out if not c["in_progress"]], key=lambda c: (-c["totals"]["championships"], -c["totals"]["wins"],
                                        -c["totals"]["top5"], -c["totals"]["top10"], c["year"]))
    for i, c in enumerate(ranked, start=1):
        c["class_rank"] = i
    out.sort(key=lambda c: c["year"])
    return out


_SCHEDULE_CHANGE_NO_CHANGE = "No major schedule changes were announced for next season."


def api_misc_schedule_changes():
    """Misc. Stats -> Schedule Changes: every offseason's schedule changes,
    listed under the season they took effect. Changes announced after the
    2026 season are filed under 2027."""
    out = []
    for year, changes in (engine.schedule_change_history or {}).items():
        try:
            announced = int(year)
        except (TypeError, ValueError):
            continue
        items = []
        for text in changes or []:
            text = str(text).strip()
            if not text or text == _SCHEDULE_CHANGE_NO_CHANGE:
                continue
            kind, sep, detail = text.partition(": ")
            if not sep:
                kind, detail = "", text
            items.append({"kind": kind, "detail": detail})
        out.append({"year": announced + 1, "announced_after": announced, "changes": items})
    out.sort(key=lambda r: r["year"])
    return out


def api_misc_disqualifications(all_series=False):
    """Every Cup Series car disqualified in post-race inspection, oldest
    first. A team-wide DQ is one row per car with type "Team". all_series:
    the other series' too (series_label on every row)."""
    rows = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        dqs = race.get("disqualifications") or []
        if not dqs:
            continue
        by_driver = {r.get("driver"): r for r in race.get("results", [])}
        for dq in dqs:
            result_row = by_driver.get(dq.get("driver")) or {}
            rows.append({
                "year": item["year"],
                "race_number": item["race_number"],
                "race": race.get("race_name") or race.get("track"),
                "track": race.get("track"),
                "driver": dq.get("driver"),
                "number": dq.get("number"),
                "number_colors": _race_row_colors(result_row) if result_row else engine.get_historical_number_colors(dq.get("number")),
                "team": dq.get("team"),
                "finished": dq.get("finished"),
                "type": dq.get("type", "Single car"),
                "points_penalty": dq.get("points_penalty", 0) or 0,
                "won_race": dq.get("finished") == 1,
            })
    if all_series:
        for year, key, idx, race in _lower_series_saved_races():
            if not race.get("disqualifications"):
                continue
            race = engine.unpack_race_events(race)
            by_driver = {r.get("driver"): r for r in race.get("full_results") or race.get("results") or []}
            for dq in race.get("disqualifications") or []:
                result_row = by_driver.get(dq.get("driver")) or {}
                rows.append({
                    "year": year, "race_number": idx + 1, "series": key, "week": race.get("week", idx),
                    "race": race.get("race_name") or race.get("track"), "track": race.get("track"),
                    "driver": dq.get("driver"), "number": dq.get("number"),
                    "number_colors": result_row.get("number_colors") or engine.get_historical_number_colors(dq.get("number")),
                    "team": dq.get("team"), "finished": dq.get("finished"), "type": dq.get("type", "Single car"),
                    "points_penalty": dq.get("points_penalty", 0) or 0, "won_race": dq.get("finished") == 1,
                })
    return _misc_series_rows(rows, all_series)


# --- Six Degrees: the shortest chain between any two Cup drivers --------------

def _degree_links():
    """{driver: {other: link}} for every way two Cup drivers are tied: family,
    a fight, teammates, one taking over the other's ride, or finishing 1-2 in
    a race (a weaker tie: it's only used when it shortens the chain by more
    than a little). And {driver: [seasons]}."""
    links, seasons, mates, rides = {}, {}, {}, {}

    def tie(a, b, kind, cost, **info):
        if not a or not b or a == b or a not in seasons or b not in seasons:
            return
        old = links.setdefault(a, {}).get(b)
        if old and (old["cost"], old["rank"]) <= (cost, DEGREE_KINDS.index(kind)):
            return
        link = {"kind": kind, "cost": cost, "rank": DEGREE_KINDS.index(kind), **info}
        links[a][b] = link
        links.setdefault(b, {})[a] = link

    by_team, by_car = {}, {}

    def ran(name, year, team, number):
        seasons.setdefault(name, []).append(year)
        if team and team not in ("Free Agent", "None", "N/A", "??"):
            by_team.setdefault((year, team), set()).add(name)
            if number not in (None, ""):
                by_car.setdefault((team, str(number)), {}).setdefault(year, []).append(name)

    for name, years in engine.driver_yearly_stats.items():
        for year, row in (years or {}).items():
            if isinstance(row, dict) and row.get("starts", 0) >= 3 and int(year) < engine.current_year:
                ran(name, int(year), row.get("team"), row.get("number"))
    for team_data in engine.teams:
        for seat in [] if team_data.get("closed") else team_data.get("seats", []):
            if seat.get("driver") and engine.is_full_time_seat(seat):
                ran(seat["driver"], engine.current_year, team_data.get("name"), seat.get("number"))
    for (year, team), names in by_team.items():
        for a in names:
            for b in names:
                if a < b:
                    mates.setdefault((a, b), {}).setdefault(team, []).append(year)
    for (team, number), years in by_car.items():
        for year, after in years.items():
            for a in years.get(year - 1) or []:
                for b in after:
                    if a not in after and b not in years[year - 1]:
                        rides.setdefault((a, b), (team, number, year))
    lookup = engine.family_links_lookup()
    for name in list(seasons):
        father, _sons, brothers = lookup(name)
        if father:
            tie(name, father, "family", 10, child=name, parent=father)
        for other in brothers:
            tie(name, other, "family", 10)
    for fight in api_misc_post_race_fights():
        names = [c["driver"] for c in fight["drivers"]]
        if len(names) == 2:
            tie(*names, "fight", 10, year=fight["year"], race=fight["race"])
    for (a, b), teams_shared in mates.items():
        team, years = max(teams_shared.items(), key=lambda kv: (len(kv[1]), max(kv[1])))
        tie(a, b, "teammates", 10, team=team, years=sorted(years))
    for (a, b), (team, number, year) in rides.items():
        tie(a, b, "ride", 10, team=team, number=number, year=year, before=a, after=b)
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        top = [r.get("driver") for r in (race.get("results") or [])[:2]]
        if len(top) == 2:
            tie(*top, "one_two", 14, year=item["year"], race=race.get("race_name") or race.get("track"), winner=top[0])
    return links, seasons


DEGREE_KINDS = ["family", "fight", "teammates", "ride", "one_two"]


def _year_spans(years):
    spans = []
    for y in sorted(set(years)):
        if spans and spans[-1][1] == y - 1:
            spans[-1][1] = y
        else:
            spans.append([y, y])
    return ", ".join(str(a) if a == b else f"{a}\u2013{b}" for a, b in spans)


def _degree_text(link, a, b):
    """How a (above) is tied to b (below) in the chain."""
    kind = link["kind"]
    if kind == "family":
        if link.get("child"):
            child = link["child"]
            word = "daughter" if engine.get_driver_gender(child) == "female" else "son"
            return f"{child} is {link['parent']}'s {word}"
        both = {engine.get_driver_gender(a), engine.get_driver_gender(b)}
        return "Sisters" if both == {"female"} else "Brothers" if both == {"male"} else "Brother and sister"
    if kind == "fight":
        return f"After the {link['year']} {link['race']}"
    if kind == "teammates":
        return f"At {link['team']}, {_year_spans(link['years'])}"
    if kind == "ride":
        return f"{link['after']} took over {link['before']}'s #{link['number']} at {link['team']} in {link['year']}"
    loser = b if link["winner"] == a else a
    return f"{link['winner']} beat {loser} for the win in the {link['year']} {link['race']}"


def api_misc_six_degrees(first=None, second=None):
    """The shortest chain between two Cup drivers. Without names: the drivers
    to pick from, and a chain between two from far apart to start with."""
    import heapq
    links, seasons = _degree_links()
    names = sorted(seasons)
    if len(names) < 2:
        return {"drivers": [], "chain": None}
    find = {n.lower(): n for n in names}
    asked = first or second
    if asked:
        missing = [x for x in (first, second) if (x or "").strip().lower() not in find]
        if missing:
            return {"drivers": names, "chain": None,
                    "message": f"{missing[0]} hasn't raced in the Cup Series in this league." if (missing[0] or "").strip() else "Pick two drivers."}
        first, second = find[first.strip().lower()], find[second.strip().lower()]
    else:
        rng = random.Random()
        order = sorted(names, key=lambda n: (min(seasons[n]), n))
        edge = max(1, len(order) // 5)
        first, second = rng.choice(order[:edge]), rng.choice(order[-edge:])
        while second == first:
            second = rng.choice(order)
    dist, back, steps = {first: 0}, {}, {first: 0}
    queue = [(0, first)]
    while queue:
        d, at = heapq.heappop(queue)
        if d > dist[at]:
            continue
        for other, link in links.get(at, {}).items():
            nd = d + link["cost"]
            if nd < dist.get(other, 1 << 30):
                dist[other], back[other], steps[other] = nd, at, steps[at] + 1
                heapq.heappush(queue, (nd, other))
    others = [n for n in steps if n != first]
    if not asked and second not in dist and others:
        second = random.choice(others)   # (surprises can always be linked)
    far = max(others, key=lambda n: (steps[n], n)) if others else None
    out = {"drivers": names, "first": first, "second": second, "chain": None,
           "reach": {"within": sum(steps[n] <= 6 for n in others), "total": len(names) - 1,
                     "average": round(sum(steps[n] for n in others) / len(others), 1) if others else None,
                     "farthest": far, "farthest_steps": steps.get(far)}}
    if second not in dist:
        out["message"] = f"There's nothing linking {first} and {second} yet. Give the league a little time."
        return out
    path = [second]
    while path[-1] != first:
        path.append(back[path[-1]])
    path.reverse()
    chain = []
    for i, name in enumerate(path):
        number, colors = engine.get_display_number_and_colors(name)
        stats = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
        link = links[name][path[i + 1]] if i + 1 < len(path) else None
        chain.append({"name": name, "number": number, "number_colors": colors, "years": _year_spans(seasons[name]) if len(_year_spans(seasons[name])) < 14
                      else f"{min(seasons[name])}\u2013{max(seasons[name])}",
                      "wins": stats.get("wins", 0), "titles": stats.get("championships", 0),
                      "link": {"kind": link["kind"], "text": _degree_text(link, name, path[i + 1])} if link else None})
    out["chain"] = chain
    return out


def api_misc_post_race_fights(all_series=False):
    """Every post-race fight on pit road (the FIGHT line in a Cup race's
    Race Events), oldest first. Only races run since fights were added
    have them."""
    rows = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        fights = race.get("fight_events") if race.get("race_events_z") else \
            [ev for ev in race.get("race_events") or [] if ev.get("tag") == "Fight"]
        fights = fights or []
        if not fights:
            continue
        by_driver = {r.get("driver"): r for r in race.get("results", [])}
        for ev in fights:
            names = ev.get("drivers") or ([ev["driver"]] if ev.get("driver") else [])
            cars = []
            for name in names:
                row = by_driver.get(name) or {}
                cars.append({
                    "driver": name,
                    "number": row.get("number"),
                    "number_colors": _race_row_colors(row) if row else None,
                    "team": row.get("team"),
                })
            rows.append({
                "year": item["year"],
                "race_number": item["race_number"],
                "race": race.get("race_name") or race.get("track"),
                "drivers": cars,
                "text": ev.get("text", ""),
            })
    if all_series:
        for year, key, idx, race in _lower_series_saved_races():
            if not race.get("fights"):
                continue
            race = engine.unpack_race_events(race)
            by_driver = {r.get("driver"): r for r in race.get("full_results") or race.get("results") or []}
            for fight in race.get("fights") or []:
                cars = [{"driver": name, "number": (by_driver.get(name) or {}).get("number"),
                         "number_colors": (by_driver.get(name) or {}).get("number_colors"), "team": None}
                        for name in fight.get("drivers") or []]
                rows.append({"year": year, "race_number": idx + 1, "series": key, "week": race.get("week", idx),
                             "race": race.get("race_name") or race.get("track"), "drivers": cars,
                             "text": fight.get("text", "")})
    return _misc_series_rows(rows, all_series)


def api_rivalries():
    """NASCAR News -> Rivalries."""
    from . import rivalries
    return rivalries.page()


def api_rivalry(pair_id):
    """One rivalry: its heat over the years, head to head, and how it got here."""
    from . import rivalries
    pair = next((p for p in rivalries.data()["pairs"] if p["id"] == pair_id), None)
    if not pair:
        return None
    first = pair["from"][0]

    def orders():
        for item in engine.get_completed_race_stream():
            if item["year"] >= first:
                yield [r.get("driver") for r in (item.get("race") or {}).get("results") or []]
        for year, _key, _idx, race in _lower_series_saved_races():
            if year >= first:
                yield [r.get("driver") for r in race.get("full_results") or race.get("results") or []]
    return rivalries.story(pair_id, orders())


def api_misc_one_two_finishes():
    """Cup races where one team took the top two (1-2) or top three (1-2-3)
    spots, oldest first. A 1-2-3 is listed only under 1-2-3 finishes."""
    one_two_three, one_two = [], []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        results = race.get("results") or []
        if len(results) < 2:
            continue
        team_name = results[0].get("team")
        if not team_name or team_name in ("N/A", "Free Agent") or results[1].get("team") != team_name:
            continue
        def place(row):
            return {"driver": row.get("driver"), "number": row.get("number"), "number_colors": _race_row_colors(row)}
        row = {
            "year": item["year"],
            "race_number": item["race_number"],
            "race": race.get("race_name") or race.get("track"),
            "track": race.get("track"),
            "team": team_name,
            "first": place(results[0]),
            "second": place(results[1]),
        }
        if len(results) >= 3 and results[2].get("team") == team_name:
            row["third"] = place(results[2])
            one_two_three.append(row)
        else:
            one_two.append(row)
    return {"one_two_three": one_two_three, "one_two": one_two}


def api_misc_female_drivers():
    """Every female driver who's ever raced in the Cup Series in this
    save -- active or retired -- with career stats, sorted by wins
    (most first). Prospects who haven't been promoted to Cup yet are
    left out since they have no career stats to show; get_driver_gender()
    already looks at prospects too, so a female prospect who's since been
    promoted or retired is still correctly picked up via the drivers/
    retired_drivers_history checks below."""
    names = {d.get("name") for d in engine.drivers} | {r.get("name") for r in engine.retired_drivers_history}
    names.discard(None)

    female = [name for name in names if engine.get_driver_gender(name) == "female"]
    # Poles aren't part of career_stats, so count them from every completed
    # Cup race on record in this league.
    poles = {}
    if female:
        female_set = set(female)
        for item in engine.get_completed_race_stream():
            pole = item["race"].get("pole")
            if pole in female_set:
                poles[pole] = poles.get(pole, 0) + 1

    rows = []
    for name in female:
        # career_stats is popped the moment a driver retires -- their stats
        # get moved into retired_drivers_history instead (see e.g.
        # add_retired_driver_record()), so a retired driver needs that
        # fallback or they'd show up as all zeros. Same pattern
        # api_driver_lookup()/api_misc_families() already use.
        stats = engine.career_stats.get(name)
        is_active = engine.get_driver_data(name) is not None
        if not stats:
            for retired in engine.retired_drivers_history:
                if retired.get("name") == name:
                    stats = retired.get("stats", {})
                    break
        stats = stats or {}
        number, number_colors = engine.get_display_number_and_colors(name)
        rows.append({
            "name": name,
            "number": number,
            "number_colors": number_colors,
            "team": engine.get_driver_team_name(name) if is_active else "Retired",
            "wins": stats.get("wins", 0),
            "top5": stats.get("top5", 0),
            "top10": stats.get("top10", 0),
            "starts": stats.get("starts", 0),
            "poles": poles.get(name, 0),
            "championships": stats.get("championships", 0),
            "is_active": is_active,
        })

    rows.sort(key=lambda r: (-r["wins"], -r["top5"], -r["starts"], r["name"]))
    return rows


def api_misc_families():
    """Every family with 2+ traceable members (father/brothers/son links --
    see get_all_family_units()), each member's own career stats, plus the
    family's combined totals. Sorted by combined wins, most accomplished
    racing family first."""
    families = engine.get_all_family_units()
    result = []
    for members in families:
        member_rows = []
        totals = {"wins": 0, "top5": 0, "top10": 0, "starts": 0, "championships": 0}
        for name in sorted(members):
            # career_stats is popped the moment a driver retires -- their
            # stats get moved into retired_drivers_history instead (see
            # e.g. add_retired_driver_record()), so a retired family
            # member needs that fallback or they'd show up as all zeros.
            # Same pattern api_driver_lookup() already uses.
            stats = engine.career_stats.get(name)
            if not stats:
                stats = (engine.retired_record_of(name) or {}).get("stats", {})
            stats = stats or {}
            number, number_colors = engine.get_display_number_and_colors(name)
            row = {
                "name": name,
                "number": number,
                "number_colors": number_colors,
                "wins": stats.get("wins", 0),
                "top5": stats.get("top5", 0),
                "top10": stats.get("top10", 0),
                "starts": stats.get("starts", 0),
                "championships": stats.get("championships", 0),
                "active": any(d.get("name") == name for d in engine.drivers),
                "prospect": any(p.get("name") == name and engine.is_true_prospect(p) for p in engine.prospects),
            }
            for key in totals:
                totals[key] += row[key]
            member_rows.append(row)

        last_names = [engine.get_driver_last_name(name) for name in members]
        common_last_name = max(set(last_names), key=last_names.count)
        result.append({
            "family_name": f"{common_last_name[:1].upper()}{common_last_name[1:]} Family",
            "members": member_rows,
            "total_wins": totals["wins"],
            "total_top5": totals["top5"],
            "total_top10": totals["top10"],
            "total_starts": totals["starts"],
            "total_championships": totals["championships"],
        })

    result.sort(key=lambda f: (-f["total_wins"], -f["total_championships"], f["family_name"]))
    return result


def _most_cup_championships(seed):
    sim_champ_driver = {}
    for name, stats in engine.career_stats.items():
        if stats.get("championships", 0) > 0:
            sim_champ_driver[name] = {"driver": name, "championships": stats["championships"]}
    for retired in engine.retired_drivers_history:
        name = retired.get("name")
        if not name:
            continue
        champs = retired.get("stats", {}).get("championships", 0)
        if champs > 0 and (name not in sim_champ_driver or champs > sim_champ_driver[name]["championships"]):
            sim_champ_driver[name] = {"driver": name, "championships": champs}
    all_champ_driver = {row["driver"]: row.copy() for row in seed}
    for name, row in sim_champ_driver.items():
        if name in all_champ_driver:
            # career_stats is pre-seeded with real-life totals, so it already
            # includes history. Use max to avoid double-counting.
            all_champ_driver[name]["championships"] = max(
                all_champ_driver[name]["championships"], row["championships"]
            )
        else:
            all_champ_driver[name] = row
    return sorted(all_champ_driver.values(),
                  key=lambda r: r["championships"], reverse=True)[:15]


def active_drivers():
    """Everybody who hasn't retired: {name}."""
    names = {d.get("name") for d in engine.drivers} | {p.get("name") for p in engine.prospects}
    names -= {r.get("name") for r in engine.retired_drivers_history}
    # A retired Cup driver in the Senior Series is back on the track, though,
    # and some series have regulars of their own.
    for key in engine.EXTRA_SERIES_KEYS:
        if engine.is_series_enabled(key) and not engine.is_tournament(key):
            season = (engine.lower_series_standings_dict(key) or {})
            now = season.get(engine.current_year) or season.get(engine.current_year - 1) or {}
            names |= {n for n, r in now.items() if (r or {}).get("starts") and (r or {}).get("full_time")}
    return names - {None}


def api_all_time_records(cup_only=False):
    """All-time records dashboard. Merges seeded real-world historical data
    (pre-sim) with the sim's own accumulated results so records update
    organically as the game progresses."""

    # ── Pre-sim seed data ────────────────────────────────────────────────────
    # Real-world records that existed before the sim starts. The sim's results
    # are merged on top; any sim record that beats a seed entry displaces it.

    SEED_WINS_SEASON = [
        {"driver": "Richard Petty",    "year": 1967, "wins": 27},
        {"driver": "Richard Petty",    "year": 1968, "wins": 22},
        {"driver": "David Pearson",    "year": 1968, "wins": 21},
        {"driver": "Tim Flock",        "year": 1955, "wins": 18},
        {"driver": "Bobby Isaac",      "year": 1969, "wins": 17},
        {"driver": "Ned Jarrett",      "year": 1964, "wins": 15},
        {"driver": "Buck Baker",       "year": 1956, "wins": 14},
        {"driver": "Jeff Gordon",      "year": 1998, "wins": 13},
        {"driver": "Ned Jarrett",      "year": 1965, "wins": 13},
        {"driver": "Junior Johnson",   "year": 1965, "wins": 13},
        {"driver": "Darrell Waltrip",  "year": 1982, "wins": 12},
        {"driver": "Darrell Waltrip",  "year": 1981, "wins": 12},
        {"driver": "Herb Thomas",      "year": 1954, "wins": 12},
        {"driver": "Herb Thomas",      "year": 1953, "wins": 12},
        {"driver": "Dale Earnhardt",   "year": 1987, "wins": 11},
        {"driver": "Bill Elliott",     "year": 1985, "wins": 11},
        {"driver": "Bobby Allison",    "year": 1971, "wins": 11},
        {"driver": "Bobby Isaac",      "year": 1970, "wins": 11},
        {"driver": "Lee Petty",        "year": 1959, "wins": 11},
        {"driver": "Kyle Larson",      "year": 2021, "wins": 10},
        {"driver": "Jimmie Johnson",   "year": 2007, "wins": 10},
        {"driver": "Jeff Gordon",      "year": 1997, "wins": 10},
        {"driver": "Jeff Gordon",      "year": 1996, "wins": 10},
        {"driver": "Rusty Wallace",    "year": 1993, "wins": 10},
        {"driver": "Cale Yarborough",  "year": 1978, "wins": 10},
        {"driver": "Cale Yarborough",  "year": 1974, "wins": 10},
        {"driver": "Bobby Allison",    "year": 1972, "wins": 10},
        {"driver": "Buck Baker",       "year": 1957, "wins": 10},
        {"driver": "Kevin Harvick",    "year": 2020, "wins":  9},
        {"driver": "Carl Edwards",     "year": 2008, "wins":  9},
    ]

    SEED_CHAMP_DRIVER = [
        {"driver": "Jimmie Johnson",  "championships": 7},
        {"driver": "Dale Earnhardt",  "championships": 7},
        {"driver": "Richard Petty",   "championships": 7},
        {"driver": "Jeff Gordon",     "championships": 4},
        {"driver": "Joey Logano",     "championships": 3},
        {"driver": "Tony Stewart",    "championships": 3},
        {"driver": "Darrell Waltrip", "championships": 3},
        {"driver": "Cale Yarborough", "championships": 3},
        {"driver": "David Pearson",   "championships": 3},
        {"driver": "Lee Petty",       "championships": 3},
        {"driver": "Kyle Larson",     "championships": 2},
        {"driver": "Kyle Busch",      "championships": 2},
        {"driver": "Terry Labonte",   "championships": 2},
        {"driver": "Ned Jarrett",     "championships": 2},
        {"driver": "Joe Weatherly",   "championships": 2},
    ]

    SEED_CHAMP_TEAM = [
        {"team": "Hendrick Motorsports",        "championships": 15},
        {"team": "Petty Enterprises",           "championships": 10},
        {"team": "Richard Childress Racing",    "championships":  6},
        {"team": "Junior Johnson & Associates", "championships":  6},
        {"team": "Joe Gibbs Racing",            "championships":  5},
        {"team": "Team Penske",                 "championships":  5},
        {"team": "Holman-Moody Racing",         "championships":  2},
        {"team": "Stewart-Haas Racing",         "championships":  2},
        {"team": "Bud Moore Engineering",       "championships":  2},
        {"team": "RFK Racing",                  "championships":  2},
    ]

    SEED_YOUNGEST = [
        {"driver": "Joey Logano",      "age": 19, "year": 2009, "race": "New Hampshire 301"},
        {"driver": "Trevor Bayne",     "age": 20, "year": 2011, "race": "Daytona 500"},
        {"driver": "Kyle Busch",       "age": 20, "year": 2005, "race": "Auto Club 400"},
        {"driver": "Donald Thomas",    "age": 20, "year": 1952, "race": "Lakewood"},
        {"driver": "Fireball Roberts", "age": 21, "year": 1950, "race": "Occoneechee"},
        # Real first wins, so a driver still racing isn't listed by his
        # first win of this league.
        {"driver": "Justin Haley",     "age": 20, "year": 2019, "race": "Daytona 400"},
        {"driver": "Richard Petty",    "age": 22, "year": 1960, "race": "Charlotte Fairgrounds"},
        {"driver": "Bobby Hillin Jr.", "age": 22, "year": 1986, "race": "Talladega 500"},
        {"driver": "Jeff Gordon",      "age": 22, "year": 1994, "race": "World 600"},
        {"driver": "Brian Vickers",    "age": 22, "year": 2006, "race": "Talladega 500"},
        {"driver": "Chase Elliott",    "age": 22, "year": 2018, "race": "Watkins Glen"},
        {"driver": "Erik Jones",       "age": 22, "year": 2018, "race": "Daytona 400"},
        {"driver": "William Byron",    "age": 22, "year": 2020, "race": "Daytona 400"},
        {"driver": "Cole Custer",      "age": 22, "year": 2020, "race": "Kentucky 400"},
        {"driver": "Kurt Busch",       "age": 23, "year": 2002, "race": "Bristol 500"},
        {"driver": "Ryan Blaney",      "age": 23, "year": 2017, "race": "Pocono 400"},
        {"driver": "Austin Cindric",   "age": 23, "year": 2022, "race": "Daytona 500"},
        {"driver": "Harrison Burton",  "age": 23, "year": 2024, "race": "Daytona 400"},
        {"driver": "Kyle Larson",      "age": 24, "year": 2016, "race": "Michigan 400"},
        {"driver": "Denny Hamlin",     "age": 25, "year": 2006, "race": "Pocono 500"},
        {"driver": "Brad Keselowski",  "age": 25, "year": 2009, "race": "Talladega 500"},
    ]

    SEED_OLDEST = [
        {"driver": "Harry Gant",    "age": 52, "year": 1992, "race": "Michigan 500"},
        {"driver": "Morgan Shepherd","age": 51, "year": 1993, "race": "Atlanta 500"},
        {"driver": "Mark Martin",   "age": 50, "year": 2009, "race": "New Hampshire 301"},
        {"driver": "Bobby Allison", "age": 50, "year": 1988, "race": "Daytona 500"},
        {"driver": "Dale Earnhardt","age": 49, "year": 2000, "race": "Talladega 500"},
        {"driver": "Bill Elliott",  "age": 48, "year": 2003, "race": "Rockingham 400"},
        {"driver": "Dale Jarrett",  "age": 48, "year": 2005, "race": "Talladega 500"},
        {"driver": "Richard Petty", "age": 47, "year": 1984, "race": "Firecracker 400"},
        {"driver": "Geoff Bodine",  "age": 47, "year": 1996, "race": "Watkins Glen"},
        {"driver": "Rusty Wallace", "age": 47, "year": 2004, "race": "Martinsville 500"},
        {"driver": "Terry Labonte", "age": 46, "year": 2003, "race": "Southern 500"},
        {"driver": "Kevin Harvick", "age": 46, "year": 2022, "race": "Richmond 400"},
        {"driver": "Cale Yarborough", "age": 46, "year": 1985, "race": "Charlotte 500"},
        {"driver": "Ricky Rudd",    "age": 45, "year": 2002, "race": "Sonoma"},
        {"driver": "Jeff Gordon",   "age": 44, "year": 2015, "race": "Martinsville 500"},
    ]

    if not engine.real_history:
        SEED_WINS_SEASON, SEED_CHAMP_DRIVER, SEED_CHAMP_TEAM, SEED_YOUNGEST, SEED_OLDEST = [], [], [], [], []

    # ── Sim-generated data ───────────────────────────────────────────────────

    # Most wins in a single season (sim)
    sim_season_wins = {}
    for year, year_races in engine.race_winner_history.items():
        for race in year_races:
            if not race:
                continue
            w = race.get("winner")
            if w:
                sim_season_wins[(w, year)] = sim_season_wins.get((w, year), 0) + 1
    sim_wins_season = [{"driver": k[0], "year": k[1], "wins": v}
                       for k, v in sim_season_wins.items()]

    # Merge: combine seed + sim, sort, deduplicate to best entry per (driver, year)
    all_wins_season = {}
    for row in SEED_WINS_SEASON + sim_wins_season:
        key = (row["driver"], row["year"])
        if row["wins"] > all_wins_season.get(key, {}).get("wins", -1):
            all_wins_season[key] = row
    most_wins_season = sorted(all_wins_season.values(), key=lambda r: r["wins"], reverse=True)[:30]

    # Most career wins: every real Cup winner plus this league's, top 30.
    most_wins_career = [{"driver": r["driver"], "wins": r["wins"]} for r in engine.get_all_time_wins_leaderboard(limit=30)]

    # Most career wins -- National / Truck Series: real all-time totals
    # before the league began, plus every win in this save.
    def lower_series_most_wins(series_key, limit=10):
        totals = get_lower_series_career_wins(series_key)
        ranked = sorted(totals.items(), key=lambda item: -item[1])  # stable: ties keep the real list's order
        return [{"driver": d, "wins": w} for d, w in ranked[:limit]]

    # Most championships -- driver (sim, including retired)
    most_champ_driver = _most_cup_championships(SEED_CHAMP_DRIVER)
    if cup_only:   # (all the record watch needs)
        return {"most_wins_career": most_wins_career, "most_champ_driver": most_champ_driver}

    most_wins_national = lower_series_most_wins("national")
    most_wins_truck = lower_series_most_wins("truck")
    most_wins_arca = lower_series_most_wins("arca")
    # Every other series (EV, Junior, International, W, Senior, IROC...).
    most_wins_other = [
        {"key": key, "rows": lower_series_most_wins(key)}
        for key in engine.ALL_LOWER_SERIES_KEYS if key not in ("national", "truck", "arca")
    ]
    most_wins_other = [entry for entry in most_wins_other if entry["rows"]]

    # Most championships — team (sim from team_history)
    sim_champ_team = {}
    for team_name, history in engine.team_history.items():
        champs = history.get("championships", 0)
        if champs > 0:
            sim_champ_team[team_name] = champs
    # Seed rows use each team's real-world name; fold them into the team's
    # current name if it has since been renamed, so its titles stay together.
    all_champ_team = {}
    seed_champ_team = [dict(row) for row in SEED_CHAMP_TEAM]
    if engine.uses_real_2026_season():
        # The real 2026 owner title, for leagues that open in 2027.
        owner_team = engine.OWNER_CHAMPION_2026["team"]
        row = next((r for r in seed_champ_team if r["team"] == owner_team), None)
        if row:
            row["championships"] += 1
        else:
            seed_champ_team.append({"team": owner_team, "championships": 1})
    for row in seed_champ_team:
        current_name = engine.get_current_team_name_for(row["team"])
        if current_name in all_champ_team:
            all_champ_team[current_name]["championships"] += row["championships"]
        else:
            all_champ_team[current_name] = {"team": current_name, "championships": row["championships"]}
    for team_name, champs in sim_champ_team.items():
        if team_name in all_champ_team:
            all_champ_team[team_name]["championships"] += champs
        else:
            all_champ_team[team_name] = {"team": team_name, "championships": champs}
    most_champ_team = sorted(all_champ_team.values(),
                             key=lambda r: r["championships"], reverse=True)[:10]

    # Youngest / oldest winners (sim)
    all_driver_data = {d["name"]: d for d in engine.drivers}
    for r in engine.retired_drivers_history:
        all_driver_data.setdefault(r["name"], r)

    sim_youngest = []
    races = engine.get_completed_race_stream()
    seen_youngest, latest_win = set(), {}
    for item in races:
        winner = item["race"].get("winner")
        year = item["year"]
        if not winner:
            continue
        d = all_driver_data.get(winner)
        if not d:
            continue
        win_age = _age_in_year(winner, year) or _age_from_record(d, year)
        if not win_age or not 14 <= win_age <= 75:
            continue
        race_name = item["race"].get("race_name") or item["race"].get("track", "Unknown")
        entry = {"driver": winner, "age": win_age, "year": year, "race": race_name}
        if winner not in seen_youngest:
            sim_youngest.append(entry)
            seen_youngest.add(winner)
        # His oldest is his latest.
        latest_win[winner] = entry

    sim_oldest = list(latest_win.values())
    sim_youngest.sort(key=lambda x: x["age"])
    sim_oldest.sort(key=lambda x: x["age"], reverse=True)

    # Merge youngest: seed + sim, keep youngest age per driver
    merged_y = {row["driver"]: row.copy() for row in SEED_YOUNGEST}
    for row in sim_youngest:
        if row["driver"] not in merged_y or row["age"] < merged_y[row["driver"]]["age"]:
            merged_y[row["driver"]] = row
    youngest_winners = sorted(merged_y.values(), key=lambda x: (x["age"], x["year"]))[:15]

    # Merge oldest: seed + sim, keep oldest age per driver
    merged_o = {row["driver"]: row.copy() for row in SEED_OLDEST}
    for row in sim_oldest:
        if row["driver"] not in merged_o or row["age"] > merged_o[row["driver"]]["age"]:
            merged_o[row["driver"]] = row
    oldest_winners = sorted(merged_o.values(), key=lambda x: (-x["age"], x["year"]))[:15]

    # Most championships in every other series (National, Truck, ARCA, EV,
    # International, W, Senior, IROC, Commissioner-made...).
    champ_years = {}
    for name, by_series in engine.series_champions_by_driver().items():
        for key, years in by_series.items():
            champ_years.setdefault(key, {}).setdefault(name, set()).update(years)
    # ARCA's real-life champions (kept apart from the other series' lists).
    for year, champs in engine.REAL_LIFE_ARCA_CHAMPIONS.items():
        if engine.is_real_life_history_year(year):
            for champ in champs:
                champ_years.setdefault("arca", {}).setdefault(champ[1], set()).add(int(year))
    champ_counts = {key: {name: len(years) for name, years in by_name.items()} for key, by_name in champ_years.items()}
    most_champ_other = []
    for key in engine.ALL_LOWER_SERIES_KEYS:
        counts = champ_counts.get(key) or {}
        rows = sorted(({"driver": n, "championships": c} for n, c in counts.items()),
                      key=lambda r: (-r["championships"], r["driver"]))[:15]
        if rows or engine.is_series_enabled(key):
            most_champ_other.append({"key": key, "rows": rows})
    most_starts_all = []
    for key in ("cup",) + tuple(engine.ALL_LOWER_SERIES_KEYS):
        rows = get_most_starts(key)
        if rows or key == "cup" or engine.is_series_enabled(key):
            most_starts_all.append({"key": key, "rows": rows})
    active = active_drivers()
    listed = {r["driver"] for rows in [most_wins_career, most_wins_national, most_wins_truck, most_wins_arca, most_champ_driver]
              + [x["rows"] for x in most_wins_other + most_champ_other + most_starts_all] for r in rows}

    return {
        "active": sorted(active & listed),
        "most_wins_season": most_wins_season,
        "most_wins_career": most_wins_career,
        "most_wins_national": most_wins_national,
        "most_wins_truck": most_wins_truck,
        "most_wins_arca": most_wins_arca,
        "most_wins_other": most_wins_other,
        "most_starts": {key: get_most_starts(key) for key in ("cup", "national", "truck")},
        "most_starts_all": most_starts_all,
        "most_champ_other": most_champ_other,
        "most_champ_driver": most_champ_driver,
        "most_champ_team": most_champ_team,
        "youngest_winners": youngest_winners,
        "oldest_winners": oldest_winners,
    }
    """Compile all-time league records into a single response for the
    records dashboard: most wins in a season, most career starts, most
    career laps led, youngest/oldest winner, biggest single-season jump."""
    races = engine.get_completed_race_stream()

    # Most wins in a single season
    season_wins = {}
    for year, year_races in engine.race_winner_history.items():
        for race in year_races:
            if not race:
                continue
            w = race.get("winner")
            if w:
                key = (w, year)
                season_wins[key] = season_wins.get(key, 0) + 1
    best_season = sorted(season_wins.items(), key=lambda x: x[1], reverse=True)
    most_wins_season = [
        {"driver": k[0], "year": k[1], "wins": v}
        for k, v in best_season[:10]
    ]

    # Most career starts
    starts_rows = sorted(
        [
            {"driver": name, "starts": stats.get("starts", 0)}
            for name, stats in engine.career_stats.items()
            if stats.get("starts", 0) > 0
        ],
        key=lambda x: x["starts"],
        reverse=True,
    )[:15]

    # Most career laps led
    laps_rows = sorted(
        [
            {"driver": name, "laps_led": stats.get("laps_led", 0)}
            for name, stats in engine.career_stats.items()
            if stats.get("laps_led", 0) > 0
        ],
        key=lambda x: x["laps_led"],
        reverse=True,
    )[:15]

    # Youngest and oldest winners (by age at time of win, approximated by birth year)
    all_driver_data = {d["name"]: d for d in engine.drivers}
    for r in engine.retired_drivers_history:
        all_driver_data.setdefault(r["name"], r)

    youngest = []
    oldest = []
    for item in races:
        winner = item["race"].get("winner")
        year = item["year"]
        if not winner:
            continue
        d = all_driver_data.get(winner)
        if not d:
            continue
        birth_year = d.get("birth_year") or (d.get("age", 0) and (engine.current_year - d.get("age", 0)))
        if not birth_year:
            continue
        win_age = year - birth_year
        race_name = item["race"].get("race_name") or item["race"].get("track", "Unknown")
        entry = {"driver": winner, "age": win_age, "year": year, "race": race_name}
        youngest.append(entry)
        oldest.append(entry)

    youngest.sort(key=lambda x: x["age"])
    oldest.sort(key=lambda x: x["age"], reverse=True)

    # Deduplicate to youngest/oldest single win per driver
    seen_y, seen_o = set(), set()
    youngest_dedup, oldest_dedup = [], []
    for e in youngest:
        if e["driver"] not in seen_y:
            youngest_dedup.append(e)
            seen_y.add(e["driver"])
    for e in oldest:
        if e["driver"] not in seen_o:
            oldest_dedup.append(e)
            seen_o.add(e["driver"])

    return {
        "most_wins_season": most_wins_season,
        "most_career_starts": starts_rows,
        "most_career_laps_led": laps_rows,
        "youngest_winners": youngest_dedup[:10],
        "oldest_winners": oldest_dedup[:10],
    }


# ---------------------------------------------------------------------------
# Player team: creation, upgrade shop, charter purchase
# ---------------------------------------------------------------------------
# engine.py's create_team()/upgrade_shop()/buy_user_charter() are CLI
# functions (input()/print()) that this Phase mirrors as pure-data
# equivalents, reusing the exact same numbers (budget, car ratings, charter
# cost) and the exact same downstream mechanics (drivers.append, teams.append,
# initialize_extra_cars, ensure_driver_records) so a player team behaves
# identically to one created by the original CLI -- including every
# is_player/is_user_team_data protection already in the engine, which simply
# never fired in Phase 1 because no driver ever had is_player=True.

def api_team_number_taken(car_number: str):
    """Check whether a car number is already in use by any active team,
    so the frontend can validate before submitting team creation."""
    target = engine.sort_car_number_value(car_number)
    for team_data in engine.teams:
        for seat in team_data.get("seats", []):
            if engine.is_inactive_seat(seat):
                continue
            if engine.sort_car_number_value(seat.get("number")) == target:
                return True
    return False


def api_team_free_numbers():
    """0-99 (and 00-09) without the numbers in use, plus the one a new car
    would get if the player doesn't pick."""
    taken = {engine.sort_car_number_value(seat.get("number")) for t in engine.teams for seat in t.get("seats", [])
             if not engine.is_inactive_seat(seat)}
    team_data = _get_player_team_data()
    suggested = None
    if team_data:
        spare = next((s for s in team_data.get("seats", []) if engine.is_inactive_seat(s)), None)
        suggested = spare.get("number") if spare else engine.get_available_extra_number(team_data)
    return {"free": [n for n in range(100) if engine.sort_car_number_value(n) not in taken],
            "suggested": None if suggested is None else str(suggested)}


def api_team_manufacturers():
    """Makes a new team can run: the active ones, with how many teams run each."""
    rows = []
    for m in engine.get_active_manufacturers():
        n = sum(1 for t in engine.teams if not t.get("closed") and t.get("manufacturer") == m and engine.get_race_eligible_seats(t))
        rows.append({"name": m, "teams": n})
    return {"manufacturers": rows}


def _pick_manufacturer(manufacturer):
    active = engine.get_active_manufacturers()
    if manufacturer and manufacturer in active:
        return manufacturer
    return "Chevrolet" if "Chevrolet" in active else active[0]


def _build_player_team(team_name: str, car_number: str, number_colors: dict = None, manufacturer: str = None):
    """Shared by new-team creation and recreation: the team and its first
    car, with no driver -- the player signs drivers (My Team). The car sits
    out races until someone is signed."""
    player_team = {
        "team_name": team_name,
        "number": car_number,
        "driver": None,
        "budget": 500000,
        "car_rating": 70,
        "people_version": engine.PEOPLE_VERSION,
    }
    has_custom_colors = isinstance(number_colors, dict) and number_colors.get("bg")
    seat = {
        "number": int(car_number) if str(car_number).isdigit() else car_number,
        "driver": "",
        "prestige": 60,
        "chartered": False,
        "charter": False,
        "entry_status": "open",
        "open_full_time": True,
        "player_team": True,
    }
    if has_custom_colors:
        seat["number_colors"] = dict(number_colors)
        seat["_number_colors_player"] = True
    new_team = {
        "name": team_name,
        "manufacturer": _pick_manufacturer(manufacturer),
        "player_team": True,
        "contract_years": 3,
        "car_rating": 70,
        "founded_year": engine.current_year,
        "seats": [seat],
    }
    engine.teams.append(new_team)
    if not has_custom_colors:   # (picked now, not when the first driver signs)
        seat["number_colors"] = engine.assign_number_colors(team_name, number=seat["number"], exclude_seat=seat, team_data=new_team)
    engine.initialize_extra_cars()
    return player_team


def api_create_team(team_name: str, car_number: str, driver_name: str = None, number_colors: dict = None, manufacturer: str = None):
    """First-time team creation (team name, car number, colors). Drivers
    are signed afterwards. driver_name is ignored (older clients)."""
    if engine.team is not None:
        return None, "A team already exists for this league. Use recreate instead."
    if not str(team_name or "").strip() or not str(car_number or "").strip():
        return None, "Team name and car number are required."
    if api_team_number_taken(car_number):
        return None, f"Car number {car_number} is already in use."
    if any(t.get("name", "").lower() == team_name.strip().lower() for t in engine.teams if not t.get("closed")):
        return None, "Another team already has that name."
    engine.team = _build_player_team(team_name.strip(), str(car_number).strip(), number_colors, manufacturer)
    engine.sync_player_people()
    engine.refresh_player_mfr_tier(engine.current_year - 1, announce=False)
    engine.ensure_crew_chief_market()
    engine.add_team_news(f"{engine.team['team_name']} is open for business. Sign a driver and hire a crew chief for the #{car_number}.")
    return api_team_status(), None


def api_recreate_team(team_name: str, car_number: str, driver_name: str = None, number_colors: dict = None, manufacturer: str = None):
    """Start over with a new team. The old team's drivers become free
    agents, its crew chiefs go back to the market, and its cars open up for
    the AI. The new team starts fresh ($500,000, car rating 70, no charter)."""
    if not str(team_name or "").strip() or not str(car_number or "").strip():
        return None, "Team name and car number are required."
    old_team = engine.team
    market = list((old_team or {}).get("cc_market") or [])
    if old_team:
        old_team_data = engine.get_user_team_data(old_team)
        for name in list(engine.player_team_driver_names()):
            engine.release_player_driver(name, reason="team_sold")
        for name in list((old_team.get("dev_contracts") or {}).keys()):
            engine.release_dev_prospect(name)
        for cc in (old_team.get("crew_chiefs") or {}).values():
            market.append({k: v for k, v in cc.items() if k not in ("salary", "years", "chemistry", "hired_year", "starts_next_season")})
        if old_team_data:
            old_team_data["player_team"] = False
            for seat in old_team_data.get("seats", []):
                seat["player_team"] = False
                drv = engine.get_driver_data(seat.get("driver", ""))
                if drv:
                    drv.pop("is_player", None)
        if api_team_number_taken(car_number) and engine.sort_car_number_value(car_number) != engine.sort_car_number_value(old_team.get("number")):
            return None, f"Car number {car_number} is already in use."
    elif api_team_number_taken(car_number):
        return None, f"Car number {car_number} is already in use."
    engine.team = _build_player_team(team_name.strip(), str(car_number).strip(), number_colors, manufacturer)
    engine.team["cc_market"] = market
    engine.team["cc_market_year"] = engine.current_year
    if old_team and (engine.current_year, engine.current_race) != (engine.league_start_year, 0):
        since = old_team.get("since") or (engine.get_team_by_name(old_team.get("team_name")) or {}).get("founded_year") or engine.current_year
        engine.team["past_teams"] = list(old_team.get("past_teams") or []) + [{"team": old_team.get("team_name"), "from": since, "to": engine.current_year}]
    engine.sync_player_people()
    engine.refresh_player_mfr_tier(engine.current_year - 1, announce=False)
    engine.add_team_news(f"{engine.team['team_name']} is open for business. Sign a driver and hire a crew chief for the #{car_number}.")
    return api_team_status(), None


# ---------------------------------------------------------------------------
# Player team: cars, people and money (NMBeta-0.0.1.5)
# ---------------------------------------------------------------------------
# The player's organization can field up to the Commissioner's max cars per
# team. Every car needs a driver signed to a contract (negotiated), and has
# a crew chief and a pit crew. engine.py's "PLAYER TEAM: PEOPLE" section
# holds the rules; this is the data the My Team page shows and its actions.

def _expansion_cost(nth_car):
    """Cost to add the Nth car: $2M for the 2nd, $4M for the 3rd, $6M for
    the 4th, and so on ($2M more per car) up to the Commissioner's max."""
    return 2000000 * (nth_car - 1) if nth_car >= 2 else None


def _get_player_team_data():
    if engine.team is None:
        return None
    team_data, _ = engine.get_user_primary_seat(engine.team)
    return team_data


def _find_player_seat(car_number):
    team_data = _get_player_team_data()
    if not team_data:
        return None, None
    seat = next((s for s in team_data.get("seats", [])
                 if str(s.get("number")) == str(car_number) and not engine.is_inactive_seat(s)), None)
    return team_data, seat


def _cc_summary(cc, driver=None):
    if not cc:
        return None
    out = {
        "id": cc.get("id"), "name": cc.get("name"), "age": cc.get("age"),
        "setup": cc.get("setup"), "strategy": cc.get("strategy"), "leadership": cc.get("leadership"),
        "overall": engine.crew_chief_overall(cc), "salary": cc.get("salary"), "years": cc.get("years"),
        "cup_wins": cc.get("cup_wins", 0), "titles": cc.get("titles", 0), "experience": cc.get("experience"),
        "interim": bool(cc.get("interim")), "former_driver": engine.chief_hook("has_driver_page", cc),
    }
    if cc.get("age_unknown"):
        out["age"] = None
    if driver:
        out["chemistry"] = round(engine.crew_chief_chemistry(cc, driver))
    if not cc.get("interim") and cc.get("salary"):
        out["buyout"] = engine.crew_chief_buyout_cost(cc)
        out["expiring"] = cc.get("years", 1) <= 1 and not cc.get("starts_next_season")
        out["starts_next_season"] = bool(cc.get("starts_next_season"))
        out["resign_salary"], out["resign_years"] = _cc_resign_terms(cc)
    return out


def _cc_resign_terms(cc):
    """(salary, years) a crew chief on the team asks to stay: his market
    value or current pay, whichever is more; a winner asks a bit more."""
    base = max(engine.crew_chief_market_value(cc), cc.get("salary", 0))
    if cc.get("cup_wins", 0) >= 5:
        base *= 1.05
    years = 1 if cc.get("age", 45) >= 60 else 2
    return engine._round_money(base), years


def api_resign_crew_chief(car_number, salary, years):
    """Offer the car's crew chief a new deal (replaces his current one).
    He accepts, counters or turns it down, like a driver."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    cc = (engine.team.get("crew_chiefs") or {}).get(engine._car_key(seat)) if seat else None
    if not cc or cc.get("interim"):
        return None, f"The #{car_number} has no crew chief to re-sign."
    try:
        salary = int(salary)
        years = int(years)
    except (TypeError, ValueError):
        return None, "Salary and years must be numbers."
    if not (1 <= years <= 4):
        return None, "Crew chief deals run 1 to 4 seasons."
    if engine.team.get("budget", 0) < 0:
        return None, "Your team is in debt. Take a bank loan on the My Team page, or clear it before signing anyone."
    talks = engine.team.setdefault("talks", {})
    key = f"cc:{cc.get('id')}"
    week = [engine.current_year, engine.current_race]
    talk = talks.get(key) or {}
    if talk.get("week") != week:
        talk = {"week": week, "rejections": 0}
    name = cc.get("name")
    if talk.get("rejections", 0) >= 2:
        return {"result": "closed", "message": f"{name} isn't talking again this week."}, None
    ask, pref = _cc_resign_terms(cc)
    ask = engine._round_money(ask * engine._years_premium(years, pref))
    floor = talk.get("counter") or ask
    if salary >= floor or salary >= ask:
        cc["salary"] = salary
        cc["years"] = years
        if engine.current_race >= len(engine.schedule):
            cc["starts_next_season"] = True
        else:
            cc.pop("starts_next_season", None)
        talks.pop(key, None)
        engine.add_team_news(f"Crew chief {name} re-signs: {years} season{'s' if years != 1 else ''} at ${salary:,} a season.")
        return {"result": "accepted", "message": f"{name} accepts: {years} season{'s' if years != 1 else ''} at ${salary:,}.",
                "team": api_team_status()}, None
    if salary >= ask * 0.85 and not talk.get("counter"):
        counter = engine._round_money((salary + ask) / 2)
        talk["counter"] = counter
        talks[key] = talk
        return {"result": "counter", "counter": counter,
                "message": f"{name} counters at ${counter:,} a season for {years} season{'s' if years != 1 else ''}."}, None
    talk["rejections"] = talk.get("rejections", 0) + 1
    talks[key] = talk
    msg = f"{name} turns it down." + (" One more try this week." if talk["rejections"] == 1 else " No more talks until next week.")
    return {"result": "rejected", "message": msg}, None


def _morale_label(value):
    if value >= 80:
        return "Thrilled"
    if value >= 65:
        return "Happy"
    if value >= 50:
        return "Content"
    if value >= 35:
        return "Frustrated"
    return "Unhappy"


def _car_summary(team_data, seat, primary_number):
    driver_name = seat.get("driver", "") or None
    key = engine._car_key(seat)
    cc = (engine.team.get("crew_chiefs") or {}).get(key)
    pit_rating = (engine.team.get("pit_crews") or {}).get(key, {}).get("rating", engine.NEW_PIT_CREW_RATING)
    contract = engine.signed_contract(driver_name) if driver_name else None
    morale = (engine.team.get("morale") or {}).get(driver_name) if driver_name else None
    d = engine.get_driver_data(driver_name) if driver_name else None
    out = {
        "number": seat.get("number"),
        "driver": driver_name,
        "is_primary": str(seat.get("number")) == str(primary_number),
        "is_chartered": engine.is_chartered_seat(seat),
        "is_open": engine.is_open_seat(seat),
        "effective_rating": engine.get_effective_car_rating(team_data, seat),
        "number_colors": seat.get("number_colors"),
        "free_next_season": engine.player_car_free_next_season(seat),
        "next_season_deal": next(({"name": n, **d} for n, d in (engine.team.get("poach_deals") or {}).items()
                                  if str(d.get("car")) == str(seat.get("number"))), None),
        "sponsor": engine.sponsor_card(seat),
        "crew_chief": _cc_summary(cc, driver_name),
        "pit_crew": {
            "rating": pit_rating,
            "upkeep": engine.pit_crew_upkeep(pit_rating),
            "upgrade_cost": engine.pit_crew_upgrade_cost(pit_rating) if pit_rating < engine.PIT_CREW_MAX else None,
            "next_upkeep": engine.pit_crew_upkeep(min(engine.PIT_CREW_MAX, pit_rating + engine.PIT_CREW_STEP)),
        },
    }
    if driver_name and d:
        out["driver_info"] = {
            "age": d.get("age"), "skill": d.get("skill"),
            "salary": (contract or {}).get("salary"), "years": (contract or {}).get("years"),
            "market_value": engine.driver_market_value(driver_name),
            "morale": round(morale if morale is not None else engine.NEUTRAL_MORALE),
            "morale_label": _morale_label(morale if morale is not None else engine.NEUTRAL_MORALE),
            "buyout": engine.driver_buyout_cost(driver_name),
            "expiring": (contract or {}).get("years", 1) <= 1 and not (contract or {}).get("starts_next_season")
                        and not (contract or {}).get("owner_stake"),
            "final_season": engine.is_driver_in_final_season(driver_name),
            "owner_stake": engine.has_owner_stake(driver_name),
            "stake_demand": engine.owner_stake_demand(driver_name),
            "starts_next_season": bool((contract or {}).get("starts_next_season")),
            "extension_salary": _extension_terms(driver_name)[0],
            "extension_years": _extension_terms(driver_name)[1],
        }
    return out


LEDGER_LABELS = {
    "prize_money": "Prize money", "points_fund": "Points fund",
    "driver_salaries": "Driver salaries", "crew_chief_salaries": "Crew chief salaries",
    "pit_crews": "Pit crews", "pit_crew_upgrades": "Pit crew training",
    "buyouts": "Contract buyouts", "upgrades": "Car upgrades", "charters": "Charters",
    "expansion": "New cars", "driver_development": "Driver development", "signing": "Signing costs",
    "development_salaries": "Development program", "transfer_fees": "Release fees",
    "manufacturer_support": "Manufacturer support", "manufacturer_deal": "Manufacturer deal",
    "sponsor_appearance": "Sponsor appearances", "sponsorship": "Sponsors", "sponsor_bonuses": "Sponsor win bonuses",
    "loan": "Bank loan", "loan_repayment": "Loan repayment",
    "logistics": "Travel & logistics", "car_parts": "Car parts", "car_rnd": "R&D projects", "facilities": "Facilities", "facility_upkeep": "Facility upkeep",
}


def _ledger_rows(year):
    book = (engine.team.get("ledger") or {}).get(str(year)) or {}
    rows = [{"key": k, "label": LEDGER_LABELS.get(k, k.replace("_", " ").capitalize()), "amount": v} for k, v in book.items() if v]
    rows.sort(key=lambda r: (r["amount"] < 0, -abs(r["amount"])))
    income = sum(r["amount"] for r in rows if r["amount"] > 0)
    spending = -sum(r["amount"] for r in rows if r["amount"] < 0)
    return {"year": year, "rows": rows, "income": income, "spending": spending, "net": income - spending}


def _season_costs():
    """What the team's people cost per season and per race week."""
    t = engine.team
    drivers_total = sum(c.get("salary", 0) for c in (t.get("contracts") or {}).values())
    cc_total = sum(cc.get("salary", 0) for cc in (t.get("crew_chiefs") or {}).values())
    pit_total = sum(engine.pit_crew_upkeep(p.get("rating", engine.NEW_PIT_CREW_RATING))
                    for k, p in (t.get("pit_crews") or {}).items()
                    if any(engine._car_key(s) == k for s in engine.player_active_seats()))
    dev_total = sum(c.get("salary", 0) for c in (t.get("dev_contracts") or {}).values())
    total = drivers_total + cc_total + pit_total + dev_total
    return {"drivers": drivers_total, "crew_chiefs": cc_total, "pit_crews": pit_total, "development": dev_total, "total": total,
            "per_week": round(total / max(1, len(engine.schedule)))}


def api_team_status():
    """The player's team: cars (driver, contract, morale, crew chief, pit
    crew), money, appeal, news, and the season-end decisions. None if the
    league has no player team."""
    if engine.team is None:
        return None
    team_data, seat = engine.get_user_primary_seat(engine.team)
    primary_number = engine.team.get("number")
    all_seats = team_data.get("seats", []) if team_data else ([seat] if seat else [])
    active_seats = [s for s in all_seats if not engine.is_inactive_seat(s)]
    ordered_seats = sorted(active_seats, key=lambda s: 0 if str(s.get("number")) == str(primary_number) else 1)
    season_over = engine.current_race >= len(engine.schedule)
    offers = engine.rival_offers_for_player_drivers() if season_over else []
    decisions = engine.team.get("offer_decisions") or {}
    for o in offers:
        o["decision"] = decisions.get(o["driver"])
    expiring = [n for n in engine.expiring_player_contracts() if n not in {o["driver"] for o in offers} and not engine.is_driver_in_final_season(n)]
    return {
        "team_name": engine.team.get("team_name"),
        "driver": engine.team.get("driver"),
        "number": engine.team.get("number"),
        "number_colors": seat.get("number_colors") if seat else None,
        "budget": engine.team.get("budget"),
        "car_rating": engine.team.get("car_rating"),
        "race_rating": engine.get_effective_car_rating(team_data, seat) if team_data and seat else None,
        "is_chartered": engine.is_chartered_seat(seat) if seat else False,
        "manufacturer": team_data.get("manufacturer") if team_data else None,
        "appeal": engine.player_team_appeal(),
        "cars": [_car_summary(team_data, s, primary_number) for s in ordered_seats],
        "can_expand": len(active_seats) < engine.MAX_TEAM_CARS,
        "max_cars": engine.MAX_TEAM_CARS,
        "next_expansion_cost": _expansion_cost(len(active_seats) + 1),
        "costs": _season_costs(),
        "ledger": _ledger_rows(engine.current_year),
        "last_ledger": _ledger_rows(engine.current_year - 1) if (engine.team.get("ledger") or {}).get(str(engine.current_year - 1)) else None,
        "news": list(reversed((engine.team.get("news") or [])[-12:])),
        "season_over": season_over,
        "offers": offers,
        "expiring": expiring,
        "year": engine.current_year,
        "in_debt": engine.team.get("budget", 0) < 0,
        "loan": engine.team_loan(),
        "loan_repay_share": round(100 * (engine.LOAN_BIG_REPAY_SHARE if engine.team_loan() > engine.LOAN_BIG else engine.LOAN_REPAY_SHARE)),
        "loan_offer": max(0, engine._round_money(engine.LOAN_CASH - engine.team.get("budget", 0))) if engine.team.get("budget", 0) < 0 else 0,
        "development": _dev_rows(),
        "dev_max": engine.DEV_PROGRAM_MAX,
        "preview": engine.player_offseason_preview(),
        "mfr": _mfr_status(team_data),
        "mfr_offers": engine.manufacturer_offers() if season_over else [],
        "mfr_decision": (engine.team.get("mfr_decision") or {}).get("make") if (engine.team.get("mfr_decision") or {}).get("year") == engine.current_year else None,
        "poach_deals": engine.team.get("poach_deals") or {},
        "past_teams": engine.team.get("past_teams") or [],
        "since": engine.team.get("since") or (team_data or {}).get("founded_year"),
    }


def _loan_blocks():
    if engine.team_loan():
        return f"The bank won't allow it until your loan (${engine.team_loan():,}) is paid off."
    return None


def api_take_loan():
    """In debt: borrow enough to clear it and keep running."""
    if engine.team is None:
        return None, "No player team exists yet."
    if not engine.take_team_loan():
        return None, "The bank only lends to a team that's in debt."
    return api_team_status(), None


def api_repay_loan():
    """Pay back as much of the loan as the budget covers."""
    if engine.team is None:
        return None, "No player team exists yet."
    if not engine.team_loan():
        return None, "There's no loan to pay back."
    if not engine.repay_team_loan(engine.team.get("budget", 0)):
        return None, "There's no money to pay it back with."
    return api_team_status(), None


def _require_money(cost):
    if engine.team.get("budget", 0) < 0:
        return "Your team is in debt. Take a bank loan on the My Team page, or clear it before spending more."
    if engine.team.get("budget", 0) < cost:
        return f"Not enough money. This costs ${cost:,}."
    return None


def api_expand_team(number=None):
    """Add a new, empty car (no driver, no crew chief; a new pit crew),
    with the number the player picked (or the next one going)."""
    team_data = _get_player_team_data()
    if not team_data:
        return None, "No player team exists yet."
    current_count = sum(1 for s in team_data.get("seats", []) if not engine.is_inactive_seat(s))
    if current_count >= engine.MAX_TEAM_CARS:
        return None, f"You already have the maximum of {engine.MAX_TEAM_CARS} cars."
    cost = _expansion_cost(current_count + 1)
    if cost is None:
        return None, "Cannot expand further."
    wanted = str(number or "").strip()
    if wanted and not wanted.isdigit():
        return None, "A car number has to be a number."
    err = _loan_blocks() or _require_money(cost)
    if err:
        return None, err
    if wanted and api_team_number_taken(wanted):
        return None, f"Car number {wanted} is already in use."
    engine.player_spend(cost, "expansion")
    inactive_seat = next((s for s in team_data.get("seats", []) if engine.is_inactive_seat(s)), None)
    fields = {"driver": "", "prestige": max(45, team_data.get("car_rating", 70) - 15), "chartered": False,
              "charter": False, "entry_status": "open", "open_full_time": True, "player_team": True}
    if inactive_seat is not None:
        inactive_seat.update(fields)
        if wanted and wanted != str(inactive_seat.get("number")):
            inactive_seat["number"] = int(wanted)
            for key in ("number_colors", "_number_colors_driver", "_number_colors_player"):
                inactive_seat.pop(key, None)
        number = inactive_seat.get("number")
    else:
        number = int(wanted) if wanted else engine.get_available_extra_number(team_data)
        team_data["seats"].append({"number": number, **fields})
    car = next(s for s in team_data["seats"] if str(s.get("number")) == str(number) and s.get("player_team"))
    if not car.get("number_colors"):
        car["number_colors"] = engine.assign_number_colors(team_data.get("name"), number=number, exclude_seat=car, team_data=team_data)
    engine.sync_player_people()
    engine.add_team_news(f"The #{number} joins the team. It needs a driver and a crew chief.")
    return api_team_status(), None


# --- Drivers: market, negotiation, release ------------------------------------------

def api_driver_market():
    """Drivers the player can sign: free agents and prospects, with their
    asking terms for this team (a Cup deal, and for prospects a
    development deal) and, for prospects, the scouting report. Read-only."""
    if engine.team is None:
        return None
    rows = []
    seen = set()
    owned = set(engine.player_team_driver_names())
    pool = [(n, "free_agent") for n in engine.free_agents] + \
           [(p.get("name"), "free_agent" if engine.is_series_free_agent(p) else "prospect") for p in engine.prospects
            if not p.get("series_only") or engine.is_true_prospect(p) or engine.is_series_free_agent(p)]
    for name, kind in pool:
        if not name or name in seen or name in owned:
            continue
        seen.add(name)
        d, _ = engine.get_driver_or_prospect_record(name)
        if not d or d.get("age", 0) < 16:
            continue
        if engine.is_driver_suspended(name):
            continue
        cup_eligible = d.get("age", 0) >= 18
        salary, years, note = engine.driver_asking_terms(name) if cup_eligible else (None, None, "Too young for a Cup deal (18+).")
        talk = (engine.team.get("talks") or {}).get(name) or {}
        this_week = talk.get("week") == [engine.current_year, engine.current_race]
        row = {
            "name": name, "type": kind, "age": d.get("age"), "skill": d.get("skill"),
            "ratings": {k: d.get(k) for k in ("consistency", "aggression", "intermediate", "short_track", "superspeedway", "road_course")},
            "asking_salary": salary, "asking_years": years, "interested": salary is not None, "note": note,
            "counter": talk.get("counter") if this_week else None,
            "closed_this_week": this_week and talk.get("rejections", 0) >= 2,
            "injured": engine.is_driver_injured(name),
            "cup_eligible": cup_eligible,
            "stake_demand": engine.owner_stake_demand(name) if cup_eligible else 0,
        }
        if kind == "prospect":
            dev_salary, dev_years, dev_note = engine.dev_asking_terms(name)
            row.update({
                "scouting": engine.prospect_scouting(name),
                "in_program": bool(engine.dev_contract(name)),
                "dev_salary": dev_salary, "dev_years": dev_years, "dev_note": dev_note,
            })
        rows.append(row)
    rows.sort(key=lambda r: (-(r["skill"] or 0), r["name"]))
    free = [r for r in rows if r["type"] == "free_agent"]
    prospects = [r for r in rows if r["type"] == "prospect"]
    return {"drivers": sorted(free + prospects, key=lambda r: (-(r["skill"] or 0), r["name"])),
            "appeal": engine.player_team_appeal(), "budget": engine.team.get("budget"),
            "dev_count": len(engine.team.get("dev_contracts") or {}), "dev_max": engine.DEV_PROGRAM_MAX}


def api_poach_market(car_number):
    """Drivers on other Cup teams the player can try to sign for next
    season, for one of his cars that's free next season. Read-only."""
    if engine.team is None:
        return None
    rows = []
    taken = set((engine.team.get("poach_deals") or {}).keys())
    for t in engine.teams:
        if t.get("closed") or engine.is_user_team_data(t):
            continue
        for seat in t.get("seats", []):
            name = seat.get("driver")
            if not name or engine.is_inactive_seat(seat) or name in taken:
                continue
            if not (engine.is_chartered_seat(seat) or seat.get("open_full_time")):
                continue
            d = engine.get_driver_data(name)
            if not d:
                continue
            salary, years, note = engine.poach_asking_terms(name)
            talk = (engine.team.get("talks") or {}).get(name) or {}
            this_week = talk.get("week") == [engine.current_year, engine.current_race]
            rows.append({
                "name": name, "team": t.get("name"), "number": seat.get("number"),
                "number_colors": seat.get("number_colors"), "age": d.get("age"), "skill": d.get("skill"),
                "contract_years": d.get("contract_years", 1), "fee": engine.poach_release_fee(name),
                "asking_salary": salary, "asking_years": years, "interested": salary is not None, "note": note,
                "counter": talk.get("counter") if this_week else None,
                "closed_this_week": this_week and talk.get("rejections", 0) >= 2,
                "stake_demand": engine.owner_stake_demand(name),
            })
    rows.sort(key=lambda r: (-(r["skill"] or 0), r["name"]))
    return {"drivers": rows, "appeal": engine.player_team_appeal(), "budget": engine.team.get("budget"), "car": car_number}


def api_poach_offer(driver_name, car_number, salary, years, stake=False):
    """Offer a driver on another team a deal to join the player next season
    in car_number (which must be free next season). He accepts, counters or
    turns it down, like any negotiation; an accepted deal is binding and
    takes effect at Silly Season (with his team's release fee, if any)."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    if not seat:
        return None, f"Car #{car_number} isn't one of your cars."
    deals = engine.team.setdefault("poach_deals", {})
    if any(str(d.get("car")) == str(car_number) for d in deals.values()):
        return None, f"Someone is already signed for the #{car_number} next season."
    if not engine.player_car_free_next_season(seat):
        return None, f"The #{car_number}'s driver is under contract next season. Release him first, or pick another car."
    try:
        salary = int(salary)
        years = int(years)
    except (TypeError, ValueError):
        return None, "Salary and years must be numbers."
    if not (1 <= years <= 5):
        return None, "Contracts run 1 to 5 seasons."
    if engine.team.get("budget", 0) < 0:
        return None, "Your team is in debt. Take a bank loan on the My Team page, or clear it before signing anyone."
    talks = engine.team.setdefault("talks", {})
    week = [engine.current_year, engine.current_race]
    talk = talks.get(driver_name) or {}
    if talk.get("week") != week:
        talk = {"week": week, "rejections": 0}
    if talk.get("rejections", 0) >= 2:
        return {"result": "closed", "message": f"{driver_name} isn't taking calls from you again this week."}, None
    ask, pref_years, note = engine.poach_asking_terms(driver_name)
    if ask is None:
        return {"result": "refused", "message": note}, None
    ask = engine._round_money(ask * engine._years_premium(years, pref_years))
    demand = engine.owner_stake_demand(driver_name)
    if demand and stake:
        ask = engine._round_money(ask * 0.9)
    floor = min(talk.get("counter") or ask, ask)
    if (salary >= floor or salary >= ask) and demand and not stake:
        return _stake_demand_result(driver_name, demand), None
    if salary >= floor or salary >= ask:
        fee = engine.poach_release_fee(driver_name)
        if engine.team.get("budget", 0) < salary // 4 + fee // 2:
            return None, f"You need ${salary // 4 + fee // 2:,} in the bank (a quarter of {engine.get_pronoun(driver_name, 'possessive')} salary and half the release fee) to agree this deal."
        if demand and stake:
            salary = min(salary, ask)
        from_team, _ = engine.find_team_and_seat(driver_name)
        deals[driver_name] = {"car": str(car_number), "salary": salary, "years": years, "fee": fee,
                              "from_team": (from_team or {}).get("name"), "year": engine.current_year,
                              "stake": demand if stake else 0}
        engine.note_player_contract(driver_name, car_number, years, "future")
        talks.pop(driver_name, None)
        fee_text = f", plus a ${fee:,} release fee to {deals[driver_name]['from_team']}" if fee else ""
        engine.add_team_news(f"{driver_name} agrees to join {engine.team['team_name']} next season in the #{car_number}: "
                             f"{years} season{'s' if years != 1 else ''} at ${salary:,}{fee_text}.")
        return {"result": "accepted", "message": f"{driver_name} agrees to join you next season: {years} season{'s' if years != 1 else ''} at ${salary:,}.",
                "team": api_team_status()}, None
    if salary >= ask * 0.85 and not talk.get("counter"):
        counter = engine._round_money((salary + ask) / 2)
        talk["counter"] = counter
        talks[driver_name] = talk
        return {"result": "counter", "counter": counter,
                "message": f"{driver_name} counters at ${counter:,} a season for {years} season{'s' if years != 1 else ''}."}, None
    talk["rejections"] = talk.get("rejections", 0) + 1
    talks[driver_name] = talk
    left = 2 - talk["rejections"]
    pron = engine.get_pronoun(driver_name, "subject").capitalize()
    msg = f"{driver_name} turns it down." + (" One more try this week." if left == 1 else f" {pron}'s done talking until next week.")
    return {"result": "rejected", "message": msg}, None


def api_cancel_poach(driver_name):
    if engine.team is None:
        return None, "No player team exists yet."
    deal = (engine.team.get("poach_deals") or {}).pop(driver_name, None)
    if not deal:
        return None, "There's no deal with that driver."
    engine.forget_player_contract(driver_name)
    engine.add_team_news(f"You backed out of {driver_name}'s move to the #{deal.get('car')}.")
    return api_team_status(), None


def _mfr_status(team_data):
    if not team_data:
        return None
    make = team_data.get("manufacturer")
    tier = engine.player_mfr_tier()
    info = engine.MFR_TIERS[tier]
    lock = engine.team.get("mfr_tier_lock") or {}
    return {
        "make": make, "tier": tier, "label": info["label"], "support": info["support"],
        "discount": info["discount"], "race_bonus": info["race_bonus"],
        "promise_until": lock.get("until") if lock.get("until", 0) >= engine.current_year else None,
        "hierarchy": [{"team": n, "score": sc, "tier": tr, "label": engine.MFR_TIERS[tr]["label"], "is_you": n == team_data.get("name")}
                      for n, sc, tr in engine.manufacturer_hierarchy(make, engine.current_year - 1)],
        "tiers": [{"tier": k, **v} for k, v in engine.MFR_TIERS.items()],
    }


def api_manufacturer_decision(make):
    """Season over: accept a make's offer to switch (or None to stay)."""
    if engine.team is None:
        return None, "No player team exists yet."
    if not make:
        engine.team.pop("mfr_decision", None)
        return api_team_status(), None
    if make not in {o["make"] for o in engine.manufacturer_offers()}:
        return None, "There's no offer from that manufacturer."
    engine.team["mfr_decision"] = {"make": make, "year": engine.current_year}
    return api_team_status(), None


def api_sign_dev_prospect(driver_name):
    """Sign a prospect to a development deal at his asking terms (or renew
    one already in the program)."""
    if engine.team is None:
        return None, "No player team exists yet."
    contracts = engine.team.get("dev_contracts") or {}
    renewing = driver_name in contracts
    if not renewing and len(contracts) >= engine.DEV_PROGRAM_MAX:
        return None, f"Your development program is full ({engine.DEV_PROGRAM_MAX} drivers)."
    salary, years, note = engine.dev_asking_terms(driver_name)
    if salary is None:
        return None, note
    err = _require_money(salary // 4)
    if err:
        return None, err
    engine.sign_dev_prospect(driver_name, salary, years)
    verb = "re-signs with" if renewing else "joins"
    engine.add_team_news(f"{driver_name} {verb} the {engine.team['team_name']} development program ({years} season{'s' if years != 1 else ''}, ${salary:,} a season).")
    return api_team_status(), None


def api_release_dev_prospect(driver_name):
    if engine.team is None:
        return None, "No player team exists yet."
    if not engine.dev_contract(driver_name):
        return None, f"{driver_name} isn't in your development program."
    cost = engine.dev_buyout_cost(driver_name)
    if engine.team.get("budget", 0) < cost:
        return None, f"Releasing {driver_name} costs ${cost:,}. You don't have it."
    if cost:
        engine.player_spend(cost, "buyouts")
    engine.release_dev_prospect(driver_name)
    engine.add_team_news(f"{driver_name} has been released from the development program" + (f" (${cost:,} buyout)." if cost else "."))
    return api_team_status(), None


def _dev_rows():
    rows = []
    for name, c in (engine.team.get("dev_contracts") or {}).items():
        p = next((x for x in engine.prospects if x.get("name") == name), None)
        if not p:
            continue
        rows.append({
            "name": name, "age": p.get("age"), "skill": p.get("skill"),
            "salary": c.get("salary"), "years": c.get("years"),
            "starts_next_season": bool(c.get("starts_next_season")),
            "expiring": c.get("years", 1) <= 1 and not c.get("starts_next_season"),
            "buyout": engine.dev_buyout_cost(name),
            "scouting": engine.prospect_scouting(name),
            "cup_eligible": p.get("age", 0) >= 18,
            "renew_salary": engine.dev_asking_terms(name)[0],
        })
    rows.sort(key=lambda r: -(r["skill"] or 0))
    return rows


def _extension_terms(name):
    """(salary, years) a driver already on the team asks to re-sign: his
    market value or current pay, whichever is more, and more if he's
    unhappy."""
    d = engine.get_driver_data(name) or {}
    current = (engine.signed_contract(name) or {}).get("salary", 0)
    morale = (engine.team.get("morale") or {}).get(name, engine.NEUTRAL_MORALE)
    base = max(engine.driver_market_value(name), current)
    factor = 1.15 if morale < 35 else 1.0 if morale < 65 else 0.95
    # Never less than he's already paid: re-signing isn't a pay cut.
    return max(engine._round_money(base * factor), current), engine._preferred_years(d.get("age", 30))


def api_negotiate_driver(driver_name, car_number, salary, years, stake=False):
    """Offer a driver a contract for one of the player's cars (an empty car,
    or the car he already drives, to extend). He accepts, counters, or turns
    it down; two turned-down offers and he won't talk again until next week."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    if not seat:
        return None, f"Car #{car_number} isn't one of your cars."
    try:
        salary = int(salary)
        years = int(years)
    except (TypeError, ValueError):
        return None, "Salary and years must be numbers."
    if not (1 <= years <= 5):
        return None, "Contracts run 1 to 5 seasons."
    extending = seat.get("driver") == driver_name
    if seat.get("driver") and not extending:
        return None, f"The #{car_number} already has a driver. Release {engine.get_pronoun(seat.get('driver'), 'object')} first."
    if not extending:
        if driver_name in engine.player_team_driver_names():
            return None, f"{driver_name} already drives for you."
        available = driver_name in engine.free_agents or any(p.get("name") == driver_name for p in engine.prospects)
        if not available:
            return None, "That driver isn't available."
        rec, _ = engine.get_driver_or_prospect_record(driver_name)
        if (rec or {}).get("age", 0) < 18:
            return None, f"{driver_name} is too young for a Cup deal (18+)."
    if engine.team.get("budget", 0) < 0:
        return None, "Your team is in debt. Take a bank loan on the My Team page, or clear it before signing anyone."
    talks = engine.team.setdefault("talks", {})
    week = [engine.current_year, engine.current_race]
    talk = talks.get(driver_name) or {}
    if talk.get("week") != week:
        talk = {"week": week, "rejections": 0}
    if talk.get("rejections", 0) >= 2:
        return {"result": "closed", "message": f"{driver_name} isn't taking calls from you again this week."}, None
    ask, pref_years, note = engine.driver_asking_terms(driver_name)
    if ask is None and not extending:
        return {"result": "refused", "message": note}, None
    if extending:
        if engine.is_driver_in_final_season(driver_name):
            return {"result": "refused", "message": f"{driver_name} is retiring after this season."}, None
        elsewhere = engine.signed_elsewhere_next_season(driver_name)
        if elsewhere:
            return {"result": "refused", "message": elsewhere}, None
        ask, pref_years = _extension_terms(driver_name)
    ask = engine._round_money(ask * engine._years_premium(years, pref_years))
    demand = engine.owner_stake_demand(driver_name)
    if demand and stake:
        ask = engine._round_money(ask * 0.9)  # a piece of the team is worth some salary
    floor = min(talk.get("counter") or ask, ask)
    if (salary >= floor or salary >= ask) and demand and not stake:
        return _stake_demand_result(driver_name, demand), None
    if salary >= floor or salary >= ask:
        if not extending and engine.team.get("budget", 0) < salary // 4:
            return None, f"You need a quarter of {engine.get_pronoun(driver_name, 'possessive')} first season's salary (${salary // 4:,}) in the bank to sign {engine.get_pronoun(driver_name, 'object')}."
        if demand and stake:
            salary = min(salary, ask)  # the stake comes with his 10% discount
        engine.sign_player_driver(driver_name, seat, salary, years, stake=demand if stake else 0)
        engine.note_player_contract(driver_name, car_number, years, "extension" if extending else "signing")
        verb = "extends with" if extending else "signs with"
        engine.add_team_news(f"{driver_name} {verb} {engine.team['team_name']}: {years} season{'s' if years != 1 else ''} at ${salary:,} a season.")
        talks.pop(driver_name, None)
        return {"result": "accepted", "message": f"{driver_name} accepts: {years} season{'s' if years != 1 else ''} at ${salary:,}.",
                "team": api_team_status()}, None
    if salary >= ask * 0.85 and not talk.get("counter"):
        counter = engine._round_money((salary + ask) / 2)
        talk["counter"] = counter
        talks[driver_name] = talk
        return {"result": "counter", "counter": counter,
                "message": f"{driver_name} counters at ${counter:,} a season for {years} season{'s' if years != 1 else ''}."}, None
    talk["rejections"] = talk.get("rejections", 0) + 1
    talks[driver_name] = talk
    left = 2 - talk["rejections"]
    msg = f"{driver_name} turns it down." + (" One more try this week." if left == 1 else " He's done talking until next week.".replace(" He's", f" {engine.get_pronoun(driver_name, 'subject').capitalize()}'s"))
    return {"result": "rejected", "message": msg}, None


def _stake_demand_result(driver_name, demand):
    pron = engine.get_pronoun(driver_name, "subject")
    return {"result": "stake_demand", "stake": demand,
            "message": f"{driver_name} likes the money, but {pron} wants {'an' if demand in (8, 11, 18) else 'a'} {demand}% ownership stake in the team to sign. "
                       f"Give it and {pron} takes 10% less salary, but {pron} can't be released and drives "
                       f"{engine.get_pronoun(driver_name, 'possessive')} car until {pron} retires."}


def api_release_driver(car_number):
    """Release the driver of one of the player's cars; the team pays half of
    what's left on his contract."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    if not seat or not seat.get("driver"):
        return None, f"Car #{car_number} doesn't have a driver to release."
    name = seat["driver"]
    if engine.has_owner_stake(name):
        return None, (f"{name} owns {engine.has_owner_stake(name)}% of the team and can't be released: "
                      f"{engine.get_pronoun(name, 'subject')} drives the #{car_number} until {engine.get_pronoun(name, 'subject')} retires.")
    cost = engine.driver_buyout_cost(name)
    if engine.team.get("budget", 0) < cost:
        return None, f"Releasing {name} means paying ${cost:,} of {engine.get_pronoun(name, 'possessive')} contract. You don't have it."
    if cost:
        engine.player_spend(cost, "buyouts")
    engine.release_player_driver(name, reason="released_by_owner")
    engine.add_team_news(f"{name} has been released" + (f" (${cost:,} buyout)." if cost else "."))
    # Teammates notice.
    for other in engine.player_team_driver_names():
        engine.team["morale"][other] = max(0, engine.team["morale"].get(other, 60) - engine.personnel_morale_hit(other, 3))
    return api_team_status(), None


def api_offer_decision(driver_name, decision):
    """Season over: match a rival's offer for one of the player's drivers,
    or let him go."""
    if engine.team is None:
        return None, "No player team exists yet."
    if decision not in ("match", "decline"):
        return None, "Choose match or decline."
    offers = {o["driver"]: o for o in engine.rival_offers_for_player_drivers()}
    if driver_name not in offers:
        return None, "There's no offer for that driver."
    engine.team.setdefault("offer_decisions", {})[driver_name] = decision
    return api_team_status(), None


# Older endpoints, kept working on top of the new system.
def api_teammate_candidates():
    market = api_driver_market()
    if market is None:
        return None
    rows = [{"name": r["name"], "type": r["type"], "skill": r["skill"], "age": r["age"], "cost": r["asking_salary"] or 0}
            for r in market["drivers"] if r["interested"]]
    return {"free_agents": [r for r in rows if r["type"] == "free_agent"][:15],
            "prospects": [r for r in rows if r["type"] == "prospect"][:10]}


def api_hire_teammate(seat_number, driver_name: str):
    ask, years, note = engine.driver_asking_terms(driver_name)
    if ask is None:
        return None, note
    result, error = api_negotiate_driver(driver_name, seat_number, ask, years)
    if error:
        return None, error
    if result.get("result") != "accepted":
        return None, result.get("message")
    return api_team_status(), None


def api_release_teammate(seat_number):
    return api_release_driver(seat_number)


# --- Crew chiefs and pit crews --------------------------------------------------------

def api_crew_chief_market():
    if engine.team is None:
        return None
    rows = []
    for cc in engine.team.get("cc_market") or []:
        salary, years, note = engine.crew_chief_asking_terms(cc)
        row = _cc_summary(cc)
        row.update({"asking_salary": salary, "asking_years": years, "interested": salary is not None, "note": note})
        rows.append(row)
    # The other teams' too: they can be hired away for a release fee.
    from . import crew_chiefs
    for cc, team_name, number, driver in crew_chiefs.everyone():
        if not team_name or team_name == engine.team.get("team_name"):
            continue
        salary, years, note = engine.crew_chief_asking_terms(cc, employed=True)
        row = _cc_summary(cc)
        row.update({"asking_salary": salary, "asking_years": years, "interested": salary is not None, "note": note, "team": team_name,
                    "car": str(number), "driver": driver, "fee": engine.crew_chief_buyout_cost(cc)})
        rows.append(row)
    rows.sort(key=lambda r: -r["overall"])
    return {"crew_chiefs": rows, "appeal": engine.player_team_appeal(), "budget": engine.team.get("budget")}


def api_hire_crew_chief(cc_id, car_number):
    """Hire a crew chief from the market at his asking terms for one of the
    player's cars (the current one, if any, is let go with a buyout)."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    if not seat:
        return None, f"Car #{car_number} isn't one of your cars."
    market = engine.team.get("cc_market") or []
    cc = next((c for c in market if c.get("id") == cc_id), None)
    from . import crew_chiefs
    theirs = None
    if not cc:
        theirs = next((c for c in crew_chiefs.data()["cars"].values() if c.get("id") == cc_id), None)
        cc = theirs
    if not cc:
        return None, "That crew chief isn't available."
    fee = engine.crew_chief_buyout_cost(theirs) if theirs else 0
    salary, years, note = engine.crew_chief_asking_terms(cc, employed=bool(theirs))
    if salary is None:
        return None, note
    key = engine._car_key(seat)
    current = (engine.team.get("crew_chiefs") or {}).get(key)
    buyout = engine.crew_chief_buyout_cost(current) if current else 0
    err = _require_money(buyout + fee + salary // max(1, len(engine.schedule)))
    if err:
        return None, err
    if current:
        if buyout:
            engine.player_spend(buyout, "buyouts")
        market.append({k: v for k, v in current.items() if k not in ("salary", "years", "chemistry", "hired_year", "starts_next_season")})
    if theirs:
        if fee:
            engine.player_spend(fee, "transfer_fees")
        crew_chiefs.lost_to_player(theirs)
    else:
        market.remove(cc)
    hired = {**cc}
    hired.pop("starts_next_season", None)
    driver = seat.get("driver")
    past = (engine.team.setdefault("cc_history", {})).get(driver, []) if driver else []
    hired.update({"salary": salary, "years": years, "hired_year": engine.current_year,
                  "chemistry": {driver: 45 if cc.get("id") in past else 30} if driver else {}})
    if engine.current_race >= len(engine.schedule):
        hired["starts_next_season"] = True  # hired after the last race
    engine.team.setdefault("crew_chiefs", {})[key] = hired
    if driver:
        engine.team["cc_history"].setdefault(driver, [])
        if cc.get("id") not in engine.team["cc_history"][driver]:
            engine.team["cc_history"][driver].append(cc.get("id"))
    engine.add_team_news(f"{cc['name']} is the new crew chief of the #{car_number} ({years} season{'s' if years != 1 else ''}, ${salary:,} a season).")
    return api_team_status(), None


def api_fire_crew_chief(car_number):
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    key = engine._car_key(seat) if seat else None
    current = (engine.team.get("crew_chiefs") or {}).get(key) if key else None
    if not current:
        return None, f"The #{car_number} has no crew chief to let go."
    buyout = engine.crew_chief_buyout_cost(current)
    if engine.team.get("budget", 0) < buyout:
        return None, f"Letting {current['name']} go means paying ${buyout:,}. You don't have it."
    if buyout:
        engine.player_spend(buyout, "buyouts")
    engine.team["crew_chiefs"].pop(key)
    engine.team.setdefault("cc_market", []).append({k: v for k, v in current.items() if k not in ("salary", "years", "chemistry", "hired_year", "starts_next_season")})
    driver = seat.get("driver")
    if driver:
        engine.team["morale"][driver] = max(0, engine.team["morale"].get(driver, 60) - engine.personnel_morale_hit(driver, 4))
    engine.add_team_news(f"Crew chief {current['name']} has been let go from the #{car_number}" + (f" (${buyout:,} buyout)." if buyout else "."))
    return api_team_status(), None


def api_sign_sponsor(car_number, name):
    """Take one of the car's sponsor offers as it stands."""
    _team_data, seat = _find_player_seat(car_number)
    if not seat:
        return None, f"Car #{car_number} isn't one of yours."
    offer = next((o for o in engine.sponsor_offers(seat) if o["name"] == name), None)
    if not offer:
        return None, f"{name} isn't offering a deal for the #{car_number} any more."
    engine.sign_sponsor(seat, offer)
    return api_team_status(), None


def api_renew_sponsor(car_number):
    _team_data, seat = _find_player_seat(car_number)
    if not seat or not engine.accept_sponsor_renewal(seat):
        return None, f"There's no renewal on the table for the #{car_number}."
    return api_team_status(), None


def api_upgrade_pit_crew(car_number):
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, seat = _find_player_seat(car_number)
    if not seat:
        return None, f"Car #{car_number} isn't one of your cars."
    pit = engine.team.setdefault("pit_crews", {}).setdefault(engine._car_key(seat), {"rating": engine.NEW_PIT_CREW_RATING})
    if pit["rating"] >= engine.PIT_CREW_MAX:
        return None, "This pit crew is already as good as it gets."
    cost = engine.pit_crew_upgrade_cost(pit["rating"])
    err = _require_money(cost)
    if err:
        return None, err
    engine.player_spend(cost, "pit_crew_upgrades")
    pit["rating"] = min(engine.PIT_CREW_MAX, pit["rating"] + engine.PIT_CREW_STEP)
    engine.add_team_news(f"The #{car_number} pit crew is now rated {pit['rating']}.")
    return api_team_status(), None




def _car_dev_view():
    cd = engine.car_dev()
    year = str(engine.current_year)
    fitted = set((cd.get("parts") or {}).get(year, []))
    parts = []
    for key, (area, label, gain, _, rel, desc) in engine.CAR_PARTS.items():
        parts.append({"key": key, "area": area, "label": label, "gain": round(gain * (1 + 0.05 * engine._facility_level_for(area)), 1),
                      "reliability": rel, "description": desc, "cost": engine.car_part_cost(key), "fitted": key in fitted})
    quotes = {}
    for area in tuple(engine.CAR_AREAS) + ("reliability",):
        for size in engine.CAR_PROJECT_SIZES:
            for aggressive in (False, True):
                if aggressive and area == "reliability":
                    continue
                q = engine.car_project_quote(area, size, aggressive)
                quotes[f"{area}:{size}:{int(aggressive)}"] = {k: q[k] for k in ("weeks", "cost", "target", "expected_low", "expected_high", "reliability_cost")}
    projects = [{"id": p["id"], "area": p["area"], "area_label": engine.CAR_AREA_LABELS[p["area"]],
                 "size": p["size"], "size_label": engine.CAR_PROJECT_SIZES[p["size"]][0], "aggressive": p.get("aggressive"),
                 "weeks_total": p["weeks_total"], "weeks_left": p["weeks_left"], "target": p["target"],
                 "refund": engine._round_money(p["cost"] * 0.25 * max(0, p["weeks_left"]) / max(1, p["weeks_total"]))}
                for p in cd["projects"]]
    facilities = []
    for key, (label, areas, desc) in engine.CAR_FACILITIES.items():
        lvl = cd["facilities"].get(key, 0)
        facilities.append({"key": key, "label": label, "level": lvl, "max_level": len(engine.FACILITY_COSTS),
                           "description": desc, "next_cost": engine.facility_upgrade_cost(key),
                           "upkeep": lvl * engine.FACILITY_UPKEEP_PER_LEVEL})
    ratings = engine.car_track_ratings(cd)
    return {
        "areas": [{"key": a, "label": engine.CAR_AREA_LABELS[a], "value": round(cd["areas"][a], 1)} for a in engine.CAR_AREAS],
        "tracks": [{"key": t, "label": engine.CAR_TRACK_LABELS[t], "value": ratings[t]} for t in engine.CAR_TRACK_WEIGHTS],
        "overall": round(engine.car_overall_rating(cd), 1),
        "reliability": round(cd["reliability"], 1),
        "reliability_factor": round(max(0.35, min(2.0, 1 + (engine.RELIABILITY_NEUTRAL - cd["reliability"]) / 50)), 2),
        "parts": parts, "projects": projects, "project_slots": engine.car_project_slots(),
        "quotes": quotes, "sizes": [{"key": k, "label": v[0]} for k, v in engine.CAR_PROJECT_SIZES.items()],
        "facilities": facilities,
        "rules_reset_share": engine.CAR_RULES_RESET_SHARE, "baseline": engine.CAR_RULES_BASELINE,
        "weights": engine.CAR_TRACK_WEIGHTS,
    }


def api_upgrade_shop_status():
    """What the Upgrade Shop needs: the team, the car's development (areas,
    track ratings, reliability, parts, projects, facilities) and the
    charter price."""
    status = api_team_status()
    if status is None:
        return None
    engine.sync_car_dev()
    return {"team": api_team_status(), "car": _car_dev_view(), "charter_cost": engine.USER_CHARTER_PURCHASE_COST}


def _shop_result():
    return api_upgrade_shop_status(), None


def api_buy_car_part(key):
    if engine.team is None:
        return None, "No player team exists yet."
    if key not in engine.CAR_PARTS:
        return None, "Unknown part."
    cd = engine.car_dev()
    if key in (cd["parts"].get(str(engine.current_year)) or []):
        return None, "That part is already on the car for this rules season."
    err = _require_money(engine.car_part_cost(key))
    if err:
        return None, err
    engine.buy_car_part(key)
    return _shop_result()


def api_start_car_project(area, size, aggressive=False):
    if engine.team is None:
        return None, "No player team exists yet."
    if area not in tuple(engine.CAR_AREAS) + ("reliability",) or size not in engine.CAR_PROJECT_SIZES:
        return None, "Unknown project."
    cd = engine.car_dev()
    if len(cd["projects"]) >= engine.car_project_slots():
        return None, f"Your shop can run {engine.car_project_slots()} projects at once. Wait for one to finish, or cancel one."
    q = engine.car_project_quote(area, size, aggressive)
    err = _require_money(q["cost"])
    if err:
        return None, err
    engine.start_car_project(area, size, aggressive)
    engine.add_team_news(f"Started a {engine.CAR_PROJECT_SIZES[size][0].lower()} {engine.CAR_AREA_LABELS[area].lower()} project"
                         f"{' (aggressive)' if q['aggressive'] else ''}: {q['weeks']} weeks, ${q['cost']:,}.")
    return _shop_result()


def api_cancel_car_project(pid):
    if engine.team is None:
        return None, "No player team exists yet."
    refund = engine.cancel_car_project(pid)
    if refund is None:
        return None, "No such project."
    return _shop_result()


def api_build_facility(key):
    if engine.team is None:
        return None, "No player team exists yet."
    if key not in engine.CAR_FACILITIES:
        return None, "Unknown facility."
    cost = engine.facility_upgrade_cost(key)
    if cost is None:
        return None, "That facility is already at its top level."
    err = _loan_blocks() or _require_money(cost)
    if err:
        return None, err
    engine.build_facility(key)
    lvl = engine.car_dev()["facilities"][key]
    engine.add_team_news(f"{engine.CAR_FACILITIES[key][0]} upgraded to level {lvl} (${cost:,}).")
    return _shop_result()


def api_buy_upgrade(upgrade_key: str):
    """Older clients: the three flat upgrades are gone (NMBeta-0.0.2.0)."""
    return None, "The Upgrade Shop has changed: use parts, R&D projects and facilities."


def api_buy_charter(car_number=None):
    """Mirrors buy_user_charter(). If car_number is given, charters that
    specific car on the player's team (e.g. a hired teammate's car);
    otherwise defaults to the player's own primary car."""
    if engine.team is None:
        return None, "No player team exists yet."
    team_data, primary_seat = engine.get_user_primary_seat(engine.team)
    if not team_data:
        return None, "Could not find your team's car."

    seat = primary_seat
    if car_number is not None:
        seat = next((s for s in team_data.get("seats", []) if str(s.get("number")) == str(car_number)), None)
    if not seat:
        return None, "Could not find that car on your team."
    if engine.is_chartered_seat(seat):
        return None, "That car already has a charter."
    charter_limit = engine.get_team_charter_limit(team_data)
    if engine.get_charter_count(team_data) >= charter_limit:
        return None, f"Your team already has the maximum of {charter_limit} charter{'s' if charter_limit != 1 else ''}."
    err = _loan_blocks() or _require_money(engine.USER_CHARTER_PURCHASE_COST)
    if err:
        return None, err

    engine.player_spend(engine.USER_CHARTER_PURCHASE_COST, "charters")
    engine.set_seat_status(seat, "chartered")
    seller = engine.give_up_charter_to_player()
    if seller:
        engine.add_team_news(f"You bought the charter from {seller} for the #{seat.get('number')}.")
    seat["open_full_time"] = False
    seat["player_team"] = True
    seat["prestige"] = max(seat.get("prestige", 60), team_data.get("car_rating", engine.team.get("car_rating", 70)))

    return api_team_status(), None


# ---------------------------------------------------------------------------
# Player team: Upgrade Driver
# ---------------------------------------------------------------------------
# 7 stats actually affect race outcomes (confirmed by reading run_qualifying/
# run_race directly, not assumed): "skill" (full weight every race),
# "intermediate"/"short_track"/"superspeedway"/"road_course" (weighted by
# the track being raced -- 0.25-0.45x normally, 0.55-1.0x equivalent on
# road courses specifically), "consistency" (straightforwardly reduces
# wreck chance and boosts performance, no downside), and "aggression"
# (boosts overtaking/performance above a threshold but ALSO raises wreck
# and spin chance above that same threshold -- a real risk/reward stat,
# not simply "higher is better" like the other six).
#
# Cost scales per point with the stat's CURRENT value (cheap early gains,
# steeply pricier approaching the elite tier real top drivers occupy --
# verified the real driver pool tops out around 94-99 on most stats, so
# upgrades are capped at 99 rather than the higher 120 ceiling aging/
# development mechanics use elsewhere, to keep the player in the same
# realistic range as the league's best, not beyond it).

DRIVER_STAT_LABELS = {
    "skill": "Overall Skill",
    "consistency": "Consistency",
    "aggression": "Aggression",
    "intermediate": "Intermediate",
    "short_track": "Short Track",
    "superspeedway": "Superspeedway",
    "road_course": "Road Course",
}

DRIVER_STAT_MIN = 60
DRIVER_STAT_MAX = 99


def _driver_stat_point_cost(current_value):
    """Cost in dollars for the NEXT +1 point on a stat currently at
    current_value. Exponential growth anchored at the practical floor (60),
    so going from 65->80 costs well under $1M (achievable within a season
    alongside Upgrade Team spending), while pushing toward 99 costs several
    million -- comparable to the priciest team upgrades, a genuine
    multi-season investment rather than a quick grind."""
    base = 15000
    growth = 1.09
    raw = base * (growth ** (current_value - 60))
    return max(5000, round(raw / 1000) * 1000)


def _driver_stat_total_cost(current_value, points):
    """Total cost to buy `points` consecutive +1 increments starting from
    current_value, respecting DRIVER_STAT_MAX (can't price/buy past it)."""
    total = 0
    value = current_value
    bought = 0
    while bought < points and value < DRIVER_STAT_MAX:
        total += _driver_stat_point_cost(value)
        value += 1
        bought += 1
    return total, bought


def _resolve_player_driver(driver_name=None):
    """Return the driver_data for an upgrade-driver action. Defaults to the
    player's own primary driver; if driver_name is given, it must belong to
    one of the player's own cars (primary or a hired teammate)."""
    if engine.team is None:
        return None
    owned = engine.player_team_driver_names()
    if not driver_name:
        # The primary car's driver, else the first car with one.
        driver_name = engine.team.get("driver") or (owned[0] if owned else None)
        if not driver_name:
            return None
    if driver_name not in owned:
        return None
    return engine.get_driver_data(driver_name)


def api_upgrade_driver_status(driver_name=None):
    """What the Upgrade Driver screen needs: current value, next-point
    cost, and cost-to-max for each of the 7 stats. Defaults to the
    player's own driver; pass driver_name to manage a hired teammate."""
    if engine.team is None:
        return None
    driver_data = _resolve_player_driver(driver_name)
    if not driver_data:
        return None

    stats = []
    for key, label in DRIVER_STAT_LABELS.items():
        current = driver_data.get(key, 75)
        # Clamp display for any stat that's (rarely) already above the
        # player-upgrade ceiling, e.g. a 120-cap category that aged up past
        # 99 naturally -- still shown, just not further purchasable.
        next_cost = _driver_stat_point_cost(current) if current < DRIVER_STAT_MAX else None
        cost_to_max, points_to_max = _driver_stat_total_cost(current, DRIVER_STAT_MAX - current) if current < DRIVER_STAT_MAX else (0, 0)
        stats.append({
            "key": key,
            "label": label,
            "current": current,
            "max": DRIVER_STAT_MAX,
            "next_point_cost": next_cost,
            "cost_to_max": cost_to_max if points_to_max > 0 else 0,
            "points_to_max": points_to_max,
        })

    return {
        "driver_name": driver_data.get("name"),
        "budget": engine.team.get("budget"),
        "stats": stats,
    }


def api_quote_driver_upgrade(stat_key: str, points: int, driver_name=None):
    """Returns the total cost to buy `points` increments of a stat, without
    actually buying -- lets the frontend show a live total as the user
    adjusts the quantity input before confirming."""
    if engine.team is None:
        return None, "No player team exists yet."
    if stat_key not in DRIVER_STAT_LABELS:
        return None, "Unknown stat."
    if points <= 0:
        return None, "Points must be positive."
    driver_data = _resolve_player_driver(driver_name)
    if not driver_data:
        return None, "Could not find that driver on your team."

    current = driver_data.get(stat_key, 75)
    total_cost, points_buyable = _driver_stat_total_cost(current, points)
    return {
        "stat": stat_key,
        "current": current,
        "requested_points": points,
        "points_buyable": points_buyable,
        "total_cost": total_cost,
        "capped": points_buyable < points,
        "new_value": current + points_buyable,
    }, None


def api_buy_driver_upgrade(stat_key: str, points: int, driver_name=None):
    """Buy `points` increments of a driver stat. If the player's budget
    can't cover the full requested amount, buys as many points as the
    budget allows (at least 1) rather than rejecting the whole purchase --
    mirrors how a player would actually want this to behave with a
    quantity input (e.g. they type 10 but can only afford 6)."""
    if engine.team is None:
        return None, "No player team exists yet."
    if stat_key not in DRIVER_STAT_LABELS:
        return None, "Unknown stat."
    if points <= 0:
        return None, "Points must be positive."
    driver_data = _resolve_player_driver(driver_name)
    if not driver_data:
        return None, "Could not find that driver on your team."

    current = driver_data.get(stat_key, 75)
    if current >= DRIVER_STAT_MAX:
        return None, f"{DRIVER_STAT_LABELS[stat_key]} is already at its maximum ({DRIVER_STAT_MAX})."

    budget = engine.team["budget"]
    if budget < 0:
        return None, "Your team is in debt. Clear it before spending more."
    value = current
    spent = 0
    bought = 0
    while bought < points and value < DRIVER_STAT_MAX:
        next_cost = _driver_stat_point_cost(value)
        if spent + next_cost > budget:
            break
        spent += next_cost
        value += 1
        bought += 1

    if bought == 0:
        cheapest = _driver_stat_point_cost(current)
        return None, f"Not enough money. The next point costs ${cheapest:,}."

    driver_data[stat_key] = value
    engine.player_spend(spent, "driver_development")

    return {
        "stat": stat_key,
        "points_bought": bought,
        "points_requested": points,
        "spent": spent,
        "new_value": value,
        "team": api_team_status(),
    }, None


# ---------------------------------------------------------------------------
# Commissioner Mode
# ---------------------------------------------------------------------------
# Soft league-management tools: constraints bias silly-season signing scores
# and team-closure candidates rather than forcing outcomes; rules scale the
# frequency of retirements/schedule changes/charter-market activity. Every
# change is recorded to the audit log via engine.log_commissioner_action().

COMMISSIONER_RULE_KEYS = {
    "retirement_multiplier": "Retirement rate",
    "schedule_change_multiplier": "Schedule change frequency",
    "charter_market_multiplier": "Charter market frequency",
}


def defunct_series_keys():
    """Series the player switched off after they'd crowned a champion in this
    league (the Olympics' medals have a page of their own)."""
    off = [k for k in engine.ALL_LOWER_SERIES_KEYS if not engine.is_series_enabled(k) and not engine.is_olympics(k)]
    return [k for k in off if any(isinstance(y, int) and rows and engine._lower_series_season_done(k, y)
                                  for y, rows in (engine.lower_series_standings_dict(k) or {}).items())]


def api_misc_defunct_series():
    """The champions of every defunct series, newest first: the league's own
    seasons, then (National, Truck, ARCA) the real-life ones before it."""
    out = []
    for key in defunct_series_keys():
        by_year = {}
        real = {}
        if key in ("national", "truck"):
            real = {y: [data[key]] for y, data in engine.REAL_LIFE_CHAMPIONS.items() if data.get(key)}
        elif key == "arca":
            real = engine.REAL_LIFE_ARCA_CHAMPIONS
        for year, champs in real.items():
            if not engine.is_real_life_history_year(year):
                continue
            number, name = champs[0][0], champs[0][1]
            by_year[year] = {"year": year, "driver": name, "number": number,
                             "number_colors": engine.real_life_champion_number_colors(year, name, number, key),
                             "wins": champs[0][2] if len(champs[0]) > 2 and isinstance(champs[0][2], int) else None,
                             "points": None, "real_life": True}
        seasons = 0
        titles = {name: by.get(key) or [] for name, by in engine.series_champions_by_driver().items()}
        champion_of = {y: name for name, ys in titles.items() for y in ys}
        for year, rows in (engine.lower_series_standings_dict(key) or {}).items():
            if not isinstance(year, int) or not rows or not engine._lower_series_season_done(key, year):
                continue
            name = champion_of.get(year) or engine.get_lower_series_champion(key, year=year)
            if not name or name == "N/A":
                continue
            seasons += 1
            row = rows.get(name) or {}
            by_year[year] = {"year": year, "driver": name, "number": row.get("number"),
                             "number_colors": row.get("number_colors"), "wins": row.get("wins"),
                             "points": row.get("points"), "real_life": False}
        champions = [by_year[y] for y in sorted(by_year, reverse=True)]
        if not seasons:
            continue
        count = {}
        for c in champions:
            count[c["driver"]] = count.get(c["driver"], 0) + 1
        most = max(count.values())
        ran = [c["year"] for c in champions if not c["real_life"]]
        out.append({"key": key, "name": engine.get_series_name(key), "first": min(by_year), "last": max(ran), "seasons": seasons,
                    "most_titles": {"titles": most, "drivers": sorted(n for n, k in count.items() if k == most)} if most > 1 else None,
                    "champions": champions})
    return out


def api_series_info():
    """Every series' name and whether it runs this season (and any change
    waiting for next season)."""
    rows = []
    editor_keys = {o["key"] for o in engine.editor_series_options()}
    defunct = set(defunct_series_keys())
    for key in engine.SERIES_KEYS:
        extra = engine.extra_series_defs.get(key) or {}
        has_history = key == "cup" or any((engine.lower_series_standings_dict(key) or {}).values())
        rows.append({
            "key": key,
            "name": engine.get_series_name(key),
            "default_name": engine.SERIES_DEFAULT_NAMES[key],
            # The label its results and stats are saved under.
            "label": engine.LOWER_SERIES_LABELS.get(key, "Cup Series"),
            "category": "cup" if key == "cup" else extra.get("category", "developmental"),
            "own_tracks": key != "cup" and engine.extra_series_own_tracks(key),
            "country": ", ".join(engine.extra_series_countries(key)) if extra else None,
            "custom": bool(extra) and not extra.get("builtin"),
            "races_per_weekend": extra.get("races_per_weekend", 1),
            # No stages (ARCA and the own-car series).
            "no_stages": key in ("arca",) + tuple(engine.OWN_CAR_SERIES),
            "own_cars": key in engine.OWN_CAR_SERIES,
            "enabled": engine.is_series_enabled(key),
            "next_season": (engine.series_enabled_next or {}).get(key),
            "can_disable": key != "cup",
            # Has it ever raced in this save (its stats stay on driver pages).
            "has_history": has_history,
            # Switched off after crowning a champion here (Misc. Stats).
            "defunct": key in defunct,
            "can_delete": bool(extra) and not extra.get("builtin") and not engine.extra_series_has_raced(key),
            "roster_editable": bool(extra) and engine.extra_series_roster_editable(key),
            # A driver can be put in it from the Editor.
            "editor_pick": key in editor_keys,
        })
    return {"series": rows, "applies_now": engine.series_toggle_applies_now(),
            "countries": ["Europe"] + sorted(engine.FOREIGN_COUNTRIES)}


# --- Commissioner: International and player-made series ----------------------

EXTRA_TRACK_TYPES = ("short_track", "intermediate", "road_course", "superspeedway", "dirt_track")


def _extra_series_detail(key):
    d = engine.extra_series_defs[key]
    tracks = []
    on_schedule = {}
    for i, name in enumerate(d.get("rounds") or []):
        on_schedule.setdefault(name, []).append(i + 1)
    for name, entry in (d.get("tracks") or {}).items():
        info = engine.extra_track_info(key, name)
        tracks.append({
            "name": name, "type": info["type"], "track_length": info["track_length"],
            "shared": bool(entry.get("shared")),
            "race_name": engine._extra_race_base_name(key, name, info["type"]),
            "laps": engine.extra_series_race_laps(key, info["type"], info["track_length"]),
            "rounds": on_schedule.get(name, []),
        })
    plan = engine.extra_series_plan(key)
    return {
        "key": key,
        "name": engine.get_series_name(key),
        "category": d.get("category"),
        "own_tracks": engine.extra_series_own_tracks(key),
        "country": d.get("country"),
        "countries": engine.extra_series_countries(key),
        "builtin": bool(d.get("builtin")),
        "enabled": engine.is_series_enabled(key),
        "races_per_weekend": d.get("races_per_weekend", 1),
        "race_miles": d.get("race_miles"),
        "road_course_miles": engine.extra_series_road_course_miles(d),
        "short_track_laps": d.get("short_track_laps"),
        "full_time_range": d.get("full_time_range"),
        "tracks": sorted(tracks, key=lambda t: t["name"].lower()),
        "rounds": list(d.get("rounds") or []),
        "weeks": [int(w) + 1 for w in d.get("weeks") or []],
        # Lengths the player set for single races: {track: [1st race, 2nd, ...]}.
        "race_lengths": d.get("race_lengths") or {},
        "track_units": {t["name"]: engine.extra_series_distance_unit(key, t["type"]) for t in tracks},
        "track_defaults": {t["name"]: [engine.extra_series_default_distance(key, t["type"], v) for v in range(6)] for t in tracks},
        "season": [{"race_number": i + 1, "week": s["week"] + 1, "track": s["track"], "race_name": s["race_name"]}
                   for i, s in enumerate(plan)],
        "cup_weeks": [{"week": i + 1, "track": r.get("name"), "type": r.get("type"),
                       "race_name": engine.get_race_display_name(r),
                       "unit": engine.extra_series_distance_unit(key, r.get("type")),
                       "default_length": engine.extra_series_default_distance(key, r.get("type"))}
                      for i, r in enumerate(engine.schedule)],
        "cup_tracks": sorted(n for n in engine.all_cup_track_names() if n),
        "other_series_tracks": sorted({n for k, other in engine.extra_series_defs.items() if k != key
                                       for n, t in (other.get("tracks") or {}).items() if not t.get("shared")}),
        "applies_now": engine.extra_series_schedule_applies_now(key),
        "has_raced": engine.extra_series_has_raced(key),
        "track_types": list(EXTRA_TRACK_TYPES),
        "roster_editable": engine.extra_series_roster_editable(key),
        "roster": engine.extra_series_roster_rows(key) if engine.extra_series_roster_editable(key) else [],
    }


def _clean_track_fields(data, require=True):
    out = {}
    if "type" in data or require:
        track_type = str(data.get("type") or "").strip()
        if track_type not in EXTRA_TRACK_TYPES:
            return None, f"Track type must be one of: {', '.join(EXTRA_TRACK_TYPES)}."
        out["type"] = track_type
    if "track_length" in data or require:
        try:
            length = float(data.get("track_length"))
        except (TypeError, ValueError):
            return None, "Track length must be a number."
        if not (0.1 <= length <= 5):
            return None, "Track length must be between 0.1 and 5 miles."
        out["track_length"] = length
    if "race_name" in data:
        out["race_name"] = " ".join(str(data.get("race_name") or "").split()) or None
    return out, None


def api_extra_series_action(action, key=None, data=None):
    """Commissioner's series tools: make a series ("create"), see one
    ("get"), change its settings/schedule ("update"), add/edit/remove its
    tracks ("add_track"/"update_track"/"remove_track"), or remove one the
    player made that has never raced ("delete")."""
    data = data or {}
    try:
        if action == "create":
            name = " ".join(str(data.get("name") or "").split())[:40]
            if not name:
                return None, "A series needs a name."
            taken = {engine.get_series_name(k).lower() for k in engine.SERIES_KEYS} \
                | {v.lower() for v in engine.LOWER_SERIES_LABELS.values()} | {"cup series"}
            if name.lower() in taken:
                return None, "Another series already has that name."
            category = data.get("category")
            if category not in engine.EXTRA_SERIES_CATEGORIES:
                return None, "Pick International or Development."
            countries = [c for c in (data.get("countries") or ([data.get("country")] if data.get("country") else []))]
            countries = list(dict.fromkeys(countries))
            if category == "international" and (not countries or any(c not in (["Europe"] + engine.FOREIGN_COUNTRIES) for c in countries)):
                return None, "Pick the countries the series' drivers come from."
            key = engine.create_extra_series(name, category, countries[0] if countries else None,
                                             data.get("races_per_weekend") or 1, countries=countries,
                                             own_tracks=bool(data.get("own_tracks")))
            engine.log_commissioner_action("series", f"{name} created ({'International' if category == 'international' else 'Development'})", series=key)
            return {"series": api_series_info(), "detail": _extra_series_detail(key)}, None
        if key not in engine.extra_series_defs:
            return None, "Unknown series."
        d = engine.extra_series_defs[key]
        label = engine.get_series_name(key)
        if action == "get":
            return {"detail": _extra_series_detail(key)}, None
        if action.startswith("roster_"):
            if not engine.extra_series_roster_editable(key):
                return None, "This series' drivers can only be set up before it races."
            if action == "roster_generate":
                engine.generate_extra_series_roster(key)
                msg = "starting drivers generated"
            elif action == "roster_add":
                engine.add_extra_series_driver(key, data)
                msg = f"driver {data.get('name')} added"
            elif action == "roster_update":
                engine.update_extra_series_driver(key, data.get("driver"), data.get("updates") or {})
                msg = f"driver {data.get('driver')} edited"
            elif action == "roster_remove":
                engine.remove_extra_series_driver(key, data.get("driver"))
                msg = f"driver {data.get('driver')} removed"
            else:
                return None, "Unknown action."
            engine.log_commissioner_action("series", f"{label}: {msg}", series=key)
            return {"detail": _extra_series_detail(key)}, None
        if action == "delete":
            engine.delete_extra_series(key)
            engine.log_commissioner_action("series", f"{label} removed", series=None)
            return {"series": api_series_info()}, None
        if action == "update":
            changed = []
            if "rounds" in data:
                rounds = [str(t) for t in data.get("rounds") or []]
                unknown = [t for t in rounds if t not in (d.get("tracks") or {})]
                if unknown:
                    return None, f"'{unknown[0]}' isn't one of this series' tracks."
                if len(rounds) > 40:
                    return None, "A season can have at most 40 races."
                d["rounds"] = rounds
                changed.append("schedule")
            if "weeks" in data:
                try:
                    weeks = sorted({int(w) - 1 for w in data.get("weeks") or []})
                except (TypeError, ValueError):
                    return None, "Weeks must be race numbers."
                d["weeks"] = [w for w in weeks if 0 <= w < 52]
                changed.append("schedule")
            if "race_lengths" in data:
                raw = data.get("race_lengths") or {}
                if not isinstance(raw, dict):
                    return None, "Race lengths must be by track."
                clean = {}
                for track, values in raw.items():
                    out = []
                    for v in (values or [])[:40]:
                        if v in (None, "", 0):
                            out.append(None)
                            continue
                        try:
                            v = int(v)
                        except (TypeError, ValueError):
                            return None, "Race lengths must be whole numbers."
                        if not (10 <= v <= 1000):
                            return None, "A race is 10 to 1,000 laps or miles."
                        out.append(v)
                    while out and out[-1] is None:
                        out.pop()
                    if out:
                        clean[str(track)] = out
                if clean != (d.get("race_lengths") or {}):
                    d["race_lengths"] = clean
                    changed.append("race lengths")
            if "races_per_weekend" in data:
                new_per = 2 if int(data.get("races_per_weekend") or 1) >= 2 else 1
                if new_per != int(d.get("races_per_weekend") or 1):
                    # Keep the weekends: each one now runs new_per races at its track.
                    weekends = engine.extra_series_weekends(key)
                    d["races_per_weekend"] = new_per
                    d["rounds"] = [g[0] for g in weekends for _ in range(new_per)]
                    d["doubleheaders_checked"] = True
                    changed.append("races per weekend")
            for field, low, high in (("race_miles", 25, 600), ("road_course_miles", 25, 600), ("short_track_laps", 25, 600)):
                if field in data:
                    try:
                        value = int(data[field])
                    except (TypeError, ValueError):
                        return None, "Race distances must be numbers."
                    if not (low <= value <= high):
                        return None, f"Race distances must be between {low} and {high}."
                    d[field] = value
                    changed.append("race distance")
            if "full_time_range" in data:
                try:
                    low, high = (int(x) for x in data["full_time_range"])
                except (TypeError, ValueError):
                    return None, "Full-time drivers must be numbers."
                if not (5 <= low <= high <= 36):
                    return None, "Full-time drivers: between 5 and 36 (fewest first)."
                d["full_time_range"] = [low, high]
                changed.append("full-time drivers")
            if "own_tracks" in data and not d.get("builtin") and d.get("category") != "international":
                own = bool(data.get("own_tracks"))
                if own != bool(d.get("own_tracks")):
                    d["own_tracks"] = own
                    changed.append("own tracks" if own else "Cup schedule")
            if "countries" in data and not d.get("builtin") and d.get("category") == "international":
                countries = list(dict.fromkeys(data.get("countries") or []))
                if not countries or any(c not in (["Europe"] + engine.FOREIGN_COUNTRIES) for c in countries):
                    return None, "Pick at least one country."
                d["countries"], d["country"] = countries, countries[0]
                changed.append("countries")
            now = engine.apply_extra_series_definition_change(key)
            if changed:
                engine.log_commissioner_action("series", f"{label}: {', '.join(dict.fromkeys(changed))} changed"
                                               + ("" if now else " (from next season)"), series=key)
            return {"detail": _extra_series_detail(key), "applies_now": now}, None
        if action == "add_track":
            name = " ".join(str(data.get("name") or "").split())[:40]
            if not name:
                return None, "The track needs a name."
            if name in (d.get("tracks") or {}):
                return None, f"{label} already races at {name}."
            if data.get("shared"):
                if name in engine.all_cup_track_names():
                    cup = engine._cup_track_copy(name)
                    entry = {"name": name, "type": cup.get("type"), "track_length": cup.get("track_length"), "shared": True}
                else:
                    other = next(((o.get("tracks") or {}).get(name) for o in engine.extra_series_defs.values()
                                  if name in (o.get("tracks") or {}) and not (o.get("tracks") or {})[name].get("shared")), None)
                    if not other:
                        return None, f"There's no track named '{name}'."
                    entry = {"name": name, "type": other.get("type"), "track_length": other.get("track_length"), "shared": True}
            else:
                if name in engine.all_track_names_everywhere():
                    return None, f"There's already a track named '{name}' (add it as an existing track instead)."
                fields, err = _clean_track_fields(data)
                if err:
                    return None, err
                entry = {"name": name, "type": fields["type"], "track_length": fields["track_length"]}
                if fields.get("race_name"):
                    entry["race_name"] = fields["race_name"]
            d.setdefault("tracks", {})[name] = entry
            if data.get("add_to_schedule"):
                per = max(1, int(d.get("races_per_weekend") or 1))
                d.setdefault("rounds", []).extend([name] * per)
            now = engine.apply_extra_series_definition_change(key)
            engine.log_commissioner_action("series", f"{label}: {name} added", series=key)
            return {"detail": _extra_series_detail(key), "applies_now": now}, None
        if action == "update_track":
            name = str(data.get("track") or "")
            entry = (d.get("tracks") or {}).get(name)
            if not entry:
                return None, "Track not found."
            fields, err = _clean_track_fields(data, require=False)
            if err:
                return None, err
            if entry.get("shared"):
                fields.pop("type", None)
                fields.pop("track_length", None)
            new_name = " ".join(str(data.get("new_name") or name).split())[:40] or name
            if new_name != name:
                if entry.get("shared"):
                    return None, "Rename a shared track where it belongs (the Editor for Cup tracks)."
                if new_name in engine.all_track_names_everywhere():
                    return None, f"There's already a track named '{new_name}'."
                engine.rename_track_in_extra_series(name, new_name)
                entry = d["tracks"][new_name]
            for f, v in fields.items():
                if f == "race_name" and not v:
                    entry.pop("race_name", None)
                else:
                    entry[f] = v
            now = engine.apply_extra_series_definition_change(key)
            return {"detail": _extra_series_detail(key), "applies_now": now}, None
        if action == "remove_track":
            name = str(data.get("track") or "")
            if name not in (d.get("tracks") or {}):
                return None, "Track not found."
            plan = engine.extra_series_plan(key)
            if not engine.extra_series_schedule_applies_now(key) and any(s["track"] == name for s in plan):
                return None, f"{name} is on this season's schedule, which has already started. Remove it after the season."
            d["tracks"].pop(name)
            d["rounds"] = [t for t in d.get("rounds") or [] if t != name]
            engine.apply_extra_series_definition_change(key)
            engine.log_commissioner_action("series", f"{label}: {name} removed", series=key)
            return {"detail": _extra_series_detail(key)}, None
        return None, "Unknown action."
    except ValueError as exc:
        return None, str(exc)


def api_update_series(key: str, name: str = None, enabled: bool = None):
    if key not in engine.SERIES_KEYS:
        return None, "Unknown series."
    changed = []
    if name is not None:
        name = str(name).strip()[:40]
        if not name:
            return None, "A series needs a name."
        if any(engine.get_series_name(k).lower() == name.lower() for k in engine.SERIES_KEYS if k != key):
            return None, "Another series already has that name."
        old = engine.get_series_name(key)
        if name == engine.SERIES_DEFAULT_NAMES[key]:
            engine.series_names.pop(key, None)
        else:
            engine.series_names[key] = name
        if name != old:
            changed.append(f"{old} renamed {name}")
    if enabled is not None:
        if key == "cup":
            return None, "The Cup Series can't be turned off."
        now = engine.set_series_enabled(key, bool(enabled))
        label = engine.get_series_name(key)
        state_word = "on" if enabled else "off"
        changed.append(f"{label} turned {state_word}" + ("" if now else " from next season"))
    if changed:
        engine.log_commissioner_action("series", "; ".join(changed), series=key)
    return api_series_info(), None


def api_commissioner_status():
    return {
        "constraints": engine.commissioner_constraints,
        "rules": {**{k: 1.0 for k in COMMISSIONER_RULE_KEYS}, **engine.commissioner_rules},
        "rule_labels": COMMISSIONER_RULE_KEYS,
        "championship_format": engine.championship_format,
        "chase_active": engine.chase_active,
        "chase_field_size": engine.CHASE_FIELD_SIZE,
        "national_chase_field_size": engine.NATIONAL_SERIES_CHASE_FIELD_SIZE,
        "truck_chase_field_size": engine.TRUCK_SERIES_CHASE_FIELD_SIZE,
        "national_chase_races": engine.NATIONAL_SERIES_CHASE_RACES,
        "truck_chase_races": engine.TRUCK_SERIES_CHASE_RACES,
        "national_chase_active": engine.is_lower_series_chase_active("national"),
        "truck_chase_active": engine.is_lower_series_chase_active("truck"),
        "race_field_size": engine.MAX_RACE_FIELD_SIZE,
        "charter_system_enabled": engine.charter_system_enabled,
        "max_team_cars": engine.MAX_TEAM_CARS,
        "max_team_charters": engine.DEFAULT_CHARTER_LIMIT,
        "max_team_cars_range": list(engine.MAX_TEAM_CARS_RANGE),
        "silly_season_enabled": engine.silly_season_enabled,
        "stages_enabled": engine.stages_enabled,
        "stage_cautions_enabled": engine.stage_cautions_enabled,
        "points_system": list(engine.POINTS_SYSTEM),
        "chase_seed_points": list(engine.build_seed_points_table(engine.CHASE_FIELD_SIZE)),
        "default_chase_seed_points": engine.default_seed_points_table(engine.CHASE_FIELD_SIZE),
        "stage_points_system": list(engine.STAGE_POINTS_SYSTEM),
    }


def api_add_commissioner_constraint(constraint_type: str, driver: str = None, team: str = None):
    if constraint_type not in ("keep_driver_at_team", "protect_team"):
        return None, "Unknown constraint type."

    if team and not engine.get_team_by_name(team):
        return None, f"Unknown team: {team}."

    if constraint_type == "keep_driver_at_team":
        if not driver or not team:
            return None, "Both a driver and a team are required for this constraint."
        if not engine.get_driver_data(driver):
            return None, f"Unknown driver: {driver}."
    else:
        if not team:
            return None, "A team is required for this constraint."
        driver = None

    for c in engine.commissioner_constraints:
        if c.get("type") == constraint_type and c.get("driver") == driver and c.get("team") == team:
            return api_commissioner_status(), None  # already exists, no-op

    constraint = {"type": constraint_type, "driver": driver, "team": team, "created_year": engine.current_year}
    engine.commissioner_constraints.append(constraint)

    if constraint_type == "keep_driver_at_team":
        description = f"Commissioner: added constraint to keep {driver} at {team}."
    else:
        description = f"Commissioner: added constraint protecting {team} from closure or merger."
    engine.log_commissioner_action("constraint_added", description, constraint=constraint)

    return api_commissioner_status(), None


def api_remove_commissioner_constraint(constraint_type: str, driver: str = None, team: str = None):
    before = len(engine.commissioner_constraints)
    engine.commissioner_constraints[:] = [
        c for c in engine.commissioner_constraints
        if not (c.get("type") == constraint_type and c.get("driver") == driver and c.get("team") == team)
    ]
    if len(engine.commissioner_constraints) == before:
        return None, "Constraint not found."

    engine.log_commissioner_action(
        "constraint_removed",
        f"Commissioner: removed constraint ({constraint_type}, driver={driver or 'None'}, team={team or 'None'})."
    )
    return api_commissioner_status(), None


def api_update_commissioner_rules(rules: dict):
    changed = []
    for key, value in (rules or {}).items():
        if key not in COMMISSIONER_RULE_KEYS:
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            continue
        value = max(0.0, min(3.0, value))
        engine.commissioner_rules[key] = value
        changed.append(f"{COMMISSIONER_RULE_KEYS[key]} set to {value:.2f}x")

    if changed:
        engine.log_commissioner_action("rules_updated", "Commissioner: " + "; ".join(changed) + ".")

    return api_commissioner_status(), None


def api_commissioner_update_format(
    championship_format: str = None,
    race_field_size: int = None,
    chase_field_size: int = None,
    points_system: list = None,
    stage_points_system: list = None,
    charter_system_enabled: bool = None,
    silly_season_enabled: bool = None,
    stages_enabled: bool = None,
    stage_cautions_enabled: bool = None,
    national_chase_field_size: int = None,
    truck_chase_field_size: int = None,
    chase_seed_points: list = None,
    max_team_cars: int = None,
    max_team_charters: int = None,
    number_of_charters: int = None,
):
    """Mid-game changes to the four Commissioner "format" settings.
    Anything left as None is unchanged. Field size, points, and charter
    system changes apply starting with the next race scored -- they just
    repoint the same MAX_RACE_FIELD_SIZE/POINTS_SYSTEM/
    STAGE_POINTS_SYSTEM/charter_system_enabled values everything else
    already reads live. Championship format can only be changed between
    seasons (while the Chase/Playoffs hasn't started yet this year) --
    switching formats partway through an active Chase/Playoffs would
    leave chase_field/playoff_round in a nonsensical state for whichever
    format wasn't running.
    """
    changed = []

    if charter_system_enabled is not None:
        charter_system_enabled = bool(charter_system_enabled)
        if charter_system_enabled != engine.charter_system_enabled:
            engine.charter_system_enabled = charter_system_enabled
            engine.init_league_charter_total()
            changed.append(f"Charter System turned {'on' if charter_system_enabled else 'off'}")

    if max_team_cars is not None or max_team_charters is not None:
        lo, hi = engine.MAX_TEAM_CARS_RANGE
        try:
            cars = engine.MAX_TEAM_CARS if max_team_cars is None else int(max_team_cars)
            charters = engine.DEFAULT_CHARTER_LIMIT if max_team_charters is None else int(max_team_charters)
        except (TypeError, ValueError):
            return None, "Max cars and max charters must be whole numbers."
        if not (lo <= cars <= hi):
            return None, f"Max cars per team must be between {lo} and {hi}."
        if not (1 <= charters <= cars):
            return None, f"Max charters per team must be between 1 and the max cars per team ({cars})."
        # Takes effect for new cars/charters right away; teams already over
        # a lowered limit are brought down to it in the next offseason.
        if cars != engine.MAX_TEAM_CARS:
            engine.MAX_TEAM_CARS = cars
            changed.append(f"max cars per team set to {cars}")
        if charters != engine.DEFAULT_CHARTER_LIMIT:
            engine.DEFAULT_CHARTER_LIMIT = charters
            changed.append(f"max charters per team set to {charters}")

    if number_of_charters is not None:
        lo, hi = engine.CHARTER_TOTAL_RANGE
        if not (lo <= int(number_of_charters) <= hi):
            return None, f"The number of charters must be between {lo} and {hi}."
        if engine.charter_system_enabled and int(number_of_charters) != engine.league_charter_total:
            engine.set_league_charter_total(number_of_charters)
            changed.append(f"number of charters set to {int(number_of_charters)}")

    if silly_season_enabled is not None:
        silly_season_enabled = bool(silly_season_enabled)
        if silly_season_enabled != engine.silly_season_enabled:
            engine.silly_season_enabled = silly_season_enabled
            changed.append(f"Silly Season turned {'on' if silly_season_enabled else 'off'}")

    if stages_enabled is not None:
        stages_enabled = bool(stages_enabled)
        if stages_enabled != engine.stages_enabled:
            engine.stages_enabled = stages_enabled
            changed.append(f"Stages turned {'on' if stages_enabled else 'off'}")

    if stage_cautions_enabled is not None:
        stage_cautions_enabled = bool(stage_cautions_enabled)
        if stage_cautions_enabled != engine.stage_cautions_enabled:
            engine.stage_cautions_enabled = stage_cautions_enabled
            changed.append(f"Stage cautions turned {'on' if stage_cautions_enabled else 'off'}")

    if championship_format is not None:
        if championship_format not in ("chase", "full_season", "playoffs"):
            return None, "Unknown championship format."
        if engine.chase_active and championship_format != engine.championship_format:
            return None, "Championship format can only be changed between seasons, not while the Chase/Playoffs is active."
        if championship_format != engine.championship_format:
            engine.championship_format = championship_format
            engine.chase_enabled = championship_format in ("chase", "playoffs")
            label = {"chase": "Chase", "full_season": "Full Season Championship", "playoffs": "Playoffs (2017-2025 format)"}[championship_format]
            changed.append(f"championship format set to {label}")

    if race_field_size is not None:
        try:
            race_field_size = int(race_field_size)
        except (TypeError, ValueError):
            return None, "Race field size must be a number."
        if not (20 <= race_field_size <= 43):
            return None, "Race field size must be between 20 and 43 cars."
        if race_field_size != engine.MAX_RACE_FIELD_SIZE:
            engine.MAX_RACE_FIELD_SIZE = race_field_size
            changed.append(f"race field size set to {race_field_size} cars")

    if chase_field_size is not None:
        try:
            chase_field_size = int(chase_field_size)
        except (TypeError, ValueError):
            return None, "Chase field size must be a number."
        if not (4 <= chase_field_size <= 40):
            return None, "Chase field size must be between 4 and 40 drivers."
        if engine.chase_active:
            return None, "Chase field size can only be changed between seasons, not while the Chase/Playoffs is active."
        if chase_field_size != engine.CHASE_FIELD_SIZE:
            engine.CHASE_FIELD_SIZE = chase_field_size
            # Keeps any custom starting points for the seeds that still
            # exist; new seeds continue the table (see build_seed_points_table()).
            engine.CHASE_SEED_POINTS = engine.build_seed_points_table(chase_field_size)
            changed.append(f"Chase/Playoff field size set to {chase_field_size} drivers")

    for series_key, label, value, attr in (
        ("national", "National Series", national_chase_field_size, "NATIONAL_SERIES_CHASE_FIELD_SIZE"),
        ("truck", "Truck Series", truck_chase_field_size, "TRUCK_SERIES_CHASE_FIELD_SIZE"),
    ):
        if value is None:
            continue
        try:
            value = int(value)
        except (TypeError, ValueError):
            return None, f"{label} Chase field size must be a number."
        if not (2 <= value <= 30):
            return None, f"{label} Chase field size must be between 2 and 30 drivers."
        if engine.is_lower_series_chase_active(series_key):
            return None, f"{label} Chase field size can't be changed while its Chase is underway."
        if value != getattr(engine, attr):
            setattr(engine, attr, value)
            changed.append(f"{label} Chase field size set to {value} drivers")

    if chase_seed_points is not None:
        if engine.chase_active:
            return None, "Chase starting points can only be changed between seasons, not while the Chase/Playoffs is active."
        if not isinstance(chase_seed_points, list) or len(chase_seed_points) != engine.CHASE_FIELD_SIZE:
            return None, f"Enter starting points for all {engine.CHASE_FIELD_SIZE} Chase seeds."
        values = []
        for val in chase_seed_points:
            try:
                val = int(val)
            except (TypeError, ValueError):
                return None, "Chase starting points must be whole numbers."
            if not (0 <= val <= 99999):
                return None, "Chase starting points must be between 0 and 99,999."
            values.append(val)
        if values != list(engine.CHASE_SEED_POINTS):
            engine.CHASE_SEED_POINTS = values
            changed.append("Chase starting points updated (" + ", ".join(str(v) for v in values[:3]) + ("..." if len(values) > 3 else "") + ")")

    if points_system is not None:
        if not isinstance(points_system, list) or not points_system:
            return None, "Points system must be a non-empty list."
        merged = list(engine.POINTS_SYSTEM)
        for i, val in enumerate(points_system):
            if i < len(merged) and isinstance(val, (int, float)):
                merged[i] = max(0, int(val))
        engine.POINTS_SYSTEM = merged
        changed.append("race points payout updated")

    if stage_points_system is not None:
        if not isinstance(stage_points_system, list) or not stage_points_system:
            return None, "Stage points system must be a non-empty list."
        merged = list(engine.STAGE_POINTS_SYSTEM)
        for i, val in enumerate(stage_points_system):
            if i < len(merged) and isinstance(val, (int, float)):
                merged[i] = max(0, int(val))
        engine.STAGE_POINTS_SYSTEM = merged
        changed.append("stage points payout updated")

    if changed:
        engine.log_commissioner_action("format_updated", "Commissioner: " + "; ".join(changed) + ".")

    return api_commissioner_status(), None


def api_commissioner_audit_log(limit: int = 200):
    return list(reversed(engine.commissioner_audit_log))[:limit]


# --- Commissioner -> Series: every series' settings ---------------------------

SERIES_SETTING_LABELS = {
    "stages": "stages", "stage_cautions": "stage cautions", "stage_lengths": "stage lengths",
    "min_age": "min age", "max_age": "max age", "max_field_size": "max field size",
    "points": "points system", "stage_points": "stage points", "fastest_lap_bonus": "fastest lap bonus",
    "lap_leader_bonus": "lap leader bonus", "most_laps_led_bonus": "most laps led bonus",
    "pole_bonus": "pole award bonus", "trophy": "championship trophy", "format": "championship format",
    "chase_qualifiers": "Chase qualifiers", "chase_races": "Chase races", "wild_cards": "wild cards",
    "double_points_finale": "double points finale", "chase_start_points": "Chase starting points",
    "playoff_qualifiers": "playoff qualifiers", "playoff_races": "playoff races", "round_length": "round length",
    "eliminations": "eliminations per round", "win_and_in": "win-and-in", "playoff_start_points": "playoff starting points",
    "playoff_points": "playoff points", "po_per_win": "playoff points per win", "po_per_stage": "playoff points per stage",
    "genders": "driver genders", "nationalities": "nationalities", "foreign_share": "foreign driver share",
    "nationality_mix": "nationalities", "home_states": "home states",
    "qualifying_format": "qualifying format", "heat_races": "heat races", "heat_main_cars": "cars in the main event",
    "require_full_time": "require full-time", "road_course_ringers": "road course ringers",
    "one_offs": "one-offs", "one_off_race": "one-off race",
    "dq_points_single": "DQ points penalty (single car)", "dq_points_team": "DQ points penalty (team)",
    "heat_points": "heat race points", "heat_points_table": "heat race points table",
    "promotions": "promotions", "promotion_dest": "promotion destination",
    "six_hours_class": "6 Hours of NASCAR class", "six_hours_count": "6 Hours of NASCAR drivers",
}
# Changing these mid-Chase/Playoffs would leave its field in a state that
# doesn't match the format.
CHAMPIONSHIP_SETTINGS = {"format", "require_full_time", "chase_qualifiers", "chase_races", "wild_cards", "chase_start_points",
                         "playoff_qualifiers", "playoff_races", "round_length", "eliminations", "win_and_in",
                         "playoff_start_points", "playoff_points", "po_per_win", "po_per_stage"}


def _series_postseason_running(key):
    return engine.chase_active if key == "cup" else engine.is_lower_series_chase_active(key)


def _series_settings_row(key):
    extra = engine.extra_series_defs.get(key) or {}
    settings = {name: engine.get_series_setting(key, name) for name in SERIES_SETTING_LABELS}
    settings["points"] = list(engine.series_points_table(key))
    settings["heat_points_table"] = engine.heat_race_points_table(key)
    if key == "cup":
        settings["one_off_race_options"] = engine.one_off_race_options()
    settings["stage_points"] = list(engine.series_stage_points_table(key))
    custom_points = (list(engine.POINTS_SYSTEM) != list(engine.DEFAULT_POINTS_SYSTEM)) if key == "cup" \
        else bool(engine.get_series_setting(key, "points"))
    custom_stage = (list(engine.STAGE_POINTS_SYSTEM) != list(engine.DEFAULT_STAGE_POINTS_SYSTEM)) if key == "cup" \
        else bool(engine.get_series_setting(key, "stage_points"))
    chase_q = int(engine.get_series_setting(key, "chase_qualifiers"))
    if key == "cup":
        chase_start = list(engine.build_seed_points_table(chase_q))
        custom_chase_start = chase_start != engine.default_seed_points_table(chase_q)
    else:
        own = engine.get_series_setting(key, "chase_start_points")
        base = engine.build_seed_points_table(chase_q)
        chase_start = ([int(v) for v in own] + base[len(own):])[:chase_q] if isinstance(own, list) and own else base
        custom_chase_start = bool(own)
    shape = engine.playoff_structure(key)
    settings.update({
        "chase_start_points": chase_start,
        "playoff_start_points": engine.playoff_round_bases(key),
        "nationalities": engine.get_series_setting(key, "nationalities") or [],
        "nationality_mix": engine.get_series_setting(key, "nationality_mix"),
        "follow_types": engine.get_series_setting(key, "follow_types"),
        "follow_types_pending": (engine.series_settings.get(key) or {}).get("follow_types_pending", False),
        "follows_cup": engine.series_follows_cup(key) if key != "cup" else False,
        "tournament": key != "cup" and engine.is_tournament(key),
        "olympics": key != "cup" and engine.is_olympics(key),
        "interval": int((engine.extra_series_defs.get(key) or {}).get("interval") or 1),
        "next_run": engine.next_tournament_year(key) if key != "cup" and engine.is_tournament(key) else None,
        "feeders": (engine.extra_series_defs.get(key) or {}).get("feeders"),
        # IROC's mix, as sources (what "no choice" means).
        "default_feeders": ["cup", "national", "truck", "arca", "ev"] + list(engine.INTL_SERIES_KEYS)
                           + list(engine.TOURNAMENT_OUTSIDE_SOURCES),
        "home_states": engine.get_series_setting(key, "home_states") or [],
    })
    out = {
        "key": key,
        "name": engine.get_series_name(key),
        "category": "cup" if key == "cup" else extra.get("category", "developmental"),
        "own_tracks": key != "cup" and bool(extra) and engine.extra_series_own_tracks(key),
        "builtin": key == "cup" or not extra or bool(extra.get("builtin")),
        "custom": bool(extra) and not extra.get("builtin"),
        "enabled": engine.is_series_enabled(key),
        "next_season": (engine.series_enabled_next or {}).get(key),
        "can_disable": key != "cup",
        "can_delete": bool(extra) and not extra.get("builtin") and not engine.extra_series_has_raced(key),
        "roster_editable": bool(extra) and engine.extra_series_roster_editable(key),
        "countries": engine.extra_series_countries(key) if extra.get("category") == "international" else [],
        "season_races": engine.series_season_race_count(key),
        "postseason_running": _series_postseason_running(key),
        "trophy_default": engine.series_trophy_name(key) if not settings.get("trophy") else None,
        "custom_points": custom_points,
        # "default" / "iroc" / "custom" (the IROC system, NMBeta 0.0.14.3).
        "points_mode": "iroc" if list(engine.series_points_table(key)) == engine.IROC_POINTS_SYSTEM
                       else ("custom" if custom_points else "default"),
        "default_points_iroc": engine.series_default_points_is_iroc(key),
        "iroc_points": list(engine.IROC_POINTS_SYSTEM),
        "custom_stage_points": custom_stage,
        "custom_chase_start_points": custom_chase_start,
        "custom_playoff_start_points": bool(engine.get_series_setting(key, "playoff_start_points")),
        "playoff_shape": shape,
        "default_min_age_note": DEFAULT_AGE_NOTES.get(key, "18"),
        "schedule_editor": ("cup" if key == "cup" else "weekly" if key in engine.LOWER_SERIES_KEYS
                            else "own_car" if key in ("ev", "junior") else "extra"),
        "settings": settings,
    }
    if key == "cup":
        out.update({"charter_system_enabled": engine.charter_system_enabled,
                    "max_team_cars": engine.MAX_TEAM_CARS, "max_team_charters": engine.DEFAULT_CHARTER_LIMIT,
                    "max_team_cars_range": list(engine.MAX_TEAM_CARS_RANGE),
                    "number_of_charters": engine.league_charter_total, "number_of_charters_range": list(engine.CHARTER_TOTAL_RANGE)})
    return out


# What a min age of 0 means for each series (its usual rules).
DEFAULT_AGE_NOTES = {
    "cup": "18, a hard minimum (18-20 year-olds need to be elite)",
    "national": "18",
    "truck": "16, or 18 on intermediates and superspeedways",
    "arca": "by track: 15 on short tracks and road courses, 17 on 1-mile tracks, 18 on bigger ones",
    "ev": "18",
    "junior": "15 to 17",
}


COUNTRY_ALIASES = {"United States": "USA", "U.S.": "USA", "US": "USA", "United Kingdom": "England", "UK": "England"}


def _driver_country(source):
    """A driver's country: their nationality, else the last part of their
    hometown ("Monterrey, Nuevo León, Mexico" -> Mexico)."""
    if not isinstance(source, dict):
        return None
    country = source.get("nationality")
    if not country:
        home = str(source.get("home") or "").strip()
        country = home.split(",")[-1].strip() if home else None
    if not country:
        return None
    return COUNTRY_ALIASES.get(country, country)


def api_driver_countries():
    """{driver name: country} for everyone the game knows (Settings ->
    Display Country shows a flag next to driver names)."""
    out = {}
    for group in (engine.retired_drivers_history, engine.iroc_outsiders(), engine.prospects, engine.drivers):
        for source in group or []:
            name = source.get("name") if isinstance(source, dict) else None
            country = _driver_country(source)
            if name and country:
                out[name] = country
    # Real drivers from before the league with no record of their own (NASCAR
    # History, Hall of Fame, all-time lists): their known country, and every
    # other one of them is American -- the frontend falls back to "_default"
    # for a name it doesn't find.
    for name, home in (engine.REAL_DRIVER_HOME_COUNTRIES or {}).items():
        out.setdefault(name, str(home).split(", ")[-1].strip())
    out["_default"] = "USA"
    return out


def api_series_settings():
    return {
        "series": [_series_settings_row(k) for k in engine.SERIES_KEYS],
        "applies_now": engine.series_toggle_applies_now(),
        "countries": ["Europe"] + sorted(engine.FOREIGN_COUNTRIES),
        "default_points": list(engine.DEFAULT_POINTS_SYSTEM),
        "default_stage_points": list(engine.DEFAULT_STAGE_POINTS_SYSTEM),
        "default_foreign_share": engine.foreign_prospect_percent(),
        "us_states": sorted(engine.GENERATED_HOME_STATE_WEIGHTS),
        "silly_season_enabled": engine.silly_season_enabled,
        "feeder_options": [{"key": "cup", "label": engine.get_series_name("cup")}]
            + [{"key": k, "label": engine.get_series_name(k)} for k in engine.ALL_LOWER_SERIES_KEYS if not engine.is_tournament(k)]
            + [{"key": k, "label": k, "outside": True} for k in engine.TOURNAMENT_OUTSIDE_SOURCES],
    }


def _int_in(value, low, high, label):
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a whole number.")
    if not (low <= value <= high):
        raise ValueError(f"{label} must be between {low} and {high}.")
    return value


def _int_list(values, label, low=0, high=99999, min_len=1, max_len=60):
    if not isinstance(values, list) or not (min_len <= len(values) <= max_len):
        raise ValueError(f"{label}: enter {min_len} to {max_len} values.")
    return [_int_in(v, low, high, label) for v in values]


def api_update_series_settings(key, data):
    """Change any of a series' settings (Commissioner -> Series). data maps
    setting -> value; "points"/"stage_points"/start points take a list, or
    None for the default. Championship settings are locked while that
    series' Chase/Playoffs is running."""
    if key not in engine.SERIES_KEYS:
        return None, "Unknown series."
    data = dict(data or {})
    label = engine.get_series_name(key)
    changed = []
    try:
        running = _series_postseason_running(key)
        if running and CHAMPIONSHIP_SETTINGS & set(data):
            raise ValueError(f"The {label} championship settings can't change while its "
                             f"{'Playoffs' if engine.series_postseason(key)[0] == 'playoffs' else 'Chase'} is underway.")
        set_ = engine.set_series_setting
        if "name" in data:
            _r, err = api_update_series(key, name=data.pop("name"))
            if err:
                raise ValueError(err)
        if "enabled" in data:
            _r, err = api_update_series(key, enabled=bool(data.pop("enabled")))
            if err:
                raise ValueError(err)
        if key == "cup":
            cup_format = {k: data.pop(k) for k in ("charter_system_enabled", "max_team_cars", "max_team_charters", "number_of_charters") if k in data}
            if cup_format:
                _r, err = api_commissioner_update_format(**cup_format)
                if err:
                    raise ValueError(err)
        if "category" in data:
            category = data.pop("category")
            extra = engine.extra_series_defs.get(key)
            if not extra or extra.get("builtin"):
                raise ValueError("Only a series you made can change type.")
            if category not in engine.EXTRA_SERIES_CATEGORIES:
                raise ValueError("Pick Developmental, International or Tournament.")
            if category != extra.get("category"):
                if engine.series_toggle_applies_now() is False and any(engine._extra_state(key)["results_history"]):
                    raise ValueError("A series that has raced this season can change type in the offseason.")
                extra["category"] = category
                if category == "international" and not extra.get("countries"):
                    extra["countries"], extra["country"] = ["Europe"], "Europe"
                if category == "tournament":
                    extra["full_time_range"] = [16, 16]
                    extra.setdefault("interval", 1)
                    extra.setdefault("interval_anchor", engine.current_year)
                engine.refresh_series_keys()
                engine.apply_extra_series_definition_change(key)
                changed.append("type set to " + {"international": "International", "tournament": "Tournament"}.get(category, "Developmental"))
        if "interval" in data:
            if not engine.is_tournament(key):
                raise ValueError("Only a tournament runs every few years.")
            try:
                years = int(data.pop("interval"))
            except (TypeError, ValueError):
                raise ValueError("Years between must be a whole number.")
            if not (1 <= years <= 20):
                raise ValueError("Years between must be 1 to 20.")
            start = engine.set_tournament_interval(key, years)
            changed.append(f"held every {years} year{'s' if years != 1 else ''} from {start}")
        if "feeders" in data:
            feeders = data.pop("feeders") or None
            if not engine.is_tournament(key) or engine.is_olympics(key):
                raise ValueError("Only a tournament (not the Olympics) picks where its drivers come from.")
            if feeders:
                valid = {"cup"} | set(engine.ALL_LOWER_SERIES_KEYS) | set(engine.TOURNAMENT_OUTSIDE_SOURCES)
                feeders = [f for f in dict.fromkeys(feeders) if f in valid and not engine.is_tournament(f)]
            engine.extra_series_defs[key]["feeders"] = feeders or None
            changed.append("driver sources")
        if "own_tracks" in data:
            own = bool(data.pop("own_tracks"))
            extra = engine.extra_series_defs.get(key)
            if not extra or extra.get("builtin") or extra.get("category") == "international":
                raise ValueError("Only a Development Series you made can choose its schedule.")
            if own != bool(extra.get("own_tracks")):
                extra["own_tracks"] = own
                engine.apply_extra_series_definition_change(key)
                changed.append("schedule set to " + ("its own tracks" if own else "follow the Cup schedule"))
        if "countries" in data:
            extra = engine.extra_series_defs.get(key) or {}
            if extra.get("category") != "international":
                raise ValueError("Only an International Series has nations represented.")
            countries = list(dict.fromkeys(data.pop("countries") or []))
            if not countries or any(c not in (["Europe"] + engine.FOREIGN_COUNTRIES) for c in countries):
                raise ValueError("Pick at least one country.")
            extra["countries"], extra["country"] = countries, countries[0]
            changed.append("nations represented")
        if "road_course_ringers" in data and key != "cup":
            raise ValueError("Road course ringers are a Cup Series setting.")
        if ("one_offs" in data or "one_off_race" in data) and key != "cup":
            raise ValueError("One-offs are a Cup Series setting.")
        if "six_hours_class" in data:
            cls = str(data.pop("six_hours_class") or "none")
            if cls != "none" and cls not in engine.SIX_HOURS_CLASS_CHOICES:
                raise ValueError("Pick a 6 Hours of NASCAR class.")
            if cls != engine.get_series_setting(key, "six_hours_class"):
                set_(key, "six_hours_class", cls)
                changed.append("6 Hours of NASCAR class")
        if "six_hours_count" in data:
            cnt = _int_in(data.pop("six_hours_count"), 1, 20, "6 Hours of NASCAR drivers")
            if cnt != engine.get_series_setting(key, "six_hours_count"):
                set_(key, "six_hours_count", cnt)
                changed.append(f"{cnt} drivers to the 6 Hours of NASCAR")
        if "promotion_dest" in data:
            dest = str(data.pop("promotion_dest") or "")
            if dest not in ("arca", "truck", "national"):
                raise ValueError("Promotions go to the ARCA, Truck or National Series.")
            if dest != engine.get_series_setting(key, "promotion_dest"):
                set_(key, "promotion_dest", dest)
                changed.append(f"promotions to the {engine.get_series_name(dest)}")
        if "one_off_race" in data:
            race = str(data.pop("one_off_race") or "")
            if race not in engine.one_off_race_options():
                raise ValueError("Pick a race on the Cup schedule.")
            if race != engine.get_series_setting(key, "one_off_race"):
                set_(key, "one_off_race", race)
                changed.append(f"one-off race {race}")
        for name in ("dq_points_single", "dq_points_team"):
            if name in data:
                pair = data.pop(name)
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    raise ValueError("Give a low and a high number of points.")
                lo, hi = _int_in(pair[0], 0, 1000, "Penalty points"), _int_in(pair[1], 0, 1000, "Penalty points")
                if lo > hi:
                    lo, hi = hi, lo
                if [lo, hi] != list(engine.get_series_setting(key, name) or []):
                    set_(key, name, [lo, hi])
                    changed.append(f"{SERIES_SETTING_LABELS[name]} {lo}-{hi}")
        if "heat_points_table" in data:
            table = data.pop("heat_points_table")
            if table is None:
                set_(key, "heat_points_table", None)
            else:
                if isinstance(table, str):
                    table = [t for t in table.replace(" ", "").split(",") if t]
                if not isinstance(table, list) or not (1 <= len(table) <= 40):
                    raise ValueError("Enter 1 to 40 heat race point values.")
                table = [_int_in(v, 0, 100, "Heat race points") for v in table]
                set_(key, "heat_points_table", table)
            changed.append("heat race points table")
        for name in ("stages", "stage_cautions", "double_points_finale", "playoff_points",
                     "require_full_time", "road_course_ringers", "heat_points", "one_offs", "promotions"):
            if name in data:
                value = bool(data.pop(name))
                if value != bool(engine.get_series_setting(key, name)):
                    set_(key, name, value)
                    changed.append(f"{SERIES_SETTING_LABELS[name]} {'on' if value else 'off'}")
        if "stage_lengths" in data:
            lengths = data.pop("stage_lengths")
            if not isinstance(lengths, list) or len(lengths) != 2:
                raise ValueError("Enter both stage lengths.")
            first = _int_in(lengths[0], 5, 80, "Stage 1's length")
            second = _int_in(lengths[1], 5, 80, "Stage 2's length")
            if first + second > 90:
                raise ValueError("Stages 1 and 2 can be at most 90% of the race (the final stage is the rest).")
            set_(key, "stage_lengths", [first, second])
            changed.append(f"stage lengths {first}%/{second}%")
        for name, low, high in (("min_age", 0, 99), ("max_age", 0, 99), ("fastest_lap_bonus", 0, 50),
                                ("lap_leader_bonus", 0, 50), ("most_laps_led_bonus", 0, 50), ("pole_bonus", 0, 50),
                                ("wild_cards", 0, 40), ("po_per_win", 0, 50), ("po_per_stage", 0, 50)):
            if name in data:
                value = _int_in(data.pop(name), low, high, SERIES_SETTING_LABELS[name].capitalize())
                if value != engine.get_series_setting(key, name):
                    set_(key, name, value)
                    changed.append(f"{SERIES_SETTING_LABELS[name]} {value}")
        min_age, max_age = engine.get_series_setting(key, "min_age"), engine.get_series_setting(key, "max_age")
        if key == "cup" and min_age and min_age < engine.MIN_CUP_DRIVER_AGE:
            set_(key, "min_age", engine.MIN_CUP_DRIVER_AGE)   # 18 is a hard minimum in Cup
            min_age = engine.MIN_CUP_DRIVER_AGE
        if min_age and max_age and max_age < min_age:
            raise ValueError("The max age can't be below the min age.")
        if "max_field_size" in data:
            low, high = (20, 43) if key == "cup" else (4, 50)
            value = _int_in(data.pop("max_field_size"), low, high, "Max field size")
            if value != engine.get_series_setting(key, "max_field_size"):
                set_(key, "max_field_size", value)
                changed.append(f"max field size {value}")
        for name, default in (("points", engine.DEFAULT_POINTS_SYSTEM), ("stage_points", engine.DEFAULT_STAGE_POINTS_SYSTEM)):
            if name in data:
                value = data.pop(name)
                if value is None:
                    value = list(default) if key == "cup" else None
                else:
                    value = _int_list(value, SERIES_SETTING_LABELS[name].capitalize(), 0, 500, 1, 60)
                set_(key, name, value)
                changed.append(f"{SERIES_SETTING_LABELS[name]} "
                               + ("set to IROC" if name == "points" and value == engine.IROC_POINTS_SYSTEM
                                  else "reset to default" if value is None or value == list(default) else "customized"))
        if "trophy" in data:
            value = " ".join(str(data.pop("trophy") or "").split())[:60]
            set_(key, "trophy", value)
            changed.append(f"trophy: {engine.series_trophy_name(key)}")
        if "genders" in data:
            value = data.pop("genders")
            if value not in engine.GENDER_OPTIONS:
                raise ValueError("Pick Male, Female or All.")
            set_(key, "genders", value)
            changed.append(f"driver genders: {value}")
        if "follow_types" in data:
            kinds = data.pop("follow_types") or None
            if not engine.series_follows_cup(key):
                raise ValueError("Only a series that follows the Cup schedule can pick the kinds of track it races.")
            if kinds:
                kinds = [k for k in dict.fromkeys(kinds)]
                if any(k not in engine.FOLLOW_TRACK_TYPES for k in kinds):
                    raise ValueError("Unknown kind of track.")
            own = engine.series_settings.setdefault(key, {})
            if engine.series_toggle_applies_now():
                own.pop("follow_types_pending", None)
                if kinds:
                    own["follow_types"] = kinds
                else:
                    own.pop("follow_types", None)
                if key in engine.extra_series_defs:
                    engine.apply_extra_series_definition_change(key)
                changed.append("kinds of track")
            else:
                own["follow_types_pending"] = kinds
                changed.append("kinds of track (from next season)")
        if "nationality_mix" in data:
            mix = data.pop("nationality_mix")
            if mix:
                if not isinstance(mix, dict):
                    raise ValueError("Nationalities must be countries with percentages.")
                clean = {}
                for country, pct in mix.items():
                    if country != "USA" and country not in engine.FOREIGN_COUNTRIES and country != "Europe":
                        raise ValueError(f"Unknown country: {country}.")
                    try:
                        pct = float(pct)
                    except (TypeError, ValueError):
                        raise ValueError("Each percentage must be a number.")
                    if pct < 0:
                        raise ValueError("Percentages can't be negative.")
                    if pct > 0:
                        clean[country] = pct
                total = sum(clean.values())
                if not total:
                    raise ValueError("Give at least one country a share.")
                # Stored as percentages of 100.
                mix = {c: round(v * 100 / total, 1) for c, v in clean.items()}
            if mix:
                set_(key, "nationality_mix", mix)
            else:  # back to the series' default
                (engine.series_settings.get(key) or {}).pop("nationality_mix", None)
            changed.append("nationalities")
        if "home_states" in data:
            states = data.pop("home_states") or None
            if states:
                states = [st for st in dict.fromkeys(states)]
                if any(st not in engine.GENERATED_HOME_STATE_WEIGHTS for st in states):
                    raise ValueError("Unknown state.")
            if states:
                set_(key, "home_states", states)
            else:  # back to the series' default
                (engine.series_settings.get(key) or {}).pop("home_states", None)
            changed.append("home states")
        if "nationalities" in data or "foreign_share" in data:
            countries = data.pop("nationalities", engine.get_series_setting(key, "nationalities"))
            share = data.pop("foreign_share", engine.get_series_setting(key, "foreign_share"))
            if countries:
                countries = list(dict.fromkeys(countries))
                if any(c not in engine.FOREIGN_COUNTRIES for c in countries):
                    raise ValueError("Unknown country.")
            if share is not None:
                try:
                    share = float(share)
                except (TypeError, ValueError):
                    raise ValueError("The foreign driver share must be a number.")
                if not (0 <= share <= 100):
                    raise ValueError("The foreign driver share must be between 0 and 100%.")
            set_(key, "nationalities", countries or None)
            set_(key, "foreign_share", share)
            changed.append("nationalities")
        # Championship.
        if "format" in data:
            fmt = data.pop("format")
            if fmt not in engine.CHAMPIONSHIP_FORMATS:
                raise ValueError("Unknown championship format.")
            if fmt != engine.series_postseason(key)[0]:
                set_(key, "format", fmt)
                changed.append(f"championship format {({'chase': 'Chase', 'playoffs': 'Playoffs', 'full_season': 'Full-Season'})[fmt]}")
        if "qualifying_format" in data:
            fmt = data.pop("qualifying_format")
            if fmt not in engine.QUALIFYING_FORMATS:
                raise ValueError("Unknown qualifying format.")
            if fmt != engine.series_qualifying_format(key):
                set_(key, "qualifying_format", fmt)
                changed.append(f"qualifying format {engine.QUALIFYING_FORMAT_LABELS[fmt]}")
        if "heat_main_cars" in data:
            raw = data.pop("heat_main_cars")
            value = None if raw in (None, "", 0) else _int_in(raw, 4, 50, "Cars in the main event")
            if value != engine.series_heat_main_cars(key):
                set_(key, "heat_main_cars", value)
                changed.append(f"{value} cars in the main event" if value else "every entry makes the main event")
        if "heat_races" in data:
            value = _int_in(data.pop("heat_races"), 2, 8, "Heat races")
            if value != int(engine.get_series_setting(key, "heat_races") or 4):
                set_(key, "heat_races", value)
                changed.append(f"{value} heat races")
        if "win_and_in" in data:
            value = data.pop("win_and_in")
            if value not in engine.WIN_AND_IN_MODES:
                raise ValueError("Unknown win-and-in setting.")
            set_(key, "win_and_in", value)
            changed.append(f"win-and-in: {value}")
        size_fields = [n for n in ("chase_qualifiers", "chase_races", "playoff_qualifiers", "playoff_races",
                                   "round_length", "eliminations") if n in data]
        if size_fields:
            races_total = max(2, engine.series_season_race_count(key))
            new = {n: engine.get_series_setting(key, n) for n in ("chase_qualifiers", "chase_races", "playoff_qualifiers",
                                                                 "playoff_races", "round_length", "eliminations")}
            for n in size_fields:
                new[n] = _int_in(data.pop(n), 1, 60, SERIES_SETTING_LABELS[n].capitalize())
            for prefix in ("chase", "playoff"):
                if new[f"{prefix}_qualifiers"] < 2:
                    raise ValueError("At least 2 drivers have to qualify.")
                if new[f"{prefix}_races"] >= races_total:
                    raise ValueError(f"The {label} runs {races_total} races: the "
                                     f"{'Chase' if prefix == 'chase' else 'Playoffs'} can be at most {races_total - 1} of them.")
            rounds = (new["playoff_races"] - 1) // max(1, new["round_length"])
            if new["playoff_qualifiers"] - rounds * new["eliminations"] < 2:
                raise ValueError(f"That cuts too many drivers: {rounds} round{'s' if rounds != 1 else ''} of "
                                 f"{new['eliminations']} from {new['playoff_qualifiers']} leaves fewer than 2 for the final round.")
            fmt_now = engine.series_postseason(key)[0]
            active_races = new["chase_races"] if fmt_now == "chase" else new["playoff_races"] if fmt_now == "playoffs" else 0
            if active_races and key == "cup" and engine.current_race > len(engine.schedule) - active_races:
                raise ValueError("This season's regular season is already past that point -- change it after the season.")
            if active_races and key != "cup":
                slots = engine.lower_series_season_slots(key)
                start = slots[-active_races] if len(slots) > active_races else None
                if start is not None and engine._lower_series_slot_run(key, start):
                    raise ValueError("This season's regular season is already past that point -- change it after the season.")
            for n in size_fields:
                if new[n] != engine.get_series_setting(key, n):
                    set_(key, n, new[n])
                    changed.append(f"{SERIES_SETTING_LABELS[n]} {new[n]}")
        if "chase_start_points" in data:
            value = data.pop("chase_start_points")
            n = int(engine.get_series_setting(key, "chase_qualifiers"))
            if value is None:
                value = engine.default_seed_points_table(n) if key == "cup" else None
            else:
                value = _int_list(value, "Chase starting points", 0, 99999, n, n)
            set_(key, "chase_start_points", value)
            changed.append("Chase starting points " + ("reset" if value is None else "updated"))
        if "playoff_start_points" in data:
            value = data.pop("playoff_start_points")
            if value is not None:
                count = engine.playoff_structure(key)["rounds"] + 1
                value = _int_list(value, "Playoff starting points", 0, 99999, count, count)
            set_(key, "playoff_start_points", value)
            changed.append("playoff starting points " + ("reset" if value is None else "updated"))
        if data:
            raise ValueError(f"Unknown setting: {', '.join(sorted(data))}.")
    except ValueError as exc:
        return None, str(exc)
    if changed:
        engine.log_commissioner_action("series", f"{engine.get_series_name(key)}: " + "; ".join(changed), series=key)
    return api_series_settings(), None


def api_own_car_schedule(key, weeks=None):
    """EV / Junior Series weekends (Commissioner -> Series -> Track Pool):
    every Cup weekend it can race (a road/street course or an oval with an
    infield road course; a short track), and whether it does. weeks: the
    1-based weeks it should race (only weeks still to come change)."""
    if key not in ("ev", "junior"):
        return None, "Unknown series."
    if weeks is not None:
        wanted = {int(w) - 1 for w in weeks}
        for i, race in enumerate(engine.schedule):
            if i < engine.current_race:
                continue
            off = [s for s in (race.get("series_off") or []) if s != key]
            if i not in wanted:
                off.append(key)
            if off:
                race["series_off"] = off
            else:
                race.pop("series_off", None)
        engine.log_commissioner_action("series", f"{engine.get_series_name(key)}: schedule changed", series=key)
    rows = []
    for i, race in enumerate(engine.schedule):
        possible = (engine.ev_series_track(race) if key == "ev" else engine.junior_series_track(race)) is not None
        if not possible:
            continue
        own = engine.own_car_series_track(key, race)
        rows.append({"week": i + 1, "track": race.get("name"), "cup_race": engine.get_race_display_name(race),
                     "race_name": ((own or engine.ev_series_track(race) if key == "ev" else own or engine.junior_series_track(race))
                                   or {}).get(key, {}).get("race_name"),
                     "races": own is not None, "locked": i < engine.current_race})
    return {"key": key, "name": engine.get_series_name(key), "weeks": rows}, None


# ---------------------------------------------------------------------------
# Editor
# ---------------------------------------------------------------------------

def api_editor_get_drivers():
    """All active drivers, free agents, AND prospects with their full
    editable fields. Prospects are included so the editor can adjust an
    up-and-coming driver's ratings/name before they're ever promoted to
    Cup -- previously only active drivers/free agents were editable here."""
    rows = []
    family_links = engine.family_links_lookup()
    for d in engine.drivers:
        name = d.get("name", "")
        team_name = engine.get_driver_team_name(name)
        number = engine.get_driver_number(name)
        _, sons, _ = family_links(name)
        rows.append({
            "name": name,
            "team": team_name,
            "number": number,
            "age": d.get("age"),
            "skill": d.get("skill"),
            "consistency": d.get("consistency"),
            "aggression": d.get("aggression"),
            "intermediate": d.get("intermediate"),
            "short_track": d.get("short_track"),
            "superspeedway": d.get("superspeedway"),
            "road_course": d.get("road_course"),
            **engine.personality_values(name),
            "contract_years": d.get("contract_years"),
            "is_player": d.get("is_player", False),
            "is_prospect": False,
            "gender": engine.get_driver_gender(name),
            "home": engine.get_driver_home(name),
            "signature_celebration": engine.signature_celebrations.get(name, ""),
            "father": d.get("father"),
            "brothers": d.get("brothers", []),
            "sons": sons,
            "lower_series": engine.get_driver_lower_series(name),
            "series_key": engine.driver_series_key(name),
            "lower_series_number": d.get("lower_series_number"),
            "lower_series_number_colors": d.get("lower_series_number_colors"),
        })
    for p in engine.prospects:
        _, sons, _ = family_links(p.get("name", ""))
        rows.append({
            "name": p.get("name", ""),
            "team": engine.normalize_prospect_team_name(p),
            "number": None,
            "age": p.get("age"),
            "skill": p.get("skill"),
            "consistency": p.get("consistency"),
            "aggression": p.get("aggression"),
            "intermediate": p.get("intermediate"),
            "short_track": p.get("short_track"),
            "superspeedway": p.get("superspeedway"),
            "road_course": p.get("road_course"),
            **engine.personality_values(p.get("name", "")),
            "contract_years": p.get("contract_years"),
            "is_player": False,
            "is_prospect": True,
            "prospect_label": engine.is_true_prospect(p),
            "series_label": engine.get_series_name(p["series_only"]) if p.get("series_only") else None,
            "gender": engine.get_driver_gender(p.get("name", "")),
            "home": engine.get_driver_home(p.get("name", "")),
            "signature_celebration": engine.signature_celebrations.get(p.get("name", ""), ""),
            "father": p.get("father"),
            "brothers": p.get("brothers", []),
            "sons": sons,
            "lower_series": engine.get_driver_lower_series(p.get("name", "")),
            "series_key": engine.driver_series_key(p.get("name", "")),
            "lower_series_number": p.get("lower_series_number"),
            "lower_series_number_colors": p.get("lower_series_number_colors"),
        })
    for r in engine.retired_drivers_history:
        _, sons, _ = family_links(r.get("name", ""))
        rows.append({
            "name": r.get("name", ""),
            "team": "Retired",
            "number": None,
            "age": r.get("age"),
            "skill": r.get("skill"),
            "consistency": r.get("consistency"),
            "aggression": r.get("aggression"),
            "intermediate": r.get("intermediate"),
            "short_track": r.get("short_track"),
            "superspeedway": r.get("superspeedway"),
            "road_course": r.get("road_course"),
            "contract_years": None,
            "is_player": False,
            "is_prospect": False,
            "is_retired": True,
            "gender": engine.get_driver_gender(r.get("name", "")),
            "home": engine.get_driver_home(r.get("name", "")),
            "signature_celebration": engine.signature_celebrations.get(r.get("name", ""), ""),
            "father": r.get("father"),
            "brothers": r.get("brothers", []),
            "sons": sons,
        })
    # Driver Editor groups: the Cup Series, each other series, free agents,
    # prospects (in no series yet) and retired drivers.
    for r in rows:
        key = r.get("series_key")
        if r.get("is_retired"):
            r["group"] = "retired"
        elif key:
            r["group"] = key
        elif r.get("team") == "Free Agent" and not r.get("is_prospect"):
            r["group"] = "free_agents"
        else:
            r["group"] = "prospects"
    rows.sort(key=lambda r: (r["team"] or "", r["name"]))
    return rows


def api_editor_get_teams():
    """Every team, including closed/historical ones -- flagged via
    is_closed so the frontend can show them distinctly (and offer
    REOPEN instead of SHUT DOWN)."""
    rows = []
    one_off_open = engine.daytona_one_off_open()
    one_offs = engine.daytona_one_off_entries()
    for t in engine.teams:
        owner_names = engine.get_team_driver_owner_names(t)
        seats = []
        for seat in t.get("seats", []):
            seats.append({
                "number": seat.get("number"),
                "driver": seat.get("driver", ""),
                "charter": engine.is_chartered_seat(seat),
                "entry_status": seat.get("entry_status", "open"),
                # The Editor only lists active cars (an inactive one is the
                # unused placeholder for a team's next car).
                "active": not engine.is_inactive_seat(seat),
                "number_colors": seat.get("number_colors"),
                "driver_owner": bool(seat.get("driver") and seat.get("driver") in owner_names),
            })
        rows.append({
            "name": t.get("name"),
            "short_name": engine.get_team_short_name(t),
            "manufacturer": t.get("manufacturer"),
            "car_rating": t.get("car_rating"),
            "seats": seats,
            "is_closed": bool(t.get("closed")),
            "closed_reason": t.get("closed_reason"),
            "development_car_number": engine.get_team_development_number(t),
            "max_cars": engine.MAX_TEAM_CARS,
            "max_charters": engine.get_team_charter_limit(t),
            "owners": _team_owner_rows(t),
            # Numbers this team's cars are about to switch to (Legacy's #48
            # -> #13 after the 2027 Daytona 500), so the Editor treats them
            # as taken too.
            "reserved_numbers": [
                str(entry[2]) for seat in t.get("seats", []) if seat.get("daytona_2027_special")
                for entry in engine.DAYTONA_2027_SPECIAL_ENTRIES
                if entry[0] == t.get("name") and str(entry[1]) == str(seat.get("number"))
            ] + [str(e["number"]) for e in one_offs if e.get("team") == t.get("name")],
            # The number the team's one-off cars run (kept year to year).
            "one_off_number": t.get("one_off_number"),
            # This season's Daytona 500-only cars (None outside Daytona week).
            "daytona_one_offs": ([{"number": e["number"], "driver": e["driver"]} for e in one_offs
                                  if e.get("team") == t.get("name")] if one_off_open else None),
        })
    rows.sort(key=lambda r: (r["is_closed"], r["name"]))
    return rows


def api_editor_update_driver(name: str, updates: dict):
    """Apply edits to a driver OR prospect's fields. Supported keys for both:
    name, skill, consistency, aggression, intermediate, short_track,
    superspeedway, road_course, contract_years, age, gender ('male' or
    'female'), home ("State, USA" or a country; empty for the default),
    father (name or empty to clear), brothers (list or
    comma-separated string). Active drivers/free agents additionally
    support: team (move to a Cup seat), make_free_agent, retire. Prospects
    aren't on a Cup roster yet, so those three don't apply to them the same
    way -- "team" instead just updates their lower-series affiliate (free
    text, not validated against engine.teams)."""
    driver_data, is_prospect = engine.get_driver_or_prospect_record(name)
    is_retired = False
    if not driver_data:
        driver_data = next((r for r in engine.retired_drivers_history if r.get("name") == name), None)
        is_retired = driver_data is not None
    if not driver_data:
        return None, f"Driver '{name}' not found."

    def _apply_rename():
        nonlocal name
        if "new_name" in updates and updates["new_name"].strip():
            old_name = name
            new_name = updates["new_name"].strip()
            if new_name != old_name:
                # A rename that lands on another existing driver's exact
                # name would silently merge/overwrite that driver's stats
                # wherever names are used as dict keys (standings,
                # career_stats, etc), since a rename can't tell "the same
                # driver renamed again" apart from "collided with someone
                # else". Refuse it instead.
                name_taken = (
                    engine.get_driver_data(new_name) is not None
                    or new_name in engine.free_agents
                    or any(p.get("name") == new_name for p in engine.prospects)
                    or any(r.get("name") == new_name for r in engine.retired_drivers_history)
                )
                if name_taken:
                    return f"'{new_name}' is already in use by another driver or prospect. Choose a different name."
                # rename_driver_everywhere() already updates driver_data's
                # own "name" field too (driver_data is the same object
                # reachable via drivers/prospects/retired_drivers_history,
                # which it scans) -- setting it here FIRST used to cause a
                # double-substitution whenever new_name contained old_name
                # as a substring (e.g. appending "Jr."): the pre-set value
                # ("X Jr.") would itself still contain "X", so the
                # substring-replace pass below would match it AGAIN and
                # produce "X Jr. Jr.".
                engine.rename_driver_everywhere(old_name, new_name)
                name = new_name
        return None

    def _apply_stats():
        stat_keys = ["skill", "consistency", "aggression", "intermediate", "short_track",
                     "superspeedway", "road_course", "contract_years", "age"]
        for key in stat_keys:
            if key in updates:
                try:
                    value = int(updates[key])
                except (TypeError, ValueError):
                    continue
                if key == "age" and value < engine.MIN_CUP_DRIVER_AGE and engine.get_driver_team_name(driver_data.get("name")) not in (None, "", "Free Agent"):
                    value = engine.MIN_CUP_DRIVER_AGE   # a Cup driver is at least 18
                driver_data[key] = value
        if not is_retired:
            for key in ["popularity"] + engine.PERSONALITY_KEYS:
                if key in updates:
                    try:
                        engine.set_personality(driver_data.get("name", name), key, updates[key])
                    except (TypeError, ValueError):
                        continue

    def _apply_family():
        # "father"/"brothers" are stored directly on this record. "sons"
        # are derived (get_driver_family_links scans every other record
        # for a "father" pointing back here), so there's no direct "sons"
        # field to write -- adding a son means setting THAT driver's own
        # "father" field to this driver's name instead.
        if "father" in updates:
            father_name = (updates["father"] or "").strip()
            driver_data["father"] = father_name if father_name else None
        if "brothers" in updates:
            raw = updates["brothers"]
            if isinstance(raw, str):
                brothers_list = [b.strip() for b in raw.split(",") if b.strip()]
            elif isinstance(raw, list):
                brothers_list = [str(b).strip() for b in raw if str(b).strip()]
            else:
                brothers_list = []
            me = driver_data.get("name", name)
            # Only the listed ones keep him as a sibling (and get him if new
            # -- normalize below); a shared parent still makes siblings.
            for record in engine._all_family_records():
                if record.get("name") not in brothers_list and me in (record.get("brothers") or []):
                    record["brothers"] = [b for b in record["brothers"] if b != me]
                if record.get("name") == me:
                    record["brothers"] = list(brothers_list)
            driver_data["brothers"] = brothers_list
        if "father" in updates and not driver_data.get("father"):
            # Siblings share one parent: clearing it clears it for all of
            # them (otherwise normalizing copies it straight back).
            sibs = set(driver_data.get("brothers") or [])
            for record in engine._all_family_records():
                if record.get("name") in sibs or record.get("name") == driver_data.get("name", name):
                    record["father"] = None
        if "father" in updates or "brothers" in updates:
            engine.normalize_family_links()

    def _apply_celebration():
        # Free text that follows "[Winner] celebrates the win" in the Race
        # Events pop-up; blank clears it. Keyed by the (possibly renamed) name.
        if "signature_celebration" in updates:
            engine.set_signature_celebration(driver_data.get("name", name), updates["signature_celebration"])

    def _apply_home():
        # "State, USA" or a country, as get_driver_home() shows it. Blank
        # goes back to the default (real-life home, or the generated one).
        if "home" in updates:
            home = str(updates["home"] or "").strip()
            if home:
                driver_data["home"] = home
            else:
                driver_data.pop("home", None)
                driver_data["home"] = engine.get_driver_home(driver_data.get("name"))
            engine.sync_siblings_home(driver_data.get("name"))

    def _apply_gender():
        if "gender" in updates:
            gender = str(updates["gender"] or "").strip().lower()
            if gender in ("male", "female"):
                driver_data["gender"] = gender

    def _apply_lower_series_number():
        # A prospect/free agent racing the National or Truck Series
        # otherwise gets an auto-derived number each race (their Cup
        # affiliate's number, or an arbitrary stable-per-name fallback --
        # see build_lower_series_field()), which build_lower_series_field()
        # only falls back to when this isn't set. Colors default via the
        # normal number-color system once a number's set, same as any
        # other car number, unless explicitly given here too.
        if "lower_series_number" in updates:
            raw = str(updates["lower_series_number"] if updates["lower_series_number"] is not None else "").strip()
            driver_data["lower_series_number"] = raw or None
        if "lower_series_number_colors" in updates:
            colors = updates["lower_series_number_colors"]
            if isinstance(colors, dict) and all(k in colors for k in ("bg", "border", "text")):
                driver_data["lower_series_number_colors"] = colors

    if is_retired:
        if updates.get("unretire"):
            new_driver = engine.unretire_driver(name)
            if not new_driver:
                return None, f"Could not unretire '{name}'."
            return {"action": "unretired", "driver": new_driver.get("name", name)}, None
        error = _apply_rename()
        if error:
            return None, error
        _apply_stats()
        _apply_family()
        _apply_gender()
        _apply_home()
        _apply_celebration()
        return {"action": "updated", "driver": driver_data.get("name", name), "is_retired": True}, None

    if is_prospect and updates.get("series") and updates["series"] != engine.driver_series_key(name):
        error = engine.set_driver_series(name, updates["series"])
        if error:
            return None, error
    if is_prospect:
        error = _apply_rename()
        if error:
            return None, error
        if "team" in updates:
            driver_data["team"] = updates["team"]
            engine.reset_current_year_lower_series_numbers(name=driver_data.get("name"))
        _apply_stats()
        _apply_family()
        _apply_gender()
        _apply_home()
        _apply_lower_series_number()
        _apply_celebration()
        return {"action": "updated", "driver": driver_data.get("name", name), "is_prospect": True}, None

    # Another series
    if updates.get("series") and updates["series"] != engine.driver_series_key(name):
        error = engine.set_driver_series(name, updates["series"])
        if error:
            return None, error

    # Retire
    if updates.get("retire"):
        engine.retire_driver_from_free_agent_market(driver_data)
        engine.remove_driver_from_all_teams(name)
        if driver_data in engine.drivers:
            engine.drivers.remove(driver_data)
        return {"action": "retired", "driver": name}, None

    # Make free agent
    if updates.get("make_free_agent"):
        engine.remove_driver_from_all_teams(name)
        if name not in engine.free_agents:
            engine.free_agents.append(name)
        return {"action": "free_agent", "driver": name}, None

    # Move to team
    if "team" in updates:
        target_team_name = updates["team"]
        target_team = next((t for t in engine.teams if t.get("name") == target_team_name), None)
        if not target_team:
            return None, f"Team '{target_team_name}' not found."
        if (driver_data.get("age") or 99) < engine.MIN_CUP_DRIVER_AGE:
            return None, f"{name} is {driver_data.get('age')}: Cup drivers must be at least {engine.MIN_CUP_DRIVER_AGE}."
        # Find an empty seat or the first non-player seat
        empty_seat = next((s for s in target_team.get("seats", []) if not s.get("driver") and not engine.is_inactive_seat(s)), None)
        if not empty_seat:
            return None, f"No empty seat available at {target_team_name}."
        engine.remove_driver_from_all_teams(name)
        empty_seat["driver"] = name
        if name in engine.free_agents:
            engine.free_agents.remove(name)
        engine.ensure_driver_records(name)

    error = _apply_rename()
    if error:
        return None, error
    _apply_stats()
    _apply_family()
    _apply_gender()
    _apply_home()
    _apply_lower_series_number()
    _apply_celebration()

    return {"action": "updated", "driver": driver_data.get("name", name)}, None


def api_editor_add_car_to_team(team_name: str):
    """Add a new, empty (open, no driver) seat to an existing team -- the
    Editor's "Add Car" button. Picks an unused car number automatically;
    the player then assigns a driver, marks it chartered, sets colors,
    etc. through the normal seat-editing flow. Capped at the Commissioner's
    max cars per team (engine.MAX_TEAM_CARS), the same limit
    trim_team_to_four_cars() enforces everywhere else."""
    team_data = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not team_data:
        return None, f"Team '{team_name}' not found."
    if team_data.get("closed"):
        return None, f"'{team_name}' is closed -- reopen it first."
    seats = team_data.setdefault("seats", [])
    if sum(1 for s in seats if not engine.is_inactive_seat(s)) >= engine.MAX_TEAM_CARS:
        return None, f"'{team_name}' already has the maximum of {engine.MAX_TEAM_CARS} cars."
    one_offs = len(engine.team_daytona_one_offs(team_name))
    if one_offs and sum(1 for s in seats if not engine.is_inactive_seat(s)) + one_offs >= engine.MAX_TEAM_CARS:
        return None, (f"'{team_name}' is at the {engine.MAX_TEAM_CARS}-car limit counting its "
                      f"{engine.one_off_race_name()} one-off{'s' if one_offs != 1 else ''}. Remove one to add a car.")

    # The team's unused (inactive) car comes back first, under its number.
    inactive_seat = next((s for s in seats if engine.is_inactive_seat(s)), None)
    if inactive_seat is not None:
        inactive_seat.update({
            "driver": "",
            "charter": False,
            "chartered": False,
            "entry_status": "open",
            "open_full_time": False,
        })
        return {"action": "added_car", "team": team_name, "number": inactive_seat.get("number")}, None

    # Every other car's number is taken, inactive ones included (see
    # engine.get_available_extra_number()), and this team's own too.
    excluded_numbers = engine.get_all_used_car_numbers(include_inactive=True) | {str(s.get("number")) for s in seats}
    new_number = next((n for n in range(1, 100) if str(n) not in excluded_numbers), None)
    if new_number is None:
        return None, f"Couldn't find an available car number for '{team_name}'."

    new_seat = {
        "number": new_number,
        "driver": "",
        "prestige": max(45, team_data.get("car_rating", 75) - 10),
        "charter": False,
        "chartered": False,
        "entry_status": "open",
        "open_full_time": False,
    }
    seats.append(new_seat)
    return {"action": "added_car", "team": team_name, "number": new_number}, None


def api_editor_remove_car_from_team(team_name: str, seat_number):
    """Remove a specific seat/car from a team -- the Editor's "Remove Car"
    button. Deliberately allowed on closed teams too (no is_closed guard,
    unlike Add Car): this is the main way to manually clean up a team
    that got stuck with a leftover active seat after closing -- e.g. from
    the charter-sale-closure bug where the buyer pool ran dry partway
    through selling off every charter, marking the team closed anyway
    while it still held one it never actually sold."""
    team_data = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not team_data:
        return False, f"Team '{team_name}' not found."
    seats = team_data.get("seats", [])
    target_seat = next((s for s in seats if str(s.get("number")) == str(seat_number)), None)
    if not target_seat:
        return False, f"Car #{seat_number} not found on '{team_name}'."

    driver_name = target_seat.get("driver", "")
    if driver_name:
        if driver_name not in engine.free_agents:
            engine.free_agents.append(driver_name)

    if engine.is_chartered_seat(target_seat) and not team_data.get("closed"):
        # Removed on purpose: the league has one charter fewer.
        engine.adjust_league_charter_total(-1)
    seats.remove(target_seat)
    return True, None


def _editor_number_key(raw):
    """A car number as the Editor stores it: "00"/"08" keep their leading
    zero (distinct numbers); anything else is its plain integer text."""
    raw = str(raw).strip()
    if raw.isdigit() and len(raw) > 1 and raw.startswith("0"):
        return raw
    try:
        return str(int(raw))
    except (TypeError, ValueError):
        return raw


def _editor_car_number_conflicts(team_data, seat_updates):
    """Car numbers this save would duplicate: another team's active car (or
    a number one is about to switch to, like Legacy's #48 -> #13 after the
    2027 Daytona 500), or another of this team's own cars. Returns a list of
    messages (empty when the numbers are fine)."""
    new_numbers = {}
    for update in seat_updates:
        raw = str(update.get("new_number", "")).strip() if "new_number" in update else ""
        if raw:
            new_numbers[str(update.get("number"))] = _editor_number_key(raw)
    if not new_numbers:
        return []
    owners = {}
    for other in engine.teams:
        if other is team_data or other.get("closed"):
            continue
        for seat in other.get("seats", []):
            if engine.is_inactive_seat(seat):
                continue
            owners.setdefault(_editor_number_key(seat.get("number")), other.get("name"))
            if seat.get("daytona_2027_special"):
                for entry in engine.DAYTONA_2027_SPECIAL_ENTRIES:
                    if entry[0] == other.get("name") and str(entry[1]) == str(seat.get("number")):
                        owners.setdefault(_editor_number_key(entry[2]), other.get("name"))
    # This week's one-off cars (this team's too) hold their numbers.
    for e in engine.current_one_off_plan():
        owners.setdefault(_editor_number_key(e.get("number")),
                          f"the {engine.one_off_race_name()} one-off for {e.get('team')}")
    conflicts = []
    final_numbers = {}
    for seat in team_data.get("seats", []):
        if engine.is_inactive_seat(seat):
            continue
        current = str(seat.get("number"))
        final = new_numbers.get(current, _editor_number_key(current))
        if final in final_numbers:
            conflicts.append(f"#{final} would be used by two of this team's cars.")
        final_numbers[final] = current
        if current in new_numbers and final != _editor_number_key(current) and final in owners:
            conflicts.append(f"#{final} is already used by {owners[final]}.")
    return conflicts


def _clean_editor_owners(raw_owners):
    """Validate the Editor's owners list: [{"name", "since"}]. Blank rows are
    dropped; names must be unique; "since" is an optional year. Returns
    (owners, error)."""
    if not isinstance(raw_owners, list):
        return None, "Owners must be a list."
    cleaned, seen = [], set()
    for entry in raw_owners:
        if not isinstance(entry, dict):
            continue
        name = " ".join(str(entry.get("name") or "").split())
        if not name:
            continue
        if name.lower() in seen:
            return None, f"'{name}' is listed as an owner twice."
        seen.add(name.lower())
        since = entry.get("since")
        if since in (None, ""):
            since = None
        else:
            try:
                since = int(since)
            except (TypeError, ValueError):
                return None, f"{name}'s \"since\" year must be a year (e.g. {engine.current_year})."
            if not (1900 <= since <= engine.current_year + 1):
                return None, f"{name}'s \"since\" year must be between 1900 and {engine.current_year + 1}."
        cleaned.append({"name": name, "since": since})
    if not cleaned:
        return None, "A team needs at least one owner."
    return cleaned, None


def _apply_editor_owners(team_data, owners):
    """Replace the team's owners list. A driver racing for this team who is
    added becomes its driver-owner (same as ticking Owner on his car); a
    driver-owner who is removed stops being one."""
    team_data["owners"] = owners
    team_data["owners_merge_checked"] = True
    names = {o["name"] for o in owners}
    for seat in team_data.get("seats", []):
        driver = seat.get("driver")
        if seat.get("driver_owner") and seat.get("driver_owner") not in names:
            seat["driver_owner"] = None
        if driver and driver in names and not engine.is_inactive_seat(seat):
            seat["driver_owner"] = driver
    if team_data.get("driver_owner") and team_data.get("driver_owner") not in names:
        team_data["driver_owner"] = None


def api_editor_update_team(team_name: str, updates: dict):
    """Apply edits to a team. Supported keys: name, short_name, manufacturer,
    car_rating, seat_updates (list of {number, new_number, charter, driver,
    driver_owner})."""
    team_data = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not team_data:
        return None, f"Team '{team_name}' not found."

    # Charters after this save may not exceed the team's limit, and no car
    # may end up with a number another car already uses (both checked up
    # front, so a rejected save changes nothing).
    seat_updates = updates.get("seat_updates", []) or []
    number_conflicts = _editor_car_number_conflicts(team_data, seat_updates)
    if number_conflicts:
        return None, "Can't save: " + " ".join(dict.fromkeys(number_conflicts)) + " Pick a different number."
    new_owners = None
    if "owners" in updates and updates["owners"] is not None:
        new_owners, owners_error = _clean_editor_owners(updates["owners"])
        if owners_error:
            return None, owners_error
    charter_changes = {str(u.get("number")): bool(u["charter"]) for u in seat_updates if "charter" in u}
    if any(charter_changes.values()):
        projected = sum(
            1 for s in team_data.get("seats", [])
            if (charter_changes[str(s.get("number"))] if str(s.get("number")) in charter_changes else engine.is_chartered_seat(s))
        )
        limit = engine.get_team_charter_limit(team_data)
        if projected > limit and projected > engine.get_charter_count(team_data):
            return None, f"'{team_data.get('name')}' can have at most {limit} charter{'s' if limit != 1 else ''} (Commissioner setting)."

    if "one_off_number" in updates and updates["one_off_number"] is not None:
        one_off_error = engine.set_team_one_off_number(team_data, updates["one_off_number"])
        if one_off_error:
            return None, one_off_error
    if "daytona_one_offs" in updates and updates["daytona_one_offs"] is not None:
        one_off_error = engine.set_team_daytona_one_offs(team_data, updates["daytona_one_offs"])
        if one_off_error:
            return None, one_off_error

    if "development_car_number" in updates:
        # Validated up front, before any other edit is applied, so a bad
        # number can't leave the rest of this save half-applied. Teams are
        # allowed to share a Development Series Car number, so there's no
        # uniqueness check -- only one driver can run it in a given race,
        # which the lower-series field-building already guarantees.
        raw = str(updates["development_car_number"] if updates["development_car_number"] is not None else "").strip()
        if raw:
            if not raw.isdigit() or len(raw) > 2:
                return None, "The Development Series Car must be a 1-2 digit number."
            # Keep an intentional leading zero ("00"/"07" are real, distinct
            # numbers), same as the Cup seat number editing does.
            normalized = raw if (len(raw) > 1 and raw.startswith("0")) else str(int(raw))
            team_data["development_car_number"] = normalized
            # Marks it as the user's own choice so the designated defaults
            # (ensure_team_development_numbers()) never overwrite it.
            team_data["development_car_number_source"] = "user"
        else:
            # Blank resets to the team's designated default.
            team_data["development_car_number"] = None
            team_data["development_car_number_source"] = None
            engine.ensure_team_development_numbers()
        # Take effect on the next race rather than waiting for next season.
        # The team's full-time lower-series drivers keep their numbers; only
        # whoever holds the new Development Series Car number moves off it.
        engine.reset_current_year_lower_series_numbers(
            bump_number=engine.get_team_development_number(team_data)
        )

    if "new_name" in updates and updates["new_name"].strip():
        old_name = team_data["name"]
        new_name = updates["new_name"].strip()
        if new_name != old_name:
            clash = engine.get_team_by_name(new_name)
            if clash is not None and clash is not team_data:
                return None, f"There's already a team called '{new_name}'."
            # Same organization under a new name: rename_team_everywhere()
            # keeps its team history, manufacturer history and past seasons
            # (via former_names), and moves its prospects/development
            # drivers -- the Editor used to just swap the name, which left
            # the team looking brand new with none of its history.
            if not engine.rename_team_everywhere(old_name, new_name, allow_closed=True):
                return None, f"Couldn't rename '{old_name}'."
            engine.rename_daytona_one_off_team(old_name, new_name)
            if engine.team and engine.team.get("team_name") == old_name:
                engine.team["team_name"] = new_name
    if "short_name" in updates:
        # A blank short name is allowed -- get_team_short_name() falls back
        # to deriving one from the full name whenever this key is empty,
        # so clearing the field just resets to that default rather than
        # leaving the team with a literal empty short name everywhere it's
        # used in news/silly-season text.
        cleaned = (updates["short_name"] or "").strip()
        team_data["short_name"] = cleaned or engine.get_team_short_name({**team_data, "short_name": None})
    if "manufacturer" in updates:
        team_data["manufacturer"] = updates["manufacturer"]
    if "car_rating" in updates:
        try:
            team_data["car_rating"] = int(updates["car_rating"])
        except (TypeError, ValueError):
            pass

    if new_owners is not None:
        _apply_editor_owners(team_data, new_owners)

    # Each update's car is found before any number changes, so swapping two
    # of the team's numbers (#5 <-> #9) edits the right cars.
    ordered_seats = sorted(team_data.get("seats", []), key=lambda s: 1 if engine.is_inactive_seat(s) else 0)
    seat_targets = [
        (seat_update, next((s for s in ordered_seats if str(s.get("number")) == str(seat_update.get("number"))), None))
        for seat_update in updates.get("seat_updates", [])
    ]
    renumbered = False
    for seat_update, target_seat in seat_targets:
        if not target_seat:
            continue
        if str(seat_update.get("new_number", "")).strip():
            renumbered = True
        if "new_number" in seat_update:
            raw = str(seat_update["new_number"]).strip()
            if raw.isdigit() and len(raw) > 1 and raw.startswith("0"):
                # A plain int() cast here would silently strip an
                # intentional leading zero (int("00") == 0, int("01") == 1)
                # -- "00"/"01" are real, distinct NASCAR car numbers, not
                # just padded versions of "0"/"1", so preserve them as
                # given rather than normalizing away the leading zero.
                target_seat["number"] = raw
            else:
                try:
                    target_seat["number"] = int(raw)
                except (TypeError, ValueError):
                    pass
        if "charter" in seat_update:
            status = "chartered" if seat_update["charter"] else "open"
            was_chartered = engine.is_chartered_seat(target_seat)
            engine.set_seat_status(target_seat, status)
            if not team_data.get("closed"):
                # Charters added/removed in the Editor change the league's count.
                engine.adjust_league_charter_total(int(engine.is_chartered_seat(target_seat)) - int(was_chartered))
        if "driver_owner" in seat_update:
            previous_owner = target_seat.get("driver_owner")
            if seat_update["driver_owner"] and target_seat.get("driver"):
                target_seat["driver_owner"] = target_seat["driver"]
                # Made a driver-owner in the Editor: joins the owners list.
                engine.add_team_owner(team_data, target_seat["driver"], engine.current_year)
            else:
                target_seat["driver_owner"] = None
                if previous_owner:
                    engine.remove_team_owner(team_data, previous_owner)
            # Once seat-level ownership is edited directly, that becomes the
            # single source of truth for this team -- clear any legacy
            # team-level driver_owner so get_team_driver_owner_names()
            # doesn't keep reporting a stale owner alongside the new,
            # explicitly-set one(s).
            team_data["driver_owner"] = None
        if "colors" in seat_update and isinstance(seat_update["colors"], dict):
            colors = seat_update["colors"]
            if colors.get("bg") and colors.get("border"):
                engine.record_number_color_history(target_seat.get("number"), target_seat.get("number_colors"))
                target_seat["number_colors"] = {
                    "bg": colors["bg"],
                    "border": colors["border"],
                    "text": colors.get("text", colors["border"]),
                }
                # Freeze against sync_number_colors()'s driver-change check --
                # an editor-set color shouldn't get silently overwritten the
                # next time state loads, same as a player's own custom pick.
                target_seat["_number_colors_driver"] = target_seat.get("driver")

    if renumbered:
        # Another team's unused placeholder car that held a number this
        # team just took moves to a free number.
        own = {_editor_number_key(s.get("number")) for s in team_data.get("seats", []) if not engine.is_inactive_seat(s)}
        for other in engine.teams:
            if other is team_data:
                continue
            for seat in other.get("seats", []):
                if engine.is_inactive_seat(seat) and _editor_number_key(seat.get("number")) in own:
                    seat["number"] = engine.get_available_extra_number(other)

    return {"action": "updated", "team": team_data.get("name", team_name)}, None


def api_daytona_one_off_drivers():
    """Drivers the Editor can put in a Daytona 500 one-off car."""
    return {"open": engine.daytona_one_off_open(), "race": engine.one_off_race_name(),
            "drivers": engine.daytona_one_off_driver_choices()}


def api_editor_get_silly_season_events():
    """Return the current offseason events for editing (only meaningful
    when current_race == 0 and offseason events exist)."""
    events = list(engine.current_offseason_events)
    return {"events": events, "editable": engine.current_race == 0}


def api_editor_move_driver_to_team(driver_name: str, team_name: str, seat_number=None):
    """Move a driver to a specific team/seat for silly-season editing."""
    driver_data = engine.get_driver_data(driver_name)
    if not driver_data:
        return None, f"Driver '{driver_name}' not found."
    target_team = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not target_team:
        return None, f"Team '{team_name}' not found."

    seats = target_team.get("seats", [])
    if seat_number is not None:
        target_seat = next((s for s in seats if str(s.get("number")) == str(seat_number)), None)
    else:
        target_seat = next((s for s in seats if not s.get("driver") and not engine.is_inactive_seat(s)), None)

    if not target_seat:
        return None, "No suitable seat found."
    if driver_data.get("age", 99) < engine.MIN_CUP_DRIVER_AGE:
        return None, f"{driver_name} is {driver_data.get('age')}: Cup drivers must be at least {engine.MIN_CUP_DRIVER_AGE}."

    # Vacate old seat
    engine.remove_driver_from_all_teams(driver_name)
    if driver_name in engine.free_agents:
        engine.free_agents.remove(driver_name)

    # Evict whoever is currently in the target seat to free agents
    existing = target_seat.get("driver", "")
    if existing and existing != driver_name:
        if existing not in engine.free_agents:
            engine.free_agents.append(existing)

    target_seat["driver"] = driver_name
    engine.ensure_driver_records(driver_name)
    return {"action": "moved", "driver": driver_name, "team": team_name}, None


def api_editor_promote_prospect_to_team(prospect_name: str, team_name: str, seat_number=None):
    """Promote a prospect straight to an active Cup seat -- the manual
    equivalent of what promote_elite_prospects_to_chartered_seats() would
    otherwise decide on its own during a normal silly season."""
    prospect_data = next((p for p in engine.prospects if p.get("name") == prospect_name), None)
    if not prospect_data:
        return None, f"Prospect '{prospect_name}' not found."
    target_team = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not target_team:
        return None, f"Team '{team_name}' not found."

    seats = target_team.get("seats", [])
    if seat_number is not None:
        target_seat = next((s for s in seats if str(s.get("number")) == str(seat_number)), None)
    else:
        target_seat = next((s for s in seats if not s.get("driver") and not engine.is_inactive_seat(s)), None)
    if not target_seat:
        return None, "No suitable seat found."
    if prospect_data.get("age", 99) < engine.MIN_CUP_DRIVER_AGE:
        return None, f"{prospect_name} is {prospect_data.get('age')}: Cup drivers must be at least {engine.MIN_CUP_DRIVER_AGE}."

    engine.prospects.remove(prospect_data)
    new_driver = {
        key: prospect_data[key]
        for key in ("name", "age", "skill", "consistency", "aggression", "intermediate",
                    "short_track", "superspeedway", "road_course", "manufacturer",
                    "contract_years", "gender", "father", "brothers")
        if key in prospect_data
    }
    new_driver.setdefault("contract_years", 2)

    existing = target_seat.get("driver", "")
    if existing and existing != prospect_name and existing not in engine.free_agents:
        engine.free_agents.append(existing)

    engine.drivers.append(new_driver)
    target_seat["driver"] = prospect_name
    engine.ensure_driver_records(prospect_name)
    engine.record_offseason_event(
        "promotion", f"{prospect_name} is promoted to a full-time Cup Series seat with {team_name}."
    )
    return {"action": "promoted", "driver": prospect_name, "team": team_name}, None


def api_editor_create_team(team: dict):
    """Start a brand-new team from scratch -- the manual equivalent of a
    new manufacturer/ownership group entering the series, without going
    through any of the charter-market or manufacturer-entry machinery."""
    name = str(team.get("name", "")).strip()
    if not name:
        return None, "Team name is required."
    if any(t.get("name") == name for t in engine.teams):
        return None, f"A team named '{name}' already exists."
    manufacturer = str(team.get("manufacturer", "Chevrolet")).strip() or "Chevrolet"
    try:
        car_rating = int(team.get("car_rating", 75))
    except (TypeError, ValueError):
        car_rating = 75
    try:
        num_cars = max(1, min(4, int(team.get("num_cars", 1))))
    except (TypeError, ValueError):
        num_cars = 1

    seats = []
    for _ in range(num_cars):
        number = engine.get_available_new_team_number(None)
        seats.append({
            "number": number,
            "driver": "",
            "prestige": max(45, car_rating - 5),
            "charter": False,
            "chartered": False,
            "entry_status": "open",
            "open_full_time": True,
        })

    new_team = {
        "name": name,
        "short_name": engine.TEAM_SHORT_NAMES.get(name, name.replace(" Racing", "").replace(" Motorsports", "")),
        "manufacturer": manufacturer,
        "car_rating": max(40, min(99, car_rating)),
        "founded_year": engine.current_year,
        "seats": seats,
    }
    engine.teams.append(new_team)
    engine.record_offseason_event("manufacturer", f"{name} is formed as a new {manufacturer} team.")
    return new_team, None


def api_editor_close_team(team_name: str):
    """Shut a team down entirely -- the manual equivalent of
    maybe_zero_charter_teams_close()/a team closing after selling its
    charters. Every driver on the roster becomes a free agent rather than
    being deleted outright."""
    target_team = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not target_team:
        return False, f"Team '{team_name}' not found."
    if engine.is_user_team_data(target_team):
        return False, "Can't close the team you're playing as."
    if target_team.get("closed"):
        return False, f"'{team_name}' is already closed."

    displaced = []
    for seat in target_team.get("seats", []):
        driver_name = seat.get("driver", "")
        if driver_name:
            displaced.append(driver_name)
            if driver_name not in engine.free_agents:
                engine.free_agents.append(driver_name)
        seat["driver"] = ""
        engine.set_seat_status(seat, "inactive")

    target_team["closed"] = True
    target_team["closed_reason"] = "Closed via Editor"
    note = f"{team_name} shuts down operations."
    if displaced:
        note += f" {', '.join(displaced)} become{'s' if len(displaced) == 1 else ''} free agent{'s' if len(displaced) != 1 else ''}."
    engine.record_offseason_event("closure", note)
    return True, None


def api_editor_reopen_team(team_name: str):
    """Bring a closed team back. Every seat comes back open (no driver,
    not chartered) -- same starting point as a freshly created team --
    since the roster that closed with it already went to free agency and
    may well be scattered across other teams by now."""
    target_team = next((t for t in engine.teams if t.get("name") == team_name), None)
    if not target_team:
        return False, f"Team '{team_name}' not found."
    if not target_team.get("closed"):
        return False, f"'{team_name}' isn't closed."

    target_team["closed"] = False
    target_team["closed_reason"] = None
    for seat in target_team.get("seats", []):
        seat["driver"] = ""
        engine.set_seat_status(seat, "open")
    engine.record_offseason_event("reopening", f"{team_name} reopens for business.")
    return True, None


def _country_name_lists():
    out = {}
    for country in engine.FOREIGN_COUNTRIES:
        regions = list(engine.COUNTRY_REGIONS.get(country) or {})
        male, female, last, female_last = engine.nationality_name_pool(country, None)
        entry = {"male": male, "female": female, "last": last, "female_last": female_last}
        alt_regions = [r for r in regions if r in engine._FRENCH_REGIONS.get(country, set())]
        if alt_regions:
            a_male, a_female, a_last, a_female_last = engine.nationality_name_pool(country, alt_regions[0])
            entry["alt"] = {"male": a_male, "female": a_female, "last": a_last, "female_last": a_female_last}
            entry["alt_regions"] = alt_regions
            # A home without a region picks the pool by how common each is.
            weights = engine.COUNTRY_REGIONS[country]
            entry["alt_share"] = sum(weights[r] for r in alt_regions) / max(1, sum(weights.values()))
        out[country] = entry
    return out


def api_editor_name_lists():
    """The full name pool generate_prospects() actually draws from, for the
    Editor's Randomize Name button -- so a manually randomized name has the
    same variety as a genuinely freshly generated prospect, rather than a
    smaller separately-curated list. Also includes every name currently in
    use (active drivers, prospects, retired drivers, and anyone with
    historical stats) so the frontend can retry until it lands on a name
    nobody else already has, rather than risking two different drivers
    ending up with the same name."""
    return {
        "male_first_names": engine.PROSPECT_FIRST_NAMES,
        "female_first_names": engine.FEMALE_PROSPECT_FIRST_NAMES,
        "last_names": engine.PROSPECT_LAST_NAMES,
        "used_names": sorted(_get_all_known_driver_names()),
        # Each country's names, so Randomize Name fits the driver's home:
        # {country: {"male", "female", "last", "female_last"[, "alt": the
        # same for alt_regions (Quebec / French-speaking Belgium)]}}.
        "countries": _country_name_lists(),
    }


TRACK_POOL_NAMES = {"schedule", "potential_races", "street_courses"}
TRACK_TYPES = {"superspeedway", "intermediate", "short_track", "road_course", "dirt_track"}
DIRT_TRACK_LIMIT_ERROR = "The schedule can have only one dirt track at a time."


def _get_track_pool(pool):
    return {
        "schedule": engine.schedule,
        "potential_races": engine.potential_races,
        "street_courses": engine.street_courses,
    }.get(pool)


def api_editor_get_tracks():
    """Every race-track entry the game knows about, across all three
    pools: schedule (this season's active calendar), potential_races (the
    reserve pool schedule swaps and the All-Star Race draw from), and
    street_courses (a road_course-only rotation pool). A single physical
    track can host more than one distinct entry (e.g. Daytona's regular-
    season race and its summer race have different lengths/names), so
    this is a flat list of race templates, not deduplicated by track
    name."""
    rows = []
    for pool in ("schedule", "potential_races", "street_courses"):
        for i, track in enumerate(_get_track_pool(pool)):
            rows.append({
                "pool": pool,
                "index": i,
                "name": track.get("name"),
                "type": track.get("type"),
                "track_length": track.get("track_length"),
                "laps": track.get("laps"),
                "race_name": track.get("race_name"),
                "crown_jewel": engine.is_crown_jewel_race(track.get("race_name")),
                "is_current_or_past": pool == "schedule" and i <= engine.current_race,
            })
    return rows


def api_editor_update_track(pool: str, index: int, updates: dict):
    if pool not in TRACK_POOL_NAMES:
        return None, "Unknown track pool."
    tracks = _get_track_pool(pool)
    if tracks is None or not (0 <= index < len(tracks)):
        return None, "Track not found."
    track = tracks[index]
    old_name = track.get("name")

    if "name" in updates and str(updates["name"]).strip():
        track["name"] = str(updates["name"]).strip()
    old_race_name = track.get("race_name")
    if "race_name" in updates and str(updates["race_name"]).strip():
        track["race_name"] = str(updates["race_name"]).strip()
        # A crown jewel stays one when it's renamed.
        if old_race_name != track["race_name"] and engine.is_crown_jewel_race(old_race_name):
            engine.crown_jewel_race_names[:] = [
                track["race_name"] if n == old_race_name else n for n in engine.crown_jewel_race_names
            ]
    if "crown_jewel" in updates:
        race_name = track.get("race_name")
        if updates["crown_jewel"] and race_name and race_name not in engine.crown_jewel_race_names:
            engine.crown_jewel_race_names.append(race_name)
        elif not updates["crown_jewel"] and race_name in engine.crown_jewel_race_names:
            engine.crown_jewel_race_names.remove(race_name)
    if "type" in updates:
        track_type = str(updates["type"]).strip()
        if track_type not in TRACK_TYPES:
            return None, f"Track type must be one of: {', '.join(sorted(TRACK_TYPES))}."
        if track_type == engine.DIRT_TRACK_TYPE:
            # The type applies to every copy of this track (below), so count
            # the schedule as it would look afterwards.
            would_be_dirt = sum(
                1 for i, race in enumerate(engine.schedule)
                if (pool == "schedule" and i == index) or race.get("name") == old_name
                or race.get("type") == engine.DIRT_TRACK_TYPE
            )
            if would_be_dirt > engine.MAX_DIRT_TRACKS:
                return None, DIRT_TRACK_LIMIT_ERROR
        track["type"] = track_type
    if "track_length" in updates:
        try:
            track["track_length"] = float(updates["track_length"])
        except (TypeError, ValueError):
            return None, "Track length must be a number."
    if "laps" in updates:
        try:
            laps = int(updates["laps"])
        except (TypeError, ValueError):
            return None, "Laps must be a number."
        if laps <= 0:
            return None, "Laps must be a positive number."
        track["laps"] = laps

    # A track's name, type and length belong to the track itself, not this
    # one race: every pool keeps its own copy of a track (the schedule copies
    # from the reserve pool when a race is added), so apply them to every
    # copy. Otherwise the schedule later pulls in a stale copy and the track
    # "reverts" (e.g. back to the Intermediate the add form defaults to).
    # Race name and laps stay per race.
    if old_name:
        for other_pool in ("schedule", "potential_races", "street_courses"):
            for other in _get_track_pool(other_pool) or []:
                if other is track or other.get("name") != old_name:
                    continue
                other["name"] = track["name"]
                other["type"] = track["type"]
                if track.get("track_length") is not None:
                    other["track_length"] = track["track_length"]

    return track, None


def api_editor_add_track(pool: str, track: dict):
    if pool not in TRACK_POOL_NAMES:
        return None, "Unknown track pool."
    tracks = _get_track_pool(pool)
    if tracks is None:
        return None, "Unknown track pool."

    name = str(track.get("name", "")).strip()
    race_name = str(track.get("race_name", "")).strip()
    track_type = str(track.get("type", "")).strip()
    if not name or not race_name:
        return None, "Track name and race name are required."
    if track_type not in TRACK_TYPES:
        return None, f"Track type must be one of: {', '.join(sorted(TRACK_TYPES))}."
    try:
        track_length = float(track.get("track_length", 1.5))
    except (TypeError, ValueError):
        return None, "Track length must be a number."
    try:
        laps = int(track.get("laps", 200))
    except (TypeError, ValueError):
        return None, "Laps must be a number."
    if laps <= 0:
        return None, "Laps must be a positive number."

    if pool == "schedule" and track_type == engine.DIRT_TRACK_TYPE and engine.count_dirt_tracks() >= engine.MAX_DIRT_TRACKS:
        return None, DIRT_TRACK_LIMIT_ERROR

    new_track = {"name": name, "type": track_type, "track_length": track_length, "laps": laps, "race_name": race_name}
    tracks.append(new_track)
    return new_track, None


def api_editor_delete_track(pool: str, index: int):
    if pool not in TRACK_POOL_NAMES:
        return False, "Unknown track pool."
    tracks = _get_track_pool(pool)
    if tracks is None or not (0 <= index < len(tracks)):
        return False, "Track not found."
    if pool == "schedule":
        if index <= engine.current_race:
            return False, "Can't delete a race that's already been run (or is this week's race) this season."
        if len(engine.schedule) <= 4:
            return False, "A season needs at least a few races on the schedule."
    tracks.pop(index)
    return True, None


# ---------------------------------------------------------------------------
# Editor: Schedule tab (one row per week) and Tracks tab (every track in the
# game with its races). A "race" is identified by its race_name across the
# schedule, the reserve pool (potential_races) and the street-course pool.
# ---------------------------------------------------------------------------

MAX_SCHEDULE_WEEKS = 52


def _race_catalog():
    """{race_name: race} for every race the game knows: the reserve pool and
    street courses first (the templates), then any schedule race that isn't
    in either (e.g. one added straight to the schedule)."""
    catalog = {}
    for pool in (engine.potential_races, engine.street_courses, engine.schedule):
        for race in pool:
            name = race.get("race_name")
            if name and name not in catalog:
                catalog[name] = race
    return catalog


def _street_track_names():
    return {race.get("name") for race in engine.street_courses}


def _editor_week_locked(index):
    """Weeks already run (and this week's race) can't change track/race or
    which series race there."""
    return index <= engine.current_race


def _schedule_week_row(index, race):
    return {
        "index": index,
        "race_name": race.get("race_name"),
        "track": race.get("name"),
        "type": race.get("type"),
        "laps": race.get("laps"),
        "track_length": race.get("track_length"),
        "national": bool(race.get("national")),
        "truck": bool(race.get("truck")),
        "arca": bool(race.get("arca")),
        "national_race_name": (race.get("national") or {}).get("race_name") if isinstance(race.get("national"), dict) else None,
        "truck_race_name": (race.get("truck") or {}).get("race_name") if isinstance(race.get("truck"), dict) else None,
        "arca_race_name": (race.get("arca") or {}).get("race_name") if isinstance(race.get("arca"), dict) else None,
        "crown_jewel": engine.is_crown_jewel_race(race.get("race_name")),
        "untouchable": engine.is_untouchable_race(race),
        "protected": engine.is_swappable_protected_race(race),
        "patriotic": engine.get_week_flag(index, "patriotic"),
        "pink": engine.get_week_flag(index, "pink"),
        "throwback": engine.get_week_flag(index, "throwback"),
        "locked": _editor_week_locked(index),
        "completed": index < engine.current_race,
    }


def api_editor_get_schedule():
    """The Schedule tab: every week, plus the tracks (and their races) the
    week dropdowns offer."""
    weeks = [_schedule_week_row(i, race) for i, race in enumerate(engine.schedule)]
    on_schedule = {}
    for i, race in enumerate(engine.schedule):
        on_schedule.setdefault(race.get("race_name"), []).append(i + 1)
    tracks = {}
    street = _street_track_names()
    for name, race in _race_catalog().items():
        track = tracks.setdefault(race.get("name"), {
            "name": race.get("name"), "type": race.get("type"),
            "street": race.get("name") in street, "races": [],
        })
        track["races"].append({"race_name": name, "laps": race.get("laps"), "type": race.get("type"),
                               "on_schedule": on_schedule.get(name, [])})
    for track in tracks.values():
        track["races"].sort(key=lambda r: r["race_name"])
    return {
        "weeks": weeks,
        "tracks": sorted(tracks.values(), key=lambda t: (t["name"] or "").lower()),
        "current_race": engine.current_race,
        "regular_season_races": engine.REGULAR_SEASON_RACES,
        "max_road_courses": engine.MAX_ROAD_COURSES,
        "max_dirt_tracks": engine.MAX_DIRT_TRACKS,
        "max_weeks": MAX_SCHEDULE_WEEKS,
        # All-Star Race: runs before race `allstar_before_race` (1-based).
        "allstar_before_race": engine.ALLSTAR_BEFORE_RACE_INDEX,
        "allstar_bounds": list(engine.allstar_week_bounds()),
        "allstar_locked": _allstar_week_locked(),
    }


def _allstar_week_locked():
    """The All-Star week can't move once this season's All-Star Race has
    run, or once its week has passed (it would be skipped or run twice)."""
    ran = engine.allstar_result_cache is not None and engine.allstar_result_cache.get("year") == engine.current_year
    return bool(ran) or engine.current_race > engine.ALLSTAR_BEFORE_RACE_INDEX - 1


def api_editor_save_schedule(weeks, allstar_before_race=None):
    """Replace the season's schedule from the Schedule tab: a list of
    {race_name, national, truck, crown_jewel, untouchable, protected,
    patriotic, pink, throwback}, one per week. Weeks already run keep their
    race and series (only their designations can change). Races dropped
    from the schedule go back to the reserve pool. Checked up front, so a
    rejected save changes nothing."""
    if not isinstance(weeks, list) or not weeks:
        return None, "The schedule needs at least one week."
    old = engine.schedule
    locked_count = min(len(old), engine.current_race + 1)
    if len(weeks) < max(4, locked_count):
        return None, "A season needs at least 4 races (and every week already run stays)."
    if len(weeks) > MAX_SCHEDULE_WEEKS:
        return None, f"A season can have at most {MAX_SCHEDULE_WEEKS} races."
    catalog = _race_catalog()
    seen = set()
    for i, week in enumerate(weeks):
        if not isinstance(week, dict):
            return None, "Each week must be an object."
        name = str(week.get("race_name") or "").strip()
        if i < locked_count and name != old[i].get("race_name"):
            return None, f"Race {i + 1} has already been run (or is this week's race) and can't be changed."
        if name not in catalog:
            return None, f"Race {i + 1}: unknown race '{name}'."
        if name in seen:
            return None, f"'{name}' is on the schedule twice. Each race can only be run once a season."
        seen.add(name)
    final_name = str(weeks[-1].get("race_name"))
    final_race = old[len(weeks) - 1] if len(weeks) - 1 < locked_count else catalog[final_name]
    if final_race.get("type") == "superspeedway" and len(weeks) - 1 >= locked_count:
        return None, f"{final_name} is at a superspeedway, which can't be the last race of the season."
    dirt = sum(1 for w in weeks if catalog[str(w.get("race_name"))].get("type") == engine.DIRT_TRACK_TYPE)
    if dirt > engine.MAX_DIRT_TRACKS:
        return None, DIRT_TRACK_LIMIT_ERROR

    # All-Star week (checked against the new schedule's length).
    new_allstar = None
    if allstar_before_race is not None and int(allstar_before_race) != engine.ALLSTAR_BEFORE_RACE_INDEX:
        try:
            new_allstar = int(allstar_before_race)
        except (TypeError, ValueError):
            return None, "The All-Star week must be a race number."
        if _allstar_week_locked():
            return None, "This season's All-Star Race has already run (or its week has passed), so it can't move until next season."
        last = min(engine.REGULAR_SEASON_RACES, len(weeks))
        if not (2 <= new_allstar <= max(2, last)):
            return None, f"The All-Star Race must come after Race 1 and before Race {max(2, last)} at the latest (the regular season)."
        if new_allstar - 1 < engine.current_race:
            return None, "The All-Star Race can't move to a week that has already been run."

    old_by_name = {race.get("race_name"): race for race in old}
    new_schedule = []
    for i, week in enumerate(weeks):
        name = str(week.get("race_name")).strip()
        if i < locked_count:
            race = old[i]
        else:
            source = old_by_name.get(name) or catalog[name]
            race = engine.copy_race(source)
            template = catalog[name]
            for series in engine.LOWER_SERIES_KEYS:
                if week.get(series) and not (series == "arca" and engine.is_street_course(race)):
                    entry = race.get(series) if isinstance(race.get(series), dict) else template.get(series)
                    if not (isinstance(entry, dict) and entry.get("race_name")):
                        bare = {k: v for k, v in race.items() if k not in engine.LOWER_SERIES_KEYS}
                        entry = engine.lower_series_race_info(bare, series)
                    race[series] = dict(entry)
                else:
                    race[series] = None
        for key in engine.RACE_FLAG_KEYS + engine.WEEK_FLAG_KEYS:
            if key in week:
                race[key] = bool(week[key])
            elif key in engine.WEEK_FLAG_KEYS and i >= locked_count:
                race.pop(key, None)
        if "crown_jewel" in week:
            if week["crown_jewel"] and name not in engine.crown_jewel_race_names:
                engine.crown_jewel_race_names.append(name)
            elif not week["crown_jewel"] and name in engine.crown_jewel_race_names:
                engine.crown_jewel_race_names.remove(name)
        new_schedule.append(race)

    dropped = [race for race in old if race.get("race_name") not in seen]
    engine.schedule[:] = new_schedule
    engine.ensure_schedule_week_flags()
    if new_allstar is not None:
        engine.ALLSTAR_BEFORE_RACE_INDEX = new_allstar
    if not _allstar_week_locked():
        engine.clamp_allstar_week()
    for race in dropped:
        engine.return_race_to_pool(race)
    # Week-indexed result lists follow the new length (weeks after this
    # one haven't been run, so they're empty).
    for attr in ("race_history", "national_series_results_history", "truck_series_results_history", "arca_series_results_history",
                 "ev_series_results_history", "junior_series_results_history"):
        history = getattr(engine, attr)
        kept = list(history[:locked_count])
        kept += [None] * (len(new_schedule) - len(kept))
        history[:] = kept[:len(new_schedule)]
    # International/Commissioner-made series: races that fell past the end
    # of the season (or onto a different Cup track) are laid out again.
    engine.replan_extra_series_after_cup_schedule_change()
    return api_editor_get_schedule(), None


def _track_catalog_rows():
    street = _street_track_names()
    schedule_weeks = {}
    for i, race in enumerate(engine.schedule):
        schedule_weeks.setdefault(race.get("race_name"), []).append(i + 1)
    tracks = {}
    for name, race in _race_catalog().items():
        track = tracks.setdefault(race.get("name"), {
            "name": race.get("name"),
            "type": race.get("type"),
            "track_length": race.get("track_length"),
            "street": race.get("name") in street,
            "races": [],
            # Ovals: whether there's an infield road course (the EV Series
            # races it on that track's Cup weekends) and its length.
            "road_course": engine.get_track_road_course(race.get("name")) if race.get("type") != "road_course" else None,
            # The EV Series' race name here (road courses; ovals keep theirs
            # in road_course) and the Junior Series' (short tracks).
            "ev_race_name": ((engine.ev_series_track(race) or {}).get("ev") or {}).get("race_name")
                if race.get("type") == "road_course" else None,
            "junior_race_name": ((engine.junior_series_track(race) or {}).get("junior") or {}).get("race_name")
                if race.get("type") == "short_track" else None,
            # Victory lane (NMBeta 0.0.9.7): the track's own celebration and,
            # for a street course, the local teams whose jersey the winner dons.
            "celebration": (engine.track_victory_celebrations or {}).get(race.get("name")) or "",
            "street_teams": ", ".join((engine.street_course_teams or {}).get(race.get("name")) or []),
        })
        row = {
            "race_name": name,
            "celebration": (engine.race_victory_celebrations or {}).get(name) or "",
            "laps": race.get("laps"),
            "crown_jewel": engine.is_crown_jewel_race(name),
            "on_schedule": schedule_weeks.get(name, []),
            "has_run": any(w - 1 <= engine.current_race for w in schedule_weeks.get(name, [])),
        }
        for series in engine.LOWER_SERIES_KEYS:
            if series == "arca" and track["street"]:
                row[series] = None
                continue
            info = race.get(series) if isinstance(race.get(series), dict) else engine.lower_series_race_info(
                {k: v for k, v in race.items() if k not in engine.LOWER_SERIES_KEYS}, series)
            row[series] = {"race_name": info.get("race_name"), "laps": info.get("laps")} if info else None
        track["races"].append(row)
    excluded = set(engine.pool_excluded_tracks or [])
    # Which other series race each track (their own or a shared one).
    raced_by = {}
    for key, d in (engine.extra_series_defs or {}).items():
        for tname in (d.get("tracks") or {}):
            raced_by.setdefault(tname, []).append(engine.get_series_name(key))
    for track in tracks.values():
        track["races"].sort(key=lambda r: r["race_name"])
        track["on_schedule"] = sorted(w for r in track["races"] for w in r["on_schedule"])
        track["in_pool"] = track["name"] not in excluded
        track["series"] = raced_by.get(track["name"], [])
    # Tracks only another series races (no Cup race there yet).
    for key, d in (engine.extra_series_defs or {}).items():
        for tname, t in sorted((d.get("tracks") or {}).items()):
            if t.get("shared") or tname in tracks:
                continue
            info = engine.extra_track_info(key, tname)
            tracks[tname] = {"name": tname, "type": info.get("type"), "track_length": info.get("track_length"),
                             "street": False, "races": [], "road_course": None, "ev_race_name": None,
                             "junior_race_name": None, "on_schedule": [], "in_pool": False,
                             "series_only": True, "series": raced_by.get(tname, [])}
    for track in tracks.values():
        track["location"] = engine.track_location(track["name"])[0] or ""
    return sorted(tracks.values(), key=lambda t: (t["name"] or "").lower())


def api_editor_set_track_pool(track_name, include):
    err = engine.set_track_in_cup_pool(track_name, bool(include))
    if err:
        return None, err
    return api_editor_get_track_catalog(), None


def api_editor_get_track_catalog():
    """The Tracks tab: every track in the game with its races."""
    return {"tracks": [{**row, "outline": engine.track_outline(row["name"])} for row in _track_catalog_rows()], "types": sorted(TRACK_TYPES),
            # International Series (for a new track that only they race).
            "intl_series": [{"key": k, "name": engine.get_series_name(k)} for k in engine.INTL_SERIES_KEYS],
            "intl_tracks": [{"series": k, "series_name": engine.get_series_name(k), "name": n,
                             **engine.extra_track_info(k, n), "shared": bool(t.get("shared"))}
                            for k in engine.INTL_SERIES_KEYS
                            for n, t in sorted((engine.extra_series_defs[k].get("tracks") or {}).items())]}


def _all_race_copies(predicate):
    for pool in (engine.schedule, engine.potential_races, engine.street_courses):
        for race in pool:
            if predicate(race):
                yield race


def api_editor_update_track_info(track_name, updates):
    """Track info edits, plus its location (any track; NMBeta 0.0.14.3)."""
    updates = dict(updates or {})
    location = updates.pop("location", None)
    outline = updates.pop("outline", None)   # (a PNG, or "" to go back to the game's own)
    if outline is not None:
        error = engine.set_track_outline(track_name, outline)
        if error:
            return None, error
    if location is not None:
        location = ", ".join(p.strip() for p in str(location).split(",") if p.strip())[:60]
        if not location:
            return None, "Give the track a location."
    result, error = (_api_editor_update_track_info(track_name, updates) if updates
                     else (api_editor_get_track_catalog(), None))
    if error:
        return result, error
    new_name = " ".join(str(updates.get("name", track_name) or "").split())[:40] or track_name
    overrides = engine.track_location_overrides
    if new_name != track_name and track_name in overrides:
        overrides[new_name] = overrides.pop(track_name)
    if location is not None:
        overrides.pop(new_name, None)
        if location != (engine.track_location(new_name)[0] or ""):
            overrides[new_name] = location
    if location is not None or new_name != track_name:
        result = api_editor_get_track_catalog()
    return result, None


def _api_editor_update_track_info(track_name, updates):
    """Any track: a Cup track (and the series that share it), or a track
    only standalone/International series race (NMBeta 0.0.5.1)."""
    has_cup = any(True for _ in _all_race_copies(lambda r: r.get("name") == track_name))
    series_entry = None
    for d in (engine.extra_series_defs or {}).values():
        t = (d.get("tracks") or {}).get(track_name)
        if t and not t.get("shared"):
            series_entry = t
            break
    if has_cup:
        result, error = _api_editor_update_cup_track_info(track_name, updates)
        if error:
            return result, error
        new_name = " ".join(str(updates.get("name", track_name) or "").split()) or track_name
        engine.rename_victory_celebration_keys("track", track_name, new_name)
        if "celebration" in updates:
            _set_celebration(engine.track_victory_celebrations, new_name, updates["celebration"])
        if "street_teams" in updates:
            _set_street_teams(new_name, updates["street_teams"])
        copy = next(_all_race_copies(lambda r: r.get("name") == new_name), None) or {}
        engine.update_series_track_everywhere(track_name, new_name, copy.get("type"), copy.get("track_length"))
        return api_editor_get_track_catalog(), None
    if not series_entry and not any(track_name in (d.get("tracks") or {}) for d in engine.extra_series_defs.values()):
        return None, f"Track '{track_name}' not found."
    new_name = " ".join(str(updates.get("name", track_name) or "").split())[:40] or track_name
    if new_name != track_name and new_name in engine.all_track_names_everywhere():
        return None, f"There's already a track named '{new_name}'."
    base = series_entry or {}
    track_type = str(updates.get("type", base.get("type") or "short_track"))
    if track_type not in TRACK_TYPES:
        return None, f"Track type must be one of: {', '.join(sorted(TRACK_TYPES))}."
    length = base.get("track_length")
    if "track_length" in updates:
        try:
            length = float(updates["track_length"])
        except (TypeError, ValueError):
            return None, "Track length must be a number."
        if not (0.1 <= length <= 5):
            return None, "Track length must be between 0.1 and 5 miles."
    engine.update_series_track_everywhere(track_name, new_name, track_type, length)
    engine.rename_victory_celebration_keys("track", track_name, new_name)
    if "celebration" in updates:
        _set_celebration(engine.track_victory_celebrations, new_name, updates["celebration"])
    return api_editor_get_track_catalog(), None


def _api_editor_update_cup_track_info(track_name, updates):
    """Track-wide info: name, type, length, and whether it's a street course
    (street courses rotate through the schedule's street-race slot instead
    of the reserve pool). Applies to every copy of every race there."""
    copies = list(_all_race_copies(lambda r: r.get("name") == track_name))
    if not copies:
        return None, f"Track '{track_name}' not found."
    new_name = " ".join(str(updates.get("name", track_name) or "").split()) or track_name
    if new_name != track_name and (any(True for _ in _all_race_copies(lambda r: r.get("name") == new_name))
                                   or new_name in engine.all_track_names_everywhere()):
        return None, f"There's already a track named '{new_name}'."
    track_type = str(updates.get("type", copies[0].get("type")))
    if track_type not in TRACK_TYPES:
        return None, f"Track type must be one of: {', '.join(sorted(TRACK_TYPES))}."
    street = updates.get("street")
    if street and track_type != "road_course":
        return None, "Only road courses can be street courses."
    if track_type == engine.DIRT_TRACK_TYPE:
        dirt = sum(1 for r in engine.schedule if r.get("type") == engine.DIRT_TRACK_TYPE or r.get("name") == track_name)
        if dirt > engine.MAX_DIRT_TRACKS:
            return None, DIRT_TRACK_LIMIT_ERROR
    length = copies[0].get("track_length")
    if "track_length" in updates:
        try:
            length = float(updates["track_length"])
        except (TypeError, ValueError):
            return None, "Track length must be a number."
        if not (0.1 <= length <= 5):
            return None, "Track length must be between 0.1 and 5 miles."
    if track_type == "superspeedway" and engine.schedule and engine.schedule[-1].get("name") == track_name \
            and len(engine.schedule) - 1 > engine.current_race:
        return None, f"{track_name} hosts the season finale, and a superspeedway can't be the last race of the season."
    rc_updates = {}
    if "has_road_course" in updates:
        rc_updates["has_road_course"] = bool(updates["has_road_course"])
    if "road_course_length" in updates:
        try:
            rc_length = float(updates["road_course_length"])
        except (TypeError, ValueError):
            return None, "Road course length must be a number."
        if not (0.5 <= rc_length <= 5):
            return None, "Road course length must be between 0.5 and 5 miles."
        rc_updates["road_course_length"] = rc_length
    if "ev_race_name" in updates:
        ev_name = " ".join(str(updates.get("ev_race_name") or "").split())
        if not ev_name:
            return None, "The EV Series race needs a name."
        rc_updates["ev_race_name"] = ev_name
    if "junior_race_name" in updates:
        junior_name = " ".join(str(updates.get("junior_race_name") or "").split())
        if not junior_name:
            return None, "The Junior Series race needs a name."
        if track_type != "short_track":
            return None, "Only short tracks have a Junior Series race."
        rc_updates["junior_race_name"] = junior_name
    if track_type == "road_course" and ({"has_road_course", "road_course_length"} & set(rc_updates)):
        return None, "Only ovals can have an infield road course."
    if rc_updates.get("has_road_course") and not (rc_updates.get("road_course_length")
                                                 or engine.get_track_road_course(track_name).get("road_course_length")):
        return None, "Give the road course a length."
    for race in copies:
        race["name"], race["type"], race["track_length"] = new_name, track_type, length
    if new_name != track_name:
        engine.rename_track_in_extra_series(track_name, new_name)
    if new_name != track_name and track_name in engine.track_road_courses:
        engine.track_road_courses[new_name] = engine.track_road_courses.pop(track_name)
    if new_name != track_name and track_name in engine.OVAL_ROAD_COURSES and new_name not in engine.track_road_courses:
        # A renamed oval keeps its road course.
        length0, ev0 = engine.OVAL_ROAD_COURSES[track_name]
        engine.track_road_courses[new_name] = {"has_road_course": True, "road_course_length": length0, "ev_race_name": ev0}
    if rc_updates:
        engine.track_road_courses.setdefault(new_name, {}).update(rc_updates)
    if street is not None:
        is_street = new_name in _street_track_names()
        if street and not is_street:
            for race in [r for r in engine.potential_races if r.get("name") == new_name]:
                engine.potential_races.remove(race)
                engine.street_courses.append(race)
            # ARCA never races on street courses (this week's race, if it
            # has started, keeps what it had).
            for i, race in enumerate(engine.schedule):
                if race.get("name") == new_name and i > engine.current_race:
                    race["arca"] = None
            for race in engine.street_courses:
                if race.get("name") == new_name:
                    race["arca"] = None
        elif not street and is_street:
            for race in [r for r in engine.street_courses if r.get("name") == new_name]:
                engine.street_courses.remove(race)
                engine.potential_races.append(race)
    return api_editor_get_track_catalog(), None


def _clean_lower_entry(raw, series_label):
    if raw is None:
        return None, None
    if not isinstance(raw, dict):
        return None, f"{series_label} race must be an object."
    name = " ".join(str(raw.get("race_name") or "").split())
    if not name:
        return None, f"{series_label} race needs a name."
    try:
        laps = int(raw.get("laps"))
    except (TypeError, ValueError):
        return None, f"{series_label} laps must be a number."
    if not (1 <= laps <= 1000):
        return None, f"{series_label} laps must be between 1 and 1000."
    return {"race_name": name, "laps": laps}, None


def api_editor_update_race_info(race_name, updates):
    """One race at a track: its name, Cup laps, and the National/Truck races
    run on its weekend. Applies to the schedule copy too (a week where a
    series is off stays off)."""
    copies = list(_all_race_copies(lambda r: r.get("race_name") == race_name))
    if not copies:
        return None, f"Race '{race_name}' not found."
    new_name = " ".join(str(updates.get("race_name", race_name) or "").split()) or race_name
    if new_name != race_name and any(True for _ in _all_race_copies(lambda r: r.get("race_name") == new_name)):
        return None, f"There's already a race named '{new_name}'."
    laps = copies[0].get("laps")
    if "laps" in updates:
        try:
            laps = int(updates["laps"])
        except (TypeError, ValueError):
            return None, "Laps must be a number."
        if not (1 <= laps <= 1000):
            return None, "Laps must be between 1 and 1000."
    lower = {}
    for series, label in (("national", "National Series"), ("truck", "Truck Series"), ("arca", "ARCA Series")):
        if series in updates:
            entry, err = _clean_lower_entry(updates[series], label)
            if err:
                return None, err
            if entry is None:
                return None, f"{label} race needs a name and laps."
            lower[series] = entry
    for race in copies:
        race["race_name"], race["laps"] = new_name, laps
        for series, entry in lower.items():
            if any(race is week for week in engine.schedule) and not race.get(series):
                continue  # that series is off that week
            if series == "arca" and engine.is_street_course(race):
                race[series] = None  # ARCA never races on street courses
                continue
            race[series] = dict(entry)
    if new_name != race_name and engine.is_crown_jewel_race(race_name):
        engine.crown_jewel_race_names[:] = [new_name if n == race_name else n for n in engine.crown_jewel_race_names]
    engine.rename_victory_celebration_keys("race", race_name, new_name)
    if "celebration" in updates:
        _set_celebration(engine.race_victory_celebrations, new_name, updates["celebration"])
    return api_editor_get_track_catalog(), None


def _set_celebration(store, key, text):
    """A victory celebration from the Editor ("" clears it)."""
    text = " ".join(str(text or "").split())[:200]
    if text:
        store[key] = text
    else:
        store.pop(key, None)


def _set_street_teams(track_name, text):
    teams = [" ".join(t.split())[:40] for t in str(text or "").split(",")]
    teams = [t for t in teams if t][:16]
    if teams:
        engine.street_course_teams[track_name] = teams
    else:
        engine.street_course_teams.pop(track_name, None)


def api_editor_add_catalog_race(track_name, race):
    """Add a race to a track (or a brand-new track, with track_type/
    track_length/street). It joins the reserve pool -- or the street-course
    rotation for a street course -- and the Schedule tab can then put it on
    any week."""
    result, error = _api_editor_add_catalog_race(track_name, race)
    if not error and (race or {}).get("outline"):
        error = engine.set_track_outline(" ".join(str(track_name or "").split()), race["outline"])
        result = api_editor_get_track_catalog()
    return result, error


def _api_editor_add_catalog_race(track_name, race):
    race_name = " ".join(str((race or {}).get("race_name") or "").split())
    track_name = " ".join(str(track_name or "").split())
    intl_key = (race or {}).get("intl_series")
    if intl_key:
        # A new track for one International Series only (never the Cup
        # Series' schedules).
        if not engine.is_international_series(intl_key):
            return None, "Unknown International Series."
        result, err = api_extra_series_action("add_track", intl_key, {
            "name": track_name, "type": race.get("type"), "track_length": race.get("track_length"),
            "race_name": race_name or None, "add_to_schedule": bool(race.get("add_to_schedule")),
        })
        if err:
            return None, err
        return api_editor_get_track_catalog(), None
    if not track_name or not race_name:
        return None, "Track name and race name are required."
    if any(True for _ in _all_race_copies(lambda r: r.get("race_name") == race_name)):
        return None, f"There's already a race named '{race_name}'."
    try:
        laps = int(race.get("laps", 200))
    except (TypeError, ValueError):
        return None, "Laps must be a number."
    if not (1 <= laps <= 1000):
        return None, "Laps must be between 1 and 1000."
    existing = next(_all_race_copies(lambda r: r.get("name") == track_name), None)
    if not existing and track_name in engine.all_track_names_everywhere():
        return None, f"'{track_name}' is an International Series track."
    if existing:
        track_type, length = existing.get("type"), existing.get("track_length")
        street = track_name in _street_track_names()
    else:
        track_type = str(race.get("type") or "")
        if track_type not in TRACK_TYPES:
            return None, f"Track type must be one of: {', '.join(sorted(TRACK_TYPES))}."
        try:
            length = float(race.get("track_length", 1.5))
        except (TypeError, ValueError):
            return None, "Track length must be a number."
        if not (0.1 <= length <= 5):
            return None, "Track length must be between 0.1 and 5 miles."
        street = bool(race.get("street"))
        if street and track_type != "road_course":
            return None, "Only road courses can be street courses."
    new_race = {"name": track_name, "type": track_type, "track_length": length, "laps": laps, "race_name": race_name}
    for series, label in (("national", "National Series"), ("truck", "Truck Series"), ("arca", "ARCA Series")):
        entry, err = _clean_lower_entry(race.get(series), label)
        if err:
            return None, err
        new_race[series] = entry or engine.lower_series_race_info(dict(new_race, **{series: None}), series)
    if street:
        new_race["arca"] = None  # ARCA never races on street courses
    (engine.street_courses if street else engine.potential_races).append(new_race)
    if street and race.get("street_teams") is not None:
        _set_street_teams(track_name, race.get("street_teams"))
    if race.get("celebration"):
        _set_celebration(engine.race_victory_celebrations, race_name, race.get("celebration"))
    return api_editor_get_track_catalog(), None


def api_editor_delete_catalog_race(race_name):
    """Remove a race from the game (not while it's on this season's
    schedule -- take it off in the Schedule tab first)."""
    if any(r.get("race_name") == race_name for r in engine.schedule):
        return None, f"'{race_name}' is on this season's schedule. Take it off in the Schedule tab first."
    found = False
    for pool in (engine.potential_races, engine.street_courses):
        for race in [r for r in pool if r.get("race_name") == race_name]:
            pool.remove(race)
            found = True
    if not found:
        return None, f"Race '{race_name}' not found."
    if race_name in engine.crown_jewel_race_names:
        engine.crown_jewel_race_names.remove(race_name)
    return api_editor_get_track_catalog(), None


def api_editor_get_free_agents():
    return sorted(engine.free_agents)


# ---------------------------------------------------------------------------
# Throwback Lab (Editor): app-wide custom throwback schemes. main.py stores
# them (db app setting); these helpers only validate and shape them.
# ---------------------------------------------------------------------------

THROWBACK_EXPORT_TYPE = "nmanager-throwbacks"
_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def clean_throwback(raw):
    """Validated copy of one throwback scheme ({number, year, driver,
    colors: {bg, border, text}}), or (None, error message)."""
    if not isinstance(raw, dict):
        return None, "Each throwback must be an object."
    number = str(raw.get("number", "")).strip().lstrip("#")
    if not number.isdigit() or len(number) > 3:
        return None, "Car number must be 1-3 digits (e.g. 3, 07, 00)."
    try:
        year = int(raw.get("year"))
    except (TypeError, ValueError):
        return None, "Year must be a number."
    if not (1900 <= year <= 2999):
        return None, "Year must be between 1900 and 2999."
    driver = str(raw.get("driver", "")).strip()
    if not driver or len(driver) > 60:
        return None, "Driver name is required (60 characters max)."
    colors = raw.get("colors") or {}
    clean_colors = {}
    for key in ("bg", "border", "text"):
        value = str(colors.get(key, "")).strip()
        if not _HEX_COLOR.match(value):
            return None, f"Colors must be hex codes like #1a3fa0 (bad '{key}')."
        clean_colors[key] = value.lower()
    return {"number": number, "year": year, "driver": driver, "colors": clean_colors}, None


def _throwback_identity(item):
    return (item["number"], item["year"], item["driver"].lower(), tuple(item["colors"][k] for k in ("bg", "border", "text")))


def merge_imported_throwbacks(existing, payload):
    """Add a file's throwbacks to the existing list, skipping exact
    duplicates and invalid entries. Returns (new list, added, skipped, error)."""
    items = payload.get("throwbacks") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        return existing, 0, 0, "That file doesn't look like a throwback export."
    seen = {_throwback_identity(t) for t in existing}
    merged, added, skipped = list(existing), 0, 0
    for raw in items:
        item, error = clean_throwback(raw)
        if error or _throwback_identity(item) in seen:
            skipped += 1
            continue
        item["id"] = uuid.uuid4().hex
        merged.append(item)
        seen.add(_throwback_identity(item))
        added += 1
    return merged, added, skipped, None


def sort_throwbacks(items):
    return sorted(items, key=lambda t: (engine.sort_car_number_value(t.get("number")), t.get("year") or 0, t.get("driver") or ""))


def api_league_throwback_schemes():
    """The schemes this league has built up on its own (each car number's
    past looks, recorded as colors change), with the most recent season and
    driver that ran each one -- shown read-only in the Throwback Lab."""
    honorees = _build_throwback_honoree_index()
    rows = []
    for number, schemes in engine.number_color_history.items():
        for colors in schemes:
            info = honorees.get(_throwback_key(number, colors)) or {}
            rows.append({"number": number, "colors": dict(colors), "year": info.get("year"), "driver": info.get("driver")})
    return sort_throwbacks(rows)


# ---------------------------------------------------------------------------
# Track History (History tab) + Race Winners search by driver / NNS / NTS
# ---------------------------------------------------------------------------

# Cup Series wins at each track before this league began (real-world totals
# as of 2026). "leaders" were the record holders; "others" are active drivers
# who weren't -- not shown on Track History, but counted, so an active driver
# takes the record once his in-game wins push him past it. Tracks not listed
# had no wins leader yet.
SEED_TRACK_WINS = {
    "Atlanta": {"leaders": (["Dale Earnhardt"], 9), "others": (["Ryan Blaney", "William Byron", "Chase Elliott"], 2)},
    "Bowman Gray": {"leaders": (["Rex White"], 6)},
    "Bristol": {"leaders": (["Darrell Waltrip"], 12), "others": (["Denny Hamlin"], 4)},
    "Bristol Dirt": {"leaders": (["Joey Logano", "Kyle Busch", "Christopher Bell"], 1)},
    "Charlotte": {"leaders": (["Jimmie Johnson"], 8), "others": (["Brad Keselowski"], 2)},
    "Charlotte ROVAL": {"leaders": (["Chase Elliott", "Kyle Larson"], 2)},
    "Chicago": {"leaders": (["Shane van Gisbergen"], 2), "others": (["Alex Bowman"], 1)},
    "Chicagoland": {"leaders": (["Tony Stewart"], 3), "others": (["Brad Keselowski"], 2)},
    "CoTA": {"leaders": (["Tyler Reddick"], 2), "others": (["Chase Elliott", "Ross Chastain", "William Byron", "Christopher Bell"], 1)},
    "Darlington": {"leaders": (["David Pearson"], 10), "others": (["Denny Hamlin"], 5)},
    "Daytona": {"leaders": (["Richard Petty"], 10), "others": (["Denny Hamlin", "William Byron"], 3)},
    "Daytona RC": {"leaders": (["Chase Elliott", "Christopher Bell"], 1)},
    "Dover": {"leaders": (["Jimmie Johnson"], 11)},
    "Five Flags": {"leaders": (["Herb Thomas"], 1)},
    "Gateway": {"leaders": (["Kyle Busch", "Austin Cindric", "Joey Logano", "Denny Hamlin"], 1)},
    "Homestead-Miami": {"leaders": (["Greg Biffle", "Denny Hamlin", "Tony Stewart"], 3), "others": (["Kyle Larson"], 2)},
    "Indianapolis": {"leaders": (["Jeff Gordon"], 5), "others": (["Corey Heim", "Brad Keselowski", "Bubba Wallace", "Kyle Larson"], 1)},
    "Iowa": {"leaders": (["Ryan Blaney", "William Byron", "Ty Gibbs"], 1)},
    "Kansas": {"leaders": (["Denny Hamlin", "Kyle Larson"], 4)},
    "Kentucky": {"leaders": (["Brad Keselowski"], 3)},
    "Las Vegas": {"leaders": (["Jimmie Johnson", "Joey Logano"], 4), "others": (["Denny Hamlin", "Kyle Larson", "Brad Keselowski"], 3)},
    "Martinsville": {"leaders": (["Richard Petty"], 15), "others": (["Denny Hamlin"], 6)},
    "Mexico City": {"leaders": (["Shane van Gisbergen"], 1)},
    "Michigan": {"leaders": (["David Pearson"], 9), "others": (["Denny Hamlin"], 4)},
    "Nashville": {"leaders": (["Ryan Blaney", "Ross Chastain", "Chase Elliott", "Kyle Larson", "Joey Logano", "Denny Hamlin"], 1)},
    "Nashville Fairgrounds": {"leaders": (["Richard Petty"], 9)},
    "New Hampshire": {"leaders": (["Jeff Burton", "Kevin Harvick"], 4), "others": (["Denny Hamlin"], 3)},
    "North Wilkesboro": {"leaders": (["Richard Petty"], 15), "others": (["Joey Logano"], 1)},
    "Phoenix": {"leaders": (["Kevin Harvick"], 9), "others": (["Joey Logano"], 4)},
    "Pocono": {"leaders": (["Denny Hamlin"], 8)},
    "Richmond": {"leaders": (["Richard Petty"], 13), "others": (["Denny Hamlin"], 5)},
    "Road America": {"leaders": (["Tim Flock", "Chase Elliott", "Tyler Reddick"], 1)},
    "Rockingham": {"leaders": (["Richard Petty"], 11)},
    "San Diego": {"leaders": (["Corey Heim"], 1)},
    "Sonoma": {"leaders": (["Jeff Gordon"], 5), "others": (["Kyle Larson", "Shane van Gisbergen"], 2)},
    "South Boston": {"leaders": (["Richard Petty"], 5)},
    "Talladega": {"leaders": (["Dale Earnhardt"], 10), "others": (["Brad Keselowski"], 6)},
    "Texas": {"leaders": (["Jimmie Johnson"], 7), "others": (["Denny Hamlin"], 3)},
    "Watkins Glen": {"leaders": (["Tony Stewart"], 5), "others": (["Chase Elliott", "Kyle Larson", "Shane van Gisbergen"], 2)},
}

# The rest of the real 2026 season (the table above runs through Iowa in
# August): wins that change a track's leaders, for leagues that open in 2027.
SEED_TRACK_WINS_LATE_2026 = {
    "Gateway": {"leaders": (["Kyle Busch", "Austin Cindric", "Joey Logano", "Denny Hamlin", "Kyle Larson"], 1)},
    "Kansas": {"leaders": (["Kyle Larson"], 5), "others": (["Denny Hamlin"], 4)},
}


def get_seed_track_wins(track_name):
    if engine.uses_real_2026_season() and track_name in SEED_TRACK_WINS_LATE_2026:
        return SEED_TRACK_WINS_LATE_2026[track_name]
    return SEED_TRACK_WINS.get(track_name) or {}


LOWER_SERIES_SEARCH_PREFIXES = {"nns": "national", "nts": "truck", "arca": "arca", "ev": "ev", "jr": "junior", "junior": "junior",
                                "w": "wseries", "iroc": "iroc", "senior": "senior"}


def lower_series_search_prefixes():
    """{search prefix: series key}: the short ones above, plus every other
    lower series by its key and by its name (with or without "Series",
    accents optional) -- "Canada", "Euro Series", "Mexico", "W Series"."""
    import unicodedata

    def plain(text):
        return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)).lower().strip()

    out = {k: v for k, v in LOWER_SERIES_SEARCH_PREFIXES.items() if v in engine.ALL_LOWER_SERIES_KEYS}
    for key in engine.ALL_LOWER_SERIES_KEYS:
        out.setdefault(plain(key), key)
        for name in {engine.get_series_name(key), engine.SERIES_DEFAULT_NAMES.get(key, key)}:
            name = plain(name)
            out.setdefault(name, key)
            if name.endswith(" series"):
                out.setdefault(name[:-len(" series")], key)
    return out


def split_lower_series_prefix(query):
    """(series key, rest of the query) when the search starts with a series
    name or abbreviation, else (None, query). The longest match wins."""
    import unicodedata
    q = (query or "").strip()
    folded = "".join(c for c in unicodedata.normalize("NFKD", q) if not unicodedata.combining(c)).lower()
    def fold(text):
        return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)).lower()

    # A Cup track whose name starts like a series ("Mexico City") is the track.
    longer_tracks = [fold(n) for n in engine.all_cup_track_names() if n]
    for prefix, key in sorted(lower_series_search_prefixes().items(), key=lambda kv: -len(kv[0])):
        if any(len(t) > len(prefix) and t.startswith(prefix + " ") and folded.startswith(t) for t in longer_tracks):
            continue
        if folded == prefix or folded.startswith(prefix + " ") or folded.startswith(prefix + ","):
            # Accents can change the length; cut the original by words.
            rest = q[len(prefix):] if len(folded) == len(q) else " ".join(q.split()[len(prefix.split()):])
            return key, rest.strip(" ,")
    return None, q


def _seed_track_wins(track_name):
    seed = get_seed_track_wins(track_name)
    wins = {}
    for key in ("leaders", "others"):
        if key in seed:
            names, count = seed[key]
            for name in names:
                wins[name] = wins.get(name, 0) + count
    return wins


def _lower_series_win_stream(series_key):
    """Every National ("national") or Truck ("truck") Series race win, oldest
    first: {year, week, race_index, track, driver, number, number_colors}.
    The permanent win record plus this season's results (for a save from
    before that record existed)."""
    found = {}
    for year, wins in engine.lower_series_win_history.items():
        for win in wins:
            if win.get("series") == series_key:
                found[(int(year), win["race_index"])] = {
                    "track": win.get("track"), "driver": win.get("driver"),
                    "number": win.get("number"), "number_colors": win.get("number_colors"),
                    "race_name": win.get("race_name") if " Series @ " not in str(win.get("race_name") or "") else None,
                }
    history = engine.lower_series_results_history_list(series_key)
    for race_index, result in enumerate(history):
        if result and result.get("results"):
            top = result["results"][0]
            found.setdefault((result.get("year", engine.current_year), race_index), {
                "track": result.get("track"), "driver": top.get("driver"),
                "number": top.get("number"), "number_colors": top.get("number_colors"),
                "race_name": result.get("race_name"),
            })
    label = engine.LOWER_SERIES_LABELS.get(series_key, "Truck Series")
    rows = []
    for (year, race_index), info in sorted(found.items()):
        saved = lower_series_saved_race(series_key, year, race_index)
        # The Cup week it ran (International/player-made series number
        # their own races).
        week = ((saved or {}).get("week") + 1) if isinstance((saved or {}).get("week"), int) else race_index + 1
        rows.append({"year": year, "week": week, "race_index": race_index, "series": label,
                     "series_key": series_key, **info,
                     "race_name": info.get("race_name") or (saved or {}).get("race_name"),
                     # Clickable when the race's results were kept.
                     "has_result": bool(saved and saved.get("results"))})
    return rows


def _cup_winner_row(item):
    race = item.get("race", {})
    year = item.get("year")
    race_index = (item.get("race_number") or 1) - 1
    _attach_saved_race_colors(race, year, race_index)
    return {
        "year": year,
        "race_number": item.get("race_number"),
        "race_name": race.get("race_name", race.get("track", "Unknown")),
        "track": race.get("track"),
        "winner": engine.format_saved_winner(race),
        "winner_name": race.get("winner"),
        "winner_number": race.get("winner_number"),
        "winner_number_colors": race.get("winner_number_colors"),
        "pole": race.get("pole", "N/A"),
        "pole_number": race.get("pole_number"),
        "pole_number_colors": race.get("pole_number_colors"),
    }


def api_race_winner_lookup_by_driver(query: str):
    """Cup races won by any driver whose name contains the query."""
    q = query.strip().lower()
    if len(q) < 3:
        return []
    return [
        _cup_winner_row(item) for item in engine.get_completed_race_stream()
        if q in str((item.get("race") or {}).get("winner") or "").lower()
    ]


def _winner_term_matches(term, year, texts):
    """One Race Winners search term: a year (exact) or text found in any of
    the race's track / race name / winner."""
    if term.isdigit():
        return int(term) == int(year or 0)
    return any(term in str(t or "").lower() for t in texts)


def _cup_winner_team(race):
    """The team of a saved Cup race's winning car."""
    for row in race.get("results") or []:
        if row.get("position") == 1:
            return row.get("team")
    rows = race.get("results") or []
    return rows[0].get("team") if rows else None


def _team_names_matching(term):
    """Every name (current and former) of any team whose name contains the
    search term, so a renamed team's wins under its old name count too."""
    names = set()
    for team_data in engine.teams:
        all_names = [team_data.get("name")] + list(team_data.get("former_names") or [])
        if any(term in str(n or "").lower() for n in all_names):
            names.update(n for n in all_names if n)
    for name in (engine.team_history or {}).keys():
        if term in str(name).lower():
            names.add(name)
    for item in engine.get_completed_race_stream():
        team = _cup_winner_team(item.get("race") or {})
        if team and term in team.lower():
            names.add(team)
    return names


def api_race_winner_multi_search(query: str):
    """Race Winners search with several comma-separated terms, all of which
    must match ("Corey Heim, Daytona", "Denny Hamlin, 2026",
    "Hendrick Motorsports, Martinsville"). Text terms match the track, race
    name, winner, or the winning team (Cup only -- National/Truck wins
    don't record a team). A leading
    NNS / NTS searches the National / Truck Series instead of the Cup
    Series ("NTS Justin Haley, Daytona")."""
    series_key, q = split_lower_series_prefix(query)
    terms = [t.strip().lower() for t in q.split(",") if t.strip()]
    team_aliases = {t: _team_names_matching(t) for t in terms if not t.isdigit()}
    if series_key:
        rows = [
            r for r in _lower_series_win_stream(series_key)
            if all(_winner_term_matches(t, r["year"], (r.get("track"), r.get("driver"))) for t in terms)
        ]
        return {"series": series_key, "rows": rows}
    rows = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        winner_team = _cup_winner_team(race)
        texts = (race.get("track"), race.get("race_name"), race.get("winner"))
        if all(
            _winner_term_matches(t, item.get("year"), texts)
            or (winner_team and winner_team in team_aliases.get(t, ()))
            for t in terms
        ):
            rows.append(_cup_winner_row(item))
    return {"series": "cup", "rows": rows}


def api_race_winner_lookup_lower(series_key: str, query: str):
    """National/Truck Series race winners for a Race Winners search after an
    NNS/NTS prefix: a year, or text matching the track or the winner."""
    q = query.strip().lower()
    rows = _lower_series_win_stream(series_key)
    if not q:
        return rows
    if q.isdigit():
        return [r for r in rows if r["year"] == int(q)]
    return [r for r in rows if q in str(r.get("track") or "").lower() or (len(q) >= 3 and q in str(r.get("driver") or "").lower())]


def _all_track_names():
    names = {}
    for pool in (engine.schedule, engine.potential_races, engine.street_courses):
        for race in pool:
            if race.get("name"):
                names.setdefault(race["name"], race.get("type"))
    for item in engine.get_completed_race_stream():
        name = (item.get("race") or {}).get("track")
        if name:
            names.setdefault(name, (item.get("race") or {}).get("type"))
    # Tracks only an International (or player-made) series races: the ones
    # on a running series' schedule, and any it has raced at.
    raced = {(w.get("series"), w.get("track")) for wins in (engine.lower_series_win_history or {}).values() for w in wins or []}
    for key, d in (engine.extra_series_defs or {}).items():
        for track_name in (d.get("tracks") or {}):
            if track_name not in names and (engine.is_series_enabled(key) or (key, track_name) in raced):
                names[track_name] = engine.extra_track_info(key, track_name)["type"]
    return names


def _cup_track_win_counts():
    counts = {}
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        if race.get("winner") and race.get("track"):
            per = counts.setdefault(race["track"], {})
            per[race["winner"]] = per.get(race["winner"], 0) + 1
    return counts


def _track_wins_leaders(track_name, in_game_counts):
    totals = _seed_track_wins(track_name)
    for driver, wins in (in_game_counts.get(track_name) or {}).items():
        totals[driver] = totals.get(driver, 0) + wins
    if not totals:
        return [], 0
    best = max(totals.values())
    return sorted(d for d, w in totals.items() if w == best), best


def _street_track_names():
    """Tracks any of whose races is a street race (the street-course pool,
    or e.g. the 2026 schedule's San Diego Street Race)."""
    races = [r for pool in (engine.schedule, engine.potential_races, engine.street_courses) for r in pool]
    races += [(item.get("race") or {}) for item in engine.get_completed_race_stream()]
    return {r.get("name") or r.get("track") for r in races if engine.is_street_course({"name": r.get("name") or r.get("track"), "race_name": r.get("race_name", "")})}


def _series_scheduled_tracks(series):
    """This season's tracks for a series other than Cup: {name: type}."""
    out = {}
    if series in engine.EXTRA_SERIES_KEYS:
        for slot in engine.extra_series_plan(series) or []:
            if slot.get("track"):
                out.setdefault(slot["track"], slot.get("type"))
        return out
    if not engine.is_series_enabled(series):
        return out
    for i in range(len(engine.schedule)):
        if engine.is_lower_series_week(series, i):
            track = engine.get_series_track(series, i) or {}
            if track.get("name") and track["name"] != "Unknown":
                out.setdefault(track["name"], track.get("type"))
    return out


def api_track_history(series="cup"):
    """History -> Track History for one series: the tracks it has raced at
    or has on this season's schedule, with its wins leader(s) at each (for
    Cup, pre-league totals plus in-game wins)."""
    street = _street_track_names()
    types = _all_track_names()
    rows = []
    if series == "cup" or series not in engine.ALL_LOWER_SERIES_KEYS:
        counts = _cup_track_win_counts()
        scheduled = {r.get("name") for r in engine.schedule}
        for name, track_type in sorted(types.items(), key=lambda kv: kv[0].lower()):
            leaders, wins = _track_wins_leaders(name, counts)
            raced = sum((counts.get(name) or {}).values()) or bool(_seed_track_wins(name))
            if not raced and name not in scheduled:
                continue
            rows.append({
                "track": name, "type": track_type,
                # Street courses are road courses in the game, but get their own section.
                "category": "street_race" if name in street else track_type,
                "leaders": leaders, "wins": wins,
                "cup_races": sum((counts.get(name) or {}).values()),
                "on_schedule": name in scheduled,
            })
        return rows
    wins_by_track = {}
    for win in _lower_series_win_stream(series):
        if win.get("track") and win.get("driver"):
            per = wins_by_track.setdefault(win["track"], {})
            per[win["driver"]] = per.get(win["driver"], 0) + 1
    scheduled = _series_scheduled_tracks(series)
    for name in sorted(set(wins_by_track) | set(scheduled), key=str.lower):
        per = wins_by_track.get(name) or {}
        best = max(per.values()) if per else 0
        # The series' own version of the track: the EV Series always runs
        # the road course (an oval's infield course included).
        track_type = "road_course" if series == "ev" else (scheduled.get(name) or types.get(name))
        rows.append({
            "track": name, "type": track_type,
            "category": "street_race" if name in street else track_type,
            "leaders": sorted(d for d, w in per.items() if w == best) if per else [],
            "wins": best,
            "races": sum(per.values()),
            "on_schedule": name in scheduled,
        })
    return rows


def api_track_history_detail(track_name: str):
    """One track's race winners in all three series (exact track name)."""
    counts = _cup_track_win_counts()
    leaders, wins = _track_wins_leaders(track_name, counts)
    cup = [_cup_winner_row(item) for item in engine.get_completed_race_stream()
           if (item.get("race") or {}).get("track") == track_name]
    lower = {key: [r for r in _lower_series_win_stream(key) if r.get("track") == track_name] for key in engine.ALL_LOWER_SERIES_KEYS}
    return {
        "track": track_name,
        "type": _all_track_names().get(track_name),
        "leaders": leaders,
        "wins": wins,
        "cup": cup,
        "national": lower["national"],
        "truck": lower["truck"],
        "arca": lower["arca"],
        "ev": lower["ev"],
        "junior": lower["junior"],
        **{key: lower[key] for key in engine.EXTRA_SERIES_KEYS},
        # False for a track only an International/player-made series races.
        "cup_track": track_name in engine.all_cup_track_names() or bool(cup),
        # The International/player-made series that race here.
        "series_here": [k for k, d in (engine.extra_series_defs or {}).items() if track_name in (d.get("tracks") or {})],
    }


# ---------------------------------------------------------------------------
# NASCAR Classics (History): races worth watching again, opened straight to
# their full results with the Race Events playing.
# ---------------------------------------------------------------------------

CLASSICS_SECTION_SIZE = 8      # races shown per section
CLASSICS_POOL_SIZE = 30        # the best races a ranked section picks from
CLASSICS_PREVIOUSLY_AT = 16    # most recent races at the upcoming track (any series)
_LEAD_CHANGE_EVENT_RE = re.compile(r"(passes .+ for the lead|takes the lead|to take the lead|inherits the lead)", re.I)


def _events_lead_changes(events):
    """Lead changes counted from a race's events (races saved before the
    count was kept with them)."""
    return sum(1 for ev in events or [] if ev.get("lap") and _LEAD_CHANGE_EVENT_RE.search(str(ev.get("text") or "")))


def _events_last_lap_pass(events, race_laps):
    """Whether the lead changed on the final lap, from the events."""
    final = int(race_laps or 0)
    return bool(final) and any(
        ev.get("lap") == final and _LEAD_CHANGE_EVENT_RE.search(str(ev.get("text") or ""))
        and "restart" not in str(ev.get("tag") or "").lower()
        for ev in events or [])


def _classic_cup_races():
    """Every saved Cup race that has Race Events: (year, race_index, race)."""
    out = []
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        if race.get("race_events") or race.get("race_events_z"):
            out.append((item["year"], (item.get("race_number") or 1) - 1, race))
    return out


def _classic_lower_races():
    """Every kept race of the other series with Race Events: (series, year,
    race_index, result). Finished seasons come from the race archive (an
    International/W/Senior/IROC/player-made race's events are kept packed
    there -- race_events_z; the Classics read only its summary fields), this
    season from its results."""
    out = []
    seasons = dict(engine.lower_series_race_archive or {})
    seasons[engine.current_year] = {key: engine.lower_series_results_history_list(key) for key in engine.ALL_LOWER_SERIES_KEYS}
    for year in sorted(seasons):
        for series in engine.ALL_LOWER_SERIES_KEYS:
            for idx, result in enumerate((seasons[year] or {}).get(series) or []):
                if result and (result.get("race_events") or result.get("race_events_z")):
                    out.append((series, year, idx, result))
    return out


def _lower_week(result, idx):
    """The Cup week another series' race ran (its slot for old results)."""
    week = result.get("week")
    return week if isinstance(week, int) else idx


def _lower_cautions(result):
    if result.get("caution_count") is not None:
        return result["caution_count"]
    return engine.count_caution_events(result.get("race_events"))


def _lower_overtime(result):
    return ((result.get("race_laps") or 0) > (result.get("scheduled_laps") or 10 ** 6)
            or bool(result.get("overtime_finish"))
            or any(ev.get("tag") == "Overtime" for ev in result.get("race_events") or []))


def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _classic_sort_key(item):
    """Oldest to newest across every series: year, Cup week, series order."""
    return (item["year"], item.get("week", item["race_index"]), _series_rank(item["series"]))


def _classic_item(series, year, race_index, race_name, detail=None, winner=None):
    return {"kind": "cup" if series == "cup" else "lower", "series": series, "year": year,
            "race_index": race_index, "race_name": race_name or "Race", "label": f"{year} {race_name or 'Race'}",
            "detail": detail, "winner": winner}


def _cup_item(year, idx, race, detail=None):
    return dict(_classic_item("cup", year, idx, race.get("race_name") or race.get("track"), detail, race.get("winner")), week=idx)


def _lower_item(series, year, idx, result, detail=None):
    top = (result.get("results") or [{}])[0]
    return dict(_classic_item(series, year, idx, result.get("race_name") or result.get("track"), detail, top.get("driver")),
                week=_lower_week(result, idx))


def _lower_lead_changes(result):
    if result.get("lead_changes") is not None:
        return result["lead_changes"]
    return _events_lead_changes(result.get("race_events"))


def _pick(pool, rng, count=CLASSICS_SECTION_SIZE):
    """A random handful of the pool (all of it when it's small), keeping the
    pool's order."""
    if len(pool) <= count:
        return list(pool)
    chosen = sorted(rng.sample(range(len(pool)), count))
    return [pool[i] for i in chosen]


def _classic_championships(lower_races):
    """Season finales of finished seasons, closest title fights first:
    (margin, item)."""
    out = []
    for year, races in (engine.race_winner_history or {}).items():
        finale = races[-1] if races else None
        if year >= engine.current_year or not finale or not (finale.get("race_events") or finale.get("race_events_z")):
            continue
        entries = sorted(engine.standings_history.get(year) or [], key=lambda e: e.get("position") or 999)
        if len(entries) >= 2:
            margin = (entries[0].get("points") or 0) - (entries[1].get("points") or 0)
            out.append((margin, _cup_item(year, len(races) - 1, finale,
                        f"{entries[0].get('driver')} wins the title by {margin} pt{'s' if margin != 1 else ''}")))
    lower_finales = {}
    for series, year, idx, result in lower_races:
        if year < engine.current_year:
            key = (series, year)
            if idx >= lower_finales.get(key, (-1, None))[0]:
                lower_finales[key] = (idx, result)
    for (series, year), (idx, result) in lower_finales.items():
        season = ((engine.lower_series_race_archive or {}).get(year) or {}).get(series) or []
        if any(season[idx + 1:]):
            continue
        rows = engine.get_lower_series_standings_rows(series, year=year)
        eligible = engine.title_eligible_rows(rows)
        rows = eligible if len(eligible) >= 2 else rows
        if len(rows) >= 2:
            margin = (rows[0].get("points") or 0) - (rows[1].get("points") or 0)
            out.append((margin, _lower_item(series, year, idx, result,
                        f"{rows[0].get('driver')} wins the title by {margin} pt{'s' if margin != 1 else ''}")))
    out.sort(key=lambda x: (x[0], -x[1]["year"]))
    return out


def api_nascar_classics():
    """The NASCAR Classics page: {"track", "sections": [{"key", "title",
    "items"}]}. "Previously at" is the upcoming race's track, newest first;
    every other section is a random handful of its best races, picked again
    each time the page opens (with its own random generator, so looking
    doesn't change the game's)."""
    rng = random.Random()
    cup_races = _classic_cup_races()
    lower_races = _classic_lower_races()
    by_cup = {(y, i): r for y, i, r in cup_races}
    by_lower = {(s, y, i): res for s, y, i, res in lower_races}

    def lower_winner(res):
        return ((res.get("results") or [{}])[0]).get("driver")

    if 0 <= engine.current_race < len(engine.schedule):
        upcoming = engine.schedule[engine.current_race].get("name")
    else:
        upcoming = engine.schedule[0].get("name") if engine.schedule else None
    previously = [_cup_item(y, i, r, f"Won by {r.get('winner')}") for y, i, r in cup_races
                  if upcoming and r.get("track") == upcoming]
    previously += [_lower_item(s, y, i, res, f"Won by {lower_winner(res)}") for s, y, i, res in lower_races
                   if upcoming and res.get("track") == upcoming]
    previously = sorted(previously, key=_classic_sort_key, reverse=True)[:CLASSICS_PREVIOUSLY_AT]

    photo = []
    for finish in engine.photo_finish_database or []:
        try:
            key = (int(finish.get("year")), int(finish.get("race_number")) - 1)
        except (TypeError, ValueError):
            continue
        if finish.get("margin") is None:
            continue
        detail = f"{finish.get('winner')} by {finish['margin']:.3f}s"
        if finish.get("series"):
            res = by_lower.get((finish["series"], key[0], key[1]))
            if res:
                photo.append((finish["margin"], _lower_item(finish["series"], key[0], key[1], res, detail)))
            continue
        race = by_cup.get(key)
        if race:
            photo.append((finish["margin"], _cup_item(key[0], key[1], race, detail)))
    photo.sort(key=lambda x: x[0])
    closest = _pick([item for _m, item in photo[:CLASSICS_POOL_SIZE]], rng)

    changes = [(race.get("lead_changes") or 0, _cup_item(y, i, race, f"{race.get('lead_changes') or 0} lead changes"))
               for y, i, race in cup_races]
    changes += [(_lower_lead_changes(res), _lower_item(s, y, i, res, f"{_lower_lead_changes(res)} lead changes"))
                for s, y, i, res in lower_races]
    changes = [c for c in changes if c[0] > 0]
    changes.sort(key=lambda x: -x[0])
    most_changes = sorted(_pick([item for _n, item in changes[:CLASSICS_POOL_SIZE]], rng),
                          key=lambda item: -int(str(item["detail"]).split()[0]))

    championships = _classic_championships(lower_races)
    classic_titles = sorted(_pick([item for _m, item in championships[:CLASSICS_POOL_SIZE]], rng),
                            key=lambda item: item["year"], reverse=True)

    last_lap = [_cup_item(y, i, r, r.get("last_lap_pass_note") or "Last-lap pass for the win")
                for y, i, r in cup_races if r.get("last_lap_pass_note")]
    last_lap += [_lower_item(s, y, i, res, "Last-lap pass for the win") for s, y, i, res in lower_races
                 if res.get("last_lap_pass") or (res.get("last_lap_pass") is None
                                                 and _events_last_lap_pass(res.get("race_events"), res.get("race_laps")))]
    last_lap_pick = sorted(_pick(last_lap, rng), key=lambda item: item["year"], reverse=True)

    first_wins = [_cup_item(y, i, r, f"{r.get('winner')}'s first Cup win") for y, i, r in cup_races if r.get("first_time_winner")]
    # Another series' first-time winners (from the league's own records, so
    # not in the first season that series ran).
    first_season, first_win = {}, {}
    for year in sorted(engine.lower_series_win_history or {}):
        for win in sorted(engine.lower_series_win_history[year] or [], key=lambda w: w.get("race_index", 0)):
            series = win.get("series")
            first_season.setdefault(series, year)
            first_win.setdefault((series, win.get("driver")), (year, win.get("race_index")))
    for (series, driver), (year, idx) in first_win.items():
        res = by_lower.get((series, year, idx))
        if res and year > first_season.get(series, year) and lower_winner(res) == driver:
            first_wins.append(_lower_item(series, year, idx, res,
                                          f"{driver}'s first {engine.get_series_name(series)} win"))
    first_pick = sorted(_pick(first_wins, rng), key=lambda item: item["year"], reverse=True)

    # Races that went past the scheduled distance (any series).
    overtime = [_cup_item(y, i, r, f"{r.get('race_laps')} laps ({r.get('scheduled_laps')} scheduled)")
                for y, i, r in cup_races if _lower_overtime(r)]
    overtime += [_lower_item(s, y, i, res, f"{res.get('race_laps')} laps ({res.get('scheduled_laps')} scheduled)"
                             if (res.get("race_laps") or 0) > (res.get("scheduled_laps") or 10 ** 6) else "Overtime finish")
                 for s, y, i, res in lower_races if _lower_overtime(res)]
    overtime_pick = sorted(_pick(overtime, rng), key=lambda item: item["year"], reverse=True)

    # The wildest races: the most cautions (any series).
    def cautions(events):
        return sum(1 for ev in events or [] if ev.get("tag") == "Caution")
    wild = [(_lower_cautions(r), _cup_item(y, i, r)) for y, i, r in cup_races]
    wild += [(_lower_cautions(res), _lower_item(s, y, i, res)) for s, y, i, res in lower_races]
    wild = [w for w in wild if w[0] >= 3]
    wild.sort(key=lambda x: -x[0])
    for count, item in wild:
        item["detail"] = f"{count} cautions"
    wild_pick = sorted(_pick([item for _c, item in wild[:CLASSICS_POOL_SIZE]], rng),
                       key=lambda item: -int(str(item["detail"]).split()[0]))

    # Cup wins from deep in the field.
    comebacks = []
    for y, i, r in cup_races:
        row = next((x for x in r.get("results") or [] if x.get("position") == 1), None)
        start = (row or {}).get("start")
        if isinstance(start, int) and start >= 20:
            comebacks.append((start / max(len(r.get("results") or []), 38), _cup_item(y, i, r, f"{r.get('winner')} wins from {_ordinal(start)}")))
    # (another series: from the back half of its field)
    for s, y, i, res in lower_races:
        row = next((x for x in res.get("full_results") or res.get("results") or [] if x.get("position") == 1), None)
        start = (row or {}).get("start")
        field = res.get("field_size") or len(res.get("full_results") or []) or 0
        if isinstance(start, int) and field and start >= max(12, round(field * 0.53)):
            comebacks.append((start / field, _lower_item(s, y, i, res, f"{row.get('driver')} wins from {_ordinal(start)}")))
    comebacks.sort(key=lambda x: -x[0])
    comeback_pick = sorted(_pick([item for _s, item in comebacks[:CLASSICS_POOL_SIZE]], rng),
                           key=lambda item: item["year"], reverse=True)

    # The crown jewels.
    jewels = [_cup_item(y, i, r, f"Won by {r.get('winner')}") for y, i, r in cup_races
              if engine.is_crown_jewel_race(r.get("race_name"))]
    # ...and the other series' races on a crown jewel weekend, at that track.
    for s, y, i, res in lower_races:
        cup = by_cup.get((y, _lower_week(res, i)))
        if cup and engine.is_crown_jewel_race(cup.get("race_name")) and cup.get("track") == res.get("track"):
            jewels.append(_lower_item(s, y, i, res, f"{cup.get('race_name')} weekend -- won by {lower_winner(res)}"))
    jewel_pick = sorted(_pick(jewels, rng), key=lambda item: item["year"], reverse=True)

    return {
        "track": upcoming,
        "sections": [
            {"key": "previously", "title": f"Previously at {upcoming}" if upcoming else "Previously at", "items": previously},
            {"key": "closest", "title": "Closest Finishes", "items": closest},
            {"key": "lead_changes", "title": "Most Lead Changes", "items": most_changes},
            {"key": "championships", "title": "Classic Championships", "items": classic_titles},
            {"key": "last_lap", "title": "Last Lap Passes", "items": last_lap_pick},
            {"key": "first_win", "title": "First Time Winners", "items": first_pick},
            {"key": "comebacks", "title": "From the Back", "items": comeback_pick},
            {"key": "overtime", "title": "Overtime Thrillers", "items": overtime_pick},
            {"key": "wild", "title": "Caution Fests", "items": wild_pick},
            {"key": "crown_jewels", "title": "Crown Jewels", "items": jewel_pick},
        ],
    }


def _exhibition_watch_items(year):
    """The exhibition races of a season that have Race Events, for the
    Watch dropdown: [{"kind": "exhibition", "exhibition", "section",
    "race_name"}]."""
    def pick(history, cache):
        result = (history or {}).get(year)
        if not result and cache and cache.get("year") == year:
            result = cache
        return result or {}
    items = []
    clash = pick(engine.clash_result_cache_history, engine.clash_result_cache)
    if clash.get("race_events"):
        items.append({"exhibition": "clash", "section": 0, "race_name": "The Clash"})
    duels = pick(engine.duel_result_cache_history, engine.duel_result_cache)
    sections = [n for n in (1, 2) if duels.get(f"duel{n}_results") or duels.get(f"duel{n}_winner")]
    for pos, n in enumerate(sections):
        if duels.get(f"duel{n}_events"):
            items.append({"exhibition": "duel", "section": pos, "race_name": f"Duel {n}"})
    allstar = pick(engine.allstar_result_cache_history, engine.allstar_result_cache)
    if allstar.get("allstar_results") and allstar.get("allstar_events"):
        items.append({"exhibition": "allstar", "section": 0, "race_name": allstar.get("allstar_track") or "All-Star Race"})
    if allstar.get("open_results") and allstar.get("open_events"):
        items.append({"exhibition": "allstar", "section": 1, "race_name": allstar.get("open_track") or "The Open"})
    return [dict(item, kind="exhibition", series="cup", year=year) for item in items]


def api_classics_catalog():
    """For the Watch dropdowns: {"years": [newest first], "series": {year:
    [series keys with races to watch]}}."""
    by_year = {}
    for year, _idx, _race in _classic_cup_races():
        by_year.setdefault(year, set()).add("cup")
    for series, year, _idx, _res in _classic_lower_races():
        by_year.setdefault(year, set()).add(series)
    for year in set(engine.clash_result_cache_history or {}) | set(engine.allstar_result_cache_history or {}) \
            | set(engine.duel_result_cache_history or {}) | {engine.current_year}:
        if _exhibition_watch_items(year):
            by_year.setdefault(year, set()).add("cup")
    order = list(engine.SERIES_KEYS)
    return {
        "years": sorted(by_year, reverse=True),
        "series": {year: [key for key in order if key in keys] for year, keys in by_year.items()},
    }


def api_classics_races(year: int, series: str):
    """The races of one season and series that can be watched, in schedule
    order (a Cup season's exhibitions first)."""
    if series == "cup":
        items = []
        races = engine.race_history if year == engine.current_year else (engine.race_winner_history.get(year) or [])
        for idx, race in enumerate(races):
            if race and (race.get("race_events") or race.get("race_events_z")):
                items.append(_cup_item(year, idx, race))
        exhibitions = _exhibition_watch_items(year)
        early = [e for e in exhibitions if e["exhibition"] in ("clash", "duel")]
        late = [e for e in exhibitions if e["exhibition"] == "allstar"]
        if late:
            # The All-Star weekend comes before its points race.
            at = min(len(items), max(0, engine.ALLSTAR_BEFORE_RACE_INDEX - 1))
            items = items[:at] + late + items[at:]
        return early + items
    if series not in engine.ALL_LOWER_SERIES_KEYS:
        return []
    if year == engine.current_year:
        season = engine.lower_series_results_history_list(series)
    else:
        season = ((engine.lower_series_race_archive or {}).get(year) or {}).get(series) or []
    return [_lower_item(series, year, idx, res) for idx, res in enumerate(season)
            if res and (res.get("race_events") or res.get("race_events_z"))]


# --- Exporting and importing a series of the player's (NMBeta 0.0.3.5) ---------

SERIES_FILE_FORMAT = "nmanager-series"


def api_export_series(key):
    """A series the player made, as a file another league can import: its
    type, countries, tracks, schedule, race distances and every Commissioner
    setting (no drivers or results -- those belong to the league)."""
    d = engine.extra_series_defs.get(key)
    if not d or d.get("builtin"):
        return None, "Only a series you made can be exported."
    tracks = []
    for name, entry in (d.get("tracks") or {}).items():
        t = {"name": name, "type": entry.get("type"), "track_length": entry.get("track_length")}
        if entry.get("race_name"):
            t["race_name"] = entry["race_name"]
        if entry.get("shared"):
            t["shared"] = True
        tracks.append(t)
    settings = {name: copy.deepcopy(engine.get_series_setting(key, name))
                for name in engine.series_setting_defaults(key)}
    return {
        "format": SERIES_FILE_FORMAT, "version": 1,
        "name": engine.get_series_name(key),
        "category": d.get("category"),
        "countries": list(d.get("countries") or []),
        "races_per_weekend": int(d.get("races_per_weekend") or 1),
        "own_tracks": bool(d.get("own_tracks")),
        "tracks": tracks,
        "rounds": list(d.get("rounds") or []),
        "weeks": [int(w) + 1 for w in d.get("weeks") or []],
        "race_miles": d.get("race_miles"),
        "road_course_miles": engine.extra_series_road_course_miles(d),
        "short_track_laps": d.get("short_track_laps"),
        "full_time_range": list(d.get("full_time_range") or []),
        "settings": settings,
    }, None


def api_import_series(data):
    """Add a series from an exported file to this league, off until turned
    on (like a new one). A name already in use gets a number; a track this
    league already has (a Cup track, say) is shared rather than copied."""
    if not isinstance(data, dict) or data.get("format") != SERIES_FILE_FORMAT:
        return None, "That isn't a series file exported from NManager."
    category = data.get("category")
    if category not in engine.EXTRA_SERIES_CATEGORIES:
        return None, "The series file has an unknown series type."
    valid_countries = ["Europe"] + list(engine.FOREIGN_COUNTRIES)
    countries = [c for c in dict.fromkeys(data.get("countries") or []) if c in valid_countries]
    if category == "international" and not countries:
        countries = ["Europe"]
    base = " ".join(str(data.get("name") or "Imported Series").split())[:34] or "Imported Series"
    taken = {engine.get_series_name(k).lower() for k in engine.SERIES_KEYS} \
        | {v.lower() for v in engine.LOWER_SERIES_LABELS.values()} | {"cup series"}
    name, n = base, 2
    while name.lower() in taken:
        name, n = f"{base} ({n})", n + 1
    try:
        key = engine.create_extra_series(name, category, countries[0] if countries else None,
                                         data.get("races_per_weekend") or 1, countries=countries or None,
                                         own_tracks=bool(data.get("own_tracks")))
    except ValueError as exc:
        return None, str(exc)
    d = engine.extra_series_defs[key]
    skipped = []
    skipped_settings = []
    try:
        existing = engine.all_track_names_everywhere() - set(d.get("tracks") or {})
        for t in data.get("tracks") or []:
            if not isinstance(t, dict):
                continue
            tname = " ".join(str(t.get("name") or "").split())[:40]
            if not tname or tname in d["tracks"]:
                continue
            if tname in existing:
                # This league already has a track by that name: race there.
                if tname in engine.all_cup_track_names():
                    src = engine._cup_track_copy(tname)
                else:
                    src = next(((o.get("tracks") or {})[tname] for o in engine.extra_series_defs.values()
                                if tname in (o.get("tracks") or {}) and not (o.get("tracks") or {})[tname].get("shared")), None) or t
                entry = {"name": tname, "type": src.get("type"), "track_length": src.get("track_length"), "shared": True}
            else:
                fields, err = _clean_track_fields({k: t.get(k) for k in ("type", "track_length", "race_name") if k in t})
                if err:
                    skipped.append(tname)
                    continue
                entry = {"name": tname, "type": fields["type"], "track_length": fields["track_length"]}
                if fields.get("race_name"):
                    entry["race_name"] = fields["race_name"]
            d["tracks"][tname] = entry
        update = {"rounds": [r for r in (data.get("rounds") or []) if r in d["tracks"]][:40]}
        for field in ("weeks", "race_miles", "road_course_miles", "short_track_laps", "full_time_range"):
            if data.get(field) not in (None, []):
                update[field] = data[field]
        _r, err = api_extra_series_action("update", key, update)
        if err:
            raise ValueError(err)
        defaults = engine.series_setting_defaults(key)
        settings = {k: v for k, v in (data.get("settings") or {}).items() if k in defaults and v != defaults[k]}
        if settings:
            _r, err = api_update_series_settings(key, settings)
            if err:
                # One at a time, keeping those this league accepts (a Chase
                # longer than this league's schedule allows, say).
                for name_, value in settings.items():
                    _r, err = api_update_series_settings(key, {name_: value})
                    if err:
                        skipped_settings.append(name_)
    except ValueError as exc:
        engine.delete_extra_series(key)
        return None, f"The series couldn't be imported: {exc}"
    engine.log_commissioner_action("series", f"{name} imported", series=key)
    return {"series": api_series_info(), "detail": _extra_series_detail(key), "key": key,
            "name": name, "skipped_tracks": skipped,
            "skipped_settings": skipped_settings}, None



def api_olympic_medals():
    """History -> Olympic medals: each Games' podium and the medal table by
    country."""
    medals = engine.olympic_medals()
    hosts = {}
    for d in engine.extra_series_defs.values():
        if d.get("field_rule") == "olympics":
            hosts = {int(y): h for y, h in (d.get("hosts") or {}).items()}
    games, table, drivers_table = [], {}, {}
    for year in sorted(medals, reverse=True):
        podium = medals[year]
        games.append({"year": year, "host": engine.olympic_place_name(hosts.get(year)) if hosts.get(year) else None,
                      "podium": [{"medal": m, "driver": n, "country": c} for m, (n, c) in zip(("Gold", "Silver", "Bronze"), podium)]})
        for m, (n, c) in zip(("gold", "silver", "bronze"), podium):
            row = table.setdefault(c or "—", {"country": c or "—", "gold": 0, "silver": 0, "bronze": 0})
            row[m] += 1
            drow = drivers_table.setdefault(n, {"driver": n, "country": c, "gold": 0, "silver": 0, "bronze": 0})
            drow[m] += 1
    order = lambda r: (-r["gold"], -r["silver"], -r["bronze"])
    return {"games": games,
            "table": sorted(table.values(), key=lambda r: order(r) + (r["country"],)),
            "drivers": sorted(drivers_table.values(), key=lambda r: order(r) + (r["driver"],))}


# ---------------------------------------------------------------------------
# Race Weekend overview (NMBeta 0.0.7.9): the week's track, forecast and
# track history, and a card per series -- racing this week first.
# ---------------------------------------------------------------------------

def _with_slot(series, slot, fn):
    """Run fn() with an International/player-made series' race `slot` active."""
    if series in engine.EXTRA_SERIES_KEYS and slot is not None:
        engine._extra_active_slot[series] = int(slot)
        try:
            return fn()
        finally:
            engine._extra_active_slot.pop(series, None)
    return fn()


def _qualifying_kept(series, slot):
    s = engine.current_race if slot is None else slot
    return engine.lower_series_qualifying_runs.get(f"{series}|{engine.current_year}|{s}")


def _winner_badge(name, number=None, colors=None):
    if not name:
        return None
    return {"driver": name, "number": number, "number_colors": colors}


def _series_champion_badge(key):
    """This season's champion in a series (its points leader among those
    who can win the title), as a badge -- for a card once the season's
    final race is run."""
    try:
        if key == "cup":
            ranked = engine.sort_standings_items(list(engine.standings.items()))
            if not ranked:
                return None
            name = ranked[0][0]
            number, colors = _driver_badge_now(name)
            return _winner_badge(name, number, colors)
        if engine.is_tournament(key):
            return None
        rows = engine.title_eligible_rows(engine.get_lower_series_standings_rows(key))
        if not rows:
            return None
        return _winner_badge(rows[0]["driver"], rows[0].get("number"), rows[0].get("number_colors"))
    except Exception:
        return None


def _series_card_weekly(key, week):
    race = engine.schedule[week]
    status = api_lower_series_status(key)
    slots = list(engine.lower_series_season_slots(key) or [])
    track = engine.get_series_track(key)
    if status["races_this_week"]:
        info = engine.lower_series_race_info(race, key) or {}
        laps = info.get("laps") or track.get("laps")
        last = engine.lower_series_last_result(key) if status["already_run"] else None
        win = None
        if last:
            top = (last.get("full_results") or last.get("results") or [{}])[0]
            win = _winner_badge(top.get("driver"), top.get("number"), top.get("number_colors"))
        return {
            "id": key, "series": key, "slot": None, "name": engine.get_series_name(key), "racing": True,
            "race_name": info.get("race_name") or engine.get_series_name(key),
            "track": track.get("name"), "laps": laps,
            "miles": round(float(laps or 0) * float(track.get("track_length") or 0), 1),
            "race_number": (slots.index(week) + 1) if week in slots else None, "races_total": len(slots),
            "qualifying_done": _qualifying_kept(key, None) is not None, "race_done": status["already_run"],
            "qualifying_format": engine.series_qualifying_format(key, track),
            "winner": win, "season_final": status["season_final"],
            "champion": _series_champion_badge(key) if status["season_final"] and status["already_run"] else None,
        }
    nxt = next((w for w in slots if w > week), None)
    return {
        "id": key, "series": key, "slot": None, "name": engine.get_series_name(key), "racing": False,
        "next_race": (engine.lower_series_race_info(engine.schedule[nxt], key) or {}).get("race_name") if nxt is not None else None,
        "next_week": nxt + 1 if nxt is not None else None,
        "champion": _series_champion_badge(key) if nxt is None and slots else None,
    }


def _series_cards_extra(key, week):
    plan = engine.extra_series_plan(key)
    history = engine.lower_series_results_history_list(key)
    slots = list(engine.extra_series_week_slots(key))
    cards = []
    for slot in slots:
        info = plan[slot]
        done = bool(slot < len(history) and history[slot])
        win = None
        if done:
            top = (history[slot].get("full_results") or history[slot].get("results") or [{}])[0]
            win = _winner_badge(top.get("driver"), top.get("number"), top.get("number_colors"))
        laps = info.get("laps")
        cards.append({
            "id": f"{key}:{slot}", "series": key, "slot": slot, "name": engine.get_series_name(key), "racing": True,
            "race_name": info.get("race_name"), "track": info.get("track"), "laps": laps,
            "miles": round(float(laps or 0) * float(info.get("track_length") or 0), 1),
            "race_number": slot + 1, "races_total": len(plan),
            "qualifying_done": _qualifying_kept(key, slot) is not None, "race_done": done,
            "qualifying_format": engine.series_qualifying_format(key, {"type": info.get("type") or info.get("track_type")}),
            "winner": win, "season_final": slot == len(plan) - 1,
            "champion": _series_champion_badge(key) if done and slot == len(plan) - 1 else None,
        })
    if cards:
        return cards
    if engine.is_tournament(key):
        return []  # a tournament shows only while it's on
    nxt = next((i for i, p in enumerate(plan) if p.get("week", 0) > week and not (i < len(history) and history[i])), None)
    return [{
        "id": key, "series": key, "slot": None, "name": engine.get_series_name(key), "racing": False,
        "next_race": plan[nxt]["race_name"] if nxt is not None else None,
        "next_week": (plan[nxt].get("week", 0) + 1) if nxt is not None else None,
        "champion": _series_champion_badge(key) if nxt is None and plan else None,
    }]


def _driver_badge_now(name):
    """A driver's badge for the track-history box: his current number if
    he has a car, else the number from his last Cup win in the game, else
    his number from the real-life champions list."""
    number = engine.get_driver_number(name) if engine.get_seat_for_driver(name) else None
    if number:
        return number, engine.get_number_colors_for_driver(name)
    for item in reversed(engine.get_completed_race_stream()):
        race = item.get("race") or {}
        if race.get("winner") == name and race.get("winner_number"):
            _attach_saved_race_colors(race, item.get("year"), (item.get("race_number") or 1) - 1)
            return race.get("winner_number"), race.get("winner_number_colors")
    for row in engine.REAL_LIFE_CHAMPIONS.values():
        cup = (row or {}).get("cup")
        if cup and cup[1] == name:
            return cup[0], engine.get_number_colors_for_driver(name)
    return None, None


def _active_driver_names():
    return {d.get("name") for d in engine.drivers} | {p.get("name") for p in engine.prospects}


def api_weekend_track_history(series="cup"):
    """The Race Weekend's TRACK HISTORY box for this week's track, in one
    series: its most recent winner here, the active driver with the most
    wins here, and the all-time leader."""
    if not (0 <= engine.current_race < len(engine.schedule)):
        return None
    cup_race = engine.schedule[engine.current_race]
    track_name = (engine.get_series_track(series) or {}).get("name") if series != "cup" else cup_race.get("name")
    active = _active_driver_names()
    # The car each driver last won here in (his badge in the leader rows).
    won_in = {}
    if series == "cup":
        counts = dict(_seed_track_wins(track_name))
        last = None
        for item in engine.get_completed_race_stream():
            race = item.get("race") or {}
            if race.get("track") == track_name and race.get("winner"):
                counts[race["winner"]] = counts.get(race["winner"], 0) + 1
                last = item
                won_in[race["winner"]] = item
        recent = None
        if last:
            race = last["race"]
            _attach_saved_race_colors(race, last.get("year"), (last.get("race_number") or 1) - 1)
            recent = _winner_badge(race["winner"], race.get("winner_number"), race.get("winner_number_colors"))
            recent["year"] = last.get("year")
    else:
        counts, recent = {}, None
        for win in _lower_series_win_stream(series):
            if win.get("track") == track_name and win.get("driver"):
                counts[win["driver"]] = counts.get(win["driver"], 0) + 1
                recent = _winner_badge(win["driver"], win.get("number"), win.get("number_colors"))
                won_in[win["driver"]] = (win.get("number"), win.get("number_colors"))

    def badge_for(name):
        """Historically accurate: the car he last won here in; for wins
        only from real life, the number he raced most in his Cup career, in
        his real-life colors (get_hof_number)."""
        got = won_in.get(name)
        if isinstance(got, dict):
            race = got["race"]
            _attach_saved_race_colors(race, got.get("year"), (got.get("race_number") or 1) - 1)
            if race.get("winner_number"):
                return race.get("winner_number"), race.get("winner_number_colors")
        elif got and got[0]:
            return got
        number, colors = engine.get_hof_number(name)
        if number:
            return number, colors
        return _driver_badge_now(name)

    def leader(pool):
        if not pool:
            return None
        name, wins = max(pool.items(), key=lambda kv: (kv[1], kv[0]))
        number, colors = badge_for(name)
        return {"driver": name, "wins": wins, "number": number, "number_colors": colors}

    return {
        "series": series, "track": track_name,
        "most_recent": recent,
        "active_leader": leader({n: w for n, w in counts.items() if n in active}),
        "all_time_leader": leader(counts),
    }


def api_race_weekend_overview(pending_session=None, history_series="cup"):
    if not (0 <= engine.current_race < len(engine.schedule)):
        return None
    week = engine.current_race
    race = engine.schedule[week]
    place, _climate = engine.track_location(race)
    session = pending_session if is_current_race_session(pending_session) else None
    saved = (engine.race_history[week] if week < len(engine.race_history) else None) or None
    cup_win = None
    if saved and saved.get("winner"):
        _attach_saved_race_colors(saved, engine.current_year, week)
        cup_win = _winner_badge(saved["winner"], saved.get("winner_number"), saved.get("winner_number_colors"))
    cards = [{
        "id": "cup", "series": "cup", "slot": None, "name": engine.get_series_name("cup"), "racing": True,
        "race_name": engine.get_race_display_name(race), "track": race.get("name"), "laps": race.get("laps"),
        "miles": engine.get_race_distance_miles(race), "race_number": week + 1, "races_total": len(engine.schedule),
        "qualifying_done": bool((session or {}).get("qualifying_done")) or bool(saved),
        "qualifying_format": "time_trials" if engine.is_daytona_500(week) else engine.series_qualifying_format("cup", race),
        "race_done": bool(saved), "winner": cup_win, "season_final": week == len(engine.schedule) - 1,
        "race_index": week,
        "champion": _series_champion_badge("cup") if saved and week == len(engine.schedule) - 1 else None,
    }]
    others = []
    for key in engine.SERIES_KEYS:
        if key == "cup" or not engine.is_series_enabled(key):
            continue
        if key in engine.EXTRA_SERIES_KEYS:
            others += _series_cards_extra(key, week)
        else:
            others.append(_series_card_weekly(key, week))
    # Series racing this weekend above those off this week.
    cards += [c for c in others if c["racing"]] + [c for c in others if not c["racing"]]
    history_options = ["cup"] + [c["series"] for c in cards if c["racing"] and c["series"] != "cup"
                                 and not engine.is_tournament(c["series"])]
    option_names = {}
    # College Series conference races: one choice per conference racing.
    if "college" in history_options:
        plan = engine.extra_series_plan("college")
        conf_slots = [(sl, plan[sl].get("conference")) for sl in engine.extra_series_week_slots("college", week)
                      if 0 <= sl < len(plan) and plan[sl].get("conference") not in (None, "Playoffs")]
        if conf_slots:
            i = history_options.index("college")
            keys = [f"college@{sl}" for sl, _c in conf_slots]
            history_options = [k for k in history_options if k != "college"]
            history_options[i:i] = keys
            for (sl, conf), k in zip(conf_slots, keys):
                option_names[k] = f"{engine.get_series_name('college')} \u2014 {conf}"
            if history_series == "college":
                history_series = keys[0]
    if history_series not in history_options:
        history_series = "cup"
    hs_series, hs_slot = (history_series.split("@") + [None])[:2]
    # The series picked in TRACK INFORMATION: its track's information,
    # forecast and history. A series at another track gets that track's
    # forecast; one at the Cup venue (the EV Series on an oval's road course)
    # shares the Cup forecast.
    shown = race
    forecast = engine.race_weekend_forecast(week)
    if history_series != "cup":
        shown = _with_slot(hs_series, hs_slot, lambda: engine.get_series_track(hs_series)) or race
        if shown.get("name") != race.get("name"):
            place = engine.track_location(shown)[0]
            forecast = _with_slot(hs_series, hs_slot, lambda: engine.series_weekend_forecast(hs_series, week))
    return {
        "week": week + 1,
        "track": shown.get("name"),
        "cup_track": race.get("name"),
        "race_name": engine.get_race_display_name(race),
        "location": place,
        "type": shown.get("type"),
        "track_length": shown.get("track_length"),
        "outline": engine.track_outline_for(shown),
        "date": engine.race_week_date(week).isoformat(),
        "forecast": forecast,
        "is_speedweeks": engine.is_daytona_500(week),
        "chase_drivers": _cup_chase_driver_names(week),
        "history": _with_slot(hs_series, hs_slot, lambda: api_weekend_track_history(hs_series)),
        "history_series": history_series,
        "history_options": [{"key": k, "name": option_names.get(k) or engine.get_series_name(k)}
                            for k in dict.fromkeys(history_options)],
        "cards": cards,
        "special_events": [api_special_event_card(k) for k in engine.special_events_this_week()],
        # The All-Star Race's weekend (its card sits with the week's races).
        "allstar_this_week": engine.exhibition_enabled("allstar") and engine.current_race == engine.ALLSTAR_BEFORE_RACE_INDEX - 1,
        "season_last_week": week == len(engine.schedule) - 1,
    }


def api_lower_series_entry_list(series, slot=None):
    series = _lower_series_key(series)

    def build():
        field = engine.get_lower_series_entry_list(series) or []
        rows = [{"number": e.get("number"), "number_colors": e.get("number_colors"), "driver": e.get("driver"),
                 "status": "Full-time" if e.get("full_time") else ("Part-time" if e.get("scores_points") else "Guest"),
                 "make": e.get("make")} for e in field]
        rows.sort(key=lambda r: engine.sort_car_number_value(r["number"]))
        return rows
    rows = _with_slot(series, slot, build)
    if not rows:
        return None, f"No {engine.get_series_name(series)} field this week."
    return {"series": series, "entries": college_tag(series, rows), "chase_drivers": _lower_series_chase_driver_names(series)}, None


def api_lower_series_qualify(series, slot=None):
    """QUALIFYING for a non-Cup series: runs (or shows) the session -- its
    order is the race's starting lineup."""
    series = _lower_series_key(series)

    def build():
        lineup = engine.lower_series_lineup(series)
        if not lineup:
            return None
        field = {e["driver"]: e for e in engine.get_lower_series_entry_list(series) or []}
        rows = []
        dnq = set(lineup.get("dnq") or [])
        for pos, name in enumerate(lineup["order"], start=1):
            e = field.get(name) or {}
            rows.append({"position": "DNQ" if name in dnq else pos, "number": e.get("number"), "number_colors": e.get("number_colors"),
                         "driver": name, "make": e.get("make"), "dnq": name in dnq,
                         "status": "Full-time" if e.get("full_time") else ("Part-time" if e.get("scores_points") else "Guest")})
        return {"series": series, "rained_out": lineup["rained_out"], "lineup": college_tag(series, rows),
                "qualifying_format": lineup.get("format") or "time_trials",
                "heats": _heat_rows(lineup.get("heats"), colors_by_driver={n: (e.get("number"), e.get("number_colors")) for n, e in field.items()}),
                "chase_drivers": _lower_series_chase_driver_names(series)}
    result = _with_slot(series, slot, build)
    if not result:
        return None, f"No {engine.get_series_name(series)} race this week."
    return result, None


def api_race_weekend_next_weekend(pending_session):
    """NEXT WEEKEND: runs whatever's still waiting this week (the Cup race,
    every other series' races) and moves on to next week."""
    if engine.current_race >= len(engine.schedule):
        return None, None
    week = engine.current_race
    saved = week < len(engine.race_history) and engine.race_history[week]
    if not saved:
        session = api_get_or_create_pending_session(pending_session)
        if session is not None:
            if engine.is_daytona_500(week):
                _ensure_grid(session)  # The Clash, qualifying and the Duels first
            api_race_weekend_run_race(session, hold=True)
    api_run_all_lower_series_this_week()
    engine.current_race = week + 1
    result = {"season_complete": engine.current_race >= len(engine.schedule), "week": engine.current_race + 1}
    if not saved:
        # The player hasn't seen this race: how it came out.
        result["race"] = _week_race_result(week)
    return result, None


def _week_race_result(week):
    """A Cup race in a couple of lines: who won, and the player's cars."""
    race = engine.race_history[week] if 0 <= week < len(engine.race_history) else None
    if not race or not race.get("winner"):
        return None
    _attach_saved_race_colors(race, engine.current_year, week)
    return {"race_index": week, "race_name": race.get("race_name") or race.get("track"),
            "winner": _winner_badge(race["winner"], race.get("winner_number"), race.get("winner_number_colors")),
            "player": player_race_rows(race)}


def player_race_rows(race):
    """Where the player's cars finished in a saved Cup race."""
    if engine.team is None:
        return []
    name = engine.team.get("team_name")
    rows = []
    for i, r in enumerate(race.get("results") or []):
        if r.get("team") == name:
            rows.append({"driver": r.get("driver"), "number": r.get("number"), "number_colors": r.get("number_colors"),
                         "finish": r.get("finish") or r.get("position") or i + 1, "start": r.get("start"), "status": r.get("status")})
    return rows


# ---------------------------------------------------------------------------
# All-Star weekend page (NMBeta 0.0.8.5): laid out like Race Weekend
# ---------------------------------------------------------------------------

def api_allstar_overview(pending_allstar):
    """The All-Star weekend's status plus its track, forecast and the
    All-Star Race's history (most recent winner, active and all-time
    leaders)."""
    result = api_allstar_status(pending_allstar)
    track = engine.get_allstar_track()
    place, _climate = engine.track_location(track)
    counts, recent, won_in = {}, None, {}
    for row in api_allstar_winners():
        if row.get("driver") and row.get("year") != engine.current_year:
            counts[row["driver"]] = counts.get(row["driver"], 0) + 1
            recent = _winner_badge(row["driver"], row.get("number"), row.get("number_colors"))
            recent["year"] = row["year"]
            won_in[row["driver"]] = (row.get("number"), row.get("number_colors"))
    active = _active_driver_names()

    def leader(pool):
        if not pool:
            return None
        name, wins = max(pool.items(), key=lambda kv: (kv[1], kv[0]))
        number, colors = won_in.get(name) or _driver_badge_now(name)
        return {"driver": name, "wins": wins, "number": number, "number_colors": colors}

    result.update({
        "track": track.get("name"),
        "location": place,
        "type": track.get("type"),
        "track_length": track.get("track_length"),
        "outline": engine.track_outline(track.get("name")),
        "forecast": engine.allstar_weekend_forecast(),
        "history": {
            "most_recent": recent,
            "active_leader": leader({n: w for n, w in counts.items() if n in active}),
            "all_time_leader": leader(counts),
        },
    })
    return result


def api_allstar_finish(pending_allstar):
    """NEXT WEEKEND on the All-Star weekend: runs whatever's left (The Open,
    a fan vote if none was cast, the race)."""
    session = pending_allstar
    if engine.allstar_result_cache and engine.allstar_result_cache.get("year") == engine.current_year:
        return session
    if not session or not session.get("open_results"):
        session = api_allstar_run_open(session)
    if not session.get("fan_vote_winner"):
        candidates = session.get("fan_vote_candidates", [])
        name = None
        if candidates:
            entry = random.choice(candidates)
            name = entry["driver"] if isinstance(entry, dict) else entry
        session = api_allstar_cast_fan_vote(session, name)
    return api_allstar_run_race(session)


# --- Silly season: series moves popups and the Rumor Tracker (NMBeta 0.0.12.2)

SERIES_LADDER_RANK = {"cup": 0, "national": 1, "truck": 2, "arca": 3}


def _ladder_rank(key):
    return SERIES_LADDER_RANK.get(key, 4)


def silly_series_keys():
    """Every series besides Cup that's on, in display order."""
    keys = [k for k in engine.ALL_LOWER_SERIES_KEYS + tuple(engine.EXTRA_SERIES_KEYS)
            if engine.is_series_enabled(k) and not engine.is_tournament(k)
            and engine.extra_series_roster(k) not in ("iroc",)]
    return sorted(dict.fromkeys(keys), key=lambda k: (engine.SERIES_DISPLAY_RANK.get(k, 50), k))


def _series_full_timers(key, year):
    """The series' full-time drivers in `year`: from its standings once it
    has raced, else (this season, before it starts) the drivers lined up.
    (Remembered for the length of one api_series_moves call.)"""
    if _PROSPECT_FROZEN():
        hit = _SERIES_FT_CACHE.get((key, year))
        if hit is None:
            hit = _SERIES_FT_CACHE[(key, year)] = _series_full_timers_uncached(key, year)
        return hit
    return _series_full_timers_uncached(key, year)


def _PROSPECT_FROZEN():
    return bool(engine._PROSPECT_INDEX.get("frozen"))


def _series_full_timers_uncached(key, year):
    rows = [r for r in engine.get_lower_series_standings_rows(key, year=year) if r.get("starts")]
    if rows:
        return {r["driver"] for r in rows if r.get("full_time", True)}
    if year != engine.current_year:
        return set()
    try:
        if key in engine.LOWER_SERIES_KEYS:
            return set(engine.get_lower_series_regular_entries(key))
        if key == "ev":
            return set(engine.get_ev_series_regulars())
        if key == "junior":
            return set(engine.get_junior_series_regulars())
        return set(engine.get_extra_series_regulars(key))
    except Exception:
        return set()


def _cup_starts(name, year):
    return sum(1 for race in engine.race_winner_history.get(year) or []
               for r in (race or {}).get("results") or [] if r.get("driver") == name)


def _main_series_in(name, year, exclude=None):
    """The series (not Cup) a driver ran the most races in that year."""
    best = None
    for k in engine.ALL_LOWER_SERIES_KEYS + tuple(engine.EXTRA_SERIES_KEYS):
        if k == exclude:
            continue
        row = (engine.lower_series_standings_dict(k).get(year) or {}).get(name)
        starts = (row or {}).get("starts", 0) if isinstance(row, dict) else 0
        if starts and (best is None or starts > best[1]):
            best = (k, starts)
    return best[0] if best else None


def _came_from_note(name, key, year):
    """Where a new full-timer of `key` in year+1 came from."""
    prev_full = _series_full_timers(key, year)
    if _cup_starts(name, year) >= 10:
        return (f"after losing {engine.get_pronoun(name, 'possessive')} Cup ride" if name not in engine.get_full_time_driver_names()
                else "from the Cup Series")
    other = _main_series_in(name, year, exclude=key)
    mine = (engine.lower_series_standings_dict(key).get(year) or {}).get(name)
    if mine and name not in prev_full:
        return "up from a part-time schedule"
    if other:
        verb = "up" if _ladder_rank(other) > _ladder_rank(key) else "down"
        return f"moves {verb} from the {engine.get_series_name(other)}"
    src = engine.get_lower_series_source(name) or {}
    if src.get("feeder_from"):
        return f"moves up from the {engine.get_series_name(src['feeder_from'])}"
    return "series debut"


def _where_now_note(name, key, year):
    """Where a full-timer of `key` in `year` went for year+1."""
    if name in engine.get_retired_driver_names():
        return "retired"
    team, seat = engine.find_team_and_seat(name)
    if team and seat and engine.is_full_time_seat(seat):
        return f"to a Cup ride with {team.get('name')}"
    src = engine.get_lower_series_source(name) or engine.get_driver_data(name) or {}
    if key == "junior" and src.get("age", 0) > engine.JUNIOR_SERIES_MAX_AGE:
        aged = "aged out"
    else:
        aged = None
    for k in silly_series_keys():
        if k != key and name in _series_full_timers(k, year + 1):
            verb = "up" if _ladder_rank(k) < _ladder_rank(key) else "over" if _ladder_rank(k) == _ladder_rank(key) else "down"
            return (f"{aged}, " if aged else "") + f"moves {verb} to the {engine.get_series_name(k)}"
    if engine.is_international_series(key) if hasattr(engine, "is_international_series") else False:
        if not src.get("series_only") and src:
            return "leaves for the U.S. series"
    if aged:
        return aged
    label = engine.get_driver_lower_series(name) if src else None
    if label and label != engine.get_series_name(key) and label != engine.LOWER_SERIES_LABELS.get(key):
        return f"part-time in the {label}"
    return "part-time" if src else "no ride"


def _part_time_label(appetite):
    return "a heavy part-time schedule" if appetite >= 0.7 else "a partial schedule" if appetite >= 0.4 else "select races"


def _series_part_timers(key):
    try:
        if key in ("national", "truck"):
            names = list(engine.get_part_time_assignment_map(key).keys())
        elif key == "arca":
            names = list(engine.get_arca_part_time_pool().keys())
        elif key == "junior":
            names = list(engine.get_junior_series_part_timers().keys())
        elif key == "ev":
            regs = engine.get_ev_series_regulars()
            names = [n for n in engine.get_ev_series_specialists() if n not in regs]
        else:
            regs = engine.get_extra_series_regulars(key)
            names = [n for n in engine.get_extra_series_pool(key) if n not in regs]
    except Exception:
        names = []
    def old_enough(n):
        src = engine.get_lower_series_source(n) or engine.get_driver_data(n) or {}
        return src.get("age", 99) >= engine.LOWER_SERIES_MIN_RACING_AGE
    rows = [(engine.part_time_appetite(key, n), n) for n in names if old_enough(n)]
    rows.sort(key=lambda x: (-x[0], x[1]))
    return rows


def _driver_line(name, note, year=None):
    number, colors = engine.get_display_number_and_colors(name)
    if str(number or "").strip("?") == "":
        number, colors = None, None
    if year is not None:
        badge = _recap_last_number(name, year)
        number, colors = badge.get("number") or number, badge.get("number_colors") or colors
    return {"driver": name, "note": note, "number": number, "number_colors": colors}


def api_series_moves(year):
    """The season recap's popups: for each series, who's new full-time
    for year+1 (and from where), who lost a full-time ride (and where they
    went), and -- for the coming season -- the busiest part-timers."""
    # Hundreds of driver lookups: build the indexes once (this took many
    # seconds in the browser and could run it out of time / memory).
    _SERIES_FT_CACHE.clear()
    try:
        with engine.frozen_prospect_index():
            return _api_series_moves(year)
    finally:
        _SERIES_FT_CACHE.clear()


_SERIES_FT_CACHE = {}


def _api_series_moves(year):
    out = []
    upcoming = year + 1 == engine.current_year
    for key in silly_series_keys():
        before = _series_full_timers(key, year)
        after = _series_full_timers(key, year + 1)
        if not before and not after:
            continue
        crossovers = set(engine.pick_ev_series_crossovers()) if key == "ev" and upcoming else set()
        new = [_driver_line(n, _came_from_note(n, key, year) + (" (crossover)" if n in crossovers else ""))
               for n in sorted(after - before)] if after else []
        lost = [_driver_line(n, _where_now_note(n, key, year), year) for n in sorted(before - after)] if after else []
        part = []
        if upcoming:
            for appetite, n in _series_part_timers(key)[:8]:
                part.append(_driver_line(n, _part_time_label(appetite)))
        out.append({"key": key, "name": engine.get_series_name(key), "new": new, "lost": lost,
                    "part_time": part, "full_time_count": len(after), "pending": not after})
    return {"year": year, "series": out}


# Rumor Tracker ----------------------------------------------------------

def _resign_outlook(driver, team_data=None, seat=None):
    """How a driver in the last year of his deal looks to re-sign: the
    offseason's re-sign odds (engine.offseason()), roughly."""
    name = driver.get("name")
    if engine.is_driver_announced_final_season(name):
        return "Final season"
    deal = engine.announced_deal_for(name, kinds=("replacement",))
    if deal and deal.get("driver") == name:
        return "Leaving"
    chance = engine.contract_re_sign_chance(driver, team_data, seat)
    if chance >= 97:
        return "Likely to re-sign"
    if chance >= 85:
        return "Expected to re-sign"
    return "Uncertain"


def _seat_candidates(team_data, exclude, limit=3):
    """Drivers linked to a Cup seat: the team's own pipeline first, then the
    best free agents and lower-series drivers who could step in."""
    picks = []
    for p in engine.prospects:
        name = p.get("name")
        if not name or name in exclude or p.get("is_player") or engine.extra_series_of(p) or engine.is_ev_specialist(p):
            continue
        if p.get("age", 0) < 18:
            continue
        score = p.get("skill", 60) + (40 if engine.prospect_team_matches(p, team_data) else 0)
        picks.append((score, name, "development driver" if engine.prospect_team_matches(p, team_data) else "prospect"))
    for name in engine.free_agents:
        d = engine.get_driver_data(name) or {}
        if name in exclude or d.get("is_player") or d.get("road_ringer"):
            continue
        score = d.get("skill", 60) + (5 if d.get("manufacturer") == team_data.get("manufacturer") else 0)
        picks.append((score, name, "free agent"))
    picks.sort(key=lambda x: (-x[0], x[1]))
    out, seen = [], set()
    for _s, name, kind in picks:
        if name in seen:
            continue
        seen.add(name)
        out.append(_driver_line(name, kind))
        if len(out) >= limit:
            break
    return out


def _offseason_pressure():
    """Seats the offseason is likely to shake up even with drivers under
    contract (mirrors engine.run_frustrated_star_moves(), retirements and
    the charter market): {(team, number): (status, [links], note)}."""
    out = {}
    eng = engine
    lookup = {d["name"]: d for d in eng.drivers}
    def protected(name, t):
        return (not name or eng.is_driver_owner_for_team(name, t) or eng.is_driver_announced_final_season(name)
                or any(m.get("successor") == name for m in eng.pending_announced_retirement_moves)
                or (lookup.get(name) or {}).get("is_player"))
    live = [t for t in eng.teams if not t.get("closed") and not eng.is_user_team_data(t)]
    # Stars in cars well below their level look for a better ride.
    stars = []
    for t in live:
        for seat in eng.get_full_time_seats(t):
            name = seat.get("driver")
            d = lookup.get(name)
            if not d or protected(name, t) or eng.announced_deal_for(name):
                continue
            gap = d.get("skill", 75) - t.get("car_rating", 75)
            if gap >= 7 or (gap >= 4 and engine.is_young_talented_driver(d)):
                stars.append((gap, t, seat, d))
    stars.sort(key=lambda x: -x[0])
    for gap, t, seat, d in stars:
        targets = []
        for tt in live:
            if tt is t or tt.get("car_rating", 75) - t.get("car_rating", 75) < 5:
                continue
            for ts in eng.get_full_time_seats(tt):
                occ = lookup.get(ts.get("driver"))
                if not occ or protected(occ["name"], tt) or eng.announced_deal_for(occ["name"]):
                    continue
                if d.get("skill", 75) - occ.get("skill", 70) < 5:
                    continue
                try:
                    if not engine.can_replace_current_driver(occ, d, tt, ts):
                        continue
                except Exception:
                    continue
                targets.append((tt.get("car_rating", 75) * 2 + d.get("skill", 75) - occ.get("skill", 70), tt, ts, occ))
        if not targets:
            continue
        targets.sort(key=lambda x: -x[0])
        likely = "Likely to move" if gap >= 14 else "Wants a better ride"
        out.setdefault((t.get("name"), str(seat.get("number"))), (likely, [
            _driver_line(x[3]["name"], f"could lose the #{x[2].get('number')} at {x[1]['name']}") for x in targets[:2]], None))
        for _sc, tt, ts, occ in targets[:2]:
            key = (tt.get("name"), str(ts.get("number")))
            prev = out.get(key)
            links = (prev[1] if prev and prev[0] == "Seat at risk" else []) + [_driver_line(d["name"], f"wants a better car than {t['name']}'s")]
            if not prev or prev[0] == "Seat at risk":
                out[key] = ("Seat at risk", links[:3], None)
    # Drivers well below their car, or at the bottom of the order: the seats
    # teams look to upgrade (elite prospects, poaches, displacements).
    ft_points = sorted(eng.standings.get(n, 0) for n in eng.get_full_time_driver_names())
    bottom = ft_points[max(0, len(ft_points) // 4 - 1)] if ft_points else 0
    for t in live:
        for seat in eng.get_full_time_seats(t):
            name = seat.get("driver")
            d = lookup.get(name)
            key = (t.get("name"), str(seat.get("number")))
            if not d or key in out or protected(name, t) or eng.announced_deal_for(name):
                continue
            # A cold streak puts a seat in play sooner; a hot one takes the heat off.
            form = eng.driver_form(name)
            cold, hot = form <= -eng.STREAK_FORM, form >= eng.STREAK_FORM
            under_car = t.get("car_rating", 75) - d.get("skill", 75) >= (8 if cold else 16 if hot else 12)
            weak = not hot and d.get("skill", 75) < 78 and eng.standings.get(name, 0) <= bottom and eng.current_race > 0
            if under_car or weak:
                out[key] = ("Seat at risk", None, None)
    # Veterans who could retire.
    for t in live:
        for seat in eng.get_full_time_seats(t):
            d = lookup.get(seat.get("driver"))
            if not d or d.get("is_player") or eng.is_driver_announced_final_season(d["name"]):
                continue
            key = (t.get("name"), str(seat.get("number")))
            if key not in out and eng.get_retirement_chance(d) >= 5:
                out[key] = ("Retirement watch", None, None)
    # A team that could sell a charter.
    try:
        seller = eng.charter_seller_rumor_team() if eng.charter_system_enabled else None
    except Exception:
        seller = None
    if seller:
        chartered = [x for x in eng.get_full_time_seats(seller) if eng.is_chartered_seat(x)]
        if chartered:
            weakest = min(chartered, key=lambda x: (lookup.get(x.get("driver")) or {}).get("skill", 0))
            key = (seller.get("name"), str(weakest.get("number")))
            if key not in out or out[key][0] == "Retirement watch":
                out[key] = ("Charter could be sold", None, None)
    return out


RUMOR_NEW_RACES = 3   # how long a change stays marked


def note_rumor_changes(rows):
    """Compare the tracker's seats with last time and mark what's changed
    lately: row["was"] (its old status) or row["is_new"]. Runs before every
    race too, so nothing's missed when the player skips ahead."""
    races = sum(1 for r in engine.race_history if r)
    log = engine.rumor_tracker_log
    baseline = log.get("year") != engine.current_year
    if baseline:
        log.clear()
        log.update(year=engine.current_year, seats={})
    log["races"] = races
    seats, listed = log["seats"], set()
    for row in rows:
        key = f"{row['team']}|{row['number']}"
        listed.add(key)
        old = seats.get(key)
        if not old or old.get("driver") != row["driver"] or not old.get("status"):
            seats[key] = old = {"driver": row["driver"], "status": row["status"], "was": None, "since": None if baseline else races}
        elif old["status"] != row["status"]:
            if old.get("since") == races and old.get("was") == row["status"]:
                old.update(status=row["status"], was=None, since=None)   # back where it was
            else:
                old.update(was=old["status"], status=row["status"], since=races)
        fresh = old.get("since") is not None and races - old["since"] < RUMOR_NEW_RACES
        row["was"] = old.get("was") if fresh else None
        row["is_new"] = bool(fresh and not old.get("was"))
    for key, old in seats.items():
        if key not in listed:
            old.update(status=None, was=None, since=None)


# The statuses recent results have a say in.
STREAK_STATUSES = ("Seat at risk", "Uncertain", "Expected to re-sign", "Likely to re-sign")


def _streak_note(name):
    """'Hot streak: ...' for a driver whose last few races have moved his stock."""
    form = engine.cup_driver_form().get(name) if name else None
    if not form or abs(form["form"]) < engine.STREAK_FORM:
        return None
    hot = form["form"] > 0
    wins = f", {form['wins']} win{'s' if form['wins'] != 1 else ''}" if form["wins"] else ""
    return {"hot": hot, "text": f"{'Hot' if hot else 'Cold'} streak: {form['avg']:.1f} average finish{wins} in the last {form['races']} races"}


def api_rumor_tracker():
    """The Rumor Tracker: Cup seats that may open (expiring deals, final
    seasons, open seats) with the drivers linked to them, announced deals,
    and for every other series who's likely moving up, who could lose a
    ride, and who's aging out. In the preseason it shows how the offseason
    turned out."""
    year = engine.current_year
    preseason = engine.current_race == 0 and not (len(engine.race_history) > 0 and engine.race_history[0])
    linked = set()
    cup_rows = []
    pressure = _offseason_pressure()
    for t in engine.teams:
        if t.get("closed") or engine.is_user_team_data(t):
            continue
        for seat in engine.get_full_time_seats(t):
            name = seat.get("driver")
            d = engine.get_driver_data(name) if name else None
            reason = None
            if not name:
                reason = "Open seat"
            elif engine.is_driver_announced_final_season(name):
                reason = "Final season"
            elif d and (d.get("contract_years") or 0) <= 1 and not engine.is_driver_owner_for_team(name, t) and not d.get("is_player"):
                reason = _resign_outlook(d, t, seat)
            resigned = engine.announced_deal_for(name, kinds=("extension",)) if name else None
            if resigned and resigned.get("driver") == name and resigned.get("team") == t.get("name"):
                reason = "Re-signed"
            extra = None if reason == "Re-signed" else pressure.get((t.get("name"), str(seat.get("number"))))
            preset_links = None
            if extra and reason in (None, "Likely to re-sign", "Expected to re-sign"):
                reason, preset_links = extra[0], extra[1]
            if not reason:
                continue
            exclude = linked | {name}
            if preset_links is not None:
                links = preset_links
            elif reason == "Leaving":
                deal = engine.announced_deal_for(name, kinds=("replacement",))
                links = [dict(_driver_line(deal["successor"], "announced as the replacement"))] if deal else []
            else:
                links = ([] if reason in ("Likely to re-sign", "Re-signed")
                         else _seat_candidates(t, exclude, limit=2 if reason == "Expected to re-sign" else 3))
            linked |= {x["driver"] for x in links}
            number = seat.get("number")
            cup_rows.append({
                "team": t.get("name"), "number": number,
                "number_colors": seat.get("number_colors") or (engine.get_number_colors_for_driver(name) if name else None),
                "driver": name, "status": reason, "links": links, "streak": _streak_note(name) if reason in STREAK_STATUSES else None,
            })
    order = {"Open seat": 0, "Final season": 1, "Leaving": 1, "Likely to move": 2, "Seat at risk": 2,
             "Charter could be sold": 2, "Uncertain": 2, "Wants a better ride": 3, "Retirement watch": 3, "Expected to re-sign": 3, "Likely to re-sign": 4, "Re-signed": 5}
    cup_rows.sort(key=lambda r: (order.get(r["status"], 9), r["team"], str(r["number"])))
    note_rumor_changes(cup_rows)
    deals = []
    for ev in getattr(engine, "announced_deals", None) or []:
        if ev.get("year") == year and ev.get("kind") in ("extension", "replacement"):
            t = engine.get_team_by_name(ev.get("team"))
            seat = next((x for x in (t or {}).get("seats", []) if str(x.get("number")) == str(ev.get("number"))), None)
            colors = (seat or {}).get("number_colors") or engine.get_number_colors_for_driver(ev.get("driver"))
            text = ev.get("text", "")
            if ev.get("status") == "fell_through":
                text += " (The deal fell through.)"
            race = ev.get("announced_race")
            deals.append(dict(ev, text=text, number_colors=colors,
                              when=f"Race {race + 1}" if isinstance(race, int) else None))
    deals.sort(key=lambda d: -(d.get("announced_race") or 0))   # latest first
    series = []
    if not preseason:
        for key in silly_series_keys():
            rows = engine.get_lower_series_standings_rows(key, year=year)
            ft = [r for r in rows if r.get("full_time", True) and r.get("starts")]
            if not ft:
                continue
            up, risk, aging = [], [], []
            for r in ft:
                src = engine.get_lower_series_source(r["driver"]) or {}
                age = src.get("age", 99)
                if key == "junior" and age >= engine.JUNIOR_SERIES_MAX_AGE:
                    aging.append(_driver_line(r["driver"], f"{_pos_text_api(r.get('full_time_position') or r['position'])} in points"))
                    continue
                if age <= 25 and (r["position"] <= 3 or r.get("wins", 0) >= 3) and key != "national":
                    up.append(_driver_line(r["driver"], f"{_pos_text_api(r.get('full_time_position') or r['position'])} in points, {r.get('wins', 0)} win{'s' if r.get('wins', 0) != 1 else ''}"))
            if engine.current_race >= 10 and len(ft) >= 8:
                for r in sorted(ft, key=lambda x: -(x.get("full_time_position") or x["position"]))[:3]:
                    risk.append(_driver_line(r["driver"], f"{_pos_text_api(r.get('full_time_position') or r['position'])} in points"))
            if up or risk or aging:
                series.append({"key": key, "name": engine.get_series_name(key), "moving_up": up[:4],
                               "at_risk": risk, "aging_out": aging[:6]})
    outcome = []
    if preseason:
        for ev in engine.current_offseason_events or []:
            if ev.get("category") in ("move", "signing", "extension", "free_agent", "retirement", "announced"):
                outcome.append({"category": ev.get("category"), "text": ev.get("text")})
    return {"year": year, "preseason": preseason, "cup": cup_rows, "deals": deals, "series": series,
            "outcome": outcome, "announced_retirements": [
                {"text": f"{m.get('driver')}'s final season is {m.get('retire_after_year')}; "
                         f"{m['successor']} takes over the #{m.get('number')} for {m.get('team')} in {m.get('replacement_year')}." if m.get("successor")
                         else f"{m.get('driver')}'s final season is {m.get('retire_after_year')}.",
                 **dict(zip(("number", "number_colors"), engine.get_display_number_and_colors(m.get("driver"))))}
                for m in engine.pending_announced_retirement_moves or [] if m.get("driver")]}


def _pos_text_api(p):
    try:
        p = int(p)
    except (TypeError, ValueError):
        return str(p)
    return f"{p}{'th' if 10 <= p % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(p % 10, 'th')}"



# ---------------------------------------------------------------------------
# Exhibition events (NMBeta 0.0.12.7): Prelude to the Dream, 6 Hours of
# NASCAR, NASCAR Rally; Commissioner switches for every exhibition.
# ---------------------------------------------------------------------------

def _special_event_place(key):
    if key == "prelude":
        return "Eldora"
    if key == "six_hours":
        return engine.six_hours_track().get("name")
    if key == "manufacturers":
        return engine.manufacturers_challenge_track().get("name")
    return f"{engine.rally_state()} Rally Course"


def _special_event_subs(key):
    """The card's line under its name: where it is and how long."""
    place = _special_event_place(key)
    if key == "prelude":
        length = float(engine._eldora_track().get("track_length") or 0.5)
        laps = engine.PRELUDE_MAIN_LAPS
        return [f"{place} - {laps} laps, {round(laps * length):g} miles"]
    if key == "six_hours":
        return [f"{place} - 6:00:00"]
    if key == "manufacturers":
        track = engine.manufacturers_challenge_track()
        length = float(track.get("track_length") or 1.5)
        laps = max(10, int(round(engine.MANUFACTURERS_RACE_MILES / length)))
        return [f"{place} - {laps} laps, {round(laps * length):g} miles"]
    return [place]


def api_special_event_card(key):
    res = engine.special_event_result(key)
    card = {"key": key, "year": engine.current_year, "name": engine.SPECIAL_EVENT_NAMES[key], "place": (res or {}).get("track") or _special_event_place(key),
            "subs": _special_event_subs(key), "done": bool(res), "winner": None,
            "kind": "Charity Event" if key == "prelude" else "Exhibition Event",
            "heats_done": key == "prelude" and engine.prelude_heats_view() is not None}
    if res and res.get("winner"):
        w = next((r for r in res.get("results") or [] if r.get("driver") == res["winner"]), {})
        card["winner"] = {"driver": res["winner"], "number": w.get("number"), "number_colors": w.get("number_colors")}
    return card


def api_special_event_field(key):
    """The entry list, by car number like a points race's (the 6 Hours: by
    class, then car number)."""
    out = _special_event_field_unsorted(key)
    entries = out.get("entries") or []
    if key == "six_hours":
        order = {}
        for r in entries:
            order.setdefault(r.get("class"), len(order))
        entries.sort(key=lambda r: (order.get(r.get("class"), 99), _car_number_sort_key(r.get("number")), r.get("driver") or ""))
    else:
        entries.sort(key=lambda r: (_car_number_sort_key(r.get("number")), r.get("driver") or ""))
    out["entries"] = entries
    return out


def _special_event_field_unsorted(key):
    """Who's in it: the field that ran, or (before it runs) who'll race."""
    res = engine.special_event_result(key)
    if res:
        rows = sorted(res.get("runs") or res.get("results") or [], key=lambda r: (r.get("run") or 0, r.get("driver")))
        if key != "rally":
            rows = sorted(res.get("results") or [], key=lambda r: r.get("driver"))
            if key == "six_hours":
                order = {c["key"]: i for i, c in enumerate(engine.SIX_HOURS_CLASSES)}
                rows.sort(key=lambda r: (order.get(r.get("class_key"), 99), r.get("driver")))
            if key == "manufacturers":
                rows.sort(key=lambda r: (r.get("manufacturer") or "", r.get("driver")))
        return {"key": key, "entries": [{k: r.get(k) for k in ("driver", "number", "number_colors", "class", "series", "charity_team", "manufacturer")}
                                        for r in rows]}
    if key == "prelude":
        return {"key": key, "entries": engine.prelude_entry_rows()}
    elif key == "rally":
        names, _s = engine.rally_field()
    elif key == "manufacturers":
        return {"key": key, "entries": [
            engine._special_row(n, {"manufacturer": make, "number_colors": engine._make_badge(make)})
            for make, team in engine.manufacturers_challenge_teams().items() for n in team]}
    else:
        names = []
        taken = set()
        for cls in engine.six_hours_classes():
            for skey, count in cls["series"]:
                picks = engine._cup_points_order()[:count] if skey == "cup" else engine._series_top(skey, count, taken)
                for n in picks:
                    if n not in taken:
                        taken.add(n)
                        names.append((n, cls["label"], engine.get_series_name(skey)))
        return {"key": key, "entries": [engine._special_row(n, {"class": c, "series": sr}) for n, c, sr in names]}
    return {"key": key, "entries": [engine._special_row(n) for n in names]}


def api_prelude_heats(run=True):
    """The Prelude's heat races: runs them (this weekend, if not yet) and
    returns them with the main event's lineup."""
    view = engine.prelude_heats_view()
    if view is None:
        if not run or "prelude" not in engine.special_events_due():
            return None, "The Prelude to the Dream isn't this weekend."
        engine._prelude_teams_and_heats()
        view = engine.prelude_heats_view()
    return view, None


def api_run_special_event(key):
    if key not in engine.SPECIAL_EVENT_KEYS:
        return None, "Unknown event."
    if not engine.special_event_result(key):
        if key not in engine.special_events_due():
            return None, "That event isn't this weekend."
        engine.run_special_event(key)
    return engine.special_event_result(key), None


def api_special_event_results(key, year):
    res = engine.special_event_result(key, int(year))
    if not res:
        return None, "No results for that year."
    return engine.unpack_race_events(res), None


def api_special_event_history(key):
    rows = []
    for y, r in sorted((engine.special_event_results or {}).get(key, {}).items(), key=lambda kv: int(kv[0])):
        w = next((x for x in r.get("results") or [] if x.get("driver") == r.get("winner")), {})
        row = {"year": int(y), "track": r.get("track"), "winner": r.get("winner"), "number": w.get("number"),
               "number_colors": w.get("number_colors"), "field_size": len(r.get("results") or [])}
        if key == "prelude":
            team = next((t for t in r.get("teams") or [] if t.get("position") == 1), {})
            row.update(team=team.get("team"), charity=team.get("charity"), team_color=team.get("color"),
                       team_drivers=team.get("drivers", []))
        elif key == "six_hours":
            row.update(laps=r.get("laps"), classes=[
                dict(c, number=(next((x for x in r.get("results") or [] if x.get("driver") == c["winner"]), {})).get("number"),
                     number_colors=(next((x for x in r.get("results") or [] if x.get("driver") == c["winner"]), {})).get("number_colors"))
                for c in r.get("classes") or []])
        elif key == "rally":
            row.update(state=r.get("state"), time=r.get("winning_time"))
        elif key == "manufacturers":
            team = next((t for t in r.get("teams") or [] if t.get("position") == 1), {})
            row.update(team=team.get("team"), team_color=team.get("color"), team_points=team.get("points"),
                       team_drivers=team.get("drivers", []), location=r.get("location"))
        rows.append(row)
    return rows


def api_exhibition_settings():
    keys = ["clash", "allstar"] + list(engine.SPECIAL_EVENT_KEYS)
    low, high = engine.allstar_week_bounds()
    allstar_done = (engine.allstar_result_cache or {}).get("year") == engine.current_year
    rows = []
    for k in keys:
        name = {"clash": "The Clash", "allstar": "All-Star Race"}.get(k) or engine.SPECIAL_EVENT_NAMES[k]
        week = None if k == "clash" else (engine.ALLSTAR_BEFORE_RACE_INDEX if k == "allstar" else engine.special_event_week(k))
        done = allstar_done if k == "allstar" else (bool(engine.special_event_result(k)) if k in engine.SPECIAL_EVENT_KEYS else False)
        locked = k != "clash" and (done or (week is not None and engine.current_race > week - 1))
        rows.append({"key": k, "name": name, "enabled": engine.exhibition_enabled(k), "week": week,
                     "week_locked": bool(locked), "has_history": bool((engine.special_event_results or {}).get(k))
                     if k in engine.SPECIAL_EVENT_KEYS else True})
    return {"events": rows, "min_week": low, "max_week": max(low, len(engine.schedule)), "allstar_max_week": high,
            "classes": [{"key": c["key"], "label": engine.six_hours_class_label(c), "rating": c["rating"]} for c in engine.SIX_HOURS_CLASSES],
            "make_colors": _make_color_rows()}


def _make_color_rows():
    """Manufacturers Challenge colors: every make the game knows (the active
    Cup makes first), with the user's color if they set one."""
    active = [m for m in engine.get_active_manufacturers() if m and m != "Unknown"]
    known = engine.manufacturer_names()
    makes = active + [m for m in known if m not in active]
    return [{"make": m, "color": engine.make_team_color(m), "default": engine.MAKE_TEAM_COLORS.get(m),
             "active": m in active, "custom": bool((engine.manufacturer_color_overrides or {}).get(m))} for m in makes]


def api_set_exhibition_settings(data):
    data = data or {}
    changed = []
    for make, color in (data.get("make_colors") or {}).items():
        if color in (None, ""):
            if engine.manufacturer_color_overrides.pop(make, None):
                changed.append(f"{make}'s Manufacturers Challenge color reset")
            continue
        color = str(color).strip()
        if not re.fullmatch(r"#?[0-9A-Fa-f]{6}", color):
            return None, f"{color} isn't a hex color (like #CD9834)."
        color = "#" + color.lstrip("#").upper()
        if color != engine.make_team_color(make):
            engine.manufacturer_color_overrides[make] = color
            changed.append(f"{make}'s Manufacturers Challenge color set to {color}")
    for k, v in (data.get("enabled") or {}).items():
        if k in engine.EXHIBITION_DEFAULTS and bool(v) != engine.exhibition_enabled(k):
            engine.exhibition_settings[k] = bool(v)
            if k == "manufacturers" and v and not (engine.exhibition_weeks or {}).get(k):
                # Michigan's week as the schedule is now (else week 30).
                engine.exhibition_weeks[k] = engine.manufacturers_default_week()
            changed.append(f"{k} {'on' if v else 'off'}")
    for k, v in (data.get("weeks") or {}).items():
        try:
            week = int(v)
        except (TypeError, ValueError):
            return None, "Weeks are race numbers."
        if k == "allstar":
            low, high = engine.allstar_week_bounds()
            if not (low <= week <= high):
                return None, f"The All-Star Race can run before races {low} to {high}."
            if week != engine.ALLSTAR_BEFORE_RACE_INDEX:
                ran = (engine.allstar_result_cache or {}).get("year") == engine.current_year
                if ran or engine.current_race > engine.ALLSTAR_BEFORE_RACE_INDEX - 1 or engine.current_race > week - 1:
                    return None, "This season's All-Star Race has already run (or its week has passed); it can move again next season."
                engine.ALLSTAR_BEFORE_RACE_INDEX = week
                changed.append(f"All-Star week {week}")
        elif k in engine.SPECIAL_EVENT_KEYS:
            if not (2 <= week <= len(engine.schedule)):
                return None, f"Pick a week from 2 to {len(engine.schedule)}."
            if week != engine.special_event_week(k):
                if engine.special_event_result(k) or engine.current_race > week - 1 or \
                        engine.current_race > engine.special_event_week(k) - 1:
                    return None, f"This season's {engine.SPECIAL_EVENT_NAMES[k]} has already run (or its week has passed); it can move again next season."
                engine.exhibition_weeks[k] = week
                changed.append(f"{engine.SPECIAL_EVENT_NAMES[k]} week {week}")
    if changed:
        try:
            engine.log_commissioner_action("exhibitions", "Exhibitions: " + ", ".join(changed))
        except Exception:
            pass
    return api_exhibition_settings(), None



def api_paint_scheme_seasons():
    seasons = engine.paint_scheme_seasons()
    return {"years": [{"year": int(y), "series": [{"key": k, "name": engine.get_series_name(k)}
                                                  for k in keys]} for y, keys in seasons.items()]}


def api_paint_schemes(year, series):
    if series != "cup" and series not in engine.ALL_LOWER_SERIES_KEYS:
        return None, "Unknown series."
    # A throwback to a look from the league's own history says whose and
    # when, like the Southern 500 entry list does.
    cache = {}

    def honoree(number, colors):
        if "index" not in cache:
            cache["index"] = _build_throwback_honoree_index(int(year))
        return cache["index"].get(_throwback_key(number, colors))
    return {"year": int(year), "series": series, "drivers": engine.paint_schemes(series, int(year), honoree)}, None



# --- Driver History: career moves, debuts, retirements, fights ------------

def _history_series_keys():
    """Every series a driver can have a career in (not Cup, tournaments or
    IROC-style invitationals), on or off."""
    keys = []
    for k in tuple(engine.ALL_LOWER_SERIES_KEYS) + tuple(engine.EXTRA_SERIES_KEYS):
        if k in keys or engine.is_tournament(k) or engine.extra_series_roster(k) == "iroc" or engine.is_olympics(k):
            continue
        keys.append(k)
    return keys


def _series_label(key):
    return engine.get_series_name(key)


def _cup_full_time(name, year, bridge=True):
    if year == engine.current_year:
        team, seat = engine.find_team_and_seat(name)
        if team and seat and engine.is_full_time_seat(seat):
            return True
        if not engine.race_history:
            return False
        races = [r for r in engine.race_history if r]
    else:
        races = [r for r in engine.race_winner_history.get(year) or [] if r]
    if not races:
        return False
    starts = sum(1 for race in races if any(r.get("driver") == name for r in race.get("results") or []))
    # Races he sat out hurt or suspended still count as his.
    for item in list(engine.injury_history or []) + list(engine.suspension_history or []):
        if item.get("driver") == name and item.get("year") == year and not item.get("career_ending"):
            missed = item.get("races_missed", item.get("races", 0))
            starts += missed if isinstance(missed, int) else 0
    if starts >= max(1, round(len(races) * 0.6)):
        return True
    # A long absence (benched, sidelined) in the middle of the same ride
    # isn't a lost ride: same team the years before and after.
    yearly = engine.driver_yearly_stats.get(name) or {}
    team = (yearly.get(year) or {}).get("team")
    if starts and team and team not in ("Free Agent", "N/A"):
        before, after = (yearly.get(year - 1) or {}).get("team"), (yearly.get(year + 1) or {}).get("team")
        if after is None and year + 1 == engine.current_year:
            after = engine.get_driver_team_name(name)
        return (bridge and before == team and after == team
                and _cup_full_time(name, year - 1, False) and _cup_full_time(name, year + 1, False))
    return False


def _main_series(name, year, keys):
    """The series a driver raced full-time in `year` (Cup first, then the
    highest series on the ladder), or None."""
    if _cup_full_time(name, year):
        return "cup"
    best = None
    for k in keys:
        row = (engine.lower_series_standings_dict(k).get(year) or {}).get(name)
        full = None
        if isinstance(row, dict) and row.get("starts"):
            full = bool(row.get("full_time", True))
        elif year == engine.current_year and not (engine.lower_series_standings_dict(k).get(year) or {}):
            full = name in _series_full_timers(k, year)   # before its season starts
        if full:
            rank = (_ladder_rank(k), -((row or {}).get("starts") or 0))
            if best is None or rank < best[0]:
                best = (rank, k)
    return best[1] if best else None


def _move_text(name, old, new):
    if new == "cup" or (old in SERIES_LADDER_RANK and new in SERIES_LADDER_RANK):
        verb = "Moved up to" if _ladder_rank(new) < _ladder_rank(old) else "Moved down to"
    elif new in SERIES_LADDER_RANK:
        verb = "Moved up to"
    else:
        verb = "Moved to"
    return f"{verb} the {_series_label(new)} full-time"


def _names_event(ev, name):
    driver = ev.get("driver")
    if driver:
        return driver == name
    text = ev.get("text") or ""
    return bool(re.match(re.escape(name) + r"(?![\w.'-]| Jr\.| Sr\.| I)", text))


_RETIRE_REASON_TEXT = {
    "Stepped away from racing": "Stepped away from racing.",
    "Unsigned retirement": "Retired after going unsigned.",
    "Retired": "Retired.",
    "Career-ending injury": "Retired after a career-ending injury.",
}


def driver_history_events(name):
    """Driver History: the engine's feed (team changes, suspensions,
    injuries, flips, photo finishes, DQs, Hall of Fame) plus series debuts,
    contract extensions, series moves, lost rides, retirements and comebacks,
    farewell seasons, team ownership and post-race fights."""
    events = list(engine.get_driver_history_events(name))
    his = engine.get_pronoun(name, "possessive")
    real = name in getattr(engine, "REAL_LIFE_DRIVER_NAMES", set())
    start = getattr(engine, "league_start_year", 2027)
    keys = _history_series_keys()

    def add(year, kind, text, race_number=None, order=None):
        if year is None:
            return
        events.append({"year": year, "race_number": race_number, "type": kind, "text": text,
                       "order": order if order is not None else (race_number or 0)})

    # Series debuts.
    for item in engine.get_completed_race_stream():
        row = next((r for r in (item["race"].get("results") or []) if r.get("driver") == name), None)
        if row:
            if not (real and item["year"] == start):
                race = item["race"].get("race_name") or item["race"].get("track") or "a race"
                add(item["year"], "debut", f"Made {his} Cup Series debut in the {race} (finished {engine.ordinal(row.get('position') or 0)}).",
                    item["race_number"])
            break
    # A real-life driver's career began before the league: no "debut" in a
    # series at or below the highest one he raced in its first season
    # (Corey Heim, a Cup driver in 2027, had long since raced Trucks).
    start_rank = None
    if real:
        if any(r.get("driver") == name for race in engine.race_winner_history.get(start) or [] if race
               for r in race.get("results") or []):
            start_rank = 0
        for k in keys:
            if k in SERIES_LADDER_RANK and ((engine.lower_series_standings_dict(k).get(start) or {}).get(name) or {}).get("starts"):
                start_rank = min(start_rank if start_rank is not None else 9, SERIES_LADDER_RANK[k])
    for k in keys:
        if start_rank is not None and k in SERIES_LADDER_RANK and SERIES_LADDER_RANK[k] >= start_rank:
            continue
        st = engine.lower_series_standings_dict(k) or {}
        years = sorted(y for y, rows in st.items() if isinstance(y, int) and isinstance((rows or {}).get(name), dict)
                       and (rows or {}).get(name).get("starts"))
        if not years or (real and years[0] == start):
            continue
        y = years[0]
        log = st[y][name].get("finish_log") or (engine.archived_finish_logs(k, y) or {}).get(name) or []
        where, number = "", None
        if log:
            idx, fin = log[0][0], log[0][1]
            races = ((engine.lower_series_race_archive.get(y) or {}).get(k) or [])
            if not races and y == engine.current_year:
                try:
                    races = engine.lower_series_results_history_list(k) or []
                except Exception:
                    races = []
            race = races[idx] if 0 <= idx < len(races) and races[idx] else {}
            track = race.get("race_name") or race.get("track")
            pos = fin.get("p") if isinstance(fin, dict) else fin
            if track:
                where = f" at {track}" + (f" (finished {engine.ordinal(pos)})" if isinstance(pos, int) else "")
            number = idx + 1
        add(y, "debut", f"Made {his} {_series_label(k)} debut{where}.", None, order=number or 0)

    # Offseason moves from the silly season log (year = the offseason after
    # that season; shown at the start of the season it was for).
    freed = {}
    retired_years = set()
    for year, evs in sorted((engine.silly_season_history or {}).items()):
        for ev in evs or []:
            if not isinstance(ev, dict) or not _names_event(ev, name):
                continue
            cat, text = ev.get("category"), ev.get("text") or ""
            if cat == "extension":
                m = re.search(r"for (\d+) years?", text)
                length = f" for {m.group(1)} more year{'s' if m.group(1) != '1' else ''}" if m else ""
                car = f" in the #{ev['number']} car" if ev.get("number") else ""
                add(year + 1, "contract", f"Re-signed with {ev.get('team') or 'the team'}{car}{length}.", order=-2)
            elif cat == "free_agent" and "becomes a free agent" in text:
                rest = text.split("becomes a free agent", 1)[1].strip().rstrip(".")
                freed[year] = f"Became a free agent{(' ' + rest) if rest else ''}."
            elif cat == "retirement" and "announces" in text and "final season" in text:
                m = re.search(r"announces (\d{4})", text)
                if m:
                    add(year + 1, "farewell", f"Announced {m.group(1)} would be {his} final season.", order=-3)
            elif cat in ("retirement", "prospect_retirement") and "has retired" in text:
                retired_years.add(year)
                add(year, "retirement", "Retired after going unsigned." if "unsigned" in text
                    else f"Retired after {his} announced final season." if "final season" in text else "Retired.", order=1000)

    # Retirement record (also catches mid-season and lower-series exits).
    record = next((r for r in engine.retired_drivers_history if r.get("name") == name), None)
    if record and isinstance(record.get("retired_year"), int) and record["retired_year"] not in retired_years:
        retired_years.add(record["retired_year"])
        reason = record.get("reason") or "Retired"
        text = _RETIRE_REASON_TEXT.get(reason) or (
            f"Retired after {his} announced final season." if "announced" in reason else "Retired.")
        add(record["retired_year"], "retirement", text, order=1000)
    for note in (engine.driver_timeline_notes or {}).get(name) or []:
        if note.get("type") == "retirement":
            if note.get("year") in retired_years:
                continue
            retired_years.add(note.get("year"))
        add(note.get("year"), note.get("type") or "note", note.get("text") or "", order=note.get("order", -4))

    # Year by year: series moves, lost rides, part-time farewell seasons.
    years = set()
    for y in (engine.driver_yearly_stats.get(name) or {}):
        years.add(y)
    for k in keys:
        for y, rows in (engine.lower_series_standings_dict(k) or {}).items():
            if isinstance(y, int) and name in (rows or {}):
                years.add(y)
    if engine.get_driver_data(name) or engine.get_lower_series_source(name):
        years.add(engine.current_year)
    years = sorted(y for y in years if isinstance(y, int) and y <= engine.current_year)
    # (The Senior Series is for retired drivers: not a career move.)
    career_keys = [k for k in keys if engine.extra_series_roster(k) != "senior"]
    main = {y: _main_series(name, y, career_keys) for y in years}
    source = engine.get_driver_data(name) or engine.get_lower_series_source(name) or record or {}
    age_now = source.get("age")
    for y in years:
        if y + 1 not in main:
            continue
        old, new = main[y], main[y + 1]
        if old and new and old != new:
            text = _move_text(name, old, new)
            if old == "cup" and y in freed:
                text = f"After losing {his} Cup ride, {text[0].lower()}{text[1:]}"
                freed.pop(y)
            add(y + 1, "series_move", text + ".", order=-1)
        elif old and not new and y not in retired_years:
            aged = (old == "junior" and isinstance(age_now, int)
                    and age_now - (engine.current_year - (y + 1)) > engine.JUNIOR_SERIES_MAX_AGE)
            if y in freed:
                add(y + 1, "free_agent", freed.pop(y), order=-1)
            elif aged:
                add(y + 1, "series_move", f"Aged out of the {_series_label(old)}.", order=-1)
            else:
                add(y + 1, "lost_ride", f"Lost {his} full-time {_series_label(old)} ride.", order=-1)
        elif new and not old and any(main.get(p) == new for p in years if p < y):
            add(y + 1, "series_move", f"Returned to a full-time ride in the {_series_label(new)}.", order=-1)
    for y, text in freed.items():
        add(y + 1, "free_agent", text, order=-1)
    for y in retired_years:
        if main.get(y) is None and main.get(y - 1):
            prev = main[y - 1]
            ran = (y in (engine.driver_yearly_stats.get(name) or {}) and prev == "cup") or any(
                ((engine.lower_series_standings_dict(k).get(y) or {}).get(name) or {}).get("starts") for k in keys)
            if ran:
                add(y, "farewell", f"Ran a part-time final season.", order=999)

    # Team ownership.
    own = (engine.driver_team_ownership_history or {}).get(name)
    if isinstance(own, dict) and own.get("team"):
        add(own.get("year"), "ownership", f"Founded {own['team']}." if own.get("how") == "founded"
            else f"Bought a stake in {own['team']} and became a driver-owner.", order=-2)

    # Post-race fights.
    for item in engine.get_completed_race_stream():
        race = item.get("race") or {}
        fights = race.get("fight_events") if race.get("race_events_z") else \
            [ev for ev in race.get("race_events") or [] if ev.get("tag") == "Fight"]
        for ev in fights or []:
            names = ev.get("drivers") or ([ev["driver"]] if ev.get("driver") else [])
            if name in names:
                others = [n for n in names if n != name]
                race_name = race.get("race_name") or race.get("track") or "the race"
                add(item["year"], "fight", (f"Got into a fight with {' and '.join(others)}" if others else "Got into a fight")
                    + f" after the {race_name}.", item["race_number"], order=(item["race_number"] or 0) + 0.5)
    for year, key, idx, race in _lower_series_saved_races():
        for fight in race.get("fights") or []:
            names = fight.get("drivers") or []
            if name in names:
                others = [n for n in names if n != name]
                where = f"the {_series_label(key)} race at {race.get('track') or race.get('race_name') or 'the track'}"
                add(year, "fight", (f"Got into a fight with {' and '.join(others)}" if others else "Got into a fight")
                    + f" after {where}.", None, order=idx + 1.5)

    events.sort(key=lambda e: (e.get("year") or 0, e.get("order", e.get("race_number") or 0)))
    for e in events:
        e.pop("order", None)
        if e.get("type") == "retirement":
            age = _age_in_year(name, e.get("year"))
            if age:
                e["text"] = re.sub(r"^(Retired|Stepped away from racing)\b", rf"\1 at age {age}", e.get("text") or "", count=1)
    return events


def _age_from_record(record, year):
    if isinstance(record.get("birth_year"), int):
        return year - record["birth_year"]
    return record["age"] - (engine.current_year - year) if isinstance(record.get("age"), int) else None


def _age_in_year(name, year):
    """How old a driver was that season."""
    if not isinstance(year, int):
        return None
    record = engine.retired_record_of(name)
    if record:
        if record.get("retired_year") == year:
            if isinstance(record.get("season_age"), int):
                born = record.get("birth_year")
                return year - born if isinstance(born, int) else record["season_age"]
            if isinstance(record.get("age"), int):
                # Saved before 0.0.18.4: an offseason retirement was saved a
                # birthday later than the season itself.
                offseason = year >= getattr(engine, "league_start_year", 2027) and record.get("reason") != "Career-ending injury"
                return record["age"] - (1 if offseason else 0)
        if isinstance(record.get("birth_year"), int):
            # Saved before 0.0.18.4: born a year too early (see above).
            late = (record.get("season_age") is None and isinstance(record.get("retired_year"), int)
                    and record["retired_year"] >= getattr(engine, "league_start_year", 2027)
                    and record.get("reason") != "Career-ending injury")
            return year - record["birth_year"] - (1 if late else 0)
        return None
    record, _prospect = engine.get_driver_or_prospect_record(name)
    if record and isinstance(record.get("age"), int):
        return record["age"] - (engine.current_year - year)
    return None



# --- Editor > Manufacturers (NMBeta 0.0.14.5) --------------------------------

def api_editor_manufacturers():
    active = set(m for m in engine.get_active_manufacturers() if m)
    left = set(engine.manufacturers_left_nascar or [])
    rows = []
    for make in engine.manufacturer_names():
        rec = engine.manufacturer_record(make)
        team_list = [t["name"] for t in engine.teams if t.get("manufacturer") == make and not t.get("closed")]
        rows.append({
            "name": make, "color": engine.make_team_color(make),
            "default_color": engine.MAKE_TEAM_COLORS.get(rec.get("renamed_from") or make),
            "hq": rec.get("hq") or "", "factory_team": rec.get("team") or f"{make} Factory Team",
            "number": str(rec.get("number") or ""), "can_join": bool(rec.get("can_join", True)),
            "original": make in engine.ORIGINAL_MANUFACTURERS or rec.get("renamed_from") in engine.ORIGINAL_MANUFACTURERS,
            "active": make in active, "left": make in left, "teams": team_list,
            "custom": bool(rec.get("custom")) or make not in engine._MANUFACTURER_BASE,
            "renamed_from": rec.get("renamed_from"),
        })
    rows.sort(key=lambda r: (not r["active"], r["name"].lower()))
    return {"manufacturers": rows}


def _clean_make_fields(make, data):
    """Validates the editable fields; returns (changes, error)."""
    out = {}
    if "hq" in data:
        hq = ", ".join(p.strip() for p in str(data.get("hq") or "").split(",") if p.strip())[:60]
        if not hq:
            return None, "Give the manufacturer a headquarters."
        out["hq"] = hq
    if "factory_team" in data:
        team = " ".join(str(data.get("factory_team") or "").split())[:40]
        if not team:
            return None, "Give the factory team a name."
        out["team"] = team
    if "number" in data:
        number = str(data.get("number") or "").strip()
        if not re.fullmatch(r"\d{1,3}", number):
            return None, "The factory team's number is 1-3 digits."
        out["number"] = int(number) if not number.startswith("0") or number == "0" else number
    if "can_join" in data:
        out["can_join"] = bool(data.get("can_join"))
    if "color" in data and data.get("color"):
        color = str(data["color"]).strip()
        if not re.fullmatch(r"#?[0-9A-Fa-f]{6}", color):
            return None, f"{color} isn't a hex color (like #CD9834)."
        out["color"] = "#" + color.lstrip("#").upper()
    return out, None


def _apply_make_fields(make, fields):
    color = fields.pop("color", None)
    if color:
        if color.upper() == str(engine.MAKE_TEAM_COLORS.get(make) or "").upper():
            engine.manufacturer_color_overrides.pop(make, None)
        else:
            engine.manufacturer_color_overrides[make] = color
    if fields:
        engine.manufacturer_records.setdefault(make, {}).update(fields)


def api_editor_update_manufacturer(make, data):
    data = dict(data or {})
    if make not in engine.manufacturer_names():
        return None, f"No manufacturer called {make}."
    fields, error = _clean_make_fields(make, data)
    if error:
        return None, error
    new_name = data.get("name")
    if new_name is not None and " ".join(str(new_name).split()) != make:
        error = engine.rename_manufacturer(make, new_name)
        if error:
            return None, error
        make = " ".join(str(new_name).split())[:30]
    _apply_make_fields(make, fields)
    return api_editor_manufacturers(), None


def api_editor_create_manufacturer(data):
    data = dict(data or {})
    name = " ".join(str(data.get("name") or "").split())[:30]
    if not name:
        return None, "Give the manufacturer a name."
    if name.lower() in {m.lower() for m in engine.manufacturer_names()} or name.lower() == "unknown":
        return None, f"There's already a manufacturer called {name}."
    data.setdefault("factory_team", f"{name} Racing")
    data.setdefault("number", str(random.randint(60, 99)))
    data.setdefault("hq", "Michigan, USA")
    data.setdefault("color", "#888888")
    fields, error = _clean_make_fields(name, data)
    if error:
        return None, error
    engine.manufacturer_records[name] = {"custom": True, "can_join": True}
    _apply_make_fields(name, fields)
    return api_editor_manufacturers(), None


def api_editor_delete_manufacturer(make):
    if make not in engine.manufacturer_names():
        return None, f"No manufacturer called {make}."
    if any(t.get("manufacturer") == make and not t.get("closed") for t in engine.teams):
        return None, f"Teams still run {make}s; switch them to another make first."
    if make in engine._MANUFACTURER_BASE:
        engine.manufacturer_records[make] = {"hidden": True}
    else:
        engine.manufacturer_records.pop(make, None)
    engine.manufacturer_color_overrides.pop(make, None)
    return api_editor_manufacturers(), None


# --- College Series: college pages and the Commissioner editor (0.0.15.2) ----

def api_college(name):
    c = engine.college_by_name(name)
    if not c:
        return None, f"No college called {name}."
    year = engine.current_year
    rows = engine.get_lower_series_standings_rows("college") if engine.is_series_enabled("college") else []
    pos = {r["driver"]: i + 1 for i, r in enumerate(rows)}
    row_of = {r["driver"]: r for r in rows}
    numbers = (engine.own_car_numbers_dict("college").get(year) or {})
    drivers = []
    for p in engine.college_drivers(name):
        r = row_of.get(p["name"]) or {}
        drivers.append({"name": p["name"], "age": p.get("age"), "home": p.get("home"),
                        "number": (numbers.get(p["name"]) or {}).get("number"),
                        "number_colors": engine.college_colors(c),
                        "season": int(p.get("college_seasons") or 0) + 1, "skill": p.get("skill"),
                        "points": r.get("points", 0), "wins": r.get("wins", 0), "position": pos.get(p["name"])})
    # History: titles, conference titles, wins and the drivers who raced here.
    history = engine.college_history()
    titles, conf_titles, alumni = [], [], {}
    for y, college_of in sorted(engine.college_rosters().items()):
        for d, col in college_of.items():
            if col == name:
                alumni.setdefault(d, []).append(int(y))
    # Somebody whose record says he went here, but no season does.
    for p in list(engine.prospects) + list(engine.drivers) + list(engine.retired_drivers_history):
        if p.get("former_college") == name:
            alumni.setdefault(p["name"], [])
    for y, rec in sorted(history.items()):
        college_of = rec.get("college_of") or {}
        if rec.get("champion") and college_of.get(rec["champion"]) == name:
            titles.append({"year": int(y), "driver": rec["champion"]})
        for conf, d in (rec.get("conference_champions") or {}).items():
            if college_of.get(d) == name:
                conf_titles.append({"year": int(y), "driver": d, "conference": conf})
    for p in engine.college_drivers(name):
        if year not in alumni.setdefault(p["name"], []):
            alumni[p["name"]].append(year)
    wins = sum(int(n) for rec in history.values() for d, n in (rec.get("wins_of") or {}).items()
               if (rec.get("college_of") or {}).get(d) == name)
    if str(year) not in history:
        wins += sum(dr["wins"] or 0 for dr in drivers)
    all_numbers = engine.own_car_numbers_dict("college")

    def badge(d):
        """The number he ran for this college (his last one here)."""
        for y in sorted(alumni[d], reverse=True):
            number = ((all_numbers.get(y) or {}).get(d) or {}).get("number")
            if number not in (None, ""):
                return {"number": number, "number_colors": engine.college_colors(c)}
        return {"number": None, "number_colors": None}

    where_now = {}
    for d in alumni:
        src = engine.get_lower_series_source(d) or engine.get_driver_data(d) or {}
        if src.get("series_only") == "college":
            where_now[d] = "Here" if src.get("college") == name else src.get("college")
        elif src:
            key = engine.driver_series_key(d)
            where_now[d] = engine.get_series_name(key) if key else src.get("team")
        else:
            where_now[d] = "Retired"
    return {
        "name": c["name"], "conference": c.get("conference"), "location": c.get("location"),
        "home_track": c.get("home_track"), "colors": engine.college_colors(c),
        "drivers": drivers, "national_titles": titles, "conference_titles": conf_titles, "wins": wins,
        "alumni": [{"driver": d, **badge(d), "years": (f"{min(ys)}" + (f"-{max(ys)}" if max(ys) != min(ys) else "")) if ys else "-",
                    "now": where_now.get(d)} for d, ys in sorted(alumni.items(), key=lambda kv: (-max(kv[1], default=0), kv[0]))],
    }, None


def api_college_settings():
    d = engine.college_def()
    tracks = sorted(engine.all_track_names_everywhere() | set(d.get("tracks") or {}))
    return {
        "colleges": [dict(c) for c in engine.college_list()],
        "conferences": engine.college_conferences(),
        "conference_races": int(d.get("conference_races") or engine.COLLEGE_CONFERENCE_RACES),
        "playoff_races": int(d.get("playoff_races") or 0),
        "playoff_spots": int(d.get("playoff_spots") or engine.COLLEGE_PLAYOFF_SPOTS),
        "at_large": engine.college_at_large_spots(),
        "road_course_miles": int(d.get("road_course_miles") or engine.COLLEGE_ROAD_COURSE_MILES),
        "eligibility": int(d.get("eligibility") or engine.COLLEGE_ELIGIBILITY),
        "tracks": tracks,
        "track_info": {name: {"type": t.get("type"), "track_length": t.get("track_length"),
                              "editable": not t.get("shared") or not engine._college_shared_track(name)}
                       for name, t in (d.get("tracks") or {}).items()},
        "season_started": engine.extra_series_has_raced("college"),
        "schedule": [{"index": i, "week": s["week"] + 1, "conference": s.get("conference"), "host": s.get("host"),
                      "track": s.get("track"), "race_name": s.get("race_name"),
                      "done": bool(i < len(engine.lower_series_results_history_list("college"))
                                   and engine.lower_series_results_history_list("college")[i])}
                     for i, s in enumerate(engine.extra_series_plan("college") if engine.is_series_enabled("college") else [])],
    }


def _hex(value, label):
    v = str(value or "").strip()
    if not re.fullmatch(r"#?[0-9A-Fa-f]{6}", v):
        raise ValueError(f"{label}: {v or '(blank)'} isn't a hex color (like #F56600).")
    return "#" + v.lstrip("#").upper()


def api_set_college_settings(data):
    """Commissioner > College Series: colleges (add, edit, remove),
    conferences, the season's format, and this season's schedule."""
    data = data or {}
    d = engine.college_def()
    if not d:
        return None, "The College Series isn't set up."
    try:
        if "conferences" in data:
            confs = []
            for c in data["conferences"] or []:
                c = " ".join(str(c or "").split())[:20]
                if c and c not in confs and c != "Playoffs":
                    confs.append(c)
            if not confs:
                raise ValueError("Keep at least one conference.")
            renames = data.get("conference_renames") or {}
            for col in d.get("colleges") or []:
                if col.get("conference") in renames:
                    col["conference"] = renames[col["conference"]]
                if col.get("conference") not in confs:
                    col["conference"] = confs[0]
            d["conferences"] = confs
        if "colleges" in data:
            out, seen, moved = [], set(), []
            for c in data["colleges"] or []:
                name = " ".join(str(c.get("name") or "").split())[:30]
                if not name:
                    raise ValueError("Every college needs a name.")
                if name.lower() in seen:
                    raise ValueError(f"{name} is listed twice.")
                seen.add(name.lower())
                loc = ", ".join(p.strip() for p in str(c.get("location") or "").split(",") if p.strip())
                if loc and "," not in loc:
                    loc += ", USA"
                track = " ".join(str(c.get("home_track") or "").split())[:40]
                if not track:
                    raise ValueError(f"{name} needs a home track.")
                conf = c.get("conference") if c.get("conference") in (d.get("conferences") or []) else engine.college_conferences()[0]
                out.append({"name": name, "conference": conf, "location": loc or "USA", "home_track": track,
                            "bg": _hex(c.get("bg"), f"{name}'s background"), "fg": _hex(c.get("fg"), f"{name}'s number color")})
                old = c.get("old_name")
                if old and old != name:
                    moved.append((old, name))
            d["colleges"] = out
            # (through a stand-in, in case two of them swapped names)
            for i, (old, _name) in enumerate(moved):
                engine.rename_college(old, f"\0{i}")
            for i, (_old, name) in enumerate(moved):
                engine.rename_college(f"\0{i}", name)
            given = {str(c.get("home_track") or "").strip(): c for c in data["colleges"] or []}
            for c in out:
                tracks = d.setdefault("tracks", {})
                if c["home_track"] not in tracks:
                    tracks[c["home_track"]] = engine.college_track_entry(c["home_track"])
                entry = tracks[c["home_track"]]
                g = given.get(c["home_track"]) or {}
                if not entry.get("shared") or not engine._college_shared_track(c["home_track"]):
                    # A college-only track: its type and length are the user's.
                    if g.get("track_type") in ("short_track", "dirt_track", "road_course", "intermediate", "superspeedway"):
                        entry["type"] = g["track_type"]
                    if g.get("track_length") not in (None, ""):
                        length = round(float(g["track_length"]), 3)
                        if not 0.1 <= length <= 5:
                            raise ValueError(f"{c['home_track']}: a track is 0.1 to 5 miles long.")
                        entry["track_length"] = length
                    entry.pop("shared", None)
        for field, lo, hi in (("conference_races", 1, 30), ("playoff_races", 0, 15), ("playoff_spots", 1, 40), ("at_large", 0, 20), ("eligibility", 1, 8), ("road_course_miles", 25, 600)):
            if field in data:
                d[field] = max(lo, min(hi, int(data[field])))
        if engine.is_series_enabled("college"):
            numbers = engine.own_car_numbers_dict("college").get(engine.current_year) or {}
            engine.college_set_number_colors()
            if not engine.extra_series_has_raced("college") and any(k in data for k in
                    ("colleges", "conferences", "conference_races", "playoff_races", "road_course_miles")):
                # Before the season's first race: lay this season out again.
                engine._extra_state("college")["plans"].pop(engine.current_year, None)
                engine._extra_state("college")["full_time"].pop(engine.current_year, None)
                engine.ensure_extra_series_ready("college")
            for change in data.get("schedule") or []:
                _edit_college_race(change)
    except (ValueError, TypeError) as e:
        return None, str(e)
    engine.log_commissioner_action("series_settings", "Edited the College Series")
    return api_college_settings(), None


def _edit_college_race(change):
    """One of this season's races not yet run: a new host (its home track
    and name) and/or week."""
    plan = engine.extra_series_plan("college")
    i = int(change.get("index", -1))
    history = engine.lower_series_results_history_list("college")
    if not (0 <= i < len(plan)) or (i < len(history) and history[i]):
        raise ValueError("That race has already run.")
    slot = plan[i]
    if change.get("host"):
        c = engine.college_by_name(change["host"])
        if not c:
            raise ValueError(f"No college called {change['host']}.")
        fresh = engine._college_slot(c["home_track"], slot["week"], slot.get("conference"), c["name"],
                                     slot.get("race_in_weekend", 1), slot.get("weekend_races", 1))
        slot.update(fresh)
    if change.get("week"):
        week = int(change["week"]) - 1
        if not (engine.current_race <= week < len(engine.schedule)):
            raise ValueError("Pick a week still to come this season.")
        slot["week"] = week
        plan.sort(key=lambda s: s["week"])


# --- Misc. Stats > Other Format Champions (0.0.16.2) -------------------------

def _season_champion_under(races, fmt, field_size=16, chase_races=10):
    """Who a finished Cup season's champion would have been under another
    championship format, replayed from its saved results: "full_season"
    (most points, no reset), "chase" (the top field_size after the regular
    season reset to seed points, then most points), or "playoffs" (the same
    field cut 75% / 50% / 25% at the round ends, then the best finisher of
    the final four in the finale)."""
    races = [r for r in races if r]
    if not races:
        return None
    reg = len(races) - chase_races if fmt != "full_season" else len(races)
    if fmt != "full_season" and (reg < 1 or field_size < 2):
        return None
    points, wins, top5, top10, fin, starts = {}, {}, {}, {}, {}, {}

    def ranked(names):
        return sorted(names, key=lambda d: (
            -points.get(d, 0), -wins.get(d, 0),
            (fin[d] / starts[d]) if starts.get(d) else 999.0,
            -top5.get(d, 0), -top10.get(d, 0), d))

    field, alive, playoff_round = [], [], 1
    for idx, race in enumerate(races):
        for r in race.get("results", []):
            d = r.get("driver")
            pos = r.get("position")
            race_points = r.get("race_points", 0) or 0
            points[d] = points.get(d, 0) + race_points
            if idx == 0 and "owner_points" in r and race_points > 0:
                points[d] += max(0, (r.get("owner_points") or 0) - race_points)   # Duel points
            if isinstance(pos, int):
                starts[d] = starts.get(d, 0) + 1
                fin[d] = fin.get(d, 0) + pos
                wins[d] = wins.get(d, 0) + (pos == 1)
                top5[d] = top5.get(d, 0) + (pos <= 5)
                top10[d] = top10.get(d, 0) + (pos <= 10)
        for dq in race.get("disqualifications") or []:
            if dq.get("points_penalty"):
                points[dq.get("driver")] = points.get(dq.get("driver"), 0) - dq["points_penalty"]
        if fmt == "full_season":
            continue
        if idx == reg - 1:
            field = ranked([d for d in points if starts.get(d)])[:field_size]
            alive = list(field)
            for seed_points, d in zip(engine.build_seed_points_table(len(field)), field):
                points[d] = seed_points
            continue
        if fmt == "playoffs" and idx >= reg and playoff_round < 4:
            r1, r2, r3, _ = _owner_playoff_boundaries(chase_races)
            if idx - reg == {1: r1, 2: r2, 3: r3}[playoff_round]:
                target = max(4, round(len(field) * {1: 0.75, 2: 0.5, 3: 0.25}[playoff_round]))
                alive = ranked(alive)[:target]
                playoff_round += 1
                if playoff_round < 4:
                    for seed_points, d in zip(engine.build_seed_points_table(len(alive)), alive):
                        points[d] = seed_points
    if fmt == "full_season":
        return ranked([d for d in points if starts.get(d)])[0]
    if fmt == "playoffs":
        finish = [r.get("driver") for r in races[-1].get("results", []) if r.get("driver") in alive]
        return finish[0] if finish else (ranked(alive)[0] if alive else None)
    return ranked(field)[0] if field else None


def api_misc_other_format_champions():
    """Misc. Stats > Other Format Champions: each finished Cup season's
    champion, and who it would have been under the two championship
    formats the league isn't using (of Full Season, Chase and Playoffs)."""
    fmt_now, _q, _r = engine.series_postseason("cup")
    label = {"full_season": "Full Season", "chase": "Chase", "playoffs": "Playoffs"}
    others = [f for f in ("full_season", "chase", "playoffs") if f != fmt_now]
    sizes = {
        "chase": (int(engine.get_series_setting("cup", "chase_qualifiers") or 16),
                  int(engine.get_series_setting("cup", "chase_races") or 10)),
        "playoffs": (int(engine.get_series_setting("cup", "playoff_qualifiers") or 16),
                     int(engine.get_series_setting("cup", "playoff_races") or 10)),
    }
    rows = []
    tallies = {f: {} for f in others}
    for year in sorted(engine.race_winner_history):
        races = engine.race_winner_history.get(year) or []
        if not any(races):
            continue
        standings = engine.standings_history.get(year) or []
        champ = next((e for e in standings if e.get("position") == 1), None)
        if not champ:
            continue
        by_driver = {e.get("driver"): e for e in standings}
        row = {"year": year, "champion": _other_format_cell(champ.get("driver"), by_driver, races)}
        for f in others:
            q, n = sizes.get(f, (16, 10))
            name = _season_champion_under(races, f, q, n)
            row[f] = _other_format_cell(name, by_driver, races)
            if name:
                t = tallies[f].setdefault(name, {"driver": name, "titles": 0, "actual": 0})
                t["titles"] += 1
        rows.append(row)
    actual = {}
    for row in rows:
        n = (row["champion"] or {}).get("driver")
        if n:
            actual[n] = actual.get(n, 0) + 1
    leaders = {}
    for f in others:
        for t in tallies[f].values():
            t["actual"] = actual.get(t["driver"], 0)
        leaders[f] = sorted(tallies[f].values(), key=lambda t: (-t["titles"], -t["actual"], t["driver"]))[:10]
    return {
        "current_format": fmt_now, "current_label": label[fmt_now],
        "formats": [{"key": f, "label": label[f],
                     "note": (f"Top {sizes[f][0]}, last {sizes[f][1]} races" if f in sizes else "Most points, no reset")}
                    for f in others],
        "rows": list(reversed(rows)),
        "leaders": leaders,
    }


def _other_format_cell(name, by_driver, races):
    if not name:
        return None
    row = by_driver.get(name) or {}
    number = row.get("number")
    colors = row.get("number_colors")
    if number in (None, ""):
        for race in reversed([r for r in races if r]):
            hit = next((x for x in race.get("results", []) if x.get("driver") == name), None)
            if hit:
                number, colors = hit.get("number"), _race_row_colors(hit)
                break
    return {"driver": name, "number": number,
            "number_colors": colors or engine.get_historical_number_colors(number)}


# --- Misc. Stats > Car Generations (0.0.16.5) --------------------------------

def _real_champion_row(year):
    rec = (engine.REAL_LIFE_CHAMPIONS.get(year) or {}).get("cup")
    if not rec:
        return None
    number, driver, wins = rec
    icon = engine.REAL_LIFE_CHAMPION_ICONS.get((year, driver))
    colors = ({"bg": icon[1], "border": icon[2], "text": icon[3]} if icon
              else dict(engine.REAL_LIFE_CHAMPION_NUMBER_COLORS))
    return {"year": year, "driver": driver, "number": number, "number_colors": colors, "wins": wins}


def api_car_generations():
    out = []
    for g in engine.car_generations_overview():
        champions, wins, makes, races, first = [], {}, {}, 0, None
        for year in range(g["start"], g["end"] + 1):
            standings = engine.standings_history.get(year)
            if standings:
                c = next((e for e in standings if e.get("position") == 1), None)
                if c:
                    champions.append({"year": year, "driver": c.get("driver"), "number": c.get("number"),
                                      "number_colors": c.get("number_colors") or engine.get_historical_number_colors(c.get("number")),
                                      "wins": c.get("wins", 0)})
            elif year < (engine.league_start_year or 2027):
                row = _real_champion_row(year)
                if row:
                    champions.append(row)
            season = engine.race_winner_history.get(year)
            if season is None and year == engine.current_year:
                season = engine.race_history
            for idx, race in enumerate(season or []):
                if not race or not race.get("winner"):
                    continue
                races += 1
                if first is None:
                    first = {"year": year, "race": race.get("race_name") or race.get("track"), "driver": race.get("winner")}
                w = race.get("winner")
                top = next((r for r in race.get("results", []) if r.get("driver") == w), {})
                entry = wins.setdefault(w, {"driver": w, "wins": 0, "number": None, "number_colors": None})
                entry["wins"] += 1
                entry["number"] = race.get("winner_number") or top.get("number")
                entry["number_colors"] = race.get("winner_number_colors") or _race_row_colors(top)
                make = _manufacturer_for_team_year(top.get("team"), year) if top.get("team") else None
                if make:
                    makes[make] = makes.get(make, 0) + 1
        out.append({**g, "races": races, "first_race": first,
                    "champions": sorted(champions, key=lambda c: -c["year"]),
                    "most_wins": sorted(wins.values(), key=lambda w: (-w["wins"], w["driver"])),
                    "wins_by_make": [{"make": m, "wins": n, "color": engine.make_team_color(m)}
                                     for m, n in sorted(makes.items(), key=lambda kv: -kv[1])]})
    return out


def api_rename_car_generation(gen, name):
    gen = int(gen)
    if gen < 1 or gen > int(engine.current_car_generation):
        return None, "No such car generation."
    name = " ".join(str(name or "").split())[:30]
    if not name or name == engine.car_generation_default_name(gen):
        engine.car_generation_names.pop(str(gen), None)
    else:
        engine.car_generation_names[str(gen)] = name
    return api_car_generations(), None



def _mpd_badge(year, name):
    """(number, colors) a Most Popular Driver ran that season."""
    entry = next((e for e in (engine.standings_history.get(year) or []) if e.get("driver") == name), None)
    if entry and entry.get("number") not in (None, ""):
        number = entry.get("number")
        return number, entry.get("number_colors") or engine.get_historical_number_colors(number)
    number, colors = engine.real_mpd_badge(year)
    if number:
        return number, colors
    return engine.get_hof_number(name)


def _has_driver_page(name):
    return (engine.get_driver_data(name) is not None or name in engine.driver_yearly_stats
            or name in engine.career_stats or any(r.get("name") == name for r in engine.retired_drivers_history))


def api_misc_most_popular_driver():
    """Misc. Stats > Most Popular Driver: each season's winner (real life's
    before the league), the all-time leaders, and today's fan favorites."""
    engine.ensure_mpd_history()
    awards = engine.mpd_award_years()
    rows = []
    for year in sorted(awards, reverse=True):
        name = awards[year]
        number, colors = _mpd_badge(year, name)
        rec = (engine.most_popular_driver_history or {}).get(year) or {}
        rows.append({"year": year, "driver": name, "number": number, "number_colors": colors,
                     "linked": _has_driver_page(name), "league": bool(rec)})
    counts = {}
    for year, name in awards.items():
        counts.setdefault(name, []).append(year)
    leaders = sorted(({"driver": n, "linked": _has_driver_page(n), "awards": len(ys), "first": min(ys), "last": max(ys)} for n, ys in counts.items()),
                     key=lambda t: (-t["awards"], -t["last"], t["driver"]))[:15]
    engine.seed_driver_popularity()
    retired = {r.get("name") for r in engine.retired_drivers_history if r.get("name")}
    active = [d.get("name") for d in engine.drivers if d.get("name") and d.get("name") not in retired]
    favorites = []
    for name in sorted((n for n in active if n in engine.driver_popularity),
                       key=lambda n: -engine.driver_popularity[n])[:10]:
        number, colors = engine.get_driver_career_number(name)
        card_number = engine.get_driver_number(name) if hasattr(engine, "get_driver_number") else None
        favorites.append({"driver": name, "linked": True, "popularity": round(engine.driver_popularity[name], 1),
                          "awards": len(counts.get(name, [])), "number": card_number or number,
                          "number_colors": engine.get_number_colors_for_driver(name) if card_number else colors})
    return {"rows": rows, "leaders": leaders, "favorites": favorites}


def api_misc_colleges():
    """Misc. Stats > Colleges: each College Series season's national and
    conference champions with their schools, and every college's all-time
    totals (this season so far included)."""
    if not engine.college_def():
        return {"champions": [], "colleges": [], "conferences": []}
    history = engine.college_history()
    numbers = engine.own_car_numbers_dict("college")
    conferences = list(engine.college_conferences())

    def cell(year, driver, college):
        if not driver:
            return None
        entry = (numbers.get(int(year)) or {}).get(driver) or {}
        return {"driver": driver, "college": college, "number": entry.get("number"),
                "number_colors": engine.college_colors(college) or entry.get("colors")}

    blank = {"titles": 0, "conference_titles": 0, "playoffs": 0, "starts": 0, "wins": 0, "top5": 0, "top10": 0, "poles": 0}
    totals = {c["name"]: {**blank, "drivers": set()} for c in engine.college_list()}
    champions = []
    for year, rec in sorted(history.items(), key=lambda kv: -int(kv[0])):
        college_of = rec.get("college_of") or {}
        row = {"year": int(year), "national": cell(year, rec.get("champion"), college_of.get(rec.get("champion"))), "conferences": {}}
        for conf, driver in (rec.get("conference_champions") or {}).items():
            if conf not in conferences:
                conferences.append(conf)
            row["conferences"][conf] = cell(year, driver, college_of.get(driver))
            if college_of.get(driver) in totals:
                totals[college_of[driver]]["conference_titles"] += 1
        if college_of.get(rec.get("champion")) in totals:
            totals[college_of[rec["champion"]]]["titles"] += 1
        champions.append(row)
    now = {p["name"]: p.get("college") for p in engine.college_drivers()}
    for year, rows in (engine.lower_series_standings_dict("college") or {}).items():
        college_of = (history.get(str(year)) or {}).get("college_of") or (now if int(year) == engine.current_year else {})
        for driver, r in rows.items():
            t = totals.get(college_of.get(driver))
            if t is None:
                continue
            t["drivers"].add(driver)
            for key in ("starts", "wins", "top5", "top10", "poles"):
                t[key] += r.get(key) or 0
            t["playoffs"] += bool(r.get("chase_seed"))
    colleges = []
    for c in engine.college_list():
        t = totals[c["name"]]
        colleges.append({"name": c["name"], "conference": c.get("conference"), "colors": engine.college_colors(c),
                         **{k: v for k, v in t.items() if k != "drivers"}, "drivers": len(t["drivers"])})
    return {"champions": champions, "colleges": colleges, "conferences": conferences}


def _event_laps_led(race):
    """{driver: laps led} for a race saved before each driver's were: from
    who led at each moment of its Race Events."""
    led, leader, since = {}, None, 0
    for ev in race.get("race_events") or []:
        lap, top = ev.get("lap"), (ev.get("running") or {}).get("top") or []
        if not isinstance(lap, int) or not top or lap < since:
            continue
        if leader:
            led[leader] = led.get(leader, 0) + lap - since
        leader, since = top[0], lap
    if leader:
        led[leader] = led.get(leader, 0) + max(0, (race.get("race_laps") or since) - since)
    return led


def _event_dnf_lap(race, driver):
    """The lap a car went out on (races saved before it was kept with the
    result): the last thing that happened to it."""
    lap = None
    for ev in race.get("race_events") or []:
        if isinstance(ev.get("lap"), int) and ev.get("tag") not in ("Checkered flag", "White flag") \
                and driver in (ev.get("drivers") or [ev.get("driver")]):
            lap = ev["lap"]
    return lap


def _season_extra_stats(races, key_of, cup):
    """{key: avg start, best finish, laps, laps led, DNFs ...} over a season's
    saved races. key_of(row) names the driver, car or make."""
    totals, missed = {}, {}
    for race in races or []:
        if not race:
            continue
        exact = bool(race.get("lap_stats"))
        # The Cup keeps its results unpacked; its events only matter for an
        # older race's DNFs.
        if not cup or (not exact and any(engine._result_is_dnf(r) for r in race.get("results") or [])):
            race = engine.unpack_race_events(race)
        rows = race.get("results") if cup else race.get("full_results") or race.get("results")
        race_laps = race.get("race_laps") or 0
        led_by = {} if exact or cup else _event_laps_led(race)
        for r in rows or []:
            key, pos = key_of(r), r.get("position")
            if key in (None, "") or not isinstance(pos, int):
                continue
            t = totals.setdefault(key, {"starts": 0, "finish": 0, "start": 0, "start_n": 0, "best_finish": pos,
                                        "top5": 0, "top10": 0, "laps": 0, "possible": 0, "laps_led": 0, "dnfs": 0})
            t["starts"] += 1
            t["finish"] += pos
            t["best_finish"] = min(t["best_finish"], pos)
            t["top5"] += pos <= 5
            t["top10"] += pos <= 10
            if isinstance(r.get("start"), int):
                t["start"] += r["start"]
                t["start_n"] += 1
            t["laps_led"] += r.get("laps_led") or led_by.get(r.get("driver"), 0)
            laps = race_laps - (r.get("laps_down") or 0)
            if engine._result_is_dnf(r):
                t["dnfs"] += 1
                out = r.get("dnf_lap") or _event_dnf_lap(race, r.get("driver"))
                laps = min(race_laps, out - 1) if out else race_laps // 2
            t["laps"] += max(0, laps)
            t["possible"] += race_laps
        for r in race.get("dnq_results") or []:
            key = key_of(r)
            if key not in (None, ""):
                missed[str(key)] = missed.get(str(key), 0) + 1
    return {str(k): {
        "starts": t["starts"], "avg_finish": round(t["finish"] / t["starts"], 1),
        "avg_start": round(t["start"] / t["start_n"], 1) if t["start_n"] else None,
        "best_finish": t["best_finish"], "top5": t["top5"], "top10": t["top10"], "laps": t["laps"],
        "laps_pct": round(100 * t["laps"] / t["possible"], 1) if t["possible"] else None,
        "laps_led": t["laps_led"], "dnfs": t["dnfs"], "dnqs": missed.get(str(k), 0),
    } for k, t in totals.items()}


def api_driver_extra_stats(driver_name):
    """Expand Stats on a driver's page: {"cup": {year: stats}, another
    series' label: {year: stats}}. A College season's conference races and
    playoffs are also there on their own ("2031-0", "2031-1"), the way his
    table splits them."""
    mine = lambda r: r.get("driver") if r.get("driver") == driver_name else None

    def season(races, cup):
        return _season_extra_stats(races, mine, cup).get(driver_name)

    out = {"cup": {}}
    years = {**(engine.race_winner_history or {}), engine.current_year: engine.race_history}
    for year, races in years.items():
        raced = [r for r in races or [] if r and any(x.get("driver") == driver_name for x in (r.get("results") or []) + (r.get("dnq_results") or []))]
        stats = season(raced, True) if raced else None
        if stats:
            # An injured driver's missed race isn't his DNQ.
            record = engine.season_stats.get(driver_name) if year == engine.current_year else (engine.driver_yearly_stats.get(driver_name) or {}).get(year)
            out["cup"][str(year)] = {**stats, "dnqs": (record or {}).get("dnqs", stats["dnqs"])}
    for key in engine.ALL_LOWER_SERIES_KEYS:
        for year, rows in (engine.lower_series_standings_dict(key) or {}).items():
            if driver_name not in rows:
                continue
            year = int(year)
            archived = ((engine.lower_series_race_archive or {}).get(year) or {}).get(key)
            races = archived if archived is not None else engine.lower_series_results_history_list(key) if year == engine.current_year else []
            stats, there = season(races, False), out.setdefault(engine.LOWER_SERIES_LABELS[key], {})
            if stats:
                there[str(year)] = stats
            if key == "college" and stats:
                start = (engine.get_lower_series_chase_info(key, year) or {}).get("start_race_index")
                for i, part in enumerate([races[:start], races[start:]] if start is not None else [races]):
                    there[f"{year}-{i}"] = season(part, False)
    return out


def api_standings_extra(kind, year=None):
    """Expand Stats on a standings page, loaded when it's asked for.
    kind: "cup", "chase" (its races only), "owner", "manufacturer" or
    another series' key."""
    past = year is not None and year != engine.current_year
    year = year if past else engine.current_year
    if kind not in ("cup", "chase", "owner", "manufacturer"):
        kind = _lower_series_key(kind)
        races = (((engine.lower_series_race_archive or {}).get(year) or {}).get(kind) if past
                 else engine.lower_series_results_history_list(kind))
        return _season_extra_stats(races, lambda r: r.get("driver"), cup=False)
    races = engine.race_winner_history.get(year) if past else engine.race_history
    if kind == "chase":
        races = (races or [])[engine.REGULAR_SEASON_RACES:]
    makes = {}

    def make_of(r):
        team_name = r.get("team")
        if team_name not in makes:
            makes[team_name] = _manufacturer_for_team_year(team_name, year)
        return makes[team_name]

    key_of = {"owner": lambda r: r.get("owner_number") or r.get("number"), "manufacturer": make_of}.get(
        kind, lambda r: r.get("driver"))
    return _season_extra_stats(races, key_of, cup=True)
