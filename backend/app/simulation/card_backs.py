"""Fills the back of a trading card with stats.

Each kind of card starts with its own few lines (trading_cards.card_detail);
this adds more, closest to the card's subject first, until the back is full:
the race it's from, that season, then the driver's career through it. Only
numbers the game really has: anything it doesn't know is left out.
"""

import re

from . import engine

FULL = 12                    # lines on a back, with nothing written under them
_LINE = 46                   # about how many letters of that writing fit on a line


def _tc():
    from . import trading_cards
    return trading_cards


def _whole(n):
    return f"{int(n or 0):,}"


def _share(n, of):
    return f"{100 * n / of:.1f}%"


def _titles(name, year):
    return sum(1 for y, r in engine.season_recap_history.items() if (r or {}).get("champion") == name and int(y) > year)


def career(name, year):
    """His Cup career totals through that season, real ones from before the
    league included."""
    stats = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
    if not stats:
        return {}
    later = [_tc()._season_row(name, y) for y in range(year + 1, engine.current_year + 1)]
    out = {k: max(0, (stats.get(k) or 0) - sum(r.get(k) or 0 for r in later)) for k in ("starts", "wins", "top5", "top10", "laps_led")}
    out["championships"] = max(0, (stats.get("championships") or 0) - _titles(name, year))
    return out


def _career_lines(name, year, rates=False):
    c = career(name, year)
    if not c or not c["starts"]:
        return []
    out = [("Career wins", _whole(c["wins"])), ("Championships", c["championships"]), ("Career starts", _whole(c["starts"])), ("Career top 5s", _whole(c["top5"])),
           ("Career top 10s", _whole(c["top10"])), ("Career laps led", _whole(c["laps_led"]))]
    return out + (_rates(c) if rates else [])


def _rates(c):
    n = c.get("starts") or 0
    if not n:
        return []
    return [("Win rate", _share(c.get("wins") or 0, n))] + ([("Top 5 rate", _share(c["top5"], n))] if c.get("top5") else []) + \
        ([("Top 10 rate", _share(c["top10"], n))] if c.get("top10") else [])


def _season_lines(name, year):
    tc = _tc()
    row = tc._season_row(name, year)
    if not row.get("starts"):
        return []
    out = [("Season wins", row.get("wins") or 0), ("Season top 5s", row.get("top5") or 0), ("Season top 10s", row.get("top10") or 0),
           ("Season laps led", _whole(row.get("laps_led")))]
    if row.get("standings_position") and tc.season_over(year):
        out.insert(0, ("Points finish", tc._ordinal(row["standings_position"])))
    if row.get("avg_finish"):
        out.append(("Average finish", f"{row['avg_finish']:.1f}"))
    return out + [("Season starts", row["starts"])]


def _race_lines(year, number, name=None):
    """The race: how he did, then the rest of it."""
    tc = _tc()
    race = tc._race(year, number) or {}
    if not race:
        return []
    me = tc._race_car(race, name)[1] or {} if name else {}
    out = [("Track", race.get("track"))]
    if me:
        out += [("Started", tc._ordinal(me["start"]) if me.get("start") else None), ("Finished", tc._ordinal(me["position"]) if me.get("position") else None),
                ("Laps led", me.get("laps_led") or 0)]
    laps, miles = race.get("race_laps") or race.get("scheduled_laps"), race.get("track_length")
    order = [r.get("driver") for r in race.get("results") or []]
    out += [("Winner", race.get("winner") if race.get("winner") != name else None), ("Second place", order[1] if len(order) > 1 else None),
            ("Third place", order[2] if len(order) > 2 else None), ("Pole", race.get("pole") if race.get("pole") not in ("N/A", "") else None),
            ("Laps", laps), ("Distance", f"{laps * miles:.0f} miles" if laps and miles else None), ("Lead changes", race.get("lead_changes")),
            ("Cautions", race.get("caution_count")), ("Most laps led", race.get("most_laps_led_driver"))]
    return out


def _bio_lines(name, year):
    from . import card_sets
    age = card_sets._age(name, year)
    return [("Age", age if age and 14 <= age <= 90 else None), ("From", engine.get_driver_home(name) or None)]


def _team_of(name, year):
    return [("Team", _tc()._season_row(name, year).get("team"))]


