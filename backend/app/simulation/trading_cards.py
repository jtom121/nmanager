"""Trophy Case: trading cards (NMBeta 0.0.19.2).

A collection for fun: nothing here touches races, teams or money. Every
season has a set of cards made from its history: a card for each driver
(rookies marked) in Cup, the National, Truck and ARCA Series, one for each team's lineup, one for each race winner, one
for each "moment" (a photo finish, a flip, a fight), the champion's and the
new Hall of Famers'. The league only saves which cards the user owns and the
packs waiting to be opened (engine.trophy_case); what's on a card, and what
it's worth now, is worked out from the league's history.

    trophy_case = {
        "cards": [{"k": kind, "y": season, "d": driver, "t": team,
                   "r": race number, "m": moment type, "n": copies,
                   "got": season it was first pulled}],
        "packs": [{"y": season, "r": race number (0: any of the season),
                   "label": text, "big": True after a crown jewel race}],
        "picked": [seasons whose free pick was used],
        "since": first season packs were given out,
        "money": card money, "shop": {"key": [season, stock number], "cards": [...]},
    }
"""

import random

from . import engine

PACK_SIZE = 5
SKIP_PACKS_PER_SEASON = 3
VINTAGE_PACKS = 10
MIN_STARTS = 10             # for a driver's own card in a finished season
KINDS = ("base", "lower", "team", "win", "moment", "champ", "lchamp", "hof")
RARITY = {"base": 0, "lower": 0, "team": 1, "moment": 2, "win": 3, "lchamp": 3, "hof": 4, "champ": 5}
LOWER_SERIES = ("national", "truck", "arca")   # every full-time driver gets a card; other series, their champion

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
    if not tc.get("legends"):   # every league gets one pack of legends
        tc["legends"] = True
        tc["packs"].insert(0, {"y": LEGENDS, "r": 0, "label": "Legends pack"})
    return tc


def finished_seasons():
    return sorted(y for y in engine.race_winner_history if isinstance(y, int) and y < engine.current_year
                  and engine.race_winner_history.get(y))


def season_over(year):
    return year < engine.current_year or (year == engine.current_year and engine.current_race >= len(engine.schedule))


def award_race_pack(race_index, skipped=False):
    """After a Cup race: a pack (Skip Ahead: three a season)."""
    if not is_on():
        return
    n = len(engine.schedule)
    if skipped and race_index + 1 not in {round(n * i / SKIP_PACKS_PER_SEASON) for i in range(1, SKIP_PACKS_PER_SEASON + 1)}:
        return
    tc = case()
    race = engine.race_history[race_index] if race_index < len(engine.race_history) else None
    name = (race or {}).get("race_name") or f"Race {race_index + 1}"
    pack = {"y": engine.current_year, "r": race_index + 1, "label": f"{engine.current_year} {name}"}
    if any(p.get("y") == pack["y"] and p.get("r") == pack["r"] for p in tc["packs"]):
        return
    if engine.is_crown_jewel_race(name):
        pack["big"] = True
    tc["packs"].append(pack)


def packs_waiting():
    return len(case()["packs"])


def fresh_pack_index():
    """The unopened pack from the Cup race just run, if there is one."""
    ran = sum(1 for r in engine.race_history or [] if r)
    for i, p in enumerate(case()["packs"]):
        if ran and p["y"] == engine.current_year and p["r"] == ran and ran >= engine.current_race:
            return i
    return None


def _key(c):
    return (c["k"], c["y"], c.get("d") or "", c.get("t") or "", c.get("r") or 0, c.get("m") or "")


def card_id(c):
    return "|".join(str(x) for x in _key(c))


def from_id(text):
    k, y, d, t, r, m = str(text).split("|")
    return {"k": k, "y": int(y), "d": d, "t": t, "r": int(r), "m": m}


def owned_map():
    return {_key(c): c for c in case()["cards"]}


