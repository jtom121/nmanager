"""
Regression test for All-Star track selection: fixed at Dover for 2026
(real-world tie-in), randomly chosen every year after that -- but stable
across repeated calls/API round-trips within the same year, and correctly
preserved across a save/load cycle.

Run from the backend/ directory:  python3 tests/verify_allstar_track.py
"""

import sys
import os
import random
import copy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.simulation import engine, state, api_adapters as api  # noqa: E402


def check_2026_fixed_at_dover():
    random.seed(1)
    s1 = state.new_state_dict({"start_year": 2026})  # a league started in 2026
    state.load_state(s1)
    if engine.get_allstar_track()["name"] != "Dover":
        print(f"FAILED: 2026 All-Star track should be Dover, got {engine.get_allstar_track()['name']}.")
        return False
    if engine.get_open_track()["name"] != "Dover":
        print(f"FAILED: 2026 Open track should also be Dover, got {engine.get_open_track()['name']}.")
        return False
    print("2026 fixed-at-Dover verified.")
    return True


def check_2027_start_opens_at_north_wilkesboro():
    """A league that starts in 2027 (the default) holds its first All-Star
    Race at North Wilkesboro (150 laps: the All-Star Race is 150 laps at a track under a mile), then rotates like any other year."""
    random.seed(5)
    s1 = state.new_state_dict()
    state.load_state(s1)
    if engine.current_year != 2027:
        print(f"FAILED: default league should start in 2027, got {engine.current_year}.")
        return False
    track = engine.get_allstar_track()
    if track["name"] != "North Wilkesboro" or track.get("laps") != 150:
        print(f"FAILED: 2027 All-Star should be North Wilkesboro (150 laps), got {track}.")
        return False
    later = set()
    for year in range(2028, 2038):
        engine.current_year = year
        engine.allstar_track_history.pop(year, None)
        later.add(engine.get_allstar_track()["name"])
    if len(later) <= 1:
        print(f"FAILED: All-Star track should rotate after 2027, got {later}.")
        return False
    print(f"2027 start verified: North Wilkesboro first, then rotates ({len(later)} tracks over 10 years).")
    return True


def check_later_years_random_but_stable():
    random.seed(2)
    s1 = state.new_state_dict({"start_year": 2026})  # a league started in 2026
    state.load_state(s1)

    tracks = []
    for offset in range(10):
        engine.current_year = 2026 + offset
        engine.allstar_track_history.pop(engine.current_year, None)
        t1 = engine.get_allstar_track()["name"]
        t2 = engine.get_open_track()["name"]
        t3 = engine.get_allstar_track()["name"]
        if not (t1 == t2 == t3):
            print(f"FAILED: track selection unstable within year {engine.current_year}: {t1}, {t2}, {t3}.")
            return False
        tracks.append(t1)

    if tracks[0] != "Dover":
        print(f"FAILED: 2026 (offset 0) should still be Dover, got {tracks[0]}.")
        return False
    if len(set(tracks[1:])) <= 1:
        print(f"FAILED: tracks after 2026 don't look randomized across 9 years: {tracks[1:]}.")
        return False

    print(f"Later years verified: random but stable within each year. Sample: {tracks}.")
    return True


def check_full_allstar_weekend_agrees_on_track():
    """Run the actual All-Star weekend through the real API sequence (Open
    -> fan vote -> race) for a random (non-2026) year and confirm every
    step reports the same track."""
    random.seed(3)
    s1 = state.new_state_dict()
    state.load_state(s1)
    engine.current_year = 2031
    engine.allstar_track_history.pop(2031, None)
    engine.current_race = engine.ALLSTAR_BEFORE_RACE_INDEX - 1

    status = api.api_allstar_status(None)
    expected_track = engine.get_allstar_track()["name"]
    if expected_track not in (status.get("open_track") or "") and expected_track not in (status.get("allstar_track") or ""):
        print(f"FAILED: allstar_status doesn't mention the expected track {expected_track}: {status}.")
        return False

    pending = api.api_allstar_run_open(None)
    candidates = pending.get("fan_vote_candidates", [])
    fan_vote_name = None
    if candidates:
        entry = random.choice(candidates)
        fan_vote_name = entry["driver"] if isinstance(entry, dict) else entry
    pending = api.api_allstar_cast_fan_vote(pending, fan_vote_name)
    race_result = api.api_allstar_run_race(pending, auto_induct_hof=True)

    if engine.get_allstar_track()["name"] != expected_track:
        print(f"FAILED: track changed mid-weekend, now {engine.get_allstar_track()['name']} vs expected {expected_track}.")
        return False

    print(f"Full All-Star weekend verified consistent at {expected_track} (year 2031).")
    return True


def check_survives_save_load_roundtrip():
    random.seed(4)
    s1 = state.new_state_dict()
    state.load_state(s1)
    engine.current_year = 2029
    engine.allstar_track_history.pop(2029, None)
    track_before = engine.get_allstar_track()["name"]

    full_state = state.dump_state()
    serialized = state.serialize_for_json(copy.deepcopy(full_state))
    restored = state.deserialize_from_json(copy.deepcopy(serialized))
    state.load_state(restored)

    track_after = engine.get_allstar_track()["name"]
    if track_after != track_before:
        print(f"FAILED: track changed across save/load round-trip: {track_before} -> {track_after}.")
        return False
    if not isinstance(list(engine.allstar_track_history.keys())[0], int):
        print(f"FAILED: allstar_track_history keys should be ints after round-trip, got {list(engine.allstar_track_history.keys())}.")
        return False

    print(f"Save/load round-trip verified: track stayed {track_after}, year keys still ints.")
    return True


def main():
    checks = [
        check_2026_fixed_at_dover,
        check_2027_start_opens_at_north_wilkesboro,
        check_later_years_random_but_stable,
        check_full_allstar_weekend_agrees_on_track,
        check_survives_save_load_roundtrip,
    ]
    ok = True
    for check in checks:
        if not check():
            ok = False
    return ok


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
