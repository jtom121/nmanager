"""Season documentaries (since NMBeta 0.0.24.0): the story of a finished
season in chapters, on History > Documentaries.

Every fact comes from the season's results; only the drivers' quotes are made
up, like the ones in NASCAR News. Nothing's saved but the season's biggest
rivalry (engine.season_feuds, since rivalries.py forgets old ones), so any
finished season has one, and it reads the same every time.

The voice is the user's own, from the news stories he wrote: short, dry
sentences, plain words, a small joke at the end. No drama, no big closing
lines, no lists of three.
"""
import random
import re

from . import crew_chiefs, engine, trading_cards

MIDDLE = 4      # chapters between the opening and the last ones


def _ord(n):
    return engine.ordinal(n)


NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def _n(n):
    return NUMBERS[n] if 0 <= n <= 10 else f"{n:,}"


def _count(n, word):
    return f"{_n(n)} {word}{'' if n == 1 else 's'}"


def _and(items):
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _cap(text):
    return text[:1].upper() + text[1:]


class Season:
    """A finished season's numbers, and the wording for its documentary."""

    def __init__(self, year):
        self.year = year
        self.races = [r for r in trading_cards._races(year) if r and r.get("results")]
        self.table = engine.standings_history.get(year) or []
        self.place = {r["driver"]: r.get("position") or i for i, r in enumerate(self.table, start=1)}
        self.row = {r["driver"]: r for r in self.table}
        self.recap = engine.season_recap_history.get(year) or {}
        self.champion = self.recap.get("champion") or self.table[0]["driver"]
        self.wins = {}
        for i, r in enumerate(self.races):
            self.wins.setdefault(r.get("winner"), []).append(i)
        self.rng = random.Random(f"{engine.league_rng_key()}:doc:{year}")
        self.spoken = set()
        self.told = set()   # what's been said already: (driver, "year") or ("race", index)

    def pick(self, key, options):
        """One of the ways to say it. Two seasons in a row never use the same."""
        start = random.Random(f"{engine.league_rng_key()}:doc:{key}").randrange(len(options))
        return options[(start + self.year) % len(options)]

    def order(self, race):
        return [r.get("driver") for r in self.races[race]["results"]]

    def finish(self, name, race):
        order = self.order(race)
        return order.index(name) + 1 if name in order else None

    def result(self, name, race):
        return next((r for r in self.races[race]["results"] if r.get("driver") == name), {})

    def badge(self, name, race=None):
        r = self.result(name, race) if race is not None else {}
        row = r if r.get("number") is not None else self.row.get(name) or {}
        return {"driver": name, "number": row.get("number"), "number_colors": row.get("number_colors") or engine.get_number_colors_for_driver(name)}

    def quote(self, key, name, pairs, **words):
        """“First part,” he told NASCAR News, “the joke.”"""
        free = [p for p in pairs if p not in self.spoken] or pairs
        first, joke = self.pick(key, free)
        self.spoken.add((first, joke))
        return {"by": engine._ln(name), "first": first.format(**words), "then": joke.format(**words)}


def _he(name, form="subject"):
    return engine.get_pronoun(name, form)


def _He(name, form="subject"):
    return _cap(_he(name, form))


def _race(r):
    name = str(r.get("race_name") or r.get("track"))
    return name if re.match(r"(the|nascar)\b", name, re.I) else f"the {name}"


def _how(race):
    """How it ended, if there's something to say."""
    if race.get("photo_finish_note"):
        return "photo"
    if race.get("last_lap_pass_note"):
        return "pass"
    if race.get("final_lap_caution_note"):
        return "yellow"
    return None


# --- A little more about it. Each returns a paragraph (or None), once per film. ----

def _once(s, key, options):
    """One of these, but only the first time in a film."""
    if key in s.told:
        return None
    s.told.add(key)
    return s.pick(key, options)


def _race_more(s, i, intro=False):
    """How a race went: who else was up there, and who led (intro: and who
    won, when the chapter's about somebody else)."""
    if ("race", i) in s.told:
        return None
    s.told.add(("race", i))
    race, w = s.races[i], s.races[i]["winner"]
    last, second, led = engine._ln(w), race["results"][1]["driver"], s.result(w, i).get("laps_led") or 0
    most, n, laps = race.get("most_laps_led_driver"), race.get("most_laps_led") or 0, race.get("race_laps") or 0
    out = [f"{w} won the race."] if intro else []
    if most and most != w and n >= 20 and s.finish(most, i):
        his = f"{last} {'only ' if led * 3 < n else ''}led {_n(led)}" if led else f"{last} wasn't out front for long"
        if most == second:
            out.append(f"{most} led {n} laps, which was the most of anybody, and finished second. {his}.")
        else:
            out.append(f"{most} led the most laps with {n}, but {_he(most)} finished {_ord(s.finish(most, i))}. {his}, and {second} finished second.")
    elif led and laps:
        out.append(f"{last} led {_n(led)} of the {laps} laps, and {second} finished second.")
    else:
        out.append(f"{second} finished second.")
    changes = race.get("lead_changes") or 0
    if changes >= 30:
        out.append(f"The lead changed hands {changes} times.")
    elif 0 < changes <= 8 and laps:
        out.append(f"There were only {_count(changes, 'lead change')} all day.")
    return " ".join(out)


def _year_more(s, d, wins=False):
    """The kind of season he had."""
    row = s.row.get(d)
    if not row or (d, "year") in s.told or (row.get("starts") or 0) < 10:
        return None
    s.told.add((d, "year"))
    last, five, ten = engine._ln(d), row.get("top5") or 0, row.get("top10") or 0
    ran = [f for f in (s.finish(d, i) for i in range(len(s.races))) if f]
    if not ran:
        return None
    if not ten:
        first = f"{last} didn't have a top ten all year. {_His(d)} best finish was {_ord(min(ran))}."
    elif not five:
        first = f"{last} had {_count(ten, 'top ten')}, but none of them were top fives."
    else:
        first = [f"{last} had {_count(five, 'top five')} and {_count(ten, 'top ten')}.",
                 f"In {_n(len(ran))} races, {last} had {_count(five, 'top five')} and {_count(ten, 'top ten')}.",
                 f"{last} finished with {_count(ten, 'top ten')}, and {'all' if five == ten and ten > 1 else _n(five)} of those {'was a top five' if five == 1 else 'were top fives'}." if ten > 1
                 else f"{last} had one top ten, and it was a top five."]
        first = first[(sum(map(ord, d)) + s.year) % 3]
    out = [first]
    if wins and len(s.wins.get(d, [])) > 1:
        out.append(f"{_He(d)} won {_count(len(s.wins[d]), 'race')}.")
    average = sum(ran) / len(ran)
    before = next((x.get("position") or i for i, x in enumerate(engine.standings_history.get(s.year - 1) or [], start=1) if x["driver"] == d and (x.get("starts") or 0) >= 20), None)
    now = s.place.get(d)
    if before and now and abs(before - now) >= 6:
        out.append(f"{_He(d)} was {_ord(before)} in points the year before, so it was {'a step up' if now < before else 'a step back'}.")
    else:
        joke = _once(s, "good", [f"{_He(d)} was usually around at the end."]) if average <= 12 \
            else _once(s, "bad", ["There were some long afternoons in there.", "Some of those Sundays took a while.", "It wasn't always a fun ride home."]) if average >= 20 else None
        out.append(f"{_His(d)} average finish was {average:.1f}." + (f" {joke}" if joke else ""))
    return " ".join(out)


def _plus(paras, *more):
    return paras + [m for m in more if m]


# --- The chapters. Each returns (how good, when, chapter) or None. ----------------

def _spread(s):
    """The first few weeks after the opener."""
    early = [r["winner"] for r in s.races[1:5]]
    if len(early) < 4:
        return None
    if len(set(early)) == 4:
        return f"{_and(early)} won the next four."
    top = max(early, key=early.count)
    others = list(dict.fromkeys(n for n in early if n != top))
    return f"{top} won {'all four' if not others else _n(early.count(top))} of the next four" + (f", and {_and(others)} got the other{'s' if len(others) > 1 else ''}." if others and early.count(top) + len(others) == 4 else ".")


