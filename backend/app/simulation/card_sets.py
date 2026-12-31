"""The trading cards that take a look through the whole league's history to
make (NMBeta 0.0.20.5): crown jewel sweeps, manufacturers, throwbacks, top
prospects, hometowns, families, final seasons, track kings, records,
rivals, upsets, dynasties and career journeys. See trading_cards.py.

extras() goes through the history once: {season: [(ref, race number it
could first be pulled after (END: once the season's over))]}, and what each
card says. Whether a card exists is settled the moment it happens, so one
the user has never goes away later in the season.
"""


from contextlib import contextmanager

from . import engine

KINDS = ("jewels", "maker", "throw", "prospect", "home", "fam", "final", "king", "record", "rivals", "upset", "dynasty", "journey", "patriot",
         "college", "breakout", "comeback", "track", "chief")
END = 999
KING_WINS = 4               # at one track, and more than anyone else
RIVAL_MEETINGS = 3          # fights, photo finishes, last-lap passes and title races between two drivers
HOME_WINNERS = 3            # drivers from there who've won
FINAL_STARTS = 100          # a career long enough for a final season card
JOURNEY_CARS = 4            # different cars, for a career journey card
PROSPECTS = 10
SMALL_TEAM_SEASONS = 3      # an upset: the team hasn't won in this long...
LONG_SHOT_RACES = 72        # ...or the driver in this many races

# Real records from before the league (the Records page has them too).
REAL_RECORDS = {"season": 27, "career": 200, "titles": 7, "starts": 1185, "young": 19, "old": 52}
RECORD_NAMES = {"season": "Wins in a season", "career": "Career wins", "titles": "Championships", "starts": "Career starts",
                "young": "Youngest winner", "old": "Oldest winner"}
REAL_HOLDERS = {"season": "Richard Petty", "career": "Richard Petty", "titles": "Richard Petty", "starts": "Richard Petty", "young": "Joey Logano", "old": "Harry Gant"}
# League records: best since the league began, once it's this many seasons old.
LEAGUE_RECORD_SEASONS = 10
LEAGUE_RECORDS = (("wins", "Wins in a season"), ("top5", "Top 5s in a season"), ("top10", "Top 10s in a season"), ("laps_led", "Laps led in a season"),
                  ("stage_wins", "Stage wins in a season"))

_cache = {"key": None, "by_year": {}, "info": {}, "tracks": [], "season_tracks": {}}


def _tc():
    from . import trading_cards
    return trading_cards


_held = 0


@contextmanager
def held():
    """Going through thousands of cards at once, when nothing can change in
    between: what's known about them is only checked for news the first time."""
    global _held
    extras()
    _held += 1
    try:
        yield
    finally:
        _held -= 1


def extras():
    if _held:
        return _cache
    tc = _tc()
    key = (id(engine.race_winner_history), id(engine.driver_yearly_stats), engine.current_year, engine.current_race,
           sum(1 for r in engine.race_history or [] if r), engine.history_revision, len(engine.retired_drivers_history), tc.season_over(engine.current_year),
           sum(1 for k in engine.ALL_LOWER_SERIES_KEYS for r in engine.lower_series_results_history_list(k) if r))
    if _cache["key"] != key:
        by_year, info, tracks, season_tracks_ = _build(tc)
        _cache.update(key=key, by_year=by_year, info=info, tracks=tracks, season_tracks=season_tracks_)
    return _cache


def info(ref):
    return extras()["info"].get(_tc()._key(ref)[:6]) or {}


