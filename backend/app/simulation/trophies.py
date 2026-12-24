"""Trophy Case: trophies (NMBeta 0.0.20.1).

One trophy for every race on the Cup schedule, one for the championship and one
for each exhibition race that's turned on, blacked out until it's won: by
the user's team, or by whichever driver or team is being looked at. Nothing is
saved: it's all worked out from the league's race results, so a race added to
the schedule has a trophy right away, and one that's gone keeps its trophy
only for the ones who won it. What each looks like is in the app
(frontend/src/components/trophyArt.js), by race name and track.
"""

from . import engine, trading_cards


def _seasons():
    """[(year, races)], oldest first, this season's so far included."""
    return [(y, trading_cards._races(y)) for y in trading_cards.finished_seasons() + [engine.current_year]]


def _team_names(name):
    """Every name a team has raced under."""
    for t in engine.teams:
        names = [t.get("name")] + list(t.get("former_names") or [])
        if name in names:
            return set(names)
    return {name}


def my_team():
    data = engine.get_user_team_data(engine.team) if engine.team else None
    return data.get("name") if data else None


def _holder(driver, team):
    if driver:
        return {"kind": "driver", "name": driver, "mine": False}
    team = team or my_team()
    return {"kind": "team", "name": team, "mine": team == my_team()} if team else None


def _is_his(holder):
    if holder["kind"] == "driver":
        return lambda row: row.get("driver") == holder["name"]
    names = _team_names(holder["name"])
    return lambda row: row.get("team") in names


def _real_wins(holder):
    """A real driver's crown jewel wins from before the league: [(year, race)]."""
    if holder["kind"] != "driver":
        return []
    return [(r["y"], r["m"]) for r in trading_cards._legend_refs() if r["k"] == "win" and r["d"] == holder["name"]]


def _schedule():
    """The Cup schedule's races, once each: {name: (week, track, type)}."""
    out = {}
    for i, race in enumerate(engine.schedule):
        out.setdefault(engine.get_race_display_name(race), (i + 1, race.get("name"), race.get("type")))
    return out


# --- The championship and exhibition races ------------------------------------

CHAMPION = "champion"
# {trophy: (Commissioner switch or None, label)}; the 6 Hours has one for any class.
EXHIBITIONS = {
    "clash": ("clash", "The Clash"), "duel1": (None, "Duel 1"), "duel2": (None, "Duel 2"),
    "open": ("allstar", "The Open"), "allstar": ("allstar", "All-Star Race"),
    **{key: (key, engine.SPECIAL_EVENT_NAMES[key]) for key in engine.SPECIAL_EVENT_KEYS},
}


def _titles(holder):
    """His championships: [{year, driver, wins, real}], oldest first."""
    if not holder:
        return []
    mine = {holder["name"]} if holder["kind"] == "driver" else _team_names(holder["name"])
    which = 0 if holder["kind"] == "driver" else 1
    out = []
    for year, real in sorted(engine.REAL_LIFE_CHAMPIONS.items()):
        cup, owner = real.get("cup"), real.get("owner")
        if not cup or year >= engine.league_start_year or not engine.is_real_life_history_year(year):
            continue
        team = owner[1] if owner and str(owner[0]) == str(cup[0]) else None
        if (cup[1], team)[which] in mine:
            out.append({"year": year, "driver": cup[1], "wins": cup[2], "real": True})
    for year in trading_cards.finished_seasons() + [engine.current_year]:
        champion = trading_cards._champion(year)
        if champion[0] and champion[which] in mine:
            out.append({"year": year, "driver": champion[0], "wins": trading_cards._season_row(champion[0], year).get("wins") or 0})
    return out


def _exhibition_rows(holder, key):
    """His results in an exhibition: [{year, driver, place, note, won}].
    Several run drivers for teams of the event's own (Team Pink, Toyota), so a
    driver's Cup team that season counts as his team too."""
    if not holder:
        return []
    his, names = _is_his(holder), None if holder["kind"] == "driver" else _team_names(holder["name"])
    out = []
    for year in trading_cards.finished_seasons() + [engine.current_year]:
        events = [x for x in trading_cards._exhibitions(year) if x["m"].split(" ")[0] == key]
        winners = {x["d"]: x["label"].partition(", ")[2] for x in events}
        for i, row in enumerate(events[0]["rows"] if events else []):
            name = row.get("driver")
            if his(row) or (names and trading_cards._season_row(name, year).get("team") in names):
                out.append({"year": year, "driver": name, "place": row.get("position") or i + 1, "number": row.get("number"),
                            "note": f"{winners[name]} class" if winners.get(name) else "", "won": name in winners})
        seen = {row.get("driver") for row in (events[0]["rows"] if events else [])}
        for name, note in winners.items():
            if name not in seen and his({"driver": name, "team": trading_cards._season_row(name, year).get("team")}):
                out.append({"year": year, "driver": name, "place": 1, "note": f"{note} class" if note else "", "won": True})
    return out


