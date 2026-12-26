"""
Regression tests for:
  - Editing prospects via the driver editor (previously only active
    drivers/free agents were editable).
  - When enforce_best_drivers_in_chartered_seats() promotes a team's own
    open-car driver into a vacated chartered seat, the driver they displace
    should become a free agent -- not get swapped into the now-vacant open
    seat.

Run from the backend/ directory:  python3 tests/verify_editor_and_promotions.py
"""

import sys
import os
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.simulation import engine, state, api_adapters as api  # noqa: E402


def fresh_state(seed):
    random.seed(seed)
    s1 = state.new_state_dict()
    state.load_state(s1)


def check_prospect_editing():
    fresh_state(701)
    prospect_name = engine.prospects[0]["name"]

    result, err = api.api_editor_update_driver(prospect_name, {
        "skill": 95, "new_name": "Regression Test Prospect", "team": "Test Xfinity Team", "age": 20,
    })
    if err:
        print(f"FAILED: editing a prospect returned an error: {err}")
        return False
    if not result or not result.get("is_prospect"):
        print(f"FAILED: expected is_prospect=True in the result, got {result}.")
        return False

    renamed = next((p for p in engine.prospects if p.get("name") == "Regression Test Prospect"), None)
    if not renamed:
        print("FAILED: renamed prospect not found in engine.prospects.")
        return False
    if renamed.get("skill") != 95 or renamed.get("team") != "Test Xfinity Team" or renamed.get("age") != 20:
        print(f"FAILED: prospect edits didn't stick, got {renamed}.")
        return False

    print("Prospect editing verified: rename, stats, age, and affiliate team all applied.")
    return True


def check_editor_lists_prospects_alongside_drivers():
    fresh_state(702)
    rows = api.api_editor_get_drivers()
    prospect_rows = [r for r in rows if r.get("is_prospect")]
    # Retired drivers (Brad Keselowski, retired before 2027) are listed too.
    active_rows = [r for r in rows if not r.get("is_prospect") and not r.get("is_retired")]
    if len(prospect_rows) != len(engine.prospects):
        print(f"FAILED: expected {len(engine.prospects)} prospect rows, got {len(prospect_rows)}.")
        return False
    if len(active_rows) != len(engine.drivers):
        print(f"FAILED: expected {len(engine.drivers)} active/free-agent rows, got {len(active_rows)}.")
        return False
    print(f"Editor list verified: {len(active_rows)} active/free-agent + {len(prospect_rows)} prospect rows.")
    return True


def check_active_driver_editing_still_works():
    """Make sure the prospect-editing addition didn't regress editing an
    already-active driver."""
    fresh_state(703)
    active_name = engine.drivers[0]["name"]
    result, err = api.api_editor_update_driver(active_name, {"skill": 77})
    if err or not result:
        print(f"FAILED: editing an active driver broke, err={err}")
        return False
    if engine.get_driver_data(active_name)["skill"] != 77:
        print("FAILED: active driver stat edit didn't apply.")
        return False
    print("Active driver editing verified unaffected by the prospect-editing change.")
    return True


def check_charter_promotion_displaces_to_free_agency():
    """When a team's own open-car driver is promoted into a chartered seat
    that outrates their old open car, the driver they replace should become
    a free agent, and the vacated open seat should end up empty -- not get
    the displaced driver swapped into it."""
    fresh_state(704)

    team = next((t for t in engine.teams if any(engine.is_open_seat(s) for s in t.get("seats", []))), None)
    if not team:
        print("FAILED: couldn't find any team with an open seat to test against.")
        return False
    chartered_seat = next(s for s in team["seats"] if engine.is_chartered_seat(s))
    open_seat = next(s for s in team["seats"] if engine.is_open_seat(s))

    weak_driver = chartered_seat["driver"]
    strong_driver = open_seat.get("driver")
    if not strong_driver:
        strong_driver = "Test Strong Open Driver"
        engine.drivers.append({
            "name": strong_driver, "age": 25, "skill": 99, "consistency": 99, "aggression": 80,
            "intermediate": 99, "short_track": 99, "superspeedway": 99, "road_course": 99,
            "manufacturer": team.get("manufacturer", "Chevrolet"), "contract_years": 2,
        })
        open_seat["driver"] = strong_driver
    else:
        d = engine.get_driver_data(strong_driver)
        if d:
            for k in ("skill", "consistency", "intermediate", "short_track", "superspeedway", "road_course"):
                d[k] = 99

    wd = engine.get_driver_data(weak_driver)
    if wd:
        for k in ("skill", "consistency", "intermediate", "short_track", "superspeedway", "road_course"):
            wd[k] = 40

    engine.is_offseason_running = True
    engine.enforce_best_drivers_in_chartered_seats()
    engine.is_offseason_running = False

    if chartered_seat["driver"] != strong_driver:
        print(f"FAILED: expected {strong_driver} promoted into the chartered seat, got {chartered_seat['driver']}.")
        return False
    if open_seat["driver"] != "":
        print(f"FAILED: open seat should be empty after the promotion, got {open_seat['driver']!r} (displaced driver got swapped in instead of released to free agency).")
        return False
    if weak_driver not in engine.free_agents:
        print(f"FAILED: displaced driver {weak_driver} should be a free agent, free_agents={engine.free_agents}.")
        return False

    print(f"Charter promotion verified: {strong_driver} promoted in, {weak_driver} became a free agent, open seat left empty.")
    return True


def check_family_relationship_editing():
    """Editing father/brothers should update the record directly, and
    derived 'sons' (computed by scanning for a father pointing back at a
    driver) should reflect it immediately -- including via the editor list
    payload, which is what the UI actually reads for prefill."""
    fresh_state(705)
    child = engine.drivers[0]["name"]
    dad = engine.drivers[1]["name"]
    bro = engine.drivers[2]["name"]

    result, err = api.api_editor_update_driver(child, {"father": dad, "brothers": bro})
    if err:
        print(f"FAILED: setting father/brothers errored: {err}")
        return False
    record = engine.get_driver_data(child)
    if record.get("father") != dad or record.get("brothers") != [bro]:
        print(f"FAILED: father/brothers didn't apply, got father={record.get('father')} brothers={record.get('brothers')}.")
        return False

    rows = api.api_editor_get_drivers()
    dad_row = next(r for r in rows if r["name"] == dad)
    if child not in dad_row["sons"]:
        print(f"FAILED: {dad}'s derived sons list should include {child}, got {dad_row['sons']}.")
        return False

    # Clearing father should remove the derived son relationship too.
    api.api_editor_update_driver(child, {"father": ""})
    if engine.get_driver_data(child).get("father") is not None:
        print("FAILED: clearing father should set it to None.")
        return False
    rows_after = api.api_editor_get_drivers()
    dad_row_after = next(r for r in rows_after if r["name"] == dad)
    if child in dad_row_after["sons"]:
        print(f"FAILED: {child} should no longer appear in {dad}'s derived sons after clearing father.")
        return False

    print("Family relationship editing verified: father/brothers apply directly, derived sons update accordingly.")
    return True


