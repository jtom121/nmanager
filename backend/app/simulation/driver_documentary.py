"""Driver documentaries: a whole career, in chapters, once it's over. On
History > NASCAR Classics > Driver Documentaries.

Up to three drivers a season get one: whoever retired with 15 Cup wins or a
championship. When nobody (or not enough of them) did, a real driver who was
done before the league started takes the open spot (real_documentaries.py),
until those run out. A few of those are there from the first day. A league
without real-life history only has its own.

A driver who goes on to be a crew chief or own a team gets a Part 2 when
that's over, too.

Nothing's saved: it all comes from the league's results, and reads the same
every time. Only the quotes are made up, and only about the league's races.
The voice is the same as documentary.py's (the user's own).
"""
import random
import re

from . import crew_chiefs, documentary, engine, real_documentaries, trading_cards
from .film_quotes import LIGHT, STRAIGHT
from .documentary import _and, _cap, _count, _he, _He, _His, _how, _n, _ord, _race

PER_SEASON = 3
AT_START = 3        # real ones there from the first day
WINS = 15           # (or a championship)
MOST = 7            # chapters, for the biggest careers
SECOND_CAREER = 3   # seasons of it, for a Part 2


# --- Which ones there are -----------------------------------------------------

def _real(table):
    return table if engine.real_history is not False else {}


def _over(year):
    return isinstance(year, int) and trading_cards.season_over(year)


def _retired():
    """{season: [who got a documentary for retiring then]}."""
    racing = {s.get("driver") for t in engine.teams if not t.get("closed") for s in t.get("seats") or []} | {d.get("name") for d in engine.drivers}
    found, seen = {}, set()
    for r in engine.retired_drivers_history:
        name = r.get("name")
        if not name or name in seen or name in racing:
            continue
        seen.add(name)
        years = _seasons(name)
        written = name in _real(real_documentaries.FILMS) or name in _real(real_documentaries.BEFORE)
        if not years and not written:
            continue
        stats = r.get("stats") or {}
        worth = (stats.get("wins") or 0) + 15 * len(engine.cup_title_years(name))
        if worth < WINS:
            continue
        # (out in the winter: that was the season before)
        year = r.get("retired_year")
        if years and isinstance(year, int) and year > years[-1] and not _over(year):
            year = years[-1]
        if _over(year) and year >= engine.league_start_year:
            found.setdefault(year, []).append((-worth, name))
    return {y: [n for _w, n in sorted(rows)[:PER_SEASON]] for y, rows in found.items()}


def _seasons(name):
    return sorted(y for y, r in (engine.driver_yearly_stats.get(name) or {}).items() if isinstance(y, int) and (r or {}).get("starts") and y >= engine.league_start_year)


def _second_careers(names):
    """[(name, "chief" or "owner", first season, last season)] of the ones that are over."""
    out = []
    for cc in crew_chiefs.data()["retired"]:
        years = sorted(int(y) for y in cc.get("log") or {})
        if cc.get("name") in names and cc.get("former_driver") and len(years) >= SECOND_CAREER:
            out.append((cc["name"], "chief", years[0], max(years[-1], min(cc.get("retired_year") or 0, years[-1] + 1))))
    for name, own in (engine.driver_team_ownership_history or {}).items():
        td = engine.get_team_by_name(own.get("team")) if name in names else None
        if td and td.get("closed") and isinstance(td.get("closed_year"), int) and isinstance(own.get("year"), int) and td["closed_year"] - own["year"] >= SECOND_CAREER:
            out.append((name, "owner", own["year"], td["closed_year"]))
    return sorted((x for x in out if _over(x[3])), key=lambda x: (x[3], x[2]))


def films():
    """Every documentary there is, newest first: [{id, name, year, part, kind}]."""
    begin, retired = engine.league_start_year, _retired()
    mine = {n for names in retired.values() for n in names}
    racing = {d.get("name") for d in engine.drivers} | {r.get("name") for r in engine.retired_drivers_history if _seasons(r.get("name"))}
    waiting = [n for n in _real(real_documentaries.FILMS) if n not in mine and n not in racing]
    random.Random(f"{engine.league_rng_key()}:films").shuffle(waiting)
    out = []

    def add(names, when):
        for n in names:
            real = n in _real(real_documentaries.FILMS)
            year = real_documentaries.FILMS[n]["year"] if real and n not in mine else when
            out.append({"id": n, "name": n, "year": year, "part": None, "kind": "real" if real else "career", "out": when})

    add([waiting.pop(0) for _ in range(min(AT_START, len(waiting)))], begin - 1)
    last = engine.current_year if _over(engine.current_year) else engine.current_year - 1
    left = {n: y for y, names in retired.items() for n in names}
    seconds, parts = [x for x in _second_careers(mine) if x[3] >= left[x[0]]], {}
    for year in range(begin, last + 1):
        names = retired.get(year, [])
        add([waiting.pop(0) for _ in range(min(PER_SEASON - len(names), len(waiting)))], year)
        add(names[::-1], year)
        for name, kind, _a, end in seconds:
            if end == year:
                part = parts[name] = parts.get(name, 1) + 1
                out.append({"id": f"{name}|{kind}", "name": name, "year": year, "part": part, "kind": kind, "out": year})
    return out[::-1]


# --- Quotes that aren't jokes ---------------------------------------------------

MOSTLY_STRAIGHT = ("hurt-q", "end-q", "lost-q", "dry-q")


# --- A career -----------------------------------------------------------------

class Career:
    def __init__(self, name):
        self.name, self.last = name, engine._ln(name)
        line = [n for _y, names in sorted(_retired().items()) for n in names]
        self.nth = line.index(name) if name in line else 0
        self.record = engine.retired_record_of(name) or {}
        self.stats = self.record.get("stats") or {}
        self.rows = {y: engine.driver_yearly_stats[name][y] for y in _seasons(name)}
        self.years = list(self.rows)
        self.runs, self.races = [], {}
        for y in self.years:
            self.races[y] = [r for r in trading_cards._races(y) if r and r.get("results")]
            for i, race in enumerate(self.races[y]):
                at = next((k for k, r in enumerate(race["results"], start=1) if r.get("driver") == name), None)
                if at:
                    self.runs.append({"y": y, "i": i, "race": race, "row": race["results"][at - 1], "at": at})
        self.wins = [k for k, r in enumerate(self.runs) if r["at"] == 1]
        self.titles = engine.cup_title_years(name)
        self.ours = [y for y in self.titles if y in self.rows]
        self.before = {k: max(0, (self.stats.get(k) or 0) - sum(r.get(k) or 0 for r in self.rows.values())) for k in ("wins", "starts")}
        self._seasons = {}
        self.begin()
        self.born = (engine.get_driver_bio_info(name) or {}).get("birth_year")

    def pick(self, key, options):
        return random.Random(f"{engine.league_rng_key()}:film:{self.name}:{key}").choice(options)

    @property
    def stops(self):
        """[(team, [seasons there])], for the ones he ran most of."""
        out = []
        for y in self.years:
            team = self.rows[y].get("team")
            if (self.rows[y].get("starts") or 0) < 15 or not team:
                continue
            # (a team that only changed its name is the same team)
            if out and (out[-1][0] == team or out[-1][0] in engine.get_team_name_aliases(team)):
                out[-1] = (team, out[-1][1] + [y])
            else:
                out.append((team, [y]))
        return out

    def season(self, y):
        """The whole season's numbers (documentary.py's)."""
        if y not in self._seasons:
            self._seasons[y] = documentary.Season(y)
        return self._seasons[y]

    def place(self, y):
        return self.rows[y].get("standings_position")

    def badge(self, y=None, run=None):
        row = run["row"] if run else self.rows[y if y in self.rows else self.years[-1]]
        return {"driver": self.name, "number": row.get("number"), "number_colors": row.get("number_colors") or engine.get_number_colors_for_driver(self.name)}

    def won(self, y):
        return [self.runs[k] for k in self.wins if self.runs[k]["y"] == y]

    def main_badge(self):
        most = max(self.years, key=lambda y: (sum(1 for x in self.years if str(self.rows[x].get("number")) == str(self.rows[y].get("number"))), y))
        return self.badge(most)

    def begin(self):
        """Start telling it: nothing's been said yet."""
        self.told, self.spoken = set(), set()
        # (raced in real life: only what happened here is counted, so it can't say "ever")
        self.real = self.before["starts"] > 0
        rng = random.Random(f"{engine.league_rng_key()}:film:{self.name}:tone")
        self.turn, self.said = rng.randrange(5), rng.randrange(2)

    def speaks(self):
        """Not every chapter has a quote: three out of five do."""
        self.turn += 1
        return self.turn % 5 in (0, 2, 3)

    def quote(self, key, pairs, by=None, **words):
        if not self.speaks():
            return None
        # (about half of them are straight answers, so a film isn't all jokes)
        if key in STRAIGHT:
            self.said += 1
            pairs = pairs + LIGHT[key]
            if self.said % 2 or key in MOSTLY_STRAIGHT and self.said % 4:
                pairs = STRAIGHT[key]
        # Everybody's next in line for a list in the league's own order, so
        # nobody repeats what the last few drivers said.
        order = list(pairs)
        random.Random(f"{engine.league_rng_key()}:film:{key}:{len(order)}").shuffle(order)
        order = order[self.nth % len(order):] + order[:self.nth % len(order)]
        first, joke = next((p for p in order if p not in self.spoken), order[0])
        self.spoken.add((first, joke))
        return {"by": engine._ln(by) if by else self.last, "first": first.format(**words), "then": joke.format(**words)}

    def win_story(self, run):
        """How he won it."""
        self.told.add((run["y"], run["i"]))
        race, row, start, led = run["race"], run["row"], run["row"].get("start"), run["row"].get("laps_led") or 0
        second = race["results"][1]["driver"] if len(race["results"]) > 1 else None
        bits = []
        if start == 1:
            bits.append(f"{_He(self.name)} started on the pole" + (f" and led {led} laps." if led >= 20 else "."))
        elif isinstance(start, int):
            bits.append(f"{_He(self.name)} started {_ord(start)}" + (f" and led {_count(led, 'lap')}." if led else "."))
        how = {"photo": "They needed a photo to figure out who won.", "pass": f"{_He(self.name)} got the lead on the last lap.", "yellow": "It ended under yellow."}.get(_how(race))
        if how:
            bits.append(how)
        if second:
            bits.append(f"{second} finished second.")
        return " ".join(bits)


def _s(name):
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def _where(runs):
    return _and([r["race"]["track"] for r in runs])


def _bars(c, years, label="Where he finished in points", key=None):
    values = [((c.rows[y].get(key) or 0) if key else c.place(y)) if y in c.rows else None for y in range(years[0], years[-1] + 1)]
    known = [v for v in values if v is not None]
    best = max(known) if key else min(known)
    return {"kind": "years", "first": years[0], "values": values, "label": label.replace("he", _he(c.name), 1) if not key else label, "gold": [best], "wins": bool(key)}


def _wins_art(c, runs):
    return {"kind": "wins", "rows": [{**c.badge(run=r), "track": r["race"]["track"]} for r in runs[:12]]}


def _season_line(c, y):
    row, n = c.rows[y], len(c.won(y))
    return f"{_He(c.name)} " + (f"won {_count(n, 'race')} and " if n else "") + f"finished {_ord(c.place(y))} in points" + (f" with {_count(row.get('top10') or 0, 'top ten')}." if row.get("top10") else ".")


# --- The chapters. Each returns {score, when, title, art, paragraphs, quote} or None.

def _start(c):
    """How he got there (somebody whose whole career was in the league)."""
    if c.before["starts"] > 0 or not c.runs:
        return None
    first, y = c.runs[0], c.runs[0]["y"]
    home = (engine.get_driver_home(c.name) or "").replace(", USA", "")
    full = next((x for x in c.years if (c.rows[x].get("starts") or 0) >= 20), y)
    text = [f"{c.name} is from {home}."] if home else []
    for key in reversed(_other_series(career=True)):
        won = [x for x in _won_titles(c.name, key) if x <= full]
        if won:
            if "ladder" not in c.told:
                text.append(f"{_He(c.name)} won the {_label(key)} championship in {_and([str(x) for x in won])}.")
            break
    kin = _family(c)
    if kin:
        text.append(kin)
    row, age = c.rows[full], full - c.born if c.born else None
    text.append(f"{row.get('team')} put {_he(c.name, 'object')} in the #{row.get('number')} in {full}" + (f", when {_he(c.name)} was {age}." if age else "."))
    sub = _filled_in(c, full)
    if sub and len(text) > 1:   # (in the order it happened)
        ride = next(t for t in text if t.startswith(str(row.get("team"))))
        paras = [" ".join(t for t in text if t is not ride) + " " + sub, ride]
    elif sub:
        paras = [" ".join(text), sub]
    else:
        paras = [" ".join(text)]
    debut = f"{_His(c.name)} first Cup race was {_race(first['race'])}" + (f" in {y}" if y != full else "") + f", and {_he(c.name)} finished {_ord(first['at'])}."
    art = {"kind": "climb", "car": c.badge(full), "from": _ord(first["at"]), "to": _ord(c.place(full) or first["at"]), "note": "first race, and first full season", "down": (c.place(full) or 0) > first["at"]}
    title = c.pick("start-t", [f"The new guy in the {row.get('number')}", f"{c.last} gets a ride", "The first one", f"Here comes {c.last}"])
    if c.wins:
        k = c.wins[0]
        run = c.runs[k]
        if k == 0:
            debut = f"{_His(c.name)} first Cup race was {_race(first['race'])}" + (f" in {y}" if y != full else "") + f", and {_he(c.name)} won it. That doesn't happen much."
            paras.append(f"{debut} {c.win_story(run)}")
        else:
            paras.append(f"{debut} " + (f"It took {k + 1} races to get {_he(c.name, 'possessive')} first win, " if k >= 40 else f"{_His(c.name)} first win came {_count(k, 'start')} later, " if k < 10 else f"{_His(c.name)} first win came in {_he(c.name, 'possessive')} {_ord(k + 1)} start, ")
                         + f"in {_race(run['race'])}" + (f" in {run['y']}. " if run["y"] != y else ". ") + c.win_story(run))
        near = sum(1 for r in c.runs[:k] if r["at"] == 2)
        if near >= 3:
            paras[-1] += f" {_He(c.name)} had finished second {_n(near)} times by then, so {_he(c.name)} was about due."
        art = {"kind": "big", "car": c.badge(run=run), "number": str(k + 1), "label": f"race{'' if k == 0 else 's'} to get {_he(c.name, 'possessive')} first win"}
    else:
        paras.append(debut)
    rookie = (engine.season_recap_history.get(full) or {}).get("rookie_of_year") == c.name
    n = len(c.won(full))
    paras.append(f"{c.last} " + (f"won {_count(n, 'race')} and " if n else "") + f"finished {_ord(c.place(full))} in points that {'first full ' if full != y else 'first '}season" + (" and was the Rookie of the Year." if rookie else "."))
    if rookie:
        others = [r.get("position") or i for x, table in engine.standings_history.items() if x != full for i, r in enumerate(table or [], start=1) if r.get("driver") == ((engine.season_recap_history.get(x) or {}).get("rookie_of_year") or "")]
        if len(others) >= 4 and c.place(full) < min(others):
            paras[-1] += " No other rookie in this league has finished that high."
        elif (c.rows[full].get("made_chase")) and c.place(full) <= 16:
            paras[-1] += " Not many rookies make the Chase, and " + _he(c.name) + " did." if not _playoffs(full) else ""
    return {"when": (y, -1), "score": 999, "title": title, "art": art, "paragraphs": paras, "quote": c.quote("start-q", [
        ("They gave me a tour of the shop on my first day", "I still got lost for about a month"),
        ("I had posters of some of those guys on my wall", "It's a little weird when you're running into them"),
        ("I didn't unpack for the first year", "I wasn't sure how long they'd let me stay"),
        ("I showed up three hours early to my first race", "The gate was locked")])}