def _lower_lines(name, series, year):
    """More of his season in that series, and all he'd done there."""
    row = _tc()._lower_row(name, series, year)
    past = [r[name] for y, r in (engine.lower_series_standings_dict(series) or {}).items() if isinstance(y, int) and y <= year and name in r]
    total = lambda k: sum(r.get(k) or 0 for r in past)
    average = row["finish_total"] / row["finish_starts"] if row.get("finish_total") and row.get("finish_starts") else None
    return [("Top 5s", row.get("top5") or 0), ("Points", _whole(row.get("points"))), ("Average finish", f"{average:.1f}" if average else None),
            ("Poles", row.get("poles")), ("Stage wins", row.get("stage_wins"))], \
        [("Seasons in series", len(past)), ("Series wins", total("wins")), ("Series starts", total("starts")), ("Series top 10s", total("top10")),
         ("Series top 5s", total("top5")), ("Manufacturer", row.get("make"))]


def _sweep_lines(name, year):
    out = []
    for series in _tc().LOWER_SERIES:
        row = _tc()._lower_row(name, series, year)
        if row.get("starts"):
            label = {"arca": "ARCA"}.get(series, series.title())
            out.append([(f"{label} {what}", row.get(k) or 0) for what, k in (("wins", "wins"), ("starts", "starts"), ("top 5s", "top5"), ("top 10s", "top10"), ("poles", "poles"))])
    return [line for lines in out for line in lines] + _bio_lines(name, year)


def _team_lines(team, year):
    tc = _tc()
    rows = [tc._season_row(d, year) for d in tc._season_lineups(year).get(team, [])]
    total = lambda k: sum(r.get(k) or 0 for r in rows)
    places = [r["standings_position"] for r in rows if r.get("standings_position")]
    data = next((t for t in engine.teams if t.get("name") == team), {})
    return [("Wins", total("wins")), ("Top 5s", total("top5")), ("Top 10s", total("top10")), ("Laps led", _whole(total("laps_led"))),
            ("Best points finish", tc._ordinal(min(places)) if places and tc.season_over(year) else None), ("Starts", total("starts")),
            ("Stage wins", total("stage_wins")), ("Average finish", f"{sum(r['avg_finish'] for r in rows) / len(rows):.1f}" if rows and all(r.get("avg_finish") for r in rows) else None),
            (f"Wins since {engine.league_start_year}", sum(tc._season_row(d, y).get("wins") or 0 for y in range(engine.league_start_year, year + 1)
                                                         for d in tc._season_lineups(y).get(team, []))), ("Founded", data.get("founded_year"))]


def _names_lines(names, year):
    """A group's drivers added together, then each one's own."""
    each = [(d, c) for d in names for c in [career(d, year)] if c]
    total = lambda k: sum(c[k] for _d, c in each)
    out = [("Combined wins", _whole(total("wins"))), ("Championships", total("championships")), ("Combined starts", _whole(total("starts"))),
           ("Combined top 5s", _whole(total("top5"))), ("Combined top 10s", _whole(total("top10"))), ("Combined laps led", _whole(total("laps_led")))]
    last = _tc()._last
    lasts = [last(d) for d, _c in each]
    short = lambda d: d if lasts.count(last(d)) > 1 else _tc()._start(last(d))
    return out + [[(f"{short(d)} {what}", _whole(c[k])) for d, c in each] for what, k in (("starts", "starts"), ("top 10s", "top10"))]


def _track_lines(name, track, year):
    rows, years = [], []
    for y in range(engine.league_start_year, year + 1):
        for race in _tc()._races(y):
            if race and race.get("track") == track:
                me = next((r for r in race.get("results") or [] if r.get("driver") == name), None)
                if me:
                    rows.append(me)
                if race.get("winner") == name:
                    years.append(y)
    first = [("First win there", years[0]), ("Latest win there", years[-1])] if len(set(years)) > 1 else []
    if not rows:
        return first
    done = [r["position"] for r in rows if r.get("position")]
    return first + [("Starts there", len(rows)), ("Top 5s there", sum(p <= 5 for p in done)), ("Top 10s there", sum(p <= 10 for p in done)),
                    ("Laps led there", _whole(sum(r.get("laps_led") or 0 for r in rows)))]


# --- Legends: what's really on record ---------------------------------------------

_real = {"key": None}


def _real_races():
    """{race: {year: winner}} of the big races before the league."""
    tc = _tc()
    refs = tc._legend_refs()
    if _real["key"] != id(refs):
        races = {}
        for r in refs:
            if r["k"] == "win":
                races.setdefault(r["m"], {})[r["y"]] = r["d"]
        _real.update(key=id(refs), races=races)
    return _real["races"]


def _years(years):
    """"1986, 1992, 1993", or just "86, 90, 91, 93" for more than three."""
    return ", ".join(str(y) if len(years) < 4 else f"{y % 100:02d}" for y in years)


