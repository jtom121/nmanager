"""Trophy Case: collectibles (NMBeta 0.0.20.6), the game's achievements.

Each one's a keepsake for something other than winning a certain race: a
broom for a weekend sweep, a turtle for flipping. Blacked out and unnamed
until it's collected. The user's team collects its own, from the season it
was founded (a team they start always starts empty); with no team, the user
is watching, and collects from every race in the league. Any driver or team
can be looked up too.

Nothing is saved (but the trading card ones, with the cards): it's all worked out from the league's history. What each
looks like is in the app (frontend/src/trophies), by id.
"""

from . import card_sets, engine, trading_cards, trophies

END = 999                   # earned by the season, not one of its races
TRACK_TYPES = {"superspeedway", "intermediate", "short_track", "road_course", "street", "dirt_track"}
FULL_SEASON = 20            # starts that make someone a regular (oldest driver)

# (id, name, how a team gets it, how a driver does: None if it's the same, "" if it isn't for drivers)
SHELVES = (
    ("Race Day", (
        ("diecast64", "1:64 Diecast Car", "Win in an alternate paint scheme", None),
        ("diecast24", "1:24 Diecast Car", "Win in a throwback or patriotic paint scheme", None),
        ("program", "Race Program", "Win in your driver's home state or country", "Win in their home state or country"),
        ("broom", "Broom", "Sweep a race weekend", None),
        ("camera", "TV Camera", "Win in a photo finish", None),
        ("slingshot", "Slingshot", "Win with a last-lap pass", None),
        ("top", "Spinning Top", "Spin out and still win", None),
        ("stool", "Step Stool", "Win after starting 25th or worse", None),
        ("ladder", "Ladder", "Win after starting in last place", None),
        ("umbrella", "Umbrella", "Win a race affected or shortened by rain", None),
        ("lugnut", "Lucky Lugnut", "Win after taking the lead on pit road", None),
        ("bat", "Baseball Bat", "Win with a grand slam", None),
        ("scoop2", "Two Scoops", "Finish 1-2", "Win with a teammate in 2nd"),
        ("scoop3", "Three Scoops", "Finish 1-2-3", "Win with teammates in 2nd and 3rd"),
        ("sundae", "Sundae", "Finish 1-2-3-4", "Win with teammates in 2nd, 3rd and 4th"),
        ("stageflag", "Stage Flag", "Win both stages in a race", None),
        ("checkered", "Checkered Flag", "Sweep the stages and win the race", None),
        ("remote", "Remote Control", "Win after leading at least 80% of the laps", None),
        ("horseshoe", "Golden Horseshoe", "Win after leading just one lap", None),
        ("coffee", "Cup of Coffee", "Win with a part-time driver", "Win as a part-time driver"),
        ("box", "Moving Box", "Win with a driver in their first race for your team", "Win in their first race for a team"),
        ("feather", "Phoenix Feather", "Win the race after finishing last", None),
        ("photo", "Family Photo", "Finish in the top 5 of the same race as your driver's relative", "Finish in the top 5 of the same race as a relative"),
    )),
    ("Season", (
        ("sauce", "Hot Sauce", "Win three races in a row", None),
        ("hat", "Ten-Gallon Hat", "Win ten races in a season", None),
        ("firesuit", "Firesuit", "Match or break Jeff Gordon's modern era record of 13 wins in a season", None),
        ("pacifier", "Pacifier", "Have the Rookie of the Year", "Be the Rookie of the Year"),
        ("cane", "Cane", "Have the oldest driver in the Cup Series", "Be the oldest driver in the Cup Series"),
        ("egg", "Goose Egg", "Finish top 10 in points without a win", None),
        ("crackedegg", "Cracked Egg", "Win multiple races but finish outside the top 10 in points", None),
        ("tape", "Tape Measure", "Win the championship by 5 points or fewer", None),
        ("crown", "Crown", "Win the championship with a driver who's never won one", "Win their first championship"),
        ("hammer", "Hammer", "Clinch the championship before the final race", None),
        ("iron", "Iron", "Finish every race in a season", None),
        ("mail", "Fan Mail", "Have the Most Popular Driver", "Be the Most Popular Driver"),
        ("cards", "Full House", "Get every car into the Chase, with at least two", ""),
        ("ribbon", "Participation Ribbon", "Go a whole season without a top 10", None),
    )),
    ("Career", (
        ("letter", "Welcome Letter", "Finish your first Cup Series season", "Finish their first Cup Series season"),
        ("cap", "Sponsor Hat", "Win your first Cup Series race", "Win their first Cup Series race"),
        ("ticket", "Golden Ticket", "Get a driver their first Cup Series win", ""),
        ("wheel", "Steering Wheel", "Get a driver their 50th Cup Series win", "Win 50 Cup Series races"),
        ("shoe", "Baby Shoe", "Win with a driver age 20 or younger", "Win at age 20 or younger"),
        ("chair", "Rocking Chair", "Win with a driver age 45 or older", "Win at age 45 or older"),
        ("clock", "Alarm Clock", "Snap a driver's winless streak of 100 races or more", "Snap a winless streak of 100 races or more"),
        ("compass", "Compass", "Win at every type of track, dirt and street included", None),
        ("record", "Broken Record", "Win the same race three years in a row", None),
        ("passport", "Passport", "Win a race outside the United States", None),
        ("jacket", "Gold Jacket", "Have a former driver inducted into the Hall of Fame", "Be inducted into the Hall of Fame"),
    )),
    ("Odds and Ends", (
        ("shredder", "Money Shredder", "Have three or more cars crash out of the same race", ""),
        ("uturn", "U-Turn Sign", "Crash out of a race on lap one", None),
        ("caboose", "Caboose", "Finish last in a race", None),
        ("turtle", "Turtle", "Have a car flip over", "Flip over"),
        ("mitts", "Boxing Mitts", "Be involved in a post-race altercation", None),
        ("cat", "Black Cat", "Lead the most laps but don't finish", None),
        ("dress", "Bridesmaid Dress", "Finish 2nd in points", None),
        ("cone", "Cone of Shame", "Have a car disqualified in post-race inspection", "Get disqualified in post-race inspection"),
        ("magnet", "Magnet", "Have the same driver crash out three races in a row", "Crash out three races in a row"),
        ("gnome", "Garden Gnome", "Finish exactly 20th three races in a row", None),
    )),
)
# The user's own trading cards (Settings > Trading Cards on), nobody else's.
CARD_SHELF = ("Trading Cards", tuple((item, name, f"Have a trading card collection worth ${goal:,}", "") for (item, name), goal in zip(
    (("shoebox", "Shoebox"), ("binder", "Card Binder"), ("vault", "Bank Vault")), trading_cards.COLLECTION_GOALS)))
