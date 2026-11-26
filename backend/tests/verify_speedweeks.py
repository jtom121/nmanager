"""
Smoke test for the Speedweeks feature (The Clash -> Qualifying -> Duels ->
Daytona 500), covering the specific behaviors requested during review:

  - Duel transfer rule: exactly 2 open (non-chartered) cars transfer in
    from each Duel, not 1.
  - Cascading auto-simulation: calling a later step (e.g. Duel 1) before
    an earlier one (The Clash) silently runs the earlier one first.
  - The assembled Daytona 500 grid is exactly 40 cars, no duplicates, no
    driver missing who should be there.
  - The full pipeline hands off cleanly to the existing run_race().

Run from the backend/ directory:  python3 tests/verify_speedweeks.py
"""

import sys
import os
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.simulation import engine, state, api_adapters as api  # noqa: E402


def fresh_daytona_session(seed):
    random.seed(seed)
    s1 = state.new_state_dict({"start_year": 2026})  # these checks cover a league started in 2026
    state.load_state(s1)
    return None  # pending session starts as None; adapters create it lazily


def check_cascading_duel1_before_clash():
    """Calling Duel 1 cold (nothing else run yet) should silently run The
    Clash and Qualifying first, and the results should be self-consistent."""
    pending = fresh_daytona_session(101)

    result, pending = api.api_speedweeks_run_duel(pending, 1)
    if result is None:
        print("FAILED: api_speedweeks_run_duel returned None")
        return False

    if not pending.get("clash_done"):
        print("FAILED: running Duel 1 cold did not auto-simulate The Clash first.")
        return False
    if not pending.get("qualifying_done"):
        print("FAILED: running Duel 1 cold did not auto-simulate Qualifying first.")
        return False
    if not pending.get("duel1_done"):
        print("FAILED: Duel 1 itself did not actually run.")
        return False
    if pending.get("duel2_done"):
        print("FAILED: Duel 2 should NOT have been auto-run by requesting Duel 1.")
        return False

    print("Cascading auto-simulation verified: Duel 1 auto-ran The Clash + Qualifying first, and only those.")
    return True


def check_two_open_cars_transfer_per_duel():
    """Exactly 2 open (non-chartered) cars should transfer per Duel -- any
    additional open finishers should be marked DNQ (not transferred)."""
    pending = fresh_daytona_session(202)

    _, pending = api.api_speedweeks_run_duel(pending, 1)
    _, pending = api.api_speedweeks_run_duel(pending, 2)

    for duel_num in (1, 2):
        results = pending[f"duel{duel_num}_results"]
        open_results = [r for r in results if r["entry_status"] != "chartered" and r["transfer_status"] != "locked_front_row"]
        transferred = [r for r in open_results if r["transfer_status"] == "transferred"]
        dnq = [r for r in open_results if r["transfer_status"] == "dnq"]

        if len(transferred) != min(2, len(open_results)):
            print(
                f"FAILED: Duel {duel_num} transferred {len(transferred)} open car(s) "
                f"(expected {min(2, len(open_results))} of {len(open_results)} open entries)."
            )
            return False
        if len(transferred) + len(dnq) != len(open_results):
            print(f"FAILED: Duel {duel_num} open car(s) unaccounted for -- "
                  f"{len(open_results)} open, {len(transferred)} transferred, {len(dnq)} dnq.")
            return False

        # Chartered finishers (besides whoever is locked into the front row)
        # should never carry a transfer tag other than "chartered" -- this is
        # what the frontend uses to decide NOT to show a tag for them at all.
        bad_chartered = [
            r for r in results
            if r["entry_status"] == "chartered" and r["transfer_status"] not in ("chartered", "locked_front_row")
        ]
        if bad_chartered:
            print(f"FAILED: Duel {duel_num} has chartered car(s) with an unexpected transfer_status: {bad_chartered}")
            return False

    print("Transfer rule verified: exactly 2 open cars transfer per Duel, extras marked DNQ, chartered cars untagged.")
    return True


