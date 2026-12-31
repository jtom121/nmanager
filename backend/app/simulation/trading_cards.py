"""Trophy Case: trading cards (NMBeta 0.0.19.2).

A collection for fun: nothing here touches races, teams or money. Every
season has a set of cards made from its history: one for each driver
(rookies marked) in Cup, the National, Truck and ARCA Series, each team's
lineup, each race's winner and pole winner, each exhibition winner, career
milestones, each "moment" (MOMENT_NAMES: a photo finish, a grand slam...),
the Most Popular Driver, the champions, the new Hall of Famers', and the
ones in card_sets.py. Any card can also turn up as a numbered gold or
holographic parallel, and a driver's own card signed (FINISHES). The league only saves which cards the user owns and the
packs waiting to be opened (engine.trophy_case); what's on a card, and what
it's worth now, is worked out from the league's history.

    trophy_case = {
        "cards": [{"k": kind, "y": season, "d": driver, "t": team,
                   "r": race number, "m": moment type,
                   "p": "auto", "holo 12" or "gold 3" (the number out of FINISHES'), "n": copies,
                   "got": season it was first pulled}],
        "packs": [{"y": season, "r": race number (0: any of the season),
                   "label": text, "big": True after a crown jewel race}],
        "picked": [seasons whose free pick was used],
        "since": first season packs were given out,
        "money": card money, "shop": {"key": [season, stock number], "cards": [...]},
    }
"""

import random
import re

from . import card_backs, card_sets, engine, legend_cars, signatures
from .card_sets import CUP_TRACK_ODDS, TRACKS

PACK_SIZE = 6
VINTAGE_PACKS = 10
MIN_STARTS = 10             # for a driver's own card in a finished season
KINDS = ("base", "lower", "team", "pole", "win", "exh", "moment", "mile", "mpd", "champ", "lchamp", "hof", "paint") + card_sets.KINDS
RARITY = {"paint": 1, "base": 0, "lower": 0, "team": 1, "pole": 2, "moment": 2, "exh": 3, "win": 3, "lchamp": 3, "mile": 4, "mpd": 4, "hof": 4, "champ": 5,
          "maker": 1, "throw": 2, "patriot": 1, "prospect": 2, "home": 2, "fam": 3, "final": 3, "journey": 3, "rivals": 3, "upset": 3, "king": 4, "dynasty": 4, "record": 5, "jewels": 5,
          "college": 2, "breakout": 3, "comeback": 3, "track": 1, "chief": 3}
LOWER_SERIES = ("national", "truck", "arca")   # every full-time driver gets a card; other series, their champion

# Special versions: {finish: (chance a pulled card is one, how many exist, times its value, and plus)}.
FINISHES = {"gold": (0.004, 10, 9, 15), "holo": (0.02, 50, 3, 3), "auto": (0.03, 0, 3.5, 4)}
SIGNED_KINDS = ("base", "lower", "prospect", "college")

PAST_CARDS = 4              # a race pack's cards that come from past seasons, once there are some
SECOND_LOWER = 0.4          # a pack has one card from the other series, and this often two

_rng = random.Random()      # its own, so packs never move the game's dice


def is_on():
    """Settings > Trading Cards (main.py points this at the app setting)."""
    return True


# --- The collection ----------------------------------------------------------

def case():
    """The league's trophy case, set up the first time it's needed: a league
    with history gets packs from past seasons, a new one a starter pack."""
    tc = engine.trophy_case
    if not isinstance(tc, dict):
        tc = engine.trophy_case = {}
    if "since" not in tc:
        tc.update(cards=[], packs=[], picked=[], since=engine.current_year)
        past = finished_seasons()
        if past:
            years = sorted(_rng.choice(past) if len(past) < VINTAGE_PACKS else y
                           for y in (_rng.sample(past, VINTAGE_PACKS) if len(past) >= VINTAGE_PACKS else range(VINTAGE_PACKS)))
            tc["packs"] = [{"y": y, "r": 0, "label": f"{y} vintage pack"} for y in years]
        else:
            tc["packs"] = [{"y": engine.current_year, "r": 0, "label": f"{engine.current_year} starter pack"}]
    if not tc.get("allison"):
        tc["allison"] = True
        _fix_allison_wins(tc)
    if not tc.get("jewels"):   # "Won every crown jewel" was a milestone until 0.0.20.5
        tc["jewels"] = True
        for c in tc["cards"] + ((tc.get("shop") or {}).get("cards") or []):
            if c.get("k") == "mile" and c.get("m") == "crown":
                c["k"] = "jewels"
                c.pop("m"), c.pop("r", None)
    if not tc.get("tracks"):
        tc["tracks"] = True
        _update_old_cards(tc)
    if not tc.get("legends") and engine.real_history:   # every league gets one pack of legends
        tc["legends"] = True
        tc["packs"].insert(0, {"y": LEGENDS, "r": 0, "label": "Legends pack"})
    return tc


def _update_old_cards(tc):
    """Until 0.0.22.5 there were trophy cards (now that race's winner card,
    with the trophy on it) and a card for each track every season (now one)."""
    def current(c):
        if c.get("k") == "trophy":
            return {**c, "k": "win"}
        if c.get("k") == "track":
            return {**{k: v for k, v in c.items() if k != "r"}, "y": TRACKS}
        return c

    kept = {_key(c): c for c in tc["cards"] if c.get("k") not in ("trophy", "track")}
    for old in [c for c in tc["cards"] if c.get("k") in ("trophy", "track")]:
        c = current(old)
        name, _n = finish_of(c)
        if name and FINISHES[name][1] and _key(c) in kept:   # (two of the same number: the next one free)
            left = [n for n in range(1, FINISHES[name][1] + 1) if _key({**c, "p": f"{name} {n}"}) not in kept]
            c["p"] = f"{name} {left[0]}" if left else c["p"]
        same = kept.get(_key(c))
        if same:
            same["n"] += c["n"]
            same["got"] = min(same.get("got") or 9999, c.get("got") or 9999)
        else:
            kept[_key(c)] = c
    tc["cards"] = list(kept.values())
    if any(c.get("k") in ("trophy", "track") for c in (tc.get("shop") or {}).get("cards") or []):
        tc["shop"] = {}
    for p in tc["packs"]:
        if p.get("t") == "trophy":
            p.update(t="win", label=str(p.get("label") or "").replace("Trophies", "Race Winners"))
        elif p.get("t") == "track":
            p.update(any=True, label="Tracks pack")


def _fix_allison_wins(tc):
    """Bobby Allison was down for Southern 500s he didn't win (and not his
    1983 one) until 0.0.19.5: any of those cards become the 1983 one."""
    ids = {("win", y, "Bobby Allison", "", 0, "Southern 500", "") for y in (1974, 1982, 1986, 1988)}
    wrong = [c for c in tc["cards"] if _key(c) in ids]
    if wrong:
        tc["cards"] = [c for c in tc["cards"] if _key(c) not in ids]
        tc["cards"].append({**wrong[0], "y": 1983, "n": sum(c["n"] for c in wrong)})
    shop = tc.get("shop") or {}
    if any(isinstance(c, dict) and "k" in c and _key(c) in ids for c in shop.get("cards") or []):
        tc["shop"] = {}


def finished_seasons():
    return sorted(y for y in engine.race_winner_history if isinstance(y, int) and y < engine.current_year
                  and engine.race_winner_history.get(y))


def season_over(year):
    return year < engine.current_year or (year == engine.current_year and engine.current_race >= len(engine.schedule))


def award_race_pack(race_index):
    """After a Cup race, run or skipped ahead: a pack (and a Legends pack after the last one)."""
    if not is_on():
        return
    award_exhibition_packs()
    tc = case()
    race = engine.race_history[race_index] if race_index < len(engine.race_history) else None
    name = (race or {}).get("race_name") or f"Race {race_index + 1}"
    pack = {"y": engine.current_year, "r": race_index + 1, "label": f"{engine.current_year} {name}"}
    if any(p.get("y") == pack["y"] and p.get("r") == pack["r"] and not p.get("pick") for p in tc["packs"]):
        return
    if engine.is_crown_jewel_race(name):
        pack["big"] = True
    tc["packs"].append(pack)
    if race_index + 1 >= len(engine.schedule) and engine.real_history:   # the season's over
        tc["packs"].append({"y": LEGENDS, "r": 0, "label": f"{engine.current_year} season Legends pack"})


def _exhibition_events(year):
    """{key: name} of the season's exhibition events that have been run (the
    two Duels are one, and so are the Open and the All-Star Race)."""
    out = {}
    for x in _exhibitions(year):
        key = "duels" if x["m"].startswith("duel") else "six_hours" if x["m"].startswith("six_hours") else x["m"]
        if key != "open":
            out[key] = "Daytona Duels" if key == "duels" else engine.SPECIAL_EVENT_NAMES.get(key) or x["label"]
    return out


def award_exhibition_packs():
    """A pack for every exhibition event, however it was run: worked out from
    the results, so it's asked whenever the case is looked at."""
    if not is_on():
        return
    tc = case()
    given = tc.setdefault("exh_packs", {})
    for year in (engine.current_year - 1, engine.current_year):
        have = given.get(str(year))   # (text, so it survives a save)
        if have is None:
            if year < engine.current_year:   # (from before these packs)
                continue
            have = given[str(year)] = []
        for key, name in _exhibition_events(year).items():
            if key not in have:
                have.append(key)
                tc["packs"].append({"y": year, "r": 0, "x": key, "label": f"{year} {name}"})
    for year in [y for y in given if int(y) < engine.current_year - 1]:
        given.pop(year)


def packs_waiting():
    award_exhibition_packs()
    return len(case()["packs"])


def _key(c):
    return (c["k"], c["y"], c.get("d") or "", c.get("t") or "", c.get("r") or 0, c.get("m") or "", c.get("p") or "")


def card_id(c):
    return "|".join(str(x) for x in _key(c))


def from_id(text):
    k, y, d, t, r, m, p = (str(text).split("|") + [""])[:7]
    return {"k": k, "y": int(y), "d": d, "t": t, "r": int(r), "m": m, "p": p}


def plain(ref):
    """The regular version of a card."""
    return {k: v for k, v in ref.items() if k != "p"}


def finish_of(ref):
    """("gold", 3) for number 3 of the gold ones; (None, 0) for a regular card."""
    name, _, n = (ref.get("p") or "").partition(" ")
    return (name, int(n or 0)) if name in FINISHES else (None, 0)


def number_worth(finish, n):
    """How much more a numbered card is worth for its number: number 1 goes
    for three times what the last one does."""
    copies = FINISHES[finish][1]
    return 1 + 2 * (1 / n - 1 / copies) / (1 - 1 / copies) if copies and n else 1


def _average_number_worth(finish):
    copies = FINISHES[finish][1]
    return sum(number_worth(finish, n) for n in range(1, copies + 1)) / copies if copies else 1


def _finished(ref, owned):
    """Now and then the card pulled is a special version of itself."""
    roll = _rng.random()
    for name, (chance, copies, *_worth) in FINISHES.items():
        if name == "auto" and (ref["k"] not in SIGNED_KINDS or is_legend(ref)):
            continue
        if roll < chance:
            if not copies:
                return {**ref, "p": name}
            left = [n for n in range(1, copies + 1) if _key({**ref, "p": f"{name} {n}"}) not in owned]
            return {**ref, "p": f"{name} {_rng.choice(left)}"} if left else ref
        roll -= chance
    return ref


def owned_map():
    return {_key(c): c for c in case()["cards"]}


def add_card(ref, owned=None):
    """Puts a card in the collection. True if it's the first copy. (Pass
    owned_map() as `owned` when adding many.)"""
    owned = owned_map() if owned is None else owned
    mine = owned.get(_key(ref))
    # (when it came, counting up: the binder's Newest Cards)
    tc = case()
    tc["count"] = tc.get("count", 0) + 1
    if mine:
        mine["n"] += 1
        mine["o"] = tc["count"]
        return False
    new = {**{k: v for k, v in ref.items() if v}, "n": 1, "got": engine.current_year, "o": tc["count"]}
    case()["cards"].append(new)
    owned[_key(ref)] = new
    return True


# --- What a season's set has -------------------------------------------------

