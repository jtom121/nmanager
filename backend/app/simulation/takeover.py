"""Taking over a team that already exists (since NMBeta 0.0.23.7).

The first team is free, and so is changing your mind before a new league's
first race. After that you sell the team you have and have to be able to
afford the new one.

The team you take over keeps its name, history, make, charters, full-time
cars, drivers and crew chiefs (with what's left on their deals), garage and
up to four of its prospects. Part-time cars are parked. The team you sell
goes on as an AI team with the same people.

engine.team gets: "taken_over_year", "since", "past_teams" [{"team", "from",
"to", "sold"}], "sale_news" (until NASCAR News has covered it) and, before a
new league's first race, "before" (how the team was, to hand it back).
"""
import copy

from . import crew_chiefs, engine

CHARTER_VALUE = engine.USER_CHARTER_PURCHASE_COST
OPEN_CAR_VALUE = 1000000
START_CASH = 500000


def before_first_race():
    return engine.current_year == engine.league_start_year and engine.current_race == 0


def is_free():
    return not engine.player_team_exists() or before_first_race()


def blocked():
    if engine.is_offseason_running or engine.current_race >= len(engine.schedule):
        return "The season is over. You can change teams once Silly Season is done and the new season is set."
    return None


# --- What a team is worth ----------------------------------------------------

def _garage(rating):
    """The facilities a team this good has built."""
    return 3 if rating >= 92 else 2 if rating >= 86 else 1 if rating >= 79 else 0


def _cars(t):
    """The cars that come with a team: the full-time ones, or for a team
    without any, the car it brings to the track now and then."""
    cars = [s for s in t.get("seats") or [] if engine.is_full_time_seat(s) and not engine.is_inactive_seat(s)]
    if not cars:
        cars = [s for s in t.get("seats") or [] if engine.is_open_seat(s) and s.get("driver")][:1]
    return cars


def value(t):
    rating = t.get("car_rating") or 70
    mine = engine.player_team_exists() and t is engine.player_team_data()
    cars = engine.player_active_seats() if mine else _cars(t)
    levels = list((engine.car_dev() or {}).get("facilities", {}).values()) if mine else [_garage(rating)] * len(engine.CAR_FACILITIES)
    worth = sum(CHARTER_VALUE if engine.is_chartered_seat(s) else OPEN_CAR_VALUE for s in cars)
    worth += 300000 * max(0, rating - 65) ** 1.4
    worth += sum(sum(engine.FACILITY_COSTS[:lvl]) for lvl in levels) * 0.5
    return int(round(worth / 100000) * 100000)


def _final_season(name):
    return any(m.get("driver") == name and m.get("retire_after_year") == engine.current_year for m in engine.pending_announced_retirement_moves)


def _promised(name):
    """He's already set to drive for somebody else next season."""
    return any(m.get("successor") == name for m in engine.pending_announced_retirement_moves) \
        or any(d.get("successor") == name and d.get("year") == engine.current_year and d.get("status") == "announced" for d in engine.announced_deals or [])


def _years(name):
    if _final_season(name) or _promised(name):
        return 1
    return max(1, min(6, (engine.get_driver_data(name) or {}).get("contract_years") or 1))


def _salary(name):
    return engine._round_money(engine.driver_market_value(name) * 0.95)


def _pit(rating):
    return max(engine.NEW_PIT_CREW_RATING, min(85, rating - 10))


def _payroll(t):
    total = 0
    for s in _cars(t):
        cc = crew_chiefs.on_car(t["name"], s.get("number"))
        total += (_salary(s["driver"]) if s.get("driver") else 0) + ((cc or {}).get("salary") or 0) + engine.pit_crew_upkeep(_pit(t.get("car_rating") or 70))
    return total


def _start_cash(t):
    return engine._round_money(START_CASH + _payroll(t) * 0.1)


def sale():
    """What selling your team brings in: {"value", "cash", "loan", "total"}."""
    if not engine.player_team_exists():
        return None
    worth, cash, loan = value(engine.player_team_data()), int(engine.team.get("budget") or 0), engine.team_loan()
    return {"team": engine.team["team_name"], "value": worth, "cash": cash, "loan": loan, "total": worth + cash - loan}