def check_full_grid_assembly():
    """The assembled Daytona 500 grid should be exactly 40 cars, with no
    duplicate drivers and no driver appearing in both the grid and the DNQ
    list."""
    pending = fresh_daytona_session(303)
    result, pending = api.api_speedweeks_starting_lineup(pending)
    if result is None:
        print("FAILED: api_speedweeks_starting_lineup returned None")
        return False

    lineup = result["starting_lineup"]
    dnqs = result["dnq_results"]
    names = [r["driver"] for r in lineup]

    if len(lineup) != engine.MAX_RACE_FIELD_SIZE:
        print(f"FAILED: starting lineup has {len(lineup)} cars, expected {engine.MAX_RACE_FIELD_SIZE}.")
        return False
    if len(set(names)) != len(names):
        print("FAILED: duplicate driver(s) in the assembled starting lineup.")
        return False
    overlap = set(names) & {r["driver"] for r in dnqs}
    if overlap:
        print(f"FAILED: driver(s) appear in both the grid and DNQ list: {overlap}")
        return False

    # Front row should be qualifying's top 2, in order -- except a front-row
    # car sent to the rear (Duel DNF, engine change, backup car, ...), which
    # must instead be in the group at the back of the grid.
    quali_result, pending = api.api_speedweeks_run_qualifying(pending)
    front_row_names = [r["driver"] for r in quali_result["qualifying_order"] if r["rank"] <= 2]
    to_rear = {r["driver"] for r in lineup if r.get("sent_to_rear")}
    rear_block = set(names[len(names) - len(to_rear):]) if to_rear else set()
    if to_rear != rear_block:
        print(f"FAILED: cars sent to the rear {sorted(to_rear)} are not all at the back of the grid.")
        return False
    expected_front = [n for n in front_row_names if n not in to_rear]
    if names[:len(expected_front)] != expected_front:
        print(f"FAILED: grid front row {names[:2]} does not match qualifying front row {front_row_names} "
              f"(sent to the rear: {sorted(to_rear & set(front_row_names))}).")
        return False

    print(f"Grid assembly verified: {len(lineup)}-car field, no duplicates, front row matches qualifying.")
    return True


def check_race_runs_on_assembled_grid():
    """The full pipeline should hand off cleanly to the existing run_race()
    with a real, complete race result."""
    pending = fresh_daytona_session(404)
    result, pending = api.api_speedweeks_run_race(pending)
    if result is None:
        print("FAILED: api_speedweeks_run_race returned None")
        return False
    if len(result.get("race_results", [])) != engine.MAX_RACE_FIELD_SIZE:
        print(f"FAILED: race_results has {len(result.get('race_results', []))} entries, expected {engine.MAX_RACE_FIELD_SIZE}.")
        return False
    if pending is not None:
        print("FAILED: pending session should be cleared after the race completes.")
        return False
    if engine.current_race != 1:
        print(f"FAILED: current_race should have advanced to 1, got {engine.current_race}.")
        return False

    print("Race handoff verified: Daytona 500 ran on the assembled grid via the unmodified run_race().")
    return True


def check_clash_field_2026_all_chartered_then_eligibility_after():
    """2026 (the league's first season, no prior-season history) should put
    every chartered car in the Clash. From 2027 onward, the real
    eligibility rules (previous season's pole winners, Chase field, active
    past Daytona 500 winners) should apply instead."""
    pending = fresh_daytona_session(505)
    result, pending = api.api_speedweeks_clash_field(pending)
    if result is None:
        print("FAILED: api_speedweeks_clash_field returned None for 2026.")
        return False

    chartered_count = sum(1 for e in engine.build_race_entry_list(pending) if e.get("entry_status") == "chartered")
    if len(result["entries"]) != chartered_count:
        print(f"FAILED: 2026 Clash field has {len(result['entries'])} cars, expected all {chartered_count} chartered cars.")
        return False
    if any(e["qualified_via"] != ["chartered"] for e in result["entries"]):
        print("FAILED: 2026 Clash field entries should all be qualified_via=['chartered'].")
        return False

    # Play out 2026 fully (Clash -> race -> rest of season -> silly season)
    # so 2027 has real prior-season history to build eligibility from.
    pending = None
    _, pending = api.api_race_weekend_entry_list(pending)
    _, pending = api.api_race_weekend_run_qualifying(pending)
    while engine.current_race < len(engine.schedule):
        _, pending = api.api_race_weekend_entry_list(pending)
        _, pending = api.api_race_weekend_run_qualifying(pending)
        _, pending = api.api_race_weekend_run_race(pending)
    api.api_run_silly_season()

    if engine.current_year != 2027:
        print(f"FAILED: expected to be in 2027 after silly season, got {engine.current_year}.")
        return False

    result2027, pending = api.api_speedweeks_clash_field(None)
    if result2027 is None:
        print("FAILED: api_speedweeks_clash_field returned None for 2027.")
        return False
    if any(e["qualified_via"] == ["chartered"] for e in result2027["entries"]):
        print("FAILED: 2027 Clash field should use eligibility rules, not the 2026 all-chartered fallback.")
        return False

    print(
        f"Clash eligibility verified: 2026 used all {chartered_count} chartered cars; "
        f"2027 used real eligibility rules ({len(result2027['entries'])} cars)."
    )
    return True


