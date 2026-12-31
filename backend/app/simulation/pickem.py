"""Pick 'Em (since NMBeta 0.0.23.8): pick the winner of the Cup race and a
longshot for the top 10, against three retired drivers.

Optional: it's behind a button on the race weekend page, works without a
team and never touches the racing. A week without picks counts for nobody:
the experts sit it out too and a streak goes on.

engine.pickem:
  {"year": season, "experts": [{"name", "style", "since"}],
   "weeks": {race index: {"race", "win", "long", "points": [win, long],
             "experts": [[win, long, win points, long points]], and once it's
             been run "got": [win, long], "experts_got": [n, n, n], "hit"}},
   "streak": weeks in a row with a hit, "best": the longest,
   "past": [{"year", "points", "rank", "weeks", "winners", "won"}]}
"""
import math
import random

from . import engine, trading_cards

# What decides a race, from 432 simulated ones: car, driver, driver at that
# type of track, consistency, rookies, open cars, and the starting spot once
# there is one. A winner's more predictable than the top 10, hence SHARP.
BEFORE = {"superspeedway": (.16, .13, .05, .09, -.15, -.37, 0), "road": (.92, .70, .46, .26, -1.01, -.36, 0),
          "short_track": (.75, .75, .22, .09, -.80, -.19, 0), "intermediate": (.82, .68, .27, .11, -.97, -.06, 0)}
LINEUP = {"superspeedway": (.11, .09, .04, .08, -.13, -.41, -.13), "road": (.58, .36, .33, .29, -.71, -.42, -.89),
          "short_track": (.43, .29, .26, .16, -.55, 0, -.95), "intermediate": (.49, .39, .16, .14, -.74, -.04, -1.01)}
SHARP = {"superspeedway": 1.0, "road": 2.0, "short_track": 1.4, "intermediate": 1.4}
WIN_PAY, WIN_MOST = 1.2, 40
LONG_PAY, LONG_MOST = 1.4, 25
LONG_ODDS = 0.35            # a longshot is under this to finish in the top 10...
LONG_RANK = 12              # ...and not one of this many favorites
STREAK = 3                  # hits in a row for the extra packs
STREAK_PACKS = 2
ENOUGH_WEEKS = 10           # to win the season
MAX_AGE = 80
STYLES = ("The Numbers", "The Old Racer", "The Wild Card")
# Until the league has enough retired drivers of its own: real ones (all
# living, checked 2026-12-30) with a page in the game.
REAL = {"Jeff Gordon": 1971, "Dale Earnhardt Jr.": 1974, "Tony Stewart": 1971, "Kevin Harvick": 1975, "Matt Kenseth": 1972, "Carl Edwards": 1979,
        "Mark Martin": 1959, "Dale Jarrett": 1956, "Rusty Wallace": 1956, "Bobby Labonte": 1964, "Terry Labonte": 1956, "Jeff Burton": 1967,
        "Clint Bowyer": 1979, "Kurt Busch": 1978, "Jamie McMurray": 1976, "Bill Elliott": 1955, "Ricky Rudd": 1956}


def _data():
    d = engine.pickem
    if not isinstance(d, dict):
        d = engine.pickem = {}
    d.setdefault("weeks", {})
    d.setdefault("past", [])
    d.setdefault("streak", 0)
    return d


# --- The experts -------------------------------------------------------------

def _pool():
    """[(name, Cup wins, year he retired)]: who could be one this season."""
    racing = {s.get("driver") for t in engine.teams for s in t.get("seats") or []} | {d.get("name") for d in engine.drivers}
    working = {p[0]["name"] for p in engine.chief_hook("everyone") or []}
    out = []
    for r in engine.retired_drivers_history:
        name, age = r.get("name"), engine.get_retired_driver_current_age(r.get("name"))
        if name and name not in racing | working and age and age < MAX_AGE and (r.get("stats") or {}).get("starts", 0) >= 100:
            out.append((name, (r.get("stats") or {}).get("wins") or 0, r.get("retired_year") or 0))
    return sorted(out, key=lambda x: (-x[1], x[0]))