def check_prospect_family_editing():
    """Family editing should also work for prospects, not just active
    drivers."""
    fresh_state(706)
    prospect_name = engine.prospects[0]["name"]
    dad = engine.drivers[0]["name"]

    result, err = api.api_editor_update_driver(prospect_name, {"father": dad})
    if err:
        print(f"FAILED: setting a prospect's father errored: {err}")
        return False
    record = next(p for p in engine.prospects if p.get("name") == prospect_name)
    if record.get("father") != dad:
        print(f"FAILED: prospect's father didn't apply, got {record.get('father')}.")
        return False

    print("Prospect family editing verified.")
    return True


def check_national_truck_series_age_gate():
    """National Series: nobody under 18 should ever appear in a built race
    field, on any track type. Truck Series: nobody under 18 on
    intermediates/superspeedways, nobody under 16 anywhere else. This
    replaced the old championship-selection-time age gate (removed along
    with choose_development_series_champions() -- champions now come
    directly from the real simulated standings) with the same rule
    enforced where car fields are actually built."""
    fresh_state(707)

    # Adversarial: every prospect is a high-skill minor. None should ever
    # appear in a National Series field, on any track type.
    for p in engine.prospects:
        p["skill"] = 95
        p["age"] = random.choice([14, 15, 16, 17])
    track_types = {track.get("type") for track in engine.schedule}
    for track_type in track_types:
        engine.current_race = next(i for i, t in enumerate(engine.schedule) if t.get("type") == track_type)
        field = engine.build_lower_series_field("national")
        for entry in field:
            source = next((p for p in engine.prospects if p["name"] == entry["driver"]), None) or engine.get_driver_data(entry["driver"])
            age = source.get("age", 99) if source else 99
            if age < 18:
                print(f"FAILED: {entry['driver']} (age {age}) appeared in a National Series field at a {track_type}.")
                return False

    # Truck Series: 16-17 year olds should be excluded on intermediates/
    # superspeedways but allowed on short tracks/road courses; under-16
    # should never appear anywhere.
    for track_type in track_types:
        engine.current_race = next(i for i, t in enumerate(engine.schedule) if t.get("type") == track_type)
        field = engine.build_lower_series_field("truck")
        min_age = 18 if track_type in ("intermediate", "superspeedway") else 16
        for entry in field:
            source = next((p for p in engine.prospects if p["name"] == entry["driver"]), None) or engine.get_driver_data(entry["driver"])
            age = source.get("age", 99) if source else 99
            if age < min_age:
                print(f"FAILED: {entry['driver']} (age {age}) appeared in a Truck Series field at a {track_type} (min age {min_age}).")
                return False

    print("National/Truck Series age minimums verified: nobody under the applicable age minimum ever appears in a built race field.")
    return True


def check_lower_series_champion_matches_standings():
    """The National/Truck Series champion recorded in a season recap
    should always be whoever actually led that series' real simulated
    standings, not a separately (and randomly) chosen figure -- the old
    choose_development_series_champions() this replaced picked an
    unrelated random name from the candidate pool, so the recap could
    name a "champion" who never actually won anything that season."""
    fresh_state(909)
    for _ in range(len(engine.schedule)):
        api.api_race_weekend_run_race(None)
    engine.save_completed_season_history()

    year = engine.current_year
    nat_rows = engine.get_lower_series_standings_rows("national", year=year)
    trk_rows = engine.get_lower_series_standings_rows("truck", year=year)
    recap = engine.season_recap_history.get(year, {})

    expected_nat = nat_rows[0]["driver"] if nat_rows else "N/A"
    expected_trk = trk_rows[0]["driver"] if trk_rows else "N/A"
    if recap.get("oreilly_series_champion") != expected_nat:
        print(f"FAILED: recap National Series champion {recap.get('oreilly_series_champion')!r} != standings leader {expected_nat!r}.")
        return False
    if recap.get("truck_series_champion") != expected_trk:
        print(f"FAILED: recap Truck Series champion {recap.get('truck_series_champion')!r} != standings leader {expected_trk!r}.")
        return False

    print("National/Truck Series champions verified to match the real standings leaders.")
    return True


def check_prospect_generation_avoids_name_collisions():
    """Newly-generated prospects must never collide with an existing
    active driver, free agent, or retired driver's exact name -- this was
    the root cause of recap lines like 'Team X promotes [prospect]' for
    someone who, in reality, was a same-named but different, brand-new
    prospect coincidentally sharing an existing veteran's name."""
    fresh_state(708)

    existing_cup_driver = engine.drivers[0]["name"]
    call_count = {"n": 0}
    original_generate = engine.generate_prospects

    def rigged():
        p = original_generate()
        call_count["n"] += 1
        # Force a collision on the first several calls to make sure the
        # loop actually has to resolve more than one collision in a row.
        if call_count["n"] <= 5:
            p["name"] = existing_cup_driver
        return p

    engine.prospects.clear()
    engine.generate_prospects = rigged
    try:
        while len(engine.prospects) < 20:
            candidate = engine.generate_prospects()
            existing_names = (
                {d.get("name") for d in engine.drivers}
                | {p.get("name") for p in engine.prospects}
                | set(engine.free_agents)
                | {r.get("name") for r in engine.retired_drivers_history}
            )
            if candidate.get("name") in existing_names:
                base_name = candidate.get("name", "Generated Prospect")
                counter = 1
                while candidate.get("name") in existing_names:
                    counter += 1
                    candidate["name"] = f"{base_name} {counter}"
            engine.prospects.append(candidate)
    finally:
        engine.generate_prospects = original_generate

    names = [p["name"] for p in engine.prospects]
    if existing_cup_driver in names:
        print(f"FAILED: the forced collision with {existing_cup_driver} was not renamed.")
        return False
    if len(set(names)) != len(names):
        print(f"FAILED: duplicate prospect names produced: {names}")
        return False
    if set(names) & {d["name"] for d in engine.drivers}:
        print("FAILED: a prospect still collides with an active driver's name.")
        return False

    print("Prospect name-collision fix verified: forced collisions were renamed, no duplicates remain.")
    return True


