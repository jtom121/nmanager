"""Every Cup team's crew chiefs (since NMBeta 0.0.23.3).

engine.cup_crew_chiefs:
  {"cars": {"Team|number": crew chief},   every AI car that has one
   "free": [crew chiefs without a job],   (the player's team keeps its own
                                          list, team["cc_market"], and uses it instead)
   "retired": [...], "moves": [{"y", "w", "name", "kind", "text", ...}],
   "seasons": {year: [[id, name, team, number, driver, races, wins, place]]},
   "year": the season they were last set up for}

A crew chief is the same dict the player's team uses (engine._new_crew_chief):
id, name, age, setup, strategy, leadership, cup_wins, titles, salary, years,
chemistry {driver: 0-100}, plus "stints": [{"team", "car", "driver", "from",
"to", "races", "wins", "titles"}].

An AI team's strength is all in its car rating, and that includes a crew
chief about as good as the car. So only the difference counts: a better one
than you'd expect there helps a little, a worse one hurts a little, and it
averages out to nothing across the field.
"""
import random

from . import engine

# The real 2027 crew chiefs, by driver: (name, setup, strategy, leadership,
# Cup wins and titles through 2026).
# Who's with whom: Wikipedia's 2027 season page and Jayski's team chart, which
# agree on every full-time car (checked 2026-12-30).
REAL = {
    "Kyle Larson": ("Cliff Daniels", 92, 90, 94, 28, 3), "Chase Elliott": ("Alan Gustafson", 90, 84, 86, 43, 1),
    "William Byron": ("Adam Wall", 78, 72, 78, 0, 0), "Alex Bowman": ("Rudy Fugle", 86, 80, 86, 16, 0),
    "Denny Hamlin": ("Chris Gayle", 86, 83, 83, 12, 0), "Chase Briscoe": ("James Small", 87, 83, 80, 14, 0),
    "Christopher Bell": ("Adam Stevens", 91, 88, 86, 42, 2), "Ty Gibbs": ("Tyler Allen", 80, 76, 80, 2, 0),
    "Austin Cindric": ("Brian Wilson", 79, 77, 79, 2, 0), "Ryan Blaney": ("Jonathan Hassler", 89, 85, 87, 14, 1),
    "Joey Logano": ("Paul Wolfe", 85, 95, 88, 46, 3), "Bubba Wallace": ("Davin Restivo", 74, 72, 76, 0, 0),
    "Tyler Reddick": ("Billy Scott", 89, 85, 85, 12, 0), "Corey Heim": ("Charles Denike", 79, 76, 79, 1, 0),
    "Ross Chastain": ("Brandon McSwain", 75, 71, 75, 0, 0), "Connor Zilisch": ("Randall Burnett", 82, 80, 81, 6, 0),
    "Shane van Gisbergen": ("Blake Harris", 79, 77, 79, 1, 0), "Ryan Preece": ("Derrick Finley", 76, 76, 78, 1, 0),
    "Chris Buescher": ("Scott Graves", 81, 83, 83, 5, 0), "Austin Dillon": ("Jeff Curtis", 73, 70, 73, 0, 0),
    "Austin Hill": ("Andy Street", 73, 73, 75, 0, 0), "Noah Gragson": ("Grant Hutchens", 69, 69, 71, 0, 0),
    "Todd Gilliland": ("Chris Lawson", 70, 69, 71, 0, 0), "Zane Smith": ("Ryan Bergenty", 72, 71, 74, 0, 0),
    "Josh Berry": ("Chais Eliason", 70, 69, 72, 0, 0), "Erik Jones": ("Justin Alexander", 76, 78, 78, 4, 0),
    "Riley Herbst": ("Jeremy Bullins", 78, 80, 80, 10, 0), "Ty Dillon": ("Aaron Kramer", 69, 70, 72, 0, 0),
    "A.J. Allmendinger": ("Trent Owens", 71, 74, 76, 1, 0), "Jesse Love": ("Miles Stanley", 75, 75, 77, 1, 0),
    "Ricky Stenhouse Jr.": ("Mike Kelley", 73, 77, 80, 2, 0), "Cody Ware": ("Billy Plourde", 65, 65, 68, 0, 0),
    "Cole Custer": ("Travis Mack", 71, 73, 76, 1, 0), "Daniel Suarez": ("Ryan Sparks", 79, 79, 79, 1, 0),
    "Michael McDowell": ("Stephen Doran", 82, 80, 82, 7, 0), "Carson Hocevar": ("Luke Lambert", 80, 79, 81, 2, 0),
    # Part-time cars.
    "J.J. Yeley": ("Jay Guy", 58, 60, 64, 0, 0), "Jimmie Johnson": ("Chad Johnston", 74, 73, 74, 6, 0),
    "Casey Mears": ("Darren Shaw", 60, 61, 64, 0, 0), "Timmy Hill": ("Carl Long", 55, 58, 65, 0, 0),
    "Daniel Dye": ("David Ingram", 57, 58, 62, 0, 0),
}
# When they were born: (year, how it's known). "date": a published birth date;
# "age": their age in a dated article, so within a year; "school": the year
# they graduated; "guess": nothing found. Those last two are never shown.
BORN = {
    "Cliff Daniels": (1988, "date"), "Alan Gustafson": (1975, "date"), "Rudy Fugle": (1984, "date"), "Adam Stevens": (1978, "date"), "Paul Wolfe": (1977, "date"),
    "Billy Scott": (1977, "date"), "Scott Graves": (1974, "date"), "Jeremy Bullins": (1977, "date"), "Trent Owens": (1975, "date"), "Travis Mack": (1983, "date"),
    "Ryan Sparks": (1984, "date"), "Luke Lambert": (1982, "date"), "Tyler Allen": (1987, "date"), "Miles Stanley": (1983, "date"), "Chris Lawson": (1985, "date"),
    "Davin Restivo": (1990, "date"), "Chad Johnston": (1980, "date"), "Carl Long": (1967, "date"),
    "Chris Gayle": (1976, "age"), "James Small": (1983, "age"), "Justin Alexander": (1981, "age"), "Blake Harris": (1987, "age"), "Ryan Bergenty": (1983, "age"),
    "Brandon McSwain": (1988, "age"), "Adam Wall": (1989, "age"), "Aaron Kramer": (1988, "age"), "Chais Eliason": (1990, "age"), "Jay Guy": (1972, "age"),
    "Stephen Doran": (1985, "school"), "Charles Denike": (1981, "school"), "Jonathan Hassler": (1985, "school"), "Andy Street": (1981, "school"),
    # Guessed from how long they've been around.
    "Randall Burnett": (1981, "guess"), "Brian Wilson": (1982, "guess"), "Mike Kelley": (1973, "guess"), "Derrick Finley": (1976, "guess"), "Jeff Curtis": (1978, "guess"),
    "Grant Hutchens": (1989, "guess"), "Billy Plourde": (1986, "guess"), "Darren Shaw": (1970, "guess"), "David Ingram": (1979, "guess"),
}
# Where they're from and where they went to college, when it's known.
FROM = {
    "Cliff Daniels": ("Virginia", "UNC Charlotte"), "Alan Gustafson": ("Florida", "Embry-Riddle"), "Adam Wall": ("Illinois", "UNC Charlotte"),
    "Rudy Fugle": ("New York", "UNC Charlotte"), "Chris Gayle": ("Arkansas", "UNC Charlotte"), "James Small": ("Australia", None),
    "Adam Stevens": ("Ohio", "Ohio University"), "Tyler Allen": ("Washington", "Washington"), "Brian Wilson": ("Michigan", "NC State"),
    "Jonathan Hassler": ("Indiana", "Purdue"), "Paul Wolfe": ("New York", None), "Davin Restivo": ("Louisiana", "UNC Charlotte"),
    "Billy Scott": ("Florida", None), "Charles Denike": ("Virginia", "Virginia"), "Brandon McSwain": ("Florida", "UNC Charlotte"),
    "Randall Burnett": ("Missouri", "UNC Charlotte"), "Blake Harris": ("Texas", None), "Derrick Finley": ("New Mexico", "New Mexico"),
    "Scott Graves": ("New York", "Texas Tech"), "Andy Street": ("North Carolina", "UNC Charlotte"), "Chris Lawson": ("Ohio", None),
    "Ryan Bergenty": ("Connecticut", None), "Chais Eliason": ("Minnesota", "Michigan Tech"), "Justin Alexander": ("North Carolina", "NC State"),
    "Jeremy Bullins": ("North Carolina", "NC State"), "Aaron Kramer": ("New York", "UNC Charlotte"), "Trent Owens": ("South Carolina", None),
    "Miles Stanley": ("Ohio", "Akron"), "Billy Plourde": ("New Hampshire", None), "Travis Mack": ("Kentucky", "Louisville"), "Ryan Sparks": ("North Carolina", None),
    "Stephen Doran": ("Pennsylvania", None), "Luke Lambert": ("North Carolina", "NC State"), "Chad Johnston": ("Indiana", "Indiana State"),
    "Darren Shaw": ("Oregon", None), "Carl Long": ("North Carolina", None),
}
REAL_UNTIL = 2036          # a league already past this gets made-up ones
KEEP_FREE = 22
KEEP_MOVES = 80
LOSE = ("salary", "years", "chemistry", "hired_year", "starts_next_season")