def _build(tc):
    by_year, about = {}, {}

    def add(year, at, kind, details, **ref):
        ref = {"k": kind, "y": year, **ref}
        key = tc._key(ref)[:6]
        if key not in about:
            by_year.setdefault(year, []).append((ref, at))
            about[key] = details
        return about[key]

    now = engine.current_year
    years = tc.finished_seasons() + ([now] if now not in engine.race_winner_history or not engine.race_winner_history.get(now) else [])
    races = {y: tc._races(y) for y in years}
    team_of, canon = {}, {}

    def team(name, year):
        if (name, year) not in team_of:
            team_of[(name, year)] = tc._season_row(name, year).get("team")
        return team_of[(name, year)]

    def same_team(name):
        if name not in canon:
            canon[name] = engine.get_current_team_name_for(name) or name
        return canon[name]

    # Every Cup win in order, with what was true at the time.
    wins = [(y, i + 1, r["winner"], r) for y in years for i, r in enumerate(races[y]) if r and r.get("winner")]
    here = {}
    for _y, _r, d, _race in wins:
        here[d] = here.get(d, 0) + 1
    # (what real drivers had won before the league began, legends included)
    before = {n: w for n, w in engine.get_all_time_wins_baseline().items() if w}
    for d, n in here.items():
        total = (engine.career_stats.get(d) or (engine.retired_record_of(d) or {}).get("stats") or {}).get("wins") or 0
        before[d] = max(0, total - n)
    for d, stats in [(r.get("name"), r.get("stats")) for r in engine.retired_drivers_history] + list(engine.career_stats.items()):
        if d and d not in here and (stats or {}).get("wins"):   # (hasn't won since the league began)
            before[d] = max(before.get(d, 0), stats["wins"])
    _manufacturers(tc, add, years, races, team)
    _upsets(add, years, wins, team, same_team, before)
    _kings(add, wins)
    _records(tc, add, years, wins, before)
    _homes(add, wins, before)
    _families(tc, add, years, wins, before)
    _rivals(tc, add, years)
    _titles(tc, add, years)
    _careers(tc, add)
    _jewels(tc, add, races)
    _throwbacks(add, races)
    _patriotic(add, races)
    _college_stars(tc, add)
    _breakouts(tc, add, years, races)
    _chiefs(add)
    for y in years:
        for rank, p in enumerate(prospects(y), 1):
            add(y, 1, "prospect", {**p, "rank": rank}, d=p["name"])
    return (by_year, about, *_tracks(tc, about, years, races))


def _winner_car(race):
    number = race.get("winner_number")
    return {"number": number, "colors": race.get("winner_number_colors") or engine.get_historical_number_colors(number)}


def _manufacturers(tc, add, years, races, team):
    from . import api_adapters as api
    for y in years:
        makes, make_of = {}, {}

        def make(name):
            if name not in make_of:
                make_of[name] = api._manufacturer_for_team_year(name, y) if name else None
            return make_of[name]

        for name, drivers in tc._season_lineups(y).items():
            if make(name) and make(name) != "Unknown":
                row = makes.setdefault(make(name), {"wins": 0, "cars": 0, "teams": 0, "drivers": {}})
                row["cars"] += len(drivers)
                row["teams"] += 1
        run = [r for r in races[y] if r and r.get("winner")]
        for r in run:
            row = makes.get(make(team(r["winner"], y)))
            if row:
                row["wins"] += 1
                row["drivers"][r["winner"]] = row["drivers"].get(r["winner"], 0) + 1
        most = max((m["wins"] for m in makes.values()), default=0)
        for name, row in makes.items():
            add(y, 1, "maker", {**row, "lineup": [d for t, names in tc._season_lineups(y).items() if make(t) == name for d in names], "races": len(run), "best": row["wins"] == most > 0}, t=name)


def _own(name):
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def _upsets(add, years, wins, team, same_team, before):
    """A small team that hasn't won in years, with a driver who hasn't in
    a while either."""
    first = years[0] + SMALL_TEAM_SEASONS if years else 0
    founders = {same_team(t) for t in _tc()._season_lineups(years[0])} if years else set()
    last_team, last_driver, count = {}, {}, 0
    for y, number, d, race in wins:
        count += 1
        t = same_team(team(d, y)) if team(d, y) else None
        drought = count - last_driver[d] if d in last_driver else None
        if t and y >= first and y - last_team.get(t, -99) > SMALL_TEAM_SEASONS and (drought is None or drought >= LONG_SHOT_RACES):
            text = f"{_own(team(d, y))} first win{f' since {last_team[t]}' if t in last_team else f' since the league began in {years[0]}' if t in founders else ''}."
            text += "" if drought or before.get(d) else f" It was {_own(d)} first, too."
            add(y, number, "upset", {"text": text}, d=d, r=number)
        last_driver[d], last_team[t] = count, y


def _kings(add, wins):
    tracks = {}
    for y, number, d, race in wins:
        track = race.get("track")
        if not track:
            continue
        won = tracks.setdefault(track, {})
        won[d] = won.get(d, 0) + 1
        others = max((n for x, n in won.items() if x != d), default=0)
        if won[d] >= KING_WINS and won[d] > others:
            card = add(y, number, "king", {"track": track, "car": _winner_car(race)}, d=d, m=track)
            card.update(wins=won[d], next=others, second=next((x for x, n in won.items() if x != d and n == others), None))