def _races(year):
    if year == engine.current_year and any(engine.race_history or []):
        return engine.race_history
    return engine.race_winner_history.get(year) or []


def _race(year, number):
    races = _races(year)
    return races[number - 1] if 0 < number <= len(races) else None


def _season_row(name, year):
    """His season: {team, number, number_colors, starts, wins, ...}."""
    row = (engine.driver_yearly_stats.get(name) or {}).get(year)
    if row:
        return row
    if year != engine.current_year:
        return {}
    stats = engine.season_stats.get(name) or {}
    team_data, seat = engine.find_team_and_seat(name)
    row = {**stats, "team": (team_data or {}).get("name"), "number": (seat or {}).get("number"),
           "number_colors": engine.get_number_colors_for_driver(name) if seat else None, "rookie": engine.is_rookie_driver(name)}
    if stats.get("starts"):
        row["avg_finish"] = stats.get("finish_total", 0) / stats["starts"]
    return row


def _season_lineups(year):
    """{team: [drivers]} of the season's full-time cars."""
    past = _past_lineups()
    if year in past:
        return past[year]
    teams = {}
    if year == engine.current_year:
        for team_data in engine.teams:
            for seat in [] if team_data.get("closed") else team_data.get("seats", []):
                if seat.get("driver") and engine.is_full_time_seat(seat):
                    teams.setdefault(team_data["name"], []).append(seat["driver"])
    return teams


_lineups_cache = {"key": None, "by_year": {}}


def _past_lineups():
    key = (id(engine.driver_yearly_stats), engine.current_year, engine.current_race, len(engine.driver_yearly_stats), engine.history_revision)
    if _lineups_cache["key"] != key:
        out = {}
        for name, years in engine.driver_yearly_stats.items():
            for year, row in (years or {}).items():
                if row and (row.get("starts") or 0) >= MIN_STARTS and row.get("team") not in (None, "", "Free Agent", "None"):
                    out.setdefault(year, {}).setdefault(row["team"], []).append(name)
        _lineups_cache.update(key=key, by_year=out)
    return _lineups_cache["by_year"]


_moments_cache = {"key": None, "by_year": {}}


def _moments():
    """{season: [(race number, type, drivers, text, more)]}: Cup only, but for
    weekend sweeps. more: a team finish's team, a sweep's cars and series."""
    from . import api_adapters as api
    key = (id(engine.race_winner_history), engine.current_year, engine.current_race, sum(1 for r in engine.race_history or [] if r),
           engine.history_revision, len((engine.lower_series_win_history or {}).get(engine.current_year) or []))
    if _moments_cache["key"] == key:
        return _moments_cache["by_year"]
    out = {}
    for f in api.api_misc_post_race_fights():
        names = [c["driver"] for c in f["drivers"]]
        if len(names) == 2:
            out.setdefault(f["year"], []).append((f["race_number"], "fight", names, f["text"]))
    for p in engine.photo_finish_database:
        if not p.get("series") and p.get("winner") and p.get("runner_up"):
            out.setdefault(p["year"], []).append((p["race_number"], "photo", [p["winner"], p["runner_up"]], p.get("note") or ""))
    for f in engine.flip_database:
        if not f.get("series") and f.get("driver"):
            out.setdefault(f["year"], []).append((f["race_number"], "flip", [f["driver"]], f.get("note") or ""))
    for year in finished_seasons() + [engine.current_year]:
        for i, race in enumerate(_races(year)):
            m = race and re.match(r"(.+) made a last-lap pass on (.+) for the win", str(race.get("last_lap_pass_note") or ""))
            if m and race.get("winner"):
                ran = {r.get("driver") for r in race.get("results") or []}
                names = [race["winner"]] + [n for n in (m.group(2),) if n in ran and n != race["winner"]]
                out.setdefault(year, []).append((i + 1, "pass", names, race["last_lap_pass_note"]))
    for kind, rows in (("one_two_three", (finishes := api.api_misc_one_two_finishes())["one_two_three"]), ("one_two", finishes["one_two"])):
        for x in rows:
            names = [x[k]["driver"] for k in ("first", "second", "third") if x.get(k)]
            out.setdefault(x["year"], []).append((x["race_number"], kind, names, f"{', '.join(names[:-1])} and {names[-1]}, in that order.", {"team": x["team"]}))
    for x in api.api_misc_grand_slams():
        out.setdefault(x["year"], []).append((x["race_number"], "slam", [x["driver"]],
                                              "Won the pole, every stage and the race, led the most laps and turned the fastest one."))
    big = {label for _key, label in api.WEEKEND_SWEEP_SERIES}
    for x in api.api_misc_weekend_sweeps():
        won = [n for n in x["numbers"] if n["series"] in big]
        if len(won) >= 2:
            series = [n["series"] for n in won]
            out.setdefault(x["year"], []).append((x["week"], "sweep", [x["driver"]], f"Won the {', '.join(series[:-1])} and {series[-1]} races the same weekend.",
                                                  {"cars": won, "series": series, "track": x["track"]}))
    _moments_cache.update(key=key, by_year=out)
    return out


def _moment(ref):
    return next((m for m in _moments().get(ref["y"], []) if m[0] == ref.get("r") and m[1] == ref.get("m") and m[2][0] == ref.get("d")), None)


def _exhibitions(year):
    """The season's exhibition winners, in order: [{"m": event key, "label",
    "week": Cup race it comes before, "row": his result, "field"}]."""
    out = []

    def add(key, label, week, rows, winner=None):
        rows = [r for r in rows or [] if isinstance(r, dict)]
        name = winner or (rows[0].get("driver") if rows else None)
        if name and name != "N/A":
            row = next((r for r in rows if r.get("driver") == name), None) or {}
            out.append({"m": key, "label": label, "week": week, "d": name, "row": row, "field": len(rows), "rows": rows})

    def result(history, cache):
        return cache if (cache or {}).get("year") == year else (history or {}).get(year) or (history or {}).get(str(year)) or {}

    add("clash", "The Clash", 1, result(engine.clash_result_cache_history, engine.clash_result_cache).get("results"))
    duels = result(engine.duel_result_cache_history, engine.duel_result_cache)
    for n in (1, 2):
        won = duels.get(f"duel{n}_winner") or {}
        add(f"duel{n}", f"Duel {n}", 1, duels.get(f"duel{n}_results") or ([won] if won else []), won.get("driver"))
    star = result(engine.allstar_result_cache_history, engine.allstar_result_cache)
    week = (engine.ALLSTAR_BEFORE_RACE_INDEX or 12) + 1
    add("open", "The Open", week, star.get("open_results"))
    add("allstar", "All-Star Race", week, star.get("allstar_results"))
    for key in engine.SPECIAL_EVENT_KEYS:
        r = engine.special_event_result(key, year) or {}
        week, label = r.get("week") or engine.SPECIAL_EVENT_DEFAULT_WEEKS[key], engine.SPECIAL_EVENT_NAMES[key]
        if key == "six_hours":
            for c in r.get("classes") or []:
                if c.get("winner"):
                    add(f"six_hours {c['class']}", f"{label}, {c['class']}", week, r.get("results"), c["winner"])
        elif r.get("winner"):
            add(key, label, week, r.get("results"), r["winner"])
    return out


def _most_popular(year):
    """The season's Most Popular Driver vote: {driver, top5}, or None."""
    rec = (engine.most_popular_driver_history or {}).get(year) or (engine.most_popular_driver_history or {}).get(str(year))
    rec = rec if isinstance(rec, dict) else {"driver": rec} if rec else None
    return rec if rec and rec.get("driver") else None


def _exhibition(ref):
    return next((x for x in _exhibitions(ref["y"]) if x["m"] == ref.get("m") and x["d"] == ref.get("d")), None)


WIN_MILESTONES = {25: 4, 50: 10, 100: 25, 150: 40, 200: 60}      # {how many: what it adds to the card's value}
POLE_MILESTONES = {50: 8, 100: 20}
START_MILESTONES = {500: 5, 750: 10, 1000: 18}

_miles_cache = {"key": None, "by_year": {}}


def _milestones():
    """{season: [(race number, "wins 50" / "poles 50" / "starts 500",
    driver)]}: Cup career milestones reached in this league."""
    key = (id(engine.race_winner_history), id(engine.driver_yearly_stats), engine.current_year, engine.current_race,
           sum(1 for r in engine.race_history or [] if r), engine.history_revision)
    if _miles_cache["key"] == key:
        return _miles_cache["by_year"]
    out = {}
    years = [y for y in finished_seasons() + [engine.current_year]]

    def total(name, stat):
        return (engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}).get(stat) or 0

    for field, stat, marks in (("winner", "wins", WIN_MILESTONES), ("pole", "poles", POLE_MILESTONES)):
        done = {}
        for year in years:
            for i, race in enumerate(_races(year)):
                name = (race or {}).get(field)
                if name and name != "N/A":
                    done.setdefault(name, []).append((year, i + 1))
        for name, races in done.items():
            before = max(0, total(name, stat) - len(races))   # (real drivers start with a career behind them)
            for mark in marks:
                if before < mark <= before + len(races):
                    year, number = races[mark - before - 1]
                    out.setdefault(year, []).append((number, f"{stat} {mark}", name))
    for name, rows in engine.driver_yearly_stats.items():
        seasons = {int(y): (r or {}).get("starts") or 0 for y, r in (rows or {}).items()}
        if engine.current_year not in seasons:
            seasons[engine.current_year] = (engine.season_stats.get(name) or {}).get("starts") or 0
        after = total(name, "starts")
        if after < min(START_MILESTONES):
            continue
        for year in sorted(seasons, reverse=True):
            before = after - seasons[year]
            for mark in START_MILESTONES:
                if before < mark <= after:
                    ran = [i + 1 for i, race in enumerate(_races(year)) if race and any(r.get("driver") == name for r in race.get("results") or [])]
                    if len(ran) >= mark - before:
                        out.setdefault(year, []).append((ran[mark - before - 1], f"starts {mark}", name))
            after = before
    _miles_cache.update(key=key, by_year=out)
    return out


def _milestone_text(m):
    stat, _, n = m.partition(" ")
    return f"{_ordinal(int(n))} career {stat[:-1]}"


def _champion(year):
    recap = engine.season_recap_history.get(year) or {}
    if recap.get("champion"):
        return recap["champion"], recap.get("champion_team")
    if year == engine.current_year and season_over(year):
        order = engine.get_current_sorted_standings()
        if order:
            name = order[0][0] if isinstance(order[0], (tuple, list)) else order[0].get("driver")
            return name, _season_row(name, year).get("team")
    return None, None


_set_cache = {"key": None, "sets": {}, "sizes": {}}
SETS_KEPT = 6   # (a century of them is a lot for a phone to hold on to)


def season_set(year, through=0):
    """Every card in a season's set, as refs (through: only what's happened
    by that race)."""
    if year == LEGENDS:
        return list(_legend_refs())
    if year == TRACKS:
        return list(card_sets.extras()["tracks"])
    if year >= engine.current_year or through:
        return _build_set(year, through)
    key = (id(engine.driver_yearly_stats), engine.current_year, engine.history_revision, len(engine.hall_of_fame_inductees), len(engine.retired_drivers_history))
    if _set_cache["key"] != key:
        _set_cache.update(key=key, sets={}, sizes={})
    if year not in _set_cache["sets"]:
        while len(_set_cache["sets"]) >= SETS_KEPT:
            _set_cache["sets"].pop(next(iter(_set_cache["sets"])))
        _set_cache["sets"][year] = _build_set(year)
        _set_cache["sizes"][year] = len(_set_cache["sets"][year])
    return list(_set_cache["sets"][year])


_lower_cache = {"key": None, "champs": {}, "places": {}}


def _lower():
    """The other series: {"champs": {season: [(series, driver)]}, "places":
    {(series, season): {driver: finish in points}}}, worked out as needed."""
    key = (engine.current_year, engine.current_race, engine.history_revision, id(engine.driver_yearly_stats))
    if _lower_cache["key"] != key:
        champs = {}
        for name, by_series in engine.series_champions_by_driver().items():
            for series, years in by_series.items():
                for y in years:
                    if y >= engine.league_start_year:
                        champs.setdefault(y, []).append((series, name))
        _lower_cache.update(key=key, champs=champs, places={})
    return _lower_cache