def data():
    d = engine.cup_crew_chiefs
    if not isinstance(d, dict):
        d = engine.cup_crew_chiefs = {}
    for key, empty in (("cars", dict), ("free", list), ("retired", list), ("moves", list), ("seasons", dict)):
        d.setdefault(key, empty())
    return d


def free():
    """Crew chiefs looking for work."""
    if engine.player_team_exists():
        market = engine.team.get("cc_market")
        if market is None:
            market = engine.team["cc_market"] = []
        waiting = data()["free"]
        if waiting:
            have = {c.get("id") for c in market}
            market += [c for c in waiting if c.get("id") not in have]
            data()["free"] = []
        return market
    return data()["free"]


def key_of(team_name, number):
    return f"{team_name}|{number}"


def _seats(empty=False):
    """{key: (team, seat)} for every AI car with a driver (empty: all of them)."""
    out, mine = {}, engine.player_team_data()
    for t in engine.teams:
        if t.get("closed") or t is mine:
            continue
        for s in t.get("seats") or []:
            if (s.get("driver") or empty) and not engine.is_inactive_seat(s):
                out[key_of(t["name"], s.get("number"))] = (t, s)
    return out


def _full_time(seat):
    return engine.is_chartered_seat(seat) or bool(seat.get("open_full_time"))


def _names():
    d = data()
    taken = set(engine.get_all_known_driver_names()) if hasattr(engine, "get_all_known_driver_names") else set()
    people = list(d["cars"].values()) + free() + d["retired"] + (list((engine.team.get("crew_chiefs") or {}).values()) if engine.player_team_exists() else [])
    return taken | {c.get("name") for c in people} | {r[0] for r in REAL.values()}


def expected(car_rating):
    """How good a crew chief a car like this usually has."""
    return 62 + ((car_rating or 70) - 70) * 0.95


def _real(driver):
    name, setup, strategy, leadership, wins, titles = REAL[driver]
    if not engine.real_history:
        wins = titles = 0
    cc = {"id": "real-" + "-".join(name.lower().split()), "name": name, "age": 45, "setup": setup, "strategy": strategy,
          "leadership": leadership, "cup_wins": wins, "titles": titles, "stints": []}
    return _true_age(cc)


def _true_age(cc, year=None):
    """A real crew chief's age, from when he was born."""
    if cc.get("former_driver"):   # (the same as on his driver page)
        born = (engine.get_driver_bio_info(cc["name"]) or {}).get("birth_year")
        if born:
            cc["age"] = (year or engine.current_year) - born
    elif str(cc.get("id") or "").startswith("real-") and cc.get("name") in BORN:
        born, how = BORN[cc["name"]]
        cc["age"] = (year or engine.current_year) - born
        cc.pop("age_unknown", None)
        cc.pop("age_about", None)
        if how in ("guess", "school"):
            cc["age_unknown"] = True
    return cc


def _about(cc):
    """Where he's from and his college: (home, college). Made up for a
    made-up one, the same every time; a retired driver keeps his own."""
    if str(cc.get("id") or "").startswith("real-"):
        home, college = FROM.get(cc.get("name"), (None, None))
        return (home if home in (None, "Australia") else f"{home}, USA"), college
    if cc.get("former_driver"):
        return engine.get_driver_home(cc["name"]), cc.get("college")
    if not cc.get("home"):
        rng = random.Random(f"about:{cc.get('id')}:{cc.get('name')}")
        states = engine.GENERATED_HOME_STATE_WEIGHTS
        cc["home"] = f"{rng.choices(list(states), list(states.values()))[0]}, USA"
        # Most of them have an engineering degree, usually from near home.
        if rng.random() < 0.75:
            schools = {c["name"]: 6 if c.get("location") == cc["home"] else 1 for c in engine.college_list() if c.get("name")}
            schools["UNC Charlotte"] = 14
            cc["college"] = rng.choices(list(schools), list(schools.values()))[0]
    return cc["home"], cc.get("college")


def of_driver(name):
    """The id of this retired driver's crew chief page, if he became one."""
    if not any(r.get("name") == name for r in engine.retired_drivers_history):
        return None
    people = [p[0] for p in everyone()] + data()["retired"]
    return next((c.get("id") for c in people if c.get("former_driver") and c.get("name") == name), None)