def _records(tc, add, years, wins, before):
    from . import api_adapters as api
    real = engine.real_history
    best = dict(REAL_RECORDS) if real else {**{k: 0 for k in REAL_RECORDS}, "young": 99}
    best["season"] = max(best["season"], max((r["cup"][2] or 0 for y, r in engine.REAL_LIFE_CHAMPIONS.items()
                                              if r.get("cup") and engine.is_real_life_history_year(y)), default=0))
    best["career"] = max([best["career"]] + list(before.values()))
    holder, total, season, ages = {}, dict(before), {}, {}

    def broke(key, d, y, at, amount, number=0, extra=None):
        """The first time he passes the old record, not each time after."""
        better = amount < best[key] if key == "young" else amount > best[key]
        if better:
            # (Without real-life history, a record needs some years behind it.)
            if (real or y >= engine.league_start_year + LEAGUE_RECORD_SEASONS) and holder.get(key) != (d, y if key == "season" else 0) and not (key != "season" and (holder.get(key) or ("",))[0] == d):
                add(y, at, "record", {"record": RECORD_NAMES.get(key) or extra, "amount": amount, "old": best[key], "was": (holder.get(key) or (REAL_HOLDERS.get(key),))[0]}, d=d, r=number, m=key)
            best[key], holder[key] = amount, (d, y if key == "season" else 0)

    # The most wins in each crown jewel, real ones from before the league included.
    jewels = {}
    for d, by_race in engine.get_crown_jewel_wins_by_driver().items():
        for race, ys in by_race.items():
            old = [x for x in ys if engine.is_real_life_history_year(x)]
            if old:
                jewels.setdefault(race, {})[d] = len(old)
    for race, rows in _more_winners().items():
        for name, n in rows.items():
            row = jewels.setdefault(race, {})
            row[name] = max(row.get(name, 0), n)
    for race in engine.crown_jewel_race_names if not real else ():
        jewels.setdefault(race, {})
    for race, rows in jewels.items():
        if race in engine.crown_jewel_race_names:
            best[race] = max(rows.values(), default=0)
    for y, number, d, race in wins:
        total[d] = total.get(d, 0) + 1
        season[(d, y)] = season.get((d, y), 0) + 1
        broke("season", d, y, number, season[(d, y)], number)
        broke("career", d, y, number, total[d], number)
        name = race.get("race_name")
        if name in best and name not in REAL_RECORDS:
            row = jewels[name]
            row[d] = row.get(d, 0) + 1
            broke(name, d, y, number, row[d], number, f"{name} wins")
        if (d, y) not in ages:
            guess = _age(d, y)   # (the exact one's slower, and only matters near a record)
            ages[(d, y)] = api._age_in_year(d, y) if guess is None or not best["young"] + 1 < guess < best["old"] - 1 else None
        if isinstance(ages[(d, y)], int) and 14 <= ages[(d, y)] <= 75:
            broke("young", d, y, number, ages[(d, y)], number)
            broke("old", d, y, number, ages[(d, y)], number)
    titles, starts = {}, {}
    for y in years:
        champ = tc._champion(y)[0]
        if champ:
            if champ not in titles:
                stats = engine.career_stats.get(champ) or (engine.retired_record_of(champ) or {}).get("stats") or {}
                titles[champ] = max(0, (stats.get("championships") or 0) - sum(1 for x in years if tc._champion(x)[0] == champ))
            titles[champ] += 1
            broke("titles", champ, y, END, titles[champ])
    for d, rows in engine.driver_yearly_stats.items():
        stats = engine.career_stats.get(d) or (engine.retired_record_of(d) or {}).get("stats") or {}
        if (stats.get("starts") or 0) > best["starts"]:
            starts[d] = {int(y): (r or {}).get("starts") or 0 for y, r in rows.items()}
            after = (stats["starts"] or 0) - ((engine.season_stats.get(d) or {}).get("starts") or 0 if now_only(d) else 0)
            starts[d]["before"] = max(0, after - sum(starts[d].values()))
    # (Without real-life history a whole field shares it, trading it back and forth.)
    for y in years if real else ():
        for d in sorted(starts, key=lambda d: -(starts[d].get(y) or 0)):
            if starts[d].get(y):
                starts[d]["before"] += starts[d][y]
                broke("starts", d, y, END, starts[d]["before"])
    # League records.
    by_season = {}
    for d, rows in engine.driver_yearly_stats.items():
        for y, r in rows.items():
            if r:
                by_season.setdefault(int(y), []).append((d, r))
    top = {}
    for y in sorted(by_season):
        for stat, label in LEAGUE_RECORDS:
            d, amount = max(((d, r.get(stat) or 0) for d, r in by_season[y]), key=lambda x: (x[1], x[0]))
            old = top.get(stat)
            if amount and (not old or amount > old[1]):
                if old and y >= years[0] + LEAGUE_RECORD_SEASONS:
                    add(y, END, "record", {"record": label, "amount": amount, "old": old[1], "was": old[0], "old_year": old[2], "league": True}, d=d, m=f"league {stat}")
                top[stat] = (d, amount, y)