def _legend_lines(ref):
    tc, name, year, kind = _tc(), ref["d"], ref["y"], ref["k"]
    races = _real_races()
    mine = [(f"{race} wins", sorted(y for y, d in won.items() if d == name)) for race, won in races.items()]
    big = [(label, _years(years)) for label, years in sorted(mine, key=lambda m: (-len(m[1]), m[0])) if years]
    big = [(label if "," in v else label[:-1], v) for label, v in big]
    champion = lambda y: ((engine.REAL_LIFE_CHAMPIONS.get(y) or {}).get("cup") or (None, None))[1]
    titles = sorted(y for y in engine.REAL_LIFE_CHAMPIONS if champion(y) == name and y < engine.league_start_year)
    ran = [(re.sub(r"\s+", " ", team), when) for team, when in tc._legend_bio(name).get("teams") or []]
    around = []
    if kind == "win":
        won = races.get(ref.get("m")) or {}
        around = [(f"{y} winner", won.get(y)) for y in (year - 1, year + 1)]
    elif kind == "champ":
        around = [(f"{y} champion", champion(y)) for y in (year - 1, year + 1)]
    elif kind == "mpd":
        voted = {y: d for y, d in engine.mpd_award_years().items() if y < engine.league_start_year}
        around = [(f"{y} winner", voted.get(y)) for y in (year - 1, year + 1)]
    season = [(f"{year} champion", champion(year) if kind != "champ" else None)] + \
        [(f"{year} {race}", won.get(year) if race != ref.get("m") else None) for race, won in races.items()] if kind != "hof" else []
    total = tc._legend_totals(name)
    known = {**total, "top5": 0} if name not in tc.legend_cars.CAREER_WINS and total["starts"] >= total["wins"] else {}
    title_line = [("Title" if len(titles) == 1 else "Titles", _years(titles))] if titles else []
    return title_line + big[:4] + around + _rates(known) + season + big[4:] + ran


# --- All of it ----------------------------------------------------------------------

# Lines that say the same thing under another name.
_SAME = {"Season wins": "Wins", "Season top 5s": "Top 5s", "Season top 10s": "Top 10s", "Season laps led": "Laps led", "Season starts": "Starts",
         "Points finish": "In points", "Finished": "Position"}
_SEASON_KINDS = ("base", "champ", "lower", "lchamp", "college", "prospect", "breakout", "comeback")


def _track_card_lines(about):
    """Everything raced there since the league began: the Cup Series' races,
    or the other series' at a track it doesn't go to."""
    since, cup = engine.league_start_year, [r for _y, r in about["cup"]]
    series = [(engine.get_series_name(k), list_) for k, list_ in about["others"].items()]
    field = cup or [r for _n, list_ in series for _y, _d, r in list_]
    average = lambda k: (lambda v: f"{sum(v) / len(v):.1f}" if v else None)([r[k] for r in field if isinstance(r.get(k), (int, float))])
    out = [(f"{'Cup races' if cup else 'Races'} since {since}", len(field)), ("Different winners", about["winners"])]
    if cup:
        poles = {}
        for r in cup:
            if r.get("pole") not in (None, "", "N/A"):
                poles[r["pole"]] = poles.get(r["pole"], 0) + 1
        best = max(poles.values(), default=0)
        top = [d for d, n in poles.items() if n == best]
        year, last = about["cup"][-1]
        out += [(f"Cup winner, {year}", last["winner"]), ("Most poles", f"{top[0]}, {best}" if len(top) == 1 else None),
                ("Won from the pole", sum(1 for r in cup if r.get("pole") == r["winner"]))]
    out += [("Average lead changes", average("lead_changes")), ("Average cautions", average("caution_count"))]
    if len(field) > 1:
        out += [("Most lead changes", max((r.get("lead_changes") or 0 for r in field), default=0) or None),
                ("Most cautions", max((r.get("caution_count") or 0 for r in field), default=0) or None)]
    out += [(f"{n.replace(' Series', '')} winner, {list_[-1][0]}", list_[-1][1]) for n, list_ in series]
    r = field[-1]
    laps, miles = r.get("race_laps") or r.get("scheduled_laps"), r.get("track_length") or about.get("length")
    return out + [("Laps", laps), ("Distance", f"{laps * miles:.0f} miles" if laps and miles else None), ("Latest pole winner", r.get("pole") if r.get("pole") not in ("N/A", "") else None),
                  ("Second place last time", next((x.get("driver") for x in (r.get("results") or [])[1:2] if x), None))]