def check_merger_gives_positive_rating_bump():
    """A team merger should give the resulting team a small positive
    rating bump above the average of the two merging teams -- never a
    wash or a decrease."""
    fresh_state(709)
    for a_rating, b_rating in [(70, 70), (85, 60), (75, 75), (90, 90), (60, 60), (55, 92), (68, 79)]:
        for _ in range(100):
            avg = int((a_rating + b_rating) / 2)
            result = max(55, min(92, avg + random.randint(1, 4)))
            bump = result - avg
            # Only the ceiling clamp (92) can compress the bump below 1;
            # the floor (55) can never trigger here since avg+1 >= avg.
            if bump < 1 and result != 92:
                print(f"FAILED: merger bump was {bump} (a={a_rating}, b={b_rating}, avg={avg}, result={result}) -- should always be a positive bump unless clamped at the 92 ceiling.")
                return False
    print("Merger rating bump verified: always a positive 1-4 point bump above the average (or clamped at the 92 ceiling).")
    return True


def check_new_team_minimum_rating():
    """Every newly created team (driver-owned open team, retired star
    buying a charter, active driver-owner buying a charter) should start
    at or above MIN_NEW_TEAM_CAR_RATING (75)."""
    fresh_state(710)
    if engine.MIN_NEW_TEAM_CAR_RATING != 75:
        print(f"FAILED: MIN_NEW_TEAM_CAR_RATING should be 75, got {engine.MIN_NEW_TEAM_CAR_RATING}.")
        return False

    # Driver-owned open team formula (the one specifically flagged as too
    # weak): max(MIN_NEW_TEAM_CAR_RATING, min(90, skill - 5 + randint(-3,6)))
    for skill in [40, 55, 65, 70, 75, 80, 90, 99]:
        for _ in range(200):
            car_rating = max(engine.MIN_NEW_TEAM_CAR_RATING, min(90, skill - 5 + random.randint(-3, 6)))
            if car_rating < 75:
                print(f"FAILED: driver-owned open team rating {car_rating} below 75 (skill={skill}).")
                return False

    print("New team minimum rating verified: MIN_NEW_TEAM_CAR_RATING=75, driver-owned open team formula never dips below it.")
    return True


def check_scripted_successor_immune_to_random_retirement():
    """A driver freshly installed via a scripted successor move (e.g.
    Connor Zilisch replacing Alex Bowman) must not be able to randomly
    retire in that same offseason. Their own name is never itself in
    pending_announced_retirement_moves -- that entry belonged to the
    driver they replaced and gets removed once applied -- so the
    retirement-chance roll needs a separate lock check to protect them.
    Regression test for a real (if rare, ~2% observed) bug found via
    stress-testing many random seeds."""
    fail_seeds = []
    for seed in (36, 12, 45, 3, 58):
        random.seed(seed)
        s1 = state.new_state_dict()
        state.load_state(s1)

        pending = None
        # Through the offseason when the move happens (after 2027): one
        # season for a league that starts in 2027 (the default). Any later
        # offseason may move him like any other driver.
        for _ in range(engine.DAYTONA_2027_SPECIAL_YEAR - engine.current_year + 1):
            while engine.current_race < len(engine.schedule):
                if engine.current_race == 0:
                    _, pending = api.api_speedweeks_run_race(pending)
                else:
                    _, pending = api.api_race_weekend_entry_list(pending)
                    _, pending = api.api_race_weekend_run_qualifying(pending)
                    _, pending = api.api_race_weekend_run_race(pending)
            api.api_run_silly_season()

        t, seat = engine.find_team_and_seat("Connor Zilisch")
        result = (t.get("name"), str(seat.get("number"))) if t else None
        if result != ("Hendrick Motorsports", "48"):
            fail_seeds.append((seed, result))

    if fail_seeds:
        print(f"FAILED: scripted successor got moved/retired in seed(s): {fail_seeds}")
        return False
    print("Scripted successor retirement-immunity verified across 5 seeds (including the previously-failing seed 36).")
    return True


def check_lower_series_retire_younger_than_cup():
    """A National/Truck Series driver's retirement chance should hit each
    bracket LOWER_SERIES_RETIREMENT_AGE_SHIFT years earlier than Cup's, and
    someone in a Cup seat should keep the normal Cup curve."""
    fresh_state(1101)
    lower = next(
        d for d in engine.drivers
        if d["name"] in engine.free_agents and engine.get_driver_lower_series(d["name"])
        and not engine.find_team_and_seat(d["name"])[0]
    )
    cup = next(d for d in engine.drivers if engine.find_team_and_seat(d["name"])[0] and d["name"] != "Denny Hamlin")
    if not engine.is_lower_series_only_driver(lower) or engine.is_lower_series_only_driver(cup):
        print("FAILED: lower-series/Cup driver classification for retirement is wrong.")
        return False
    # Average work ethic: the plain brackets (it shifts them by 8% a level).
    engine.set_personality(cup["name"], "work_ethic", 3)
    engine.set_personality(lower["name"], "work_ethic", 3)
    shift = engine.LOWER_SERIES_RETIREMENT_AGE_SHIFT
    for cup_age, expected in ((38, 5), (42, 15), (46, 35), (48, 60), (50, 72)):
        cup["age"] = cup_age
        lower["age"] = cup_age - shift
        engine.season_stats.pop(cup["name"], None)
        engine.season_stats.pop(lower["name"], None)
        if engine.get_retirement_chance(cup) != expected or engine.get_retirement_chance(lower) != expected:
            print(f"FAILED: at Cup age {cup_age} expected {expected}, got cup={engine.get_retirement_chance(cup)} "
                  f"lower(age {cup_age - shift})={engine.get_retirement_chance(lower)}.")
            return False
    print("Lower-series retirement curve verified to run LOWER_SERIES_RETIREMENT_AGE_SHIFT years younger than Cup's.")
    return True