def add_card(ref):
    """Puts a card in the collection. True if it's the first copy."""
    mine = owned_map().get(_key(ref))
    if mine:
        mine["n"] += 1
        return False
    case()["cards"].append({**{k: v for k, v in ref.items() if v}, "n": 1, "got": engine.current_year})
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
    """{season: [(race number, type, drivers, text)]}, Cup Series only."""
    from . import api_adapters as api
    key = (id(engine.race_winner_history), engine.current_year, engine.current_race, sum(1 for r in engine.race_history or [] if r),
           engine.history_revision)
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
    _moments_cache.update(key=key, by_year=out)
    return out


def _moment(ref):
    return next((m for m in _moments().get(ref["y"], []) if m[0] == ref.get("r") and m[1] == ref.get("m") and m[2][0] == ref.get("d")), None)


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


_set_cache = {"key": None, "sets": {}}


def season_set(year, through=0):
    """Every card in a season's set, as refs (through: only what's happened
    by that race)."""
    if year == LEGENDS:
        return list(_legend_refs())
    if year >= engine.current_year or through:
        return _build_set(year, through)
    key = (id(engine.driver_yearly_stats), engine.current_year, engine.history_revision, len(engine.hall_of_fame_inductees))
    if _set_cache["key"] != key:
        _set_cache.update(key=key, sets={})
    if year not in _set_cache["sets"]:
        _set_cache["sets"][year] = _build_set(year)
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
    for number, kind, names, _text in _moments().get(year, []):
        key = (number, kind, names[0])
        if key not in seen and (not through or number <= through):
            seen.add(key)
            refs.append({"k": "moment", "y": year, "d": names[0], "r": number, "m": kind})
    if season_over(year) and (not through or through >= len(_races(year))):
        champ, _team = _champion(year)
        if champ:
            refs.append({"k": "champ", "y": year, "d": champ})
    if not through or through > engine.ALLSTAR_BEFORE_RACE_INDEX:
        for h in engine.hall_of_fame_inductees:
            if h.get("year") == year and engine.driver_yearly_stats.get(h.get("driver")):
                refs.append({"k": "hof", "y": year, "d": h["driver"]})
    return refs


# --- Legends: real NASCAR from before the league ------------------------------
# Real Cup champions (with that season's wins), crown jewel winners, Hall of
# Famers and Rookies of the Year. They're one set of their own, "year" 0, and
# each card has its real year. Known by the number they ran that season when
# the game has it, else the one they're famous for.

LEGENDS = 0
LEGENDS_PACK_CARDS = 3
LEGEND_PULL = 0.01          # a race pack's last card is a legend, now and then

_legends_cache = {"key": None, "refs": [], "ids": set()}


def _legend_refs():
    key = (engine.league_start_year, engine.current_year, engine.history_revision, len(engine.hall_of_fame_inductees))
    if _legends_cache["key"] != key:
        real = engine.is_real_life_history_year
        refs = [{"k": "champ", "y": y, "d": r["cup"][1]} for y, r in engine.REAL_LIFE_CHAMPIONS.items() if r.get("cup") and real(y)]
        for name, by_race in engine.get_crown_jewel_wins_by_driver().items():
            refs += [{"k": "win", "y": y, "d": name, "m": race} for race, years in by_race.items() for y in years if real(y)]
        refs += [{"k": "hof", "y": h["year"], "d": h["driver"]} for h in engine.hall_of_fame_inductees if real(h.get("year") or 9999)]
        for name, notes in engine._seed_accomplishment_sources():
            for note in notes or []:
                if note.endswith("NASCAR Cup Series Rookie of the Year") and note[:4].isdigit() and real(int(note[:4])):
                    refs.append({"k": "base", "y": int(note[:4]), "d": name, "m": "rookie"})
        by_key = {_key(r): r for r in refs}
        order = {"champ": 0, "hof": 1, "base": 2, "win": 3}
        refs = sorted(by_key.values(), key=lambda r: (order[r["k"]], -r["y"], r["d"]))
        _legends_cache.update(key=key, refs=refs, ids=set(by_key))
    return _legends_cache["refs"]


