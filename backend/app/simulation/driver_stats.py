"""Compare Drivers and Record Watch (since NMBeta 0.0.23.2). Nothing is
saved: both are worked out from the league's results and career totals
(which include real drivers' numbers from before the league)."""

from . import engine

TYPES = [("short", "Short Tracks"), ("intermediate", "Intermediates"), ("superspeedway", "Superspeedways"),
         ("road", "Road Courses"), ("dirt", "Dirt")]
MODERN = 1972
# Real single-season win totals since 1972, best first, and the longest real
# win streaks since then (four in a row, eight drivers).
MODERN_SEASON = (13, [("Richard Petty", 1975), ("Jeff Gordon", 1998)])
MODERN_STREAK = (4, "eight drivers, most recently Jimmie Johnson in 2007")
LAST_AGE = 44           # about when a career is over


def _api():
    from . import api_adapters
    return api_adapters


def _type(race):
    kind = str(race.get("type") or "")
    return "dirt" if "dirt" in kind else "road" if kind in ("road_course", "street_course") else kind if kind == "superspeedway" \
        else "short" if "short" in kind else "intermediate"


def _races():
    return [(item["year"], item.get("race") or {}) for item in engine.get_completed_race_stream()]


def _rate(part, whole, digits=1):
    return round(100 * part / whole, digits) if whole else 0


# --- Compare Drivers ---------------------------------------------------------

def _league_lines(names, races):
    """Each driver's Cup results since the league began, and how they did
    against each other."""
    blank = lambda: {"starts": 0, "wins": 0, "poles": 0, "finish": 0, "start": 0, "start_n": 0, "types": {}, "tracks": {}, "seasons": {}}
    lines = {n: blank() for n in names}
    a, b = names
    met = {"races": 0, "ahead": [0, 0], "wins": [0, 0], "from": None, "to": None}
    for year, race in races:
        spot = {}
        for i, row in enumerate(race.get("results") or [], start=1):
            name = row.get("driver")
            if name not in lines:
                continue
            spot[name] = i
            line = lines[name]
            line["starts"] += 1
            line["finish"] += i
            line["wins"] += i == 1
            if isinstance(row.get("start"), int):
                line["start"] += row["start"]
                line["start_n"] += 1
            for key, group in ((_type(race), line["types"]), (race.get("track"), line["tracks"])):
                cell = group.setdefault(key, [0, 0, 0])
                cell[0] += 1
                cell[1] += i == 1
                cell[2] += i
            line["seasons"][year] = line["seasons"].get(year, 0) + (i == 1)
        for name in names:
            lines[name]["poles"] += race.get("pole") == name
        if len(spot) == 2:
            met["races"] += 1
            met["ahead"][0 if spot[a] < spot[b] else 1] += 1
            for i, name in enumerate(names):
                met["wins"][i] += spot[name] == 1
            met["from"] = met["from"] or year
            met["to"] = year
    return lines, met


def _through_age(info, age):
    """Career numbers up to a birthday, for a driver whose whole career is
    in this league. None otherwise."""
    birth = (info.get("bio") or {}).get("birth_year")
    if not birth or (info.get("career_totals") or {}).get("pre_2026_seeded"):
        return None
    out = {k: 0 for k in ("championships", "wins", "starts", "top5", "top10", "laps_led", "stage_wins")}
    for row in info.get("yearly_stats") or []:
        if row["year"] - birth <= age:
            for key in out:
                out[key] += (row.get("standings_position") == 1 and not row.get("in_progress")) if key == "championships" else row.get(key, 0) or 0
    return out