def page():
    free, mine, deal = is_free(), engine.player_team_data(), sale()
    rows = []
    for t in engine.teams:
        if t.get("closed") or t is mine or engine.is_user_team_data(t) or not _cars(t):
            continue
        price = 0 if free else value(t)
        rows.append({
            "name": t["name"], "manufacturer": t.get("manufacturer"), "rating": t.get("car_rating"), "founded": t.get("founded_year"),
            "price": price, "payroll": _payroll(t), "cash": _start_cash(t) if free else deal["total"] - price,
            "part_time": bool(not any(engine.is_full_time_seat(s) for s in _cars(t))),
            "prospects": [p["name"] for p in _prospects(t)],
            "cars": [{
                "number": s.get("number"), "number_colors": s.get("number_colors"), "driver": s.get("driver") or None,
                "skill": (engine.get_driver_data(s.get("driver") or "") or {}).get("skill"),
                "through": engine.current_year + _years(s["driver"]) - 1 if s.get("driver") else None,
                "final_season": _final_season(s.get("driver")), "chartered": engine.is_chartered_seat(s),
                "crew_chief": (lambda cc: cc and {"id": cc.get("id"), "name": cc["name"], "overall": engine.crew_chief_overall(cc), "former_driver": crew_chiefs.has_driver_page(cc)})(crew_chiefs.on_car(t["name"], s.get("number"))),
            } for s in _cars(t)],
        })
    rows.sort(key=lambda r: (-(r["rating"] or 0), r["name"]))
    return {"free": free, "blocked": blocked(), "sale": None if free else deal, "teams": rows, "year": engine.current_year}


# --- Selling yours -----------------------------------------------------------

def _hand_over():
    """The player's team goes on without him, with the same people in the
    same cars. Returns the crew chiefs who were looking for work."""
    old, t = engine.team, engine.player_team_data()
    market = [c for c in old.get("cc_market") or []]
    chiefs, contracts = old.get("crew_chiefs") or {}, old.get("contracts") or {}
    for name in old.get("poach_deals") or {}:
        engine.forget_player_contract(name)
    for s in t.get("seats") or []:
        s.pop("player_team", None)
        name = s.get("driver")
        d = engine.get_driver_data(name) if name else None
        c = contracts.get(name) or {}
        if d:
            d.pop("is_player", None)
            d["contract_years"] = max(1, c.get("years", 1))
        if c.get("owner_stake"):
            s["driver_owner"] = name
        cc = chiefs.pop(str(s.get("number")), None)
        if cc and not cc.get("interim"):
            if engine.is_inactive_seat(s):
                market.append(crew_chiefs._let_go(cc))
            else:
                crew_chiefs.data()["cars"][crew_chiefs.key_of(t["name"], s.get("number"))] = cc
    t.pop("player_team", None)
    t.pop("is_player", None)
    return market


def _give_back(before, market):
    """Before the first race: the team goes back to exactly who had it."""
    t = engine.get_team_by_name(before["name"])
    if not t:
        return
    t.update({k: copy.deepcopy(before[k]) for k in ("owners", "driver_owner", "founder", "car_rating") if before.get(k) is not None})
    seats = {str(s.get("number")): s for s in t["seats"]}
    for number, was in before["seats"].items():
        s = seats.get(number)
        if s is None:
            continue
        if s.get("driver") == was["driver"] or (not s.get("driver") and not engine.find_team_and_seat(was["driver"])[0]):
            driver = was["driver"]
            engine._ensure_driver_is_cup_driver(driver)
            engine.set_seat_status(s, was["status"])
            s["driver"] = driver
            s["open_full_time"] = was["full_time"]
            if was.get("owner"):
                s["driver_owner"] = was["owner"]
            if driver in engine.free_agents:
                engine.free_agents.remove(driver)
            d = engine.get_driver_data(driver)
            if d and was.get("years"):
                d["contract_years"] = was["years"]
            cc = next((c for c in market if c.get("id") == was.get("chief")), None)
            if cc:
                market.remove(cc)
                crew_chiefs._start_stint(cc, t["name"], s.get("number"), driver, 2)
                crew_chiefs.data()["cars"][crew_chiefs.key_of(t["name"], s.get("number"))] = cc
    for p in engine.prospects:
        if p.get("name") in before["prospects"]:
            p["team"] = t["name"]
    for m in engine.pending_announced_retirement_moves:
        if m.get("driver") in before["successors"]:
            m["successor"] = before["successors"][m["driver"]]


def _leave_new_team():
    """A team made before the first race, and dropped before it too."""
    t = engine.player_team_data()
    for name in list(engine.player_team_driver_names()):
        engine.release_player_driver(name, reason="team_sold")
    for name in list(engine.team.get("dev_contracts") or {}):
        engine.release_dev_prospect(name)
    market = _hand_over()
    for s in t["seats"]:
        cc = crew_chiefs.data()["cars"].pop(crew_chiefs.key_of(t["name"], s.get("number")), None)
        if cc:
            market.append(crew_chiefs._let_go(cc))
    engine.teams.remove(t)
    return market