def _opening(s):
    race, w = s.races[0], s.races[0]["winner"]
    last, start = engine._ln(w), s.result(w, 0).get("start")
    first = [s.pick("open", [
        f"The season started at {race['track']}, and {w} won {_race(race)}.",
        f"{w} won {_race(race)} to start the year.",
        f"{_cap(_race(race))} went to {w}. {_He(w)} had a whole year to talk about it.",
        f"The first trophy of the year went to {w}, who won {_race(race)}."])]
    how = _how(race)
    if isinstance(start, int) and start >= 15:
        first.append(f"{_He(w)} started {_ord(start)}, so it took a while.")
    elif start == 1:
        first.append(f"{_He(w)} started on the pole, too.")
    if race.get("first_time_winner"):
        first.append(f"It was the first win of {_he(w, 'possessive')} career.")
    if how == "photo":
        first.append(s.pick("open-photo", ["They needed a photo to figure out who won.", "It was close enough that they had to look at a picture."]))
    elif how == "pass":
        first.append(s.pick("open-pass", [f"{last} took the lead on the last lap, which is a good time to do it.", f"{last} only passed for the win on the last lap."]))
    elif how == "yellow":
        first.append(s.pick("open-yellow", ["It ended under yellow, so the last lap was pretty quiet.", "The race ended under caution, which nobody buys a ticket for."]))
    paras = [" ".join(first)]
    before = engine.standings_history.get(s.year - 1) or []
    champ = before[0]["driver"] if before else None
    if champ and champ in s.place and champ != w and s.finish(champ, 0):
        spot = s.finish(champ, 0)
        paras.append(f"{champ} won the championship the year before. {_He(champ)} finished {_ord(spot)} in the opener"
                     + (s.pick("open-champ", [", which isn't how you draw it up.", ". It's a long season, though."]) if spot > 20 else " and looked like the same driver." if spot <= 5 else "."))
    early = s.races[:8]
    count = {n: sum(1 for r in early if r["winner"] == n) for n in s.wins}
    hot = max(count, key=lambda n: (count[n], n == s.champion))
    if count[hot] >= 3 or (count[hot] == 2 and hot == w):
        paras.append(f"{hot} already had {_count(count[hot], 'win')} after {_n(len(early))} races.")
    return {"when": 0, "about": {w}, "title": s.pick("open-title", [f"{last} gets there first", "Off to the races", f"A good start for {last}", "One down"]),
            "art": {"kind": "wins", "rows": [{**s.badge(r["winner"], i), "track": r["track"]} for i, r in enumerate(s.races[:5])]},
            "paragraphs": paras[:1] + _plus([], _race_more(s, 0)) + paras[1:] + _plus([], _spread(s)),
            "quote": s.quote("open-q", w, [
                ("You want to win this one more than any of them", "The other ones are nice too"),
                ("I haven't stopped smiling since the checkered flag", "My face is starting to hurt"),
                ("We've got a whole season left", "I'd be fine if it ended today, though"),
                ("I told my crew I'd buy dinner if we won", "They picked the most expensive place in town"),
                ("I'm going to try not to think about it for too long", "Maybe a month or so")])}


def _first_win(s):
    firsts = [i for i, r in enumerate(s.races) if i and r.get("first_time_winner")]   # (the opener has its own chapter)
    if not firsts:
        return None
    def odds(i):
        w = s.races[i]["winner"]
        return (s.result(w, i).get("start") or 1) + (s.place.get(w) or 40) * 1.2
    i = max(firsts, key=odds)
    race, w = s.races[i], s.races[i]["winner"]
    last, start = engine._ln(w), s.result(w, i).get("start") or 1
    text = [s.pick("first", [
        f"{w} had never won a Cup race. Then came {_race(race)}.",
        f"Nobody had {w} circled at {race['track']}. {_He(w)} won {_race(race)} anyway, the first win of {_he(w, 'possessive')} career.",
        f"{w} won for the first time at {_race(race)}."])]
    if start >= 12:
        text.append(f"{_He(w)} started {_ord(start)}, so there was a lot of traffic.")
    elif start == 1:
        text.append(f"{_He(w)} started on the pole and didn't give it back.")
    how = _how(race)
    if how == "pass":
        text.append(f"{_He(w)} got the lead on the last lap.")
    elif how == "photo":
        text.append("It was a photo finish, just to make it harder.")
    elif how == "yellow":
        text.append("It ended under yellow.")
    elif race.get("weather_note") and "short" in race["weather_note"]:
        text.append("Rain ended it early.")
    paras = [" ".join(text)]
    end = s.place.get(w)
    if end:
        more = len(s.wins[w]) - 1
        paras.append(f"{last} " + (f"won {_count(more, 'more race')} after that and " if more else "") + f"finished {_ord(end)} in points.")
    others = [j for j in firsts if s.races[j]["winner"] != w]
    if others:
        names = _and(dict.fromkeys(s.races[j]["winner"] for j in others[:2]))
        paras.append(f"{names} got {'their' if len(set(s.races[j]['winner'] for j in others[:2])) > 1 else _he(s.races[others[0]]['winner'], 'possessive')} first win{'s' if len(others[:2]) > 1 else ''} that year too.")
    return {"score": 55 + min(40, odds(i) * 0.6), "when": i, "about": {w},
            "title": s.pick("first-title", [f"{last} finally wins one", f"First time for {last}", "Somebody new", f"Who had {last}?"]),
            "art": {"kind": "climb", "car": s.badge(w, i), "from": _ord(start), "to": "1st", "note": race.get("race_name")},
            "paragraphs": lambda: paras[:1] + _plus([], _race_more(s, i)) + paras[1:2] + _plus([], _year_more(s, w)) + paras[2:],
            "quote": s.quote("first-q", w, [
                ("I kept waiting for somebody to pass me", "I'm glad nobody did"),
                ("I've got about 400 texts on my phone", "I think I know half of those people"),
                ("I've been practicing my burnout for years", "I'd just never had anywhere to use it"),
                ("I didn't know where to go after the race", "Somebody had to give me directions to victory lane"),
                ("My mom already called dibs on the trophy", "I haven't even brought it home yet"),
                ("I guess people have to stop asking me when I'm going to win", "Now they'll ask when I'm going to win another one")])}


def _drought(s):
    best = None
    for i, r in enumerate(s.races):
        m = re.search(r"snapped an? ([\d,]+)-race winless streak", str(r.get("winner_note") or ""))
        if m and int(m.group(1).replace(",", "")) >= 50:
            n = int(m.group(1).replace(",", ""))
            if best is None or n > best[0]:
                best = (n, i)
    if not best:
        return None
    n, i = best
    race, w = s.races[i], s.races[i]["winner"]
    last = engine._ln(w)
    paras = [s.pick("drought", [
        f"{w} went {n} races without a win.",
        f"It had been {n} races since {w} won one.",
        f"{w} hadn't won in {n} races, and people had started to bring it up."]) + " " + s.pick("drought-end", [
            f"It ended at {_race(race)}.", f"{_cap(_race(race))} took care of that.", f"Then {_he(w)} won {_race(race)}."])]
    start, end = s.result(w, i).get("start"), s.place.get(w)
    if start:
        paras.append(f"{last} started {_ord(start)} that day" + (f" and finished the season {_ord(end)} in points." if end else "."))
    return {"score": 45 + min(45, n * 0.3), "when": i, "about": {w}, "title": s.pick("drought-title", [f"{n} races later", f"{last} remembers how", "It's been a while"]),
            "art": {"kind": "big", "car": s.badge(w, i), "number": str(n), "label": "races between wins"}, "paragraphs": lambda: paras[:1] + _plus([], _race_more(s, i)) + paras[1:] + _plus([], _year_more(s, w, wins=True)),
            "quote": s.quote("drought-q", w, [
                ("I forgot how heavy these trophies are", "I'm not complaining"),
                ("Everybody kept telling me it'd happen when I least expected it", "I'd been expecting it every week"),
                ("I had to dust off the shelf", "There was a lot of dust"),
                ("I never forgot how to win", "I just hadn't done it in a while")])}