def _legend_names():
    _legend_refs()
    if "names" not in _legends_cache or _legends_cache.get("names_key") != _legends_cache["key"]:
        _legends_cache.update(names={r["d"] for r in _legends_cache["refs"]}, names_key=_legends_cache["key"])
    return _legends_cache["names"]


def is_legend(ref):
    return ref["y"] < engine.league_start_year and engine.is_real_life_history_year(ref["y"])


def _legend_bio(name):
    entry = next((h for h in list(engine.hall_of_fame_inductees) + list(engine.HOF_SEED_CANDIDATES) if h.get("driver") == name), None)
    return (entry or {}).get("biography") or {}


def _legend_totals(name):
    """His real Cup career (and whatever he's added here, if he still races)."""
    live = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
    bio = _legend_bio(name)
    titles = sum(1 for y, r in engine.REAL_LIFE_CHAMPIONS.items() if r.get("cup") and r["cup"][1] == name and engine.is_real_life_history_year(y))
    return {"wins": max(live.get("wins") or 0, bio.get("wins") or 0, engine.get_all_time_wins_baseline().get(name) or 0),
            "titles": max(live.get("championships") or 0, bio.get("titles") or 0, titles),
            "starts": max(live.get("starts") or 0, bio.get("starts") or 0), "top10": max(live.get("top10") or 0, bio.get("top10") or 0)}


def _legend_car(name, year):
    icon = engine.REAL_LIFE_CHAMPION_ICONS.get((year, name))
    if icon:
        number, bg, border, text = icon
        return {"number": number, "colors": {"bg": bg, "border": border, "text": text}}
    number, colors = engine.get_hof_number(name)
    if engine.REAL_MPD_HISTORY.get(year) == name and engine.REAL_MPD_NUMBERS.get(year):
        number = engine.REAL_MPD_NUMBERS[year]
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
    if kind == "team":
        champ_years = [y for y, r in engine.season_recap_history.items() if (r or {}).get("champion_team") == ref["t"] and int(y) <= year]
        price = 0.75 + 1.5 * len(champ_years) + (12 if ref["y"] in champ_years else 0)
        price += 0.1 * sum(_worth(_stars(d, year)) for d in _season_lineups(ref["y"]).get(ref["t"], []))
    elif kind == "moment":
        moment = _moment(ref)
        names = moment[2] if moment else [ref["d"]]
        price = 3 + 0.7 * sum(_worth(_stars(d, year)) for d in names) / len(names)
    else:
        worth = _worth(_stars(ref["d"], year))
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
            price = {"win": 3 + worth * 0.8, "hof": 20 + worth * 2.5}[kind]
    if is_legend(ref):
        price *= 0.5   # (there have always been plenty of these around)
    return round(price * (1 + 0.004 * min(100, max(0, year - ref["y"]))), 2)


def _worth(stars):
    return 0.12 * stars ** 1.15


# --- What's on a card ----------------------------------------------------------

def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _last(name):
    return engine.get_driver_last_name(name) or name


MOMENT_NAMES = {"photo": "Photo finish", "flip": "Flip", "fight": "Post-race fight"}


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
           "cars": [], "rookie": False, "rarity": RARITY[kind], "value": value(ref)}
    if is_legend(ref):
        out["legend"] = True
        out["cars"] = [_legend_car(name, year)]
        if kind == "champ":
            real = engine.REAL_LIFE_CHAMPIONS[year]
            team = real["owner"][1] if real.get("owner") and str(real["owner"][0]) == str(real["cup"][0]) else ""
            out.update(sub=team, team=team or None, right=_plural(real["cup"][2] or 0, "win"))
        elif kind == "win":
            out["sub"] = ref["m"]
        elif kind == "hof":
            total = _legend_totals(name)
            out["sub"] = (f"{_plural(total['titles'], 'title')}, " if total["titles"] else "") + _plural(total["wins"], "win")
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
    elif kind == "moment":
        moment, race = _moment(ref), _race(year, ref["r"]) or {}
        names = moment[2] if moment else [name]
        out.update(cars=[_race_car(race, d)[0] or _car(d, year) for d in names], sub=f"{MOMENT_NAMES[ref['m']]}, {race.get('race_name') or ''}",
                   name=" vs. ".join(_last(d) for d in names) if len(names) == 2 else name, moment=ref["m"])
        out["drivers"] = names
    if owned is not None:
        out["owned"] = owned.get(_key(ref), {}).get("n", 0)
    return out