def now_only(name):
    """Whether this season's numbers aren't in his yearly ones yet."""
    return engine.current_year not in (engine.driver_yearly_stats.get(name) or {})


def _more_winners():
    from . import legend_cars
    out = {}
    for race, rows in legend_cars.MORE_WINNERS.items():
        for y, name, *_ in rows:
            if engine.is_real_life_history_year(y):
                out.setdefault(race, {})[name] = out.setdefault(race, {}).get(name, 0) + 1
    return out


def _homes(add, wins, before):
    homes, count, places = {}, {}, {}

    def home(d):
        if d not in homes:
            raced = d in engine.driver_yearly_stats or d in engine.career_stats or engine.retired_record_of(d)
            place = (engine.get_driver_home(d) if raced else engine.get_real_driver_home(d)) or ""
            homes[d] = place if place.endswith(", USA") else place.split(", ")[-1]   # (a state, or a whole country)
        return homes[d]

    for d, n in before.items():
        if n and home(d):
            places.setdefault(home(d), {})[d] = n
    for y, number, d, _race in wins:
        place = home(d)
        if not place:
            continue
        rows = places.setdefault(place, {})
        rows[d] = rows.get(d, 0) + 1
        if len(rows) >= HOME_WINNERS:
            card = add(y, number, "home", {}, t=place)
            card.update(top=sorted(rows.items(), key=lambda x: (-x[1], x[0]))[:4], wins=sum(rows.values()), winners=len(rows))


def _families(tc, add, years, wins, before):
    unit_of = {}
    for members in engine.get_all_family_units():
        seasons = {m: sorted(y for y, r in (engine.driver_yearly_stats.get(m) or {}).items() if (r or {}).get("starts")) for m in members}
        raced = sorted((m for m in members if seasons[m]), key=lambda m: (seasons[m][0], m))
        if len(raced) >= 2:
            unit = {"members": raced, "since": {m: seasons[m][0] for m in raced}, "wins": {m: before.get(m, 0) for m in raced}}
            for m in raced:
                unit_of[m] = unit
    for y, number, d, _race in wins:
        unit = unit_of.get(d)
        if not unit:
            continue
        unit["wins"][d] += 1
        members = [m for m in unit["members"] if unit["since"][m] <= y]
        if len(members) >= 2:
            card = add(y, number, "fam", {}, d=unit["members"][0])
            order = sorted(members, key=lambda m: -unit["wins"][m])[:4]
            card.update(members=[m for m in members if m in order], wins={m: unit["wins"][m] for m in members})


def family_name(members):
    lasts = [engine.get_family_last_name(m) or tcname(m) for m in members]
    if len(set(lasts)) == 1:
        last = lasts[0]
        return f"The {last[:1].upper()}{last[1:]}{'es' if last.endswith(('s', 'x', 'z', 'ch', 'sh')) else 's'}"
    return " & ".join(dict.fromkeys(lasts[:2]))


def tcname(name):
    return engine.get_driver_last_name(name) or name


def family_relation(members):
    """"Father and son", "Brothers"... for the drivers on the card."""
    female = lambda d: engine.get_driver_gender(d) == "female"
    if len(members) == 2:
        for a, b in (members, members[::-1]):
            father, sons, brothers = engine.get_driver_family_links(a)
            if b in sons:
                return f"{'Mother' if female(a) else 'Father'} and {'daughter' if female(b) else 'son'}"
            if b in brothers:
                n = female(a) + female(b)
                return ("Brothers", "Brother and sister", "Sisters")[n]
    else:
        links = engine.get_driver_family_links(members[0])[2]
        if all(m in links for m in members[1:]) and not any(female(m) for m in members):
            return f"{len(members)} brothers"
    return f"{len(members)} from one family"