def _feud_of(year):
    """The season's biggest Cup rivalry: {"a", "b", "from", "to", "events"}."""
    from . import rivalries
    best = None
    for p in rivalries.data().get("pairs") or []:
        mine = [e for e in p["events"] if e["y"] == year and e["s"] == "cup" and e["kind"] in ("takeout", "fight", "contact") and e.get("race")]
        heat = sum(e["plus"] for e in mine) + 25 * sum(1 for e in mine if e["kind"] in ("takeout", "fight"))
        if len(mine) >= 2 and heat >= 55 and (best is None or heat > best[0]):
            best = (heat, p, mine)
    if not best:
        return None
    heat, p, mine = best
    keep = sorted(sorted(mine, key=lambda e: -e["plus"])[:3], key=lambda e: e["w"])
    return {"a": p["a"], "b": p["b"], "from": round(keep[0]["from"]), "to": round(min(100, keep[-1]["from"] + keep[-1]["plus"])), "heat": round(heat),
            "events": [{"w": e["w"], "race": e["race"], "track": e.get("track"), "kind": e["kind"], "text": e["text"], "quotes": [list(q) for q in e.get("quotes") or []]} for e in keep]}


def season_end():
    """The season's over: remember its biggest rivalry."""
    feud = _feud_of(engine.current_year)
    if feud:
        engine.season_feuds[str(engine.current_year)] = feud


def _rivalry(s):
    f = (engine.season_feuds or {}).get(str(s.year)) or _feud_of(s.year)
    if not f:
        return None
    a, b = f["a"], f["b"]
    la, lb = engine._ln(a), engine._ln(b)
    paras = [s.pick("feud", [
        f"{a} and {b} did not get along this year.",
        f"Don't invite {a} and {b} to the same party.",
        f"Rubbin's racing, but {a} and {b} did a lot of it.",
        f"{a} and {b} kept finding each other."])]
    lead = [("It started at {}.", "It got worse at {}.", "Then they got to {}."), ("The first time was at {}.", "They did it again at {}.", "They weren't done. Next was {}."), ("Things went wrong at {}.", "Then they went wrong at {}.", "It happened again at {}.")]
    lead = s.pick("feud-lead", lead)
    for i, e in enumerate(f["events"]):
        # (some are only down as the track)
        bare = re.sub(r"^the ", "", str(e["race"]), flags=re.I)
        name = _race({"race_name": bare}) if bare != e.get("track") and any(r.get("race_name") == bare for r in s.races) else e.get("track") or bare
        said = lead[min(i, 2)].format(name)
        paras.append(f"{said} {e['text']}")
    places = [(n, s.place.get(n)) for n in (a, b) if s.place.get(n)]
    if len(places) == 2:
        up, down = sorted(places, key=lambda p: p[1])
        paras.append(f"{engine._ln(up[0])} finished {_ord(up[1])} in points and {engine._ln(down[0])} finished {_ord(down[1])}. " + s.pick("feud-end", [
            "They haven't had dinner since.", "Neither one is getting a Christmas card.", "The two cars made it to the end of the year, which nobody would have bet on."]))
    both = [(s.finish(a, i), s.finish(b, i)) for i in range(len(s.races)) if s.finish(a, i) and s.finish(b, i)]
    if len(both) >= 10:
        won = sum(x < y for x, y in both)
        ahead, n = (la, won) if won * 2 >= len(both) else (lb, len(both) - won)
        paras.insert(len(paras) - (1 if len(places) == 2 else 0),
                     f"They were in {len(both)} races together. {ahead} finished in front in {n} of them." if n * 2 != len(both) else f"They were in {len(both)} races together, and each one beat the other in half of them.")
    said = next(((who, text) for e in reversed(f["events"]) for who, text in e["quotes"] if who in (a, b)), None)
    last = f["events"][-1]
    return {"score": 60 + min(35, f["heat"] * 0.15), "when": max(0, last["w"] - 0.5), "about": {a, b}, "title": s.pick("feud-title", [f"{la} vs. {lb}", f"{la} and {lb} have a problem", "Rubbin's racing"]),
            "art": {"kind": "feud", "cars": [s.badge(a), s.badge(b)], "from": f["from"], "to": f["to"]}, "paragraphs": paras,
            "quote": {"by": engine._ln(said[0]), "first": said[1].rstrip(".,"), "then": None} if said else None}


def _filled_in(s, d, at, n):
    """Who drove his car while he was gone."""
    number, team = s.row[d].get("number"), s.row[d].get("team")
    subs = {}
    for i in range(at, min(len(s.races), at + n + 1)):
        if s.finish(d, i):
            continue
        for place, r in enumerate(s.races[i]["results"], start=1):
            if str(r.get("number")) == str(number) and r.get("team") == team and r.get("driver") != d:
                subs.setdefault(r["driver"], []).append(place)
    if not subs:
        return None
    who, places = max(subs.items(), key=lambda kv: len(kv[1]))
    return f"{who} drove the #{number} in the meantime and finished {_and([_ord(p) for p in places])}." if len(places) <= 3 else f"{who} drove the #{number} in the meantime. {_His(who)} best finish was {_ord(min(places))}."


def _suspended(s):
    rows = [x for x in engine.suspension_history if x.get("year") == s.year and not x.get("series") and x.get("driver") in s.place and x.get("races")]
    if not rows:
        return None
    x = max(rows, key=lambda x: x["races"] * 4 + max(0, 30 - s.place[x["driver"]]))
    d, last, n = x["driver"], engine._ln(x["driver"]), x["races"]
    end = f"{_He(d)} finished {_ord(s.place[d])} in points."
    if x.get("victim") and "reck" in str(x.get("reason")):
        paras = [s.pick("susp", ["Rubbin's racing in NASCAR, but sometimes, it goes a bit too far.", f"NASCAR had seen enough of {d}.", f"{d} went a bit too far."])
                 + f" NASCAR dropped the hammer on {last} for wrecking {x['victim']} in {_race({'race_name': x['race']})}.",
                 f"{_He(d)} sat out {_count(n, 'race')}. {end}"]
    else:
        paras = [f"NASCAR dropped the hammer on {d} after {_race({'race_name': x['race']})}. " + s.pick("susp-off", [
            "It was for an off-track incident, and that's about all anybody would say.", "The league called it an off-track incident and didn't take many questions."]),
            f"{last} was gone for {_count(n, 'race')}. {end}"]
    return {"score": 42 + n * 5 + max(0, 20 - s.place[d]), "when": (x.get("race_index") or 0) + 0.2, "about": {d}, "title": s.pick("susp-title", [f"{last} gets some time off", "The hammer drops", f"{last} stays home"]),
            "art": {"kind": "big", "car": s.badge(d), "number": str(n), "label": f"race{'' if n == 1 else 's'} suspended"}, "paragraphs": lambda: _plus(paras, _filled_in(s, d, x.get("race_index") or 0, n), _year_more(s, d, wins=True)),
            "quote": s.quote("susp-q", d, [
                ("I got a lot better at golf", "I'd rather be bad at it"),
                ("I watched the races from my couch", "I'd have won most of them"),
                ("My neighbor asked why I was home on a Sunday", "I told him I was on vacation"),
                ("I had a lot of time to think about what I did", "I mostly mowed the lawn")])}