SECRET = "gnome"            # what it takes is only shown once it's collected (and the app's drawing is a plain box until then)

_seasons, _cache = {}, {"key": None, "events": [], "before": {}}


def _street(race):
    return race.get("type") == "road_course" and engine.is_street_course({"race_name": race.get("race_name") or "", "name": race.get("track")})


def _is_home(track, driver, homes):
    if driver not in homes:
        homes[driver] = (engine.get_driver_home(driver) or "").split(", ")
    where, home = str(engine.track_location(track)[0] or "").split(", "), homes[driver]
    if not home[0] or not where[0]:
        return False
    return where[-2:] == home[-2:] if where[-1] == "USA" else where[-1] == home[-1]


def _events_text(year, i):
    """The race's lap by lap as (text to search, events), unread until needed."""
    rows = engine.race_winner_history.get(year) or []
    race = (rows[i] if i < len(rows) else None) or (engine.race_history[i] if year == engine.current_year and i < len(engine.race_history or []) else None)
    return (engine.unpack_race_events(race) or {}).get("race_events") or [] if race else []


def _season(year):
    """What one season's races gave out by themselves: (events, [(race
    number, winner, team, track type, {who raced: team}, race name, more)])."""
    out, won, homes = [], [], {}
    patriotic = [tuple(sorted(c.items())) for c in engine.PATRIOTIC_NUMBER_PALETTE]
    for i, race in enumerate(trading_cards._races(year)):
        rows = (race or {}).get("results") or []
        if not rows:
            continue
        name, n = race.get("race_name") or race.get("track") or "", i + 1

        def give(item, row, others=()):
            out.append((item, year, n, (row.get("team"),), (row.get("driver"),) + tuple(others), name))

        top = rows[0]
        winner = top.get("driver")
        by_name = {r.get("driver"): r for r in rows}
        colors = top.get("number_colors") or {}
        flag = "World 600" in name and tuple(sorted((k, colors.get(k)) for k in ("bg", "border", "text"))) in patriotic
        if top.get("number_colors_throwback") or (top.get("number_colors_alt") and flag):
            give("diecast24", top)
        elif top.get("number_colors_alt"):
            give("diecast64", top)
        if race.get("track") and _is_home(race["track"], winner, homes):
            give("program", top)
        place = str(engine.track_location(race.get("track"))[0] or "") if race.get("track") else ""
        if place and place.split(", ")[-1] != "USA":
            out.append(("passport", year, n, (top.get("team"),), (winner,), f"{name}, {place}"))
        if top.get("status") == "Spin":
            give("top", top)
        start = top.get("start") or 0
        if start >= 25:
            give("stool", top)
        if start > 1 and start == max(r.get("start") or 0 for r in rows):
            give("ladder", top)
        if (race.get("weather_type") or "clear") != "clear":
            give("umbrella", top)
        laps, led = race.get("race_laps") or race.get("scheduled_laps") or 0, top.get("laps_led") or 0
        if laps and led >= 0.8 * laps:
            give("remote", top)
        if led == 1:
            give("horseshoe", top)
        if engine.is_result_part_time_open(top):
            give("coffee", top)
        mates = 1
        while mates < min(4, len(rows)) and rows[mates].get("team") == top.get("team"):
            mates += 1
        for count, item in ((2, "scoop2"), (3, "scoop3"), (4, "sundae")):
            if mates >= count:
                give(item, top, [r.get("driver") for r in rows[1:count]])
        stages = [race.get(f"stage_{k}_winner") for k in (1, 2, 3)]
        stages = [s for s in stages if s and s != "N/A"]
        if len(stages) >= 2 and len(set(stages)) == 1 and stages[0] in by_name:
            give("stageflag", by_name[stages[0]])
            if stages[0] == winner:
                give("checkered", top)
        leader = by_name.get(race.get("most_laps_led_driver"))
        if leader and engine._result_is_dnf(leader):
            give("cat", leader)
        give("caboose", rows[-1])
        crashed = {}
        for r in rows:
            if r.get("status") in ("DNF - Crash", "DNF - Flip"):
                crashed.setdefault(r.get("team"), []).append(r)
            if r.get("disqualified") or r.get("status") == "DQ":
                give("cone", r)
        for team, cars in crashed.items():
            if len(cars) >= 3 and team:
                give("shredder", cars[0], [r.get("driver") for r in cars[1:]])
        early = {r["driver"] for cars in crashed.values() for r in cars if r.get("dnf_lap") == 1}
        pit = False
        for ev in _events_text(year, i):
            text = ev.get("text") or ""
            if ev.get("lap") == 1 and "crash" in text:
                early |= {r["driver"] for cars in crashed.values() for r in cars if r["driver"] in text}
            pit = pit or "on pit road after" in text and text.startswith(f"{winner} takes the lead") or "off pit road to take the lead" in text and text.startswith(f"{winner} beats ")
        for d in sorted(early):
            give("uturn", by_name[d])
        if pit:
            give("lugnut", top)
        won.append((n, winner, top.get("team"), "street" if _street(race) else race.get("type"), {d: r.get("team") for d, r in by_name.items()}, name,
                    {"crash": {r["driver"] for cars in crashed.values() for r in cars}, "order": [r.get("driver") for r in rows[:20]], "last": rows[-1].get("driver")}))
    return out, won