def set_size(year):
    if 0 < year < engine.current_year:
        if year not in _set_cache["sizes"] or not _set_cache["key"] or _set_cache["key"][1:3] != (engine.current_year, engine.history_revision):
            season_set(year)
        return _set_cache["sizes"][year]
    return len(season_set(year))


def _lower_row(name, series, year):
    return ((engine.lower_series_standings_dict(series) or {}).get(year) or {}).get(name) or {}


def _lower_place(name, series, year):
    places = _lower()["places"]
    if (series, year) not in places:
        places[(series, year)] = {r["driver"]: r["position"] for r in engine.get_lower_series_standings_rows(series, year)}
    return places[(series, year)].get(name)


def _build_set(year, through=0):
    lineups = _season_lineups(year)
    refs = [{"k": "base", "y": year, "d": d} for d in sorted(d for names in lineups.values() for d in names)]
    cup = {r["d"] for r in refs}
    refs += [{"k": "team", "y": year, "t": t} for t in sorted(lineups)]
    for series in LOWER_SERIES:
        rows = (engine.lower_series_standings_dict(series) or {}).get(year) or {}
        refs += [{"k": "lower", "y": year, "d": d, "m": series} for d, r in sorted(rows.items())
                 if r.get("full_time", True) and (r.get("starts") or 0) >= (1 if year == engine.current_year else 5) and d not in cup]
    if season_over(year) and not through or through >= len(_races(year)) > 0 and season_over(year):
        refs += [{"k": "lchamp", "y": year, "d": d, "m": series} for series, d in sorted(_lower()["champs"].get(year, []))]
    seen = set()
    for i, race in enumerate(_races(year)):
        if race and race.get("winner") and (not through or i < through):
            refs.append({"k": "win", "y": year, "d": race["winner"], "r": i + 1})
        if race and race.get("pole") not in (None, "", "N/A") and (not through or i < through):
            refs.append({"k": "pole", "y": year, "d": race["pole"], "r": i + 1})
    refs += [{"k": "exh", "y": year, "d": x["d"], "m": x["m"]} for x in _exhibitions(year) if not through or x["week"] <= through]
    refs += [{"k": "mile", "y": year, "d": name, "r": number, "m": m} for number, m, name in _milestones().get(year, []) if not through or number <= through]
    for number, kind, names, *_more in _moments().get(year, []):
        key = (number, kind, names[0])
        if key not in seen and (not through or number <= through):
            seen.add(key)
            refs.append({"k": "moment", "y": year, "d": names[0], "r": number, "m": kind})
    if season_over(year) and (not through or through >= len(_races(year))):
        champ, _team = _champion(year)
        if champ:
            refs.append({"k": "champ", "y": year, "d": champ})
        fans = _most_popular(year)
        if fans:
            refs.append({"k": "mpd", "y": year, "d": fans["driver"]})
    if not through or through > engine.ALLSTAR_BEFORE_RACE_INDEX:
        for h in engine.hall_of_fame_inductees:
            if h.get("year") == year and engine.driver_yearly_stats.get(h.get("driver")):
                if not (h.get("biography") or {}).get("crew_chief"):   # (these are driver cards)
                    refs.append({"k": "hof", "y": year, "d": h["driver"]})
    over = season_over(year) and through >= len(_races(year))
    refs += [ref for ref, at in card_sets.extras()["by_year"].get(year, []) if not through or at <= through or over]
    return refs


# --- Legends: real NASCAR from before the league ------------------------------
# Real Cup champions (with that season's wins), crown jewel winners, Hall of
# Famers and Rookies of the Year. They're one set of their own, "year" 0, and
# each card has its real year. Known by the number they ran that season when
# the game has it, else the one they're famous for.

LEGENDS = 0
LEGENDS_PACK_CARDS = PACK_SIZE
LEGEND_PULL = 0.01          # a race pack's last card is a legend, now and then

_legends_cache = {"key": None, "refs": [], "ids": set()}


def _legend_refs():
    key = (engine.league_start_year, engine.current_year, engine.history_revision, len(engine.hall_of_fame_inductees))
    if _legends_cache["key"] != key:
        real = engine.is_real_life_history_year
        refs = [{"k": "champ", "y": y, "d": r["cup"][1]} for y, r in engine.REAL_LIFE_CHAMPIONS.items() if r.get("cup") and real(y)]
        for name, by_race in engine.get_crown_jewel_wins_by_driver().items():
            refs += [{"k": "win", "y": y, "d": name, "m": race} for race, years in by_race.items() for y in years if real(y)]
        refs += [{"k": "win", "y": y, "d": name, "m": race} for race, rows in legend_cars.MORE_WINNERS.items() for y, name, *_ in rows if real(y)]
        refs += [{"k": "mpd", "y": y, "d": d} for y, d in engine.mpd_award_years().items()
                 if y in engine.REAL_MPD_HISTORY and y < engine.league_start_year and real(y)]
        refs += [{"k": "hof", "y": h["year"], "d": h["driver"]} for h in engine.hall_of_fame_inductees if real(h.get("year") or 9999)]
        for name, notes in engine._seed_accomplishment_sources():
            for note in notes or []:
                if note.endswith("NASCAR Cup Series Rookie of the Year") and note[:4].isdigit() and real(int(note[:4])):
                    refs.append({"k": "base", "y": int(note[:4]), "d": name, "m": "rookie"})
        by_key = {_key(r): r for r in refs}
        by_key.update((_key(r), r) for r in _paint_refs(refs))
        order = {"champ": 0, "hof": 1, "mpd": 2, "base": 3, "win": 4, "paint": 5}
        refs = sorted(by_key.values(), key=lambda r: (order[r["k"]], -r["y"], r["d"]))
        _legends_cache.update(key=key, refs=refs, ids=set(by_key))
    return _legends_cache["refs"]


def _look(car):
    return str(car["number"]), tuple(str((car.get("colors") or {}).get(k)).lower() for k in ("bg", "border", "text"))


def _cup_totals(name):
    """_legend_totals, or nothing for someone whose numbers there are from
    another series (Jack Sprague's are his Truck Series ones)."""
    notes = [a for a in _legend_bio(name).get("accomplishments") or [] if a.endswith("Series Champion")]
    if (_legend_bio(name).get("titles") or 0) and notes and not any("Cup Series" in a for a in notes):
        return {"wins": 0, "titles": 0, "starts": 0, "top10": 0}
    return _legend_totals(name)


def _paint_schemes():
    """{(year, driver, number, n): colors} of the game's own throwbacks (n
    tells apart two looks of one car in a season)."""
    out = {}
    for t in engine.BASE_THROWBACKS:
        number, name = str(t["number"]), t.get("driver")
        if not t.get("year") or (number, name) in legend_cars.NO_SCHEME_CARD:
            continue
        year = t["year"]
        n = 0
        while (year, name, number, n) in out:
            n += 1
        out[(year, name, number, n)] = t["colors"]
    return out


def _paint_refs(refs):
    """A card for every throwback scheme built into the game, except a car
    that's already on one of the same driver's other legends cards."""
    shown = {(r["d"], _look(_legend_car(r))) for r in refs if r["k"] != "hof"}
    return [{"k": "paint", "y": year, "d": name, "m": number, "r": n} for (year, name, number, n), colors in _paint_schemes().items()
            if engine.is_real_life_history_year(year) and (name, _look({"number": number, "colors": colors})) not in shown]


def _legend_names():
    _legend_refs()
    if "names" not in _legends_cache or _legends_cache.get("names_key") != _legends_cache["key"]:
        _legends_cache.update(names={r["d"] for r in _legends_cache["refs"]}, names_key=_legends_cache["key"])
    return _legends_cache["names"]


def is_legend(ref):
    return ref["k"] != "track" and ref["y"] < engine.league_start_year and engine.is_real_life_history_year(ref["y"])


def _legend_bio(name):
    entry = next((h for h in list(engine.hall_of_fame_inductees) + list(engine.HOF_SEED_CANDIDATES) if h.get("driver") == name), None)
    return (entry or {}).get("biography") or {}


def _legend_totals(name):
    """His real Cup career (and whatever he's added here, if he still races)."""
    live = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
    bio = _legend_bio(name)
    titles = sum(1 for y, r in engine.REAL_LIFE_CHAMPIONS.items() if r.get("cup") and r["cup"][1] == name and engine.is_real_life_history_year(y))
    season = max([(r["cup"][2] or 0) for y, r in engine.REAL_LIFE_CHAMPIONS.items() if r.get("cup") and r["cup"][1] == name and engine.is_real_life_history_year(y)], default=0)
    return {"wins": max(season, live.get("wins") or 0, bio.get("wins") or 0, engine.get_all_time_wins_baseline().get(name) or 0,
                        legend_cars.CAREER_WINS.get(name, 0)),
            "titles": max(live.get("championships") or 0, bio.get("titles") or 0, titles),
            "starts": max(live.get("starts") or 0, bio.get("starts") or 0), "top10": max(live.get("top10") or 0, bio.get("top10") or 0)}


def _legend_car(ref):
    """The car on a legends card: the one he drove that day (or that rookie
    or title season); a Hall of Famer's is the one he's best known for."""
    name, year = ref["d"], ref["y"]
    icons = engine.REAL_LIFE_CHAMPION_ICONS
    def paint(number, bg, border, text):
        return {"number": str(number), "colors": {"bg": bg, "border": border, "text": text}}

    if ref["k"] == "paint":
        colors = _paint_schemes().get((year, name, str(ref["m"]), ref.get("r") or 0))
        return {"number": str(ref["m"]), "colors": dict(colors) if colors else engine.get_historical_number_colors(ref["m"])}

    if ref["k"] == "mpd":
        number, colors = engine.real_mpd_badge(year)
        if year in legend_cars.PLAIN_POPULAR:
            return paint(number, *legend_cars.PAINT["white_black"])
        return {"number": number, "colors": colors}

    if ref["k"] == "champ" and (year, name) in icons:
        return paint(*icons[(year, name)])
    number, colors = engine.get_hof_number(name)
    real = legend_cars.CARS.get((ref.get("m"), year, name)) if ref["k"] in ("win", "base") else None
    if real:
        if isinstance(real[1], int):
            old = next((t for t in engine.BASE_THROWBACKS if t.get("driver") == name and str(t["number"]) == str(real[0]) and t.get("year") == real[1]), None)
            if old:
                return {"number": str(real[0]), "colors": dict(old["colors"])}
        elif real[1]:
            return paint(real[0], *legend_cars.PAINT[real[1]])
        same = [y for y, d in icons if d == name and str(icons[(y, d)][0]) == str(real[0])]
        if same:
            return paint(*icons[(min(same, key=lambda y: abs(y - year)), name)])
        if str(number) != str(real[0]):
            number, colors = real[0], None
    if number in (None, "", "??"):
        number, colors = engine.get_display_number_and_colors(name)
    return {"number": number, "colors": colors or engine.get_historical_number_colors(number)}


# --- What a card's worth -----------------------------------------------------

_star_cache = {"key": None, "titles": {}, "hof": {}, "stars": {}}


def _stars(name, year):
    """How big a name he was through that season (a champion with a few
    wins is about 40; an all-time great is in the hundreds)."""
    key = (id(engine.driver_yearly_stats), engine.current_year, engine.current_race, engine.history_revision,
           len(engine.hall_of_fame_inductees), len(engine.season_recap_history))
    cache = _star_cache
    if cache["key"] != key:
        titles, hof = {}, {}
        for y, recap in engine.season_recap_history.items():
            if (recap or {}).get("champion"):
                titles.setdefault(recap["champion"], []).append(int(y))
        for h in engine.hall_of_fame_inductees:
            hof.setdefault(h.get("driver"), h.get("year") or 0)
        cache.update(key=key, titles=titles, hof=hof, stars={})
    if (name, year) in cache["stars"]:
        return cache["stars"][(name, year)]
    years = engine.driver_yearly_stats.get(name) or {}
    now = engine.season_stats.get(name) or {} if engine.current_year not in years else {}
    total = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
    titles = cache["titles"].get(name, [])
    # Real drivers come with what they did before the league began.
    before = {k: max(0, (total.get(k) or 0) - sum((r or {}).get(k, 0) or 0 for r in years.values()) - (now.get(k) or 0)) for k in ("wins", "top5")}
    old_titles = max(0, (total.get("championships") or 0) - len(titles))
    wins = before["wins"] + sum((r or {}).get("wins", 0) or 0 for y, r in years.items() if int(y) <= year)
    top5 = before["top5"] + sum((r or {}).get("top5", 0) or 0 for y, r in years.items() if int(y) <= year)
    if not years and not now.get("starts") and name in _legend_names():   # a legend who never raced here
        legend = _legend_totals(name)
        wins, old_titles, top5 = max(wins, legend["wins"]), max(old_titles, legend["titles"]), max(top5, legend["top10"] * 0.5)
    if year >= engine.current_year:
        wins, top5 = wins + (now.get("wins") or 0), top5 + (now.get("top5") or 0)
    stars = wins * 1.6 + top5 * 0.15 + 28 * (old_titles + sum(1 for y in titles if y <= year))
    if cache["hof"].get(name) and cache["hof"][name] <= year:
        stars += 40
    cache["stars"][(name, year)] = stars
    return stars