def racing_names():
    return {d.get("name") for d in engine.drivers} | {p.get("name") for p in engine.prospects} | {r.get("name") for r in engine.retired_drivers_history} \
        | {p[0]["name"] for p in engine.chief_hook("everyone") or []}


def _experts(d):
    """This season's three. One stays until he's 80 or, after three seasons,
    until somebody who just retired takes the job."""
    if d.get("year") == engine.current_year and d.get("experts"):
        return d["experts"]
    year, rng = engine.current_year, random.Random(f"{engine.league_rng_key()}:pickem:{engine.current_year}")
    pool = _pool()
    real_ones = REAL if engine.real_history else {}
    ages = {**{n: year - b for n, b in real_ones.items()}, **{x["name"]: year - x["born"] for x in d.get("experts") or [] if x.get("born")}, **{n: engine.get_retired_driver_current_age(n) or 99 for n, _w, _y in pool}}
    now = [dict(x) for x in d.get("experts") or [] if ages.get(x["name"], 99) < MAX_AGE]
    fresh = [n for n, wins, retired in pool if n not in {x["name"] for x in now} and wins >= 5 and year - retired <= 4]
    old = [x for x in now if year - x["since"] >= 3]
    if len(now) == len(STYLES) and fresh and old:
        now.remove(min(old, key=lambda x: x["since"]))
    for style in STYLES:
        if any(x["style"] == style for x in now):
            continue
        taken = {x["name"] for x in now}
        league = [n for n, _w, _y in pool[:12] if n not in taken]
        real = [n for n, b in real_ones.items() if year - b < MAX_AGE and n not in taken]
        pick = next((n for n in fresh if n not in taken), None) or (rng.choice(league) if league else rng.choice(real) if real else None)
        if pick:
            now.append({"name": pick, "style": style, "since": year})
        elif not engine.real_history:   # (nobody has retired yet, so a made-up one)
            known = racing_names() | taken
            name = next(n for n in (f"{rng.choice(engine.PROSPECT_FIRST_NAMES)} {rng.choice(engine.PROSPECT_LAST_NAMES)}" for _ in range(9999)) if n not in known)
            now.append({"name": name, "style": style, "since": year, "born": year - rng.randint(50, 68)})
    return sorted(now, key=lambda x: STYLES.index(x["style"]))


# --- The odds ----------------------------------------------------------------

def _kind(race):
    kind = str(race.get("type") or "")
    return "superspeedway" if kind == "superspeedway" else "road" if "road" in kind or "street" in kind else "short_track" if "short" in kind or "dirt" in kind else "intermediate"


def _field(session=None):
    """[(driver, number, colors, car rating, open car?, start or None)]: the
    lineup once it's set, else the entry list, else every full-time car."""
    lineup = (session or {}).get("qualifying_results") if (session or {}).get("qualifying_done") else None
    if lineup and engine.is_daytona_500(engine.current_race) and not session.get("grid_assembled"):
        lineup = None
    rows = []
    for start, r in enumerate(lineup or (session or {}).get("entry_list") or [], start=1):
        t = engine.get_team_by_name(r.get("team"))
        s = next((s for s in (t or {}).get("seats", []) if str(s.get("number")) == str(r.get("number"))), None)
        rows.append((r.get("driver"), r.get("number"), (s or {}).get("number_colors") or engine.get_number_colors_for_driver(r.get("driver")),
                     r.get("car_rating") or (engine.get_effective_car_rating(t, s) if t and s else 70), r.get("entry_status") != "chartered", start if lineup else None))
    if not rows:
        for t in engine.teams:
            for s in [] if t.get("closed") else t.get("seats") or []:
                name = s.get("driver")
                if name and engine.is_full_time_seat(s) and not engine.is_inactive_seat(s) and not engine.is_driver_injured(name) and not engine.is_driver_suspended(name):
                    rows.append((name, s.get("number"), s.get("number_colors"), engine.get_effective_car_rating(t, s), not engine.is_chartered_seat(s), None))
    return [r for r in rows if r[0]]