def _made_up(rng, level, taken, age=None):
    """A new face, about this good."""
    cc = engine._new_crew_chief(rng, taken)
    for k in ("setup", "strategy", "leadership"):
        cc[k] = int(max(45, min(92, round(level + rng.uniform(-5, 5)))))
    cc.update(age=age or cc["age"], cup_wins=0, titles=0, experience=0, stints=[])
    return cc


def _start_stint(cc, team_name, number, driver, years=None):
    year = engine.current_year
    cc["salary"] = max(engine.crew_chief_market_value(cc), 0)
    if years:
        cc["years"] = years
    cc.setdefault("stints", []).append({"team": team_name, "car": str(number), "driver": driver, "from": year, "to": year, "races": 0, "wins": 0, "titles": 0})
    cc.setdefault("chemistry", {}).setdefault(driver, 45)


def _stint(cc, team_name, number, driver):
    """The stint he's in, a new one if the driver or the car changed."""
    stints = cc.setdefault("stints", [])
    last = stints[-1] if stints else None
    if not last or [last["team"], last["car"], last["driver"]] != [team_name, str(number), driver]:
        if stints and not stints[-1]["races"]:
            stints.pop()
        # A driver back after someone filled in for him: the same stint goes on.
        back = next((s for s in stints if [s["team"], s["car"], s["driver"]] == [team_name, str(number), driver] and s["to"] >= engine.current_year - 1), None)
        if back:
            stints.remove(back)
        last = back or {"team": team_name, "car": str(number), "driver": driver, "from": engine.current_year, "to": engine.current_year, "races": 0, "wins": 0, "titles": 0}
        stints.append(last)
        cc.setdefault("chemistry", {}).setdefault(driver, 45)
    last["to"] = engine.current_year
    return last


def ensure():
    """Every AI car has a crew chief. Runs on load, so older leagues and new
    cars get theirs; does nothing once they all do."""
    if not engine.teams:
        return
    d, seats = data(), _seats()
    # (leagues from before the ages were looked up had most of them at 45)
    for cc in list(d["cars"].values()) + free() + (list((engine.team.get("crew_chiefs") or {}).values()) if engine.player_team_exists() else []):
        _true_age(cc)
    for cc in d["retired"]:
        _true_age(cc, cc.get("retired_year"))
    first = not d["cars"] and not d.get("year")
    if not engine.is_offseason_running:
        _owners_step_down()
    cars = _seats(empty=True)
    for key in [k for k in d["cars"] if k not in cars]:
        if not engine.is_offseason_running and engine.current_race < len(engine.schedule):
            free().append(_let_go(d["cars"].pop(key)))
    missing = [k for k in seats if k not in d["cars"]]
    if not missing:
        d.setdefault("year", engine.current_year)
        return
    rng = random.Random(f"{engine.league_rng_key()}:crewchiefs:{engine.current_year}:{len(d['cars'])}")
    taken = _names()
    real = dict(REAL) if first and engine.current_year <= REAL_UNTIL else {}
    here = {c.get("name") for c in free()} | {c.get("name") for c in (engine.team.get("crew_chiefs") or {}).values()} if engine.player_team_exists() else set()
    spare = []
    if real:
        racing = {seats[k][1]["driver"] for k in missing}
        spare = sorted((dv for dv in real if dv not in racing and real[dv][0] not in here), key=lambda dv: -sum(real[dv][1:4]))
        if engine.current_year == engine.league_start_year and engine.current_race == 0:
            spare = []
    for key in sorted(missing, key=lambda k: (-(seats[k][0].get("car_rating") or 0), k)):
        t, s = seats[key]
        if s["driver"] in real and real[s["driver"]][0] not in here:
            cc = _real(s["driver"])
        elif not _full_time(s):
            continue
        elif spare:
            cc = _real(spare.pop(0))
        else:
            cc = _made_up(rng, expected(t.get("car_rating")), taken)
            if first:
                cc["experience"] = rng.randint(1, 9)
        _start_stint(cc, t["name"], s.get("number"), s["driver"], rng.choice([1, 2, 2, 3, 3]))
        cc["chemistry"][s["driver"]] = rng.randint(50, 75) if first else 45
        d["cars"][key] = cc
    d["year"] = engine.current_year


def _let_go(cc):
    return {k: v for k, v in cc.items() if k not in LOSE}


def on_car(team_name, number):
    """The crew chief of this car, the player's cars too. None without one."""
    if engine.player_team_exists() and team_name == engine.team.get("team_name"):
        return (engine.team.get("crew_chiefs") or {}).get(str(number))
    return data()["cars"].get(key_of(team_name, number))


# --- On the track ------------------------------------------------------------

_FIELD = {"key": None, "shift": {}}


def race_bonus(team_name, number, driver):
    """Race points for an AI car's crew chief (a car-rating point is worth
    about 0.55): at most about 1.2 either way."""
    d = data()
    now = (engine.current_year, engine.current_race, id(d), len(d["cars"]))
    if _FIELD["key"] != now:
        raw = {}
        for key, (t, s) in _seats().items():
            cc = d["cars"].get(key)
            if cc and _full_time(s):
                edge = (engine.crew_chief_overall(cc) - expected(t.get("car_rating"))) * 0.045 + ((cc.get("chemistry") or {}).get(s["driver"], 45) - 65) * 0.01
                raw[key] = max(-1.2, min(1.2, edge))
        mean = sum(raw.values()) / len(raw) if raw else 0
        _FIELD.update(key=now, shift={k: v - mean for k, v in raw.items()})
    return _FIELD["shift"].get(key_of(team_name, number), 0.0)


def after_race(session):
    """Starts, wins and chemistry; now and then a change on the pit box."""
    d = data()
    results = session.get("race_results") or []
    done = [engine.current_year, engine.current_race]
    if d.get("raced") == done:
        return
    d["raced"] = done
    d.setdefault("log_from", done)
    for place, row in enumerate(results, start=1):
        cc = on_car(row.get("team"), row.get("number"))
        if not cc or not row.get("driver"):
            continue
        stint = _stint(cc, row["team"], row["number"], row["driver"])
        stint["races"] += 1
        _log_race(cc, row)
        if place == 1:
            stint["wins"] += 1
            cc["cup_wins"] = cc.get("cup_wins", 0) + 1
        if not (engine.player_team_exists() and row["team"] == engine.team.get("team_name")):
            chem = cc.setdefault("chemistry", {})
            chem[row["driver"]] = min(100, round(chem.get(row["driver"], 45) + max(0.2, 0.5 + (cc.get("leadership", 70) - 70) * 0.015), 1))
    _midseason()