def _rivals(tc, add, years):
    pairs = {}
    words = {"fight": "Fights", "photo": "Photo finishes", "pass": "Last-lap passes", "title": "1-2 in points"}
    moments = tc._moments()
    for y in years:
        meets = sorted((m[0], m[1], tuple(sorted(m[2][:2]))) for m in moments.get(y, []) if m[1] in ("fight", "photo", "pass") and len(m[2]) == 2)
        if tc.season_over(y):
            top = {(r or {}).get(y, {}).get("standings_position"): d for d, r in engine.driver_yearly_stats.items() if (r or {}).get(y, {}).get("standings_position") in (1, 2)}
            if 1 in top and 2 in top:
                meets.append((END, "title", tuple(sorted((top[1], top[2])))))
        for number, kind, pair in meets:
            row = pairs.setdefault(pair, {})
            row[kind] = row.get(kind, 0) + 1
            if sum(row.values()) >= RIVAL_MEETINGS:
                card = add(y, number, "rivals", {}, d=pair[0], m=pair[1])
                card.update(meetings=[(words[k], row[k]) for k in words if row.get(k)], total=sum(row.values()))


_heads = {}


def head_to_head(a, b, year):
    """How many times each finished ahead of the other that season."""
    tc = _tc()
    key = (a, b, year, sum(1 for r in tc._races(year) if r), engine.history_revision, id(tc._races(year)))
    if key not in _heads:
        if len(_heads) > 500:
            _heads.clear()
        score = [0, 0]
        for race in tc._races(year):
            place = {r.get("driver"): r.get("position") for r in (race or {}).get("results") or [] if r.get("driver") in (a, b)}
            if len(place) == 2 and all(place.values()):
                score[place[a] > place[b]] += 1
        _heads[key] = score
    return _heads[key]


def _titles(tc, add, years):
    """Back-to-back championships (or more), a driver's and a team's."""
    runs = {"d": [], "t": []}
    for y in years:
        champ, champ_team = tc._champion(y)
        for who, name in (("d", champ), ("t", champ_team)):
            run = runs[who]
            if not name:
                run.clear()
                continue
            if run and (run[-1][1] != name or run[-1][0] != y - 1):
                run.clear()
            run.append((y, name, champ))
            if len(run) >= 2:
                add(y, END, "dynasty", {"years": [(a, c) for a, _n, c in run]}, **{who: name})


def _careers(tc, add):
    seen = set()
    for record in engine.retired_drivers_history:
        name = record.get("name")
        if not name or name in seen or name in engine.career_stats and engine.get_driver_data(name):
            continue
        seen.add(name)
        rows = {int(y): r for y, r in (engine.driver_yearly_stats.get(name) or {}).items() if r and r.get("starts")}
        if not rows or max(rows) >= engine.current_year and not tc.season_over(engine.current_year):
            continue
        last = max(rows)
        stats = record.get("stats") or {}
        if (stats.get("starts") or 0) >= FINAL_STARTS:
            add(last, END, "final", {"stats": stats, "years": (min(rows), last)}, d=name)
        cars = []
        for y in sorted(rows):
            number, colors = rows[y].get("number"), rows[y].get("number_colors")
            if number in (None, "", "?"):
                continue
            colors = colors or engine.get_historical_number_colors(number)
            look = (str(number), tuple(str(colors.get(k)).lower() for k in ("bg", "border", "text")))
            old = next((c for c in cars if c["look"] == look), None)
            if old:
                old["seasons"] += 1
            else:
                cars.append({"look": look, "number": number, "colors": colors, "label": str(y), "team": rows[y].get("team"), "seasons": 1})
        if len(cars) >= JOURNEY_CARS:
            add(last, END, "journey", {"cars": cars, "stats": stats}, d=name)


def _jewels(tc, add, races):
    for name, by_race in engine.get_crown_jewel_wins_by_driver().items():
        status = engine.get_driver_crown_jewel_status(by_race)
        year = status.get("completed_year")
        if year not in races or status["needed"] < 2:
            continue
        firsts = sorted((min(won), race) for race, won in status["won"])[:status["needed"]]
        cars, at = [], 0
        for y, race in firsts:
            found = next(((i + 1, r) for i, r in enumerate(races.get(y) or []) if r and r.get("race_name") == race and r.get("winner") == name), None)
            if found:
                cars.append({**_winner_car(found[1]), "label": f"{race}|{y}"})
                at = found[0] if y == year else at
            else:
                cars.append({**(tc._legend_car({"k": "win", "y": y, "d": name, "m": race}) if engine.is_real_life_history_year(y) else tc._car(name, y)), "label": f"{race}|{y}"})
        order = [race for y, race in firsts if y == year]
        add(year, at or END, "jewels", {"cars": cars, "last": order[-1] if order else ""}, d=name)