def _odds(rows, race):
    """{driver: (chance to win, chance of a top 10)}."""
    kind, lineup = _kind(race), any(r[5] for r in rows)
    w = (LINEUP if lineup else BEFORE)[kind]
    skill = {"superspeedway": "superspeedway", "road": "road_course", "short_track": "short_track", "intermediate": "intermediate"}[kind]
    score = {}
    for name, _n, _c, car, opened, start in rows:
        d = engine.get_driver_data(name) or engine.get_driver_or_prospect_record(name)[0] or {}
        x = ((car or 75) / 10, d.get("skill", 70) / 10, d.get(skill, 70) / 10, d.get("consistency", 70) / 10, float(bool(engine.is_rookie_driver(name))), float(opened), (start or 0) / 10)
        score[name] = sum(a * b for a, b in zip(w, x))
    top = max(score.values())
    win = {n: math.exp((s - top) * SHARP[kind]) for n, s in score.items()}
    whole = sum(win.values())
    # The chance of a top 10: each car crosses a line at its own rate, and the
    # line's where ten of them would be across.
    rate, low, high = {n: math.exp(s - top) for n, s in score.items()}, 1e-6, 1e9
    for _ in range(80):
        mid = math.sqrt(low * high)
        low, high = (low, mid) if sum(1 - math.exp(-r * mid) for r in rate.values()) > min(10, len(rate) - 0.5) else (mid, high)
    return {n: (win[n] / whole, 1 - math.exp(-rate[n] * high)) for n in score}


def win_points(chance):
    return max(2, min(WIN_MOST, round(WIN_PAY / max(chance, 0.001))))


def long_points(chance):
    return max(2, min(LONG_MOST, round(LONG_PAY / max(chance, 0.001))))


def _longshots(odds):
    order = sorted(odds, key=lambda n: -odds[n][1])
    return [n for n in order[LONG_RANK:] if odds[n][1] < LONG_ODDS]


def _here(race):
    """{driver: (starts, wins, average finish)} at this track, in this
    league's last ten seasons; wins are his whole career's."""
    track, lines = race.get("name"), {}
    seasons = [(y, engine.race_winner_history.get(y) or []) for y in range(engine.current_year - 10, engine.current_year)] + [(engine.current_year, engine.race_history)]
    for _year, races in seasons:
        for r in races:
            if r and r.get("track") == track:
                for i, row in enumerate(r.get("results") or [], start=1):
                    line = lines.setdefault(row.get("driver"), [0, 0])
                    line[0] += 1
                    line[1] += i
    wins = engine._news_track_win_counts(track)
    return {n: (lines.get(n, [0, 0])[0], wins.get(n, 0), lines[n][1] / lines[n][0] if n in lines else None) for n in set(lines) | set(wins)}