def _trouble():
    """{key: places worse in points than the car and driver should be}."""
    order = [n for n, _p in engine.cup_standings_order()]
    seats = {k: v for k, v in _seats().items() if _full_time(v[1]) and v[1]["driver"] in order}
    strength = lambda k: (seats[k][0].get("car_rating") or 75) * 0.55 + ((engine.get_driver_data(seats[k][1]["driver"]) or {}).get("skill") or 70) * 0.35
    should = {k: i for i, k in enumerate(sorted(seats, key=strength, reverse=True))}
    is_at = {k: i for i, k in enumerate(sorted(seats, key=lambda k: order.index(seats[k][1]["driver"])))}
    return {k: is_at[k] - should[k] for k in seats}


def _log(kind, name, text, **more):
    d = data()
    d["moves"].append({"y": engine.current_year, "w": engine.current_race, "kind": kind, "name": name, "text": text, **more})
    del d["moves"][:-KEEP_MOVES]


def _midseason():
    week = engine.news_season_week()
    if not 10 <= week <= 27 or random.random() > 0.16:
        return
    d = data()
    bad = {k: v for k, v in _trouble().items() if v >= 9 and k in d["cars"]}
    bad = {k: v for k, v in bad.items() if (d["cars"][k].get("stints") or [{}])[-1].get("races", 0) >= 8
           and engine.crew_chief_overall(d["cars"][k]) <= expected(_seats()[k][0].get("car_rating")) + 4
           and not any(m["y"] == engine.current_year and m["kind"] == "change" and m.get("key") == k for m in d["moves"])}
    if not bad:
        return
    key = random.choices(list(bad), [v * v for v in bad.values()])[0]
    t, s = _seats()[key]
    old = d["cars"].pop(key)
    free().append(_let_go(old))
    new = _hire(key, t, s, random, midseason=True, skip=old.get("id"))
    _log("change", new["name"], f"{t['name']} replaced {old['name']} with {new['name']} on {s['driver']}'s #{s.get('number')}.", old=old["name"], driver=s["driver"], team=t["name"], key=key)


# --- Hiring ------------------------------------------------------------------

def _retire(cc, year):
    data()["retired"].append({k: cc.get(k) for k in ("id", "name", "age", "setup", "strategy", "leadership", "cup_wins", "titles", "stints", "former_driver", "age_unknown", "home", "college", "college_seasons", "log")} | {"retired_year": year})


def _owners_step_down():
    """Nobody's a crew chief and a team owner at once: one who gets a team of
    his own leaves the pit box. (The player's crew chiefs aren't asked to
    own one: see works_for_player.)"""
    d = data()
    for key, cc in list(d["cars"].items()):
        team = cc.get("former_driver") and engine.get_driver_owned_active_team(cc["name"])
        if team:
            d["cars"].pop(key)
            _retire(cc, engine.current_year)
            _log("left", cc["name"], f"{cc['name']} left the #{key.rsplit('|', 1)[1]} to run {engine.get_pronoun(cc['name'], 'possessive')} own team, {team['name']}.", team=key.rsplit("|", 1)[0])
    pool = free()
    for cc in [c for c in pool if c.get("former_driver") and engine.get_driver_owned_active_team(c["name"])]:
        pool.remove(cc)
        _retire(cc, engine.current_year)


def works_for_player(name):
    """Whether he's the crew chief of one of the player's cars."""
    return engine.player_team_exists() and any((c or {}).get("name") == name for c in (engine.team.get("crew_chiefs") or {}).values())


def _former_driver(rng, taken):
    """Now and then a retired driver climbs up on the pit box."""
    pool = [r for r in engine.retired_drivers_history if 1 <= engine.current_year - (r.get("retired_year") or 0) <= 6 and 34 <= _age_now(r) <= 53
            and r.get("name") not in {c.get("name") for c in list(data()["cars"].values()) + free() + data()["retired"]} and (r.get("stats") or {}).get("starts", 0) >= 60
            and engine.current_year > engine.league_start_year and not engine.get_driver_owned_active_team(r.get("name"))]
    if not pool:
        return None
    r = rng.choice(pool)
    skill = r.get("skill") or 72
    base = max(58, min(78, 40 + skill * 0.4))
    return {"id": f"drv{engine.current_year}{rng.randint(1000, 9999)}", "name": r["name"], "age": _age_now(r), "former_driver": True,
            "setup": int(base + rng.randint(-6, 4)), "strategy": int(base + rng.randint(-4, 6)), "leadership": int(min(90, base + rng.randint(2, 12))),
            "cup_wins": 0, "titles": 0, "experience": 0, "stints": []}


def _college_driver(rng):
    """A college driver nobody signed. A lot of them go to work in a shop and
    turn up on a pit box a few years later."""
    taken = {c.get("name") for c in list(data()["cars"].values()) + free() + data()["retired"] + list((engine.team.get("crew_chiefs") or {}).values() if engine.player_team_exists() else [])}
    raced = {}
    for year, rec in sorted(((engine.college_def() or {}).get("history") or {}).items()):
        for name, college in (rec.get("college_of") or {}).items():
            raced[name] = (college, raced.get(name, (None, 0))[1] + 1)
    pool = [r for r in engine.retired_drivers_history if r.get("name") in raced and r["name"] not in taken and not (r.get("stats") or {}).get("starts")
            and 2 <= engine.current_year - (r.get("retired_year") or 0) <= 12 and _age_now(r) <= 38 and not engine.get_driver_owned_active_team(r["name"])]
    if not pool:
        return None
    r = rng.choice(pool)
    college, seasons = raced[r["name"]]
    return {"id": f"col{engine.current_year}{rng.randint(1000, 9999)}", "name": r["name"], "age": _age_now(r), "former_driver": True,
            "college": college, "college_seasons": seasons, "cup_wins": 0, "titles": 0, "experience": 0, "stints": []}


def _rate(cc, rng, level):
    """An engineer first: better with the car than with the people."""
    cc.update({"setup": int(level + rng.randint(-1, 7)), "strategy": int(level + rng.randint(-4, 4)), "leadership": int(level + rng.randint(-7, 3))})
    return cc


def _age_now(r):
    if r.get("birth_year"):
        return engine.current_year - r["birth_year"]
    return (r.get("age") or 45) + engine.current_year - (r.get("retired_year") or engine.current_year)