def _throwbacks(add, races):
    flagged = {"Southern 500"} | {engine.get_race_display_name(r) for i, r in enumerate(engine.schedule) if engine.is_throwback_race(i)}
    for y, rows in races.items():
        for i, race in enumerate(rows):
            if not race or race.get("race_name") not in flagged:
                continue
            for r in race.get("results") or []:
                if not r.get("number_colors_throwback") or r.get("number") in (None, ""):
                    continue
                was = r.get("throwback_info") or engine.throwback_info_for(r["number"], r.get("number_colors"))
                if was and was.get("driver") and was.get("year"):
                    add(y, i + 1, "throw", {"car": {"number": r["number"], "colors": r.get("number_colors")}, "was": was["driver"], "year": was["year"],
                                            "race": race["race_name"], "place": r.get("position"), "team": r.get("team")}, d=r["driver"], r=i + 1)


# --- Patriotic paint schemes -----------------------------------------------------

PATRIOTIC_CARS = 6            # this many red, white and blue cars make it a patriotic race


def _patriotic(add, races):
    palette = {tuple(sorted(c.items())) for c in engine.PATRIOTIC_NUMBER_PALETTE}
    for y, rows in races.items():
        for i, race in enumerate(rows):
            cars = [r for r in (race or {}).get("results") or [] if r.get("driver") and r.get("number") not in (None, "")
                    and r.get("number_colors_alt") and not r.get("number_colors_throwback")
                    and tuple(sorted((k, (r.get("number_colors") or {}).get(k)) for k in ("bg", "border", "text"))) in palette]
            if len(cars) < PATRIOTIC_CARS:
                continue
            for r in cars:
                add(y, i + 1, "patriot", {"car": {"number": r["number"], "colors": r["number_colors"]}, "race": race.get("race_name") or race.get("track"),
                                          "place": r.get("position"), "team": r.get("team")}, d=r["driver"], r=i + 1)


# --- Tracks ------------------------------------------------------------------------
# A track's card isn't from any season: there's one of each, in a set of
# their own ("year" TRACKS), and its back covers everything raced there.

TRACKS = -1
CUP_TRACK_ODDS = 5           # how much likelier the season's Cup Series tracks are in its packs


def _winner_of(race):
    top = race.get("winner") or ((race.get("results") or [None])[0] or {})
    return top.get("driver") if isinstance(top, dict) else top


def _tracks(tc, about, years, races):
    """Every track raced in the league, in any series, that has an outline:
    ([refs], {season: [(ref, race number it could first be pulled after, Cup)]})."""
    from . import api_adapters as api
    rows = {t["name"]: t for t in api._track_catalog_rows()}
    archive = engine.lower_series_race_archive or {}
    seen, by_season = {}, {}

    def visit(name, y, at, cup, race, place=None):
        one = seen.setdefault(name, {"cup": [], "others": {}, "street": False, "place": place or name})
        one.update(type=race.get("type") or one.get("type"), length=race.get("track_length") or one.get("length"))
        season = by_season.setdefault(y, {})
        if name not in season:
            season[name] = (at, cup)
        return one

    for y in years:
        for i, race in enumerate(races[y], 1):
            if race and race.get("track") and race.get("winner"):
                one = visit(race["track"], y, i, True, race)
                one["cup"].append((y, race))
                one["street"] |= bool(engine.is_street_course({"name": race["track"], "race_name": race.get("race_name") or ""}))
        now = {k: engine.lower_series_results_history_list(k) for k in engine.ALL_LOWER_SERIES_KEYS} if y == engine.current_year and y not in archive else {}
        for series, list_ in (archive.get(y) or now).items():
            for race in list_ or []:
                d = _winner_of(race) if race else None
                if not d or not race.get("track"):
                    continue
                name = race["track"]
                if series == "ev" and (rows.get(name) or {}).get("type") not in ("road_course", None):
                    # At an oval, its infield road course: a card of its own.
                    course = engine.infield_course_name(name)
                    if not course:
                        continue
                    race = {**race, "track_length": engine.get_track_road_course(name).get("road_course_length"), "type": race.get("type") or "road_course"}
                    one = visit(course, y, END, False, race, name)
                else:
                    one = visit(name, y, END, False, race)
                one["others"].setdefault(series, []).append((y, d, race))
    refs = {}
    for name, one in seen.items():
        if not engine.track_outline(name):
            continue
        row, cup = rows.get(name) or {}, one["cup"]
        wins = {}
        for d in [r["winner"] for _y, r in cup] or [d for list_ in one["others"].values() for _y, d, _r in list_]:
            wins[d] = wins.get(d, 0) + 1
        winners = len(wins)
        if cup:
            for d, n in api._seed_track_wins(name).items():
                wins[d] = wins.get(d, 0) + n
        best = max(wins.values(), default=0)
        refs[name] = ref = {"k": "track", "y": TRACKS, "t": name}
        about[tc._key(ref)[:6]] = {"cup": cup, "others": one["others"], "place": one["place"], "type": "street" if row.get("street") or one["street"] else one["type"],
                                   "length": row.get("track_length") or one["length"], "winners": winners, "best": best,
                                   "leaders": sorted(d for d, n in wins.items() if n == best) if best else []}
    return [refs[n] for n in sorted(refs)], {y: [(refs[n], at, cup) for n, (at, cup) in season.items() if n in refs] for y, season in by_season.items()}