def _more(ref, about):
    tc = _tc()
    kind, year, name = ref["k"], ref["y"], ref.get("d")
    if tc.is_legend(ref):
        return _legend_lines(ref)
    if kind == "team":
        return _team_lines(ref["t"], year)
    if kind in ("lower", "lchamp", "prospect", "college"):
        series = engine.COLLEGE_KEY if kind == "college" else about["series"] if kind == "prospect" else ref["m"]
        season, before = _lower_lines(name, series, year)
        return season + _bio_lines(name, year)[:1] + before + _bio_lines(name, year)[1:]
    if kind == "maker":
        rows = {d: tc._season_row(d, year) for d in about["lineup"]}
        total = lambda k: sum(r.get(k) or 0 for r in rows.values())
        places = sorted((r["standings_position"], d) for d, r in rows.items() if r.get("standings_position"))
        champ, _team = tc._champion(year) if tc.season_over(year) else (None, None)
        return [("Win share", _share(about["wins"], about["races"]) if about.get("races") else None), ("Top 5s", total("top5")), ("Top 10s", total("top10")),
                ("Laps led", _whole(total("laps_led"))), ("Best driver", places[0][1] if places and tc.season_over(year) else None),
                ("Best points finish", tc._ordinal(places[0][0]) if places and tc.season_over(year) else None), ("Stage wins", total("stage_wins")),
                ("Different winners", len(about["drivers"])), ("Cup champion", champ)]
    if kind == "chief":   # (say whose numbers they are)
        row = tc._season_row(name, year)
        return [(f"{tc._start(tc._last(name))} {label}", row.get(k)) for label, k in (("top 5s", "top5"), ("top 10s", "top10"), ("stage wins", "stage_wins"))] + \
            [(f"{tc._start(tc._last(name))} laps led", _whole(row.get("laps_led") or 0))]
    if kind == "track":
        return _track_card_lines(about)
    if kind == "home":
        return [("Total wins", _whole(about["wins"]))] + _names_lines([d for d, _n in about["top"]], year)[1:]
    if kind == "fam":
        return _names_lines(about["members"], year)
    if kind == "rivals":
        pair, out = (name, ref["m"]), []
        for what, k in (("points", "standings_position"), ("wins", "wins"), ("top 10s", "top10")):
            out.append([(f"{tc._start(tc._last(d))} {year} {what}", (tc._ordinal(v) if k == "standings_position" else v) if v is not None else None)
                        for d in pair for v in [tc._season_row(d, year).get(k)]])
        return out + [[(f"{tc._start(tc._last(d))} career {what}", _whole(career(d, year).get(k))) for d in pair] for what, k in (("wins", "wins"), ("starts", "starts"))]
    if kind == "dynasty":
        if not ref.get("t"):
            return _season_lines(name, year) + _career_lines(name, year)
        return [[(f"{y} wins", sum(tc._season_row(d, y).get("wins") or 0 for d in tc._season_lineups(y).get(ref["t"], []))) for y, _c in about["years"][-7:]]] + \
            [(f"{year} {label[0].lower()}{label[1:]}", v) for label, v in _team_lines(ref["t"], year)[1:5]] + _team_lines(ref["t"], year)[-1:]
    if kind in ("hof", "final"):
        c = career(name, year)
        years = sorted(int(y) for y in engine.driver_yearly_stats.get(name) or {} if int(y) <= year)
        best = max(((tc._season_row(name, y).get("wins") or 0, y) for y in years), default=(0, 0))
        return _rates(c) + ([("Laps led per start", f"{c['laps_led'] / c['starts']:.1f}")] if c and c["starts"] else []) + \
            [("Last season", years[-1] if years else None), ("Last team", tc._season_row(name, years[-1]).get("team") if years else None),
             ("Most wins here", f"{best[0]} in {best[1]}" if best[0] else None)] + _bio_lines(name, year)
    if kind == "jewels":
        return _career_lines(name, year, True) + _season_lines(name, year)
    if kind == "king":
        return _track_lines(name, about["track"], year) + _career_lines(name, year)
    if kind == "journey":
        return _career_lines(name, year, True) + _bio_lines(name, year)
    if kind == "moment":
        names = (tc._moment(ref) or (0, 0, [name]))[2]
        if len(names) > 1:   # (say whose numbers they are)
            race, field = _race_lines(year, ref["r"]), tc._race(year, ref["r"]) or {}
            each = [(d, tc._race_car(field, d)[1] or {}) for d in names[:2]]
            own = [[(f"{tc._start(tc._last(d))} {what}", (me.get(k) or 0) if k == "laps_led" else tc._ordinal(me[k]) if me.get(k) else None) for d, me in each]
                   for what, k in (("started", "start"), ("finished", "position"), ("laps led", "laps_led"))]
            if ref["m"].startswith("one_two"):
                own, race = [own[0], own[2]], [(a, b) for a, b in race if a not in ("Winner", "Second place") and (a, ref["m"]) != ("Third place", "one_two_three")]
            return race[:1] + own + race[1:]
    race = []
    if ref.get("r"):
        race = _race_lines(year, ref["r"], name)
        if kind == "moment" and ref["m"] == "sweep":
            return _sweep_lines(name, year)   # (it was in other series)
    elif kind == "throw":
        number = next((i for i, r in enumerate(tc._races(year), 1) if r and r.get("race_name") == about.get("race")), 0)
        race = _race_lines(year, number, name)
    if kind in ("win", "moment"):
        return race + _career_lines(name, year) + _season_lines(name, year)
    if kind in ("base", "champ", "breakout", "comeback"):
        row = tc._season_row(name, year)
        season = _season_lines(name, year)
        return (_team_of(name, year) if kind in ("breakout", "comeback") else []) + [("Stage wins", row.get("stage_wins"))] + season + _career_lines(name, year) + _bio_lines(name, year)
    if kind in ("pole", "mile", "patriot", "throw", "upset"):
        return race[:7] + _season_lines(name, year)[:3] + race[7:] + _career_lines(name, year)
    return _season_lines(name, year) + _career_lines(name, year) + _bio_lines(name, year)