# --- Taking over -------------------------------------------------------------

def _prospects(t):
    """The drivers in its pipeline who come along, best first."""
    promised = {m.get("successor") for m in engine.pending_announced_retirement_moves} \
        | {d.get("successor") for d in engine.announced_deals or [] if d.get("year") == engine.current_year}
    mine = [p for p in engine.prospects if p.get("team") == t["name"] and p["name"] not in promised and engine.is_true_prospect(p)]
    return sorted(mine, key=lambda p: (-(p.get("skill") or 0), p["name"]))[:engine.DEV_PROGRAM_MAX]


def take_over(name):
    t = engine.get_team_by_name(name)
    if blocked():
        return blocked()
    if not t or t.get("closed") or not _cars(t):
        return "That team isn't there to take over."
    if engine.is_user_team_data(t):
        return "That's your team already."
    free, first, deal, old = is_free(), before_first_race(), sale(), engine.team
    cash = _start_cash(t) if free else deal["total"] - value(t)
    if cash < 0:
        return f"You can't afford it. You'd be ${-cash:,} short."
    past, market = [], None
    if engine.player_team_exists():
        since = old.get("since") or (engine.player_team_data() or {}).get("founded_year") or engine.current_year
        past = list(old.get("past_teams") or [])
        if not free:
            market = _hand_over()
            past.append({"team": old["team_name"], "from": since, "to": engine.current_year, "sold": deal["value"]})
        elif old.get("before"):
            market = _hand_over()
            _give_back(old["before"], market)
        else:
            market = _leave_new_team()

    # How it was, in case he changes his mind before the first race.
    cars, chiefs = _cars(t), crew_chiefs.data()["cars"]
    pipeline = [p["name"] for p in engine.prospects if p.get("team") == t["name"]]
    before = {
        "name": t["name"], **{k: copy.deepcopy(t.get(k)) for k in ("owners", "driver_owner", "founder", "car_rating")}, "prospects": pipeline,
        "successors": {m["driver"]: m.get("successor") for m in engine.pending_announced_retirement_moves if m.get("team") == t["name"]},
        "seats": {str(s.get("number")): {"driver": s["driver"], "status": engine.get_seat_status(s), "full_time": bool(s.get("open_full_time")),
                                         "owner": s.get("driver_owner"), "years": (engine.get_driver_data(s["driver"]) or {}).get("contract_years"),
                                         "chief": (chiefs.get(crew_chiefs.key_of(t["name"], s.get("number"))) or {}).get("id")}
                  for s in t["seats"] if s.get("driver")},
    } if first else None
    keep = [p["name"] for p in _prospects(t)]
    rating = t.get("car_rating") or 70

    # Its people: who's in which car, for how much and how long.
    contracts, staff, loose = {}, {}, []
    for s in t["seats"]:
        driver, cc = s.get("driver"), chiefs.pop(crew_chiefs.key_of(t["name"], s.get("number")), None)
        if s not in cars:
            if cc:
                loose.append(crew_chiefs._let_go(cc))
            if not engine.is_inactive_seat(s):
                engine.set_seat_status(s, "inactive")
                if driver and engine.get_driver_data(driver) and not engine.get_driver_lower_series(driver):
                    engine.move_driver_to_free_agent_or_prospect(driver, t["name"], reason="released")
            continue
        if engine.is_open_seat(s):
            s["open_full_time"] = True
        s["player_team"] = True
        s.pop("driver_owner", None)
        if cc:
            staff[str(s.get("number"))] = {**cc, "years": max(1, cc.get("years") or 1)}
        if driver:
            contracts[driver] = {"salary": _salary(driver), "years": _years(driver), "signed_year": engine.current_year, "since_year": engine.current_year}
            engine._ensure_driver_is_cup_driver(driver)
            d = engine.get_driver_data(driver) or {}
            for k in ("early_resign_roll", "announced_departure_year"):
                d.pop(k, None)
    # Everyone with a piece of the team sold it.
    t["player_team"], t["owners"], t["driver_owner"] = True, [], None
    if engine.get_driver_data(t.get("founder") or ""):
        t.pop("founder")

    primary = max(cars, key=lambda s: (engine.is_chartered_seat(s), (engine.get_driver_data(s.get("driver") or "") or {}).get("skill") or 0))
    engine.team = {
        "team_name": t["name"], "number": str(primary.get("number")), "driver": primary.get("driver") or None, "budget": cash,
        "car_rating": rating, "people_version": engine.PEOPLE_VERSION, "contracts": contracts, "crew_chiefs": staff,
        "morale": {n: 62 for n in contracts}, "pit_crews": {str(s.get("number")): {"rating": _pit(rating)} for s in cars},
        "taken_over_year": engine.current_year, "since": engine.current_year, "past_teams": past,
        "sale_news": {"team": t["name"], "sold": old["team_name"] if old and not free else None},
    }
    if before:
        engine.team["before"] = before
    if market is not None:
        engine.team["cc_market"], engine.team["cc_market_year"] = market, engine.current_year
    engine.ensure_crew_chief_market().extend(loose)
    for k in engine.car_dev()["facilities"]:
        engine.team["car_dev"]["facilities"][k] = _garage(rating)
    _keep_promises(t)
    for p in list(engine.prospects):
        if p["name"] in keep:
            years = max(1, min(3, p.get("contract_years") or 2))
            engine.sign_dev_prospect(p["name"], engine._round_money(max(40000, engine.driver_market_value(p["name"]) * 0.2)), years)
        elif p["name"] in pipeline:
            p["team"] = "None"
    engine.sync_player_people()
    engine.refresh_player_mfr_tier(engine.current_year - 1, announce=False)
    if deal and not free:
        engine.add_team_news(f"You sold {old['team_name']} for ${deal['value']:,} and bought {t['name']} for ${value(t):,}.")
    engine.add_team_news(f"{t['name']} is yours. Everyone's still under contract, but the sponsors left with the old owners. Find new ones for your cars.")
    crew_chiefs.ensure()
    return None