def _hire(key, t, s, rng, midseason=False, skip=None):
    """The team finds somebody for this car."""
    d, level = data(), expected(t.get("car_rating"))
    options = [c for c in free() if c.get("id") != skip and not c.get("waiting") and engine.crew_chief_overall(c) >= level - 10]
    cc = None
    if not midseason and rng.random() < 0.06:
        cc = _former_driver(rng, None)
    if cc is None and rng.random() < (0.25 if midseason else 0.5):
        cc = _college_driver(rng)
        if cc:
            _rate(cc, rng, max(56, min(78, level - rng.uniform(0, 9))))
    if cc is None and options and rng.random() < (0.45 if midseason else 0.72):
        cc = max(options, key=lambda c: min(engine.crew_chief_overall(c), level + 8) + rng.uniform(-5, 5))
        free().remove(cc)
    if cc is None:   # somebody from inside the shop
        cc = _made_up(rng, max(56, min(80, level - rng.uniform(0, 9))), _names(), age=rng.randint(29, 44))
        cc["promoted"] = True
    cc = dict(cc)
    _start_stint(cc, t["name"], s.get("number"), s["driver"], rng.choice([1, 2, 2, 3]))
    if engine.current_race >= len(engine.schedule):
        cc["starts_next_season"] = True
    d["cars"][key] = cc
    return cc


def lost_to_player(cc):
    """The player's team signed one of the AI's: the team fills the job."""
    d = data()
    key = next((k for k, c in d["cars"].items() if c is cc), None)
    if key is None:
        return
    d["cars"].pop(key)
    seat = _seats().get(key)
    if seat:
        new = _hire(key, seat[0], seat[1], random, midseason=True)
        _log("poached", cc["name"], f"{engine.team.get('team_name')} hired {cc['name']} away from {seat[0]['name']}. {new['name']} takes over the #{seat[1].get('number')}.",
             driver=seat[1]["driver"], team=seat[0]["name"])


# --- Year by year ------------------------------------------------------------
# cc["log"] = {year: [[team, car, driver, first race, last race], ...]} (races
# by index): enough to add up his seasons from the saved results.

def _log_race(cc, row):
    cc["log"] = cc.get("log") or {}
    rows = cc["log"].setdefault(str(engine.current_year), [])
    where, at = [row["team"], str(row["number"]), row["driver"]], engine.current_race
    if rows and rows[-1][:3] == where and rows[-1][4] == at - 1:
        rows[-1][4] = at
    else:
        rows.append([*where, at, at])


def _season_results(year):
    """{race index: race} of a season's Cup races."""
    races = engine.race_winner_history.get(year)
    if not races or year == engine.current_year:
        races = engine.race_history if year == engine.current_year else []
    return {(r.get("race_number") or i + 1) - 1: r for i, r in enumerate(races or []) if r}


def _spans(where, races):
    out = []
    for at in races:
        if out and out[-1][4] == at - 1:
            out[-1][4] = at
        else:
            out.append([*where, at, at])
    return out


def _merged(rows):
    """A season's log rows with every race in there once."""
    races, order = {}, []
    for team, car, driver, first, last in rows:
        where = (team, str(car), driver)
        if where not in races:
            races[where] = set()
            order.append(where)
        races[where].update(range(first, last + 1))
    return sorted((r for where in order for r in _spans(where, sorted(races[where]))), key=lambda r: r[3])


def _clean_log():
    """Once per league: before NMBeta 0.0.26.3, a pop-up that crashed left the
    older seasons in everybody's log, and the next one added them again (576
    starts in a season)."""
    d = data()
    if d.get("log_clean"):
        return
    for cc in [p[0] for p in everyone()] + d["retired"]:
        for year, rows in (cc.get("log") or {}).items():
            cc["log"][year] = _merged(rows or [])
    d["log_clean"] = True
    # A Hall of Famer's top tens were added up from it.
    for h in engine.hall_of_fame_inductees:
        bio = h.get("biography") or {}
        if bio.get("crew_chief"):
            cc = next((c for c in d["retired"] if c.get("name") == h.get("driver")), None)
            if cc:
                bio["top10"] = seasons_of(cc)[1]["top10"]


def _fill_log():
    """Once per league: the seasons from before the log was kept, worked out
    from his stints and the results. The chief who finished the season on a
    car gets its last races; one who was replaced, the ones before those."""
    _clean_log()
    d = data()
    if d.get("log_filled"):
        return
    start = tuple(d.get("log_from") or (engine.current_year, 10 ** 6))
    raced = {}   # {(year, team, car, driver): [race index]} before the log
    years = {int(y) for y in engine.race_winner_history} | {engine.current_year}
    for year in sorted(y for y in years if y <= start[0]):
        for at, race in sorted(_season_results(year).items()):
            if (year, at) >= start:
                break
            for r in race.get("results") or []:
                raced.setdefault((year, r.get("team"), str(r.get("number")), r.get("driver")), []).append(at)
    ended = {(int(y), r[0], r[2], str(r[3]), r[4]): r[5] for y, rows in d["seasons"].items() for r in rows or []}
    todo = []   # (written down all at once, so an error can't leave it half done)
    for cc in [p[0] for p in everyone()] + d["retired"]:
        found = {}
        now = on_car(*next(((p[1], p[2]) for p in everyone() if p[0] is cc and p[1]), (None, None)))
        for s in cc.get("stints") or []:
            where = (s["team"], str(s["car"]), s["driver"])
            logged = sum(r[4] - r[3] + 1 for rows in (cc.get("log") or {}).values() for r in rows if tuple(r[:3]) == where)
            left = s["races"] - logged
            seasons = [y for y in range(s["from"], s["to"] + 1) if raced.get((y, *where))]
            finished = {y: min(ended[(y, cc.get("id"), *where)], len(raced[(y, *where)])) for y in seasons if (y, cc.get("id"), *where) in ended}
            left -= sum(finished.values())
            for y in seasons:
                races = raced[(y, *where)]
                n = finished.get(y)
                if n is None:
                    n = max(0, min(left, len(races)))
                    left -= n
                    last = y == engine.current_year and now is cc
                    races = (races[-n:] if last else races[:n]) if n else []
                else:
                    races = races[-n:] if n else []
                found.setdefault(str(y), []).extend(_spans(where, races))
        todo.append((cc, found))
    for cc, found in todo:
        # (one who retired before the log was filled in has an empty one)
        log = cc["log"] = cc.get("log") or {}
        for y, rows in found.items():
            if rows:
                log[y] = _merged(rows + (log.get(y) or []))
    d["log_filled"] = True


