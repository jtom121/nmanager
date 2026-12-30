"""Driver rivalries (since NMBeta 0.0.23.1).

Two drivers build up heat (0-100) by wrecking each other, fighting on pit
road, close finishes, title fights and taking each other's rides, in any
series. It cools a little every week. 25 is a Tension, 50 a Rivalry and 75 a
Feud. engine.driver_rivalries holds all of it:

  {"pairs": [{"id", "a", "b", "heat", "peak", "from": [year, week, series],
              "wrecks": {name: how many times he wrecked the other},
              "events": [{"y", "w", "s", "race", "track", "kind", "text",
                          "plus", "quotes": [[name, words]], "news"}],
              "graph": [[year, week, heat]], "end": {"y", "text"}}],
   "next": the next id, "used": quotes used lately, "seats": last season's rides}

The only effect on racing: when a crash collects a car near it, a rival close
by in the running order is a little likelier to be the one (never an extra
wreck), and a fight after the race is likelier between rivals.
Nothing here may ever stop a race: the hooks in engine.py ignore errors.
"""
import random
import re

from . import engine, news_quotes, rivalry_quotes

TENSION, RIVALRY, FEUD = 25, 50, 75
MAX_EVENTS = 30
MAX_ENDED = 150
CUTOFF_NEW = 3.0          # a pair this cool with no past is forgotten

# Heat for each thing, before the drivers' tempers.
HEAT = {"takeout": 27, "suspension": 8, "fight": 24, "contact": 9, "contact_out": 13,
        "photo": 10, "last_lap": 10, "one_two": 6, "title": 24, "title_close": 14, "ride": 17}


# How often an entry in the timeline has a quote (one or both drivers). What
# they told NASCAR News always shows.
QUOTED = {"contact": 0.2, "photo": 0.4, "last_lap": 0.4, "one_two": 0.2, "takeout": 0.6, "fight": 0.65,
          "ride": 0.6, "title": 0.8, "truce": 0.75, "mates": 0.5, "hurt": 0.75}


def _shown(kind):
    return 0 if random.random() >= QUOTED.get(kind, 0) else random.choice([1, 1, 2])


def data():
    d = engine.driver_rivalries
    if not isinstance(d, dict):
        d = engine.driver_rivalries = {}
    d.setdefault("pairs", [])
    d.setdefault("next", 1)
    d.setdefault("used", [])
    d.setdefault("seats", {})
    return d


def level(heat):
    return "Feud" if heat >= FEUD else "Rivalry" if heat >= RIVALRY else "Tension" if heat >= TENSION else ""


def find(a, b):
    return next((p for p in data()["pairs"] if p["a"] in (a, b) and p["b"] in (a, b)), None)


def rivals_of(name, minimum=RIVALRY):
    """{other driver: heat} for this driver's live rivalries."""
    out = {}
    for p in data()["pairs"]:
        if p["heat"] >= minimum and not p.get("end") and name in (p["a"], p["b"]):
            out[p["b"] if p["a"] == name else p["a"]] = p["heat"]
    return out


def _last(name):
    return engine._ln(name)


def _pronouns(name):
    return {"S": engine.get_pronoun(name, "subject").capitalize(), "s": engine.get_pronoun(name, "subject"),
            "o": engine.get_pronoun(name, "object"), "p": engine.get_pronoun(name, "possessive")}


def _temper(a, b):
    """How fast these two heat up: 0.75 (calm) to 1.35 (two hotheads)."""
    def aggression(n):
        return float((engine.get_driver_or_prospect_record(n)[0] or {}).get("aggression", 75) or 75)
    return max(0.75, min(1.35, 1 + ((aggression(a) + aggression(b)) / 2 - 75) / 60))