def _expert_picks(d, race):
    """[[win, longshot, points for the win, points for the longshot]], from
    the odds before qualifying, so they don't change during the week."""
    rows = _field()
    odds, here = _odds(rows, race), _here(race)
    order, longs, out = sorted(odds, key=lambda n: -odds[n][0]), _longshots(odds), []
    if not longs:
        longs = order[-8:]
    for x in _experts(d):
        rng = random.Random(f"{engine.league_rng_key()}:pickem:{engine.current_year}:{engine.current_race}:{x['name']}")
        if x["style"] == STYLES[0]:     # whoever has the best chance, nearly always
            win = rng.choices(order[:4], [6, 3, 2, 1])[0]
            long = rng.choice(longs[:4])
        elif x["style"] == STYLES[1]:   # who's been good here before
            seen = lambda n: here.get(n) or (0, 0, None)
            win = max(order[:15], key=lambda n: seen(n)[1] * 2 + odds[n][0] * 25 + (12 - (seen(n)[2] or 18)) * 0.15 + rng.uniform(0, 3))
            long = max(longs[:14], key=lambda n: seen(n)[1] * 3 - (seen(n)[2] or 24) * 0.4 + rng.uniform(0, 4))
        else:                           # anybody but the favorites
            win = rng.choice(order[6:20] or order)
            long = rng.choice(longs[len(longs) // 3:] or longs)
        out.append([win, long, win_points(odds[win][0]), long_points(odds[long][1])])
    return out


# --- The season --------------------------------------------------------------

def _table(d):
    """Everybody's season so far, best first."""
    done = [w for w in d["weeks"].values() if w.get("got")]
    rows = [{"name": x["name"], "style": x["style"], "points": sum((w["experts_got"] + [0] * 3)[i] for w in done)} for i, x in enumerate(_experts(d))]
    rows.append({"name": None, "style": None, "points": sum(sum(w["got"]) for w in done)})
    rows.sort(key=lambda r: (-r["points"], r["name"] is not None))
    for r in rows:
        r["rank"] = 1 + sum(1 for o in rows if o["points"] > r["points"])
    return rows


def _season(d):
    """One line for a season: {"year", "points", "rank", ...}."""
    done = [w for w in d["weeks"].values() if w.get("got")]
    table = _table(d)
    me = next(r for r in table if r["name"] is None)
    alone = all(o["points"] < me["points"] for o in table if o is not me)
    return {"year": d["year"], "points": me["points"], "rank": me["rank"], "weeks": len(done), "winners": sum(1 for w in done if w["got"][0]),
            "won": alone and len(done) >= ENOUGH_WEEKS}


def _new_season(d):
    if d.get("year") == engine.current_year:
        return
    experts = _experts(d)
    if d.get("year") is not None and any(w.get("got") for w in d["weeks"].values()):
        # (_table reads the experts of the season it's closing)
        year, engine_year = d["year"], engine.current_year
        try:
            engine.current_year = year
            d["past"].append(_season(d))
        finally:
            engine.current_year = engine_year
    d.update(year=engine.current_year, weeks={}, experts=experts)


def seasons_won():
    """[(year, points)]: seasons he beat every expert (the Crystal Ball)."""
    d = engine.pickem if isinstance(engine.pickem, dict) else {}
    out = [(p["year"], p["points"]) for p in d.get("past") or [] if p.get("won")]
    if d.get("year") is not None and d.get("weeks") and trading_cards.season_over(d["year"]) and d["year"] == engine.current_year:
        now = _season(d)
        if now["won"]:
            out.append((now["year"], now["points"]))
    return out


def lock(session, win, long):
    """Put this week's picks in (or change them, until the race)."""
    race = _race()
    if race is None or _ran():
        return "The race has already been run."
    rows = _field(session)
    odds = _odds(rows, race)
    if win not in odds:
        return "Pick a winner first."
    if long not in _longshots(odds):
        return "Pick a longshot for the top 10 too."
    if win == long:
        return "Pick two different drivers."
    d = _data()
    _new_season(d)
    was = d["weeks"].get(str(engine.current_race)) or {}
    d["weeks"][str(engine.current_race)] = {
        "race": engine.get_race_display_name(race), "win": win, "long": long, "points": [win_points(odds[win][0]), long_points(odds[long][1])],
        "experts": was.get("experts") or _expert_picks(d, race)}
    return None


def after_race(session):
    """The Cup race is in the books: who called it?"""
    d = engine.pickem if isinstance(engine.pickem, dict) else {}
    week = (d.get("weeks") or {}).get(str(session.get("race_index", engine.current_race)))
    if d.get("year") != engine.current_year or not week or week.get("got"):
        return
    order = [r.get("driver") for r in session.get("race_results") or []]
    if not order:
        return
    def got(win, long, a, b):
        return [a if win == order[0] else 0, b if long in order[:10] else 0]
    week["got"] = got(week["win"], week["long"], *week["points"])
    week["experts_got"] = [sum(got(*x)) for x in week["experts"]]
    week["winner"] = order[0]
    week["finish"] = [order.index(n) + 1 if n in order else None for n in (week["win"], week["long"])]
    week["packs"] = 0
    if any(week["got"]):
        d["streak"] = d.get("streak", 0) + 1
        d["best"] = max(d.get("best") or 0, d["streak"])
        week["packs"] = (1 if week["got"][0] else 0) + (STREAK_PACKS if d["streak"] % STREAK == 0 else 0)
    elif any(week["finish"]):   # (neither of them started: it doesn't count against him)
        d["streak"] = 0
    if not trading_cards.is_on():
        week["packs"] = 0
    for _ in range(week["packs"]):
        trading_cards.case()["packs"].append({"y": engine.current_year, "r": session.get("race_index", engine.current_race) + 1, "pick": True,
                                              "label": f"{engine.current_year} Pick 'Em pack"})


# --- The page ----------------------------------------------------------------

def _race():
    return engine.schedule[engine.current_race] if 0 <= engine.current_race < len(engine.schedule) else None


def _ran():
    return engine.current_race < len(engine.race_history) and bool(engine.race_history[engine.current_race])


def _note(name, start, here, wins, long):
    """A few words on why."""
    n, won, finish = here.get(name) or (0, 0, None)
    said = []
    if start:
        said.append("On the pole" if start == 1 else f"Starts {engine.ordinal(start)}")
    if won and not long:
        said.append(f"{won} win{'s' if won != 1 else ''} here")
    if wins and not long:
        said.append(f"{wins} win{'s' if wins != 1 else ''} this season")
    if n and (long or not won):
        said.append(f"Average finish here: {engine.ordinal(round(finish))}")
    return ", ".join(s if i == 0 else s[0].lower() + s[1:] for i, s in enumerate(said[:2])) or engine.get_driver_team_name(name)


def _badge(name):
    seat = engine.get_seat_for_driver(name)
    return {"driver": name, "number": (seat or {}).get("number"), "number_colors": engine.get_number_colors_for_driver(name)}


def view(session=None):
    race = _race()
    if race is None:
        return None
    saved = _data()
    d = saved if saved.get("year") == engine.current_year else {**saved, "year": engine.current_year, "weeks": {}, "experts": _experts(saved)}
    week, ran = d["weeks"].get(str(engine.current_race)), _ran()
    table = _table(d)
    out = {"race": engine.get_race_display_name(race), "track": race.get("name"), "ran": ran, "streak": d.get("streak", 0), "best": d.get("best") or 0,
           "streak_goal": STREAK, "streak_packs": STREAK_PACKS, "packs_on": bool(trading_cards.is_on()), "enough_weeks": ENOUGH_WEEKS,
           "season": _season(d), "past": list(reversed(d["past"]))[:20], "week": None, "winners": [], "longshots": []}
    picks = week["experts"] if week else [] if ran else _expert_picks(d, race)
    by_name = {x["name"]: p for x, p in zip(d["experts"], picks)}
    got = {x["name"]: n for x, n in zip(d["experts"], (week or {}).get("experts_got") or [])}
    for r in table:
        r["page"] = bool(r["name"]) and trading_cards._has_page(r["name"])
        p = by_name.get(r["name"]) if r["name"] else [week["win"], week["long"]] if week else None
        r["picks"] = [_badge(n) for n in p[:2]] if p else []
        r["got"] = got.get(r["name"]) if r["name"] else sum(week["got"]) if week and week.get("got") else None
    out["table"] = table
    if week:
        out["week"] = {"win": {**_badge(week["win"]), "points": week["points"][0]}, "long": {**_badge(week["long"]), "points": week["points"][1]},
                       "got": week.get("got"), "finish": week.get("finish"), "winner": _badge(week["winner"]) if week.get("winner") else None, "packs": week.get("packs") or 0}
    if not ran:
        rows = _field(session)
        odds, here = _odds(rows, race), _here(race)
        info = {r[0]: r for r in rows}
        def option(name, long):
            r = info[name]
            return {"driver": name, "number": r[1], "number_colors": r[2], "points": long_points(odds[name][1]) if long else win_points(odds[name][0]),
                    "note": _note(name, r[5], here, (engine.season_stats.get(name) or {}).get("wins") or 0, long)}
        out["winners"] = [option(n, False) for n in sorted(odds, key=lambda n: -odds[n][0])]
        out["longshots"] = [option(n, True) for n in _longshots(odds)]
    return out