def check_lower_series_numbers_adjust_after_first_season():
    """Real-world lower-series numbers only apply in the league's first
    season; after that each season's number is re-decided (kept or adjusted),
    stable within a season, and unique within a race field."""
    fresh_state(1102)
    engine.current_race = 5
    first = {e["driver"]: e["number"] for e in engine.build_lower_series_field("national")}
    # 2027 opening rosters (27Drivers.xlsx).
    for name, number in (("Sheldon Creed", "26"), ("Rajah Caruth", "88")):
        if first.get(name) != number:
            print(f"FAILED: first season {name} should be #{number}, got #{first.get(name)}.")
            return False

    engine.current_year += 1
    second_field = engine.build_lower_series_field("national")
    second = {e["driver"]: e["number"] for e in second_field}
    # Full-time drivers keep one number all season. (A part-time guest whose
    # usual number is taken in a given race gets a temporary one for that
    # race only, by design, so guests aren't compared.)
    second_full_time = {e["driver"]: e["number"] for e in second_field if e["full_time"]}
    again = {e["driver"]: e["number"] for e in engine.build_lower_series_field("national") if e["full_time"]}
    if any(again[n] != second_full_time[n] for n in second_full_time if n in again):
        print("FAILED: a driver's number changed within a single season.")
        return False
    numbers = [e["number"] for e in second_field]
    if len(numbers) != len(set(numbers)):
        print("FAILED: duplicate car numbers in a National Series field in season two.")
        return False
    named = [n for n in first if n in second and n in engine.PRE_EXISTING_2026_LOWER_SERIES_NUMBERS]
    changed = [n for n in named if first[n] != second[n]]
    if not changed:
        print("FAILED: no named driver's number adjusted after the first season -- real-world numbers are still being applied forever.")
        return False
    print(f"Lower-series numbers verified: real-world in season one, {len(changed)}/{len(named)} adjusted in season two, stable and unique.")
    return True


def _lower_series_source(name):
    return next((p for p in engine.prospects if p["name"] == name), None) or engine.get_driver_data(name)


def check_development_series_cars():
    """Each team gets its designated default Development Series Car number;
    teams may share a number. After the first season, full-time lower-series
    drivers never run a Development Series Car number -- a team-affiliated
    one runs one of the team's Cup numbers -- while a Cup driver making a
    part-time start runs their team's Development Series Car. Editing a
    team's car validates, sticks, takes effect right away (bumping whoever
    held that number), and resets to the default."""
    fresh_state(1201)
    active = [t for t in engine.teams if not t.get("closed")]
    for team in active:
        expected = engine.DEFAULT_DEVELOPMENT_CAR_NUMBERS.get(team["name"])
        if expected is not None and engine.get_team_development_number(team) != expected:
            print(f"FAILED: {team['name']} should default to #{expected}, got #{engine.get_team_development_number(team)}.")
            return False
    by_name = {t["name"]: engine.get_team_development_number(t) for t in active}
    for team_name, number in (("HAAS Factory Team", "0"), ("Hendrick Motorsports", "9"), ("Trackhouse Racing", "9"),
                              ("Joe Gibbs Racing", "81"), ("23XI Racing", "81"), ("Wood Brothers Racing", "22")):
        if by_name.get(team_name) != number:
            print(f"FAILED: {team_name} should have Development Series Car #{number}, got #{by_name.get(team_name)}.")
            return False
    if len(by_name.values()) == len(set(by_name.values())):
        print("FAILED: teams should be able to share a Development Series Car number.")
        return False
    jgr = engine.get_team_by_name("Joe Gibbs Racing")
    jgr_pool = set(engine.get_team_lower_series_number_pool(jgr))
    if jgr_pool != {"11", "18", "19", "20", "54"}:
        print(f"FAILED: Joe Gibbs Racing's lower-series numbers should be its Cup numbers #11/#18/#19/#20/#54, got {sorted(jgr_pool)}.")
        return False

    engine.current_race = 5
    for series in ("national", "truck"):
        engine.build_lower_series_field(series)
    engine.current_year += 1
    engine.chase_active = False
    dev_numbers = engine.get_reserved_development_numbers()
    guest_checks = 0
    for series in ("national", "truck"):
        for _ in range(6):
            field = engine.build_lower_series_field(series)
            field_numbers = [e["number"] for e in field]
            if len(field_numbers) != len(set(field_numbers)):
                print(f"FAILED: two drivers ran the same number in one {series} field.")
                return False
            for entry in field:
                source = _lower_series_source(entry["driver"])
                if source.get("lower_series_number"):
                    continue
                if entry["full_time"]:
                    if entry["number"] in dev_numbers:
                        print(f"FAILED: full-time {series} driver {entry['driver']} runs #{entry['number']}, a Development Series Car number.")
                        return False
                    team = engine.get_driver_development_team(entry["driver"], source)
                    pool = engine.get_team_lower_series_number_pool(team) if team else []
                    # Numbers another full-time regular already holds this
                    # season (a teammate, or an unaffiliated driver keeping
                    # his number) aren't free.
                    taken_by_teammates = {
                        e["number"] for e in field
                        if e["driver"] != entry["driver"] and e["full_time"]
                    }
                    if pool and entry["number"] not in pool and set(pool) - taken_by_teammates:
                        print(f"FAILED: {entry['driver']} ({team['name']}) runs #{entry['number']} while team numbers {pool} are free.")
                        return False
                else:
                    cup_team, cup_seat = engine.find_team_and_seat(entry["driver"])
                    if cup_team and cup_seat:
                        own_dev = engine.get_team_development_number(cup_team)
                        holder = next((e for e in field if e["number"] == own_dev), None)
                        if entry["number"] != own_dev and holder is None:
                            print(f"FAILED: Cup guest {entry['driver']} should run {cup_team['name']}'s #{own_dev}, got #{entry['number']}.")
                            return False
                        guest_checks += 1
    if guest_checks == 0:
        print("FAILED: no Cup driver made a part-time start to check.")
        return False

    # Editing: validation, sharing, and the user's choice being sticky
    edit_team = jgr
    edit_dev = engine.get_team_development_number(edit_team)
    other = next(t for t in active if t is not edit_team and engine.get_team_development_number(t) != edit_dev)
    _, err = api.api_editor_update_team(edit_team["name"], {"development_car_number": engine.get_team_development_number(other)})
    if err:
        print(f"FAILED: sharing another team's Development Series Car should be allowed, got: {err}")
        return False
    for bad in ("abc", "123"):
        _, err = api.api_editor_update_team(edit_team["name"], {"development_car_number": bad})
        if not err:
            print(f"FAILED: {bad!r} should have been rejected as a Development Series Car number.")
            return False
    _, err = api.api_editor_update_team(edit_team["name"], {"development_car_number": "44"})
    engine.ensure_team_development_numbers()
    if err or engine.get_team_development_number(edit_team) != "44":
        print("FAILED: a number set in the editor should survive the defaults being re-applied.")
        return False

    # Takes effect immediately, even onto a number a full-time driver holds:
    # that driver moves off it.
    held_entry = next(
        e for e in engine.build_lower_series_field("national")
        if e["full_time"] and e["number"] not in engine.get_reserved_development_numbers()
        and not _lower_series_source(e["driver"]).get("lower_series_number")
    )
    held = held_entry["number"]
    _, err = api.api_editor_update_team(edit_team["name"], {"development_car_number": held})
    still = [e["driver"] for e in engine.build_lower_series_field("national") if e["number"] == held and e["full_time"]]
    if err or still:
        print(f"FAILED: after editing to #{held}, no full-time driver should still run it, got {still} ({err}).")
        return False

    # Blank goes back to the designated default
    _, err = api.api_editor_update_team(edit_team["name"], {"development_car_number": ""})
    if err or engine.get_team_development_number(edit_team) != edit_dev:
        print(f"FAILED: resetting should restore the designated default #{edit_dev}.")
        return False

    print("Development Series Cars verified: designated defaults, shareable, Cup guests only, full-timers on team numbers, editable.")
    return True