def _raced(year):
    """_season(), kept for the seasons that are over."""
    if year == engine.current_year and not engine.race_winner_history.get(year):
        return _season(year)
    key = (id(engine.race_winner_history.get(year)), engine.history_revision)
    if (_seasons.get(year) or (None,))[0] != key:
        _seasons[year] = (key, _season(year))
    return _seasons[year][1]


def events():
    """Everything anyone's collected, oldest first: [(item, season, race
    number or END, teams, drivers, race name or note)]."""
    tc = trading_cards
    key = (id(engine.race_winner_history), id(engine.driver_yearly_stats), engine.current_year, engine.current_race,
           sum(1 for r in engine.race_history or [] if r), engine.history_revision, len(engine.hall_of_fame_inductees), tc.season_over(engine.current_year))
    if _cache["key"] == key:
        return _cache["events"]
    years = tc.finished_seasons()
    if engine.current_year not in years:
        years = years + [engine.current_year]
    out, total, since, streak, ages = [], {}, {}, (None, 0), {}
    before = engine.get_all_time_wins_baseline()
    pairs, crashes, twenties, last = set(), {}, {}, None
    founded = {t.get("name"): t.get("founded_year") for t in engine.teams}
    family = {name: i for i, unit in enumerate(engine.get_all_family_units()) for name in unit}
    champions = {}
    moments = tc._moments()
    here = {}
    for y in years:
        for _n, d, *_ in _raced(y)[1]:
            here[d] = here.get(d, 0) + 1
    for d, n in here.items():
        stats = engine.career_stats.get(d) or (engine.retired_record_of(d) or {}).get("stats") or {}
        total[d] = max(before.get(d) or 0, (stats.get("wins") or 0) - n)
    early = {**before, **total}
    for y in years:
        given, won = _raced(y)
        out += given
        team_in = {}
        races = tc._races(y)
        for n, d, team, _type, field, name, more in won:
            def give(item, note=name):
                out.append((item, y, n, (team,), (d,), note))

            def also(item, *names):
                out.append((item, y, n, tuple(dict.fromkeys(field.get(x) for x in names)), names, name))

            order = more["order"]
            for x, x_team in field.items():
                if (x, x_team) not in pairs:
                    pairs.add((x, x_team))
                    # (before the first race, nobody knows who's new, but on a new team)
                    if x == d and (y > years[0] or n > 1 or founded.get(x_team) == y):
                        also("box", x)
                crashes[x] = crashes.get(x, 0) + 1 if x in more["crash"] else 0
                if crashes[x] == 3:
                    also("magnet", x)
                twenties[x] = twenties.get(x, 0) + 1 if len(order) == 20 and x == order[19] else 0
                if twenties[x] == 3:
                    also("gnome", x)
            if last == d:
                also("feather", d)
            last = more["last"]
            for i, a in enumerate(order[:5]):
                for b in order[i + 1:5]:
                    if family.get(a) is not None and family.get(a) == family.get(b):
                        also("photo", a, b)
            total[d] += 1
            if total[d] == 1:
                give("ticket")
            if total[d] == 50:
                give("wheel")
            if (since.get(d) or 0) >= 100:
                give("clock", f"{name}, after {since[d]} races")
            for x in field:
                since[x] = (since.get(x) or 0) + 1
            since[d] = 0
            streak = (d, streak[1] + 1 if streak[0] == d else 1)
            if streak[1] == 3:
                give("sauce")
            if (d, y) not in ages:
                ages[(d, y)] = card_sets._age(d, y)
            age = ages[(d, y)]
            if age and age <= 20:
                give("shoe", f"{name}, age {age}")
            if age and age >= 45:
                give("chair", f"{name}, age {age}")
        for m in moments.get(y, []):
            n, kind, names = m[0], m[1], m[2]
            race = races[n - 1] if isinstance(n, int) and 0 < n <= len(races) else None
            name = (race or {}).get("race_name") or ""
            team_in = {r.get("driver"): r.get("team") for r in (race or {}).get("results") or [] if r.get("driver") in names}
            item = {"photo": "camera", "pass": "slingshot", "slam": "bat", "sweep": "broom", "flip": "turtle"}.get(kind)
            if item and names:
                out.append((item, y, n, (team_in.get(names[0]) or tc._season_row(names[0], y).get("team"),), (names[0],), name))
            elif kind == "fight":
                out.append(("mitts", y, n, tuple(team_in.get(d) for d in names), tuple(names), name))
        if tc.season_over(y):
            out += _season_end(y, races, won)
            champion, champion_team = tc._champion(y)
            if champion:
                champions.setdefault(champion, (y, champion_team))
    for d, (y, team) in champions.items():
        stats = engine.career_stats.get(d) or (engine.retired_record_of(d) or {}).get("stats") or {}
        if (stats.get("championships") or 0) <= sum(1 for x in years if tc._champion(x)[0] == d):   # (none from before the league)
            out.append(("crown", y, END, (team,), (d,), ""))
    for h in engine.hall_of_fame_inductees:
        rows = engine.driver_yearly_stats.get(h.get("driver")) or {}
        teams = dict.fromkeys(r.get("team") for _y, r in sorted(rows.items()) if r and r.get("starts") and r.get("team"))
        year = h.get("year")
        if teams and year and year >= engine.league_start_year:
            out.append(("jacket", year, END, tuple(teams), (h["driver"],), ""))
    out.sort(key=lambda x: (x[1], x[2]))
    _cache.update(key=key, events=out, before=early)
    return out