def _already(c):
    """Somebody who'd raced in the Cup Series before the league (and nobody's written about it)."""
    if c.before["starts"] <= 0 or c.name in _real(real_documentaries.BEFORE):
        return None
    y = next((x for x in c.years if (c.rows[x].get("starts") or 0) >= 20), c.years[0])
    row, begin = c.rows[y], c.years[0]
    wins, starts = c.before["wins"], c.before["starts"]
    paras = [" ".join(before_facts(c.name, begin, wins, starts))]
    paras.append(f"{_He(c.name)} was in the #{row.get('number')} for {row.get('team')} in {y}. {_season_line(c, y)}")
    if c.wins:
        run = c.runs[c.wins[0]]
        paras.append((f"{_His(c.name)} first win came at {_race(run['race'])} in {run['y']}. " if not wins else f"{_He(c.name)} won {_race(run['race'])} in {run['y']}. ") + c.win_story(run))
    return {"when": (y, -1), "score": 999, "title": _seed_title(c.name) or c.pick("al-t", [f"{c.last} so far", "Already here", f"The {row.get('number')} car"]), "art": {"kind": "big", "car": c.badge(y), "number": str(wins), "label": f"win{'' if wins == 1 else 's'} going into {begin}"}, "paragraphs": paras, "quote": None}


def _seed_title(name):
    """The championships he already had, for the chapter's name."""
    won = []
    for text in sorted((engine.DRIVER_ACCOMPLISHMENT_SEEDS.get(name) or {}).get("accomplishments") or []):
        m = re.match(r"^((?:\d{4}(?:, )?)+) (?:NASCAR )?(.+?) Champion$", text)
        if m:
            won += [(y, m.group(2)) for y in m.group(1).split(", ")]
    if not won:
        return None
    return f"On top of the {won[0][1]}" if len(won) == 1 else f"{_cap(_n(len(won)))} titles on the way up"


def before_facts(name, begin, wins, starts):
    """What's known about him from before the league, a sentence each."""
    home = (engine.get_driver_home(name) or "").replace(", USA", "")
    out = [f"{name} is from {home}."] if home else []
    # ("2022 NASCAR National Series Champion", "2021, 2023 Daytona 500 Winner")
    for text in sorted((engine.DRIVER_ACCOMPLISHMENT_SEEDS.get(name) or {}).get("accomplishments") or []):
        m = re.match(r"^((?:\d{4}(?:, )?)+) (?:NASCAR )?(.+?) (Champion|Winner|Rookie of the Year)$", text)
        if not m:
            continue
        years, what, kind = _and(m.group(1).split(", ")), m.group(2), m.group(3)
        out.append(f"{_He(name)} was the {what} Rookie of the Year in {years}." if kind.startswith("R") else f"{_He(name)} won the {what} championship in {years}." if kind == "Champion" else f"{_He(name)} won the {what} in {years}.")
    who = _He(name) if out else name
    out.append(f"{who} had won {_count(wins, 'Cup race')} in {starts:,} starts going into {begin}." if wins else f"{who} hadn't run a Cup race yet." if not starts else f"{who} had run {_count(starts, 'Cup race')} going into {begin} and hadn't won one.")
    return out


def _margin(y):
    t = engine.standings_history.get(y) or []
    return ((t[0].get("points") or 0) - (t[1].get("points") or 0), t[1]["driver"]) if len(t) > 1 else (None, None)


def _playoffs(y):
    return ((engine.owner_chase_settings_history or {}).get(y) or {}).get("format") == "playoffs"


def _title_line(y):
    gap, other = _margin(y)
    if gap is None:
        return ""
    if _playoffs(y) or gap < 0:
        return f"{other} finished second."
    return f"It took a tiebreaker to beat {other}." if gap == 0 else f"{other} was second, {_count(gap, 'point')} back."


def _last_race(c, y, a, b):
    """How it came down to the end, between the champion and second place:
    (what happened, the chart) or (None, None) if it was over by then."""
    if _playoffs(y):
        return None, None
    s = c.season(y)
    if a not in s.row or b not in s.row:
        return None, None
    gaps = documentary._gaps(s, a, b)
    before, end, last = gaps[-2][1], gaps[-1][1], len(s.races) - 1
    if not 0 <= end <= 60 or before > 75:
        return None, None
    fa, fb, la, lb = s.finish(a, last), s.finish(b, last), engine._ln(a), engine._ln(b)
    if not fa or not fb:
        return None, None
    text = (f"{lb} was {_count(-before, 'point')} ahead going into the last race" if before < 0 else "They were tied going into the last race" if not before else f"{la} was {_count(before, 'point')} ahead going into the last race")
    text += f", at {s.races[last]['track']}. {la} " + ("won it" if fa == 1 else f"finished {_ord(fa)}") + (" and " if fa == 1 or fb != 1 else ", and ") + (f"{lb} won it" if fb == 1 else f"{lb} finished {_ord(fb)}") + "."
    if fa > fb and before <= 0 and fb > 1:
        text += f" {la} had picked up more points along the way, though, and that was the difference."
    elif before < 0:
        text += " That was enough." if fb > 1 else ""
    elif fb == 1 and fa > 1:
        text += f" It still wasn't enough for {lb}." if end > 0 else ""
    return text, {"kind": "gap", "cars": [s.badge(a), s.badge(b)], "points": [{"race": i + 1, "gap": g} for i, g in gaps]}