def season_tracks(year, through=0):
    """The tracks in a season's packs, its Cup Series ones several times over
    so they're likelier (through: only up to that race)."""
    tc = _tc()
    last = END if tc.season_over(year) and (not through or through >= len(tc._races(year))) else through or END - 1
    return [ref for ref, at, cup in extras()["season_tracks"].get(year, []) if at <= last for _ in range(CUP_TRACK_ODDS if cup else 1)]


# --- College stars -----------------------------------------------------------------

COLLEGE_STARS = 10           # a season's best, and its conference champions


def _college_stars(tc, add):
    key = engine.COLLEGE_KEY
    history = engine.college_def().get("history") or {}
    for y, rows in (engine.lower_series_standings_dict(key) or {}).items():
        season = history.get(str(y)) or {}
        if not isinstance(y, int) or not rows or not season.get("college_of"):   # (written down once the season's over)
            continue
        order = sorted((d for d, r in rows.items() if (r.get("starts") or 0) and r.get("number") not in (None, "")), key=lambda d: (-(rows[d].get("points") or 0), d))
        champion = season.get("champion")
        conferences = {d: c for c, d in (season.get("conference_champions") or {}).items()}
        for d in list(dict.fromkeys(([champion] if champion in rows else []) + order[:COLLEGE_STARS] + [d for d in order if d in conferences])):
            r = rows[d]
            school = season["college_of"].get(d)
            if not school:
                continue
            add(y, END, "college", {"school": school, "conference": (season.get("conference_of") or {}).get(d), "champion": d == champion,
                                    "conference_champion": d in conferences, "place": order.index(d) + 1 if d in order else None,
                                    "car": {"number": r.get("number"), "colors": r.get("number_colors")},
                                    **{k: r.get(k) or 0 for k in ("starts", "wins", "top5", "top10")}}, d=d)


CHIEFS = 12                  # at most this many a season


def _chiefs(add):
    """Crew chiefs: the champion's, and every one who won at least twice."""
    for year, rows in ((engine.cup_crew_chiefs or {}).get("seasons") or {}).items():
        good = [r for r in rows if r[10] or (r[6] or 0) >= 2]
        for r in sorted(good, key=lambda r: (not r[10], -(r[6] or 0), r[7] or 99))[:CHIEFS]:
            add(int(year), END, "chief", {"name": r[1], "team": r[2], "races": r[5], "wins": r[6], "place": r[7], "career": r[8], "titles": r[9], "champion": r[10]},
                d=r[4], m=r[1])


# --- Breakout and comeback seasons ---------------------------------------------------

BREAKOUTS, COMEBACKS = 3, 2  # at most this many a season
JUMP = 7                     # places gained in points
BREAKOUT_AGE = 30            # no older than this
FELL_FROM = 14               # a comeback: he'd finished this high before...
FELL_TO = 20                 # ...and then no better than this