def _injured(s):
    rows = [x for x in engine.injury_history if x.get("year") == s.year and not x.get("series") and x.get("driver") in s.place and ((x.get("races_missed") or 0) >= 3 or x.get("career_ending"))]
    if not rows:
        return None
    x = max(rows, key=lambda x: (bool(x.get("career_ending")), (x.get("races_missed") or 0) - s.place[x["driver"]] * 0.3))
    d, last, i, n = x["driver"], engine._ln(x["driver"]), x.get("race_index") or 0, x.get("races_missed") or 0
    sub = x.get("substitute") if x.get("substitute") not in (None, "", "TBD") else None
    if x.get("career_ending"):
        return {"score": 95, "when": i + 0.2, "about": {d}, "title": f"{last}'s last race", "art": {"kind": "car", "car": s.badge(d)}, "quote": None,
                "paragraphs": [f"{d} got hurt in {_race({'race_name': x['race']})}. The injuries ended {_he(d, 'possessive')} career."]
                + ([f"{sub} drove the car the rest of the way."] if sub else [])}
    runs = [f for f in (s.finish(sub, j) for j in range(i + 1, min(len(s.races), i + 1 + n))) if f] if sub else []
    paras = [f"{d} got hurt in {_race({'race_name': x['race']})} and missed {_count(n, 'race')}."]
    if runs:
        paras.append(f"{sub} drove the #{x.get('substitute_number') or x.get('number')} while {_he(d)} was out. " + (
            f"{_He(sub)} finished as high as {_ord(min(runs))}" + (", so the car didn't seem to mind." if min(runs) <= 10 else ".")))
    paras.append(f"{last} came back and finished {_ord(s.place[d])} in points.")
    return {"score": 40 + n * 2 + max(0, 24 - s.place[d]), "when": i + 0.2, "about": {d}, "title": s.pick("hurt-title", [f"{last} has to sit", "Doctor's orders", f"Somebody else in the #{x.get('number')}"]),
            "art": {"kind": "big", "car": s.badge(d), "number": str(n), "label": "races missed"}, "paragraphs": lambda: _plus(paras, _year_more(s, d, wins=True)),
            "quote": s.quote("hurt-q", d, [
                ("The doctors told me to sit still", "I'm not very good at that"),
                ("It's hard watching somebody else drive your car", "I kept hitting the brake on the couch"),
                ("I asked if I could race anyway", "They didn't laugh")])}


def _best_day(s, d, wins):
    """The win he led the most of."""
    i = max(wins, key=lambda j: s.result(d, j).get("laps_led") or 0)
    led, laps = s.result(d, i).get("laps_led") or 0, s.races[i].get("race_laps") or 0
    if ("race", i) in s.told or not laps or led < laps * 0.35:
        return None
    s.told.add(("race", i))
    return f"The easiest one was probably {_race(s.races[i])}. {engine._ln(d)} led {led} of the {laps} laps."


def _winner(s):
    """The driver who won the most, or a few in a row."""
    top = max(s.wins, key=lambda n: (len(s.wins[n]), n == s.champion))
    n = len(s.wins[top])
    streak, who, run = [], None, []
    for i, r in enumerate(s.races):
        run = run + [i] if run and s.races[run[-1]]["winner"] == r["winner"] else [i]
        if len(run) > len(streak):
            streak, who = list(run), r["winner"]
    if len(streak) >= 3 and (who == top or n < 6):
        last = engine._ln(who)
        tracks = [s.races[i]["track"] for i in streak]
        paras = [f"{who} won {_n(len(streak))} races in a row: {_and(tracks[:5])}." if len(set(tracks)) == len(tracks) else f"{who} won {_n(len(streak))} races in a row.",
                 s.pick("streak", ["After a while, everybody else was racing for second.", f"The rest of the garage got pretty used to looking at {_he(who, 'possessive')} bumper.", "It got to the point where people were asking to see the engine."])]
        total = len(s.wins[who])
        if total > len(streak):
            paras.append(f"{_He(who)} had {_count(total, 'win')} by the end of the year" + ("." if who == s.champion else f", but finished {_ord(s.place[who])} in points." if s.place.get(who, 1) > 1 else "."))
        rows, when, score, title = streak, streak[-1], 62 + len(streak) * 7, s.pick("streak-title", [f"{_cap(_n(len(streak)))} in a row", f"Everybody's chasing {last}", f"{last} can't lose"])
        top = who
    elif n >= 5:
        last = engine._ln(top)
        second = max((len(v) for k, v in s.wins.items() if k != top), default=0)
        paras = [f"{top} won {_count(n, 'race')}. " + (f"Nobody else won more than {_n(second)}." if second < n else f"{_cap(_and([k for k, v in s.wins.items() if len(v) == n and k != top][:2]))} did too."),
                 s.pick("most", [f"The first one was {s.races[s.wins[top][0]]['track']} and the last one was {s.races[s.wins[top][-1]]['track']}.", f"{_He(top)} started winning at {s.races[s.wins[top][0]]['track']} and was still at it at {s.races[s.wins[top][-1]]['track']}."])]
        if top != s.champion:
            paras.append(f"It didn't get {_he(top, 'object')} the championship. {last} finished {_ord(s.place.get(top) or 0)} in points." if s.place.get(top) else f"It didn't get {_he(top, 'object')} the championship.")
        rows, when, score, title = s.wins[top], s.wins[top][-1] - 0.3, 48 + n * 4, s.pick("most-title", [f"{last} wins again", f"{_cap(_n(n))} trophies", f"{last} needs a bigger shelf"])
    else:
        return None
    return {"score": score, "when": when, "about": {top}, "title": title, "art": {"kind": "wins", "rows": [{**s.badge(top, i), "track": s.races[i]["track"]} for i in rows[:12]]}, "paragraphs": lambda: _plus(paras, _best_day(s, top, rows), _year_more(s, top)),
            "quote": s.quote("most-q", top, [
                ("People ask me what the secret is", "The car goes fast. That's the secret"),
                ("I don't keep count", "It's {n}"),
                ("We're going to keep doing this until somebody tells us to stop", "Nobody has yet"),
                ("I'd tell you what we're doing differently", "But then everybody would do it"),
                ("I'm running out of places to put these trophies", "One of them is holding a door open")], n=_n(len(s.wins[top])))}


def _last_chance(s, d, other, i):
    """The last race before the Chase."""
    x, y = s.finish(d, i), s.finish(other, i)
    if not x:
        return None
    text = f"The last race to do something about it was {_race(s.races[i])}. {engine._ln(d)} finished {_ord(x)}"
    return text + (f" and {engine._ln(other)} finished {_ord(y)}." if y else ".")


def _cutoff(s):
    """Who just missed the Chase."""
    rows = [r for r in s.table if r.get("regular_season_position")]
    into, out = [r for r in rows if r.get("made_chase")], [r for r in rows if not r.get("made_chase")]
    settings = (engine.owner_chase_settings_history or {}).get(s.year) or {}
    left = len(s.races) - (settings.get("regular_season_races") or engine.REGULAR_SEASON_RACES)
    if not into or not out or left <= 0:
        return None
    miss, last_in = min(out, key=lambda r: r["regular_season_position"]), max(into, key=lambda r: r["regular_season_position"])
    d, last = miss["driver"], engine._ln(miss["driver"])
    chase = "Playoffs" if settings.get("format") == "playoffs" else "Chase"
    if last_in["regular_season_position"] < miss["regular_season_position"]:
        gap = (last_in.get("regular_season_points") or 0) - (miss.get("regular_season_points") or 0)
        if gap < 0:
            return None
        first = f"{d} missed the {chase} by {_count(gap, 'point')}. {last_in['driver']} got the last spot." if gap else f"{d} tied {last_in['driver']} for the last spot in the {chase} and lost the tiebreaker."
        extra = ""
    else:
        gap = None
        first, extra = f"{d} was {_ord(miss['regular_season_position'])} in points and still missed the {chase}. {last_in['driver']} was {_ord(last_in['regular_season_position'])} and got in with a win.", ""
    before = next((r.get("position") or i for i, r in enumerate(engine.standings_history.get(s.year - 1) or [], start=1) if r["driver"] == d), None)
    paras = [f"{first} {extra}".strip()]
    if before and before <= 8:
        paras.append(f"{_He(d)} finished {_ord(before)} the year before, so that one stung.")
    after = [i for i in s.wins.get(d, []) if i >= len(s.races) - left]
    paras.append(f"{last} still had to show up for the last {_n(left)} races" + (f", and {_he(d)} won at {_and(s.races[i]['track'] for i in after[:2])}. Too late." if after else ".") )
    window = sorted(rows, key=lambda r: r["regular_season_position"])
    at = window.index(miss)
    quotes = [("I'll be thinking about that one until February", "Then I'll try to think about something else"), ("We were that close", "It doesn't feel any better when you say it out loud")]
    if gap is not None and 1 <= gap <= 9:
        quotes = [(f"{_cap(_count(gap, 'point'))}", "I've lost more than that parking the car"), (f"I can tell you every spot I gave up this year", f"I only needed {_n(gap)} of them")] + quotes[:1]
    return {"score": 58 + max(0, 30 - 2 * (gap if gap is not None else 8)) + (8 if before and before <= 8 else 0), "when": len(s.races) - left - 0.4, "about": {d}, "last": True,
            "title": s.pick("cut-title", [f"{last} just misses", "First one out", f"{_cap(_count(gap, 'point'))} short" if gap else "First one out"]),
            "art": {"kind": "table", "rows": [{**s.badge(r["driver"]), "place": r["regular_season_position"], "points": r.get("regular_season_points"), "in": bool(r.get("made_chase"))} for r in window[max(0, at - 2):at + 2]]},
            "paragraphs": lambda: paras[:1] + _plus([], _last_chance(s, d, last_in["driver"], len(s.races) - left - 1)) + paras[1:] + _plus([], _year_more(s, d, wins=not after)), "quote": s.quote("cut-q", d, quotes)}