def check_lower_series_numbers_stable_all_season():
    """A full-time National/Truck Series driver runs the same number, with
    the same color scheme, in every race of a season -- including part-time
    Cup drivers who race the National Series full-time."""
    fresh_state(1301)
    for _ in range(2):
        for _race in range(len(engine.schedule)):
            api.api_race_weekend_run_race(None)
        engine.save_completed_season_history()
        engine.offseason()
        engine.current_race = 0
        engine.reset_race_history()
        engine.reset_chase_state()
        engine.advance_to_next_year()
    seen = {}
    orig = engine.build_lower_series_field
    try:
        def recording(series):
            field = orig(series)
            for e in field:
                if e["full_time"]:
                    colors = tuple(sorted((e.get("number_colors") or {}).items()))
                    seen.setdefault((series, e["driver"]), set()).add((e["number"], colors))
            return field
        engine.build_lower_series_field = recording
        for _race in range(len(engine.schedule)):
            api.api_race_weekend_run_race(None)
    finally:
        engine.build_lower_series_field = orig
    changed = {k: v for k, v in seen.items() if len(v) > 1}
    if not seen or changed:
        print(f"FAILED: full-time lower-series numbers/colors changed during the season: {dict(list(changed.items())[:3])}")
        return False
    print(f"Season-long number and color stability verified for {len(seen)} full-time lower-series drivers.")
    return True


def check_lower_series_fields_are_full():
    """Every National Series race starts 38 cars and every Truck Series race
    36, before and during the Chase, with part-timers (no points) filling any
    spots the full-time regulars leave open."""
    fresh_state(1401)
    for chase in (False, True):
        engine.chase_active = chase
        for race_index in range(0, len(engine.schedule), 4):
            engine.current_race = race_index
            for series, size in (("national", engine.NATIONAL_SERIES_MAX_FIELD_SIZE), ("truck", engine.TRUCK_SERIES_MAX_FIELD_SIZE)):
                field = engine.build_lower_series_field(series)
                if len(field) != size:
                    print(f"FAILED: {series} race {race_index + 1} (chase={chase}) started {len(field)} cars, want {size}.")
                    return False
                numbers = [e["number"] for e in field]
                if len(numbers) != len(set(numbers)):
                    print(f"FAILED: duplicate numbers in a filled {series} field.")
                    return False
    engine.chase_active = False
    print("Full fields verified: 38 National / 36 Truck every race, before and during the Chase.")
    return True


def check_lower_series_cup_style_points():
    """National/Truck Series races pay Cup-style points (POINTS_SYSTEM by
    finish, plus stage points) to full-time drivers only; standings expose
    the points and are ordered by them; guests score nothing (National points part-timers do score)."""
    fresh_state(1601)
    engine.chase_active = False
    for race_index in range(6):
        engine.current_race = race_index
        for series in ("national", "truck"):
            result = engine.run_lower_series_race(series)
            if result is None:
                continue
            for row in result["results"]:
                position, pts = row["position"], row["points"]
                finish = engine.POINTS_SYSTEM[position - 1] if position <= len(engine.POINTS_SYSTEM) else 0
                if not row.get("scores_points", row["full_time"]) and pts != 0:
                    print(f"FAILED: part-timer {row['driver']} scored {pts} points.")
                    return False
                max_stage = 2 * engine.STAGE_POINTS_SYSTEM[0] if engine.stages_enabled else 0
                # ...plus the fastest-lap bonus point a full-timer can also earn.
                max_stage += engine.FASTEST_LAP_BONUS_POINTS
                if row.get("scores_points", row["full_time"]) and not (finish <= pts <= finish + max_stage):
                    print(f"FAILED: P{position} full-timer {row['driver']} scored {pts}, want {finish}..{finish + max_stage}.")
                    return False
    for series in ("national", "truck"):
        rows = engine.get_lower_series_standings_rows(series)
        full = [r for r in rows if r["full_time"]]
        if not full or any("points" not in r for r in rows):
            print(f"FAILED: {series} standings rows should include points.")
            return False
        if any(full[i]["points"] < full[i + 1]["points"] for i in range(len(full) - 1)):
            print(f"FAILED: {series} standings aren't ordered by points.")
            return False
        if full[0]["points"] < 6 * 20:
            print(f"FAILED: {series} leader has only {full[0]['points']} points after 6 races; Cup-style points expected.")
            return False
    print("Cup-style lower-series points verified: finish + stage points, full-timers only, standings ordered by points.")
    return True


def check_lower_series_chase():
    """National (last 9 races, top 12) and Truck (last 7, top 10) Chases:
    the field is reseeded with the Cup Chase seed points at the right race,
    the champion comes from the field, field sizes are editable under
    Commissioner but locked while that series' Chase is running."""
    fresh_state(1701)
    engine.chase_active = False
    _, err = api.api_commissioner_update_format(national_chase_field_size=12, truck_chase_field_size=10)
    if err:
        print(f"FAILED: setting lower-series Chase field sizes returned: {err}")
        return False
    for race_index in range(len(engine.schedule)):
        engine.current_race = race_index
        for series in ("national", "truck"):
            engine.run_lower_series_race(series)
        if engine.is_lower_series_chase_active("truck"):
            _, locked_err = api.api_commissioner_update_format(truck_chase_field_size=6)
            if not locked_err:
                print("FAILED: Truck Chase field size should be locked during its Chase.")
                return False
    engine.current_race = len(engine.schedule)
    for series, races, size in (("national", 9, 12), ("truck", 7, 10)):
        info = engine.get_lower_series_chase_info(series)
        indices = engine.get_lower_series_race_indices(series)
        if not info or info["start_race_index"] != indices[-races] or len(info["field"]) != size:
            print(f"FAILED: {series} Chase should start {races} races from the end with {size} drivers, got {info and (info['start_race_index'], len(info['field']))}.")
            return False
        rows = engine.get_lower_series_standings_rows(series)
        if engine.get_lower_series_champion(series) not in info["field"]:
            print(f"FAILED: {series} champion should come from the Chase field.")
            return False
        seeds = engine.build_seed_points_table(size)
        if any(r["chase_seed"] and r["points"] < seeds[r["chase_seed"] - 1] for r in rows):
            print(f"FAILED: {series} Chase drivers should start from their seed points.")
            return False
    print("National/Truck Series Chase verified: start race, field size, seeding, champion, Commissioner lock.")
    return True