def value(ref, year=None):
    """What a collector would pay for it (in the given season; now)."""
    year = engine.current_year if year is None else year
    kind = ref["k"]
    finish, number = finish_of(ref)
    if finish:
        _chance, _copies, times, plus = FINISHES[finish]
        return round((value(plain(ref), year) * times + plus) * number_worth(finish, number), 2)
    if kind in card_sets.KINDS:
        price = _extra_value(ref, year)
    elif kind == "team":
        champ_years = [y for y, r in engine.season_recap_history.items() if (r or {}).get("champion_team") == ref["t"] and int(y) <= year]
        price = 0.75 + 1.5 * len(champ_years) + (12 if ref["y"] in champ_years else 0)
        price += 0.1 * sum(_worth(_stars(d, year)) for d in _season_lineups(ref["y"]).get(ref["t"], []))
    elif kind == "moment":
        moment = _moment(ref)
        names = moment[2] if moment else [ref["d"]]
        price = 3 + 0.7 * sum(_worth(_stars(d, year)) for d in names) / len(names) + MOMENT_BONUS.get(ref.get("m"), 0)
        if ref.get("m") == "sweep" and moment:
            price += 4 * (len(moment[4]["series"]) - 2)
    else:
        worth = _worth(_stars(legend_cars.ALSO_KNOWN_AS.get(ref["d"], ref["d"]), year))
        if kind == "champ":
            # A dominant season (over five wins) makes it worth more.
            won = engine.REAL_LIFE_CHAMPIONS[ref["y"]]["cup"][2] if is_legend(ref) else _season_row(ref["d"], ref["y"]).get("wins") or 0
            price = (20 + worth * 2.2) * (1 + 0.06 * max(0, (won or 0) - 5))
        elif kind in ("lower", "lchamp"):
            # Worth something by himself in a good season; a lot more if he
            # goes on to be somebody in Cup (from before he got there most).
            cup_years = [int(y) for y in engine.driver_yearly_stats.get(ref["d"]) or {}]
            early = not cup_years or ref["y"] < min(cup_years)
            row = _lower_row(ref["d"], ref["m"], ref["y"])
            price = 0.2 + 0.25 * (row.get("wins") or 0) + worth * (2.2 if early else 0.3)
            if kind == "lchamp":
                price = price * 1.4 + {"national": 10, "truck": 7, "arca": 4}.get(ref["m"], 2)
        elif kind == "base" and is_legend(ref):
            price = 0.75 + worth * 4
        elif kind == "base":
            price = 0.75 + worth * 4 if _season_row(ref["d"], ref["y"]).get("rookie") else 0.25 + worth * 0.35
        else:
            price = {"win": 3 + worth * 0.8, "paint": 4 + worth * 0.7, "pole": 2 + worth * 0.55, "hof": 20 + worth * 2.5, "mpd": 9 + worth * 1.4,
                     "exh": 3 + worth * 0.8 if ref.get("m") == "allstar" else 2.25 + worth * 0.6,
                     "mile": 5 + (_milestone_bonus(ref) if kind == "mile" else 0) + worth * 1.1}[kind]
    if is_legend(ref):
        price *= 0.5   # (there have always been plenty of these around)
    if kind == "track":   # (it isn't from any year, so it doesn't get older)
        return round(price, 2)
    return round(price * (1 + 0.004 * min(100, max(0, year - ref["y"]))), 2)


def _extra_value(ref, year):
    """The same, for the cards in card_sets.py."""
    kind, about = ref["k"], card_sets.info(ref)
    worth = lambda names: sum(_worth(_stars(d, year)) for d in names)
    if kind == "maker":
        return 0.9 + 0.12 * about.get("wins", 0) + (2 if about.get("best") else 0)
    if kind == "home":
        return 2 + 0.08 * worth([d for d, _w in about.get("top", [])])
    if kind == "fam":
        return 2 + 0.25 * worth(about.get("members", []))
    if kind == "rivals":
        return 3 + 0.3 * worth([ref["d"], ref["m"]]) + 0.4 * about.get("total", 0)
    if kind == "dynasty":
        run = about.get("years", [])
        return 6 + 6 * len(run) + 0.6 * worth({c for _y, c in run} if ref.get("t") else [ref["d"]])
    if kind == "track":
        return 1.4 + 0.12 * about.get("best", 0) if about.get("cup") else 0.5
    mine = worth([ref["d"]])
    if kind == "prospect":
        return 0.6 + 0.08 * max(0, 11 - about.get("rank", 11)) + mine * 2.4
    if kind == "college":   # (like any young driver's: it's about who he turns into)
        return 0.6 + 0.35 * about.get("wins", 0) + (6 if about.get("champion") else 1.5 if about.get("conference_champion") else 0) + mine * 2.2
    if kind == "chief":
        return 1.5 + 0.5 * about.get("wins", 0) + (8 if about.get("champion") else 0) + 0.05 * about.get("career", 0) + mine * 0.5
    base, share = {"breakout": (3, 1.1), "comeback": (3, 1.0), "jewels": (20, 1.3), "record": (16, 0.9), "king": (5, 0.6), "final": (2, 0.8), "journey": (3, 0.9),
                   "upset": (3, 0.8), "throw": (1, 0.45), "patriot": (1, 0.45)}[kind]
    return base + mine * share


def _milestone_bonus(ref):
    stat, _, n = str(ref.get("m") or "").partition(" ")
    return {"wins": WIN_MILESTONES, "poles": POLE_MILESTONES, "starts": START_MILESTONES}[stat].get(int(n), 0)


def _worth(stars):
    return 0.12 * stars ** 1.15


# --- What's on a card ----------------------------------------------------------

def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _start(text):
    return text[:1].upper() + text[1:]


def _last(name):
    return engine.get_driver_last_name(name) or name


MOMENT_NAMES = {"photo": "Photo finish", "flip": "Flip", "fight": "Post-race fight", "pass": "Last-lap pass",
                "one_two": "1-2 finish", "one_two_three": "1-2-3 finish", "slam": "Grand slam", "sweep": "Weekend sweep"}
MOMENT_BONUS = {"one_two_three": 3, "slam": 10, "sweep": 2}      # what the rarer ones add to a card's value


def _car(name, year, row=None):
    """The number and colors he ran."""
    row = row or _season_row(name, year)
    number, colors = row.get("number"), row.get("number_colors")
    if number in (None, ""):
        number, colors = engine.get_display_number_and_colors(name)
    return {"number": number, "colors": colors or engine.get_historical_number_colors(number)}


def _race_car(race, name):
    row = next((r for r in race.get("results") or [] if r.get("driver") == name), None)
    if row and row.get("number") not in (None, ""):
        return {"number": row["number"], "colors": row.get("number_colors") or engine.get_historical_number_colors(row["number"])}, row
    return None, row


def card(ref, owned=None):
    """The front of a card, for the app to draw."""
    kind, year, name = ref["k"], ref["y"], ref.get("d") or ""
    out = {"id": card_id(ref), "kind": kind, "year": year, "name": name, "driver": name or None, "sub": "", "right": "",
           "cars": [], "rookie": False, "rarity": RARITY[kind], "value": value(ref), "type": TYPE_OF[kind]}
    if is_legend(ref):
        out["legend"] = True
        out["cars"] = [_legend_car(ref)]
        if kind == "champ":
            real = engine.REAL_LIFE_CHAMPIONS[year]
            team = real["owner"][1] if real.get("owner") and str(real["owner"][0]) == str(real["cup"][0]) else ""
            out.update(sub=team, team=team or None, right=_plural(real["cup"][2] or 0, "win"))
        elif kind == "win":
            out["sub"] = ref["m"]
            out["trophy"] = {"race": ref["m"], "track": None, "crown": True, "others": []}
        elif kind == "hof":
            total = _legend_totals(name)
            out["sub"] = (f"{_plural(total['titles'], 'title')}, " if total["titles"] else "") + _plural(total["wins"], "win")
        elif kind == "mpd":
            out["sub"] = "Voted for by the fans"
        elif kind == "paint":
            total = _cup_totals(name)
            out.update(sub=f"The #{ref['m']} car", right=_plural(total["wins"], "career win") if total["wins"] else "")
            if name in legend_cars.ALSO_KNOWN_AS:
                egg = legend_cars.JIM_JOHNSON
                out.update(sub=egg["sub"], right=egg["right"], driver=legend_cars.ALSO_KNOWN_AS[name])
        else:
            out.update(sub="Rookie of the Year", rookie=True, rarity=RARITY["win"])
    elif kind == "base":
        row = _season_row(name, year)
        out.update(cars=[_car(name, year, row)], sub=row.get("team") or "", rookie=bool(row.get("rookie")), team=row.get("team"))
        place = row.get("standings_position")
        out["right"] = f"{_ordinal(place)} in points" if place and season_over(year) else _plural(row.get("wins") or 0, "win")
    elif kind == "team":
        names = _season_lineups(year).get(ref["t"], [])
        cars = sorted((_car(d, year) for d in names), key=lambda c: (len(str(c["number"])), str(c["number"])))
        wins = sum(_season_row(d, year).get("wins") or 0 for d in names)
        out.update(name=ref["t"], team=ref["t"], cars=cars[:4], sub=_plural(len(names), "car"), right=_plural(wins, "win"))
    elif kind == "win":
        race = _race(year, ref["r"]) or {}
        car, row = _race_car(race, name)
        out.update(cars=[car or _car(name, year)], sub=race.get("race_name") or race.get("track") or "", team=(row or {}).get("team"),
                   right="First win" if race.get("first_time_winner") else "")
        if race.get("race_name"):   # (races at the same track share its trophies out between them)
            out["trophy"] = {"race": race["race_name"], "track": race.get("track"), "crown": bool(engine.is_crown_jewel_race(race["race_name"])),
                             "others": sorted({r["race_name"] for r in _races(year) if r and r.get("track") == race.get("track") and r.get("race_name")} - {race["race_name"]})}
    elif kind in ("pole", "mile"):
        race = _race(year, ref["r"]) or {}
        car, row = _race_car(race, name)
        where = race.get("race_name") or race.get("track") or ""
        out.update(cars=[car or _car(name, year)], sub=where if kind == "pole" else _milestone_text(ref["m"]), team=(row or {}).get("team"),
                   right=("Won the race" if race.get("winner") == name else "") if kind == "pole" else "")
    elif kind == "exh":
        event = _exhibition(ref)
        row = event["row"]
        car = {"number": row["number"], "colors": row.get("number_colors") or engine.get_historical_number_colors(row["number"])} if row.get("number") not in (None, "") else _car(name, year)
        out.update(cars=[car], sub=event["label"], team=row.get("team"))
    elif kind in ("lower", "lchamp"):
        row, place = _lower_row(name, ref["m"], year), _lower_place(name, ref["m"], year)
        number = row.get("number")
        out.update(cars=[{"number": number, "colors": row.get("number_colors") or engine.get_historical_number_colors(number)}],
                   series=engine.get_series_name(ref["m"]), sub=_plural(row.get("wins") or 0, "win"),
                   right="Champion" if kind == "lchamp" else f"{_ordinal(place)} in points" if place and season_over(year) else "")
    elif kind == "champ":
        team = _champion(year)[1]
        out.update(cars=[_car(name, year)], sub=team or "", team=team, right=_plural(_season_row(name, year).get("wins") or 0, "win"))
    elif kind == "hof":
        stats = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
        years = sorted(int(y) for y in engine.driver_yearly_stats.get(name) or {})
        number, colors = engine.get_display_number_and_colors(name)
        titles = stats.get("championships") or 0
        out.update(cars=[{"number": number, "colors": colors}],
                   sub=(f"{_plural(titles, 'title')}, " if titles else "") + _plural(stats.get("wins") or 0, "win"),
                   right=f"{years[0]}\u2013{years[-1]}" if years else "")
    elif kind == "mpd":
        out.update(cars=[_car(name, year)], sub="Voted for by the fans", team=_season_row(name, year).get("team"))
    elif kind == "moment":
        moment, race = _moment(ref), _race(year, ref["r"]) or {}
        names, more = (moment[2], moment[4] if len(moment) > 4 else {}) if moment else ([name], {})
        cars = more.get("cars") or [_race_car(race, d)[0] or _car(d, year) for d in names]
        cars = [{"number": c["number"], "colors": c.get("colors") or c.get("number_colors")} for c in cars]
        where = more.get("track") or race.get("race_name") or ""
        title = more.get("team") or (_start(" vs. ".join(_last(d) for d in names)) if len(names) == 2 else name)
        out.update(cars=cars, sub=f"{MOMENT_NAMES[ref['m']]}, {where}", name=title, team=more.get("team"), moment=ref["m"])
        out["drivers"] = names
    if kind in card_sets.KINDS and not out.get("legend"):
        _extra_card(ref, out)
    people = out.get("drivers") or ([out["driver"]] if out["driver"] else [])
    out["links"] = [{"kind": "driver", "name": d, "page": _has_page(d)} for d in people]
    if kind == "paint" and name in legend_cars.ALSO_KNOWN_AS:   # (no giving it away)
        out["links"] = [{"kind": "driver", "name": name, "page": False}]
    if kind == "team" or (kind == "moment" and more.get("team")):
        out["links"].insert(0, {"kind": "team", "name": out["team"], "page": True})
    elif kind == "dynasty" and ref.get("t"):
        out["links"].insert(0, {"kind": "team", "name": ref["t"], "page": True})
    elif kind == "maker":
        out["links"] = [{"kind": "manufacturer", "name": ref["t"], "page": True}]
    elif kind == "throw":
        out["links"].append({"kind": "driver", "name": card_sets.info(ref)["was"], "page": _has_page(card_sets.info(ref)["was"])})
    finish, serial = finish_of(ref)
    if finish:
        out.update(finish=finish, rarity=max(out["rarity"], {"gold": 9, "holo": 6, "auto": 5}[finish]))
        if finish == "auto":
            out["signature"] = signatures.signature(name)
        else:
            out["serial"] = f"{serial}/{FINISHES[finish][1]}"
    if owned is not None:
        out["owned"] = owned.get(_key(ref), {}).get("n", 0)
        if out["owned"]:   # (what an extra copy sells for, and the last one)
            out["sells"] = [sell_price(ref, 2), sell_price(ref, 1)]
    return out