def _season_end(y, races, won):
    """What the season as a whole gave out."""
    tc, out = trading_cards, []
    ran = [r for r in races if r and r.get("results")]
    if not ran:
        return out
    rows = {d: r[y] for d, r in engine.driver_yearly_stats.items() if (r or {}).get(y)}
    row = lambda d: rows.get(d) or tc._season_row(d, y) or {}
    last_team, starts, finished = {}, {}, {}
    for race in ran:
        for r in race["results"]:
            d = r.get("driver")
            last_team[d] = r.get("team")
            starts[d] = starts.get(d, 0) + 1
            finished[d] = finished.get(d, 0) + (not engine._result_is_dnf(r) and r.get("status") != "DQ")

    def give(item, d, note=""):
        out.append((item, y, END, (last_team.get(d) or row(d).get("team"),), (d,), note))

    wins = {}
    for _n, d, *_ in won:
        wins[d] = wins.get(d, 0) + 1
    for d, n in wins.items():
        if n >= 10:
            give("hat", d, f"{n} wins")
        if n >= 13:
            give("firesuit", d, f"{n} wins")
    recap = engine.season_recap_history.get(y) or {}
    if recap.get("rookie_of_year") in starts:
        give("pacifier", recap["rookie_of_year"])
    fans = (tc._most_popular(y) or {}).get("driver")
    if fans in starts:
        give("mail", fans)
    ages = {d: card_sets._age(d, y) for d, n in starts.items() if n >= FULL_SEASON}
    oldest = max((a for a in ages.values() if a), default=0)
    for d, a in ages.items():
        if a and a == oldest:
            give("cane", d, f"Age {a}")
    place = {d: r.get("standings_position") for d, r in rows.items() if r.get("standings_position")}
    for d, p in place.items():
        if p <= 10 and not wins.get(d):
            give("egg", d, f"{engine.ordinal(p)} in points")
        if p > 10 and wins.get(d, 0) >= 2:
            give("crackedegg", d, f"{wins[d]} wins, {engine.ordinal(p)} in points")
        if p == 2:
            give("dress", d)
    order = sorted(place, key=lambda d: place[d])
    champion = tc._champion(y)[0]
    if champion and len(order) > 1:
        points = {d: rows[d].get("points") or 0 for d in order}
        rest = [d for d in order if d != champion]
        gap = points.get(champion, 0) - max(points[d] for d in rest)
        if 0 <= gap <= 5:
            give("tape", champion, f"Won by {gap} point{'' if gap == 1 else 's'}" if gap else "Won on a tiebreaker")
        final = {r.get("driver"): r.get("race_points") or 0 for r in ran[-1]["results"]}
        lead = points.get(champion, 0) - final.get(champion, 0) - max(points[d] - final.get(d, 0) for d in rest)
        if lead > max((r.get("race_points") or 0) for race in ran for r in race["results"][:3]):
            give("hammer", champion, f"{lead} points ahead going into the final race")
    for d, n in starts.items():
        if n >= len(ran) and finished[d] >= n:
            give("iron", d)
    # A team's whole season without a top 10, and a driver's.
    good = {(r.get("driver"), r.get("team")) for race in ran for r in race["results"][:10]}
    raced = {}
    for race in ran:
        for t in {r.get("team") for r in race["results"]}:
            raced[t] = raced.get(t, 0) + 1
    for t, n in raced.items():
        if t and n >= len(ran) * 0.75 and t not in {g[1] for g in good}:
            out.append(("ribbon", y, END, (t,), (), t))
    for d, n in starts.items():
        if n >= FULL_SEASON and d not in {g[0] for g in good}:
            out.append(("ribbon", y, END, (), (d,), ""))
    cars = {}
    for d, n in starts.items():
        if n >= len(ran) * 0.75:
            cars.setdefault(last_team[d], []).append(d)
    for team, names in cars.items():
        if team and len(names) >= 2 and all(row(d).get("made_chase") for d in names):
            out.append(("cards", y, END, (team,), tuple(names), ""))
    return out