def _keep_promises(t):
    """What the team already announced for next season still stands: the
    drivers it signed are on their way."""
    def coming(name, number, years):
        rec = engine.get_driver_or_prospect_record(name)[0] if name else None
        if not rec:
            return
        now, _seat = engine.find_team_and_seat(name)
        engine.team.setdefault("poach_deals", {})[name] = {
            "car": str(number), "salary": _salary(name), "years": max(1, min(5, years or 3)), "fee": 0,
            "from_team": (now or {}).get("name") or "the lower series", "year": engine.current_year, "stake": 0}

    for m in engine.pending_announced_retirement_moves:
        if m.get("team") == t["name"] and m.get("retire_after_year") == engine.current_year:
            seat = engine.player_seat_for_driver(m.get("driver")) or {}
            coming(m.get("successor"), seat.get("number", m.get("number")), 3)
            m["successor"] = None   # (the player's signing now)
    for d in engine.announced_deals or []:
        if d.get("team") == t["name"] and d.get("year") == engine.current_year and d.get("status") == "announced" and d.get("kind") == "replacement":
            coming(d.get("successor"), d.get("number"), d.get("years"))
            if d.get("driver") in engine.team["contracts"]:
                engine.team["contracts"][d["driver"]]["years"] = 1
            d["status"] = "done"


# --- On the track --------------------------------------------------------------

def inherited():
    """How much of the team is still what he was handed, 1 to 0: all of it
    the first season, half the next. An AI team's car rating already counts
    its people (see crew_chiefs), so what they'd add on top fades in."""
    return {0: 1.0, 1: 0.5}.get(engine.current_year - ((engine.team or {}).get("taken_over_year") or -9), 0.0)


# --- In the news -----------------------------------------------------------------

def story():
    """The sale, once, in the next edition: (headline, paragraphs) or None."""
    news = (engine.team or {}).pop("sale_news", None)
    if not news or news["team"] != engine.team.get("team_name"):
        return None
    names = engine.player_team_driver_names()
    cars = len(engine.player_active_seats())
    star = max(names, key=lambda n: (engine.get_driver_data(n) or {}).get("skill") or 0) if names else None
    lines = [f"{news['team']} has been sold. The new owner takes over {'one car' if cars == 1 else f'{cars} cars'}, the shop and everyone in it."]
    if star:
        lines.append(f"\u201cI found out when they changed the name on the parking spot,\u201d {engine._ln(star)} told NASCAR News. \u201cI still have a car, so I'm not complaining.\u201d")
    if news.get("sold"):
        lines.append(f"The new owner sold {news['sold']} to pay for it. That team will keep racing with the same drivers.")
    return f"{news['team']} is under new ownership.", lines