def _place(home):
    return home[:-5] if home.endswith(", USA") else home


def _extra_card(ref, out):
    """The front, for the cards in card_sets.py."""
    kind, year, name = ref["k"], ref["y"], ref.get("d") or ""
    about = card_sets.info(ref)
    if not about:
        raise KeyError("nothing in the league's history makes this card")
    if kind == "jewels":
        out.update(cars=about["cars"], sub=f"Finished the set at the {about['last']}" if about["last"] else "Won every crown jewel")
    elif kind == "maker":
        out.update(name=ref["t"], maker={"color": engine.manufacturer_record(ref["t"]).get("color") or "#3a3b42", "wins": about["wins"], "races": about["races"]},
                   sub=f"Most wins of {year}" if about["best"] else _plural(about["cars"], "car"))
    elif kind == "throw":
        out.update(cars=[about["car"]], sub=f"{about['was']}, {about['year']}", right=about["race"], team=about.get("team"), badge=str(about["year"]))
    elif kind == "patriot":
        out.update(cars=[about["car"]], sub=about["race"], team=about.get("team"),
                   right="Won the race" if about.get("place") == 1 else f"Finished {_ordinal(about['place'])}" if about.get("place") else "")
    elif kind == "track":
        out.update(name=ref["t"], year=None, sub=_track_place(about.get("place") or ref["t"]), right=f"{about['length']:g} miles" if about.get("length") else "",
                   track={"outline": engine.track_outline(ref["t"]), "type": _TRACK_TYPES.get(about.get("type"), "oval"),
                          "label": _TRACK_TYPE_NAMES.get(about.get("type"), "Oval")})
    elif kind == "college":
        out.update(cars=[about["car"]], sub=about["school"], right="National champion" if about["champion"] else f"{about['conference']} champion" if about["conference_champion"] and about.get("conference") else _plural(about["wins"], "win"))
    elif kind == "chief":
        out.update(name=about["name"], cars=[_car(name, year)], team=about["team"], drivers=[name], sub=f"{name}'s crew chief",
                   right="Champion" if about["champion"] else _plural(about["wins"], "win"))
    elif kind in ("breakout", "comeback"):
        out.update(cars=[_car(name, year)], team=_season_row(name, year).get("team"), badge=f"+{about['gained']}",
                   sub=f"{_ordinal(about['was'])} to {_ordinal(about['place'])} in points", right=_plural(about["new"]["wins"], "win") if about["new"]["wins"] else "")
    elif kind == "prospect":
        out.update(cars=[{"number": about.get("number"), "colors": about.get("colors") or engine.get_historical_number_colors(about.get("number"))}],
                   sub=engine.get_series_name(about["series"]), right=f"Age {about['age']}" if about.get("age") else "", badge=f"#{about['rank']}")
    elif kind == "home":
        rows = []
        for d, wins in about["top"]:
            number, colors = _best_known_car(d)
            rows.append({"driver": d, "wins": wins, "number": number, "colors": colors})
        out.update(name=_place(ref["t"]), place=ref["t"], rows=rows, sub="Total Cup Series wins", right=str(about["wins"]), drivers=[d for d, _w in about["top"]])
    elif kind == "fam":
        members = about["members"]
        out.update(name=card_sets.family_name(members), cars=[dict(zip(("number", "colors"), _best_known_car(d))) for d in members],
                   sub=card_sets.family_relation(members), right=_plural(sum(about["wins"].values()), "win"), drivers=members)
    elif kind == "final":
        stats = about["stats"]
        titles = stats.get("championships") or 0
        out.update(cars=[_car(name, year)], team=_season_row(name, year).get("team"), right=f"{about['years'][0]}\u2013{about['years'][1]}",
                   sub=(f"{_plural(titles, 'title')}, " if titles else "") + (_plural(stats["wins"], "win") if stats.get("wins") else _plural(stats.get("starts") or 0, "start")))
    elif kind == "king":
        out.update(cars=[about["car"]], sub=f"{about['wins']} wins at {about['track']}")
    elif kind == "record":
        out.update(cars=[_race_car(_race(year, ref["r"]) or {}, name)[0] or _car(name, year) if ref.get("r") else _car(name, year)],
                   sub=about["record"], badge=f"{about['amount']:,}", right="League record" if about.get("league") else "All-time record")
    elif kind == "rivals":
        pair = [name, ref["m"]]
        a, b = card_sets.head_to_head(*pair, year)
        out.update(name=_start(" vs. ".join(_last(d) for d in pair)), cars=[_car(d, year) for d in pair], drivers=pair, sub=f"Head-to-head in {year}", right=f"{a}\u2013{b}")
    elif kind == "upset":
        race = _race(year, ref["r"]) or {}
        car, row = _race_car(race, name)
        out.update(cars=[car or _car(name, year)], sub=race.get("race_name") or race.get("track") or "", team=(row or {}).get("team") or _season_row(name, year).get("team"))
    elif kind == "dynasty":
        run = about["years"]
        straight = f"{len(run)} straight titles" if len(run) > 2 else "Back-to-back titles"
        out.update(name=name or ref["t"], team=ref.get("t") or None, sub=straight, right=f"{run[0][0]}\u2013{run[-1][0]}",
                   cars=[{**_car(c, y), "label": str(y)} for y, c in run[-4:]])
        if ref.get("t"):
            out["drivers"] = list(dict.fromkeys(c for _y, c in run))[-3:]
    elif kind == "journey":
        cars = about["cars"]
        if len(cars) > JOURNEY_SHOWN:   # the ones he ran longest
            keep = sorted(cars, key=lambda c: -c["seasons"])[:JOURNEY_SHOWN]
            cars = [c for c in cars if c in keep]
        out.update(cars=[{k: c[k] for k in ("number", "colors", "label")} for c in cars], sub=f"{len(about['cars'])} different cars",
                   right=_plural(len(engine.driver_yearly_stats.get(name) or {}), "season"))


JOURNEY_SHOWN = 12
_TRACK_TYPES = {"road_course": "road", "street": "street", "dirt_track": "dirt"}
_TRACK_TYPE_NAMES = {"superspeedway": "Superspeedway", "intermediate": "Intermediate", "short_track": "Short track", "road_course": "Road course",
                     "street": "Street course", "dirt_track": "Dirt track"}


def _track_place(name):
    return engine.track_location(name)[0] or ""


def _likely(refs):
    """A random one of these; of the tracks, mostly the Cup Series' own."""
    if refs and refs[0]["k"] == "track" and len({_key(r) for r in refs}) == len(refs):   # (a season's are weighted already)
        return _rng.choices(refs, [CUP_TRACK_ODDS if card_sets.info(r).get("cup") else 1 for r in refs])[0]
    return _rng.choice(refs)


def _best_known_car(name):
    number, colors = engine.get_display_number_and_colors(name) if _has_page(name) else engine.get_hof_number(name)
    if number in (None, "", "??"):
        number, colors = engine.get_hof_number(name)
    return number if number not in (None, "") else "?", colors or engine.get_historical_number_colors(number)


def _has_page(name):
    """Whether a driver has a page: real legends who never raced in this
    league don't."""
    return name in engine.driver_yearly_stats or any(d.get("name") == name for d in engine.drivers) or bool(engine.retired_record_of(name))


def _render(refs):
    with card_sets.held():
        return _rendered(refs)


def _rendered(refs):
    owned = owned_map()
    out = []
    for ref in refs:
        try:
            out.append(card(ref, owned))
        except Exception:   # history it was made from is gone (an edited league)
            continue
    return out