# --- Whose -------------------------------------------------------------------

def _holder(driver, team):
    return trophies._holder(driver, team) or {"kind": "league", "name": "Your Collection", "mine": True}


def _collected(holder):
    """{item: [events], oldest first} for whoever's collection it is."""
    kind, names, since = holder["kind"], {holder["name"]}, 0
    if kind == "team":
        names = trophies._team_names(holder["name"])
        if holder["mine"]:
            since = (engine.get_user_team_data(engine.team) or {}).get("founded_year") or 0
    his = {"league": lambda x: x[0] != "ribbon" or x[3], "driver": lambda x: holder["name"] in x[4], "team": lambda x: names & set(x[3])}[kind]
    out = {}
    for x in events():
        if x[1] >= since and his(x):
            if kind == "driver" and x[0] in ("scoop2", "scoop3", "sundae") and x[4][0] != holder["name"]:
                continue
            out.setdefault(x[0], []).append(x)
    # The first win, first season and every type of track depend on whose they are.
    defending = {}
    first, types, years, years_raced = None, set(), trading_cards.finished_seasons(), None
    if trading_cards.season_over(engine.current_year) and engine.current_year not in years:
        years = years + [engine.current_year]
    for y in years + ([engine.current_year] if engine.current_year not in years else []):
        if y < since:
            continue
        for n, d, team, track, _field, name, more in _raced(y)[1]:
            if kind == "league" or (d == holder["name"] if kind == "driver" else team in names):
                first = first or ("cap", y, n, (team,), (d,), name)
                who = (name, d if kind == "league" else "")
                if defending.get(who, (0, 0))[0] < y:
                    old = defending.get(who, (0, 0))
                    defending[who] = (y, old[1] + 1 if old[0] == y - 1 else 1)
                    if defending[who][1] == 3:
                        out.setdefault("record", []).append(("record", y, n, (team,), (d,), name))
                if track in TRACK_TYPES and track not in types:
                    types.add(track)
                    if types == TRACK_TYPES:
                        out["compass"] = [("compass", y, n, (team,), (d,), name)]
        if years_raced is None and y in years:
            if kind == "league":
                years_raced = y
            elif kind == "driver":
                years_raced = y if ((engine.driver_yearly_stats.get(holder["name"]) or {}).get(y) or {}).get("starts") else None
            elif any(t in names for t in trading_cards._season_lineups(y)):
                years_raced = y
    earlier = _cache["before"].get(holder["name"]) or 0 if kind == "driver" else 0
    if earlier:   # (real drivers had wins already)
        first = ("cap", None, 0, (), (holder["name"],), "Before your league began")
        if earlier >= 50:
            out["wheel"] = [("wheel",) + first[1:]]
    if first:
        out["cap"] = [first]
    if years_raced:
        out["letter"] = [("letter", years_raced, END, (), (holder["name"],) if kind == "driver" else (), "")]
    return out