def compare(first, second):
    api = _api()
    infos = [api.api_driver_lookup(n) for n in (first, second)]
    if not all(infos) or first == second:
        return None
    names = [i["name"] for i in infos]
    lines, met = _league_lines(names, _races())
    begin = engine.league_start_year

    def number(row, key):
        return int(row.get(key) or 0)

    totals = [i.get("career_totals") or {} for i in infos]

    def rows(data, per_season=False):
        out = []
        for label, key in (("Championships", "championships"), ("Wins", "wins"), ("Win rate", None), ("Starts", "starts"),
                           ("Top 5s", "top5"), ("Top 10s", "top10"), ("Laps led", "laps_led"), ("Stage wins", "stage_wins")):
            if key is None and per_season:
                continue
            if key is None:
                values = [_rate(number(d, "wins"), number(d, "starts")) for d in data]
                out.append({"label": label, "values": values, "suffix": "%"})
            elif per_season:
                if key not in ("starts",):
                    out.append({"label": label, "values": [round(number(d, key) * 36 / number(d, "starts"), 2 if key == "championships" else 1) if number(d, "starts") else 0 for d in data]})
            else:
                out.append({"label": label, "values": [number(d, key) for d in data]})
        return [r for r in out if any(r["values"])]

    ages = [(i.get("bio") or {}).get("age") for i in infos]
    views = [{"key": "career", "label": "Career", "rows": rows(totals)},
             {"key": "season", "label": "Per 36 Races", "rows": rows(totals, True)}]
    if all(isinstance(x, int) for x in ages):
        through = [_through_age(i, min(ages)) for i in infos]
        if all(through):
            views.append({"key": "age", "label": f"Through Age {min(ages)}", "rows": rows(through)})

    league = []
    pair = [lines[n] for n in names]
    if any(p["starts"] for p in pair):
        avg = lambda total, n: round(total / n, 1) if n else None
        league = [{"label": "Average finish", "values": [avg(p["finish"], p["starts"]) for p in pair], "low": True},
                  {"label": "Average start", "values": [avg(p["start"], p["start_n"]) for p in pair], "low": True},
                  {"label": "Poles", "values": [p["poles"] for p in pair]},
                  {"label": "Most wins in a season", "values": [max(p["seasons"].values(), default=0) for p in pair]}]
        league = [r for r in league if any(r["values"])]
    types = [{"label": label, "values": [(p["types"].get(key) or [0, 0, 0])[1] for p in pair],
              "finish": [round(c[2] / c[0], 1) if c else None for c in [p["types"].get(key) for p in pair]]}
             for key, label in TYPES if any(p["types"].get(key) for p in pair)]

    def best_tracks(line):
        cells = [(track, c) for track, c in line["tracks"].items() if c[1] or (c[0] >= 3 and c[2] / c[0] <= 12)]
        cells.sort(key=lambda t: (-t[1][1], t[1][2] / t[1][0]))
        return [{"track": t, "wins": c[1], "finish": round(c[2] / c[0], 1)} for t, c in cells[:4]]

    others = []
    by_series = [i.get("other_series_career_totals") or {} for i in infos]
    for label in dict.fromkeys(list(by_series[0]) + list(by_series[1])):
        both = [s.get(label) or {} for s in by_series]
        others.append({"series": label, "starts": [number(d, "starts") for d in both], "wins": [number(d, "wins") for d in both],
                       "titles": [number(d, "championships") for d in both]})
    from . import rivalries
    rival = rivalries.find(*names)
    drivers = []
    for i, info in enumerate(infos):
        num, colors = api._driver_badge_now(names[i])
        bio, card = info.get("bio") or {}, info.get("card") or {}
        years = [r["year"] for r in info.get("yearly_stats") or []]
        retired = any(r.get("name") == names[i] for r in engine.retired_drivers_history)
        drivers.append({"driver": names[i], "last": engine._ln(names[i]), "number": num or card.get("car_number"), "number_colors": colors or card.get("car_colors"),
                        "team": None if bio.get("team") in ("Free Agent", "N/A") else bio.get("team"),
                        "note": (f"Last raced in {max(years)}" if years else "Retired") if retired else f"Age {bio['age']}" if bio.get("age") else None})
    return {"a": drivers[0], "b": drivers[1], "views": views, "league": league, "since": begin, "types": types,
            "tracks": [best_tracks(p) for p in pair], "others": others, "met": met,
            "rivalry": {"id": rival["id"], "peak": rivalries.level(rival["peak"])} if rival and rival["peak"] >= rivalries.TENSION else None}