def _extra_back(ref):
    """The back, for the cards in card_sets.py: (lines, text)."""
    kind, year, name, about = ref["k"], ref["y"], ref.get("d") or "", card_sets.info(ref)
    if kind == "jewels":
        return [(c["label"].split("|")[0], c["label"].split("|")[1]) for c in about["cars"]], f"{name} won every crown jewel."
    if kind == "maker":
        top = sorted(about["drivers"].items(), key=lambda x: (-x[1], x[0]))[:4]
        return [("Wins", f"{about['wins']} of {about['races']}"), ("Teams", about["teams"]), ("Cars", about["cars"])] + [(d, _plural(n, "win")) for d, n in top], ""
    if kind == "throw":
        return [("Race", about["race"]), ("Finished", _ordinal(about["place"]) if about.get("place") else "\u2014"), ("Scheme from", about["year"])], f"A tribute to {about['was']}'s {about['year']} car."
    if kind == "patriot":
        race = _race(year, ref["r"]) or {}
        me = _race_car(race, name)[1] or {}
        return [("Race", about["race"]), ("Track", race.get("track") or "\u2014"), ("Team", about.get("team") or "\u2014"),
                ("Started", _ordinal(me["start"]) if me.get("start") else "\u2014"), ("Finished", _ordinal(about["place"]) if about.get("place") else "\u2014"),
                ("Laps led", me.get("laps_led") or 0)], ""
    if kind == "track":
        lines = [("Type", _TRACK_TYPE_NAMES.get(about.get("type"), "Oval"))] + ([("Length", f"{about['length']:g} miles")] if about.get("length") else [])
        leaders = about.get("leaders") or []
        if leaders:
            lines.append(("Most wins", f"{leaders[0]}, {about['best']}" if len(leaders) == 1 else f"{about['best']} ({len(leaders)} tied)"))
        return lines, ""
    if kind == "college":
        cup = sorted(int(y) for y in engine.driver_yearly_stats.get(name) or {})
        return [("School", about["school"]), ("Conference", about.get("conference") or "\u2014")] + ([("In points", _ordinal(about["place"]))] if about.get("place") else []) + \
            [("Starts", about["starts"]), ("Wins", about["wins"]), ("Top 10s", about["top10"])] + ([("Reached Cup", cup[0])] if cup and cup[0] > year else []), ""
    if kind == "chief":
        return [("Team", about["team"]), ("Driver", name), ("Races", about["races"]), ("Wins", about["wins"]), ("Points finish", _ordinal(about["place"]) if about.get("place") else "\u2014"),
                ("Career wins", about["career"]), ("Championships", about["titles"])], f"{about['name']} won the {year} Cup Series championship." if about["champion"] else ""
    if kind in ("breakout", "comeback"):
        old, new = about["old"], about["new"]
        lines = [("In points", f"{_ordinal(about['was'])} to {_ordinal(about['place'])}"), ("Wins", f"{old['wins']} to {new['wins']}"),
                 ("Top 5s", f"{old['top5']} to {new['top5']}"), ("Top 10s", f"{old['top10']} to {new['top10']}")]
        return lines, (f"Bounced back after falling to {_ordinal(about['was'])}. He'd finished as high as {_ordinal(about['best'])}, in {about['best_year']}." if kind == "comeback"
                       else f"His best season yet, up {about['gained']} spots from {year - 1}.")
    if kind == "prospect":
        row = _lower_row(name, about["series"], year)
        lines = [("Ranked", _ordinal(about["rank"])), ("Starts", row.get("starts") or 0), ("Wins", row.get("wins") or 0), ("Top 10s", row.get("top10") or 0)]
        cup = sorted(int(y) for y in engine.driver_yearly_stats.get(name) or {})
        return lines + ([("Reached Cup", cup[0])] if cup and cup[0] > year else []), engine.get_driver_home(name) or ""
    if kind == "home":
        return [(d, _plural(n, "win")) for d, n in about["top"]] + [("Drivers with a win", about["winners"])], f"Cup Series wins through {year}."
    if kind == "fam":
        return [(d, _plural(about["wins"][d], "win")) for d in about["members"]], f"Cup Series wins through {year}."
    if kind == "final":
        s = about["stats"]
        return [("Championships", s.get("championships") or 0), ("Starts", s.get("starts") or 0), ("Wins", s.get("wins") or 0), ("Top 5s", s.get("top5") or 0),
                ("Top 10s", s.get("top10") or 0), ("Laps led", f"{s.get('laps_led') or 0:,}")], "Career totals."
    if kind == "king":
        lines = [("Track", about["track"]), ("Wins there", about["wins"])] + ([("Next best", f"{about['second']}, {about['next']}")] if about.get("second") else [])
        return lines, f"The most Cup wins there since {engine.league_start_year}."
    if kind == "record":
        was = f"{about['old']:,}" + (f" in {about['old_year']}" if about.get("old_year") else "")
        return [(about["record"], f"{about['amount']:,}"), ("Old record", was)] + ([("Held by", about["was"])] if about.get("was") else []), \
            f"The most since the league began in {engine.league_start_year}." if about.get("league") else ""
    if kind == "rivals":
        a, b = card_sets.head_to_head(name, ref["m"], year)
        return [(f"{name} ahead", a), (f"{ref['m']} ahead", b)] + about["meetings"], f"Their history through {year}."
    if kind == "upset":
        return [("Race", (_race(year, ref["r"]) or {}).get("race_name") or ""), ("Team", _season_row(name, year).get("team") or "")], about["text"]
    if kind == "dynasty":
        return [(y, c if ref.get("t") else _season_row(c, y).get("team") or "") for y, c in about["years"][-7:]], ""
    longest = max(about["cars"], key=lambda c: c["seasons"])
    s = about["stats"]
    return [("Different cars", len(about["cars"])), ("Numbers", len({str(c["number"]) for c in about["cars"]})), ("Teams", len({c["team"] for c in about["cars"] if c["team"]})),
            ("Longest with one look", _plural(longest["seasons"], "season")), ("Career wins", s.get("wins") or 0)], ""


# Every kind of card the user can look through or buy a pack of.
TYPES = (("base", "Cup Drivers", ("base",)), ("lower", "National, Truck and ARCA Drivers", ("lower",)), ("team", "Teams", ("team",)),
         ("win", "Race Winners", ("win",)), ("pole", "Pole Winners", ("pole",)), ("champ", "Champions", ("champ", "lchamp")),
         ("exh", "Exhibitions", ("exh",)), ("moment", "Moments", ("moment",)), ("patriot", "Patriotic", ("patriot",)),
         ("throw", "Throwbacks", ("throw",)), ("prospect", "Top Prospects", ("prospect",)), ("college", "College Stars", ("college",)),
         ("track", "Tracks", ("track",)), ("breakout", "Breakout Seasons", ("breakout",)), ("comeback", "Comeback Seasons", ("comeback",)), ("maker", "Manufacturers", ("maker",)),
         ("chief", "Crew Chiefs", ("chief",)), ("mpd", "Most Popular Drivers", ("mpd",)), ("hof", "Hall of Fame", ("hof",)), ("mile", "Milestones", ("mile",)),
         ("record", "Record Breakers", ("record",)), ("jewels", "Crown Jewels", ("jewels",)), ("king", "Track Kings", ("king",)),
         ("dynasty", "Dynasties", ("dynasty",)), ("rivals", "Rivals", ("rivals",)), ("upset", "Upsets", ("upset",)),
         ("home", "Hometowns", ("home",)), ("fam", "Family Ties", ("fam",)), ("journey", "Career Journeys", ("journey",)),
         ("final", "Final Seasons", ("final",)), ("paint", "Paint Schemes", ("paint",)))
TYPE_OF = {kind: key for key, _label, kinds in TYPES for kind in kinds}
TYPE_LABELS = {key: label for key, label, _kinds in TYPES}


def collection(ref):
    """{name, number, total}: the card's place among its season's cards of
    that type (a legend's, among all the legends of it)."""
    legend = is_legend(ref)
    key = TYPE_OF[ref["k"]]
    label = TYPE_LABELS[key]
    alike = [r for r in season_set(LEGENDS if legend else ref["y"]) if TYPE_OF[r["k"]] == key]
    if legend:
        label = "Legends: " + ("Rookies of the Year" if key == "base" else label)
        alike.sort(key=lambda r: (r["y"], r["d"]))
    elif key == "lower":   # (each series is a collection)
        label = f"{engine.get_series_name(ref['m'])} Drivers"
        alike = [r for r in alike if r["m"] == ref["m"]]
    mine = _key(plain(ref))
    number = next((i for i, r in enumerate(alike, 1) if _key(r) == mine), None)
    return {"name": label, "number": number, "total": len(alike)}


def card_detail(ref):
    """The back of the card, who's on it, and its value since it came out."""
    out = _render([ref])
    if not out:
        return None
    out = out[0]
    kind, year = ref["k"], ref["y"]
    lines, text = [], ""
    if is_legend(ref):
        total = (_cup_totals if kind == "paint" else _legend_totals)(ref["d"])
        if kind == "champ":
            lines.append((f"Wins in {year}", engine.REAL_LIFE_CHAMPIONS[year]["cup"][2] or 0))
        if kind == "mpd":
            lines.append(("Times won", len([y for y in engine.mpd_years(ref["d"]) if y <= year])))
        if kind == "paint":
            # (Only what the game knows: not every one of these drivers has a record in it.)
            lines += [("Car", f"#{ref['m']}"), ("Season", year)]
            lines += [(label, total[k]) for label, k in (("Career wins", "wins"), ("Championships", "titles")) if total[k]]
        else:
            lines += [("Career wins", total["wins"]), ("Championships", total["titles"])]
        lines += [(label, total[k]) for label, k in (("Starts", "starts"), ("Top 10s", "top10"))
                  if total[k] and ref["d"] not in legend_cars.CAREER_WINS]
        text = engine.get_driver_home(ref["d"]) if engine.get_real_driver_home(ref["d"]) else ""
        if kind == "paint" and ref["d"] in legend_cars.ALSO_KNOWN_AS:
            lines, text = list(legend_cars.JIM_JOHNSON["lines"]), legend_cars.JIM_JOHNSON["text"]
    elif kind in card_sets.KINDS:
        lines, text = _extra_back(ref)
    elif kind in ("base", "champ"):
        row = _season_row(ref["d"], year)
        lines = [("Starts", row.get("starts") or 0), ("Wins", row.get("wins") or 0), ("Top 5s", row.get("top5") or 0),
                 ("Top 10s", row.get("top10") or 0), ("Laps led", f"{row.get('laps_led') or 0:,}"),
                 ("Average finish", f"{row['avg_finish']:.1f}" if row.get("avg_finish") else "\u2014")]
        if row.get("standings_position") and season_over(year):
            lines.append(("Points finish", _ordinal(row["standings_position"])))
        text = engine.get_driver_home(ref["d"]) or ""
    elif kind in ("lower", "lchamp"):
        row, place = _lower_row(ref["d"], ref["m"], year), _lower_place(ref["d"], ref["m"], year)
        lines = [("Starts", row.get("starts") or 0), ("Wins", row.get("wins") or 0), ("Top 5s", row.get("top5") or 0), ("Top 10s", row.get("top10") or 0)]
        if place and season_over(year):
            lines.append(("Points finish", _ordinal(place)))
        cup_years = sorted(int(y) for y in engine.driver_yearly_stats.get(ref["d"]) or {})
        if cup_years and cup_years[0] > year:
            lines.append(("Reached Cup", cup_years[0]))
        text = engine.get_driver_home(ref["d"]) or ""
    elif kind == "team":
        lines = [(d, _plural(_season_row(d, year).get("wins") or 0, "win")) for d in _season_lineups(year).get(ref["t"], [])]
        titles = sorted(int(y) for y, r in engine.season_recap_history.items() if (r or {}).get("champion_team") == ref["t"] and int(y) <= year)
        text = f"{_plural(len(titles), 'championship')} through {year}" if titles else ""
    elif kind == "win":
        race = _race(year, ref["r"]) or {}
        rows = race.get("results") or []
        me = _race_car(race, ref["d"])[1] or {}
        lines = [("Race", f"{ref['r']} of {len(engine.schedule) if year == engine.current_year else len(_races(year))}"), ("Track", race.get("track") or "\u2014"),
                 ("Started", _ordinal(me["start"]) if me.get("start") else "\u2014"), ("Laps led", me.get("laps_led") or 0),
                 ("Lead changes", race.get("lead_changes") or 0)]
        if len(rows) > 1:
            lines.append(("Second place", rows[1].get("driver")))
        text = race.get("photo_finish_note") or race.get("last_lap_pass_note") or ""
    elif kind in ("pole", "mile"):
        race = _race(year, ref["r"]) or {}
        me = _race_car(race, ref["d"])[1] or {}
        lines = [("Race", race.get("race_name") or race.get("track") or "\u2014"), ("Track", race.get("track") or "\u2014"),
                 ("Finished", _ordinal(me["position"]) if me.get("position") else "\u2014"), ("Laps led", me.get("laps_led") or 0)]
        text = f"{_milestone_text(ref['m'])}." if kind == "mile" else ""
    elif kind == "exh":
        event = _exhibition(ref)
        lines = [("Event", event["label"])]
        if event["row"].get("team"):
            lines.append(("Team", event["row"]["team"]))
        if event["field"] > 1:
            lines.append(("Cars in the race", event["field"]))
        lines += [("Season wins", _season_row(ref["d"], year).get("wins") or 0)]
    elif kind == "mpd":
        rec, row = _most_popular(year) or {}, _season_row(ref["d"], year)
        won = [y for y in engine.mpd_years(ref["d"]) if y <= year]
        lines = [("Times won", len(won)), ("Season wins", row.get("wins") or 0), ("Season top 10s", row.get("top10") or 0)]
        others = [d for d in rec.get("top5") or [] if d != ref["d"]]
        text = f"Finished ahead of {', '.join(others[:-1])} and {others[-1]} in the vote." if len(others) > 1 else ""
    elif kind == "moment":
        moment = _moment(ref)
        more = moment[4] if moment and len(moment) > 4 else {}
        lines = [("Moment", MOMENT_NAMES[ref["m"]])] + ([] if more.get("track") else [("Race", (_race(year, ref["r"]) or {}).get("race_name") or "")])
        if more.get("series"):
            lines.append(("Series", ", ".join(more["series"])))
        if more.get("team"):
            lines += [(_ordinal(i + 1), d) for i, d in enumerate(moment[2])]
        text = moment[3] if moment else ""
    elif kind == "hof":
        stats = engine.career_stats.get(ref["d"]) or (engine.retired_record_of(ref["d"]) or {}).get("stats") or {}
        lines = [("Championships", stats.get("championships") or 0), ("Starts", stats.get("starts") or 0), ("Wins", stats.get("wins") or 0),
                 ("Top 5s", stats.get("top5") or 0), ("Top 10s", stats.get("top10") or 0), ("Laps led", f"{stats.get('laps_led') or 0:,}")]
        text = engine.get_driver_home(ref["d"]) or ""
    lines = card_backs.fill(ref, lines, text, card_sets.info(ref) if kind in card_sets.KINDS else {})
    out["back"] = {"lines": [{"label": str(a), "value": str(b)} for a, b in lines], "text": text, "collection": collection(ref)}
    mine = owned_map().get(_key(ref))
    out["got"] = mine.get("got") if mine else None
    out["sell"] = sell_price(ref, mine["n"]) if mine else None
    out["history"] = [] if kind == "track" else [{"year": y, "value": value(ref, y)} for y in range(max(year, engine.league_start_year), engine.current_year + 1)]
    return out