def _latest():
    """The newest thing there is to collect from: (season, race number)."""
    ran = sum(1 for r in trading_cards._races(engine.current_year) if r)
    if ran:
        return engine.current_year, END if trading_cards.season_over(engine.current_year) else ran
    return engine.current_year - 1, END


def _text(holder, item):
    if item[0] == "firesuit" and not engine.real_history:
        return "Win 13 races in a season"
    return item[3] if holder["kind"] == "driver" and item[3] else item[2]


CRYSTAL = ("crystalball", "Crystal Ball", "Beat every expert in a season of Pick 'Em", "")


def _shelves(holder):
    if holder.get("mine"):   # (Pick 'Em is the player's, not any team's)
        return SHELVES[:-1] + ((SHELVES[-1][0], SHELVES[-1][1] + (CRYSTAL,)),) + ((CARD_SHELF,) if trading_cards.is_on() else ())
    return SHELVES + ((CARD_SHELF,) if holder.get("mine") and trading_cards.is_on() else ())


def _with_cards(holder, have):
    if holder.get("mine"):
        won = engine.pickem_hook("seasons_won") or []
        if won:
            have[CRYSTAL[0]] = [(CRYSTAL[0], year, END, (), (), f"{points} points") for year, points in won]
    if holder.get("mine") and trading_cards.is_on():
        for item, goal in zip(CARD_SHELF[1], trading_cards.COLLECTION_GOALS):
            when = trading_cards.reached_goals().get(str(goal))
            if when:
                have[item[0]] = [(item[0], when[0], when[1], (), (), "")]
    return have


