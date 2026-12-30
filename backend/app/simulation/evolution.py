"""League Evolution Settings (since NMBeta 0.0.24.2): what the offseason is
allowed to change by itself.

engine.league_evolution: {"manufacturers", "car_generations" (on unless
turned off), "field_size", "charters", "new_series" (off unless turned on),
"changed": {"field": year, "charters": year, "series": year}}. Silly Season
itself is still engine.silly_season_enabled; everything but new car
generations and new series needs it on.

before_offseason() runs first thing in Silly Season, before the AI's moves,
so the rest of the offseason works around what changed. offseason() then
puts tell()'s notes in the recap.
"""
import random

from . import engine

DEFAULTS = {"manufacturers": True, "car_generations": True, "field_size": False, "charters": False, "new_series": False}
FIELD_RANGE = (32, 43)
FIELD_CHANCE = 0.07         # an offseason, once it's been long enough
CHARTER_CHANCE = 0.03       # without a field size change
CHARTERS_FOLLOW = 0.8       # with one
SERIES_CHANCE = 0.12
WAIT = {"field": 5, "charters": 5, "series": 3}     # seasons between changes
FEWEST_CHARTERS = 24

_notes = []


def on(key):
    value = (engine.league_evolution or {}).get(key)
    return DEFAULTS[key] if value is None else bool(value)


def settings():
    return {"silly_season": bool(engine.silly_season_enabled), "charter_system": bool(engine.charter_system_enabled), **{k: on(k) for k in DEFAULTS}}


def update(changes):
    """Turn settings on or off. Returns an error or None."""
    for key, value in changes.items():
        if key == "silly_season":
            engine.silly_season_enabled = bool(value)
        elif key in DEFAULTS:
            engine.league_evolution[key] = bool(value)
        else:
            return "Unknown setting."
    return None


def _due(what):
    last = (engine.league_evolution.get("changed") or {}).get(what)
    return last is None or engine.current_year - last >= WAIT[what]


def _changed(what):
    engine.league_evolution.setdefault("changed", {})[what] = engine.current_year


# --- Field size and charters -----------------------------------------------------

def _new_field_size():
    """A little bigger or smaller, and more likely back toward 40."""
    size = engine.MAX_RACE_FIELD_SIZE
    low = max(FIELD_RANGE[0], 0 if on("charters") or not engine.charter_system_enabled else (engine.league_charter_total or 0))
    step = random.choices([1, 2, 3, 4], [3, 5, 1, 2])[0]
    up = random.random() < 0.5 + (40 - size) * 0.08
    new = max(low, min(FIELD_RANGE[1], size + (step if up else -step)))
    return new if new != size else None


def _cars(teams):
    return [(t, s) for t in teams for s in t.get("seats") or []]


def _open_seasons(t):
    """How many seasons in a row, up to this one, a team has run an open car
    without a charter to its name, and its open starts in them."""
    from . import trading_cards
    names, seasons, starts = engine.get_team_name_aliases(t["name"]), 0, 0
    year = engine.current_year
    while year >= engine.league_start_year:
        opened = sum(1 for r in trading_cards._races(year) for x in (r or {}).get("results") or [] if x.get("team") in names and x.get("entry_status") == "open")
        if not opened:
            break
        seasons, starts, year = seasons + 1, starts + opened, year - 1
    return seasons, starts


def _add_charters(n):
    """New charters go to the teams that have been running open cars the
    longest, the player's too. Returns [(team, seat)]."""
    waiting = []
    for t in engine.teams:
        if t.get("closed"):
            continue
        cars = [s for s in t.get("seats") or [] if engine.is_open_seat(s) and s.get("driver")]
        since = _open_seasons(t) if cars else (0, 0)
        if since[0]:
            waiting += [(since, bool(s.get("open_full_time")), t, s) for s in cars]
    waiting.sort(key=lambda x: (x[0], x[1], x[2].get("car_rating") or 0), reverse=True)
    given = []
    # One each before anybody gets a second.
    for first in (True, False):
        for _since, _full, t, s in waiting:
            if len(given) < n and not engine.is_chartered_seat(s) and engine.get_charter_count(t) < engine.get_team_charter_limit(t) \
                    and not (first and any(x is t for x, _s in given)):
                engine.set_seat_status(s, "chartered")
                s["open_full_time"] = False
                given.append((t, s))
    return given


def _revoke_charters(n):
    """The chartered cars that scored the fewest owner points this season
    lose theirs, the player's too. They race on as open cars."""
    points = {}
    for r in engine.race_history or []:
        for x in (r or {}).get("results") or []:
            key = (x.get("team"), str(x.get("number")))
            points[key] = points.get(key, 0) + (x.get("owner_points") or x.get("race_points") or 0)
    cars = [(t, s) for t, s in _cars(t for t in engine.teams if not t.get("closed")) if engine.is_chartered_seat(s)]
    cars.sort(key=lambda c: (points.get((c[0]["name"], str(c[1].get("number"))), 0), c[0].get("car_rating") or 0))
    for _t, s in cars[:n]:
        engine._lose_charter(s)
    return cars[:n]