def _career(s, d):
    stats = (engine.retired_record_of(d) or {}).get("stats") or {}
    starts, tens = stats.get("starts") or 0, stats.get("top10") or 0
    years = sorted(int(y) for y, r in (engine.driver_yearly_stats.get(d) or {}).items() if (r or {}).get("starts") and int(y) <= s.year)
    if not starts:
        return None
    teams = list(dict.fromkeys((engine.driver_yearly_stats[d].get(y) or engine.driver_yearly_stats[d].get(str(y)) or {}).get("team") for y in years))
    text = f"That took {starts:,} starts, and {_he(d)} finished in the top ten in {tens:,} of them."
    if len(teams) == 1 and len(years) >= 5 and years[0] > engine.league_start_year:
        text += f" {_He(d)} drove for {teams[0]} the whole time."
    return text


def _farewell(s):
    racing_on = {r["driver"] for r in engine.standings_history.get(s.year + 1) or []} | {x.get("driver") for t in engine.teams for x in t.get("seats") or []}
    hurt = {x["driver"] for x in engine.injury_history if x.get("career_ending")}
    best = None
    for r in engine.retired_drivers_history:
        name = r.get("name")
        if r.get("retired_year") not in (s.year, s.year + 1) or name not in s.place or name in racing_on or name in hurt:
            continue
        stats = r.get("stats") or {}
        if (s.row[name].get("starts") or 0) < 10:
            continue
        wins, titles = stats.get("wins") or 0, len([y for y in engine.cup_title_years(name) if y <= s.year])
        if wins + titles * 10 >= 5 and (best is None or wins + titles * 10 > best[0]):
            best = (wins + titles * 10, name, wins, titles)
    if not best:
        return None
    worth, d, wins, titles = best
    last = engine._ln(d)
    final = max((i for i in range(len(s.races)) if s.finish(d, i)), default=None)
    paras = [s.pick("bye", [f"{d} called it a career after the season.", f"This was the last year for {d}.", f"{d} hung up {_he(d, 'possessive')} helmet at the end of the year."])
             + f" {_He(d)} won {_count(wins, 'Cup race')}" + (f" and {_count(titles, 'championship')}." if titles else ".")]
    if final is not None:
        paras.append(f"{_His(d)} last race was {_race(s.races[final])}. {_He(d)} finished {_ord(s.finish(d, final))}.")
    if s.wins.get(d):
        paras.append(f"{_He(d)} still had {'a win' if len(s.wins[d]) == 1 else 'a few wins'} left in {_he(d, 'object')} this year, at {_and(s.races[i]['track'] for i in s.wins[d][:3])}.")
    return {"score": 44 + min(50, worth * 0.9), "when": len(s.races) - 1.5, "about": {d}, "title": s.pick("bye-title", [f"So long, {last}", f"One last year for {last}", f"{last} goes home"]),
            "art": {"kind": "big", "car": s.badge(d), "number": str(wins), "label": f"career win{'' if wins == 1 else 's'}"}, "paragraphs": lambda: paras[:1] + _plus([], _career(s, d)) + paras[1:] + _plus([], _year_more(s, d)),
            "quote": s.quote("bye-q", d, [
                ("I'm going to sleep in on Sunday", "Then I'll probably watch the race"),
                ("I've got a boat I've used twice", "That's about to change"),
                ("People keep asking me what I'm going to do now", "I'm going to do nothing. I've been looking forward to it"),
                ("I'll miss the racing", "I won't miss the airports")])}


def _His(name):
    return _cap(_he(name, "possessive"))


def _bad_days(s, d):
    out = [i for i in range(len(s.races)) if (s.finish(d, i) or 0) >= 30]
    if len(out) < 5:
        return None
    return f"{engine._ln(d)} finished 30th or worse {_n(len(out))} times. The first one was at {s.races[out[0]]['track']}, and they kept coming."


def _fallen(s):
    before = engine.standings_history.get(s.year - 1) or []
    worst = None
    for i, r in enumerate(before[:5], start=1):
        now = s.place.get(r["driver"])
        if now and now >= 17 and (s.row[r["driver"]].get("starts") or 0) >= 28 and (worst is None or now - i * 3 > worst[0]):
            worst = (now - i * 3, r["driver"], i, now)
    if not worst:
        return None
    _w, d, was, now = worst
    last, wins = engine._ln(d), len(s.wins.get(d, []))
    return {"score": 56 + min(30, now - was), "when": len(s.races) * 0.6, "about": {d}, "title": s.pick("fall-title", [f"What happened to {last}?", f"A long year for {last}", "That's racing"]),
            "art": {"kind": "climb", "car": s.badge(d), "from": _ord(was), "to": _ord(now), "note": f"in points, {s.year - 1} to {s.year}", "down": True},
            "paragraphs": lambda: _plus([(f"{d} was the champion coming in." if was == 1 else f"{d} finished {_ord(was)} in points the year before.") + f" This time, {_he(d)} finished {_ord(now)}.",
                           f"{_He(d)} " + (f"did win {_count(wins, 'race')}, but the rest of the year didn't go so well." if wins else f"didn't win a race and had {_count(s.row[d].get('top5') or 0, 'top five')}.")], _bad_days(s, d), _year_more(s, d)),
            "quote": s.quote("fall-q", d, [
                ("We tried everything", "Then we tried the first thing again"),
                ("I'd like to say it was bad luck", "It was some bad luck"),
                ("I'm ready for this year to be over", "I've been ready since May")])}


def _others(s, d):
    """How the season started for him, next to how it ended."""
    ran = [(i, s.finish(d, i)) for i in range(len(s.races)) if s.finish(d, i)]
    if len(ran) < 20:
        return None
    a, b = [f for _i, f in ran[:10]], [f for _i, f in ran[-10:]]
    x, y = sum(a) / 10, sum(b) / 10
    text = f"{_He(d)} averaged {x:.1f} over {_he(d, 'possessive')} first ten races and {y:.1f} over the last ten"
    return text + (", so somebody was paying attention." if y < x - 3 else ". The rest of the garage had figured something out by then." if y > x + 3 else ".")


def _rookie(s):
    d = s.recap.get("rookie_of_year")
    if not d or d in ("N/A", "None") or d not in s.place:
        return None
    last, wins = engine._ln(d), s.wins.get(d, [])
    runs = [(s.finish(d, i), i) for i in range(len(s.races)) if s.finish(d, i)]
    if not runs:
        return None
    best, at = min(runs)
    paras = [f"{d} was the Rookie of the Year and finished {_ord(s.place[d])} in points."]
    paras.append(f"{_He(d)} won at {_and(s.races[i]['track'] for i in wins[:3])}, which most rookies don't do." if wins else f"{_His(d)} best day was {_race(s.races[at])}, where {_he(d)} finished {_ord(best)}.")
    return {"score": 30 + len(wins) * 18 + max(0, 24 - s.place[d]), "when": len(s.races) * 0.75, "about": {d}, "title": s.pick("rook-title", [f"{last} fits right in", "The new kid", f"Get used to {last}"]),
            "art": {"kind": "big", "car": s.badge(d), "number": _ord(best), "label": "best finish"}, "paragraphs": lambda: _plus(paras, _others(s, d), _year_more(s, d)),
            "quote": s.quote("rook-q", d, [
                ("I just tried not to hit anybody important", "I hit a couple of them"),
                ("I had posters of some of these guys on my wall", "I took them down before the season"),
                ("Everybody told me it'd be hard", "They were right")])}