def check_bowman_zilisch_scripted_move():
    """Alex Bowman retires after 2027 and Connor Zilisch takes the Hendrick
    Motorsports #48 in 2028. Neither should move (be traded, re-signed
    elsewhere, or randomly retired) before then."""
    random.seed(808)
    s1 = state.new_state_dict({"start_year": 2026})  # these checks cover a league started in 2026
    state.load_state(s1)

    def team_seat(name):
        t, seat = engine.find_team_and_seat(name)
        return (t.get("name"), str(seat.get("number"))) if t else None

    if team_seat("Alex Bowman") != ("Hendrick Motorsports", "48"):
        print(f"FAILED: Alex Bowman should start at Hendrick Motorsports #48, got {team_seat('Alex Bowman')}.")
        return False
    if team_seat("Connor Zilisch") is None:
        print("FAILED: Connor Zilisch should be on a roster at game start.")
        return False

    def run_full_season():
        pending = None
        while engine.current_race < len(engine.schedule):
            if engine.current_race == 0:
                _, pending = api.api_speedweeks_run_race(pending)
            else:
                _, pending = api.api_race_weekend_entry_list(pending)
                _, pending = api.api_race_weekend_run_qualifying(pending)
                _, pending = api.api_race_weekend_run_race(pending)
        api.api_run_silly_season()

    run_full_season()  # 2026 -> 2027
    if team_seat("Alex Bowman") != ("Hendrick Motorsports", "48"):
        print(f"FAILED: Alex Bowman moved before his scripted 2027 retirement -- now at {team_seat('Alex Bowman')}.")
        return False
    if team_seat("Connor Zilisch") == ("Hendrick Motorsports", "48"):
        print("FAILED: Connor Zilisch moved to Hendrick #48 a year early.")
        return False

    run_full_season()  # 2027 -> 2028 (scripted move should fire here)
    if team_seat("Alex Bowman") is not None:
        print(f"FAILED: Alex Bowman should have retired after 2027, still found at {team_seat('Alex Bowman')}.")
        return False
    if team_seat("Connor Zilisch") != ("Hendrick Motorsports", "48"):
        print(f"FAILED: Connor Zilisch should be in Hendrick Motorsports #48 for 2028, got {team_seat('Connor Zilisch')}.")
        return False
    retired_record = next((d for d in engine.retired_drivers_history if d.get("name") == "Alex Bowman"), None)
    if not retired_record:
        print("FAILED: Alex Bowman should appear in the retired-drivers record.")
        return False

    print("Scripted move verified: Alex Bowman and Connor Zilisch both stayed put through 2026-2027, then Bowman retired and Zilisch took Hendrick #48 for 2028.")
    return True


def check_open_cars_split_evenly_between_duels():
    """Open (non-chartered) cars should be distributed as evenly as
    possible between Duel 1 and Duel 2 -- not just wherever their
    qualifying rank happens to land them."""
    pending = fresh_daytona_session(1010)
    _, pending = api.api_speedweeks_run_duel(pending, 1)
    _, pending = api.api_speedweeks_run_duel(pending, 2)

    duel1_open = sum(1 for r in pending["duel1_field"] if r.get("entry_status") != "chartered")
    duel2_open = sum(1 for r in pending["duel2_field"] if r.get("entry_status") != "chartered")
    total_open = duel1_open + duel2_open

    if abs(duel1_open - duel2_open) > 1:
        print(f"FAILED: open cars split {duel1_open} vs {duel2_open} between the Duels -- should differ by at most 1.")
        return False

    all_open_names = {r["driver"] for r in engine.build_race_entry_list(pending) if r.get("entry_status") != "chartered"}
    duel_open_names = {r["driver"] for r in pending["duel1_field"] + pending["duel2_field"] if r.get("entry_status") != "chartered"}
    if all_open_names != duel_open_names:
        print(f"FAILED: open car field mismatch -- entry list has {all_open_names}, Duels have {duel_open_names}.")
        return False

    print(f"Open car split verified: {duel1_open} in Duel 1, {duel2_open} in Duel 2 (of {total_open} total open cars).")
    return True


def check_status_endpoint_reflects_progress_without_rerunning():
    """api_speedweeks_status should report exactly what's been simulated so
    far, without itself simulating or re-simulating anything -- this is
    what lets the frontend restore its button state after navigating away
    and back without it looking like The Clash (or anything else) reset."""
    pending = fresh_daytona_session(1111)

    status0, pending = api.api_speedweeks_status(pending)
    if status0 is None or any(status0[k] for k in ("clash_done", "qualifying_done", "duel1_done", "duel2_done", "race_done")):
        print(f"FAILED: fresh week should report nothing done yet, got {status0}.")
        return False

    _, pending = api.api_speedweeks_run_clash(pending)
    clash_result_before = pending["clash_results"]
    status1, pending = api.api_speedweeks_status(pending)
    if not status1["clash_done"] or status1["qualifying_done"]:
        print(f"FAILED: status after Clash should show clash_done=True, qualifying_done=False, got {status1}.")
        return False
    if pending["clash_results"] != clash_result_before:
        print("FAILED: checking status re-simulated (or otherwise changed) the Clash result.")
        return False

    print("Status endpoint verified: reflects real progress and never re-simulates anything itself.")
    return True