def _and(items):
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _change_charters(delta):
    total = engine.league_charter_total
    new = max(FEWEST_CHARTERS, min(engine.MAX_RACE_FIELD_SIZE, engine.CHARTER_TOTAL_RANGE[1], total + delta))
    if new == total:
        return
    engine.league_charter_total = new
    n = abs(new - total)
    cars = _add_charters(n) if new > total else _revoke_charters(n)
    names = _and([f"{t['name']}'s #{s.get('number')}" for t, s in cars]) if cars else ""
    word = f"{n} charter{'s' if n != 1 else ''}"
    if new > total:
        text = f"NASCAR adds {word} for {engine.current_year + 1}, for a total of {new}." + (f" {'They go' if len(cars) > 1 else 'It goes'} to {names}, after running as {'open cars' if len(cars) > 1 else 'an open car'}." if cars else "")
    else:
        text = f"NASCAR revokes {word} for {engine.current_year + 1}, leaving {new}. {names} {'lose theirs' if len(cars) > 1 else 'loses its charter'} after scoring the fewest points."
    _notes.append(("competition", text))
    for t, s in cars:
        if engine.is_user_team_data(t):
            engine.add_team_news(f"NASCAR {'gave the #' + str(s.get('number')) + ' a charter' if new > total else 'took back the charter for the #' + str(s.get('number'))}.")
    _changed("charters")


# --- New series --------------------------------------------------------------------

def _raced_before(key):
    try:
        return any((engine.lower_series_standings_dict(key) or {}).values())
    except Exception:
        return False


def _start_series():
    off = [k for k in engine.ALL_LOWER_SERIES_KEYS if not engine.series_enabled_next_season(k)]
    if not off:
        return
    key = random.choice(off)
    back = _raced_before(key)
    engine.series_enabled_next[key] = True
    name = engine.get_series_name(key)
    _notes.append(("competition", f"{'The ' if not name.lower().startswith('the ') and name.isascii() and ' ' in name else ''}{name} {'returns' if back else 'starts up'} in {engine.current_year + 1}."))
    _changed("series")


# --- The offseason -----------------------------------------------------------------

def before_offseason():
    _notes.clear()
    if engine.is_scripted_moves_only_offseason():
        return
    if engine.silly_season_enabled:
        delta = 0
        if on("field_size") and _due("field") and random.random() < FIELD_CHANCE:
            new, old = _new_field_size(), engine.MAX_RACE_FIELD_SIZE
            if new:
                delta = new - old
                engine.MAX_RACE_FIELD_SIZE = new
                _notes.append(("competition", f"The Cup Series field {'grows' if delta > 0 else 'shrinks'} from {old} to {new} cars in {engine.current_year + 1}."))
                _changed("field")
        if on("charters") and engine.charter_system_enabled and engine.league_charter_total is not None:
            must = engine.league_charter_total > engine.MAX_RACE_FIELD_SIZE     # (a smaller field can't have more charters than cars)
            if delta and (must or random.random() < CHARTERS_FOLLOW):
                _change_charters(delta)
            elif not delta and _due("charters") and random.random() < CHARTER_CHANCE:
                _change_charters(random.choice([-2, -1, 1, 2]))
    if on("new_series") and _due("series") and random.random() < SERIES_CHANCE:
        _start_series()


def tell():
    """What changed, for the recap."""
    for category, text in _notes:
        engine.record_offseason_event(category, text)
    _notes.clear()


# --- Manufacturers staying put -------------------------------------------------------

def makes_now():
    """The makes with a car in the field (chartered, if there are charters)."""
    counts = {}
    for t, s in _cars(t for t in engine.teams if not t.get("closed")):
        if engine.is_chartered_seat(s) if engine.charter_system_enabled else engine.is_full_time_seat(s):
            counts[t.get("manufacturer")] = counts.get(t.get("manufacturer"), 0) + 1
    return counts


def keep_makes(before):
    """With Manufacturers Join/Leave off, a make whose last team closed or
    switched gets one of the biggest make's teams instead of leaving."""
    if on("manufacturers"):
        return
    for make in before:
        counts = makes_now()
        if not make or counts.get(make):
            continue
        for big in sorted(counts, key=lambda m: -counts[m]):
            options = [t for t in engine.teams if not t.get("closed") and t.get("manufacturer") == big and not engine.is_user_team_data(t)
                       and not engine.is_extra_manufacturer_factory_team(t) and (engine.get_charter_count(t) if engine.charter_system_enabled else engine.get_full_time_seats(t))]
            if len(options) > 1:
                break
        else:
            continue
        t = min(options, key=lambda t: t.get("car_rating") or 0)
        t["manufacturer"] = make
        for s in t.get("seats") or []:
            d = engine.get_driver_data(s.get("driver") or "")
            if d:
                d["manufacturer"] = make
        engine.record_offseason_event("manufacturer", f"{t['name']} switches from {big} to {make}.")