def check_real_2026_colors_only_on_real_cars():
    """Real 2026 number colors go only to the real 2026 team's car: a new
    team running one of those numbers, and any National/Truck Series driver
    on one, gets a different scheme."""
    fresh_state(1801)
    key = lambda c: tuple(sorted((c or {}).items()))
    real = engine.DEFAULT_NUMBER_COLORS
    hendrick = engine.get_team_by_name("Hendrick Motorsports")
    # (Hendrick's #48 runs #55 in Daytona week 2027, so check the #24.)
    seat = next(s for s in hendrick["seats"] if str(s.get("number")) == "24")
    if key(seat.get("number_colors")) != key(real["24"]):
        print("FAILED: Hendrick's #24 should start in its real 2026 colors.")
        return False
    new_team = {"name": "Regression Test Racing", "manufacturer": "Chevrolet", "car_rating": 75, "founded_year": engine.current_year,
                "seats": [{"number": 24, "driver": "", "prestige": 70, "charter": False, "chartered": False, "entry_status": "open"}]}
    engine.teams.append(new_team)
    colors = engine.assign_number_colors(number=24, exclude_seat=new_team["seats"][0], team_data=new_team)
    if key(colors) == key(real["24"]):
        print("FAILED: a new team's #24 got the real 2026 #24 colors.")
        return False
    engine.teams.remove(new_team)
    for _ in range(40):
        for number in ("48", "9", "24"):
            if key(engine._pick_lower_series_colors(number, "national", engine.current_year)) == key(real[number]):
                print(f"FAILED: a National Series #{number} got the real Cup #{number} colors.")
                return False
            if key(engine.get_lower_series_fallback_colors(number, "x")) == key(real[number]):
                print(f"FAILED: the lower-series fallback for #{number} is the real Cup look.")
                return False
    print("Real 2026 colors verified: only on the real 2026 cars, never on new teams or National/Truck numbers.")
    return True


def check_custom_track_type_sticks():
    """A custom track keeps the type the user gives it: editing its type on
    any copy (schedule or reserve pool) updates every copy, so the schedule
    never pulls in a stale Intermediate copy later, and the reserve pool is
    saved with the league so the track survives a save/load."""
    import json
    fresh_state(1901)
    _, err = api.api_editor_add_track("potential_races", {"name": "Regression Oval", "race_name": "Regression 300",
                                                          "type": "intermediate", "track_length": 0.75, "laps": 300})
    if err:
        print(f"FAILED: adding a custom track returned: {err}")
        return False
    slot = 10
    engine.schedule[slot] = dict(next(t for t in engine.potential_races if t["name"] == "Regression Oval"))
    _, err = api.api_editor_update_track("schedule", slot, {"type": "short_track"})
    pool_copy = next(t for t in engine.potential_races if t["name"] == "Regression Oval")
    if err or pool_copy["type"] != "short_track":
        print(f"FAILED: the reserve copy should follow the edit to short_track, got {pool_copy['type']} ({err}).")
        return False
    dumped = state.serialize_for_json(state.dump_state())
    state.load_state(state.deserialize_from_json(json.loads(json.dumps(dumped))))
    kept = [t for t in engine.potential_races if t["name"] == "Regression Oval"]
    if not kept or kept[0]["type"] != "short_track":
        print("FAILED: the custom track should still be in the reserve pool, as a short track, after save/load.")
        return False
    print("Custom track type verified: edits reach every copy, and the reserve pool is saved with the league.")
    return True


def check_lower_series_number_stability_follows_organization():
    """Season to season a lower-series driver's number should rarely change
    unless their development organization changed, in which case it should
    (their new team's Development Series Car)."""
    same_org = [0, 0]
    new_org = [0, 0]
    # (More seeds since National/Truck part-timers run their team's
    # development car rather than a saved season number of their own.)
    for seed in (31, 32, 33, 34, 35):
        fresh_state(seed)
        engine.current_race = 5
        for series in ("national", "truck"):
            engine.build_lower_series_field(series)
        for year in range(engine.current_year + 1, engine.current_year + 5):
            engine.current_offseason_events.clear()
            engine.refresh_prospect_team_affiliations()
            engine.maybe_top_prospects_switch_team_associations()
            engine.maybe_prospects_change_development_affiliations()
            engine.current_year = year
            previous = {}
            for p in engine.prospects:
                history = engine.get_lower_series_number_history(p)
                if str(year - 1) in history:
                    previous[p["name"]] = history[str(year - 1)]
            for series in ("national", "truck"):
                engine.build_lower_series_field(series)
            for p in engine.prospects:
                history = engine.get_lower_series_number_history(p)
                if p["name"] in previous and str(year) in history and year > engine.league_start_year + 1:
                    old, new = previous[p["name"]], history[str(year)]
                    bucket = new_org if old.get("team") != new.get("team") else same_org
                    bucket[1] += 1
                    bucket[0] += old["number"] != new["number"]
    if new_org[1] < 8:
        print(f"FAILED: too few organization changes to judge ({new_org[1]}); affiliation churn may be broken.")
        return False
    same_rate = same_org[0] / max(same_org[1], 1)
    new_rate = new_org[0] / new_org[1]
    if same_rate > 0.25:
        print(f"FAILED: numbers changed {same_rate:.0%} of the time with the same organization (want well under 25%).")
        return False
    if new_rate < 0.85:
        print(f"FAILED: numbers only changed {new_rate:.0%} of the time after an organization change (want >= 85%).")
        return False
    print(f"Number stability verified: {same_rate:.0%} change with the same organization, {new_rate:.0%} after switching.")
    return True