def _breakouts(tc, add, years, races):
    """The biggest jumps in the standings from one full season to the next: a
    comeback if he'd been up there before, else a breakout (his best yet)."""
    finished = {}   # {driver: {year: (place, row)}}, full seasons only
    for y in years:
        run = sum(1 for r in races[y] if r)
        if not run or not tc.season_over(y):
            continue
        for names in tc._season_lineups(y).values():
            for d in names:
                row = tc._season_row(d, y)
                if row.get("standings_position") and (row.get("starts") or 0) >= 0.7 * run:
                    finished.setdefault(d, {})[y] = (row["standings_position"], row)
    found = {}
    for d, seasons in finished.items():
        for y, (place, row) in seasons.items():
            if y - 1 not in seasons:
                continue
            was, old = seasons[y - 1]
            if was - place < JUMP or (row.get("top10") or 0) <= (old.get("top10") or 0) or place > 18:
                continue
            earlier = [p for yy, (p, _r) in seasons.items() if yy < y - 1]
            best = min(earlier, default=None)
            details = {"was": was, "place": place, "gained": was - place, "old": {k: old.get(k) or 0 for k in ("wins", "top5", "top10")},
                       "new": {k: row.get(k) or 0 for k in ("wins", "top5", "top10")}}
            score = (was - place) + (40 - place) * 0.35 + 2 * (row.get("wins") or 0)
            if best is not None and best <= FELL_FROM and was >= max(FELL_TO, best + JUMP):
                peak = min((yy for yy in seasons if yy < y - 1), key=lambda yy: (seasons[yy][0], -yy))
                found.setdefault((y, "comeback"), []).append((score, d, {**details, "best": best, "best_year": peak}))
            elif (best is None or best > place) and (_age(d, y) or 99) <= BREAKOUT_AGE:
                found.setdefault((y, "breakout"), []).append((score, d, details))
    for (y, kind), rows in sorted(found.items()):
        for _score, d, details in sorted(rows, key=lambda x: (-x[0], x[1]))[:BREAKOUTS if kind == "breakout" else COMEBACKS]:
            add(y, END, kind, details, d=d)


# --- Top prospects -------------------------------------------------------------

def prospects(year):
    """The season's ten best up-and-comers, best first: this season's are
    saved off the game's own list once the season starts, and seasons from
    before that was kept go by results in the National, Truck and ARCA
    Series."""
    tc = _tc()
    saved = tc.case().setdefault("prospects", {})
    rows = saved.get(year) or saved.get(str(year))
    if rows:
        return rows
    if year == engine.current_year:
        if not any(engine.race_history or []):
            return []
        rows = _todays_prospects(tc)
        if rows:
            saved[year] = rows
        return rows
    lineup = {d for names in tc._season_lineups(year).values() for d in names}
    found = {}
    for series, worth in (("national", 1.0), ("truck", 0.6), ("arca", 0.35)):
        for name, r in ((engine.lower_series_standings_dict(series) or {}).get(year) or {}).items():
            if name in lineup or (r.get("starts") or 0) < 10:
                continue
            cup = [int(y) for y in engine.driver_yearly_stats.get(name) or {}]
            age = _age(name, year)
            if (cup and min(cup) <= year) or age is None or not 16 <= age <= 25:
                continue
            score = worth * ((r.get("wins") or 0) * 5 + (r.get("top5") or 0) * 2 + (r.get("top10") or 0))
            if score > found.get(name, (0,))[0]:
                found[name] = (score, {"name": name, "series": series, "number": r.get("number"), "colors": r.get("number_colors"), "age": age, "team": r.get("team")})
    return [p for _s, p in sorted(found.values(), key=lambda x: (-x[0], x[1]["name"]))[:PROSPECTS]]


def _age(name, year):
    record = engine.retired_record_of(name) or engine.get_driver_data(name) or engine._prospect_by_name(name) or {}
    if isinstance(record.get("birth_year"), int):
        return year - record["birth_year"]
    if isinstance(record.get("age"), int):
        return record["age"] - ((record.get("retired_year") or engine.current_year) - year)
    return None


def _todays_prospects(tc):
    out = []
    for p in engine.top_prospects_list():
        if len(out) >= PROSPECTS:
            break
        if p.get("age", 99) > 25 or engine.is_series_free_agent(p):
            continue
        for series in tc.LOWER_SERIES:
            row = tc._lower_row(p["name"], series, engine.current_year)
            if row and row.get("number") not in (None, ""):
                out.append({"name": p["name"], "series": series, "number": row["number"], "colors": row.get("number_colors"), "age": p.get("age"), "team": row.get("team") or p.get("team")})
                break
    return out