def _render(refs):
    owned = owned_map()
    out = []
    for ref in refs:
        try:
            out.append(card(ref, owned))
        except Exception:   # history it was made from is gone (an edited league)
            continue
    return out


def card_detail(ref):
    """The back of the card, who's on it, and its value since it came out."""
    out = _render([ref])
    if not out:
        return None
    out = out[0]
    kind, year = ref["k"], ref["y"]
    lines, text = [], ""
    if is_legend(ref):
        total = _legend_totals(ref["d"])
        if kind == "champ":
            lines.append((f"Wins in {year}", engine.REAL_LIFE_CHAMPIONS[year]["cup"][2] or 0))
        lines += [("Career wins", total["wins"]), ("Championships", total["titles"])]
        lines += [(label, total[k]) for label, k in (("Starts", "starts"), ("Top 10s", "top10")) if total[k]]
        text = engine.get_driver_home(ref["d"]) if engine.get_real_driver_home(ref["d"]) else ""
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
    elif kind == "moment":
        moment = _moment(ref)
        lines = [(MOMENT_NAMES[ref["m"]], (_race(year, ref["r"]) or {}).get("race_name") or "")]
        text = moment[3] if moment else ""
    elif kind == "hof":
        stats = engine.career_stats.get(ref["d"]) or (engine.retired_record_of(ref["d"]) or {}).get("stats") or {}
        lines = [("Championships", stats.get("championships") or 0), ("Starts", stats.get("starts") or 0), ("Wins", stats.get("wins") or 0),
                 ("Top 5s", stats.get("top5") or 0), ("Top 10s", stats.get("top10") or 0), ("Laps led", f"{stats.get('laps_led') or 0:,}")]
        text = engine.get_driver_home(ref["d"]) or ""
    out["back"] = {"lines": [{"label": str(a), "value": str(b)} for a, b in lines], "text": text}
    mine = owned_map().get(_key(ref))
    out["got"] = mine.get("got") if mine else None
    out["sell"] = sell_price(ref) if mine else None
    out["history"] = [{"year": y, "value": value(ref, y)} for y in range(max(year, engine.league_start_year), engine.current_year + 1)]
    return out


# --- Packs ----------------------------------------------------------------------

LEGEND_SLOTS = {"win": 0.62, "hof": 0.16, "base": 0.08, "champ": 0.14}
LEGEND_HIT = {"champ": 0.60, "base": 0.12, "hof": 0.28}


def _legends_pack():
    refs, cards = _legend_refs(), []
    for slot in range(LEGENDS_PACK_CARDS):
        odds = LEGEND_HIT if slot == LEGENDS_PACK_CARDS - 1 else LEGEND_SLOTS
        kind = _rng.choices(list(odds), list(odds.values()))[0]
        cards.append(_rng.choice([r for r in refs if r["k"] == kind and r not in cards]))
    return cards