# --- Packs ----------------------------------------------------------------------

LEGEND_SLOTS = {"win": 0.40, "hof": 0.11, "mpd": 0.07, "base": 0.06, "champ": 0.10, "paint": 0.26}
EXHIBITION_HIT = 0.4         # an exhibition race pack: its last card is that event's winner
LEGEND_HIT = {"champ": 0.52, "base": 0.12, "hof": 0.26, "mpd": 0.10}


def _legends_pack():
    refs, cards = _legend_refs(), []
    for slot in range(LEGENDS_PACK_CARDS):
        odds = LEGEND_HIT if slot == LEGENDS_PACK_CARDS - 1 else LEGEND_SLOTS
        kind = _rng.choices(list(odds), list(odds.values()))[0]
        cards.append(_rng.choice([r for r in refs if r["k"] == kind and r not in cards]))
    return cards


def _open_one(pack):
    """The cards in a pack, best last. A race pack has cards from that
    season and past ones; a season's own pack (vintage, or from the shop) is
    all from that season."""
    if pack.get("shop"):
        return _shop_pack(pack)
    if pack["y"] == LEGENDS:
        return _legends_pack()
    def by_kind(refs):
        return {k: [r for r in refs if r["k"] == k] for k in KINDS}

    this = by_kind(season_set(pack["y"], pack.get("r") or 0) + card_sets.season_tracks(pack["y"], pack.get("r") or 0))
    if not this["base"]:
        return []
    slots = [this] * PACK_SIZE
    past = [y for y in finished_seasons() if y != pack["y"]] if pack.get("r") or pack.get("x") else []
    if past:
        for i in _rng.sample(range(PACK_SIZE - 1), PAST_CARDS):   # (the special last card is this season's)
            season = _rng.choice(past)
            old = by_kind(season_set(season) + card_sets.season_tracks(season))
            slots[i] = old if old["base"] else this
    cards, taken = [], set()

    def take(kind):
        slot = slots[len(cards)]
        left = [r for r in slot[kind] if _key(r) not in taken]
        if not left:
            return False
        # Past seasons are full of drivers who turned out great, so the
        # cheaper a past card, the likelier: packs stay worth about the same.
        ref = _likely(left) if slot is this or kind == "track" else _rng.choices(left, [1 / max(0.05, value(r)) for r in left])[0]
        taken.add(_key(ref))
        cards.append(ref)
        return True

    # One or two of the others are from the National, Truck or ARCA Series.
    for slot in range(PACK_SIZE - 1):
        roll = _rng.random()
        if slot == 0 or (slot == 1 and _rng.random() < SECOND_LOWER):
            if take("lower"):
                continue
        for kind, chance in SLOT_ODDS.items():
            if roll < chance:
                break
            roll -= chance
        take(kind) or take("base")
    # The last card is usually something special.
    if pack.get("r") and engine.real_history and _rng.random() < LEGEND_PULL:
        return cards + [_rng.choice(_legend_refs())]
    if pack.get("x") and _rng.random() < EXHIBITION_HIT:   # often that event's winner
        won = {x["m"] for x in _exhibitions(pack["y"]) if x["m"].startswith(pack["x"].rstrip("s") if pack["x"] == "duels" else pack["x"])}
        mine = [r for r in this["exh"] if r["m"] in won and _key(r) not in taken]
        if mine:
            return cards + [_rng.choice(mine)]
    odds = {k: p for k, p in (BIG_HIT_ODDS if pack.get("big") else HIT_ODDS).items() if this[k]}   # (of the kinds there are so far)
    if not take(_rng.choices(list(odds), list(odds.values()))[0]):
        take("win") or take("team") or take("base")
    return cards


def open_packs(count=1, index=None):
    """Open packs (the oldest first, or the one at `index`)."""
    tc = case()
    opened, owned = [], owned_map()
    for _ in range(max(1, min(int(count), 500))):
        if not tc["packs"]:
            break
        pack = tc["packs"].pop(index if index is not None and 0 <= index < len(tc["packs"]) else 0)
        refs = [_finished(r, owned) for r in _open_one(pack)]
        fresh = [add_card(r, owned) for r in refs]
        cards = _render(refs)
        for c, new in zip(cards, fresh):
            c["new"] = new
        cards.sort(key=lambda c: (c["rarity"], c["rookie"], c["value"]))
        opened.append({"label": pack.get("label") or f"{pack['y']} pack", "year": pack["y"], "cards": cards})
    return {"packs": opened, "left": len(tc["packs"])}


# --- The free pick ----------------------------------------------------------------

def pick_year():
    """The season just finished, if its free pick hasn't been used."""
    year = engine.current_year if season_over(engine.current_year) else engine.current_year - 1
    tc = case()
    return year if year >= tc["since"] and year not in tc["picked"] and _races(year) else None


def pick_options(year):
    """Every driver's card from the season: [{id, name, series}]."""
    order = {"base": 0, "national": 1, "truck": 2, "arca": 3}
    refs = sorted((r for r in season_set(year) if r["k"] in ("base", "lower")), key=lambda r: (order[r.get("m") or "base"], r["d"]))
    return [{"id": card_id(r), "name": r["d"], "series": engine.get_series_name(r["m"]) if r.get("m") else "Cup Series"} for r in refs]


def pick_card(ref):
    year = pick_year()
    if year is None:
        return None, "There's no card to pick right now."
    if ref["k"] not in ("base", "lower") or _key(ref) not in {_key(r) for r in season_set(year)}:
        return None, f"That isn't one of the {year} driver cards."
    case()["picked"].append(year)
    new = add_card(ref)
    out = _render([ref])[0]
    out["new"] = new
    return out, None


def duplicates():
    return sum(c["n"] - 1 for c in case()["cards"])


# --- Buying and selling ------------------------------------------------------------
# With card money, which is only for cards (never the user's race team's).
# Packs cost about half of what their cards are worth on average (a little
# more than all of it until 0.0.22.5).

SELL_SHARE = 0.75           # the user's only copy; extras sell for all of it
SHOP_MARKUP = 1.20
SHOP_CARDS = 6
SHOP_ODDS = {"base": 22, "lower": 10, "team": 6, "win": 16, "moment": 9, "champ": 5, "lchamp": 4, "hof": 5, "pole": 5, "exh": 4, "mile": 3, "mpd": 2,
             "jewels": 1, "record": 1, "dynasty": 1, "king": 2, "final": 3, "journey": 3, "rivals": 2, "upset": 2, "home": 4, "fam": 3, "throw": 4, "patriot": 4, "prospect": 4, "maker": 2, "paint": 4,
             "track": 5, "college": 3, "breakout": 2, "comeback": 2, "chief": 3}
SHOP_FINISH = 0.12          # how many are a special version
SHOP_RACES = 4              # new stock every this many races
PACK_MARKUP = 1.05
PACK_MIN_PRICE = 5.0
PACK_DISCOUNT = 0.5
SLOT_ODDS = {"win": 0.06, "pole": 0.06, "team": 0.10, "maker": 0.03, "throw": 0.04, "patriot": 0.03, "prospect": 0.05, "track": 0.05, "base": 0.58}
HIT_ODDS = {"champ": 0.06, "hof": 0.05, "mile": 0.03, "mpd": 0.02, "lchamp": 0.07, "moment": 0.15, "win": 0.19, "exh": 0.05, "pole": 0.05, "base": 0.06,
            "jewels": 0.01, "record": 0.02, "dynasty": 0.02, "king": 0.03, "final": 0.03, "journey": 0.03, "rivals": 0.02, "upset": 0.03,
            "home": 0.05, "fam": 0.04, "throw": 0.02, "prospect": 0.02, "college": 0.03, "breakout": 0.03, "comeback": 0.03, "chief": 0.03}
BIG_HIT_ODDS = {**HIT_ODDS, "champ": 0.10, "hof": 0.08, "mile": 0.05, "win": 0.23, "jewels": 0.03, "record": 0.04, "king": 0.05, "dynasty": 0.04, "base": 0.02, "pole": 0.02, "throw": 0.01}   # after a crown jewel


def money():
    return round(case().get("money") or 0, 2)


def _pay(amount):
    case()["money"] = round(money() + amount, 2)


def sell_price(ref, owned=1):
    """What the next copy sells for, with this many of it owned."""
    return max(0.05, round(value(ref) * (1 if owned > 1 else SELL_SHARE), 2))


_price_cache = {"key": None, "prices": {}, "sums": {}, "shop": None}


def _pack_cost(worth):
    return round(max(PACK_MIN_PRICE, PACK_MARKUP * worth)) * PACK_DISCOUNT


def pack_price(year):
    """What a pack of that season's cards costs."""
    _stars("", engine.current_year)   # (brings the career numbers up to date)
    key = (_star_cache["key"], sum(1 for r in engine.race_history or [] if r))
    if _price_cache["key"] != key:
        _price_cache.update(key=key, prices={}, sums={}, shop=None)
    if year not in _price_cache["prices"]:
        sums = _price_cache["sums"][year] = {}
        for ref in season_set(year) + card_sets.season_tracks(year):
            total = sums.setdefault(ref["k"], [0.0, 0])
            total[0] += value(ref)
            total[1] += 1
        average = {k: a / n for k, (a, n) in sums.items()}
        if not average.get("base"):
            return None
        def worth(odds, spare):   # (kinds the season doesn't have aren't in its packs)
            odds = {k: p for k, p in odds.items() if k in average} or {spare: 1}
            return sum(p * average.get(k, average["base"]) for k, p in odds.items()) / sum(odds.values())

        special = 1 + sum(f[0] * (f[2] * _average_number_worth(name) - 1) for name, f in FINISHES.items())
        plus = PACK_SIZE * sum(f[0] * f[3] * _average_number_worth(name) for name, f in FINISHES.items())
        if year == LEGENDS:
            _price_cache["prices"][year] = _pack_cost(special * ((LEGENDS_PACK_CARDS - 1) * worth(LEGEND_SLOTS, "win") + worth(LEGEND_HIT, "champ")) + plus)
            return _price_cache["prices"][year]
        lower = 1 + SECOND_LOWER
        _price_cache["prices"][year] = _pack_cost(special * ((PACK_SIZE - 1 - lower) * worth(SLOT_ODDS, "base") + lower * average.get("lower", average["base"])
                                                             + worth(HIT_ODDS, "win")) + plus)
    return _price_cache["prices"][year]


ANY_SEASON = "all"
LEGENDS_SHARE = 0.1          # of the cards in an any-season pack