def _swap_wins(s, d, at):
    old, new = [i for i in s.wins.get(d, []) if i < at], [i for i in s.wins.get(d, []) if i >= at]
    if not old and not new:
        return f"{engine._ln(d)} didn't win with either one of them."
    if old and new:
        return f"{_He(d)} won {_count(len(old), 'race')} before the change and {_n(len(new))} after it."
    return f"{_He(d)} won {_count(len(old or new), 'race')} that year, and {'it was' if len(old or new) == 1 else 'they were all'} {'before' if old else 'after'} the change."


def _change(s):
    """A team switched crew chiefs in the middle of the year."""
    move = next((m for m in reversed(crew_chiefs.data()["moves"]) if m.get("y") == s.year and m.get("kind") == "change" and m.get("driver") in s.place), None)
    if not move:
        return None
    d, i = move["driver"], move.get("w") or 0
    before = [f for f in (s.finish(d, j) for j in range(0, i)) if f]
    after = [f for f in (s.finish(d, j) for j in range(i, len(s.races))) if f]
    if len(before) < 5 or len(after) < 5:
        return None
    x, y = sum(before) / len(before), sum(after) / len(after)
    last, old, new = engine._ln(d), move.get("old"), move["name"]
    return {"score": 38 + min(30, abs(x - y) * 4), "when": i, "about": {d}, "title": s.pick("cc-title", ["New voice on the radio", f"{last} gets a new crew chief", "Changes in the shop"]),
            "art": {"kind": "climb", "car": s.badge(d), "from": f"{x:.1f}", "to": f"{y:.1f}", "note": "average finish, before and after", "down": y > x},
            "paragraphs": lambda: _plus([f"{move.get('team') or 'The team'} had seen enough after {_n(i)} races and replaced {old} with {new} on {d}'s car.",
                           (f"It worked. {last}'s average finish went from {x:.1f} to {y:.1f}." if y < x - 1 else f"It didn't change much. {last}'s average finish went from {x:.1f} to {y:.1f}." if y <= x + 1 else f"It didn't help. {last}'s average finish went from {x:.1f} to {y:.1f}.")], _swap_wins(s, d, i), _year_more(s, d)),
            "quote": s.quote("cc-q", d, [("It's a business", "I still have to learn his coffee order"), ("It's a new voice in my ear", "He says a lot of the same things, though")])}


def _mine(s):
    """The player's own team that year."""
    if not engine.player_team_exists():
        return None
    td = engine.player_team_data() or {}
    team = next((t["team"] for t in engine.team.get("past_teams") or [] if t["from"] <= s.year < t["to"]), None)
    if not team and s.year >= (engine.team.get("since") or td.get("founded_year") or 9999):
        team = engine.team["team_name"]
    names = engine.get_team_name_aliases(team) if team else set()
    rows = [r for r in s.table if r.get("team") in names and (r.get("starts") or 0) >= 10]
    if not rows:
        return None
    rows.sort(key=lambda r: s.place[r["driver"]])
    team = rows[0]["team"]
    wins = sorted((i, r["driver"]) for r in rows for i in s.wins.get(r["driver"], []) if s.result(r["driver"], i).get("team") == r["team"])
    lines = [_and(f"{r['driver']} finished {_ord(s.place[r['driver']])}" for r in rows[:4]) + " in points."]
    paras = [f"{team} ran {_count(len(rows), 'car')} this year. {lines[0]}"]
    if wins:
        paras.append(f"The team won {_count(len(wins), 'race')}" + (f", at {_and(s.races[i]['track'] for i, _d in wins)}." if len(wins) <= 4 else f". The first was at {s.races[wins[0][0]]['track']}."))
    else:
        i, d, f = min(((i, r["driver"], s.finish(r["driver"], i)) for r in rows for i in range(len(s.races)) if s.finish(r["driver"], i)), key=lambda x: x[2])
        paras.append(f"There weren't any wins. The closest was {_race(s.races[i])}, where {d} finished {_ord(f)}.")
    star = rows[0]["driver"]
    return {"when": len(s.races) - 1.2, "about": {star}, "title": f"Meanwhile, at {team}",
            "art": {"kind": "table", "rows": [{**s.badge(r["driver"]), "place": s.place[r["driver"]], "points": r.get("points"), "in": None} for r in rows[:4]]}, "paragraphs": lambda: _plus(paras, *[_year_more(s, r["driver"]) for r in rows[:2]]),
            "quote": s.quote("mine-q", star, [
                ("The boss came down to the garage a lot", "I think that's good"),
                ("I like it here", "The snacks could be better"),
                ("The owner told me to have fun out there", "Then he told me what the car cost"),
                ("We've got something going here", "Don't tell the other teams")])}


def _gaps(s, a, b):
    """[(race index, a's lead over b after it)] for the races where the
    points were only added up (since the reset, if there was one)."""
    settings = (engine.owner_chase_settings_history or {}).get(s.year) or {}
    begin = settings.get("regular_season_races") or 0
    lead = (s.row[a].get("points") or 0) - (s.row[b].get("points") or 0)
    out = []
    for i in range(len(s.races) - 1, max(begin, len(s.races) - 11) - 1, -1):
        out.append((i, lead))
        lead -= (s.result(a, i).get("race_points") or 0) - (s.result(b, i).get("race_points") or 0)
    out.append((i - 1, lead))
    return out[::-1]


def _third(s):
    r = s.table[2]
    lead = (s.table[0].get("points") or 0) - (r.get("points") or 0)
    return f"{r['driver']} finished third in points" + (f", {_n(lead) if lead <= 10 else lead} back." if lead > 0 else ".")


def _finale(s):
    c, r = s.champion, next(x["driver"] for x in s.table if x["driver"] != s.champion)
    lc, lr, last = engine._ln(c), engine._ln(r), len(s.races) - 1
    gap = (s.row[c].get("points") or 0) - (s.row[r].get("points") or 0) if c in s.row else 0
    titles = [y for y in engine.cup_title_years(c) if y <= s.year]
    playoffs = ((engine.owner_chase_settings_history or {}).get(s.year) or {}).get("format") == "playoffs"
    fc, fr = s.finish(c, last), s.finish(r, last)
    paras, art = [], {"kind": "car", "car": s.badge(c)}
    if not playoffs and gap >= 0:
        gaps = _gaps(s, c, r)
        before = gaps[-2][1]
        low = min(gaps, key=lambda g: g[1])
        art = {"kind": "gap", "cars": [s.badge(c), s.badge(r)], "points": [{"race": i + 1, "gap": g} for i, g in gaps]}
        if before > 78:
            paras.append(f"{c} had this one wrapped up before the last race. {_He(c)} was {before} points ahead of {r} and only had to show up." )
            paras.append(f"{lc} showed up, finished {_ord(fc)} and won it by {gap}." if fc else f"{lc} won it by {gap}.")
        elif before < 0:
            paras.append(f"{r} had the points lead going into the last race. {c} was {_count(-before, 'point')} back.")
            paras.append(f"{lc} finished {_ord(fc)} at {s.races[last]['track']} and {lr} finished {_ord(fr)}. That was enough. {lc} won the championship by {_count(gap, 'point')}." if fc and fr and gap else f"{lc} won the championship at {s.races[last]['track']}.")
        else:
            paras.append(f"It came down to {c} and {r}. " + (f"They were tied going into the last race." if before == 0 else f"{lc} was {_count(before, 'point')} ahead going into the last race."))
            if low[1] < 0:
                paras.append(f"{lc} had been {_count(-low[1], 'point')} behind after {s.races[low[0]]['track']}, so {_he(c)} did it the hard way.")
            paras.append((f"{lc} finished {_ord(fc)} at {s.races[last]['track']} and {lr} finished {_ord(fr)}. " if fc and fr else "") + (f"{lc} won the championship by {_count(gap, 'point')}." if gap else f"They finished with the same number of points, and {lc} won the tiebreaker."))
    else:
        paras.append(f"{c} won the championship at {s.races[last]['track']}" + (f", where {_he(c)} finished {_ord(fc)}." if fc else ".") + f" {r} finished second in points.")
    n = len(s.wins.get(c, []))
    paras.append((f"It was the first championship for {lc}." if len(titles) <= 1 else f"That's {_n(len(titles))} championships for {lc}" + (f", and {_n(_in_a_row(titles, s.year))} in a row." if _in_a_row(titles, s.year) >= 2 else "."))
                 + (f" {_He(c)} did it without winning a race." if not n else f" {_He(c)} won {_count(n, 'race')} along the way."))
    chief = next((x for x in (crew_chiefs.data()["seasons"].get(str(s.year)) or crew_chiefs.data()["seasons"].get(s.year) or []) if x[4] == c and x[5] >= len(s.races) - 4), None)
    if chief:
        paras.append(f"{chief[1]} was the crew chief for all of it." if chief[5] >= len(s.races) else f"{chief[1]} was the crew chief for just about all of it.")
    quotes = [("I haven't slept yet", "I don't think I'm going to"), ("Somebody asked me what I'm going to do next", "I'm going to eat something"),
              ("I've looked at the points so many times I know everybody's", "Ask me who finished 23rd"), ("I'm going to enjoy this one", "Call me in February"),
              ("I told my crew not to dump the cooler on me", "They don't listen")]
    if len(titles) >= 3:
        quotes = [("I'd like to say it gets old", "It doesn't"), ("We need a bigger shelf", "I'm not joking, I already measured")] + quotes[:2]
    elif not playoffs and 0 < gap <= 5:
        quotes = [(_cap(_count(gap, "point")), "I'm going to have that framed"), ("I did the math on the cooldown lap", "Then I made somebody else do it too")]
    return {"when": last + 1, "about": {c, r}, "title": s.pick("end-title", [f"{lc} gets it done", f"{lc} takes the trophy home", "The last one"] + ([f"{lc} by {_n(gap)}"] if not playoffs and 0 < gap <= 10 else [])),
            "art": art, "paragraphs": lambda: _plus(paras, _race_more(s, last, intro=s.races[last]['winner'] != c), _year_more(s, c), _third(s)), "quote": s.quote("end-q", c, quotes)}