def case(driver=None, team=None):
    """The whole collection. Ones he doesn't have yet come without names."""
    holder = _holder(driver, team)
    have, latest, shelves = _with_cards(holder, _collected(holder)), _latest(), []
    for title, items in _shelves(holder):
        out = []
        for item in items:
            if holder["kind"] == "driver" and item[3] == "":
                continue
            got = have.get(item[0]) or []
            out.append({"id": item[0], "name": item[1] if got else None, "how": _text(holder, item) if got or item[0] != SECRET else "A secret", "count": len(got), "first": got[0][1] if got else None,
                        "new": bool(got) and (got[0][1] == latest[0] and (got[0][2] == latest[1] or latest[1] == END and got[0][2] == END))})
        shelves.append({"title": title, "items": out, "have": sum(1 for x in out if x["count"]), "total": len(out)})
    return {"holder": holder, "has_team": bool(trophies.my_team()), "shelves": shelves, "have": sum(s["have"] for s in shelves), "total": sum(s["total"] for s in shelves)}


MOST_SHOWN = 100


def collectible(item, driver=None, team=None):
    """One up close: every time it was collected, newest first."""
    holder = _holder(driver, team)
    known = next((x for _title, items in _shelves(holder) for x in items if x[0] == item), None)
    if not known:
        return {"id": item, "times": [], "count": 0}
    got = _with_cards(holder, _collected(holder)).get(item) or []
    return {"id": item, "count": len(got), "how": _text(holder, known) if got or item != SECRET else "A secret",
            "times": [{"year": x[1], "drivers": [d for d in x[4] if holder["kind"] != "driver" or d != holder["name"]], "note": x[5]} for x in got[::-1][:MOST_SHOWN]]}