def case(driver=None, team=None):
    """Whose case it is, and a trophy for each race with the years he won it.
    Crown jewels first, then the schedule's order, then won races that aren't
    on the schedule anymore."""
    holder, wins, tracks = _holder(driver, team), {}, {}
    if holder:
        his = _is_his(holder)
        for year, name in _real_wins(holder):
            wins.setdefault(name, []).append(year)
        for year, races in _seasons():
            for race in races:
                top = ((race or {}).get("results") or [None])[0]
                if top and his(top):
                    name = race.get("race_name") or race.get("track")
                    wins.setdefault(name, []).append(year)
                    tracks[name] = race.get("track")
    now = _schedule()

    def row(name, track, current):
        return {"race": name, "track": track, "crown": engine.is_crown_jewel_race(name), "current": current, "years": sorted(wins.get(name, []))}

    races = [row(name, track, True) for name, (_week, track, _type) in now.items()]
    races.sort(key=lambda r: not r["crown"])
    past = [row(name, tracks.get(name), False) for name in wins if name not in now]
    past.sort(key=lambda r: (-r["years"][-1], r["race"]))
    for r in races + past:
        r["id"] = r["race"]
    title = {"id": CHAMPION, "race": engine.series_trophy_name("cup"), "years": [t["year"] for t in _titles(holder)], "current": True}
    shows = []
    for key, (switch, label) in EXHIBITIONS.items():
        years = sorted({x["year"] for x in _exhibition_rows(holder, key) if x["won"]})
        on = switch is None or engine.exhibition_enabled(switch)
        if on or years:
            shows.append({"id": f"exhibition {key}", "race": label, "years": years, "current": on})
    return {"champion": title, "exhibitions": shows, "holder": holder, "has_team": bool(my_team()), "races": races + past, "won": sum(1 for r in races if r["years"]), "total": len(races),
            "wins": sum(len(y) for y in wins.values())}


def trophy(race, driver=None, team=None):
    """One trophy up close: each win, or how close he's come, and when the
    race is run next."""
    if race == CHAMPION:
        return _title_trophy(_holder(driver, team))
    if race.startswith("exhibition "):
        return _exhibition_trophy(_holder(driver, team), race.partition(" ")[2])
    holder, wins, best, starts = _holder(driver, team), [], None, 0
    if holder:
        his = _is_his(holder)
        wins = [{"year": year, "driver": None, "real": True} for year, name in _real_wins(holder) if name == race]
        for year, races in _seasons():
            for r in races:
                if not r or (r.get("race_name") or r.get("track")) != race:
                    continue
                rows = r.get("results") or []
                for i, row in enumerate(rows):
                    if not his(row):
                        continue
                    starts += 1
                    place = row.get("position") or i + 1
                    if i == 0:
                        wins.append({"year": year, "driver": row.get("driver"), "number": row.get("number"),
                                     "number_colors": row.get("number_colors") or engine.get_historical_number_colors(row.get("number")),
                                     "start": row.get("start"), "laps_led": row.get("laps_led") or 0})
                    if best is None or place < best["place"]:
                        best = {"place": place, "year": year, "driver": row.get("driver")}
    wins.sort(key=lambda w: -w["year"])
    week = _schedule().get(race, (None,))[0]
    following = None
    if week:
        following = {"week": week, "year": engine.current_year if week > engine.current_race else engine.current_year + 1}
    return {"race": race, "holder": holder, "wins": wins, "best": best, "starts": starts, "next": following}


def _title_trophy(holder):
    """The championship: each title, or the best finish in the points."""
    best = None
    if holder:
        his = _is_his(holder)
        for name, years in ({holder["name"]: engine.driver_yearly_stats.get(holder["name"])} if holder["kind"] == "driver" else engine.driver_yearly_stats).items():
            for year, row in (years or {}).items():
                place = (row or {}).get("standings_position")
                if place and his({"driver": name, "team": row.get("team")}) and (best is None or (place, year) < (best["place"], best["year"])):
                    best = {"place": place, "year": year, "driver": name}
    return {"race": engine.series_trophy_name("cup"), "holder": holder, "wins": _titles(holder)[::-1], "best": best, "next": None}


def _exhibition_trophy(holder, key):
    rows = _exhibition_rows(holder, key)
    best = min(rows, key=lambda x: (x["place"], x["year"]), default=None)
    return {"race": EXHIBITIONS[key][1], "holder": holder, "wins": [x for x in rows if x["won"]][::-1], "best": best, "next": None}


def holders():
    """Everyone with a trophy case, for the search: [{kind, name, note}]."""
    out, seen = [], set()

    def add(kind, name, note):
        if name and (kind, name) not in seen:
            seen.add((kind, name))
            out.append({"kind": kind, "name": name, "note": note})

    for t in engine.teams:
        drivers = [s.get("driver") for s in t.get("seats") or []]
        if any(drivers) or t.get("name") == my_team():
            add("team", t.get("name"), "Your team" if t.get("name") == my_team() else "Team")
        for s in t.get("seats") or []:
            if s.get("driver") and s["driver"] not in ("Open Seat", "None", "TBD"):
                add("driver", s["driver"], f"Driver, #{s.get('number')}")
    raced = {name for name, years in engine.driver_yearly_stats.items() if any((r or {}).get("starts") for r in (years or {}).values())}
    for d in engine.drivers:
        if d.get("name") in raced:
            add("driver", d["name"], "Driver")
    for name in sorted(raced):
        gone = (engine.retired_record_of(name) or {}).get("retired_year")
        add("driver", name, f"Driver, retired {gone}" if gone else "Former driver")
    known = {n for t in engine.teams for n in [t.get("name")] + list(t.get("former_names") or [])}
    for _year, races in _seasons():
        for race in races:
            for row in ((race or {}).get("results") or [])[:1]:
                if row.get("team") and row["team"] not in known and row["team"] not in ("N/A", "Free Agent"):
                    add("team", row["team"], "Former team")
    for t in engine.teams:
        add("team", t.get("name"), "Team")
    for r in trading_cards._legend_refs():
        if r["k"] == "win":
            add("driver", r["d"], "NASCAR legend")
    return out