# The order lines go in; one that isn't here stays after the line before it.
_ORDER = ["Moment", "Event", "Race", "Track", "School", "Conference", "Team", "Scheme from", "Cars in the race", "Times won", "Ranked",
          "Started", "Finished", "Laps led", "Winner", "Second place", "Third place", "Pole", "Laps", "Distance", "Lead changes", "Cautions", "Most laps led",
          "In points", "Points finish", "Points", "Starts", "Wins", "Top 5s", "Top 10s", "Poles", "Stage wins", "Average finish",
          "Season starts", "Season wins", "Season top 5s", "Season top 10s", "Season laps led", "Age", "Reached Cup",
          "Championships", "Career starts", "Career wins", "Career top 5s", "Career top 10s", "Career laps led", "From",
          "Seasons in series", "Series starts", "Series wins", "Series top 5s", "Series top 10s", "Manufacturer"]
_PLACE = {label: i for i, label in enumerate(_ORDER)}
_OWN_ORDER = ("team", "maker", "home", "fam", "rivals", "dynasty", "jewels", "king", "journey", "final", "hof", "record", "track", "chief")   # (already in a good one)


def _in_order(ref, lines):
    if ref["k"] in _OWN_ORDER or _tc().is_legend(ref):
        return lines
    race_card, at, keyed = any(a in ("Track", "Event") for a, _b in lines), -1, []
    for i, (label, v) in enumerate(lines):
        name = label
        if label == "Average finish" and race_card:
            name = "Season laps led"
        elif label == "Laps led" and not race_card:
            name = "Top 10s"
        at = _PLACE.get(name, at)
        keyed.append((at, i, (label, v)))
    return [line for _at, _i, line in sorted(keyed, key=lambda x: x[:2])]


def fill(ref, lines, text, about):
    """The card's own lines, and enough more to fill its back. A list of
    lines (the same stat for each of two rivals, say) goes in whole or not at all."""
    room = FULL - (0 if not text else 1 + -(-len(text) // _LINE))
    lines = [(str(a), b) for a, b in lines]
    if ref["k"] == "home" and len(lines) > room:
        return lines[:room]
    season_card = ref["k"] in _SEASON_KINDS
    race_card = any(a == "Track" for a, _b in lines) or ref.get("r")
    have, said = {a for a, _b in lines}, {str(b) for _a, b in lines if not re.fullmatch(r"[\d.,%]+|\d+\w\w", str(b))}
    for line in _more(ref, about):
        if isinstance(line, list):
            if len(lines) + len(line) <= room and all(v not in (None, "") and label not in have for label, v in line):
                have.update(label for label, _v in line)
                lines += line
            continue
        label, v = line
        if len(lines) >= room:
            break
        if v in (None, "") or label in have or label == "Finished" and ref["k"] == "win":
            continue
        if season_card and not race_card and (_SAME.get(label) in have or label in ("Season starts",) and "Starts" in have):
            continue
        if label in ("From", "Track", "Team") and (str(v) in said or str(v) == text):
            continue
        have.add(label)
        lines.append((label, v))
    return _in_order(ref, lines)