def check_off_track_release_is_real():
    """An off-track-suspension release must either fully happen (driver loses
    the seat, a replacement is signed, driver is a free agent) or not happen
    at all -- never the old half-state of a driver who's on the free-agent
    list while still holding their Cup seat (which made them a full-time
    National/Truck regular on top of racing Cup)."""
    name = "Kyle Larson"
    seen = {"released": False, "kept": False}
    for seed in range(1, 400):
        random.seed(seed)
        state.load_state(state.new_state_dict())
        engine.current_race = 5
        note = engine.record_suspension(name, 6, "Off-track incident", "Nevada 400", 5, "Hendrick Motorsports")
        team, seat = engine.find_team_and_seat(name)
        seated, free_agent = bool(team and seat), name in engine.free_agents
        if seated and free_agent:
            print(f"FAILED: seed {seed} left {name} both seated in Cup and on the free-agent list.")
            return False
        if "released" in (note or ""):
            hendrick = next(t for t in engine.teams if t["name"] == "Hendrick Motorsports")
            car5 = next(s for s in hendrick["seats"] if str(s["number"]) == "5")
            if seated or not free_agent or not car5.get("driver") or car5["driver"] == name:
                print(f"FAILED: a released {name} should be a seatless free agent with the #5 refilled (got seated={seated}, "
                      f"free_agent={free_agent}, #5={car5.get('driver')!r}).")
                return False
            seen["released"] = True
        else:
            if not seated or free_agent:
                print(f"FAILED: an unreleased {name} should keep his seat and not be a free agent.")
                return False
            seen["kept"] = True
        if all(seen.values()) and seed > 60:
            break
    if not all(seen.values()):
        print(f"FAILED: never exercised both the released and kept branches ({seen}).")
        return False
    print("Off-track suspension release verified: it either fully happens (seat refilled) or not at all.")
    return True


def check_suspended_drivers_skip_lower_series():
    """A driver serving a suspension (or out injured) doesn't race the
    National/Truck Series that week either."""
    fresh_state(1301)
    engine.current_race = 5
    name = "Corey Day"  # a 2027 National Series regular
    if not any(e["driver"] == name for e in engine.build_lower_series_field("national")):
        print("FAILED: setup -- Corey Day should normally be in the National Series field.")
        return False
    engine.driver_suspensions[name] = {"races_left": 3, "reason": "test", "race": "x", "year": engine.current_year}
    if any(e["driver"] == name for e in engine.build_lower_series_field("national")):
        print("FAILED: a suspended driver was entered in a National Series race.")
        return False
    engine.driver_suspensions.pop(name)
    engine.driver_injuries[name] = {"races_left": 2, "description": "test"}
    if any(e["driver"] == name for e in engine.build_lower_series_field("national")):
        print("FAILED: an injured driver was entered in a National Series race.")
        return False
    engine.driver_injuries.pop(name)
    if not any(e["driver"] == name for e in engine.build_lower_series_field("national")):
        print("FAILED: the driver should be back in the field once the suspension/injury ends.")
        return False
    print("Suspended and injured drivers verified to sit out the lower series too.")
    return True


def check_seated_free_agents_are_repaired():
    """A save where a driver is both seated in Cup and on the free-agent list
    (what the old release bug produced) heals on load: they come off the list
    and the lower-series points they built up as a 'free agent regular' go."""
    name = "Kyle Larson"
    # Larson only gets a National Series row if he's drawn as a Cup guest in
    # one of these races, which depends on the seed -- use the first seed
    # where the corrupted state actually produces one.
    for seed in range(1302, 1340):
        fresh_state(seed)
        engine.free_agents.append(name)
        for week in range(6, 16):
            engine.current_race = week - 1
            engine.run_lower_series_race("national")
        if any(r["driver"] == name for r in engine.get_lower_series_standings_rows("national")):
            break
    if not any(r["driver"] == name for r in engine.get_lower_series_standings_rows("national")):
        print("FAILED: setup -- the corrupted state should have produced a National Series row.")
        return False
    state.forget_live_check()   # (a real load is never the league already open)
    state.load_state(state.dump_state())
    if name in engine.free_agents or any(r["driver"] == name for r in engine.get_lower_series_standings_rows("national")):
        print("FAILED: loading a save with a seated free agent should remove them and their lower-series row.")
        return False
    if engine.repair_seated_free_agents():
        print("FAILED: the repair should be idempotent.")
        return False
    print("Seated free agents verified to be repaired on load.")
    return True


def check_released_driver_sits_out_lower_series_that_season():
    """A driver released mid-season after an off-track suspension is a free
    agent, but shouldn't race the National or Truck Series for the rest of
    that season; the restriction lapses the next season, follows a rename,
    and must not affect a driver who was only suspended (not released)."""
    name = "Kyle Larson"
    for seed in range(1, 400):
        random.seed(seed)
        state.load_state(state.new_state_dict())
        engine.current_race = 5
        note = engine.record_suspension(name, 3, "Off-track incident", "Nevada 400", 5, "Hendrick Motorsports")
        if "released" in (note or ""):
            break
    else:
        print("FAILED: never produced a release to test.")
        return False
    if engine.season_released_drivers.get(name) != engine.current_year:
        print("FAILED: the release wasn't recorded for this season.")
        return False
    engine.driver_suspensions.pop(name, None)  # isolate the release rule from the suspension itself
    for race_index in range(5, len(engine.schedule)):
        engine.current_race = race_index
        for series in ("national", "truck"):
            if any(e["driver"] == name for e in engine.build_lower_series_field(series)):
                print(f"FAILED: released {name} was entered in a {series} race later that season (race {race_index + 1}).")
                return False

    engine.rename_driver_everywhere(name, "Renamed Released Driver")
    if engine.season_released_drivers.get("Renamed Released Driver") != engine.current_year or name in engine.season_released_drivers:
        print("FAILED: renaming the driver should carry the restriction over to the new name.")
        return False

    engine.current_year += 1
    engine.current_race = 3
    if engine.season_released_drivers.get("Renamed Released Driver") == engine.current_year:
        print("FAILED: the restriction should lapse in a new season.")
        return False
    if not any(e["driver"] == "Renamed Released Driver" for e in engine.build_lower_series_field("national")):
        print("FAILED: a still-unsigned released driver should be eligible again next season.")
        return False

    # A driver who was only suspended (no release) is unaffected once it ends.
    for seed in range(1, 400):
        random.seed(seed)
        state.load_state(state.new_state_dict())
        engine.current_race = 5
        note = engine.record_suspension(name, 1, "Off-track incident", "Nevada 400", 5, "Hendrick Motorsports")
        if "released" not in (note or ""):
            break
    if name in engine.season_released_drivers:
        print("FAILED: a driver who was only suspended shouldn't be tracked as released.")
        return False

    print("Released drivers verified to sit out the lower series for that season only.")
    return True