def suggestions():
    """Pairs to start with: the top of the standings, and the hottest rivals."""
    out = []
    order = [n for n, _p in engine.cup_standings_order()]
    if len(order) < 2 or not any(engine.race_history):
        order = [r.get("driver") for r in engine.standings_history.get(engine.current_year - 1) or []] or \
            [d["name"] for d in sorted(engine.drivers, key=lambda d: -d.get("skill", 0))]
    if len(order) > 1:
        out.append([order[0], order[1]])
    from . import rivalries
    for p in sorted((p for p in rivalries.data()["pairs"] if not p.get("end") and p["heat"] >= rivalries.TENSION), key=lambda p: -p["heat"]):
        if engine.get_seat_for_driver(p["a"]) and engine.get_seat_for_driver(p["b"]):
            out.append([p["a"], p["b"]])
            break
    wins = sorted(((s.get("wins", 0), n) for n, s in engine.career_stats.items() if engine.get_seat_for_driver(n)), reverse=True)
    if len(wins) > 1:
        out.append([wins[0][1], wins[1][1]])
    seen, keep = set(), []
    for a, b in out:
        if a and b and a != b and frozenset((a, b)) not in seen:
            seen.add(frozenset((a, b)))
            keep.append([a, b])
    return keep


# --- Record Watch ------------------------------------------------------------

def _names(names):
    names = list(names)
    if not names:
        return ""
    return engine._join_list(names) if len(names) <= 3 else f"{names[0]} and {len(names) - 1} others"


def _age(name, year=None):
    birth = (engine.get_driver_data(name) or {}).get("birth_year")
    age = engine.current_year - birth if birth else (engine.get_driver_data(name) or {}).get("age")
    return age + ((year or engine.current_year) - engine.current_year) if isinstance(age, int) else None