def _open_one(pack):
    """The five cards in a pack, best last."""
    if pack["y"] == LEGENDS:
        return _legends_pack()
    refs = season_set(pack["y"], pack.get("r") or 0)
    by = {k: [r for r in refs if r["k"] == k] for k in KINDS}
    if not by["base"]:
        return []
    cards, taken = [], set()

    def take(kind):
        left = [r for r in by[kind] if _key(r) not in taken]
        if not left:
            return False
        ref = _rng.choice(left)
        taken.add(_key(ref))
        cards.append(ref)
        return True

    # One or two of the others are from the National, Truck or ARCA Series.
    for slot in range(PACK_SIZE - 1):
        roll = _rng.random()
        if slot == 0 or (slot == 1 and _rng.random() < SECOND_LOWER):
            if take("lower"):
                continue
        take("win" if roll < 0.08 else "team" if roll < 0.24 else "base") or take("base")
    # The last card is usually something special.
    if pack.get("r") and _rng.random() < LEGEND_PULL:
        return cards + [_rng.choice(_legend_refs())]
    big = pack.get("big")
    odds = {"champ": 0.14 if big else 0.08, "hof": 0.10 if big else 0.06, "lchamp": 0.10, "moment": 0.24 if big else 0.20, "win": 0.36 if big else 0.30}
    roll, hit = _rng.random(), "base"
    for kind, chance in odds.items():
        if roll < chance:
            hit = kind
            break
        roll -= chance
    if not take(hit):
        take("win") or take("team") or take("base")
    return cards


def open_packs(count=1, index=None):
    """Open packs (the oldest first, or the one at `index`)."""
    tc = case()
    opened = []
    for _ in range(max(1, min(int(count), 50))):
        if not tc["packs"]:
            break
        pack = tc["packs"].pop(index if index is not None and 0 <= index < len(tc["packs"]) else 0)
        refs = _open_one(pack)
        fresh = [add_card(r) for r in refs]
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
# Packs cost a little more than their cards are worth on average, and a card
# sells for less than it's worth, so it takes a lucky pull or a driver who
# turns out great to come out ahead.

SELL_SHARE = 0.70
SHOP_MARKUP = 1.20
SHOP_CARDS = 6
SHOP_RACES = 4              # new stock every this many races
PACK_MARKUP = 1.05
PACK_MIN_PRICE = 5.0
SLOT_ODDS = {"win": 0.08, "team": 0.16, "base": 0.76}
HIT_ODDS = {"champ": 0.08, "hof": 0.06, "lchamp": 0.10, "moment": 0.20, "win": 0.30, "base": 0.26}


def money():
    return round(case().get("money") or 0, 2)


def _pay(amount):
    case()["money"] = round(money() + amount, 2)


def sell_price(ref):
    return max(0.05, round(value(ref) * SELL_SHARE, 2))


_price_cache = {"key": None, "prices": {}}


def pack_price(year):
    """About what a pack of that season's cards is worth, and a bit more."""
    _stars("", engine.current_year)   # (brings the career numbers up to date)
    key = (_star_cache["key"], sum(1 for r in engine.race_history or [] if r))
    if _price_cache["key"] != key:
        _price_cache.update(key=key, prices={})
    if year not in _price_cache["prices"]:
        sums = {}
        for ref in season_set(year):
            total = sums.setdefault(ref["k"], [0.0, 0])
            total[0] += value(ref)
            total[1] += 1
        average = {k: a / n for k, (a, n) in sums.items()}
        if not average.get("base"):
            return None
        worth = lambda odds, spare: sum(p * average.get(k, average.get(spare, average["base"])) for k, p in odds.items())
        if year == LEGENDS:
            _price_cache["prices"][year] = float(round(PACK_MARKUP * ((LEGENDS_PACK_CARDS - 1) * worth(LEGEND_SLOTS, "win") + worth(LEGEND_HIT, "champ"))))
            return _price_cache["prices"][year]
        lower = 1 + SECOND_LOWER
        price = PACK_MARKUP * ((PACK_SIZE - 1 - lower) * worth(SLOT_ODDS, "base") + lower * average.get("lower", average["base"])
                               + worth(HIT_ODDS, "win"))
        _price_cache["prices"][year] = float(round(max(PACK_MIN_PRICE, price)))
    return _price_cache["prices"][year]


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
            kind = _rng.choices(("base", "lower", "team", "win", "moment", "champ", "lchamp", "hof"), (32, 16, 10, 18, 10, 6, 4, 6))[0]
            season = LEGENDS if len(stock) == 0 else _rng.choice(years)   # (one legend at a time)
            options = [r for r in season_set(season) if r["k"] == kind]
            if not options:
                continue
            ref = _rng.choice(options)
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
    earned = round(sell_price(ref) * count, 2)
    mine["n"] -= count
    if not mine["n"]:
        case()["cards"].remove(mine)
    _pay(earned)
    return {"earned": earned, "money": money(), "owned": mine["n"]}, None