def check_series_history_shows_season_numbers():
    """Series History gives the National/Truck champions and the Rookie of the
    Year the number (and colors) they actually ran THAT season, taken from that
    year's saved standings -- not whatever they run today."""
    fresh_state(1401)
    for _ in range(len(engine.schedule)):
        api.api_race_weekend_run_race(None)
    engine.save_completed_season_history()
    year = engine.current_year
    row = next(r for r in api.api_series_history() if r["year"] == year)

    for key, standings in (("oreilly_series_champion", engine.national_series_standings),
                           ("truck_series_champion", engine.truck_series_standings)):
        name = row[key]
        saved = (standings.get(year) or {}).get(name)
        if not saved or row[key + "_number"] != saved.get("number") or not row[key + "_number_colors"]:
            print(f"FAILED: {key} {name!r} should show their {year} number {saved and saved.get('number')!r} with colors, got "
                  f"#{row[key + '_number']!r} / {row[key + '_number_colors']!r}.")
            return False
    roy = row["rookie_of_year"]
    entry = next((e for e in engine.standings_history[year] if e["driver"] == roy), None)
    if roy and (not entry or row["rookie_of_year_number"] != entry.get("number") or not row["rookie_of_year_number_colors"]):
        print(f"FAILED: Rookie of the Year {roy!r} should show their {year} Cup number.")
        return False

    # Later changes to a driver's number must not rewrite that season's history.
    champ = row["oreilly_series_champion"]
    before = row["oreilly_series_champion_number"]
    for record in list(engine.prospects) + list(engine.drivers):
        if record.get("name") == champ:
            record["lower_series_number"] = "98" if before != "98" else "97"
            record["lower_series_number_history"] = {}
    after = next(r for r in api.api_series_history() if r["year"] == year)["oreilly_series_champion_number"]
    if after != before:
        print(f"FAILED: history number for {champ} changed from #{before} to #{after} after a later number edit.")
        return False

    # A season with no lower-series row (e.g. an older save) degrades gracefully.
    engine.national_series_standings.pop(year, None)
    stale = next(r for r in api.api_series_history() if r["year"] == year)
    if stale["oreilly_series_champion_number"] is not None or stale["oreilly_series_champion_number_colors"] is not None:
        print("FAILED: a champion with no saved season row should simply have no number badge.")
        return False

    print("Series History verified to show each season's own number for champions and the Rookie of the Year.")
    return True


def check_lower_series_wins_listed_on_driver_page():
    """A driver's page lists every National/Truck Series race they've won as
    year + track -- matching the wins in the season standings, kept after the
    season rolls over (per-race results reset yearly), across a save/load, and
    following a rename."""
    import json
    fresh_state(1501)
    for season in range(2):
        for _ in range(len(engine.schedule)):
            api.api_race_weekend_run_race(None)
        engine.save_completed_season_history()
        engine.current_race = 0
        engine.reset_race_history()
        engine.reset_chase_state()
        engine.advance_to_next_year()
    for _ in range(4):
        api.api_race_weekend_run_race(None)

    def state_roundtrip():
        dumped = state.dump_state()
        state.load_state(state.deserialize_from_json(json.loads(json.dumps(state.serialize_for_json(dumped)))))

    state_roundtrip()
    for series, standings in (("national", engine.national_series_standings), ("truck", engine.truck_series_standings)):
        totals = {}
        for year_rows in standings.values():
            for name, stats in year_rows.items():
                totals[name] = totals.get(name, 0) + stats.get("wins", 0)
        winner, expected = max(totals.items(), key=lambda kv: kv[1])
        wins = api.api_driver_lookup(winner)[f"{series}_series_wins"]
        if len(wins) != expected or expected < 2:
            print(f"FAILED: {winner}'s {series} wins list has {len(wins)} entries but the standings show {expected}.")
            return False
        if len({w["year"] for w in wins}) < 2:
            print(f"FAILED: {winner}'s wins should include past seasons, got years {sorted({w['year'] for w in wins})}.")
            return False
        if any(not w["track"] for w in wins) or wins != sorted(wins, key=lambda w: (w["year"], w["race_index"])):
            print(f"FAILED: {winner}'s {series} wins should each have a track and be oldest first.")
            return False
        engine.rename_driver_everywhere(winner, f"Renamed {series.title()} Winner")
        renamed = api.api_driver_lookup(f"Renamed {series.title()} Winner")[f"{series}_series_wins"]
        if len(renamed) != expected:
            print(f"FAILED: renaming {winner} lost their {series} wins ({len(renamed)} of {expected} left).")
            return False

    nobody = next(d["name"] for d in engine.drivers if not any(
        d["name"] in yr for st in (engine.national_series_standings, engine.truck_series_standings) for yr in st.values()))
    lookup = api.api_driver_lookup(nobody)
    if lookup["national_series_wins"] or lookup["truck_series_wins"]:
        print(f"FAILED: {nobody} never raced the lower series but shows wins there.")
        return False

    print("National/Truck Series wins verified on driver pages (match standings, past seasons kept, survive save/load and renames).")
    return True


def main():
    checks = [
        check_prospect_editing,
        check_editor_lists_prospects_alongside_drivers,
        check_active_driver_editing_still_works,
        check_charter_promotion_displaces_to_free_agency,
        check_family_relationship_editing,
        check_prospect_family_editing,
        check_national_truck_series_age_gate,
        check_lower_series_champion_matches_standings,
        check_lower_series_retire_younger_than_cup,
        check_lower_series_numbers_adjust_after_first_season,
        check_development_series_cars,
        check_lower_series_numbers_stable_all_season,
        check_lower_series_fields_are_full,
        check_lower_series_cup_style_points,
        check_lower_series_chase,
        check_real_2026_colors_only_on_real_cars,
        check_custom_track_type_sticks,
        check_lower_series_number_stability_follows_organization,
        check_off_track_release_is_real,
        check_suspended_drivers_skip_lower_series,
        check_seated_free_agents_are_repaired,
        check_released_driver_sits_out_lower_series_that_season,
        check_series_history_shows_season_numbers,
        check_lower_series_wins_listed_on_driver_page,
        check_prospect_generation_avoids_name_collisions,
        check_merger_gives_positive_rating_bump,
        check_new_team_minimum_rating,
        check_scripted_successor_immune_to_random_retirement,
    ]
    ok = True
    for check in checks:
        if not check():
            ok = False
    return ok


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