def seasons_of(cc):
    """His year-by-year table, with a driver's columns (one row for each car
    and driver he had), and the totals."""
    from . import api_adapters as api
    _fill_log()
    out, total = [], {"starts": 0, "wins": 0, "top5": 0, "top10": 0, "championships": cc.get("titles") or 0}
    for year in sorted(cc.get("log") or {}, key=int):
        y, by_car = int(year), {}
        for team, car, driver, first, last in cc["log"][year]:
            by_car.setdefault((team, car, driver), []).extend(range(first, last + 1))
        results = _season_results(y)
        order = engine.standings_history.get(y) or []
        live = y == engine.current_year and not order
        for (team, car, driver), races in by_car.items():
            ran = [results[i] for i in races if i in results]
            mine = [r for race in ran for r in race.get("results") or [] if r.get("driver") == driver]
            x = api._season_extra_stats(ran, lambda r, n=driver: n if r.get("driver") == n else None, True).get(driver)
            if not x:
                continue
            wins = sum(r.get("position") == 1 for r in mine)
            starts = [i for i, race in results.items() if any(r.get("driver") == driver for r in race.get("results") or [])]
            # The driver's place in the standings is his too if he was there
            # for most of the season and the end of it.
            points, place = sum(r.get("race_points") or 0 for r in mine), None
            if x["starts"] * 2 > len(starts) and max(races) >= max(starts):
                if live:
                    rows = engine.get_current_sorted_standings(eligible_only=False, require_start=True)
                    place = next((i for i, r in enumerate(rows, start=1) if r.get("driver") == driver), None)
                    points = engine.standings.get(driver, points)
                else:
                    row = next(((i, r) for i, r in enumerate(order, start=1) if r.get("driver") == driver), None)
                    if row:
                        place, points = row[1].get("position") or row[0], row[1].get("points") or points
            number = mine[-1].get("number")
            out.append({"year": y, "team": team, "number": number, "driver": driver, "points": points, "starts": x["starts"], "wins": wins, "top5": x["top5"],
                        "number_colors": mine[-1].get("number_colors") or engine.get_historical_number_colors(number), "top10": x["top10"],
                        "stage_wins": sum(race.get(k) == driver for race in ran for k in ("stage_1_winner", "stage_2_winner", "stage_3_winner")),
                        "avg_finish": x["avg_finish"], "standings_position": place, "in_progress": live, "extra": x})
            for key, n in (("starts", x["starts"]), ("wins", wins), ("top5", x["top5"]), ("top10", x["top10"])):
                total[key] += n
    total["championships"] = sum(s.get("titles") or 0 for s in cc.get("stints") or [])
    return out, total


def of_cup_driver(name):
    """Everybody who's been this driver's crew chief in the Cup Series, in
    order, with the driver's stats for those races."""
    from . import api_adapters as api
    _fill_log()
    d, out, known = data(), [], set()
    for cc in [p[0] for p in everyone()] + d["retired"]:
        known.add(cc.get("id"))
        races = {int(y): [i for r in rows if r[2] == name for i in range(r[3], r[4] + 1)] for y, rows in (cc.get("log") or {}).items()}
        races = {y: x for y, x in races.items() if x}
        if races:
            titles = sum(s.get("titles") or 0 for s in cc.get("stints") or [] if s["driver"] == name)
            out.append(({"id": cc.get("id"), "name": cc["name"], "former_driver": has_driver_page(cc)}, races, titles))
    # Older leagues didn't keep everybody. Their seasons are still in the books.
    lost = {}
    for y, rows in d["seasons"].items():
        for r in rows or []:
            if r[4] == name and r[0] not in known:
                at = [i for i, race in sorted(_season_results(int(y)).items()) if any(x.get("driver") == name and x.get("team") == r[2] for x in race.get("results") or [])]
                row = lost.setdefault(r[0], [{"id": None, "name": r[1], "former_driver": False}, {}, 0])
                row[1][int(y)] = at[-r[5]:] if r[5] else []
                row[2] += bool(r[10])
    rows, seasons = [], {}
    for chief, races, titles in out + [tuple(x) for x in lost.values()]:
        ran = []
        for y, at in races.items():
            results = seasons.setdefault(y, _season_results(y))
            ran += [results[i] for i in at if i in results]
        x = api._season_extra_stats(ran, lambda r: name if r.get("driver") == name else None, True).get(name)
        if x:
            first = min((y, min(at)) for y, at in races.items() if at)
            rows.append({"chief": chief, "from": first[0], "to": max(y for y, at in races.items() if at), "starts": x["starts"], "wins": sum(r.get("winner") == name for r in ran),
                         "top5": x["top5"], "top10": x["top10"], "avg_finish": x["avg_finish"], "titles": titles, "_at": first})
    rows.sort(key=lambda r: r.pop("_at"))
    return rows


# --- The Hall of Fame --------------------------------------------------------

HOF_WINS = 40


def hof_candidates():
    """Retired crew chiefs with 40 Cup wins: [(name, plaque)]."""
    return [(c["name"], hof_plaque(c)) for c in data()["retired"] if (c.get("cup_wins") or 0) >= HOF_WINS]


def hof_plaque(cc):
    _rows, totals = seasons_of(cc)
    teams = []
    for s in sorted(cc.get("stints") or [], key=lambda s: s["from"]):
        if s.get("races"):
            if teams and teams[-1][0] == s["team"]:
                teams[-1][2] = max(teams[-1][2], s["to"])
            else:
                teams.append([s["team"], s["from"], s["to"]])
    return {"crew_chief": True, "teams": [[t, str(a) if a == b else f"{a}\u2013{b}"] for t, a, b in teams], "starts": 0, "wins": cc.get("cup_wins") or 0,
            "top10": totals["top10"], "titles": cc.get("titles") or 0, "accomplishments": hof_lines(cc)}


def hof_lines(cc):
    wins, titles = cc.get("cup_wins") or 0, cc.get("titles") or 0
    return ([f"{titles} NASCAR Cup Series championship{'' if titles == 1 else 's'} as a crew chief"] if titles else []) + [f"{wins} NASCAR Cup Series wins as a crew chief"]


def hof_chief(name):
    """For a Hall of Famer who was a crew chief here: who he is, his car's
    icon, and what he won. None for anyone else."""
    cc = next((c for c in data()["retired"] + [p[0] for p in everyone()] if c.get("name") == name and any(s.get("races") for s in c.get("stints") or [])), None)
    if not cc:
        return None
    rows, _t = seasons_of(cc)
    most = {}
    for r in rows:
        key = (r["team"], str(r["number"]))
        most[key] = (most.get(key, (0,))[0] + r["starts"], r["number"], r["number_colors"])
    best = max(most.values(), key=lambda x: x[0], default=(0, None, None))
    return {"id": cc.get("id"), "name": cc["name"], "former_driver": has_driver_page(cc), "number": best[1], "number_colors": best[2],
            "wins": cc.get("cup_wins") or 0, "titles": cc.get("titles") or 0, "lines": hof_lines(cc)}


# --- Between seasons ---------------------------------------------------------