def _season_odds(key, seasons):
    """How likely each season is in an any-season pack: all the same, with a
    legend now and then (always, for a type only the Legends have; never a
    Cup driver's card, where theirs are the great ones' rookie cards)."""
    if LEGENDS not in seasons:
        return [1] * len(seasons)
    others = sum(1 for y in seasons if y != LEGENDS)
    legends = (0 if key == "base" else others * LEGENDS_SHARE / (1 - LEGENDS_SHARE)) if others else 1
    return [legends if y == LEGENDS else 1 for y in seasons]


def _pack_seasons():
    return finished_seasons() + ([engine.current_year] if engine.current_year not in finished_seasons() else []) + ([LEGENDS] if engine.real_history else [])


def shop_packs():
    with card_sets.held():
        return _shop_packs()


def _shop_packs():
    """What the packs the user can put together cost: {"all" or season:
    {type, or "" for a bit of everything: price}}. A type there aren't
    enough different cards of isn't sold."""
    seasons = _pack_seasons()
    own = {y: pack_price(y) for y in seasons}   # (also adds up every season's cards)
    if _price_cache["shop"] is not None:
        return _price_cache["shop"]
    special = 1 + sum(f[0] * (f[2] * _average_number_worth(name) - 1) for name, f in FINISHES.items())
    plus = sum(f[0] * f[3] * _average_number_worth(name) for name, f in FINISHES.items())
    cost = lambda average: _pack_cost(PACK_SIZE * (average * special + plus))
    averages = {}   # {type: {season: (average value, how many)}}
    for y in seasons:
        for kind, (total, n) in (_price_cache["sums"].get(y) or {}).items():
            if kind == "track":
                continue
            by = averages.setdefault(TYPE_OF[kind], {})
            old = by.get(y, (0.0, 0))
            by[y] = (old[0] + total, old[1] + n)
    tracks = season_set(TRACKS)   # (from no season, so only sold as "any season")
    if tracks:
        odds = [CUP_TRACK_ODDS if card_sets.info(r).get("cup") else 1 for r in tracks]
        averages["track"] = {TRACKS: (sum(o * value(r) for o, r in zip(odds, tracks)) / sum(odds) * len(tracks), len(tracks))}
    out = {y: ({"": own[y]} if own.get(y) else {}) for y in seasons + [TRACKS]}
    everywhere = {}
    for key, by in averages.items():
        for y, (total, n) in by.items():
            if n >= PACK_SIZE and y != TRACKS:
                out[y][key] = cost(total / n)
        if sum(n for _t, n in by.values()) >= PACK_SIZE:
            weights = _season_odds(key, list(by))
            everywhere[key] = sum(w * t / n for w, (t, n) in zip(weights, by.values())) / sum(weights)
    odds = {key: sum(SHOP_ODDS[k] for k in kinds) for key, _label, kinds in TYPES}
    spread = {key: a for key, a in everywhere.items()}
    all_of = {key: cost(a) for key, a in everywhere.items()}
    if spread:
        all_of[""] = cost(sum(odds[k] * a for k, a in spread.items()) / sum(odds[k] for k in spread))
    out.pop(TRACKS)
    out[ANY_SEASON] = all_of
    _price_cache["shop"] = {"prices": out, "seasons": {key: list(by) for key, by in averages.items()}}
    return _price_cache["shop"]


def _shop_pack(pack):
    """Six cards of the type (or anything), from the season (or any)."""
    about = shop_packs()
    odds = {key: sum(SHOP_ODDS[k] for k in kinds) for key, _label, kinds in TYPES if key in about["prices"][ANY_SEASON]}
    cards, taken = [], set()
    for _ in range(400):
        if len(cards) >= PACK_SIZE:
            break
        key = pack.get("t") or _rng.choices(list(odds), list(odds.values()))[0]
        seasons = about["seasons"].get(key) or [engine.current_year]
        season = _rng.choices(seasons, _season_odds(key, seasons))[0] if pack.get("any") else pack["y"]
        left = [r for r in season_set(season) if TYPE_OF[r["k"]] == key and _key(r) not in taken]
        if left:
            ref = _likely(left)
            taken.add(_key(ref))
            cards.append(ref)
    return sorted(cards, key=value)


def shop_stock():
    """The cards for sale: a few from any season, mostly ones the user
    doesn't have, changed every few races."""
    tc = case()
    key = [engine.current_year, engine.current_race // SHOP_RACES]
    if (tc.get("shop") or {}).get("key") != key:
        years = finished_seasons() or [engine.current_year]
        owned, stock, seen = owned_map(), [], set()
        for _ in range(60):
            if len(stock) >= SHOP_CARDS:
                break
            kind = _rng.choices(list(SHOP_ODDS), list(SHOP_ODDS.values()))[0]
            season = LEGENDS if len(stock) == 0 and engine.real_history else _rng.choice(years)   # (one legend at a time)
            options = [r for r in season_set(TRACKS if kind == "track" and stock else season) if r["k"] == kind]
            if not options:
                continue
            ref = _likely(options)
            if _rng.random() < SHOP_FINISH:
                name = _rng.choices(("holo", "auto", "gold"), (6, 6, 1))[0]
                if name != "auto":
                    ref = {**ref, "p": f"{name} {_rng.randint(1, FINISHES[name][1])}"}
                elif ref["k"] in SIGNED_KINDS and not is_legend(ref):
                    ref = {**ref, "p": name}
            if _key(ref) in seen or (_key(ref) in owned and _rng.random() < 0.8):
                continue
            seen.add(_key(ref))
            stock.append(ref)
        tc["shop"] = {"key": key, "cards": stock}
    return tc["shop"]["cards"]


def shop_price(ref):
    return max(0.25, round(value(ref) * SHOP_MARKUP, 2))


def sell_card(ref, count=1):
    """Sell copies of a card."""
    mine = owned_map().get(_key(ref))
    if not mine:
        return None, "You don't have that card."
    count = max(1, min(int(count), mine["n"]))
    earned = round(sum(sell_price(ref, mine["n"] - i) for i in range(count)), 2)
    mine["n"] -= count
    if not mine["n"]:
        case()["cards"].remove(mine)
    _pay(earned)
    return {"earned": earned, "money": money(), "owned": mine["n"], "sold": count}, None


def sell_cards(picked):
    """Sell the cards picked in the binder: [(card, copies)]."""
    earned, sold = 0, 0
    for ref, count in picked:
        result, _error = sell_card(ref, count)
        if result:
            earned += result["earned"]
            sold += result["sold"]
    if not sold:
        return None, "You don't have those cards anymore."
    return {"earned": round(earned, 2), "sold": sold, "money": money()}, None


def sell_duplicates():
    """Sell every extra copy, keeping one of each."""
    earned, sold = 0, 0
    for c in case()["cards"]:
        if c["n"] > 1:
            earned += sell_price(c, 2) * (c["n"] - 1)
            sold += c["n"] - 1
            c["n"] = 1
    if not sold:
        return None, "You don't have any duplicates."
    _pay(earned)
    return {"earned": round(earned, 2), "sold": sold, "money": money()}, None


MOST_AT_ONCE = 50


def buy_pack(year, kind="", count=1):
    """Packs from the shop, all alike: any type (or all of them) from any
    season (None) or one of them. They wait at the end of the line, the
    first one at `index`."""
    count = max(1, min(int(count or 1), MOST_AT_ONCE))
    any_season = year is None
    price = shop_packs()["prices"].get(ANY_SEASON if any_season else year, {}).get(kind or "")
    if price is None:
        return None, "The shop doesn't have a pack like that."
    price = round(price * count, 2)
    if money() < price:
        return None, f"{'That pack costs' if count == 1 else f'Those {count} packs cost'} ${price:,.2f}. You have ${money():,.2f}."
    _pay(-price)
    pack = {"y": year, "r": 0, "label": f"{year} pack" if year else "Legends pack"}
    if any_season or kind:
        season = "" if any_season else f"{year or 'Legends'} "
        pack.update(y=engine.current_year if any_season else year, shop=True, label=f"{season}{TYPE_LABELS[kind]} pack" if kind else "Assortment pack")
        pack.update({k: v for k, v in (("t", kind), ("any", any_season)) if v})
    case()["packs"].extend(dict(pack) for _ in range(count))
    return {"money": money(), "index": len(case()["packs"]) - count, "count": count}, None


def buy_card(ref):
    stock = shop_stock()
    found = next((r for r in stock if _key(r) == _key(ref)), None)
    if not found:
        return None, "The shop doesn't have that card anymore."
    price = shop_price(found)
    if money() < price:
        return None, f"That card costs ${price:,.2f}. You have ${money():,.2f}."
    _pay(-price)
    stock.remove(found)
    add_card(found)
    return {"money": money(), "price": price}, None


# --- For the pages --------------------------------------------------------------------

def status():
    return {"on": bool(is_on()), "packs": packs_waiting() if is_on() else 0}


COLLECTION_GOALS = (10_000, 50_000, 100_000)


def reached_goals():
    """{collection value: [season, races run]} for each one the user's cards
    have been worth: kept once reached, even if the cards are sold."""
    tc = case()
    goals = tc.setdefault("goals", {})
    if len(goals) < len(COLLECTION_GOALS):
        worth = sum(value(c) * c["n"] for c in tc["cards"])
        for goal in COLLECTION_GOALS:
            if worth >= goal and str(goal) not in goals:
                goals[str(goal)] = [engine.current_year, sum(1 for r in _races(engine.current_year) if r)]
    return goals


def overview():
    award_exhibition_packs()
    shop_stock()
    with card_sets.held():
        return _overview()


def _overview():
    """The Trading Cards page: packs waiting, every season's set and how
    much of it is owned."""
    award_exhibition_packs()
    tc = case()
    reached_goals()
    owned = owned_map()
    years = finished_seasons() + ([engine.current_year] if engine.current_year not in finished_seasons() else [])
    mine, legends = {}, {_key(r) for r in _legend_refs()}
    for key in owned:
        if key[6]:   # (a special version doesn't fill the set's spot)
            continue
        year = LEGENDS if key in legends else key[1]
        mine[year] = mine.get(year, 0) + 1
    sets = [{"year": y, "owned": mine.get(y, 0), "total": set_size(y)} for y in sorted(set(years) | set(mine) | ({LEGENDS, TRACKS} if engine.real_history else {TRACKS}), reverse=True)]
    packs = [{"label": p.get("label") or f"{p['y']} pack", "year": p["y"], "big": bool(p.get("big")), "any": bool(p.get("any"))} for p in tc["packs"]]
    year = pick_year()
    return {"on": bool(is_on()), "packs": packs, "sets": sets, "cards": len(owned), "copies": sum(c["n"] for c in tc["cards"]),
            "duplicates": duplicates(), "money": money(),
            "duplicates_worth": round(sum(sell_price(c, 2) * (c["n"] - 1) for c in tc["cards"] if c["n"] > 1), 2),
            "types": [{"key": key, "label": label} for key, label, _kinds in TYPES],
            "shop": {"prices": shop_packs()["prices"], "seasons": sorted(_pack_seasons(), reverse=True),
                     "cards": [{**c, "price": shop_price(from_id(c["id"]))} for c in _render(shop_stock())]},
            "value": round(sum(value(c) * c["n"] for c in tc["cards"]), 2),
            "pick": {"year": year, "options": pick_options(year)} if year else None}


def set_cards(year):
    refs = season_set(year)
    have = {_key(r) for r in refs}
    refs += [c for c in case()["cards"] if _key(c) not in have and (is_legend(c) if year == LEGENDS else c["y"] == year and not is_legend(c))]
    return {"year": year, "cards": _render(refs)}


def my_cards(driver=None, team=None):
    """Owned cards (of one driver, or one team), most valuable first."""
    cards = _render(case()["cards"])
    came = {card_id(c): (c.get("o") or 0, i) for i, c in enumerate(case()["cards"])}
    for i, c in enumerate(sorted(cards, key=lambda c: came.get(c["id"]) or (0, 0))):
        c["order"] = i
    if driver:
        cards = [c for c in cards if driver == c["driver"] or driver in (c.get("drivers") or [])]
    if team:
        cards = [c for c in cards if c.get("team") == team]
    cards.sort(key=lambda c: (-c["value"], -(c["year"] or 0), c["name"]))
    return cards