def _in_a_row(titles, year):
    n = 0
    while year - n in titles:
        n += 1
    return n


def _name(s):
    """The documentary's title."""
    c, last = s.champion, engine._ln(s.champion).upper()
    table = [r for r in s.table if r["driver"] != c]
    gap = (s.row.get(c, {}).get("points") or 0) - (table[0].get("points") or 0) if table else 99
    titles = [y for y in engine.cup_title_years(c) if y <= s.year]
    row, wins = _in_a_row(titles, s.year), len(s.wins.get(c, []))
    age = s.year - ((engine.get_driver_bio_info(c) or {}).get("birth_year") or s.year - 30)
    options = []
    if 0 < gap <= 3:
        options += [f"{_n(gap).upper()} POINT{'' if gap == 1 else 'S'}", "CHECK THE MATH", "THIS CLOSE"]
    elif row >= 3:
        options += [f"{last} AGAIN", "SOMEBODY STOP HIM" if _he(c) == "he" else "SOMEBODY STOP HER", "SAME AS LAST YEAR"]
    elif row == 2:
        options += [f"{last} AGAIN", "ONE MORE TIME", "BACK TO BACK"]
    elif not wins:
        options += ["NO WINS, NO PROBLEM"]
    elif len(titles) == 1 and age <= 24:
        options += ["THE KID", "TOO YOUNG TO RENT A CAR", f"{last} SHOWS UP"]
    elif len(titles) == 1 and age >= 34:
        options += ["ABOUT TIME", f"{last}'S TURN", "BETTER LATE THAN NEVER"]
    elif gap >= 60:
        options += ["NOT EVEN CLOSE", f"CATCH {last}", "SEE YOU LATER"]
    elif len(s.wins) >= 17:
        options += ["TAKE A NUMBER", "EVERYBODY GETS ONE", f"{last}'S YEAR"]
    if not options:
        options = [f"{last}'S YEAR", "THE LONG WAY AROUND", "SUNDAY DRIVERS", f"{last} OUT FRONT", "LEFT TURNS", "RUBBIN'S RACING"]
    return s.pick("name", options)