def _chase(name, record, have, pace, unit, holder, title, series=None):
    """One driver going after one career record."""
    need = record - have
    row = {"title": title, "driver": name, "have": have, "record": record, "holder": holder, "need": max(0, need), "series": series}
    he = engine.get_pronoun(name, "subject")
    his = engine.get_pronoun(name, "possessive")
    if need <= 0:
        alone = need < 0 or not holder or holder == name
        return {**row, "holder": "" if alone else holder, "status": "Record" if alone else "On Pace",
                "text": f"{_cap(he)} owns this one, and the number's still going up." if alone else f"{_cap(he)}'s tied for it. One more and it's {his}."}
    if pace <= 0:
        return {**row, "status": "Off Pace", "text": f"{engine.news_plural(need, unit)} away, and it's been a while since the last one."}
    years = need / pace
    age = _age(name)
    if years <= 1.05:
        return {**row, "status": "On Pace", "text": f"{engine.news_plural(need, unit)} away. {_cap(he)} could get there within a season."}
    when, at = engine.current_year + int(-(-years // 1)), None
    at = age + (when - engine.current_year) if age else None
    if at and at > 75:
        return {**row, "status": "Off Pace", "text": f"{engine.news_plural(need, unit)} away. Don't hold your breath."}
    if at and at > 60:
        return {**row, "status": "Off Pace", "text": f"{engine.news_plural(need, unit)} away. At this pace, {he}'d have to race until {he} was {at}."}
    status = "On Pace" if not at or at <= LAST_AGE else "Long Shot" if at <= LAST_AGE + 5 else "Off Pace"
    return {**row, "status": status, "text": f"{engine.news_plural(need, unit)} away. At this pace, {he} gets there in {when}" + (f", at age {at}." if at else ".")}


def _cap(text):
    return text[:1].upper() + text[1:]


def _pace(name, key):
    """How many a season lately: the last three seasons (this one counts for
    as much of it as has been run), or his career rate if that's all there is."""
    yearly = engine.driver_yearly_stats.get(name) or {}
    done = len([r for r in engine.race_history if r])
    share = done / max(1, len(engine.schedule))
    now = engine.season_stats.get(name) or {}
    years = [yearly.get(y) or yearly.get(str(y)) or {} for y in range(engine.current_year - 3, engine.current_year)]
    years = [y for y in years if y.get("starts")]
    if key == "championships":
        career = engine.career_stats.get(name) or {}
        seasons = max(1, (career.get("starts") or 0) / 36)
        return (career.get("championships") or 0) / seasons
    if len(years) + share < 1:
        career = engine.career_stats.get(name) or {}
        return (career.get(key) or 0) * 36 / max(36, career.get("starts") or 0)
    return (sum(y.get(key) or 0 for y in years) + (now.get(key) or 0)) / (len(years) + share)


def record_watch():
    api = _api()
    races = _races()
    records = api.api_all_time_records(cup_only=True)
    active = {s["driver"] for t in engine.teams if not t.get("closed") for s in t.get("seats") or []
              if s.get("driver") and (engine.is_chartered_seat(s) or s.get("open_full_time"))}
    done = len([r for r in engine.race_history if r])
    left = len(engine.schedule) - done
    career = lambda n, key: int((engine.career_stats.get(n) or {}).get(key) or 0)
    watch, broken = [], []

    def closest(key):
        return max(active, key=lambda n: (career(n, key), -(_age(n) or 99)), default=None)

    def holder(rows, key):
        top = rows[0][key]
        names = [r["driver"] for r in rows if r[key] == top]
        return top, names

    # Championships, wins and starts.
    for key, rows, title, unit in (("championships", records["most_champ_driver"], "Most championships", "title"),
                                   ("wins", records["most_wins_career"], "Most Cup Series wins", "win")):
        if not rows:   # (nobody has one yet, in a league without real-life history)
            continue
        top, names = holder(rows, key)
        name = closest(key)
        if name and career(name, key):
            watch.append(_chase(name, top, career(name, key), _pace(name, key), unit, _names([n for n in names if n != name]), title))
    starts = api.get_most_starts("cup")
    if starts:
        mine = {n: next((r["starts"] for r in starts if r["driver"] == n), career(n, "starts")) for n in active}
        name = max(mine, key=mine.get, default=None)
        if name:
            watch.append(_chase(name, starts[0]["starts"], mine[name], 36, "start", starts[0]["driver"], "Most Cup Series starts"))
    iron = api.api_misc_iron_man_streaks()
    if iron.get("active") and iron.get("all_time"):
        row, top = iron["active"][0], iron["all_time"][0]
        if row["driver"] in active:
            watch.append(_chase(row["driver"], top["races"], row["races"], len(engine.schedule), "race", top["driver"], "Most starts in a row"))

    # This season's wins, against the best season since 1972.
    real, since = engine.real_history, f" since {MODERN}" if engine.real_history else ""
    best, held = (MODERN_SEASON[0], [f"{n} ({y})" for n, y in MODERN_SEASON[1]]) if real else (0, [])
    by_season, streak_best, run = {}, (MODERN_STREAK[0], MODERN_STREAK[1], None) if real else (2, "", None), (None, 0)
    for year, race in races:
        winner = race.get("winner")
        if not winner:
            continue
        by_season[(winner, year)] = by_season.get((winner, year), 0) + 1
        run = (winner, run[1] + 1 if run[0] == winner else 1)
        if run[1] > streak_best[0] or (run[1] == streak_best[0] and streak_best[2]):
            streak_best = (run[1], f"{winner} in {year}", year)
    for (name, year), n in sorted(by_season.items(), key=lambda kv: kv[0][1]):
        if year == engine.current_year:
            continue
        if n > best:
            best, held = n, [f"{name} ({year})"]
        elif n == best:
            held.append(f"{name} ({year})")
    if done >= 8 and best:
        now = {n: w for (n, y), w in by_season.items() if y == engine.current_year}
        name = max(now, key=lambda n: now[n], default=None)
        if name and now[name] * (done + left) / done >= best * 0.6:
            have, need, on = now[name], best - now[name], round(now[name] * (done + left) / done)
            status = "Record" if need <= 0 else "On Pace" if on >= best else "Long Shot" if need <= left else "Off Pace"
            text = (f"{_cap(engine.get_pronoun(name, 'subject'))}'s {'tied it' if need == 0 else 'past it'} with {engine.news_plural(left, 'race')} to go." if need <= 0
                    else f"{engine.news_plural(need, 'win')} away with {engine.news_plural(left, 'race')} to go. On pace for {on}.")
            watch.append({"title": f"Most wins in a season{since}", "driver": name, "have": have, "record": best, "holder": _names(held), "need": max(0, need),
                          "status": status, "text": text, "series": None})
    if run[1] >= 3 and run[0] in active:
        need = streak_best[0] - run[1]
        watch.append({"title": f"Most wins in a row{since}", "driver": run[0], "have": run[1], "record": streak_best[0], "holder": streak_best[1] if need > 0 or streak_best[2] is None else "",
                      "need": max(0, need), "status": "Record" if need <= 0 else "On Pace",
                      "text": f"{engine.news_plural(need, 'more win')} ties it, starting this weekend." if need > 0 else "Nobody's stopped it yet.", "series": None})

    # Wins at one track.
    upcoming = {}
    for week, race in enumerate(engine.schedule):
        if week >= done:
            upcoming.setdefault(race.get("name"), week)
    tracks = []
    for track in dict.fromkeys(r.get("name") for r in engine.schedule):
        counts = engine._news_track_win_counts(track)
        if not counts:
            continue
        record = max(counts.values())
        name = max((n for n in counts if n in active), key=lambda n: counts[n], default=None)
        holders = sorted(n for n, c in counts.items() if c == record)
        if record < 4 or not name or counts[name] < 3 or record - counts[name] > 2:
            continue
        need, week = record - counts[name], upcoming.get(track)
        others = [h for h in holders if h != name]
        when = (" They race there this week." if week == done else f" The next race there is in {engine.news_plural(week - done, 'week')}.") if week is not None else " They'll be back there next season."
        text = (f"{engine.news_plural(need, 'win')} away." if need else "Already tied for it. One more win and it's nobody else's." if others else f"{_cap(engine.get_pronoun(name, 'subject'))} already owns it.") + when
        tracks.append({"title": f"Most {track} wins", "driver": name, "have": counts[name], "record": record, "holder": _names(others or holders) if others or need else "",
                       "need": need, "status": "Record" if need == 0 and not others else "On Pace" if need <= 1 else "Long Shot", "text": text, "series": None,
                       "_rank": (need == 0 and not others, need, 99 if week is None else week - done, -record)})
    tracks.sort(key=lambda t: t["_rank"])
    watch += [{k: v for k, v in t.items() if k != "_rank"} for t in tracks[:5]]

    # National, Truck and ARCA wins, for anyone still racing.
    racing = {p.get("name") for p in engine.prospects} | {d.get("name") for d in engine.drivers}
    for key in ("national", "truck", "arca"):
        if not engine.is_series_enabled(key):
            continue
        totals = api.get_lower_series_career_wins(key)
        name = max((n for n in totals if n in racing), key=lambda n: totals[n], default=None)
        if not name:
            continue
        top = max(totals.values())
        label = engine.LOWER_SERIES_LABELS.get(key, key)
        if totals[name] >= top * 0.35:
            recent = [w for y, rows in (engine.lower_series_win_history or {}).items() if int(y) >= engine.current_year - 3
                      for w in rows or [] if w.get("series") == key and w.get("driver") == name]
            span = max(1, min(3, engine.current_year - engine.league_start_year) + done / max(1, len(engine.schedule)))
            holders = [n for n, c in totals.items() if c == top and n != name]
            watch.append(_chase(name, top, totals[name], len(recent) / span, "win", _names(holders) if holders else "", f"Most {label} wins", label))

    order = {"Record": 0, "On Pace": 1, "Long Shot": 2, "Off Pace": 3}
    watch.sort(key=lambda w: (order[w["status"]], -(w["have"] / max(1, w["record"]))))
    seated = {}
    for w in watch:
        if w["driver"] not in seated:
            seated[w["driver"]] = api._driver_badge_now(w["driver"])
        w["number"], w["number_colors"] = seated[w["driver"]]
        w["last"] = engine._ln(w["driver"])

    # Who's next on the career wins list.
    board = [(r["driver"], r["wins"]) for r in engine.get_all_time_wins_leaderboard()]
    climbing = []
    for name in sorted(active, key=lambda n: -career(n, "wins"))[:8]:
        have = career(name, "wins")
        above = [(n, w) for n, w in board if w >= have and n != name]
        if have < 5 or not above:
            continue
        target = above[-1][1] if above[-1][1] > have else have
        rivals = [n for n, w in above if w == target]
        num, colors = api._driver_badge_now(name)
        climbing.append({"driver": name, "number": num, "number_colors": colors, "wins": have, "place": 1 + sum(1 for n, w in board if w > have),
                         "next": _names(rivals), "need": target - have + 1})
    return {"watch": watch, "climbing": climbing}