def check_skip_ahead_runs_the_clash():
    """Skip Ahead should run The Clash too, not just Qualifying/Duels/Race
    -- it's part of Speedweeks and shouldn't be silently skipped just
    because nobody clicked through the interactive UI for it."""
    random.seed(1212)
    s1 = state.new_state_dict({"start_year": 2026})  # these checks cover a league started in 2026
    state.load_state(s1)

    if engine.clash_result_cache is not None:
        print("FAILED: clash_result_cache should be empty before Skip Ahead runs anything.")
        return False

    api.api_skip_ahead_races(1)

    if engine.current_race != 1:
        print(f"FAILED: Skip Ahead should have advanced past Daytona (race 0), current_race={engine.current_race}.")
        return False
    if engine.clash_result_cache is None or engine.clash_result_cache.get("year") != 2026:
        print(f"FAILED: Skip Ahead should have run The Clash, clash_result_cache={engine.clash_result_cache}.")
        return False

    print("Skip Ahead verified: The Clash ran automatically along with Qualifying/Duels/Race.")
    return True


def check_clash_and_duel_history():
    """Clash and Duel winners should be queryable via the history lookups
    both mid-week (before the 500 runs) and after -- and should still be
    there for past years after the season rolls over (archived, not lost
    when the pending race session gets discarded)."""
    pending = fresh_daytona_session(1414)
    _, pending = api.api_speedweeks_run_clash(pending)
    _, pending = api.api_speedweeks_run_duel(pending, 1)
    _, pending = api.api_speedweeks_run_duel(pending, 2)

    clash_rows = api.api_history_clash_winners()
    duel_rows = api.api_history_duel_winners()
    if not clash_rows or clash_rows[-1]["year"] != 2026 or not clash_rows[-1]["driver"]:
        print(f"FAILED: Clash winner not queryable mid-week, got {clash_rows}.")
        return False
    if not duel_rows or duel_rows[-1]["year"] != 2026 or not duel_rows[-1]["duel1_driver"] or not duel_rows[-1]["duel2_driver"]:
        print(f"FAILED: Duel winners not queryable mid-week, got {duel_rows}.")
        return False
    mid_week_clash_winner = clash_rows[-1]["driver"]
    mid_week_duel1_winner = duel_rows[-1]["duel1_driver"]

    _, pending = api.api_speedweeks_run_race(pending)
    clash_rows_after = api.api_history_clash_winners()
    duel_rows_after = api.api_history_duel_winners()
    if clash_rows_after[-1]["driver"] != mid_week_clash_winner:
        print(f"FAILED: Clash winner changed after the 500 completed ({mid_week_clash_winner} -> {clash_rows_after[-1]['driver']}).")
        return False
    if duel_rows_after[-1]["duel1_driver"] != mid_week_duel1_winner:
        print(f"FAILED: Duel 1 winner changed after the 500 completed ({mid_week_duel1_winner} -> {duel_rows_after[-1]['duel1_driver']}).")
        return False

    # Finish out the rest of 2026 and roll into 2027 -- the 2026 winners
    # should still be there, now served from the archived history dict
    # rather than the live current-year cache.
    while engine.current_race < len(engine.schedule):
        _, pending = api.api_race_weekend_entry_list(pending)
        _, pending = api.api_race_weekend_run_qualifying(pending)
        _, pending = api.api_race_weekend_run_race(pending)
    api.api_run_silly_season()
    if engine.current_year != 2027:
        print(f"FAILED: expected year 2027 after silly season, got {engine.current_year}.")
        return False
    if 2026 not in engine.clash_result_cache_history or 2026 not in engine.duel_result_cache_history:
        print("FAILED: 2026 Clash/Duel results were not archived into history at season rollover.")
        return False
    clash_rows_2027 = api.api_history_clash_winners()
    if not any(r["year"] == 2026 and r["driver"] == mid_week_clash_winner for r in clash_rows_2027):
        print(f"FAILED: 2026 Clash winner missing from history after rolling into 2027: {clash_rows_2027}.")
        return False

    print("Clash/Duel history verified: queryable mid-week, stable after the 500, and correctly archived into next season.")
    return True


def main():
    checks = [
        check_cascading_duel1_before_clash,
        check_two_open_cars_transfer_per_duel,
        check_full_grid_assembly,
        check_race_runs_on_assembled_grid,
        check_clash_field_2026_all_chartered_then_eligibility_after,
        check_bowman_zilisch_scripted_move,
        check_open_cars_split_evenly_between_duels,
        check_status_endpoint_reflects_progress_without_rerunning,
        check_skip_ahead_runs_the_clash,
        check_clash_and_duel_history,
    ]
    ok = True
    for check in checks:
        if not check():
            ok = False
    return ok


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