def _championship(c):
    """The only one he won here."""
    if len(c.ours) != 1:
        return None
    y, runs = c.ours[0], c.won(c.ours[0])
    nth, tries = c.titles.index(y) + 1, c.years.index(y)
    text = f"{c.last} won the championship in {y}. "
    if runs:
        text += f"{_He(c.name)} won {_count(len(runs), 'race')}" + (f", and the first was at {runs[0]['race']['track']}. " if len(runs) > 1 else f", at {runs[0]['race']['track']}. ")
    else:
        text += f"{_He(c.name)} did it without winning a race. "
    paras = [text + _title_line(y)]
    row = c.rows[y]
    ending, chart = _last_race(c, y, c.name, _margin(y)[1])
    if ending:
        paras.append(ending)
    paras.append(f"{_He(c.name)} had {_count(row.get('top5') or 0, 'top five')} and {_count(row.get('top10') or 0, 'top ten')} that year" + (f" and led {row['laps_led']:,} laps." if row.get("laps_led") else "."))
    words = ("", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
    if nth > 1:
        paras.append(f"It was {_he(c.name, 'possessive')} {words[nth] if nth < 11 else _ord(nth)}, and the first since {c.titles[nth - 2]}." + (f" {_He(c.name)} retired after that, so {_he(c.name)} went out as the champion." if y == c.years[-1] else ""))
    elif y == c.years[-1]:
        paras.append(f"{_He(c.name)} retired after that, so {_he(c.name)} went out as the champion.")
    else:
        near = min((c.place(x), x) for x in c.years if x != y and c.place(x)) if len(c.years) > 1 else (99, 0)
        paras.append((f"It took {_he(c.name, 'object')} {_n(tries + 1)} seasons, and " if tries >= 5 and not c.before["starts"] else "") + _lower(f"{_He(c.name)} never won another one." + ("" if c.real else f" The closest {_he(c.name)} came was {_ord(near[0])} in {near[1]}."), tries >= 5 and not c.before["starts"]))
    return {"when": (y, 99), "score": 95, "title": c.pick("one-t", [f"{_s(c.last)} year", f"On top in {y}", "The big trophy", f"{c.last} wins it all"] if nth == 1 else [f"Title number {_n(nth)}", f"On top again in {y}", "One more for the shelf"]), "art": chart if chart else _wins_art(c, runs) if len(runs) >= 2 else {"kind": "big", "car": c.badge(y), "number": str(y), "label": "Cup Series champion"},
            "paragraphs": paras, "quote": c.quote("one-q" if nth == 1 else "many-q", [("I slept with the trophy the first night", "It's not very comfortable"), ("I called my mom before I got out of the car", "She was already crying, so I couldn't tell what she was saying"),
                                                              ("I still look at it when I walk by", "I walk by it a lot"), ("Somebody asked me if I was surprised", "I was. I told him I wasn't")])}


def _lower(text, on):
    return text[:1].lower() + text[1:] if on else text


def _championships(c):
    if len(c.ours) < 2:
        return None
    n, first = len(c.titles), c.ours[0]
    earlier = [y for y in c.titles if y < first]
    runs = _runs_of(c.ours)
    long = max(runs, key=len)
    paras = [f"{c.last} won the championship in {first}" + (f", and it was number {_n(len(earlier) + 1)}. " if earlier else ". ") + _title_line(first)]
    rest = [y for y in c.ours if y != first]
    text = f"{_He(c.name)} won it again in {_and([str(y) for y in rest])}." if len(rest) <= 4 else f"{_He(c.name)} won {_n(len(rest))} more after that, and the last one was in {rest[-1]}."
    if len(long) >= 3:
        text += f" {_He(c.name)} got {_n(len(long))} in a row from {long[0]} to {long[-1]}." if len(long) < len(rest) + 1 else " They were all in a row."
    paras.append(text)
    gaps = [(g[0], y, g[1]) for y in rest for g in [_margin(y)] if g[0] is not None and g[0] >= 0 and not _playoffs(y)]
    seconds = [y for y in c.years if c.place(y) == 2]
    more = []
    if gaps and min(gaps)[0] <= 30:
        g, y, other = min(gaps)
        more.append((f"The one in {y} was close. {other} lost it by {_count(g, 'point')}." if g else f"The one in {y} was a tie. {other} lost the tiebreaker."))
        ending, _chart = _last_race(c, y, c.name, other)
        if ending:
            paras.append(more.pop() + " " + ending)
    if seconds:
        more.append(f"{c.last} also finished second {'once' if len(seconds) == 1 else 'twice' if len(seconds) == 2 else _n(len(seconds)) + ' times'}, so it could have been worse for everybody else.")
    if n >= 7:
        holders = max((len(engine.cup_title_years(x)) for x in {t[0]['driver'] for t in engine.standings_history.values() if t} | set(real_documentaries.FILMS) | {"Richard Petty", "Dale Earnhardt"} if x != c.name), default=0)
        more.append(f"Nobody has ever won more than {_n(n)}." if holders <= n else f"Not many drivers have {_n(n)}.")
    if more:
        paras.append(" ".join(more))
    other = _margin(c.ours[-1])[1]
    return {"when": (c.ours[len(c.ours) // 2], 50), "score": 100, "title": c.pick("many-t", [f"{_cap(_n(len(c.ours)))}-time champ", f"{_cap(_n(len(c.ours)))} titles", "A crowded shelf"]) if not earlier else f"{_cap(_n(len(c.ours)))} more for the shelf",
            "art": _bars(c, _window(c.years, c.ours)), "paragraphs": paras,
            "quote": c.quote("many-q", [("{o} asked if I was ever going to retire", "I told him I was thinking about it. I wasn't"), ("The first one was the hardest", "The other ones were pretty hard too"),
                                          ("My kids use one of them as a doorstop", "I let them. We've got extras"), ("They all look the same", "I still know which one is which")], o=engine._ln(other) if other and _he(other) == "he" else "My neighbor")}


def _window(years, must, most=24):
    """The seasons on the bar chart: all of them, or as many as fit."""
    if years[-1] - years[0] < most:
        return years
    a = max(years[0], min(must[0] - 2, years[-1] - most + 1))
    return [y for y in years if a <= y < a + most]


def _runs_of(years):
    out = []
    for y in years:
        if out and out[-1][-1] == y - 1:
            out[-1].append(y)
        else:
            out.append([y])
    return out


def _almost(c):
    """No championship here: how close he got."""
    if c.ours or len(c.years) < 4:
        return None
    place, y = min((c.place(x) or 99, x) for x in c.years)
    if place > 12:
        return None
    t = engine.standings_history.get(y) or []
    gap = (t[0].get("points") or 0) - next((r.get("points") or 0 for r in t if r["driver"] == c.name), 0) if t else 0
    chart = None
    paras = [f"{_s(c.last)} best season {f'after {c.years[0] - 1} ' if c.real else ''}was {y}. {_season_line(c, y)}"]
    if t and place > 1 and not _playoffs(y) and 0 < gap <= 400:
        paras.append(f"{t[0]['driver']} beat {_he(c.name, 'object')} for the championship by {_count(gap, 'point')}." if place == 2 else f"{t[0]['driver']} won the championship, and {c.last} was {_count(gap, 'point')} back.")
        ending, chart = _last_race(c, y, t[0]["driver"], c.name) if place == 2 else (None, None)
        if ending:
            paras.append(ending)
    five = [x for x in c.years if (c.place(x) or 99) <= 5]
    paras.append((f"{_He(c.name)} finished in the top five in points {'once' if len(five) == 1 else 'twice' if len(five) == 2 else _n(len(five)) + ' times'}. " if five and not c.real else "")
                 + (f"{_He(c.name)} already had a championship from {c.titles[-1]}, but {_he(c.name)} never got another one." if c.titles else f"{_He(c.name)} never did win a championship."))
    return {"when": (y, 98), "score": 80 - place * 3 + 8 * bool(chart), "title": c.pick("al-t2", [f"Not quite number {_n(len(c.titles) + 1)}", "Looking for one more", "A few spots short"]) if c.titles else c.pick("al-t", ["Almost a champion", "One trophy short", "Everything but the big one"] if place <= 5 else ["No room at the top", "A few spots short"]), "art": chart or _bars(c, _window(c.years, [y])), "paragraphs": paras,
            "quote": c.quote("almost-q", [("People ask me if it bothers me", "It does. Thanks for bringing it up"), ("I've done the math on that season a few times", "It comes out the same"), ("I had a spot picked out for the trophy", "There's a plant there now")])}


def _best_year(c):
    """The season he won the most (not told already)."""
    y = max((x for x in c.years if x not in (c.ours if len(c.ours) == 1 else [])), key=lambda x: (len(c.won(x)), -(c.place(x) or 99)), default=None)
    runs = c.won(y) if y else []
    if len(runs) < 4:
        return None
    before = len(c.won(y - 1)) if y - 1 in c.rows else None
    paras = [f"{c.last} won {_count(len(runs), 'race')} in {y}. The first was {_race(runs[0]['race'])}, and the last was {_race(runs[-1]['race'])}."
             + (f" {_He(c.name)} hadn't won any the year before." if before == 0 else "")]
    streak, best = [], []
    for r in runs:
        streak = streak + [r] if streak and streak[-1]["i"] == r["i"] - 1 else [r]
        best = list(streak) if len(streak) > len(best) else best
    easy = max(runs, key=lambda r: (r["row"].get("laps_led") or 0) / (r["race"].get("race_laps") or 999))
    led, laps = easy["row"].get("laps_led") or 0, easy["race"].get("race_laps") or 0
    paras.append((f"{_cap(_n(len(best)))} of them were in a row, at {_where(best)}. " if len(best) >= 3 else "") + (f"The easiest one was probably at {easy['race']['track']}, where {_he(c.name)} led {led} of the {laps} laps." if laps and led * 2 > laps else f"The best one might have been at {easy['race']['track']}. {c.win_story(easy)}"))
    if y in c.ours:
        paras.append(f"All of that got {_he(c.name, 'object')} the championship, too.")
    else:
        paras.append(f"{_He(c.name)} finished {_ord(c.place(y))} in points" + (f", and {engine.standings_history[y][0]['driver']} won the championship." if engine.standings_history.get(y) else "."))
    return {"when": (y, 60), "score": 60 + len(runs) * 3, "title": c.pick("best-y", [f"{_cap(_n(len(runs)))} wins and the big trophy", f"{c.last} wins it all in {y}", f"Nobody was catching {c.last}" if (_margin(y)[0] or 0) > 75 else f"On top in {y}"]) if y in c.ours else c.pick("best-t", [f"{_cap(_n(len(runs)))} wins", f"{c.last} gets going", f"A good year for {c.last}", f"{_cap(_n(len(runs)))} trophies"]), "art": _wins_art(c, runs), "paragraphs": paras,
            "quote": c.quote("best-q", [("I'd like to tell you what we did differently", "I still don't know"), ("My crew ate a lot of victory lane pizza that year", "Nobody complained"), ("You start to think it's always going to be like that", "It isn't")])}


def _big_race(c):
    """The Daytona 500, or another big one."""
    named = [r for k in c.wins for r in [c.runs[k]] if r["race"].get("race_name") in engine.crown_jewel_race_names]
    five = [r for r in named if r["race"].get("race_name") == "Daytona 500"]
    if not named:
        return None
    runs = five or [r for r in named if r["race"]["race_name"] == max((x["race"]["race_name"] for x in named), key=lambda n: sum(1 for x in named if x["race"]["race_name"] == n))]
    run, name = runs[0], runs[0]["race"]["race_name"]
    if (run["y"], run["i"]) in c.told and len(runs) > 1:
        run = runs[1]
    tries = sum(1 for r in c.runs if r["race"].get("race_name") == name and (r["y"], r["i"]) < (run["y"], run["i"]))
    start = run["row"].get("start") or 1
    paras = [f"{c.last} won the {name} in {run['y']}. " + (f"{_He(c.name)} had tried {_n(tries)} times before that. " if tries >= 4 and run is runs[0] and not c.before["starts"] else "") + c.win_story(run)]
    more = []
    if len(runs) > 1:
        others = [str(r["y"]) for r in runs if r is not run]
        more.append(f"{_He(c.name)} also won it in {_and(others)}." if len(others) <= 5 else f"{_He(c.name)} won it {_n(len(runs))} times in all.")
    rest = {}
    for r in named:
        if r["race"]["race_name"] != name:
            rest.setdefault(r["race"]["race_name"], []).append(str(r["y"]))
    if rest:
        more.append(f"{_He(c.name)} won " + _and([f"the {n} in {_and(ys)}" if len(ys) <= 3 else f"the {n} {_n(len(ys))} times" for n, ys in rest.items()]) + ("." if len(rest) == 1 else ", so that's most of the big ones." if len(rest) == 3 or len(rest) == 2 and five else "."))
    if run["y"] not in c.ours:   # (that has its own chapter)
        paras.append(f"{_He(c.name)} finished {_ord(c.place(run['y']))} in points that season.")
    if more:
        paras.append(" ".join(more))
    return {"when": (run["y"], run["i"]), "score": (72 if five else 50) + 5 * len(runs) + (8 if start >= 20 else 0), "title": c.pick("big-t", [f"{c.last} wins the {name}", f"The {name}", f"A trip to {run['race']['track']}"] if len(runs) < 3 else [f"{c.last} likes {run['race']['track']}", f"The {name}, {_n(len(runs))} times"]),
            "art": {"kind": "climb", "car": c.badge(run=run), "from": _ord(start), "to": "1st", "note": f"{name}, {run['y']}"} if start > 1 else {"kind": "big", "car": c.badge(run=run), "number": str(len(runs)), "label": f"{name} win{'' if len(runs) == 1 else 's'}"},
            "paragraphs": paras, "quote": c.quote("big-q", [("They put my name on the wall down there", "I've taken about 50 pictures of it"), ("I watched that one as a kid", "I had a better seat this time"), ("They tell you to enjoy it because it goes by fast", "It took four hours")])}


def _feud(c):
    best = None
    for y, f in (engine.season_feuds or {}).items():
        if c.name in (f.get("a"), f.get("b")) and int(y) in c.rows and (best is None or f["heat"] > best[1]["heat"]):
            best = (int(y), f)
    out = [x for x in engine.suspension_history if x.get("driver") == c.name and not x.get("series") and x.get("races") and x.get("year") in c.rows]
    if not best:
        return None
    y, f = best
    other = f["b"] if f["a"] == c.name else f["a"]
    paras = [c.pick("feud", [f"{c.last} and {other} had a problem in {y}.", f"Rubbin's racing in NASCAR, but {c.last} and {other} did a lot of it in {y}.", f"{c.last} got along with most people. {other} wasn't one of them."])
             + " " + " ".join(f"{('It started at', 'It got worse at', 'Then they got to')[min(i, 2)]} {e.get('track') or e['race']}. {e['text']}" for i, e in enumerate(f["events"][:2]))]
    places = [(n, next((r.get("position") or i for i, r in enumerate(engine.standings_history.get(y) or [], start=1) if r["driver"] == n), None)) for n in (c.name, other)]
    if all(p for _n1, p in places):
        up, down = sorted(places, key=lambda p: p[1])
        paras.append(f"{engine._ln(up[0])} finished {_ord(up[1])} in points that year, and {engine._ln(down[0])} finished {_ord(down[1])}. They haven't had dinner since.")
    if out:
        x = max(out, key=lambda x: x["races"])
        n = len(out)
        paras.append((f"In {x['year']}, NASCAR dropped the hammer on {c.last} for wrecking {x['victim']} in {_race({'race_name': x['race']})}." if x.get("victim") else f"In {x['year']}, NASCAR dropped the hammer on {c.last} for something that happened off the track.")
                     + f" {_He(c.name)} sat out {_count(x['races'], 'race')}." + (f" {_He(c.name)} was suspended {_n(n)} times in all." if n > 2 else ""))
    said = next((q for e in reversed(f["events"]) for q in e.get("quotes") or [] if q[0] == c.name), None)
    rows = {r["driver"]: r for r in engine.standings_history.get(y) or []}
    badge = lambda n: {"driver": n, "number": (rows.get(n) or {}).get("number"), "number_colors": (rows.get(n) or {}).get("number_colors") or engine.get_number_colors_for_driver(n)}
    return {"when": (y, 40), "score": 58 + min(25, f["heat"] * 0.12) + 5 * bool(out), "title": c.pick("feud-t", [f"{c.last} and {engine._ln(other)}", f"{c.last} makes an enemy", "Rubbin's racing"]),
            "who": other, "art": {"kind": "feud", "cars": [badge(c.name), badge(other)], "from": f["from"], "to": f["to"]}, "paragraphs": paras,
            "quote": {"by": c.last, "first": said[1].rstrip(".,"), "then": None} if said and c.speaks() else None}


def _drought(c):
    best = max(((b - a, a, b) for a, b in zip(c.wins, c.wins[1:])), default=None)
    if not best or best[0] < 60:
        return None
    n, a, b = best
    was, run = c.runs[a], c.runs[b]
    seasons = [y for y in c.years if was["y"] < y < run["y"]]
    paras = [f"{c.last} won {_race(was['race'])} in {was['y']}. Then {_he(c.name)} went {n - 1} races without winning another one."]
    near = [r for r in c.runs[a + 1:b] if r["at"] == 2]
    if seasons:
        low = max(seasons, key=lambda y: c.place(y) or 0)
        paras.append((f"{_He(c.name)} finished second {'once' if len(near) == 1 else _n(len(near)) + ' times'} in there. " if near else "") + f"{_He(c.name)} was {_ord(c.place(low))} in points in {low}" + (", so it was a long year." if (c.place(low) or 0) >= 18 else "."))
    paras.append(f"It ended at {_race(run['race'])} in {run['y']}. {c.win_story(run)}")
    return {"when": (run["y"], run["i"]), "score": 48 + min(35, n * 0.18), "title": c.pick("dry-t", [f"{n - 1} races", "It's been a while", f"Waiting on {c.last}", "A dry spell"]), "art": {"kind": "big", "car": c.badge(run=run), "number": str(n - 1), "label": "races without a win"}, "paragraphs": paras,
            "quote": c.quote("dry-q", [("Everybody was really nice about it", "That's how you know it's bad"), ("I changed everything I could think of", "I even got a new lunchbox"), ("I kept telling people we were close", "I said that for about two years")])}


def _left(c, team, last):
    """Whether the team shut down when he left it."""
    td = engine.get_team_by_name(team)
    return bool(td and td.get("closed") and td.get("closed_year") in (last, last + 1))


def _move_note(c, i, by_then, long_after=False):
    """How he got to his i-th team, for a chapter that's about something else."""
    (old, before), (team, since) = c.stops[i - 1], c.stops[i]
    number, own = c.rows[since[0]].get("number"), (engine.driver_team_ownership_history or {}).get(c.name) or {}
    shut = _left(c, old, before[-1])
    why, he = (f"{old} closed after {before[-1]}", c.last) if shut else (f"{c.last} left {old} after {before[-1]}", _he(c.name))
    if own.get("team") == team:
        return f"{why}, and {he} started driving the #{number} for {_he(c.name, 'possessive')} own team, {team}."
    if since[0] - before[-1] > 1:
        return f"{why}, and {he} didn't have a full-time ride until {team} put {_he(c.name, 'object')} in the #{number} in {since[0]}."
    if long_after and not shut:
        return f"{c.last} stayed at {old} through {before[-1]} and then went to {team} to drive the #{number}."
    return c.pick(f"team{i}", [f"{why}, and {he} went to {team} to drive the #{number}.", f"{why}. {team} had an open car, the #{number}, and {c.last if shut else he} took it.",
                               f"{why}, and by then {he} was in the #{number} for {team}." if by_then else f"{why}, so {he} signed with {team} to drive the #{number}." if shut else f"{why} and signed with {team} to drive the #{number}."])


def _add_moves(c, chapters, told):
    """Every change of teams comes up somewhere. One without a chapter goes at
    the start of the next one about a certain season, if that's soon after,
    or at the end of the one before it."""
    for i in range(1, len(c.stops)):
        y = c.stops[i][1][0]
        if y in told:
            continue
        soon = next((ch for ch in chapters if ch.get("season") and y <= ch["when"][0] <= y + 2), None)
        past = [ch for ch in chapters if ch.get("season") and ch["when"][0] < y]
        if soon:
            soon["paragraphs"] = [_move_note(c, i, True)] + soon["paragraphs"]
        elif past:
            past[-1]["paragraphs"] = past[-1]["paragraphs"] + [_move_note(c, i, False, y - past[-1]["when"][0] > 3)]


def _moved(c):
    """The change of teams that mattered the most."""
    stops = c.stops
    best = None
    for (a, ya), (b, yb) in zip(stops, stops[1:]):
        x, z = [c.place(y) for y in ya[-3:] if c.place(y)], [c.place(y) for y in yb[:3] if c.place(y)]
        if not x or not z or len(ya) < 2 or yb[0] - ya[-1] > 1:
            continue
        diff = sum(z) / len(z) - sum(x) / len(x)
        worth = abs(diff) * 2 + len(ya) + len(yb)
        if best is None or worth > best[0]:
            best = (worth, a, ya, b, yb, diff)
    if not best:
        return None
    worth, a, ya, b, yb, diff = best
    won_a, won_b = sum(len(c.won(y)) for y in ya), sum(len(c.won(y)) for y in yb)
    own = (engine.driver_team_ownership_history or {}).get(c.name) or {}
    mine = own.get("team") == b
    car_a, car_b = c.rows[ya[-1]].get("number"), c.rows[yb[0]].get("number")
    paras = [((f"{a} closed after {ya[-1]}. {c.last} " if _left(c, a, ya[-1]) else f"{c.last} left {a} after {ya[-1]}. {_He(c.name)} ") if c.before["starts"] else f"{c.last} drove for {a} for {_count(len(ya), 'season')} and won {_count(won_a, 'race')} there. " + (f"The team closed after {ya[-1]}, and {_he(c.name)} " if _left(c, a, ya[-1]) else f"After {ya[-1]}, {_he(c.name)} "))
             + (f"drove for {_he(c.name, 'possessive')} own team, {b}." if mine else f"went to {b}" + (f" and took over the #{car_b}." if str(car_a) != str(car_b) else f" and stayed in a #{car_b}."))]
    paras.append(f"{_He(c.name)} was {_ord(c.place(ya[-1]))} in points {_he(c.name, 'possessive')} last year with the old team and {_ord(c.place(yb[0]))} the first year with the new one."
                 + (" That's not what anybody had in mind." if (c.place(yb[0]) or 0) - (c.place(ya[-1]) or 0) > 5 else " It turned out to be a pretty good idea." if (c.place(yb[0]) or 0) - (c.place(ya[-1]) or 0) < -5 else ""))
    paras.append(f"{_He(c.name)} was there for {_count(len(yb), 'season')} and " + (f"won {_count(won_b, 'race')}." if won_b else "didn't win a race."))
    return {"when": (yb[0], 0), "score": 52 + min(40, worth), "title": c.pick("move-t", [f"{c.last} buys a team" if mine else f"{c.last} packs up", "His name on the door" if mine and _he(c.name) == "he" else "A new shop", "Moving day"]),
            "art": {"kind": "climb", "car": c.badge(yb[0]), "from": _ord(c.place(ya[-1])), "to": _ord(c.place(yb[0])), "note": f"in points, {ya[-1]} to {yb[0]}", "down": (c.place(yb[0]) or 0) > (c.place(ya[-1]) or 0)}, "paragraphs": paras,
            "quote": c.quote("move-own" if mine else "move-q", [("I sign the checks now", "I didn't know there'd be this many")] if mine else [("I walked into the wrong shop on the first day", "I'd been going there for years"), ("The people are nice and the coffee's better", "That's all I'm going to say about it"), ("I had to buy all new shirts", "I gave the old ones to my brother")])}


def _hurt(c):
    rows = [x for x in engine.injury_history if x.get("driver") == c.name and not x.get("series") and x.get("year") in c.rows and (x.get("races_missed") or 0) >= 5 and not x.get("career_ending")]
    if not rows:
        return None
    x = max(rows, key=lambda x: x["races_missed"])
    y, n = x["year"], x["races_missed"]
    back = [r for r in c.runs if (r["y"], r["i"]) > (y, x.get("race_index") or 0)]
    paras = [f"{c.last} got hurt in {_race({'race_name': x['race']})} in {y} and missed {_count(n, 'race')}." + (f" {x['substitute']} drove the car." if x.get("substitute") not in (None, "", "TBD") else "")]
    if back:
        paras.append(f"{_He(c.name)} came back at {back[0]['race']['track']} and finished {_ord(back[0]['at'])}. {_season_line(c, y)}")
        win = next((r for r in back if r["at"] == 1), None)
        if win:
            paras.append(f"The next win was {_race(win['race'])}" + (f" in {win['y']}. " if win["y"] != y else ". ") + c.win_story(win))
    return {"when": (y, x.get("race_index") or 0), "score": 40 + n * 2, "title": c.pick("hurt-t", [f"{c.last} has to sit", "Doctor's orders", "On the couch"]), "art": {"kind": "big", "car": c.badge(y), "number": str(n), "label": "races missed"}, "paragraphs": paras,
            "quote": c.quote("hurt-q", [("I watched every race from my couch", "I yelled at the TV a lot"), ("The doctors told me to rest", "I built a deck")])}


def _lost_title(c):
    """A champion who had another one right there."""
    if not c.ours:
        return None
    rows = [(g, y, t) for y in c.years if c.place(y) == 2 and not _playoffs(y) for g, t in [(_margin(y)[0], (engine.standings_history.get(y) or [{}])[0].get("driver"))] if g is not None and 0 <= g <= 30 and t]
    for gap, y, champ in sorted(rows):
        ending, chart = _last_race(c, y, champ, c.name)
        if not ending:
            continue
        n = len(c.won(y))
        paras = [f"{c.last} finished second in {y}. " + (f"{champ} beat {_he(c.name, 'object')} by {_count(gap, 'point')}." if gap else f"{_He(c.name)} and {champ} had the same number of points, and {champ} won the tiebreaker."), ending,
                 (f"{_He(c.name)} won {_count(n, 'race')} that year" if n else f"{_He(c.name)} didn't win a race that year") + f" and had {_count(c.rows[y].get('top10') or 0, 'top ten')}."
                 + (f" {_He(c.name)} got {_he(c.name, 'possessive')} championship in {min(x for x in c.ours if x > y)}, so {_he(c.name)} didn't have to think about it forever." if any(x > y for x in c.ours) else f" {_He(c.name)} already had one, and that helped a little.")]
        return {"when": (y, 98), "score": 74 - gap * 0.5, "title": (f"{_cap(_count(gap, 'point'))} short" if gap else "A tie for first"), "art": chart, "paragraphs": paras,
                "quote": c.quote("lost-q", [("I can tell you every spot I gave up that year", "I've got a list"), ("I shook his hand and everything" if _he(champ) == "he" else "I shook her hand and everything", "Then I went and sat in the truck for a while"), ("People tell me second's pretty good", "They've never finished second")])}
    return None


def _got_away(c):
    """The race he lost."""
    best, close = None, 0
    for k, run in enumerate(c.runs):
        race, at = run["race"], run["at"]
        if at == 1:
            continue
        photo = re.search(rf"beat {re.escape(c.name)} to the line by ([\d.]+) seconds", race.get("photo_finish_note") or "")
        passed = f"last-lap pass on {c.name} for the win" in (race.get("last_lap_pass_note") or "")
        crashed = f"Leader {c.name} crashed on the last lap" in (race.get("final_lap_caution_note") or "")
        close += bool(photo)
        if not (photo or passed or crashed):
            continue
        led = run["row"].get("laps_led") or 0
        score = 48 + (14 if photo else 0) + (12 if crashed else 0) + (18 if race.get("race_name") == "Daytona 500" else 9 if race.get("race_name") in engine.crown_jewel_race_names else 0) + min(14, led * 0.1) + (6 if photo and float(photo.group(1)) <= 0.01 else 0) + (8 if not c.wins or k < c.wins[0] else 0)
        if best is None or score > best[0]:
            best = (score, k, run, photo, passed, crashed, led)
    if not best:
        return None
    score, k, run, photo, passed, crashed, led = best
    race, y, w = run["race"], run["y"], run["race"]["winner"]
    lw, spot = engine._ln(w), _ord(run["at"])
    front = f"{c.last} led {_count(led, 'lap')} in {_race(race)} in {y}" if led >= 10 else f"{c.last} had a shot at {_race(race)} in {y}"
    if photo:
        seconds = photo.group(1).lstrip("0")
        text = f"{front}. {w} beat {_he(c.name, 'object')} to the line by {seconds} seconds."
        if passed:
            text += f" {lw} got around {_he(c.name, 'object')} on the last lap."
        art = {"kind": "big", "car": c.badge(run=run), "number": seconds, "label": f"seconds, {race.get('track')}, {y}"}
    elif crashed:
        text = f"{front} and had the lead on the last lap. Then {_he(c.name)} crashed. {w} won it under yellow, and {c.last} finished {spot}."
        art = {"kind": "climb", "car": c.badge(run=run), "from": "1st", "to": spot, "note": f"last lap, {race.get('race_name')}, {y}", "down": True}
    else:
        text = f"{front} and had the lead with one lap to go. {w} passed {_he(c.name, 'object')} on the last lap, and {c.last} finished {spot}."
        rows = {r["driver"]: r for r in race["results"]}
        art = {"kind": "feud", "cars": [c.badge(run=run), _icon(rows[w], w)], "note": f"{race.get('race_name')}, {y}"}
    paras = [text]
    early = not c.before["wins"] and (not c.wins or k < c.wins[0])
    later = next((c.runs[j] for j in c.wins if j > k and c.runs[j]["race"]["track"] == race["track"]), None)
    again = next((c.runs[j] for j in c.wins if j > k), None)
    if early and again:
        paras.append(f"{_He(c.name)} hadn't won a race yet at that point. {_He(c.name)} got one {_count(c.wins[0] - k, 'start')} later, at {again['race']['track']}.")
    elif later:
        paras.append(f"{_He(c.name)} got one back. {_He(c.name)} won at {race['track']} in {later['y']}" + (" by a lot more than that." if photo and later["race"].get("photo_finish_note") == "" and (later["row"].get("laps_led") or 0) > 60 else "."))
    elif any(c.runs[j]["race"]["track"] == race["track"] for j in c.wins):
        paras.append(f"{_He(c.name)} had won there before, but {_he(c.name)} never did again.")
    elif y == c.years[-1]:
        paras.append(f"{_He(c.name)} was done after that season, so {_he(c.name)} never got another shot at it.")
    else:
        paras.append(f"{_He(c.name)} never did win at {race['track']}" + (" in all those years." if c.before["starts"] <= 0 and len(c.years) >= 10 else " after that." if c.before["starts"] else "."))
    seconds_n = sum(1 for r in c.runs if r["at"] == 2)
    if close > 1:
        paras.append(f"It wasn't the only one, either. {_He(c.name)} lost {_n(close)} photo finishes " + (f"from {c.years[0]} on." if c.real else f"in {_he(c.name, 'possessive')} career."))
    elif seconds_n >= 10 and not c.real:
        paras.append(f"{_He(c.name)} finished second {seconds_n} times" + c.pick("away-2", [". That one probably stuck around the longest.", ", so he had some practice at it." if _he(c.name) == "he" else ", so she had some practice at it.", ".", " in all."]))
    return {"when": (y, run["i"]), "score": score, "title": c.pick("away-t", ["The one that got away", f"{race['track']}, {y}", "One lap too many" if passed or crashed else "By that much", f"{lw} gets there first" if not crashed else "So close"]), "art": art, "paragraphs": paras,
            "quote": c.quote("away-q", [("I've seen the replay about 100 times", "I keep thinking it'll come out different"), ("Everybody told me it was a great finish", "It was all right"), ("I knew where he was going to go" if _he(w) == "he" else "I knew where she was going to go", "I went there about a second too late"),
                                          ("My kids still bring it up", "They weren't even born yet")], w=lw)}


def _track(c):
    """A track that was his."""
    by = {}
    for k in c.wins:
        by.setdefault(c.runs[k]["race"]["track"], []).append(c.runs[k])
    if not by:
        return None
    track, runs = max(by.items(), key=lambda kv: (len(kv[1]), kv[1][-1]["y"]))
    if len(runs) < 4:
        return None
    a, z = runs[0]["y"], runs[-1]["y"]
    visits = [r for r in c.runs if r["race"]["track"] == track]
    rest = {}
    for y in c.years:
        for race in c.races[y]:
            if race.get("track") == track and race.get("winner") != c.name:
                rest[race["winner"]] = rest.get(race["winner"], 0) + 1
    paras = [f"{c.last} won at {track} {_n(len(runs))} times between {a} and {z}." if c.real else f"{c.last} won at {track} {_n(len(runs))} times. The first was in {a}, and the last was in {z}."]
    best, streak = [], []
    for r in visits:
        streak = streak + [r] if r["at"] == 1 else []
        best = list(streak) if len(streak) > len(best) else best
    if len(best) >= 2:
        paras.append(f"{_He(c.name)} won there {'twice' if len(best) == 2 else _n(len(best)) + ' times'} in a row at one point, from {best[0]['y']} to {best[-1]['y']}." if best[0]["y"] != best[-1]["y"] else f"{_He(c.name)} won {'both races' if len(best) == 2 else _n(len(best)) + ' in a row'} there in {best[0]['y']}.")
    if rest:
        other, n = max(rest.items(), key=lambda kv: kv[1])
        line = f"Nobody else won there more than {'once' if n == 1 else 'twice' if n == 2 else _n(n) + ' times'} " + (f"from {c.years[0]} on." if c.real else f"while {_he(c.name)} was racing.") if n < len(runs) else f"The only trouble was {other}, who won there {_n(n)} times in the same years." if n > len(runs) else f"{other} won there {_n(n)} times in the same years, so they took turns."
        paras[-1] += " " + line if len(paras) > 1 else ""
        if len(paras) == 1:
            paras.append(line)
    tens, last = sum(r["at"] <= 10 for r in visits), visits[-1]
    paras.append(f"{_He(c.name)} finished in the top ten in {_n(tens)} of {'the last ' if c.real else ''}{_n(len(visits))} races {_he(c.name) + ' ran ' if c.real else ''}there. The last time, in {last['y']}, {_he(c.name)} " + ("won." if last["at"] == 1 else f"finished {_ord(last['at'])}."))
    return {"when": (runs[len(runs) // 2]["y"], runs[len(runs) // 2]["i"]), "score": 46 + 7 * len(runs) + 4 * (len(best) - 1), "title": c.pick("track-t", [*([] if c.real else [f"{_cap(_n(len(runs)))} at {track}"]), f"Good at {track}", f"{c.last} likes {track}"]),
            "art": {"kind": "wins", "rows": [{**c.badge(run=r), "track": str(r["y"])} for r in runs[:12]]}, "paragraphs": paras,
            "quote": c.quote("track-q", [("I couldn't tell you why I was good there", "I didn't want to look into it too much"), ("I know every bump at that place", "I named a few of them"), ("I liked driving in the gate", "I liked driving out with the trophy, too"), ("They ought to charge me rent", "Don't tell them I said that")])}


def _starts_before(name):
    """Cup starts from before the league."""
    stats = engine.career_stats.get(name) or (engine.retired_record_of(name) or {}).get("stats") or {}
    return max(0, (stats.get("starts") or 0) - sum((engine.driver_yearly_stats[name][y].get("starts") or 0) for y in _seasons(name)))


def _other_guy(c):
    """Somebody he spent a career next to: a teammate first, or whoever he was always around in points."""
    mine = {y: c.rows[y] for y in c.years if (c.rows[y].get("starts") or 0) >= 20 and c.place(y)}
    best = None
    for name, rows in engine.driver_yearly_stats.items():
        if name == c.name:
            continue
        both = [y for y in mine if (rows.get(y) or {}).get("starts", 0) >= 20 and rows[y].get("standings_position")]
        mates = [y for y in both if rows[y].get("team") == mine[y].get("team")]
        for years, mate in ((mates, True), (both, False)):
            if len(years) < (4 if mate else 7):
                continue
            # Two drivers who both raced in real life have more seasons
            # together than the league knows about. (Fine if one of them had
            # just got there and they weren't teammates yet.)
            if c.real and (had := _starts_before(name)) and not (mate and min(had, c.before["starts"]) <= 45 and years[0] > engine.league_start_year):
                continue
            avg = sum(rows[y]["standings_position"] for y in years) / len(years)
            apart = sum(abs(rows[y]["standings_position"] - mine[y]["standings_position"]) for y in years) / len(years)
            wins = sum(rows[y].get("wins") or 0 for y in years)
            ahead = sum(mine[y]["standings_position"] < rows[y]["standings_position"] for y in years)
            if avg > (13 if mate else 9) or wins < 4 or not mate and not (apart <= 7 and 0.3 <= ahead / len(years) <= 0.7):
                continue
            score = 44 + min(16, len(years) * 1.6) + max(0, 12 - avg) + max(0, 8 - apart) + (8 if mate else 0) + (6 if any(rows[y]["standings_position"] == 1 for y in years) else 0)
            if best is None or score > best[0]:
                best = (score, name, years, mate, rows)
    if not best:
        return None
    score, name, years, mate, rows = best
    ln = engine._ln(name)
    if ln == c.last:
        ln = name.split()[0]
    ahead = sum(mine[y]["standings_position"] < rows[y]["standings_position"] for y in years)
    w1, w2 = sum(mine[y].get("wins") or 0 for y in years), sum(rows[y].get("wins") or 0 for y in years)
    t1, t2 = [y for y in years if mine[y]["standings_position"] == 1], [y for y in years if rows[y]["standings_position"] == 1]
    front = met = one_two = 0
    for y in years:
        for race in c.races[y]:
            at = {r["driver"]: i for i, r in enumerate(race["results"], start=1)}
            if c.name in at and name in at:
                met += 1
                front += at[c.name] < at[name]
                one_two += {at[c.name], at[name]} == {1, 2}
    paras = [f"{c.last} and {name} were teammates at {mine[years[0]].get('team')} for {_n(len(years))} seasons. {c.last} finished ahead of {_he(name, 'object')} in points in {_n(ahead)} of them." if mate and ahead
             else f"{c.last} and {name} were teammates at {mine[years[0]].get('team')} for {_n(len(years))} seasons, and {ln} finished ahead of {_he(c.name, 'object')} in points in every one of them." if mate
             else f"{c.last} and {name} raced each other for {_n(len(years))} seasons, and they were usually pretty close in points. {c.last} finished ahead in {_n(ahead)} of those years." if ahead
             else f"{c.last} and {name} raced each other for {_n(len(years))} seasons, and {ln} finished ahead in points every time."]
    if met:
        paras.append((f"They were in {met} races together. " + (f"{c.last} finished in front in {front}." if front * 2 > met else f"{ln} finished in front in {met - front}." if front * 2 < met else "Each one beat the other in half of them."))
                     + (f" They finished first and second {'once' if one_two == 1 else 'twice' if one_two == 2 else _n(one_two) + ' times'}." if one_two else ""))
    text = f"{c.last} won {_count(w1, 'race')} in that time" + (f", and so did {ln}." if w1 == w2 else f" and {ln} won {_n(w2)}.")
    if t2 and not t1:
        text += f" {ln} got {'a championship' if len(t2) == 1 else _count(len(t2), 'championship')}, too, and {c.last} " + ("was second that year." if len(t2) == 1 and mine[t2[0]]["standings_position"] == 2 else f"finished {_ord(mine[t2[0]]['standings_position'])} that year." if len(t2) == 1 else "had to go to the parties.")
    elif t1 and t2:
        text += f" They both won championships, with {_n(len(t1))} for {c.last} and {_n(len(t2))} for {ln}."
    elif t1:
        text += f" {c.last} won {'the championship in ' + str(t1[0]) if len(t1) == 1 else _count(len(t1), 'championship')}, and {ln} never did in those years."
    paras.append(text)
    side = lambda who, table, w, t: {"car": _icon(table[years[-1]], who), "label": engine._ln(who) if engine._ln(who) != engine._ln(name) or who == name else who, "rows": [{"n": str(w), "text": "win" if w == 1 else "wins"}, {"n": str(len(t)), "text": "championship" if len(t) == 1 else "championships"}, {"n": str(sum(table[y].get("top10") or 0 for y in years)), "text": "top 10s"}]}
    return {"when": (years[len(years) // 2], 10), "score": score, "title": c.pick("guy-t", [f"{c.last} and {ln}", "The car down the hall" if mate else "Always around", f"The other car" if mate else f"{ln} again"]), "who": name,
            "art": {"kind": "two", "sides": [side(c.name, mine, w1, t1), side(name, rows, w2, t2)]}, "paragraphs": paras,
            "quote": c.quote("guy-m" if mate else "guy-q", [("We'd have dinner after the races", "Whoever finished behind had to pay"), ("I learned a lot from {o}", "I'm not telling you what"), ("People thought we didn't like each other", "We were fine by Tuesday")] if mate else
                             [("I'd look in the mirror and there {h} was", "I'd look out the windshield, and it was the same thing"), ("I probably spent more time around {o} than my family", "We talked about the same amount")], o=ln, h=_he(name))}


def _popular(c):
    years = sorted(int(y) for y, r in (engine.most_popular_driver_history or {}).items() if (r or {}).get("driver") == c.name and int(y) in c.rows)
    if len(years) < 2:
        return None
    long = max(_runs_of(years), key=len)
    dry = [y for y in years if not c.won(y)]
    old = sorted(y for y, n in (engine.REAL_MPD_HISTORY or {}).items() if n == c.name and y < years[0])
    paras = [f"The fans had already voted {c.last} the Most Popular Driver {_n(len(old))} times going into {years[0]}. {_He(c.name)} won it {_n(len(years))} more times after that" + (", every year in a row." if len(long) == len(years) else ".")] if len(old) >= 2 else [
             f"The fans voted {c.last} the Most Popular Driver {'twice' if len(years) == 2 else _n(len(years)) + ' times'}" + (f", in {_and([str(y) for y in years])}." if len(years) <= 3 else f". The first was in {years[0]}, and the last was in {years[-1]}.")
             + (f" That includes {_n(len(long))} in a row." if 3 <= len(long) < len(years) else " They were all in a row." if len(long) == len(years) >= 3 else "")]
    low = max(years, key=lambda y: c.place(y) or 0)
    if dry:
        paras.append(f"{_He(c.name)} didn't win a race in {_and([str(y) for y in dry]) if len(dry) <= 3 else _n(len(dry)) + ' of those seasons'}, and they voted for {_he(c.name, 'object')} anyway." if len(dry) < len(years) else f"{_He(c.name)} didn't win a race in any of those years. They didn't seem to care.")
    elif (c.place(low) or 0) >= 12:
        paras.append(f"{_He(c.name)} was {_ord(c.place(low))} in points in {low}, and they voted for {_he(c.name, 'object')} anyway.")
    else:
        paras.append(f"It helps to win. {_He(c.name)} won {_count(sum(len(c.won(y)) for y in years), 'race')} in those seasons.")
    return {"when": (years[len(years) // 2], 97), "score": 44 + min(40, 6 * len(years)), "title": c.pick("pop-t", ["Everybody's favorite", f"The fans like {c.last}", "Most popular"]), "art": {"kind": "big", "car": c.badge(years[-1]), "number": str(len(years) + len(old)), "label": "times voted Most Popular Driver"}, "paragraphs": paras,
            "quote": c.quote("pop-q", [("I signed a lot of autographs", "One guy had me sign his cast. It was somebody else's name on it"), ("I appreciate every one of those votes", "My mom had about 400 of them"), ("They cheered for me at the airport once", "I'd missed my flight")])}


def _oddities(c):
    """The other things that happened."""
    bits = []
    winning = _runs_of([y for y in c.years if c.won(y)])
    long = max(winning, key=len, default=[])
    if len(long) >= 8:
        bits.append((len(long), f"{c.last} won at least one race every season from {long[0]} to {long[-1]}." if c.real else f"{c.last} won at least one race in {_n(len(long))} straight seasons, from {long[0]} to {long[-1]}.", {"kind": "big", "car": c.badge(long[-1]), "number": f"{long[0]}-{long[-1]}" if c.real else str(len(long)), "label": "a win every season" if c.real else "seasons in a row with a win"}))
    back = max((c.runs[k] for k in c.wins if isinstance(c.runs[k]["row"].get("start"), int)), key=lambda r: r["row"]["start"], default=None)
    if back and back["row"]["start"] >= 33:
        field, start = len(back["race"]["results"]), back["row"]["start"]
        bits.append((9 + (start - 33), f"{_He(c.name)} won {_race(back['race'])} in {back['y']} after starting {'dead last' if start == field else _ord(start)}. " + c.pick("odd-2", [f"{_He(c.name)} passed everybody at least once.", "Qualifying isn't everything."]) + f"", {"kind": "climb", "car": c.badge(run=back), "from": _ord(start), "to": "1st", "note": f"{back['race'].get('race_name')}, {back['y']}"}))
    lost = next((r for r in c.runs if r["row"].get("disqualified") and (r["row"].get("dq_finished") == 1)), None)
    if lost:
        bits.append((12, f"{_He(c.name)} crossed the line first in {_race(lost['race'])} in {lost['y']}, but the car failed inspection, and they took the win away. {lost['race'].get('winner')} got the trophy.", {"kind": "climb", "car": c.badge(run=lost), "from": "1st", "to": _ord(lost["at"]), "note": f"{lost['race'].get('race_name')}, {lost['y']}", "down": True}))
    flips = [x for x in engine.get_driver_history_events(c.name) if x.get("type") == "flip" and x.get("year") in c.rows]
    rolls = lambda x: int((re.search(r"rolled (\d+)", x["text"]) or [0, 0])[1])
    if flips:
        x = max(flips, key=rolls)
        k = next((k for k, r in enumerate(c.runs) if r["y"] == x["year"] and r["i"] + 1 == x.get("race_number")), None)
        if k is not None and rolls(x) >= 1:
            after = c.runs[k + 1] if k + 1 < len(c.runs) else None
            bits.append((6 + 2 * rolls(x), f"{_His(c.name)} car went over in {_race(c.runs[k]['race'])} in {x['year']} and rolled {'once' if rolls(x) == 1 else 'twice' if rolls(x) == 2 else _n(rolls(x)) + ' times'}." + (f" {_He(c.name)} was back in the car at {after['race']['track']} and finished {_ord(after['at'])}." if after else "") + (f" It happened {_n(len(flips))} times in all." if len(flips) > 2 else ""),
                         {"kind": "big", "car": c.badge(run=c.runs[k]), "number": str(rolls(x)), "label": f"roll{'' if rolls(x) == 1 else 's'} at {c.runs[k]['race']['track']}"}))
    fans = [y for y, r in (engine.most_popular_driver_history or {}).items() if (r or {}).get("driver") == c.name and int(y) in c.rows]
    if len(fans) == 1:
        bits.append((5, f"The fans voted {_he(c.name, 'object')} the Most Popular Driver in {fans[0]}. It was the only time {_he(c.name)} won it.", None))
    for y in c.years:
        n = 0
        while n < len(c.races[y]) and c.races[y][n].get("winner") == c.name:
            n += 1
        if n >= 2:
            bits.append((6 + 5 * n, f"{_He(c.name)} won the first {_n(n)} races of {y}" + (", and people were already handing " + _he(c.name, "object") + " the championship." if n >= 3 else ".") + (f" {_He(c.name)} got it, too." if y in c.ours else f" {_He(c.name)} finished {_ord(c.place(y))} in points."), {"kind": "wins", "rows": [{**c.badge(run=r), "track": r["race"]["track"]} for r in c.won(y)[:n]]}))
            break
    first_place = [y for y in c.years if c.rows[y].get("regular_season_position") == 1 and (c.rows[y].get("made_chase"))]
    empty = [y for y in first_place if y not in c.ours]
    if len(first_place) >= 2 and empty:
        bits.append((6 + len(empty), (f"From {c.years[0]} on, {_he(c.name)}" if c.real else _He(c.name)) + f" led the points at the end of the regular season {'twice' if len(first_place) == 2 else _n(len(first_place)) + ' times'}" + (" and didn't win the championship in any of those years." if len(empty) == len(first_place) else f", but {_he(c.name)} only turned {_n(len(first_place) - len(empty))} of those into a championship."), None))
    wet = next((c.runs[k] for k in c.wins if "short" in str(c.runs[k]["race"].get("weather_note") or "") and (c.runs[k]["race"].get("race_laps") or 0) < (c.runs[k]["race"].get("scheduled_laps") or 0)), None)
    if wet and wet is not back:
        bits.append((8, f"{_He(c.name)} won {_race(wet['race'])} in {wet['y']} because it rained. They stopped it after {wet['race']['race_laps']} of the {wet['race']['scheduled_laps']} laps, and {_he(c.name)} was in front.", {"kind": "big", "car": c.badge(run=wet), "number": str(wet["race"]["race_laps"]), "label": f"of {wet['race']['scheduled_laps']} laps, {wet['race'].get('race_name')}"}))
    for k in c.wins[::-1]:
        td = engine.get_team_by_name(c.runs[k]["row"].get("team"))
        if td and td.get("closed") and td.get("closed_year") in (c.runs[k]["y"], c.runs[k]["y"] + 1):
            r = c.runs[k]
            bits.append((13, f"{_He(c.name)} won {_race(r['race'])} for {r['row'].get('team')} in {r['y']}, which was the team's last season. {_He(c.name)} had to find a new job a few weeks later.", None))
            break
    poles = sum(1 for r in c.runs if r["row"].get("start") == 1)
    if poles >= 25 and not c.before["starts"]:
        bits.append((7, f"{_He(c.name)} started from the pole {poles} times and won {_n(sum(1 for k in c.wins if c.runs[k]['row'].get('start') == 1))} of those races.", None))
    if len(bits) < 2:
        return None
    bits = sorted(bits, key=lambda b: -b[0])[:4]
    art = next((b[2] for b in bits if b[2]), {"kind": "car", "car": c.main_badge()})
    paras = [b[1] for b in bits]
    paras[0] = re.sub(r"^(He|She|They) ", f"{c.last} ", paras[0])
    paras[0] = re.sub(r"^(His|Her|Their) car", f"{_s(c.last)} car", paras[0])
    return {"when": (c.years[len(c.years) // 2], 55), "score": 36 + sum(b[0] for b in bits) * 0.9, "title": c.pick("odd-t", ["A few other things", "Odds and ends", "Meanwhile", "It wasn't all trophies", "Upside down and backward" if art.get("label", "").startswith("roll") else "Some other days"]), "art": art, "paragraphs": paras, "quote": None}


def _cutline(c):
    """Getting into the Chase with nothing to spare, or not getting in."""
    best = None
    for y in c.years:
        mine = c.rows[y]
        settings = (engine.owner_chase_settings_history or {}).get(y) or {}
        rows = sorted((r for r in engine.standings_history.get(y) or [] if r.get("regular_season_position")), key=lambda r: r["regular_season_position"])
        into, out = [r for r in rows if r.get("made_chase")], [r for r in rows if not r.get("made_chase")]
        if not into or not out:
            continue
        last_in, first_out = into[-1], out[0]
        gap = (last_in.get("regular_season_points") or 0) - (first_out.get("regular_season_points") or 0)
        if last_in["regular_season_position"] > first_out["regular_season_position"] or not 0 <= gap <= 12 or c.name not in (last_in["driver"], first_out["driver"]):
            continue
        made = last_in["driver"] == c.name
        score = 76 - gap + (max(0, 14 - 2 * (c.place(y) or 99)) + (20 if y in c.ours else 0) if made else 6)
        if best is None or score > best[0]:
            best = (score, y, made, gap, first_out if made else last_in, rows, settings)
    if not best:
        return None
    score, y, made, gap, other, rows, settings = best
    chase = "Playoffs" if settings.get("format") == "playoffs" else "Chase"
    cut = (settings.get("regular_season_races") or engine.REGULAR_SEASON_RACES) - 1
    s, them = c.season(y), other["driver"]
    points = _count(gap, "point") if gap else None
    text = (f"{c.last} got the last spot in the {chase} in {y}, " + (f"{points} ahead of {them}." if gap else f"and it took a tiebreaker to beat {them}.")) if made else f"{c.last} missed the {chase} by {points} in {y}. {them} got the last spot." if gap else f"{c.last} and {them} were tied for the last spot in the {chase} in {y}, and {them} won the tiebreaker."
    paras = [text]
    a, b = (s.finish(c.name, cut), s.finish(them, cut)) if cut < len(s.races) else (None, None)
    if a and b:
        paras.append(f"The last race to settle it was {_race(s.races[cut])}. {c.last} finished {_ord(a)} and {engine._ln(them)} finished {_ord(b)}.")
    late = [r for r in c.won(y) if r["i"] > cut]
    if made:
        paras.append("Nobody was expecting much after that. " + (f"{_He(c.name)} won {_count(len(late), 'race')} in the {chase} and " if late else f"{_He(c.name)} ") + ("won the championship." if y in c.ours else f"finished {_ord(c.place(y))} in points.") if (c.place(y) or 99) <= 8 else f"It didn't last. {_He(c.name)} finished {_ord(c.place(y))} in points.")
    else:
        paras.append(f"{_He(c.name)} still had {_count(len(s.races) - cut - 1, 'race')} to run" + (f", and {_he(c.name)} won at {_and(list(dict.fromkeys(r['race']['track'] for r in late))[:3])} once it was too late to help." if late else "."))
    at = next(i for i, r in enumerate(rows) if r["driver"] == c.name)
    return {"when": (y, cut), "score": score, "title": "From the last spot to first" if made and y in c.ours else c.pick("cut-t", [f"{_cap(points or 'a tiebreaker')}", "The last spot", f"{c.last} gets in" if made else "First one out"]),
            "art": {"kind": "table", "rows": [{**s.badge(r["driver"]), "place": r["regular_season_position"], "points": r.get("regular_season_points"), "in": bool(r.get("made_chase"))} for r in rows[max(0, at - 2):at + 2]]}, "paragraphs": paras,
            "quote": c.quote("cut-in" if made else "cut-q", [("I looked at the scoreboard about 40 times on the cooldown lap", "It never changed"), ("I had my crew chief check the math", "Then I had him check it again")] if made else [("I had plans to be nervous all fall", "I had to find something else to do"), ("You go back and look for every point you gave away", "I found them pretty quick")])}


def _kind_of_track(c):
    """Somebody who did a lot of his winning at one kind of track."""
    wins = [c.runs[k] for k in c.wins]
    if len(wins) < 8:
        return None
    of = lambda r: "road" if str(r["race"].get("type")) in ("road", "road_course", "street", "street_course") else str(r["race"].get("type"))
    for kind, least, name, titles in (("road", 0.4, "road courses", ["Right turns, too", "Both ways"]), ("superspeedway", 0.3, "the big tracks", ["In the draft", "Wide open"])):
        mine = [r for r in wins if of(r) == kind]
        if len(mine) < 5 or len(mine) < least * len(wins):
            continue
        visits = [r for r in c.runs if of(r) == kind]
        paras = [f"{c.last} won {len(wins)} races after {c.years[0] - 1}, and {_n(len(mine))} of them were on {name}." if c.before["wins"] else f"{c.last} won {len(wins)} races, and {_n(len(mine))} of them were on {name}.",
                 f"The first was at {mine[0]['race']['track']} in {mine[0]['y']}. {c.win_story(mine[0])}",
                 f"{_He(c.name)} finished in the top ten in {_n(sum(r['at'] <= 10 for r in visits))} of {_n(len(visits))} races on them{f' from {c.years[0]} on' if c.real else ''}, so the other teams knew where to look."]
        return {"when": (mine[len(mine) // 2]["y"], mine[len(mine) // 2]["i"]), "score": 56 + 35 * len(mine) / len(wins) + len(mine), "title": c.pick("kind-t", titles), "art": _wins_art(c, mine), "paragraphs": paras,
                "quote": c.quote("kind-road" if kind == "road" else "kind-q", [("I like having something to do with my right foot", "The left one gets jealous"), ("Everybody else complains about those places", "I let them")] if kind == "road" else [("You can't see anything out there", "I just follow the guy in front until he does something dumb"), ("Half of it's luck", "I've had a lot of luck")])}
    return None


def _other_series(career=False):
    """The series besides Cup (career: only the ones that lead somewhere).
    The Olympics are told on their own (_olympics)."""
    return [k for k in reversed(engine.ALL_LOWER_SERIES_KEYS) if not engine.is_olympics(k)
            and not (career and (engine.is_tournament(k) or engine.extra_series_roster(k) == "senior"))]


def _label(key):
    return engine.LOWER_SERIES_LABELS.get(key) or engine.get_series_name(key)


def _in(key):
    """\"the Truck Series\", but \"IROC\"."""
    return _label(key) if key == "iroc" else f"the {_label(key)}"


def _ran(name, key, since=0, until=9999):
    """{season: his row} in a series."""
    table = engine.lower_series_standings_dict(key) or {}
    return {y: table[y][name] for y in sorted(y for y in table if isinstance(y, int)) if since <= y <= until and ((table[y] or {}).get(name) or {}).get("starts")}


def _won_titles(name, key):
    return (engine.series_champions_by_driver().get(name) or {}).get(key) or []


def _ladder_title(champion):
    won = [(y, key) for key, years in champion.items() for y in years]
    if not won:
        return None
    if len(won) == 1:
        return f"On top of {_in(won[0][1])}"
    return f"{_cap(_n(len(won)))} titles on the way up"


def _ladder(c):
    """What he did before the Cup Series."""
    if c.before["starts"] > 0 or not c.runs:
        return None
    full = next((x for x in c.years if (c.rows[x].get("starts") or 0) >= 20), c.years[0])
    stops, champion = [], {}
    for key in _other_series(career=True):
        rows = _ran(c.name, key, until=full - 1)
        if rows:
            champion[key] = [y for y in _won_titles(c.name, key) if y in rows]
            stops.append((min(rows), key, list(rows), sum(r["starts"] for r in rows.values()), sum(r.get("wins") or 0 for r in rows.values()), max(rows.items(), key=lambda x: x[1].get("wins") or 0)))
    total = sum(s[4] for s in stops)
    if total < 5 and not any(champion.values()):
        return None
    # (the ones worth telling, if he's been everywhere)
    stops = sorted((s for s in stops if s[3] >= 5 or champion[s[1]]), key=lambda s: (-len(champion[s[1]]), -s[4], -s[3]))[:4]
    order, paras = _other_series(), []
    for _y, key, years, starts, wins, best in sorted(stops, key=lambda s: (s[0], order.index(s[1]))):
        when = f"in {years[0]}" if years[0] == years[-1] else f"from {years[0]} to {years[-1]}"
        text = f"{c.last if not paras else _He(c.name)} ran {_count(starts, 'race')} in {_in(key)} {when} and " + (f"won {_n(wins)} of them." if wins and starts > 1 else "won it." if wins else "didn't win one.")
        if champion[key]:
            text += f" {_He(c.name)} was the champion in {_and([str(y) for y in champion[key]])}" + (f", when {_he(c.name)} won {_n(best[1]['wins'])} times." if best[0] in champion[key] and (best[1].get('wins') or 0) > 1 and len(years) > 1 else ".")
        elif wins >= 4 and len(years) > 1 and (best[1].get("wins") or 0) >= 3:
            text += f" {'All' if best[1]['wins'] == wins else _cap(_n(best[1]['wins']))} of those were in {best[0]}."
        paras.append(text)
    if not paras:
        return None
    c.told.add("ladder")
    paras.append(f"{_He(c.name)} had {_n(total)} wins before {_he(c.name)} ever got a full-time Cup ride, so it didn't come out of nowhere." if total >= 10 else "Cup teams were calling by then.")
    row = c.rows[full]
    return {"when": (c.years[0], -2), "score": 998, "title": _ladder_title(champion) or c.pick("lad-t", ["Before the big cars", "The way up", f"Who's {c.last}?"]), "art": {"kind": "big", "car": {**_icon(row, c.name)}, "number": str(total), "label": f"win{'' if total == 1 else 's'} before {_he(c.name)} went Cup racing"}, "paragraphs": paras, "quote": None}


def _side_jobs(c):
    """What he won in other series while he had a full-time Cup ride."""
    full = [y for y in c.years if (c.rows[y].get("starts") or 0) >= 20]
    if not full:
        return None
    found = []
    for key in _other_series():
        rows = _ran(c.name, key, full[0], full[-1])
        titles, wins = [y for y in _won_titles(c.name, key) if y in rows], sum(r.get("wins") or 0 for r in rows.values())
        if titles or wins >= 3:
            found.append((len(titles), wins, key, rows, titles))
    if not found:
        return None
    found.sort(key=lambda x: (-x[0], -x[1]))
    paras = []
    for n, wins, key, rows, titles in found[:3]:
        starts, first, last = sum(r["starts"] for r in rows.values()), min(rows), max(rows)
        when = f"in {first}" if first == last else f"between {first} and {last}"
        lead = f"{c.last} kept racing in other places after {_he(c.name)} got to the Cup Series. {_He(c.name)}" if not paras else _He(c.name)
        text = f"{lead} ran {_count(starts, 'race')} in {_in(key)} {when}" + (f" and won {'all' if wins == starts else _n(wins)} of them" if wins and starts > 1 else " and won it" if wins else "")
        paras.append(text + (f", and {_he(c.name)} was the champion in {_and([str(y) for y in titles])}." if titles else "."))
    n, wins, key, rows, titles = found[0]
    y = max(rows, key=lambda y: ((y in titles), rows[y].get("wins") or 0))
    row = rows[y]
    title = (f"Champion of {_in(key)}, too" if n == 1 else f"{_cap(_n(n))} more trophies for the shelf") if n else c.pick("side-t", ["The other job", "A busy weekend", "Can't stay away"])
    art = {"kind": "big", "car": _icon(row, c.name), "number": str(n or wins), "label": f"{_label(key)} {'championship' if n else 'win'}{'' if (n or wins) == 1 else 's'} on the side"}
    return {"when": (y, 98), "score": 14 + 14 * sum(x[0] for x in found) + min(20, sum(x[1] for x in found)), "title": title, "art": art, "paragraphs": paras,
            "quote": c.quote("side-q", [("Racing is what I do for fun, too", "I don't really have another hobby"), ("My car owner asked me what I was doing on my day off", "I told him I was racing"),
                                        ("You learn something every time you get in a different car", "Some of it even helps on Sunday")])}


def _the(country):
    name = engine.olympic_place_name(country) or ""
    return f"the {name}" if re.match(r"(United|Netherlands|Philippines|Dominican Republic|Bahamas|Czech Republic)", name) else name


def _games(name):
    """Every Olympics he raced in: [{y, place, row, host, country, won}]."""
    out, medals = [], engine.olympic_medals()
    for key, d in (engine.extra_series_defs or {}).items():
        if not engine.is_olympics(key):
            continue
        kept = engine._extra_state(key).get("medal_countries") or {}
        for y, row in _ran(name, key).items():
            if y not in medals:   # (still going on)
                continue
            podium = [n for n, _country in medals[y]]
            table = [r["driver"] for r in engine.get_lower_series_standings_rows(key, y)]
            place = podium.index(name) + 1 if name in podium else max(4, table.index(name) + 1)
            won = [w for w in (engine.lower_series_win_history or {}).get(y) or [] if w.get("series") == key and w.get("driver") == name]
            out.append({"y": y, "place": place, "row": row, "host": (d.get("hosts") or {}).get(str(y)), "won": won,
                        "country": (kept.get(str(y)) or {}).get(name) or engine.country_of_driver(name)})
    return sorted(out, key=lambda g: g["y"])


MEDALS = {1: "gold", 2: "silver", 3: "bronze"}


def _olympics(c):
    """His Olympics. It's always in the film if he won a medal."""
    games = _games(c.name)
    medals = [g for g in games if g["place"] <= 3]
    if not medals:
        return None
    paras = []
    for g in medals[:4]:
        medal, where = MEDALS[g["place"]], f" in {_the(g['host'])}" if g["host"] else ""
        text = (f"{c.last} went to the {g['y']} Olympics{where} to race for {_the(g['country'])} and came home with a {medal} medal." if not paras
                else f"{_He(c.name)} went back in {g['y']} and won {'another ' + medal if any(MEDALS[x['place']] == medal and x['y'] < g['y'] for x in medals) else 'a ' + medal + ' this time'}.")
        starts, wins = g["row"].get("starts") or 0, len(g["won"])
        if wins and wins == starts and starts > 1:
            text += f" {_He(c.name)} won all {_n(starts)} races."
        elif wins:
            text += f" {_He(c.name)} won {_n(wins)} of the {_n(starts)} races there."
        elif not paras:
            text += f" {_He(c.name)} did it without winning a race."
        paras.append(text)
    missed = [g for g in games if g["place"] > 3]
    if missed:
        g = missed[-1]
        paras.append(f"{_He(c.name)} also raced in the {g['y']} Games and finished {_ord(g['place'])}." if len(missed) == 1 else f"{_He(c.name)} raced in {_n(len(missed))} other Olympics and didn't get a medal in those.")
    best = min(medals, key=lambda g: (g["place"], g["y"]))
    golds = sum(1 for g in medals if g["place"] == 1)
    title = f"{_cap(_n(golds))} gold medals" if golds > 1 else c.pick("oly-g", ["Good as gold", f"{c.last} goes for the gold", "The gold medal"]) if golds else c.pick("oly-t", ["A trip to the Olympics", f"Racing for {_the(best['country'])}", "Something to wear around the house"])
    return {"when": (medals[0]["y"], 99), "score": 997, "title": title, "art": {"kind": "big", "car": _icon(best["row"], c.name), "number": _ord(best["place"]), "label": f"at the {best['y']} Olympics"}, "paragraphs": paras,
            "quote": c.quote("oly-q", [("You race for a team your whole life, and then one week you're racing for everybody back home", "I'll never forget that"),
                                       ("They played the anthem and I couldn't sing it", "I was trying not to cry on television") if golds else ("Standing up there with the flag behind you is something else", "I kept looking down at the medal"),
                                       ("My mother keeps the medal at her house", "I have to ask to see it")])}


def _elsewhere(name, since, most=2):
    """The races he ran in other series after his Cup days, a sentence for each series."""
    found = []
    for key in _other_series():
        rows = _ran(name, key, since)
        starts, wins = sum(r["starts"] for r in rows.values()), sum(r.get("wins") or 0 for r in rows.values())
        titles = [y for y in _won_titles(name, key) if y in rows]
        if titles or wins or starts >= 10:
            found.append((-len(titles), -wins, -starts, key, rows, titles))
    out = []
    for _t, wins, _s1, key, rows, titles in sorted(found, key=lambda x: x[:3])[:most]:
        first, last, wins = min(rows), max(rows), -wins
        when = f"in {first}" if first == last else f"from {first} to {last}"
        if not out:
            text = f"{_He(name)} raced in {_in(key)} {when}" + (f" and won {_count(wins, 'race')} there" if wins else "" if titles else " and didn't win there")
        else:
            text = f"{_He(name)} also " + (f"won {_n(wins)} {_label(key)} race{'' if wins == 1 else 's'} {when}" if wins else f"ran in {_in(key)} {when}" + ("" if titles else " and didn't win"))
        out.append(text + (f"{', and' if wins else ' and'} {_he(name)} was the champion in {_and([str(y) for y in titles])}." if titles else "."))
    return " ".join(out) or None


def _family(c):
    """A father, mother, brother or sister who raced."""
    for x in (engine.get_driver_bio_info(c.name) or {}).get("family") or []:
        kin, who = str(x.get("relation") or "").lower(), x.get("name")
        if kin not in ("father", "mother", "brother", "sister") or not who:
            continue
        wins = engine.get_all_time_win_total(who)
        titles = len(engine.cup_title_years(who))
        if titles or wins:
            return f"{_His(c.name)} {kin}, {who}, won {_count(wins, 'Cup race')}" + (f" and {_count(titles, 'championship')}" if titles else "") + (", so the name was already on some trophies." if kin in ("father", "mother") else ", so dinner could get competitive.")
        return f"{_His(c.name)} {kin}, {who}, raced too."
    return None


def _filled_in(c, full):
    """Races he ran for somebody who was hurt, before he had a ride."""
    for x in engine.injury_history:
        if x.get("substitute") != c.name or x.get("series") or not isinstance(x.get("year"), int) or x["year"] > full:
            continue
        runs = [r for r in c.runs if r["y"] == x["year"] and r["i"] >= (x.get("race_index") or 0) and str(r["row"].get("number")) == str(x.get("substitute_number") or x.get("number"))][:max(1, x.get("races_missed") or 1)]
        if runs and (x["year"] < full or runs[0]["i"] > c.runs[0]["i"] or runs[0] is c.runs[0]) and (c.rows[x["year"]].get("starts") or 0) < 20:
            best = min(r["at"] for r in runs)
            return f"{_He(c.name)} got into the #{runs[0]['row'].get('number')} in {x['year']} because {x['driver']} was hurt. {_He(c.name)} filled in for {_count(len(runs), 'race')}, and {'finished ' + _ord(best) if len(runs) == 1 else 'the best finish was ' + _ord(best)}." + (" Somebody was paying attention." if best <= 15 else "")
    return None


def _next_driver(c):
    """Whoever got his car, if that went well."""
    y = c.years[-1]
    team, number = c.rows[y].get("team"), str(c.rows[y].get("number"))
    names = engine.get_team_name_aliases(team) | {team}
    who, wins, titles = None, 0, 0
    for x in range(y + 1, engine.current_year + 1):
        found = [(r.get("driver"), r) for r in engine.standings_history.get(x) or [] if r.get("team") in names and str(r.get("number")) == number and (r.get("starts") or 0) >= 20]
        if not found or who and all(n != who for n, _r in found):
            break
        name, r = next((q for q in found if q[0] == who), found[0])
        if name == c.name:
            break
        who = name
        wins += r.get("wins") or 0
        titles += (r.get("position") or 0) == 1
    if not who or not (titles or wins >= 5):
        return None
    return f"{who} got the #{number} after that and won {_count(wins, 'race')}" + (f" and {_count(titles, 'championship')}" if titles else "") + " in it, so the car was in good hands."


def _hall(name):
    return next((h["year"] for h in engine.hall_of_fame_inductees if h.get("driver") == name), None)


def _end(c):
    if not c.runs:
        return None
    last, y = c.runs[-1], c.runs[-1]["y"]
    wins, starts = c.stats.get("wins") or len(c.wins), c.stats.get("starts") or len(c.runs)
    paras, art = [], {"kind": "big", "car": c.badge(y), "number": str(wins), "label": f"career win{'' if wins == 1 else 's'}"}
    since = len(c.runs) - 1 - c.wins[-1] if c.wins else None
    if c.wins and since:
        run = c.runs[c.wins[-1]]
        story = c.win_story(run) if (run["y"], run["i"]) not in c.told else ""
        paras.append(f"{_s(c.last)} last win was {_race(run['race'])} in {run['y']}" + (f", {_he(c.name, 'possessive')} {_ord(wins)}." if wins > 1 else ".") + (f" {story}" if story else ""))
        near = min((r["at"] for r in c.runs[c.wins[-1] + 1:]), default=99)
        if since >= 10:
            paras[0] += f" {_He(c.name)} ran {since} more races after that" + (" and got as close as second." if near == 2 else ".")
            art = {"kind": "big", "car": c.badge(y), "number": str(since), "label": f"races after {_he(c.name, 'possessive')} last win"}
    hurt = next((x for x in engine.injury_history if x.get("driver") == c.name and x.get("career_ending")), None)
    age = c.record.get("age")
    if hurt:
        paras.append(f"{_He(c.name)} got hurt in {_race({'race_name': hurt['race']})} in {hurt.get('year')}, and that was the end of {_he(c.name, 'possessive')} career. It wasn't up to {_he(c.name, 'object')}.")
    elif last["at"] == 1:
        paras.append(f"{_His(c.name)} last race was {_race(last['race'])} in {y}, and {_he(c.name)} won it. Not many people get to leave that way.")
    else:
        paras.append(f"{_His(c.name)} last race was {_race(last['race'])} in {y}. {_He(c.name)} finished {_ord(last['at'])}" + (" and went home." if last["at"] > 5 else ", so there was still something left."))
    trucks = _elsewhere(c.name, max((x for x in c.years if (c.rows[x].get("starts") or 0) >= 20), default=engine.league_start_year - 1) + 1)
    if trucks:
        paras[-1] = paras[-1].replace(" and went home.", ".")
        paras.append(trucks)
    if c.stops and c.rows[c.years[-1]].get("team") != c.stops[-1][0] and c.years[-1] not in c.stops[-1][1]:
        paras.append(f"{_He(c.name)} ran the last few for {c.rows[c.years[-1]]['team']}.")
    rank, hall = engine.get_all_time_rank(c.name), _hall(c.name)
    text = f"{_He(c.name)} won {_count(wins, 'race')}" + (f" and {_count(len(c.titles), 'championship')}" if c.titles else "") + f" in {starts:,} starts" + (f", which is {_ord(rank)} all time." if rank and 11 < rank <= 25 else ".")
    if rank and rank <= 25:
        text += f" {'Nobody has won more.' if rank == 1 else f'Only {_n(rank - 1)} drivers have won more.' if rank <= 11 and rank > 2 else 'Only one driver has won more.' if rank == 2 else ''}".rstrip()
    if hall:
        text += f" {_He(c.name)} went into the Hall of Fame in {hall}."
    paras.append(text)
    games = _games(c.name)
    if games and all(g["place"] > 3 for g in games):
        g = max(games, key=lambda g: (-g["place"], g["y"]))
        paras.append(f"{_He(c.name)} raced for {_the(g['country'])} in the {_and([str(x['y']) for x in games])} Olympics" + (f" and finished {_ord(g['place'])}." if len(games) == 1 else f". {_His(c.name)} best finish there was {_ord(g['place'])}."))
    after = _next_driver(c)
    if after:
        paras.append(after)
    team = engine.get_driver_owned_active_team(c.name)
    chief = next((p[0] for p in crew_chiefs.everyone() if p[0].get("name") == c.name and p[0].get("former_driver")), None)
    if team:
        paras.append(f"{_He(c.name)} still owns part of {team['name']}." if len(team.get("owners") or []) > 1 else f"{_He(c.name)} still owns {team['name']}, so {_he(c.name)} hasn't gone far.")
    elif chief:
        paras.append(f"{_He(c.name)} works as a crew chief now.")
    return {"when": (9999, 0), "score": 999, "title": c.pick("end-t", ["One more", f"{c.last} goes home", "The last few laps", f"So long, {c.last}"]), "art": art, "paragraphs": paras,
            "quote": None if hurt else c.quote("end-q", [("I could've come back and tried to win one more", "I'd have finished second a bunch"), ("I bought a boat", "I've already hit something with it"),
                                    ("I still wake up early on Sundays", "Then I remember and go back to bed"), ("My wife made me a list of things to do around the house" if _he(c.name) == "he" else "I made a list of things to do around the house", "I'm thinking about racing again"), ("People ask me what I miss the most", "The parking")])}


def _numbers(c):
    s = c.stats
    out = [("Starts", f"{s.get('starts') or 0:,}"), ("Wins", str(s.get("wins") or 0)), ("Top 10s", str(s.get("top10") or 0))]
    rank = engine.get_all_time_rank(c.name)
    if rank and rank <= 30:
        out[1] = ("Wins", f"{s.get('wins') or 0} ({_ord(rank)} all time)")
    out.append(("Championships", f"{len(c.titles)}" + (f" ({', '.join(map(str, c.titles))})" if 0 < len(c.titles) <= 5 else "")))
    teams = [(t, f"{y}2026" if str(y).endswith("\u2013") else str(y)) for t, y in engine.build_driver_team_history(c.name) or []]
    if teams:
        out.insert(0, ("Teams" if len(teams) > 1 else "Team", ", ".join(f"{t} ({y})" for t, y in teams)))
    tracks = {}
    for k in c.wins:
        tracks[c.runs[k]["race"]["track"]] = tracks.get(c.runs[k]["race"]["track"], 0) + 1
    if tracks and max(tracks.values()) > 1 and not c.before["wins"]:
        best = max(tracks, key=tracks.get)
        out.append(("Best track", f"{best} ({tracks[best]} wins)"))
    others = [f"{_label(k)} ({', '.join(map(str, _won_titles(c.name, k)))})" for k in reversed(_other_series()) if _won_titles(c.name, k)]
    if others:
        out.append(("Other championships" if c.titles else "Other series championships", ", ".join(others)))
    medals = engine.olympic_medal_lines(c.name)
    if medals:
        out.append(("Olympics", ", ".join(re.sub(r"^(.+) Olympic (\w+) Medal$", r"\2 (\1)", m) for m in medals)))
    if _hall(c.name):
        out.append(("Hall of Fame", f"Class of {_hall(c.name)}"))
    return out


def _career_title(c):
    wins, n = c.stats.get("wins") or 0, len(c.titles)
    teams, cars = {r.get("team") for r in c.rows.values()}, {str(r.get("number")) for r in c.rows.values()}
    options = []
    if wins % 100 in (99, 49):
        options = [f"One short of {wins + 1}"]
    elif n >= 3:
        options = [f"{_cap(_n(n))} championships", f"{_cap(_n(n))} times", f"Everybody else was racing for second"]
    elif len(cars) == 1 and len(c.years) >= 10 and not c.before["starts"]:
        options = [f"{_cap(_n(len(c.years)))} years in the {next(iter(cars))}", f"The {next(iter(cars))} car"]
    elif n == 2:
        options = ["Two of them", "Twice"]
    elif n == 1:
        options = ["Once was enough", f"The year {c.last} won it", "One good year, and some others"]
    elif c.before["starts"] or len(teams) == 1:
        options = [f"{wins} wins and no championship", "Almost", "Close enough"]
    else:
        options = ["The long way around", f"{wins} wins, {_n(len(teams))} teams", "Almost"]
    return c.pick("title", options)


# --- Part 2 ---------------------------------------------------------------------

def _icon(row, name):
    return {"driver": name, "number": row.get("number"), "number_colors": row.get("number_colors")}


def _chief_film(c):
    cc = next(x for x in crew_chiefs.data()["retired"] if x.get("name") == c.name and x.get("former_driver"))
    rows, total = crew_chiefs.seasons_of(cc)
    if not rows:
        return None
    a, z = rows[0], rows[-1]
    retired = c.record.get("retired_year") or c.years[-1]
    car = lambda r: _icon(r, r["driver"])
    chapters = []
    prev = next((r for r in engine.standings_history.get(a["year"] - 1) or [] if r.get("team") == a["team"] and str(r.get("number")) == str(a["number"])), None)
    away = a["year"] - retired
    paras = [f"{c.name} stopped driving after {retired}. " + (f"{_He(c.name)} was out of the sport for {_count(away - 1, 'year')}." if away > 1 else f"{_He(c.name)} didn't stay away for long."),
             f"In {a['year']}, {a['team']} hired {_he(c.name, 'object')} to be the crew chief on the #{a['number']}. {a['driver']} was driving it." + (f" The car had finished {_ord(prev.get('position') or 0)} in points the year before." if prev and prev.get("position") else "")]
    first = [r for r in rows if r["year"] == a["year"]]
    n, spot = sum(r["wins"] for r in first), first[-1].get("standings_position")
    paras.append((f"They won {_count(n, 'race')} that first year" if n else "They didn't win a race that first year") + (f" and finished {_ord(spot)} in points." if spot else "."))
    chapters.append((c.pick("cc1", [f"The {a['number']} needs some help", "Back to work", f"{c.last} gets a radio"]), {"kind": "climb", "car": car(a), "from": _ord(prev["position"]), "to": _ord(spot), "note": f"The #{a['number']} in points, before and after", "down": spot > prev["position"]} if prev and prev.get("position") and spot else {"kind": "car", "car": car(a)}, paras,
                     c.quote("cc1q", [("I thought I'd be bored at home", "I was"), ("It's a lot harder to yell at the crew chief now", "I tried it. I just feel silly")])))
    who = {}
    for r in rows:
        x = who.setdefault(r["driver"], {"rows": [], "wins": 0, "starts": 0})
        x["rows"].append(r)
        x["wins"] += r["wins"]
        x["starts"] += r["starts"]
    driver, best = max(who.items(), key=lambda kv: (kv[1]["wins"], kv[1]["starts"]))
    if best["wins"]:
        ys = sorted({r["year"] for r in best["rows"]})
        champs = [r for r in best["rows"] if r.get("standings_position") == 1]
        top = max(best["rows"], key=lambda r: r["wins"])
        text = [f"{c.last} worked with {driver} for {_n(len(ys))} season{'' if len(ys) == 1 else 's'}, and they won {_count(best['wins'], 'race')} together." + (f" {_cap(_n(top['wins']))} of those were in {top['year']}." if len(ys) > 1 and top["wins"] > 1 else "")]
        if champs:
            y = champs[0]["year"]
            text.append((f"They won the championship in {_and([str(r['year']) for r in champs])}. " if len(champs) <= 4 else f"They won {_n(len(champs))} championships. The first was in {y}. ") + _title_line(y))
        else:
            place = min((r["standings_position"], r["year"]) for r in best["rows"] if r.get("standings_position")) if any(r.get("standings_position") for r in best["rows"]) else None
            if place:
                text.append(f"The best they did in points was {_ord(place[0])} in {place[1]}.")
        spots = {r["year"]: r.get("standings_position") for r in best["rows"] if r.get("standings_position")}
        art = {"kind": "years", "first": min(spots), "values": [spots.get(y) for y in range(min(spots), max(spots) + 1)], "label": f"Where the {top['number']} finished in points", "gold": [min(spots.values())], "wins": False} if len(spots) >= 3 else {"kind": "big", "car": car(top), "number": str(best["wins"]), "label": "wins together"}
        chapters.append((f"{'A title' if len(champs) == 1 else _cap(_count(len(champs), 'title'))} with {engine._ln(driver)}" if champs else c.pick("cc2", [f"{c.last} and {engine._ln(driver)}", "Better at this" if best["wins"] > (c.stats.get("wins") or 0) else "Somebody to listen", f"A good fit in the {top['number']}"]), art, text,
                         c.quote("cc2q", [("He'd tell me how he used to drive into turn one" if _he(c.name) == "he" else "She'd tell me how she used to drive into turn one", f"I'd tell {_he(c.name, 'object')} that's why {_he(c.name)}'s up there now"), (f"{_He(c.name)} knows what I'm going to complain about before I do", "It takes the fun out of it")], by=driver, h=_he(c.name, "object"), hs=_He(c.name))))
    rest = [d for d in who if d != driver] if best["wins"] else list(who)[1:]
    if rest:
        d = max(rest, key=lambda d: (who[d]["wins"], who[d]["starts"]))
        x = who[d]
        if x["starts"] >= 15:
            y = x["rows"][0]["year"]
            chapters.append((f"{c.last} and {engine._ln(d)}", {"kind": "big", "car": car(x["rows"][-1]), "number": str(x["wins"]), "label": f"win{'' if x['wins'] == 1 else 's'} together"},
                             [f"{c.last} also worked with {d}, starting in {y}. They were together for {_count(x['starts'], 'race')} and " + (f"won {_n(x['wins'])}." if x["wins"] else "didn't win one."),
                              f"{engine._ln(d)} had {_count(sum(r['top10'] for r in x['rows']), 'top ten')} in those races." + (f" {_cap(_n(len(who)))} different drivers had {c.last} for a crew chief at some point." if len(who) > 2 else "")], None))
    wins, races = total["wins"], total["starts"]
    mine = c.stats.get("wins") or 0
    hall = _hall(c.name)
    hall = hall if hall and hall >= z["year"] else None
    text = [f"{c.last} was a crew chief for {races:,} races and won {_count(wins, 'race')}" + (f" and {_count(total['championships'], 'championship')}." if total["championships"] else ".")]
    text.append(f"{_He(c.name)} won {_n(mine)} as a driver, so " + ("it turns out they had him in the wrong seat." if wins > mine and _he(c.name) == "he" else "it went better the second time." if wins > mine else f"that's {_n(wins + mine)} between the two."))
    text.append(f"{_He(c.name)} worked {_he(c.name, 'possessive')} last race in {z['year']}, with {z['driver']}." + (f" {_He(c.name)} was {cc['age']}." if cc.get("age") else "") + (f" {_He(c.name)}'s in the Hall of Fame's class of {hall}." if hall else ""))
    chapters.append((c.pick("cc3", ["Two careers", "Both sides of the wall", "Off the radio"]), _two_art(c, car(z), "As a crew chief", [(wins, "win"), (total["championships"], "championship"), (total["top10"], "top 10")]), text,
                     c.quote("cc3q", [("I retired twice", "I'm getting pretty good at it"), ("I gave them my radio back", "I still talk to myself")])))
    faces = list({str(r["number"]) + r["team"]: car(r) for r in rows}.values())
    return {"title": c.pick("cct", ["The other side of the radio", f"Crew chief {c.last}", f"Back in the {a['number']}" if any(str(r.get("number")) == str(a["number"]) for r in c.rows.values()) else "Still at the track"]), "subtitle": f"Crew chief from {a['year']} to {z['year']} \u00b7 {_count_n(wins, 'win')}", "faces": [c.main_badge()] + faces[:4], "chapters": chapters,
            "numbers": [("Races", f"{races:,}"), ("Wins", str(wins)), ("Top 10s", str(total["top10"])), ("Championships", str(total["championships"])), ("Drivers", str(len(who)))] + ([("Hall of Fame", f"Class of {hall}")] if hall else [])}


def _count_n(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _two_art(c, car, label, rows):
    side = lambda items: [{"n": f"{n:,}", "text": w if n == 1 else w + "s"} for n, w in items]
    return {"kind": "two", "sides": [{"car": c.main_badge(), "label": "As a driver", "rows": side([(c.stats.get("wins") or 0, "win"), (len(c.titles), "championship"), (c.stats.get("top10") or 0, "top 10")])}, {"car": car, "label": label, "rows": side(rows)}]}


def _owner_film(c):
    own = engine.driver_team_ownership_history[c.name]
    td = engine.get_team_by_name(own["team"])
    team, names, begin, end = td["name"], engine.get_team_name_aliases(own["team"]) | {td["name"], own["team"]}, own["year"], td["closed_year"]
    seasons, wins, everyone = {}, [], {}
    for y in range(begin, end + 1):
        for race in trading_cards._races(y):
            for at, r in enumerate((race or {}).get("results") or [], start=1):
                if r.get("team") in names:
                    x = seasons.setdefault(y, {"starts": 0, "wins": 0, "top10": 0, "cars": {}})
                    x["starts"] += 1
                    x["wins"] += at == 1
                    x["top10"] += at <= 10
                    key = (r["driver"], str(r.get("number")))
                    x["cars"].setdefault(key, [0, r])[0] += 1
                    everyone.setdefault(r["driver"], [0, 0, r])
                    everyone[r["driver"]][0] += 1
                    everyone[r["driver"]][1] += at == 1
                    if at == 1:
                        wins.append((y, race, r))
    if len(seasons) < SECOND_CAREER:
        return None
    first = min(seasons)
    cars = sorted(seasons[first]["cars"].items(), key=lambda kv: -kv[1][0])[:4]
    drivers = list(dict.fromkeys(k[0] for k, _v in cars))
    stake = own.get("how") == "stake"
    icon = lambda r: _icon(r, r["driver"])
    chapters = [("His name on the door" if _he(c.name) == "he" else "Her name on the door", {"kind": "wins", "rows": [{**icon(v[1]), "track": engine._ln(k[0])} for k, v in cars]},
                 [f"{c.name} bought part of {team} in {begin}." if stake else f"{c.name} started {_he(c.name, 'possessive')} own team in {begin}, and it was called {team}.",
                  (f"{_He(c.name)} drove the car, too" if drivers == [c.name] else f"{_and(drivers)} drove for the team") + (" that year." if first == begin else f" in {first}."),
                  f"The team " + (f"won {_count(seasons[first]['wins'], 'race')}" if seasons[first]["wins"] else "didn't win a race") + f" and had {_count(seasons[first]['top10'], 'top ten')} that season."],
                 c.quote("ow1", [("I thought I knew what tires cost", "I didn't"), ("I've got my own parking spot now", "It cost me a couple million dollars")]))]
    if wins:
        y, race, r = wins[0]
        mine = r["driver"] == c.name
        chapters.append((c.pick("ow2", ["The first win", f"{engine._ln(r['driver'])} gets one for the team", "A check going the other way"]), {"kind": "climb", "car": icon(r), "from": _ord(r.get("start") or 1), "to": "1st", "note": f"{race.get('race_name')}, {y}"},
                         [(f"{team}'s first win{' with ' + c.last if stake else ''} was {_race(race)} in {y}." + f" {r['driver']} was driving."),
                          f"The #{r.get('number')} started {_ord(r.get('start') or 1)}" + (f" and led {_count(r.get('laps_led') or 0, 'lap')}." if r.get("laps_led") else ".") + f" {race['results'][1]['driver']} finished second.",
                          f"The team won {_count(len(wins), 'race')} in all." + (f" {max(everyone, key=lambda n: everyone[n][1])} had the most, with {_n(max(v[1] for v in everyone.values()))}." if len(wins) > 2 else "")],
                         None if mine else c.quote("ow2q", [("He signs my checks and then he watches me drive" if _he(c.name) == "he" else "She signs my checks and then she watches me drive", "I try to do one before the other"), ("The owner hugged me", "I'd never seen that before")], by=r["driver"], h=_he(c.name, "object"), hs=_He(c.name))))
        top = max(seasons, key=lambda y: (seasons[y]["wins"], seasons[y]["top10"]))
        if seasons[top]["wins"] > 1 and top != y:
            chapters.append((f"The {top} season", {"kind": "wins", "rows": [{**icon(x), "track": rc["track"]} for yy, rc, x in wins if yy == top][:12]},
                             [f"{top} was the team's best year. It won {_count(seasons[top]['wins'], 'race')} and had {_count(seasons[top]['top10'], 'top ten')}.",
                              " ".join(f"{r2['driver']} finished {_ord(r2.get('position') or 0)} in points." for r2 in [x for x in engine.standings_history.get(top) or [] if x.get("team") in names and x.get("position")][:3])], None))
    why = str(td.get("closed_reason") or "").strip().rstrip(".")
    text = [f"{team} closed in {end}." + (" It had lost its charter, and it's hard to make any money without one." if "charter" in why and "sold" not in why else f" The team {why}." if re.match(r"(wound|closed|sold|shut|merged|ran)", why) else "")]
    text.append(f"It ran for {_count(end - begin, 'season')} with {c.last} as {'one of the owners' if stake else 'the owner'}. " + (f"Its cars won {_count(len(wins), 'race')}." if wins else "It never won a race, but it was there."))
    text.append(f"{_n(len(everyone)).capitalize()} different drivers raced for {_he(c.name, 'object')}." if len(everyone) > 2 else "")
    z = seasons[max(seasons)]
    chapters.append((c.pick("ow3", ["Lights out at the shop", "Closing time", "The other job"]), _two_art(c, icon(max(z["cars"].values(), key=lambda v: v[0])[1]), "As an owner", [(len(wins), "win"), (len(seasons), "season"), (sum(x["top10"] for x in seasons.values()), "top 10")]), [t for t in text if t],
                     c.quote("ow3q", [("I kept one of the cars", "It doesn't fit in my garage"), ("I'd do it again", "With somebody else's money")])))
    faces = list({str(v[1].get("number")): icon(v[1]) for x in seasons.values() for v in x["cars"].values() if v[0] >= 10}.values())
    return {"title": c.pick("owt", ["The boss", f"{c.last}, owner", "The checkbook"]), "subtitle": f"Owner from {begin} to {end} \u00b7 {_count_n(len(wins), 'win')}", "faces": [c.main_badge()] + faces[:4], "chapters": chapters,
            "numbers": [("Team", team), ("Seasons", str(len(seasons))), ("Wins", str(len(wins))), ("Top 10s", str(sum(x["top10"] for x in seasons.values()))), ("Drivers", str(len(everyone)))]}


# --- The page -------------------------------------------------------------------

def _paint(car):
    """A car in real_documentaries.py: (driver, number, year)."""
    if isinstance(car, dict):
        return car
    name, number, year = car
    old = [t for t in engine.BASE_THROWBACKS if t.get("driver") == name and str(t["number"]) == str(number)]
    icon = engine.REAL_LIFE_CHAMPION_ICONS.get((year, name))
    if icon and str(icon[0]) == str(number):
        colors = {"bg": icon[1], "border": icon[2], "text": icon[3]}
    elif old and year < 2026:
        colors = dict(min(old, key=lambda t: abs((t.get("year") or 0) - year))["colors"])
    else:   # (what he's racing in now, or the first year here)
        rows = engine.driver_yearly_stats.get(name) or {}
        colors = next((rows[y].get("number_colors") for y in sorted(k for k in rows if isinstance(k, int)) if str(rows[y].get("number")) == str(number) and rows[y].get("number_colors")), None)
        colors = colors or (dict(old[-1]["colors"]) if old else None) or engine.get_historical_number_colors(number)
    return {"driver": name, "number": str(number), "number_colors": colors}


def _painted(art):
    art = dict(art)
    if "car" in art:
        art["car"] = _paint(art["car"])
    if art["kind"] == "feud":
        art["cars"] = [_paint(x) for x in art["cars"]]
    if art["kind"] == "wins":
        art["rows"] = [{**_paint(r[0]), "track": r[1]} if isinstance(r, tuple) else r for r in art["rows"]]
    if art["kind"] == "two":
        art["sides"] = [{**s, "car": _paint(s["car"])} for s in art["sides"]]
    return art


def _johnson(chapters):
    """Jimmie Johnson has one more race here."""
    for y in _seasons("Jimmie Johnson"):
        for race in trading_cards._races(y):
            at = next((i for i, r in enumerate((race or {}).get("results") or [], start=1) if r.get("driver") == "Jimmie Johnson"), None)
            if at:
                chapters[-1]["paragraphs"].append(f"He came back for {_race(race)} in {y} and finished {_ord(at)}. He said that was it." if at > 1 else f"He came back for {_race(race)} in {y} and won it. He said that was it.")
                return


def film(film_id):
    """One of them, ready for the page."""
    have = films()
    this = next((f for f in have if f["id"] == film_id), None)
    if this is None:
        return None
    name, kind = this["name"], this["kind"]
    if kind == "real":
        real = real_documentaries.FILMS[name]
        out = {**real, "chapters": [{**ch, "paragraphs": list(ch["paragraphs"]), "quote": None} for ch in real["chapters"]]}
        if name == "Jimmie Johnson":
            _johnson(out["chapters"])
            if this["year"] != real["year"]:
                out["subtitle"] = out["subtitle"].replace(str(real["year"]), str(this["year"]))
    else:
        c = Career(name)
        if kind == "career":
            out = _career_film(c)
        else:
            out = (_chief_film if kind == "chief" else _owner_film)(c)
            out["chapters"] = [{"title": t, "art": a, "paragraphs": p, "quote": q} for t, a, p, q in out["chapters"]] if out else []
    if not out or len(out["chapters"]) < 2:
        return {"id": film_id, "films": have, "missing": True, "name": name}
    big = lambda t: re.sub(r"(^|[.!?] )(van|de|von) ", lambda m: m.group(1) + _cap(m.group(2)) + " ", t)
    chapters = [{"title": big(ch["title"]), "art": _painted(ch["art"]), "paragraphs": [big(p) for p in ch["paragraphs"]], "quote": ch.get("quote")} for ch in out["chapters"]]
    text = " ".join(p for ch in chapters for p in ch["paragraphs"])
    known = {r["driver"] for t in engine.standings_history.values() for r in t or [] if r.get("driver")} | set(engine.career_stats) | {name}
    teams = {t["name"] for t in engine.teams} | {r.get("team") for t in engine.standings_history.values() for r in t or [] if r.get("team")}
    return {"id": film_id, "films": have, "name": name, "part": this["part"], "title": big(out["title"]), "subtitle": out["subtitle"], "faces": [_paint(x) for x in out["faces"]], "chapters": chapters,
            "credits": [{"label": a, "note": b} for a, b in out["numbers"]], "names": sorted(n for n in known if n in text), "teams": sorted(t for t in teams if t in text)}


ABOUT_A_SEASON = (_championship, _almost, _lost_title, _best_year, _big_race, _got_away, _feud, _drought, _hurt, _cutline)


def _career_film(c):
    def made(fn):
        # (one that can't be told is left out; the rest of the film goes on)
        try:
            return fn(c)
        except Exception:
            return None

    before = [{**ch, "quote": None} for ch in _real(real_documentaries.BEFORE).get(c.name, [])]
    if not c.runs:
        trucks = before and _elsewhere(c.name, engine.league_start_year)
        if trucks:
            before[-1] = {**before[-1], "paragraphs": before[-1]["paragraphs"] + [trucks]}
        # Never ran a Cup race here. What he did before is all there is.
        s = c.stats
        return {"title": _career_title(c), "subtitle": f"{s.get('wins') or 0} wins" + (f", {_count_n(len(c.titles), 'championship')}" if c.titles else ""), "faces": [before[0]["art"].get("car") or before[-1]["art"].get("car") or before[0]["art"]["rows"][0][0]] if before else [], "chapters": before, "numbers": _numbers(c)}
    # Every idea's told once to see how good it is, and the ones that make it
    # are told again in order (so nothing's repeated, or left out because of
    # a chapter that isn't here).
    ideas = [(x, f) for f in (_championship, _championships, _almost, _lost_title, _best_year, _big_race, _got_away, _track, _other_guy, _feud, _drought, _moved, _hurt, _popular, _side_jobs, _oddities, _cutline, _kind_of_track) for x in [made(f)] if x]
    c.begin()
    front = [x for x in (made(_ladder), made(_start) or made(_already)) if x]
    worth = (c.stats.get("wins") or 0) + 15 * len(c.titles)
    room = min(5 if worth >= 60 else 4 if worth >= 25 else 3, MOST - 1 - len(before) - len(front))
    ideas.sort(key=lambda x: -x[0]["score"])
    keep, about = [], set()
    olympics = made(_olympics)
    if olympics:   # (always)
        keep.append((olympics["when"], _olympics))
        room = max(room, 2)
        c.begin()
        front = [x for x in (made(_ladder), made(_start) or made(_already)) if x]
    for x, f in ideas:
        if x.get("who") in about and x.get("who"):   # (one chapter on the same other driver)
            continue
        about |= {x["who"]} if x.get("who") else set()
        keep.append((x["when"], f))
        if len(keep) == room:
            break
    middle, told = [], set()
    for when, f in sorted(keep, key=lambda k: k[0]):
        x = made(f)
        if x:
            middle.append({**x, "season": f in ABOUT_A_SEASON})
            if f is _moved:
                told.add(x["when"][0])
    end = made(_end)
    if end:
        end = {**end, "when": (c.years[-1], 100), "season": True}
    chapters = [{**x, "season": x["score"] != 998} for x in front] + middle + ([end] if end else [])
    _add_moves(c, chapters, told)
    chapters = before + chapters
    first = c.years[0] if c.before["starts"] <= 0 else None
    wins = c.stats.get("wins") or 0
    subtitle = (f"{first} to {c.years[-1]}" if first else f"Retired after {c.years[-1]}") + f" \u00b7 {_count_n(wins, 'win')}" + (f", {_count_n(len(c.titles), 'championship')}" if c.titles else "")
    faces = {}
    for y in c.years:
        r = c.rows[y]
        faces.setdefault((str(r.get("number")), r.get("team")), [0, y])[0] += r.get("starts") or 0
    top = sorted(sorted(faces.values(), key=lambda v: -v[0])[:4], key=lambda v: v[1])
    old = []   # (the ones from before the league first)
    for ch in before:
        for car in [ch["art"].get("car")] + [r[0] for r in ch["art"].get("rows") or []]:
            car = _paint(car) if car else None
            if car and all(str(car["number"]) != str(x["number"]) for x in old):
                old.append(car)
    top = [v for v in top if not old or v[0] >= 20 and all(str(c.rows[v[1]].get("number")) != str(x["number"]) for x in old)]
    return {"title": _career_title(c), "subtitle": subtitle, "faces": (old + [c.badge(y) for _n1, y in top])[:5], "chapters": chapters, "numbers": _numbers(c)}