def quote(role, about):
    """Something nobody has said lately, about the driver `about`."""
    used = data()["used"]
    options = rivalry_quotes.QUOTES[role]
    fresh = [q for q in options if q not in used] or [q for q in options if q not in used[-len(options) // 2:]] or options
    text = random.choice(fresh)
    used.append(text)
    del used[:-160]
    return news_quotes._fill(text.replace("{n}", _last(about)), _pronouns(about))


def _teammates(a, b):
    team = engine.get_driver_team_name(a)
    return bool(team) and team not in ("Free Agent", "N/A") and team == engine.get_driver_team_name(b)


def add(a, b, kind, text, plus, quotes, series, week=None, race=None, track=None, year=None):
    """Something happened between these two. Things from the same race are
    one entry. quotes: [(speaker, role)]."""
    if not a or not b or a == b:
        return None
    d = data()
    year = engine.current_year if year is None else year
    week = engine.current_race if week is None else week
    pair = find(a, b)
    if pair is None:
        pair = {"id": d["next"], "a": a, "b": b, "heat": 0.0, "peak": 0.0, "from": [year, week, series],
                "wrecks": {}, "events": [], "graph": []}
        d["next"] += 1
        d["pairs"].append(pair)
    pair.pop("end", None)
    before = pair["heat"]
    plus = plus * (_temper(a, b) if plus > 0 else 1)
    if plus > 0 and before >= TENSION:
        plus *= 1.15                       # there's history
    # The hotter it is, the less room there is to climb.
    pair["heat"] = round(max(0.0, min(99.0, before + (plus * (1 - max(0, before - 40) / 130) if plus > 0 else plus))), 1)
    pair["peak"] = max(pair["peak"], pair["heat"])
    gained = pair["heat"] - before
    last = pair["events"][-1] if pair["events"] else None
    if last and [last["y"], last["w"], last["s"]] == [year, week, series] and race and last.get("race") == race:
        last["text"] = f"{last['text']} {text}"
        last["plus"] = round(last["plus"] + gained, 1)
        last["from"] = min(last["from"], before)
        if HEAT.get(kind, 0) >= HEAT.get(last["kind"], 0) and quotes:
            last["kind"], last["show"] = kind, max(last.get("show", 0), _shown(kind))
            last["quotes"] = [[who, quote(role, b if who == a else a)] for who, role in quotes]
    else:
        pair["events"].append({"y": year, "w": week, "s": series, "race": race, "track": track, "kind": kind, "text": text,
                               "plus": round(gained, 1), "from": before, "show": _shown(kind),
                               "quotes": [[who, quote(role, b if who == a else a)] for who, role in quotes]})
    if len(pair["events"]) > MAX_EVENTS:   # the first one and the biggest ones stay
        keep = pair["events"][1:-6]
        keep.remove(min(keep, key=lambda e: abs(e["plus"])))
        pair["events"] = pair["events"][:1] + keep + pair["events"][-6:]
    _plot(pair, year, week)
    return pair


def _plot(pair, year, week):
    graph = pair["graph"]
    if graph and graph[-1][:2] == [year, week]:
        graph[-1][2] = pair["heat"]
    else:
        graph.append([year, week, pair["heat"]])
    if len(graph) > 160:
        del graph[1:-120:2]


# --- After each race ---------------------------------------------------------

def _laps_left(lap, laps):
    left = (laps or 0) - (lap or 0)
    return "on the last lap" if left <= 0 else f"with {engine.news_plural(left, 'lap')} to go"


def after_race(series, session, events, race_name):
    """What this race did to everyone's rivalries."""
    results = session.get("race_results") or []
    by_name = {r.get("driver"): i for i, r in enumerate(results)}
    team_of = {r.get("driver"): r.get("team") for r in results}
    cars = {r.get("driver"): [r.get("number"), r.get("number_colors")] for r in results if r.get("number")}
    laps = int(session.get("race_laps") or 0)
    track = (session.get("track") or {}).get("name")
    where = dict(series=series, race=race_name, track=track)
    superspeedway = (session.get("track") or {}).get("type") == "superspeedway"

    def mates(a, b):
        if series == "cup":
            return bool(team_of.get(a)) and team_of.get(a) == team_of.get(b)
        return _teammates(a, b)

    def wrecked(pair, by):
        pair["wrecks"][by] = pair["wrecks"].get(by, 0) + 1

    for inc in sorted(session.get("incidents") or [], key=lambda i: i.get("lap") or 9999):
        lap, takeout = inc.get("lap"), inc.get("takeout")
        out = set(inc.get("dnf_drivers") or [])
        if takeout and takeout.get("by") in by_name and takeout.get("victim") in by_name:
            by, victim = takeout["by"], takeout["victim"]
            if not mates(by, victim):
                late = laps and (lap or 0) > laps * 0.85
                spot = by_name[victim] + 1
                text = f"{_last(by)} took out {_last(victim)} {_laps_left(lap, laps)}. {_last(victim)} finished {engine.ordinal(spot)}."
                pair = add(by, victim, "takeout", text, HEAT["takeout"] * (1.2 if late else 1) * (0.7 if superspeedway else 1),
                           [(victim, "victim"), (by, "by")], **where)
                wrecked(pair, by)
            continue
        starter = inc.get("driver")
        caught = [n for n in inc.get("drivers") or [] if n != starter and n in by_name]
        if inc.get("type") not in ("Crash", "Spin") or starter not in by_name or not 1 <= len(caught) <= 3:
            continue
        for other in caught:
            known = find(starter, other)
            # Most of the time it's forgotten by Tuesday.
            if mates(starter, other) or random.random() > (0.95 if known and known["heat"] >= 15 else 0.45):
                continue
            verb = "spun" if inc["type"] == "Spin" else "crashed"
            text = f"{_last(starter)} {verb} {_laps_left(lap, laps)} and collected {_last(other)}" + (", ending the race for both of them." if other in out and inc["type"] == "Crash"
                                                                                                      else ", who was out of the race." if other in out else ".")
            pair = add(starter, other, "contact", text, HEAT["contact_out" if other in out else "contact"] * (0.7 if superspeedway else 1),
                       [(other, "contact_v"), (starter, "contact_by")], **where)
            wrecked(pair, starter)

    for ev in events or []:
        names = ev.get("drivers") or []
        if ev.get("tag") == "Fight" and len(names) == 2:
            add(names[0], names[1], "fight", str(ev.get("text")), HEAT["fight"], [(names[0], "fight"), (names[1], "fight")], **where)

    for row in engine.suspension_history or []:
        if row.get("driver") in (session.get("new_suspensions") or []) and row.get("victim") and row.get("year") == engine.current_year \
                and row.get("race") == race_name and find(row["driver"], row["victim"]):
            games = row.get("races", row.get("length", 1))
            add(row["driver"], row["victim"], "suspension", f"NASCAR suspended {_last(row['driver'])} for {engine.news_plural(games, 'race')}.",
                HEAT["suspension"], [], **where)

    # The finish: only between two who already have something going, or a photo finish.
    if len(results) > 1:
        win, second = results[0].get("driver"), results[1].get("driver")
        known = find(win, second)
        warm = bool(known and known["heat"] >= 12 and not known.get("end"))
        margin = session.get("photo_finish_margin")
        if not mates(win, second) and not results[0].get("disqualified"):
            if margin and (warm or random.random() < 0.5):
                add(win, second, "photo", f"{_last(win)} beat {_last(second)} to the line by {margin:.3f} seconds.", HEAT["photo"],
                    [(second, "close_l"), (win, "close_w")], **where)
            elif warm and session.get("last_lap_pass"):
                add(win, second, "last_lap", f"{_last(win)} won it on a last-lap pass. {_last(second)} finished second.", HEAT["last_lap"],
                    [(second, "close_l"), (win, "close_w")], **where)
            elif known and known["heat"] >= TENSION and not known.get("end"):
                add(win, second, "one_two", f"{_last(win)} won, and {_last(second)} was right behind in second.", HEAT["one_two"],
                    [(second, "close_l"), (win, "close_w")], **where)

    # The number each of them ran, for the ones without a Cup ride.
    for p in data()["pairs"]:
        if not p.get("end"):
            for n in (p["a"], p["b"]):
                if n in cars and p["heat"] >= 10:
                    p.setdefault("cars", {})[n] = cars[n]

    # A bad injury can end the bad blood.
    for name in session.get("new_injuries") or []:
        for other, heat in rivals_of(name, 45).items():
            if random.random() < 0.35:
                add(name, other, "hurt", f"{_last(name)} was hurt in a crash, and {_last(other)} was one of the first to reach out.",
                    -min(35, heat * 0.45), [(other, "hurt")], **where)


def weekly():
    """Once a Cup week: everything cools off a little."""
    d = data()
    for p in d["pairs"]:
        if not p.get("end"):
            p["heat"] = round(max(0.0, p["heat"] - max(0.25, p["heat"] * 0.007)), 1)
    d["pairs"] = [p for p in d["pairs"] if p.get("end") or p["heat"] > CUTOFF_NEW or p["peak"] >= RIVALRY]
    for p in d["pairs"]:
        if not p.get("end") and p["heat"] <= 8 and p["peak"] >= RIVALRY:
            _end(p, "It cooled off")


def _end(pair, text, year=None):
    pair["end"] = {"y": engine.current_year if year is None else year, "text": text}
    pair["heat"] = 0.0


# --- Between seasons ---------------------------------------------------------

def _title_fight(rows, series, year, week, race):
    rows = [r for r in rows or [] if r.get("driver")]
    if len(rows) < 2:
        return
    champ, second = rows[0], rows[1]
    gap = (champ.get("points") or 0) - (second.get("points") or 0)
    if not 0 <= gap <= 12 or _teammates(champ["driver"], second["driver"]):
        return
    a, b = champ["driver"], second["driver"]
    how = f"by {engine.news_plural(gap, 'point')}" if gap else "on a tiebreaker"
    add(a, b, "title", f"{_last(a)} won the championship {how}. {_last(b)} finished second.", HEAT["title"] if gap <= 5 else HEAT["title_close"],
        [(b, "title_l"), (a, "title_w")], series, week=week, race=race, year=year)


def season_end():
    """The season just finished (before silly season): the title fights."""
    year = engine.current_year
    week = max(0, len(engine.schedule) - 1)
    d = data()
    try:
        _title_fight(engine.standings_history.get(year), "cup", year, week, "The championship")
    except Exception:
        pass
    for key in engine.ALL_LOWER_SERIES_KEYS:
        try:
            _title_fight(engine.get_lower_series_standings_rows(key, year=year), key, year, week, "The championship")
        except Exception:
            continue
    d["seats"] = {f"{t['name']}|{s.get('number')}": s["driver"] for t in engine.teams if not t.get("closed")
                  for s in t.get("seats") or [] if s.get("driver") and engine.is_chartered_seat(s)}


def _active_names():
    return {x.get("name") for x in list(engine.drivers) + list(engine.prospects)} | set(engine.free_agents)


def season_start():
    """Silly season is over and the new year is set: who took whose ride,
    who ended up on the same team, who's gone, and who made up."""
    d = data()
    now, seated = {}, engine.get_cup_seat_holder_names()
    for t in engine.teams:
        for s in t.get("seats") or []:
            if s.get("driver"):
                now[f"{t['name']}|{s.get('number')}"] = s["driver"]
    active, retired = _active_names(), engine.get_retired_driver_names()
    old = engine.current_year - 1
    off = dict(week=len(engine.schedule), year=old, race="Silly season")
    for key, was in (d.get("seats") or {}).items():
        new = now.get(key)
        # Only a driver who's still around and got nothing for it.
        if new and new != was and was in active and was not in retired and was not in seated and new not in (d["seats"] or {}).values():
            team, number = key.rsplit("|", 1)
            add(new, was, "ride", f"{team} moved on from {_last(was)} and gave {_last(new)} the #{number}.", HEAT["ride"],
                [(was, "ride_l"), (new, "ride_n")], "cup", **off)
    d["seats"] = {}
    for p in list(d["pairs"]):
        if p.get("end"):
            continue
        a, b = p["a"], p["b"]
        gone = next((n for n in (a, b) if n in retired or n not in active), None)
        if gone:
            _end(p, f"{_last(gone)} retired" if gone in retired else f"{_last(gone)} left racing", old)
            continue
        if p["heat"] >= TENSION and _teammates(a, b) and not p.get("mates"):
            p["mates"] = True
            add(a, b, "mates", f"{_last(a)} and {_last(b)} are teammates now at {engine.get_driver_team_name(a)}.", -p["heat"] * 0.35,
                [(a, "mates"), (b, "mates")], "cup", **off)
        elif not _teammates(a, b):
            p.pop("mates", None)
            if p["heat"] >= RIVALRY and random.random() < 0.10:
                add(a, b, "truce", f"{_last(a)} and {_last(b)} sat down over the winter and settled it.", -p["heat"] * 0.6,
                    [(a, "truce"), (b, "truce")], "cup" if {a, b} <= seated else p["events"][-1]["s"], **off)
        # A winter apart helps.
        p["heat"] = round(p["heat"] * 0.9, 1)
        _plot(p, engine.current_year, 0)
    ended = sorted((p for p in d["pairs"] if p.get("end")), key=lambda p: -p["peak"])
    drop = {p["id"] for p in ended if p["peak"] < RIVALRY} | {p["id"] for p in ended[MAX_ENDED:]}
    d["pairs"] = [p for p in d["pairs"] if p["id"] not in drop and (p.get("end") or p["heat"] > CUTOFF_NEW or p["peak"] >= RIVALRY)]


# --- On the track ------------------------------------------------------------

def swap_in_rival(starter, chosen, pool, order):
    """A crash collects the cars in `chosen` (picked at random from `pool`).
    Now and then one of them is the starter's rival instead, if he's close by
    in the running order. Same number of cars either way."""
    if not chosen or not data()["pairs"]:
        return chosen
    rivals = rivals_of(starter.get("driver"), 15)
    if not rivals:
        return chosen
    spot = {id(r): i for i, r in enumerate(order)}
    near = [r for r in pool if r.get("driver") in rivals and not any(r is c for c in chosen)
            and abs(spot.get(id(r), 99) - spot.get(id(starter), -99)) <= 15]
    if near:
        rival = max(near, key=lambda r: rivals[r["driver"]])
        if random.random() < (0.6 if rivals[rival["driver"]] >= FEUD else 0.5 if rivals[rival["driver"]] >= RIVALRY else 0.4):
            return [rival] + list(chosen)[1:]
    return chosen


def takeout_chance(a, b, usual):
    """How likely this crash is told as one taking out the other."""
    heat = (find(a, b) or {}).get("heat", 0)
    return max(usual, 0.55) if heat >= RIVALRY else max(usual, 0.4) if heat >= TENSION else usual


def fight_pair(pairs):
    """One of these (a, b, ...) pairs, rivals first more often than not."""
    hot = [p for p in pairs if (find(p[0], p[1]) or {}).get("heat", 0) >= TENSION]
    return random.choice(hot if hot and random.random() < 0.6 else pairs)


# --- NASCAR News -------------------------------------------------------------

def _said(paragraph, names):
    """(name, words) for a quote paragraph by one of these drivers."""
    spans = list(news_quotes._SPAN.finditer(paragraph))
    if not spans:
        return None
    after = paragraph[spans[0].end():]
    after = news_quotes._SPAN.sub(" ", after)
    found = sorted((after.find(_last(n)), n) for n in names if _last(n) in after)
    if not found or not re.search(r"\b(said|told|added|asked|says)\b", after):
        return None
    words = " ".join(s.group(1).strip() for s in spans).strip()
    return found[0][1], words.rstrip(",.")


def capture_news(stories):
    """This week's edition is out: what the drivers told NASCAR News about it
    replaces what we had them saying."""
    year, week = engine.current_year, engine.current_race - 1
    for p in data()["pairs"]:
        ev = p["events"][-1] if p["events"] else None
        if not ev or [ev["y"], ev["w"]] != [year, week] or ev.get("news"):
            continue
        names = (p["a"], p["b"])
        for story in stories or []:
            text = f"{story.get('headline') or ''}\n{story.get('article') or ''}" if isinstance(story, dict) else ""
            if not all(n in text for n in names) or not any(n in str(story.get("headline")) for n in names):
                continue
            quotes = []
            for para in str(story.get("article") or "").split("\n\n"):
                hit = _said(para, names)
                if hit and hit[0] not in [q[0] for q in quotes]:
                    quotes.append([hit[0], hit[1]])
            if quotes:
                ev["quotes"], ev["news"] = quotes, story.get("headline")
                break


def _race_words(ev):
    race = str(ev.get("race") or "the race")
    return race if race.lower().startswith("the ") else f"the {race}"


def news_story(big_only=False):
    """Last week's biggest moment between two rivals. big_only: only when it
    just became a Rivalry or a Feud."""
    year, week = engine.current_year, engine.current_race - 1
    best = None
    for p in data()["pairs"]:
        ev = p["events"][-1] if p["events"] else None
        if not ev or [ev["y"], ev["w"]] != [year, week] or ev["plus"] <= 0 or p.get("end") or not ev.get("quotes") or p["heat"] < RIVALRY - 2:
            continue
        stepped = level(p["peak"]) != level(ev["from"]) and p["heat"] >= p["peak"] - 3
        if big_only and not stepped:
            continue
        rank = (stepped, ev["s"] == "cup", ev["plus"])
        if best is None or rank > best[0]:
            best = (rank, p, ev, stepped)
    if not best:
        return None
    _rank, p, ev, stepped = best
    a, b = ev["quotes"][0][0], p["b"] if ev["quotes"][0][0] == p["a"] else p["a"]
    race, feud, first = _race_words(ev), p["heat"] >= FEUD - 2, p["events"][0]
    label = "" if ev["s"] == "cup" else f"{engine._news_series_label(ev['s'])}: "
    if stepped and feud:
        head = random.choice([f"It's officially a feud between {a} and {b} after {race}.",
                              f"{a} and {b} have had enough of each other.",
                              f"{a} and {b} are at it again, and it's getting ugly."])
    else:
        head = random.choice([f"There's a rivalry brewing between {a} and {b}.",
                              f"{a} and {b} are not getting along after {race}.",
                              f"Don't expect {a} and {b} to carpool anytime soon."])
    count = sum(p["wrecks"].values())
    since = f"in {first['y']}" if first["y"] != year else None
    paras = [random.choice(["Some drivers just can't get away from each other.",
                            "NASCAR is a long season, and some guys make it longer.",
                            "There are about 40 cars on the track every week. These two only seem to find one.",
                            "Every sport needs a good rivalry. NASCAR might have one."]) + f" {ev['text']}"]
    lines = ev["quotes"]
    paras.append(news_quotes.quote_paragraph(lines[0][1], _last(lines[0][0]), "told NASCAR News"))
    if len(lines) > 1:
        paras.append(random.choice([f"We asked {_last(lines[1][0])} about it, too. ", f"{_last(lines[1][0])} had a chance to respond. ", "", ""])
                     + news_quotes.quote_paragraph(lines[1][1], _last(lines[1][0])))
    if since and first is not ev:
        where = str(first.get("race") or "")
        paras.append(f"This one goes back to {first['y']}" + (f", when it started at {first['track']}" if first.get("track") else "")
                     + "." + (f" They've wrecked each other {engine.news_plural(count, 'time')} since then." if count > 1 else ""))
    elif count > 1:
        paras.append(f"They've now wrecked each other {engine.news_plural(count, 'time')} this season.")
    if engine.current_race < len(engine.schedule):
        track = engine.schedule[engine.current_race].get("name")
        paras.append(random.choice([f"The Cup Series heads to {track} this weekend. Bring popcorn.",
                                    f"Next up is {track}. We'll see if they make it through that one.",
                                    f"They'll be back on the same track this weekend at {track}. Keep an eye on those two.",
                                    f"Next stop, {track}. NASCAR officials might want to park them on opposite ends of the garage."])
                     if ev["s"] == "cup" else random.choice(["They'll see each other again soon enough.", "Something tells us this one isn't over.",
                                                             "Don't be surprised if you hear about these two again."]))
    story = engine._news_story(label + head, paras)
    story["category"] = "RIVALRIES"
    return story


# --- The pages ---------------------------------------------------------------

def _car(name, pair):
    number, colors = (pair.get("cars") or {}).get(name) or (None, None)
    if engine.get_seat_for_driver(name):
        number, colors = engine.get_driver_number(name), engine.get_number_colors_for_driver(name)
    team = engine.get_driver_team_name(name)
    return {"driver": name, "last": _last(name), "number": number, "number_colors": colors,
            "team": team if team not in (None, "Free Agent", "N/A") else None}


def _series_of(pair, seated):
    return "cup" if pair["a"] in seated and pair["b"] in seated else pair["events"][-1]["s"]


def _years(pair):
    first = pair["from"][0]
    last = pair["end"]["y"] if pair.get("end") else engine.current_year
    return first, last


def _row(pair):
    first, last = _years(pair)
    recent = pair["events"][-1]
    ago = (engine.current_year - recent["y"]) * len(engine.schedule) + engine.current_race - recent["w"]
    return {"id": pair["id"], "a": _car(pair["a"], pair), "b": _car(pair["b"], pair), "heat": round(pair["heat"]),
            "level": level(pair["heat"]), "rising": recent["plus"] > 0 and ago <= 3, "since": first, "until": last,
            "seasons": last - first + 1, "peak": round(pair["peak"]), "peak_level": level(pair["peak"]),
            "end": (pair.get("end") or {}).get("text")}


def page():
    pairs = data()["pairs"]
    live = sorted((p for p in pairs if not p.get("end") and p["heat"] >= TENSION), key=lambda p: -p["heat"])
    seated = engine.get_cup_seat_holder_names()
    groups = {}
    for p in live[1:]:
        groups.setdefault(_series_of(p, seated), []).append(_row(p))
    order = ["cup"] + [k for k in engine.ALL_LOWER_SERIES_KEYS]
    label = lambda k: "Cup Series" if k == "cup" else engine.LOWER_SERIES_LABELS.get(k, k)
    best = sorted((p for p in pairs if p["peak"] >= RIVALRY + 10), key=lambda p: (-p["peak"], -len(p["events"])))[:15]
    return {"hottest": {**_row(live[0]), "series": label(_series_of(live[0], seated))} if live else None,
            "series": [{"key": k, "label": label(k), "rows": groups[k][:15]} for k in sorted(groups, key=lambda k: order.index(k) if k in order else 99)],
            "greatest": [_row(p) for p in best]}


def story(pair_id, races):
    """One rivalry, start to finish. races: every (series, [names in finishing order])."""
    pair = next((p for p in data()["pairs"] if p["id"] == pair_id), None)
    if not pair:
        return None
    a, b = pair["a"], pair["b"]
    met = ahead_a = 0
    wins = {a: 0, b: 0}
    for order in races:
        if a in order and b in order:
            met += 1
            ahead_a += order.index(a) < order.index(b)
            for n in (a, b):
                wins[n] += order[0] == n
    label = lambda k: None if k == "cup" else engine.LOWER_SERIES_LABELS.get(k, k)
    events = [{"year": e["y"], "race": e.get("race"), "track": e.get("track"), "series": label(e["s"]), "text": e["text"], "plus": round(e["plus"]),
               "quotes": [{"by": _last(who), "text": text} for who, text in (e.get("quotes") or [])[:None if e.get("news") else e.get("show", 2)]], "news": e.get("news")}
              for e in reversed(pair["events"])]
    weeks = max(1, len(engine.schedule))
    now = [] if pair.get("end") or pair["graph"][-1][:2] == [engine.current_year, engine.current_race] else [[engine.current_year, engine.current_race, pair["heat"]]]
    return {**_row(pair), "graph": [[round(y + min(w, weeks) / weeks, 3), round(h)] for y, w, h in pair["graph"] + now],
            "met": met, "ahead": [ahead_a, met - ahead_a], "wins": [wins[a], wins[b]],
            "wrecks": [pair["wrecks"].get(a, 0), pair["wrecks"].get(b, 0)], "events": events}