def season_end():
    """The season's over: titles, and the year goes in the books."""
    year, d = engine.current_year, data()
    order = [r.get("driver") for r in engine.standings_history.get(year) or []]
    champion = (engine.season_recap_history.get(year) or {}).get("champion") or (order[0] if order else None)
    rows = []
    mine = [(engine.team["team_name"], car, cc) for car, cc in (engine.team.get("crew_chiefs") or {}).items()] if engine.player_team_exists() else []
    for team_name, car, cc in [(*k.rsplit("|", 1), c) for k, c in d["cars"].items()] + mine:
        this = [s for s in cc.get("stints") or [] if s["to"] == year and s["races"] and s["team"] == team_name]
        if not this:
            continue
        last = this[-1]
        if last["driver"] == champion and not last.get("t") == year:
            last["titles"] += 1
            last["t"] = year
            cc["titles"] = cc.get("titles", 0) + 1
        races, wins = 0, 0
        for r in engine.race_winner_history.get(year) or []:
            for i, row in enumerate((r or {}).get("results") or []):
                if row.get("driver") == last["driver"] and row.get("team") == team_name:
                    races += 1
                    wins += i == 0
        rows.append([cc.get("id"), cc["name"], team_name, car, last["driver"], min(races, last["races"]), min(wins, last["wins"]),
                     order.index(last["driver"]) + 1 if last["driver"] in order else None, cc.get("cup_wins", 0), cc.get("titles", 0), last["driver"] == champion])
    d["seasons"][str(year)] = rows
    d["trouble"] = _trouble()


def season_start():
    """The new season is set: ages, contracts, and the crew chief carousel."""
    d = data()
    year = engine.current_year
    if d.get("year") == year:
        return
    d["year"] = year
    _owners_step_down()
    rng = random.Random(f"{engine.league_rng_key()}:cccarousel:{year}")
    seats, trouble = _seats(), d.pop("trouble", {})
    out = lambda key, cc: free().append(_let_go(cc))
    where = {s["driver"]: k for k, (t, s) in seats.items()}
    going, moved = [], set()
    for key, cc in list(d["cars"].items()):
        cc["age"] = cc.get("age", 45) + 1
        cc["experience"] = cc.get("experience", 0) + 1 if "experience" in cc else None
        if cc["experience"] is None:
            cc.pop("experience")
        for k in ("setup", "strategy", "leadership"):
            if cc["age"] < 45:
                cc[k] = min(95, cc[k] + rng.choice([0, 0, 1, 1, 2]))
            elif cc["age"] > 58:
                cc[k] = max(45, cc[k] - rng.choice([0, 1, 2]))
            else:
                cc[k] = max(45, min(95, cc[k] + rng.choice([-1, 0, 0, 0, 1])))
        if not cc.pop("starts_next_season", False):
            cc["years"] = cc.get("years", 1) - 1
        team_name, number = key.rsplit("|", 1)
        if cc["age"] >= engine.CC_RETIRE_AGE or (cc["age"] >= 58 and rng.random() < 0.07 * (cc["age"] - 57)):
            d["cars"].pop(key)
            _retire(cc, year - 1)
            _log("retired", cc["name"], f"{cc['name']} retired after {engine.news_plural(cc.get('cup_wins', 0), 'Cup win')}." if cc.get("cup_wins") else f"{cc['name']} retired.", team=team_name)
            continue
        driver = (cc.get("stints") or [{}])[-1].get("driver")
        to = where.get(driver)
        if to and to != key and to.rsplit("|", 1)[0] != team_name and _full_time(seats[to][1]) and to not in moved and (cc.get("chemistry") or {}).get(driver, 0) >= 80 and rng.random() < 0.25:
            going.append((key, to, cc, driver))
            moved.add(to)
            continue
        worse = trouble.get(key, 0)
        if key not in seats or not (_full_time(seats[key][1]) or cc.get("id", "").startswith("real-")):
            d["cars"].pop(key)
            out(key, cc)
        elif worse >= 8 and rng.random() < (0.5 if cc["years"] <= 0 else 0.22) + (0.15 if worse >= 14 else 0) \
                - (0.2 if engine.crew_chief_overall(cc) > expected(seats[key][0].get("car_rating")) + 4 else 0):
            d["cars"].pop(key)
            out(key, cc)
            _log("fired", cc["name"], f"{team_name} let {cc['name']} go after a rough season with the #{number}.", team=team_name)
        elif cc["years"] <= 0:
            if rng.random() < 0.13:
                d["cars"].pop(key)
                out(key, cc)
                _log("left", cc["name"], f"{cc['name']}'s contract with {team_name} ran out and {engine.get_pronoun(cc['name'], 'subject')} left.", team=team_name)
            else:
                cc["years"] = rng.choice([2, 2, 3, 3])
                cc["salary"] = max(cc.get("salary", 0), engine.crew_chief_market_value(cc))
    for key, to, cc, driver in going:
        d["cars"].pop(key, None)
        other = d["cars"].pop(to, None)
        if other:
            out(to, other)
        t, s = seats[to]
        cc["years"] = rng.choice([2, 3])
        _stint(cc, t["name"], s.get("number"), driver)
        d["cars"][to] = cc
        _log("followed", cc["name"], f"{cc['name']} followed {driver} from {key.rsplit('|', 1)[0]} to {t['name']}.", team=t["name"])
    # Fill the open jobs, best cars first. A good team may raid a lesser one.
    empty = [k for k in seats if k not in d["cars"] and _full_time(seats[k][1])]
    rounds = 0
    while empty and rounds < 80:
        rounds += 1
        empty.sort(key=lambda k: -(seats[k][0].get("car_rating") or 0))
        key = empty.pop(0)
        t, s = seats[key]
        rating = t.get("car_rating") or 70
        best = max((engine.crew_chief_overall(c) for c in free()), default=0)
        targets = [k for k, c in d["cars"].items() if (seats[k][0].get("car_rating") or 70) <= rating - 4 and engine.crew_chief_overall(c) >= max(best - 2, expected(rating) - 4)
                   and c["stints"][-1]["races"] and k in seats]
        if targets and rng.random() < 0.4:
            old = max(targets, key=lambda k: engine.crew_chief_overall(d["cars"][k]) + rng.uniform(-4, 4))
            cc = d["cars"].pop(old)
            cc["years"] = rng.choice([2, 2, 3])
            _stint(cc, t["name"], s.get("number"), s["driver"])
            cc["salary"] = engine.crew_chief_market_value(cc)
            d["cars"][key] = cc
            empty.append(old)
            _log("hired", cc["name"], f"{t['name']} hired {cc['name']} away from {old.rsplit('|', 1)[0]} to run {s['driver']}'s #{s.get('number')}.", team=t["name"], driver=s["driver"])
            continue
        cc = _hire(key, t, s, rng)
        how = ("promoted" if cc.pop("promoted", False) else "hired")
        extra = "" if not cc.get("former_driver") or len(cc["stints"]) != 1 else \
            f" {cc['name'].split()[-1]} drove for {cc['college']} in the College Series." if cc.get("college_seasons") else f" {cc['name'].split()[-1]} ran {_starts(cc['name'])} Cup races as a driver."
        _log("driver" if extra else how, cc["name"], f"{t['name']} {how} {cc['name']} to run {s['driver']}'s #{s.get('number')}.{extra}", team=t["name"], driver=s["driver"])
    for key, cc in d["cars"].items():
        cc.pop("starts_next_season", None)
        if key in seats:
            _stint(cc, seats[key][0]["name"], seats[key][1].get("number"), seats[key][1]["driver"])
    if rng.random() < 0.8:   # one more of them is looking for his first job
        cc = _college_driver(rng)
        if cc:
            free().append(_rate(cc, rng, rng.uniform(58, 68)))
    if not engine.player_team_exists():
        pool = []
        for c in d["free"]:
            c["age"] = c.get("age", 45) + 1
            if c["age"] < 62 and rng.random() > 0.2:
                pool.append(c)
        kept = sorted(pool, key=lambda c: -engine.crew_chief_overall(c))[:KEEP_FREE]
        # Anyone who's been on a pit box stays on record.
        for c in d["free"]:
            if c not in kept and any(s.get("races") for s in c.get("stints") or []):
                _retire(c, year - 1)
        d["free"] = kept
    d["retired"] = sorted(d["retired"], key=lambda c: (-(c.get("cup_wins") or 0), -(c.get("retired_year") or 0)))[:220]