def sell_duplicates():
    """Sell every extra copy, keeping one of each."""
    earned, sold = 0, 0
    for c in case()["cards"]:
        if c["n"] > 1:
            earned += sell_price(c) * (c["n"] - 1)
            sold += c["n"] - 1
            c["n"] = 1
    if not sold:
        return None, "You don't have any duplicates."
    _pay(earned)
    return {"earned": round(earned, 2), "sold": sold, "money": money()}, None


def buy_pack(year):
    price = pack_price(year) if year in finished_seasons() + [engine.current_year, LEGENDS] else None
    if price is None:
        return None, "There aren't any packs from that season."
    if money() < price:
        return None, f"That pack costs ${price:,.0f}. You have ${money():,.2f}."
    _pay(-price)
    case()["packs"].append({"y": year, "r": 0, "label": f"{year} pack" if year else "Legends pack"})
    return {"money": money(), "index": len(case()["packs"]) - 1}, None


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
    return {"on": bool(is_on()), "packs": packs_waiting() if is_on() else 0, "fresh": fresh_pack_index() if is_on() else None}


def overview():
    """The Trading Cards page: packs waiting, every season's set and how
    much of it is owned."""
    tc = case()
    owned = owned_map()
    years = finished_seasons() + ([engine.current_year] if engine.current_year not in finished_seasons() else [])
    mine, legends = {}, {_key(r) for r in _legend_refs()}
    for key in owned:
        year = LEGENDS if key in legends else key[1]
        mine[year] = mine.get(year, 0) + 1
    sets = [{"year": y, "owned": mine.get(y, 0), "total": len(season_set(y))} for y in sorted(set(years) | set(mine) | {LEGENDS}, reverse=True)]
    packs = [{"label": p.get("label") or f"{p['y']} pack", "year": p["y"], "big": bool(p.get("big"))} for p in tc["packs"]]
    year = pick_year()
    return {"on": bool(is_on()), "packs": packs, "sets": sets, "cards": len(owned), "copies": sum(c["n"] for c in tc["cards"]),
            "duplicates": duplicates(), "money": money(),
            "duplicates_worth": round(sum(sell_price(c) * (c["n"] - 1) for c in tc["cards"] if c["n"] > 1), 2),
            "shop": {"packs": [{"year": s["year"], "price": pack_price(s["year"])} for s in sets if pack_price(s["year"])],
                     "cards": [{**c, "price": shop_price(from_id(c["id"]))} for c in _render(shop_stock())]},
            "value": round(sum(value(c) * c["n"] for c in tc["cards"]), 2),
            "pick": {"year": year, "options": pick_options(year)} if year else None}


def set_cards(year):
    refs = season_set(year)
    have = {_key(r) for r in refs}
    refs += [c for c in case()["cards"] if c["y"] == year and _key(c) not in have and not is_legend(c)]
    return {"year": year, "cards": _render(refs)}


def my_cards(driver=None, team=None):
    """Owned cards (of one driver, or one team), most valuable first."""
    cards = _render(case()["cards"])
    if driver:
        cards = [c for c in cards if driver == c["driver"] or driver in (c.get("drivers") or [])]
    if team:
        cards = [c for c in cards if c.get("team") == team]
    cards.sort(key=lambda c: (-c["value"], -c["year"], c["name"]))
    return cards