def _nth(n):
    words = ("", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
    return words[n] if n < len(words) else _ord(n)


def _icon_of(row, name):
    return {"driver": name, "number": row.get("number"), "number_colors": row.get("number_colors") or engine.get_number_colors_for_driver(name)}


def _the(country):
    name = engine.olympic_place_name(country) or ""
    return f"the {name}" if re.match(r"(United|Netherlands|Philippines|Dominican Republic|Bahamas|Czech Republic)", name) else name


def _olympics(s):
    """The Olympics, in a year they were held (always in the film)."""
    podium = engine.olympic_medals().get(s.year)
    key = next((k for k in engine.extra_series_defs or {} if engine.is_olympics(k) and (engine.lower_series_standings_dict(k) or {}).get(s.year)), None)
    if not podium or len(podium) < 3 or not key:
        return None
    table = engine.lower_series_standings_dict(key)[s.year]
    host = (engine.extra_series_defs[key].get("hosts") or {}).get(str(s.year))
    races = [w for w in (engine.lower_series_win_history or {}).get(s.year) or [] if w.get("series") == key]
    (g, gc), (v, vc), (b, bc) = podium
    paras = [f"The Olympics were {'in ' + _the(host) if host else 'held'} this year, and {g} won the gold medal for {_the(gc)}. "
             + (f"{v} and {b} made it a sweep." if gc == vc == bc else f"{v} got the silver for {_the(vc)} too, and {b} got the bronze for {_the(bc)}." if gc == vc else f"{v} got the silver for {_the(vc)}, and {b} got the bronze for {_the(bc)}." if vc != bc else f"{v} and {b} got the silver and bronze for {_the(vc)}.")]
    won = sum(1 for w in races if w["driver"] == g)
    others = list(dict.fromkeys(w["driver"] for w in races if w["driver"] != g))
    if races:
        paras.append((f"{engine._ln(g)} won {'all ' if won == len(races) else ''}{_n(won)}{' of the ' + _n(len(races)) if won < len(races) else ''} races." if won else f"{engine._ln(g)} didn't win any of the {_n(len(races))} races, but {_he(g)} was near the front in all of them." if (table[g].get("top5") or 0) >= len(races) else f"{engine._ln(g)} didn't win any of the {_n(len(races))} races and got the gold on points.")
                     + (f" {_and(others)} won the other{'s' if len(races) - won > 1 else ''}." if won and others else f" Those went to {_and(others)}." if others else ""))
    if host and host != gc:
        home = [n for n in table if engine.country_of_driver(n) == host]
        best = next((r for r in engine.get_lower_series_standings_rows(key, s.year) if r["driver"] in home), None)
        if best and best["driver"] not in (v, b):
            paras.append(f"The best anybody did for the home team was {_ord(max(4, best['position']))}, by {best['driver']}.")
    before = [y for y, p in engine.olympic_medals().items() if y < s.year and p and p[0][0] == g]
    if before:
        paras.append(f"{engine._ln(g)} already had the gold from {_and(str(y) for y in before)}.")
    elif g in s.place and (s.row[g].get("starts") or 0) >= 20:
        paras.append(f"Then {engine._ln(g)} went back to {_he(g, 'possessive')} regular job and finished {_ord(s.place[g])} in Cup Series points.")
    return {"when": len(s.races) * 0.5, "about": {g}, "title": s.pick("oly-title", ["Going for the gold", f"{engine._ln(g)} brings home the gold", "The Olympics"]),
            "art": {"kind": "wins", "rows": [{**_icon_of(table.get(n) or {}, n), "track": medal} for (n, _c), medal in zip(podium, ("Gold", "Silver", "Bronze"))]}, "paragraphs": paras,
            "quote": s.quote("oly-q", g, [
                ("I've won races before, but I never had a whole country call me after one", "I'm still answering them"),
                ("When they put the medal on you, it's heavier than you think", "I wore it to dinner"),
                ("You think about everybody who helped you get here", "I wish they all could've been up there with me")])}


def _elsewhere(s):
    """The best stories from the other series that ran this year."""
    found = []
    for key, name in (s.recap.get("lower_series_champions") or {}).items():
        if not name or name == "N/A" or engine.is_olympics(key):
            continue
        rows = engine.get_lower_series_standings_rows(key, s.year)
        row = next((r for r in rows if r["driver"] == name), None)
        if not row or not row["starts"]:
            continue
        label = engine.LOWER_SERIES_LABELS.get(key) or engine.get_series_name(key)
        label = label if key == "iroc" else f"the {label}"
        titles = [y for y in (engine.series_champions_by_driver().get(name) or {}).get(key) or [] if y <= s.year]
        again, wins = _in_a_row(titles, s.year), row["wins"]
        ran = len({w["race_index"] for w in (engine.lower_series_win_history or {}).get(s.year) or [] if w.get("series") == key}) or row["starts"]
        second = next((r for r in rows if r["driver"] != name), None)
        gap = row["points"] - second["points"] if second else 99
        born = (engine.get_driver_bio_info(name) or {}).get("birth_year")
        cup = (s.row.get(name) or {}).get("starts") or 0
        last = engine._ln(name)
        streak = f" for the {_nth(again)} year in a row" if again >= 2 else f" for the {_nth(len(titles))} time" if len(titles) >= 2 else ""
        score = 12 * (again >= 2) + 5 * again + 30 * wins / ran + (0 if wins else 10)
        text = [f"{name} won {label}{' championship' if key != 'iroc' else ''}{streak}." + ("" if ran < 2 else f" {_He(name)} won {'all' if wins == ran else _n(wins) + ' of the'} {_n(ran)} races." if wins else f" {_He(name)} didn't win a race."),
                f"{_cap(label)}{' title' if key != 'iroc' else ''} went to {name}{streak}" + (f", who won {'all ' + _n(ran) if wins == ran else 'just one' if wins == 1 else _n(wins)} of the {'' if wins == ran else _n(ran) + ' '}races." if wins and ran > 1 and not streak else f". {_He(name)} won {_count(wins, 'race')}." if wins else ", without a win."),
                f"{name} was the champion of {label}{streak}" + (f" with {_count(wins, 'win')}." if wins else ", and didn't need to win a race to do it.")]
        more = ""
        if second and 0 <= gap <= 5:
            more = f" {second['driver']} was {_count(gap, 'point')} behind." if gap else f" {second['driver']} had the same number of points and lost the tiebreaker."
            score += 16
        if cup >= 20 and not engine.is_tournament(key):
            more += f" {last} did that on top of a full Cup Series schedule."
            score += 14
        elif born and s.year - born <= 19 and key not in ("college", "junior"):
            more += f" {_He(name)} was {s.year - born}."
            score += 10
        found.append((score + s.rng.random() * 14, key, name, row, [t + more for t in text]))
    if not found:
        return None
    found.sort(key=lambda x: -x[0])
    picked = []
    for x in found:   # (nobody twice)
        if len(picked) < 3 and all(x[2] != y[2] for y in picked):
            picked.append(x)
    star = picked[0][2]
    career = (engine.career_stats.get(star) or (engine.retired_record_of(star) or {}).get("stats") or {}).get("starts") or 0
    veteran = career - sum((r or {}).get("starts") or 0 for y, r in (engine.driver_yearly_stats.get(star) or {}).items() if int(y) > s.year) >= 36
    return {"when": len(s.races) - 1.1, "about": set(), "title": s.pick("else-title", ["Meanwhile, in the other series", "The other champions", "Everybody else who won something"]),
            "art": {"kind": "wins", "rows": [{**_icon_of(r, n), "track": (engine.LOWER_SERIES_LABELS.get(k) or engine.get_series_name(k)).removesuffix(" Series")} for _s, k, n, r, _t in picked]},
            "paragraphs": [x[4][(i + s.year) % 3] for i, x in enumerate(picked)],
            "quote": s.quote("else-q", star, [
                ("I still love getting in something different", "My back doesn't always agree"),
                ("There's a little less pressure over here", "I still want to win every one of them"),
                ("I've got a lot of these trophies at the house now", "The dog knocked one over"),
                ("The people over here love racing as much as anybody", "It's good to be around that")] if veteran else [
                ("We don't get as many cameras over here", "My mom taped it, though"),
                ("I know a lot of people were watching the Cup race", "We were pretty good too"),
                ("This is the best group of people I've ever raced with", "I'm glad we got it done for them"),
                ("Somebody asked me if I'm going Cup racing now", "I said call me")])}


# --- The page ----------------------------------------------------------------

def years():
    """Seasons with a documentary, newest first."""
    return sorted((y for y in engine.season_recap_history if isinstance(y, int) and engine.standings_history.get(y) and any((r or {}).get("results") for r in trading_cards._races(y))
                   and (y < engine.current_year or trading_cards.season_over(y))), reverse=True)


def documentary(year):
    if year not in years():
        return None
    s = Season(year)
    if len(s.races) < 5 or len(s.table) < 5:
        return None

    def made(fn):
        # (one that can't be told is left out; the rest of the film goes on)
        try:
            return fn(s)
        except Exception:
            return None

    opening, finale, mine, olympics, elsewhere = made(_opening), made(_finale), made(_mine), made(_olympics), made(_elsewhere)
    ideas = [c for c in (made(f) for f in (_first_win, _drought, _rivalry, _suspended, _injured, _winner, _cutoff, _farewell, _fallen, _rookie, _change)) if c]
    ideas.sort(key=lambda c: -c["score"])
    middle, told = [], {}
    for c in ideas:
        # Nobody gets more than two chapters to himself.
        if len(middle) == MIDDLE or any(told.get(n, 0) >= 1 for n in c["about"]):
            continue
        middle.append(c)
        for n in c["about"]:
            told[n] = told.get(n, 0) + 1
    chapters = sorted([c for c in [opening, *middle, olympics, elsewhere, mine, finale] if c], key=lambda c: c["when"])
    # (not every chapter needs a quote: about two out of three have one)
    start = random.Random(f"{engine.league_rng_key()}:doc:{year}:quotes").randrange(3)
    for i, c in enumerate(chapters):
        if (i + start) % 3 == 0:
            c["quote"] = None
    # (van Gisbergen at the start of a sentence)
    big = lambda t: t and re.sub(r"(^|[.!?] )(van|de|von) ", lambda m: m.group(1) + _cap(m.group(2)) + " ", t)
    for c in chapters:   # (in order, so nothing's said twice)
        if callable(c["paragraphs"]):
            c["paragraphs"] = c["paragraphs"]()
        c["title"], c["paragraphs"] = big(c["title"]), [big(p) for p in c["paragraphs"]]
    faces = [s.champion] + [n for c in chapters for n in c["about"] if n != s.champion]
    lower = [{"series": engine.get_series_name(k), "driver": v} for k, v in (s.recap.get("lower_series_champions") or {}).items() if not engine.is_olympics(k) and v and v != "N/A"]
    most = max(s.wins, key=lambda n: (len(s.wins[n]), n == s.champion))
    popular = (engine.most_popular_driver_history.get(year) or {}).get("driver")
    credits = [{"label": "Champion", "driver": s.champion}, {"label": "Most Wins", "driver": most, "note": str(len(s.wins[most]))}]
    if s.recap.get("rookie_of_year") in s.place:
        credits.append({"label": "Rookie of the Year", "driver": s.recap["rookie_of_year"]})
    if popular:
        credits.append({"label": "Most Popular Driver", "driver": popular})
    credits += [{"label": f"{x['series']} Champion", "driver": x["driver"]} for x in lower]
    credits += [{"label": f"Olympic {m} Medal", "driver": n} for m, (n, _c) in zip(("Gold", "Silver", "Bronze"), engine.olympic_medals().get(year) or [])]
    return {"year": year, "years": years(), "title": _name(s), "subtitle": f"{len(s.races)} races, {len(s.wins)} different winners",
            "faces": [s.badge(n) for n in dict.fromkeys(faces)][:5],
            "chapters": [{k: c.get(k) for k in ("title", "art", "paragraphs", "quote")} for c in chapters], "credits": credits,
            "names": sorted({r["driver"] for r in s.table} | {x["driver"] for x in credits}), "teams": sorted({r["team"] for r in s.table if r.get("team")})}