def has_driver_page(cc):
    """He raced here, so he and the driver share a page."""
    return bool(cc.get("former_driver") and any(r.get("name") == cc["name"] for r in engine.retired_drivers_history))


def _starts(name):
    r = next((r for r in engine.retired_drivers_history if r.get("name") == name), {})
    return (r.get("stats") or {}).get("starts", 0)


# --- The pages ---------------------------------------------------------------

def everyone():
    """[(crew chief, team, number, driver)]: with a team first, then free."""
    seats = _seats()
    out = [(cc, k.rsplit("|", 1)[0], seats[k][1].get("number"), seats[k][1]["driver"]) for k, cc in data()["cars"].items() if k in seats]
    if engine.player_team_exists():
        for s in engine.player_active_seats():
            cc = (engine.team.get("crew_chiefs") or {}).get(str(s.get("number")))
            if cc and not cc.get("interim"):
                out.append((cc, engine.team["team_name"], s.get("number"), s.get("driver")))
    return out + [(cc, None, None, None) for cc in free()]


def _summary(cc, team_name, number, driver, trouble=None):
    status = None
    if team_name:
        first = sum(s["races"] for s in cc.get("stints") or []) <= 36 and not cc.get("cup_wins") and len(cc.get("stints") or []) <= 1 and not str(cc.get("id")).startswith("real-") and not cc.get("experience")
        status = "Hot Seat" if (trouble or {}).get(key_of(team_name, number), 0) >= 9 and engine.current_race >= 8 else "Contract Ending" if cc.get("years", 2) <= 1 else "Rookie" if first else None
    return {"id": cc.get("id"), "name": cc["name"], "age": None if cc.get("age_unknown") else cc.get("age"), "overall": engine.crew_chief_overall(cc),
            "wins": cc.get("cup_wins", 0), "titles": cc.get("titles", 0), "team": team_name, "number": number, "driver": driver or None,
            "number_colors": engine.get_number_colors_for_driver(driver) if driver else None, "status": status, "former_driver": has_driver_page(cc)}


def page():
    ensure()
    trouble = _trouble() if engine.current_race >= 8 else {}
    people = [_summary(*p, trouble) for p in everyone()]
    leaders = sorted([{"id": p["id"], "name": p["name"], "wins": p["wins"], "titles": p["titles"], "note": p["team"] or "Free agent", "former_driver": p["former_driver"]} for p in people]
                     + [{"id": c.get("id"), "name": c["name"], "wins": c.get("cup_wins") or 0, "titles": c.get("titles") or 0, "note": f"Retired in {c['retired_year']}", "former_driver": has_driver_page(c)} for c in data()["retired"]],
                     key=lambda r: (-r["wins"], -r["titles"], r["name"]))
    return {"working": sorted((p for p in people if p["team"]), key=lambda p: (-p["overall"], p["name"])),
            "free": sorted((p for p in people if not p["team"]), key=lambda p: (-p["overall"], p["name"])),
            "leaders": [r for r in leaders if r["wins"]][:15],
            "moves": [{"year": m["y"], "text": m["text"]} for m in reversed(data()["moves"][-30:])]}


def profile(cc_id):
    found = next((p for p in everyone() if p[0].get("id") == cc_id), None)
    retired = None
    if not found:
        retired = next((c for c in data()["retired"] if c.get("id") == cc_id), None)
        if not retired:
            return None
        found = (retired, None, None, None)
    cc, team_name, number, driver = found
    home, college = _about(cc)
    _true_age(cc, (retired or {}).get("retired_year"))
    age = None if cc.get("age_unknown") else cc.get("age")
    team_data = engine.get_team_by_name(team_name) if team_name else None
    rows, totals = seasons_of(cc)
    mine = engine.player_team_exists() and team_name == engine.team.get("team_name")
    return {**_summary(*found), "setup": cc.get("setup"), "strategy": cc.get("strategy"), "leadership": cc.get("leadership"),
            "chemistry": round((cc.get("chemistry") or {}).get(driver, 0)) if driver else None, "signed_through": engine.current_year + max(0, cc.get("years", 1) - 1) if team_name else None,
            "home": home, "college": college, "born": (retired["retired_year"] if retired else engine.current_year) - age if age else None,
            "manufacturer": (team_data or {}).get("manufacturer"), "salary": cc.get("salary") if mine else None,
            "yearly_stats": rows, "totals": totals, "stages_enabled": engine.stages_enabled, "since": engine.league_start_year, "hall_of_fame": engine.get_driver_hof_class(cc["name"]), "retired": (retired or {}).get("retired_year"), "mine": mine,
            "driver_starts": _starts(cc["name"]) if cc.get("former_driver") else None, "college_seasons": cc.get("college_seasons")}


def car_of(name):
    """(number, colors) of the car a retired driver is the crew chief of now,
    or None."""
    if not any(r.get("name") == name for r in engine.retired_drivers_history):
        return None
    for cc, team_name, number, driver in everyone():
        if team_name and cc.get("former_driver") and cc.get("name") == name:
            seat = next((s for s in (engine.get_team_by_name(team_name) or {}).get("seats") or [] if str(s.get("number")) == str(number)), {})
            return number, seat.get("number_colors") or (engine.get_number_colors_for_driver(driver) if driver else engine.get_historical_number_colors(number))
    return None


def for_driver(name):
    """{"id", "name", "overall"} of this Cup driver's crew chief."""
    seat = engine.get_seat_for_driver(name)
    team_name = engine.get_driver_team_name(name)
    cc = on_car(team_name, seat.get("number")) if seat else None
    return {"id": cc.get("id"), "name": cc["name"], "overall": engine.crew_chief_overall(cc), "former_driver": has_driver_page(cc)} if cc else None
