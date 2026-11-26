# NManager Web Conversion — Phase 1 Plan (revised)

## Mode: League Spectator / Commissioner
No team creation, no player team, no upgrade shop in Phase 1. The user drops
straight into an existing Cup Series league (all AI teams/drivers) and watches
it play out season over season. This is well-supported by the existing code:
`is_user_team_data()` / `is_player` checks simply never match, and
`offseason()` / `silly_season()` already operate with no team argument.

## Project structure
nmanager/
  play.py                 <- ONE-CLICK LAUNCHER. Sets up venv + pip install +
                              npm install + npm run build (first run only),
                              then starts the single server and opens the browser.
  Play NManager (Mac).command    <- double-clickable wrapper for play.py
  Play NManager (Windows).bat     <- double-clickable wrapper for play.py
  backend/
    app/
      simulation/
        engine.py        <- game file adapted: input()/print() removed from
                              menu-layer functions, team-creation path skipped
      state.py            <- GameState wrapping the 50 mutable vars (now includes
                              `schedule`, since it's reassigned during offseason)
      db.py                <- SQLite save-slot storage
      main.py              <- FastAPI app + endpoints + serves frontend/dist/
                              as static files (single-server architecture --
                              see below)
    requirements.txt
  frontend/
    (React, muted Style-B look)
    dist/                <- built static output (npm run build), served
                              directly by the backend; not checked in, built
                              fresh by play.py on first run
  README.txt              <- step-by-step local run instructions

## IMPORTANT: single-server architecture (added after initial Phase 1 delivery)
The first Phase 1 delivery used two separate dev servers (FastAPI on :8000,
Vite dev server on :5173), requiring two terminal windows and real npm/pip
familiarity to start playing. This was too much friction for actually
playing the game, so it was collapsed into ONE process: the frontend is
built once into static files (frontend/dist/), and backend/app/main.py
serves those files directly alongside the API. play.py automates the whole
first-run setup (venv, pip install, npm install, npm run build) and ongoing
launches (just starts uvicorn and opens the browser), wrapped in
double-clickable .command/.bat files so no terminal is required at all.

The frontend's API client (frontend/src/api/client.js) uses a relative
BASE_URL ('') instead of an absolute http://localhost:8000, since
frontend and backend are now always same-origin in the normal "play the
game" path. The two-server dev workflow (npm run dev against the backend
directly) still works for active frontend development -- see README.txt's
appendix -- since CORS is still left open for that case.

Any future phase that adds new frontend pages/components needs a fresh
`npm run build` for the static bundle to reflect them; play.py detects
this automatically by comparing file modification times between
frontend/src/ and frontend/dist/index.html.

## Phase 1 endpoints
  POST /api/new-league         -> initializes league (drivers/teams/schedule seeded), year 2026
  GET  /api/menu-state          -> current year, race index, season progress
  GET  /api/teams-drivers-ratings
  GET  /api/race-weekend         -> next race info
  POST /api/race-weekend/run     -> run qualifying + race for full field, return results
  GET  /api/standings
  GET  /api/schedule
  GET  /api/offseason-menu       -> available once season is complete
  POST /api/silly-season/run     -> runs full silly season, returns season recap + events
  POST /api/start-next-season
  GET  /api/history/driver/{name}
  GET  /api/history/standings/{year}
  GET  /api/history/race-winner          (by year or track)
  GET  /api/history/season-recap/{year}
  GET  /api/history/series                (series-wide records)
  GET  /api/history/misc-stats
  GET  /api/history/team/{name}
  POST /api/save                {slot_name}
  GET  /api/saves
  POST /api/load                {slot_name}

## Deferred to a later phase
  Team creation, Upgrade Shop, player-team protections, NASCAR News feed.

## Phase 2 addendum: Skip Ahead (completed)
Added /api/skip-ahead/races and /api/skip-ahead/years, reusing
api_run_silly_season() as the season-boundary building block so a
multi-race or multi-year skip produces identical state to clicking
through every race/offseason manually. Frontend page follows the
approved "Mockup B" design: end-of-run summary (not a per-race log),
with a CHAMPIONS list showing every season completed during the skip,
newest first. Year skips capped at 100 (api.MAX_SKIP_YEARS), matching
the original CLI's Skip Way Ahead cap.

## Phase 2 addendum 2: Offseason Moves ordering + NASCAR News (completed)
- Offseason Moves category grouping/ordering was duplicated (and
  inconsistently ordered, since it relied on JS object insertion order)
  between OffseasonPage.jsx and history/SeasonRecapLookup.jsx. Extracted
  to frontend/src/offseasonEvents.js as a single source of truth: fixed
  display order Charter Market -> Manufacturer News -> Retirements ->
  Free Agency -> Signings -> Contract Extensions, with "move" (driver
  movement) merged into "Signings". Verified against every
  record_offseason_event() call site in engine.py for the complete,
  accurate category list (including "ownership", which wasn't labeled
  before).
- NASCAR News: added api_nascar_news() (mirrors view_nascar_news()'s
  caching by year/race_index) and GET /api/nascar-news. Shown in a small
  box on the main Menu page, alongside new truncated Standings (top 5)
  and Schedule (window centered on the next race) boxes.

## Phase 2 addendum 4: Universal name click-through + column reorder (completed)
Three requests, the first being a full app-wide audit rather than a small
addition:

1. DRIVER/TEAM CLICK-THROUGH EVERYWHERE. Built TeamCardModal.jsx (mirrors
   the existing DriverCardModal.jsx) backed by the existing
   GET /api/history/team/{name} endpoint, with one backend fix:
   api_team_lookup() now tries an EXACT case-insensitive name match first
   before falling back to substring search, since click-through always
   passes a real name verbatim and substring matching isn't safe to rely
   on as team rosters change during silly season (verified there's no
   current collision, but didn't want to depend on that holding forever).

   Built useNameCardModals.jsx, a shared hook every page now uses instead
   of ad-hoc useState pairs -- manages which popup (driver or team) is
   open, and wires bidirectional navigation (clicking a driver inside an
   open team card, or a team inside an open driver card, switches the
   popup rather than stacking them).

   Audited every page that displays a driver or team name and added
   click-through: Standings, Teams/Drivers/Ratings (all 5 sub-tabs),
   Race Weekend (entry list, starting lineup, DNQs, results, full
   results), Schedule (main table's winner + race detail), Skip Ahead
   (champions list, current leader, recent winners), Offseason (season
   recap stat-strip + free-text move descriptions), and every History
   sub-tab (Driver Lookup, Team Lookup, Race Winner Lookup, Season Recap,
   Series History, Misc. Stats' all 9 categories).

   Found and fixed a real architectural gap along the way: several
   endpoints (api_schedule, api_race_winner_lookup_by_year/by_track, the
   Skip Ahead summary's recent_winners) only exposed a pre-formatted
   "#35 Riley Herbst" display string (via engine.format_saved_winner),
   not the raw driver name needed for lookup. Added a parallel
   `winner_name` field to each rather than replacing the formatted
   string, and extended DriverNameLink to accept optional `children` so
   the original formatted text still displays while linking by the raw
   name underneath.

   For free-text cases (offseason move descriptions, charter transfer
   descriptions) that aren't already covered by known_driver_names on
   their parent response, added a standalone GET /api/known-driver-names
   endpoint (api_known_driver_names()) so any view can fetch the name
   list for HighlightedText matching independently.

   CSS note: DriverNameLink/TeamNameLink's default style (white,
   underlined) clashes with .stat-strip .value's gold pixel-font styling
   when nested inside a stat box (e.g. Offseason's CHAMPION stat). Added
   a `.stat-strip .value .driver-name-link` CSS rule so links in that
   context inherit the stat styling instead of needing inline overrides
   scattered through every component -- removed an earlier ad-hoc inline
   style that predated this rule.

   Click-inside-a-clickable-row conflicts: Schedule's main table and
   Series History's year table both already open a detail view on row
   click, so making a driver/team name inside those rows independently
   clickable needed e.target/e.stopPropagation() to avoid double-firing
   both handlers -- verified by reasoning through the event bubbling, not
   just assumed.

2. "VIEW NEXT RACE" moved to the top of the post-race results screen in
   RaceWeekendPage.jsx, so it's visible without scrolling past results,
   the recap, and (if applicable) the season-complete box.

3. COLUMN REORDER to [#] [Name] [Pts] [AVG] [Starts] [Wins] [T5] [T10]
   [Pos] (only including whichever of these columns a given table
   actually has) across every table that showed any of them: Standings,
   Race Weekend's starting lineup/results/full-results, Schedule's race
   detail, Skip Ahead is prose not a table (already correct), Driver
   Lookup's year-by-year table, Team Lookup's driver-history table, and
   Series History's year-standings detail. AVG only exists on the main
   Standings page currently (no other table has it).

## Phase 2 addendum 3: Race Weekend rework, driver cards, History reorg (completed)
Large batch covering 7 requested items:

1. RACE WEEKEND 3-STEP FLOW. Previously one "Run Qualifying + Race" button
   that did everything in a single request. Now three explicit steps
   (View Entry List / Run Qualifying -> relabels to "Starting Lineup" once
   done, showing DNQs / Run Race), matching the original CLI's
   race_weekend_menu() structure. This required a real architectural
   addition: the in-progress race `session` dict (previously a local
   variable inside one Python call) now persists across separate HTTP
   requests as `pending_race_session`, stored alongside CURRENT_STATE in
   main.py and round-tripped through state.serialize_for_json /
   deserialize_from_json like everything else -- confirmed this works
   with ZERO special-casing needed in those functions, since they already
   operate generically on the whole state dict passed in.

   Per explicit request, this session SURVIVES save/load: if you save
   mid-race-weekend (e.g. after qualifying, before running the race) and
   reload later, the race uses the exact same qualifying results rather
   than re-rolling them. This is the single most-tested piece of this
   batch -- see tests/verify_state_roundtrip.py's
   check_mid_race_weekend_save_load(), which is now a permanent part of
   the regression suite and specifically asserts the pole sitter doesn't
   change across a save/load round-trip.

   state.py note: pending_race_session is explicitly NOT one of the 50
   engine.py STATE_VARS (it isn't an engine.py global -- the original CLI
   held it as a local variable). It's handled by state.py's
   PENDING_RACE_SESSION_KEY constant and documented thoroughly in the
   module docstring so this distinction doesn't get lost later.

   api_run_race_weekend() (the old single-shot function) was REMOVED,
   replaced by api_race_weekend_entry_list() / api_race_weekend_run_qualifying()
   / api_race_weekend_run_race(), backed by api_get_or_create_pending_session()
   which discards a stale pending session if current_race has moved past
   it (e.g. because Skip Ahead ran in the meantime) -- verified directly.

2. "VIEW FULL RESULTS" button added to the post-race results screen,
   reusing the existing /api/schedule/{race_index} endpoint (no backend
   change needed -- api_race_result_detail already returns the complete
   results list, this was previously only surfaced via the Schedule page).

3. DRIVER CARD POPUP. New components/DriverCardModal.jsx (the popup) and
   components/HighlightedText.jsx (wraps known driver names inside free
   text in clickable spans, word-boundary-safe, longest-name-first to
   avoid partial-match issues). Wired into: Standings page (driver column),
   Schedule page's race detail (driver column), Offseason page's move
   descriptions, and History > Season Recap's move descriptions. For the
   free-text cases, api_run_silly_season() and api_season_recap_lookup()
   now also return `known_driver_names` (every active/prospect/retired/
   historical driver name, ~90-100 entries, trivial payload size) so the
   frontend can text-match. Verified the regex matching directly against
   real generated offseason event text -- correctly handles multi-word
   names, names with periods (J.J. Yeley), and two-driver sentences, with
   zero false positives across a real test run.

   Bug fix found and fixed along the way: api_driver_lookup() previously
   gated on engine.get_driver_data() (active drivers only), silently
   breaking lookup for any retired driver even though search already
   correctly found them. Fixed to check the same three sources
   api_search_drivers_for_lookup() already searches (active, retired,
   driver_yearly_stats/career_stats). Verified against a real retired
   driver from a 15-simulated-year game.

   Investigated whether Team Lookup had the same bug -- it did NOT;
   api_team_lookup()'s fallback to team_history already correctly finds
   closed/merged teams. Verified by manually forcing a team removal from
   engine.teams after a real completed season and confirming lookup still
   works, marking is_active: False.

4. SCHEDULE PAGE full results: removed the `.slice(0, 15)` cap on the
   race detail view inside SchedulePage.jsx -- now shows the complete
   finishing order, not just the top 15.

5. HISTORY TAB ORDER: Series History is now first (was last).

6. STANDINGS LOOKUP folded into Series History: removed the standalone
   "Standings Lookup" tab and history/StandingsLookup.jsx entirely.
   Series History's year rows are now clickable (.clickable-row, same
   pattern as Schedule's race rows), opening an inline YearStandingsDetail
   panel that calls the same GET /api/history/standings/{year} endpoint
   the old tab used -- no backend change needed here, just a new frontend
   entry point.

7. RETIRED/INACTIVE DRIVERS AND TEAMS continuing to show up in lookup:
   covered by item 3's driver lookup bug fix above. Team lookup was
   already correct (verified, not assumed).

## Phase 2 addendum 5: Race Wins under Accomplishments (completed)
Added a "RACE WINS (N)" sub-section directly under Accomplishments in both
DriverCardModal.jsx (the popup) and history/DriverLookup.jsx (the full
page), listing every race win with year + race name.

Found and fixed a real data gap along the way: engine.get_driver_career_race_wins()
only reads race_winner_history, which is populated once a season fully
completes (save_completed_season_history()) -- so mid-season, a driver's
wins-so-far this year were silently missing from their win list. Fixed by
having api_driver_lookup() supplement the historical list with wins pulled
live from race_history (which updates race-by-race) whenever the current
year isn't yet in race_winner_history, guarded so it can't double-count if
ever called in a state where both happen to cover the same year. Also
added the missing race_name field to get_driver_career_race_wins()'s
output (it had track but not the full race name). Verified against a real
mid-season winner (wins correctly appear immediately, not just at
season's end) and a mixed multi-year case (historical + in-progress-season
wins combine with no duplicates, correct chronological order).

## Phase 2 addendum 6: Year-by-year stats -- Starts column + reorder (completed)
Added a Starts column and reordered the year-by-year stats table in both
DriverCardModal.jsx and history/DriverLookup.jsx to
[Points] [Starts] [Wins] [Top5] [Top10] [AVG] [Pos] (Year/Team/# kept as
leading identifying columns before the stats). No backend changes needed --
driver_yearly_stats already stores both `starts` and `avg_finish` per year;
this was purely a frontend display gap. avg_finish formatted to one
decimal place with a "--" fallback, matching format_avg_finish()'s
existing convention on the main Standings page.

## Phase 2 addendum 7: Pos column placement correction (completed)
The addendum 4 column reorder moved Pos to the end everywhere, including
leaderboard-style tables (Standings, race results, starting lineups, full
results, Series History's year standings, Menu's mini-standings) where
that reads wrong -- a real leaderboard always leads with position. Fixed
to put Pos back at the FRONT in every leaderboard/results context, while
correctly leaving it at the END only in the two genuine year-by-year
driver-career-history tables (DriverCardModal.jsx, history/DriverLookup.jsx),
where each row is one season's outcome rather than a ranked list. Confirmed
the final placement of every Pos column in the codebase via grep before
packaging, rather than relying on memory of which tables were touched.

## Phase 2 addendum 8: Unified post-race summary view (completed)
Schedule and Race Winner Lookup previously showed past races as a flat
full-results table with no recap text at all -- the request was to make
them open the same way the post-race screen in Race Weekend does:
truncated top-10 + the recap article first, with a "View Full Results"
button. Backend already stored the recap (`article`) on every saved race
result (build_saved_race_result), so this was mostly a frontend change --
extracted a new shared components/RaceResultSummary.jsx (truncated top-10,
article, toggle to full results) used by both SchedulePage and
RaceWinnerLookup instead of each having its own ad-hoc results table.

Found and fixed a real backend gap while wiring up Race Winner Lookup's
by-track results specifically: those can span many different past
seasons, but the existing GET /api/schedule/{race_index}
(api_race_result_detail) only ever reads engine.race_history, which is
the CURRENT in-progress season only (it resets every offseason). Added
api_race_result_detail_by_year(year, race_index) and
GET /api/history/race-result/{year}/{race_index}, which reads from
engine.race_winner_history[year] for any completed season (that dict
keeps a full copy of each season's race_history, including the article,
at the moment it completed -- confirmed by reading the
save_completed_season_history() assignment), falling back to the live
race_history if the requested year is the current one (not yet in
race_winner_history). RaceResultSummary takes an optional `year` prop to
use this endpoint; SchedulePage doesn't need it (current season only,
confirmed by reading api_schedule()'s implementation), Race Winner
Lookup's by-year and by-track tables both pass it. Verified against a
real completed season, the current in-progress season, and a nonexistent
future year (correctly returns nothing) through the exact request-handler
pattern before packaging.

## Phase 2 addendum 9: Schedule changes in recap + points everywhere (completed)
Two requests:

1. SCHEDULE CHANGES IN RECAP. Added a "[next year] SCHEDULE CHANGES" box to
   both OffseasonPage.jsx (the live post-silly-season screen) and
   history/SeasonRecapLookup.jsx (historical lookups), listing each change
   description. No backend change needed -- engine.build_season_recap()
   already included schedule_changes (sourced from
   schedule_change_history, one of the 50 tracked state vars) and
   api_run_silly_season()/api_season_recap_lookup() already passed the
   full recap dict through unmodified. Important nuance confirmed by
   reading apply_offseason_schedule_changes()'s call site: the changes
   recorded for a given completed year describe the UPCOMING season's
   schedule, not that year's own -- so the UI labels this with the new/
   next year (result.new_year on the live page, year+1 on the lookup
   page), not the year just completed.

2. POINTS EARNED EVERYWHERE RESULTS ARE LISTED. Found a real gap:
   engine.build_saved_race_result() (used by every HISTORICAL results
   view -- Schedule, Race Winner Lookup, Race Weekend's "View Full
   Results") never carried race_points forward into its saved per-driver
   result dicts, even though run_race() computes and stores it on the
   source entry. Added race_points to that function's output (mirrors the
   race_name fix from the Race Wins addendum -- same class of "engine
   computes it but the saved/serialized shape drops it" bug). Added a Pts
   column to components/RaceResultSummary.jsx.

   Also found and fixed real duplication while doing this: RaceWeekendPage.jsx
   had its own separate FullResultsScreen component (built before
   RaceResultSummary existed) that was never consolidated when
   RaceResultSummary was introduced for Schedule/Race Winner Lookup --
   removed it and pointed Race Weekend's "View Full Results" button at the
   shared component instead, so there's one historical-results view across
   the whole app, not two that could drift apart again. RaceWeekendPage's
   own RaceResultsView (the live, just-finished-a-race summary, which
   already had Pts) stays separate on purpose -- it consumes a genuinely
   different backend shape (_session_to_dict, not build_saved_race_result)
   and has flow-specific UI (VIEW NEXT RACE, season-complete handling)
   that doesn't belong in the shared historical component.

## Phase 2 addendum 10: Career-ending injury bug (completed)
Real, severe bug, not a missing feature: retire_driver_due_to_career_ending_injury()
called add_retired_driver_record(driver, ...) where `driver` was an
undefined-looking reference that actually resolved to a STRAY MODULE-LEVEL
GLOBAL (Python loop variables leak out of for-loops, and a top-level
`for driver in drivers: ...` loop at module load time -- initializing
season_stats/career_stats -- left `driver` permanently bound to
drivers[-1] as a module attribute). This meant a career-ending injury
silently retired whatever driver happened to be last in that loop (e.g.
"Jimmie Johnson"), NOT the actually-injured driver, while the real
injured driver's data was never properly recorded as retired. Confirmed
by directly inspecting engine.driver as a real, accessible module
attribute, then reproducing the exact wrong-driver-retired behavior
before fixing. Fixed to use driver_data (the correct driver's dict,
already fetched at the top of the function).

Two more bugs surfaced investigating the full reported symptom (season
stats/standings disappearing for the injured driver):
- api_standings() required `driver in get_active_driver_names()`, which
  only includes drivers currently holding a team seat. A driver retired
  mid-season (career-ending injury, or any other reason) is correctly
  removed from their seat, so this incorrectly hid them from the CURRENT
  season's standings even though they genuinely raced and earned those
  points. Fixed by dropping that condition -- `season_stats starts > 0`
  alone is the right test for "should appear in this season's standings,"
  independent of current roster status. Verified no fresh-league driver
  has starts=0 with nonzero standings points before relying on this.
- get_driver_team_name()/get_driver_number() had no fallback for a
  retired-mid-season driver, so they showed as "Free Agent"/"??" in
  standings instead of the real team/number they raced under all season.
  Fixed by capturing last_team/last_number on the retired-driver record
  at the moment of retirement (before remove_driver_from_all_teams()
  wipes the seat), with both lookup functions falling back to it.

Checked every other add_retired_driver_record() call site (3 others) for
the same undefined-variable pattern -- all were correctly scoped local
variables/loop variables, confirmed by reading each function's full body;
this bug was isolated to the one career-ending-injury path. Also
confirmed the normal end-of-season retirement paths (which DO clear
standings/season_stats/career_stats via .pop()) are correct as-is, since
they only run after that season's data is already preserved into
standings_history/driver_yearly_stats -- the bug was specific to the
mid-season case, where the season isn't over and that data needs to stay
live and visible.

Verified the complete fix against a REAL organically-occurring
career-ending injury (not a forced/manual test) found by running seeded
games until one happened -- confirmed the correct driver was retired,
remained visible in current standings with accurate stats, and was
findable via driver lookup.

## Phase 2 addendum 11: Career-ending injury fix, round 2 -- the first pass was incomplete (completed)
The user reported the previous fix (addendum 10) did not actually resolve
any of the three symptoms. They were right. Root-caused all three
properly this time by reproducing through the REAL API path (api_standings,
api_driver_lookup, etc.) the frontend actually calls, not just by calling
engine functions directly in isolation -- that distinction is exactly what
caused the previous pass to miss the real bugs:

1. STANDINGS STILL MISSING FOR THE INJURY SEASON. The addendum 10 fix to
   api_standings() (the LIVE endpoint) was real and correct, but missed
   that the exact same `driver in get_active_driver_names()` bug also
   exists in engine.save_completed_season_history() -- the function that
   writes the PERMANENT historical record (standings_history,
   driver_yearly_stats) once a season ends. So the driver would correctly
   show in standings WHILE the season was in progress, then vanish again
   the moment the season completed and got saved to history. Fixed at the
   actual source this time, with the same reasoning as the live-endpoint
   fix: `season_stats starts > 0` alone is the right test, independent of
   roster status.

2. EMPTY YEARLY_STATS ON THE DRIVER PAGE. This was never actually touched
   in the first pass -- addendum 10 only verified career_totals (which
   happened to look right because career_stats updates live, independent
   of the active-roster bug) and never checked yearly_stats, which is
   built inside the SAME filtered loop as standings_history in
   save_completed_season_history(). Fixed by the same change as #1 above
   (one root cause, both symptoms).

3. NO SUBSTITUTE EVER ASSIGNED. This was a real, separate gap that simply
   didn't exist as logic anywhere -- a career-ending injury immediately
   blanks the seat (remove_driver_from_all_teams), but nothing ever finds
   a replacement for that now-empty seat or records one in injury_history;
   the temporary-injury substitute system (find_replacement_driver_for_injured_seat)
   only runs for drivers still marked is_driver_injured(), which a fully
   retired driver no longer is. Added find_permanent_replacement_for_retired_driver()
   (same candidate priority as the temp-injury system: teammate's open
   car -> team prospect -> free agent -> NEW final tier: any eligible
   prospect league-wide), called immediately at the moment of retirement
   (before the seat is cleared, so team/seat context is still known), with
   the chosen replacement actually seated and recorded via the existing
   record_injury_substitute_for_history() helper. Required changing the
   injury_history entry's initial "substitute" value from "N/A" to "TBD"
   so that helper's matching condition (substitute in [None, "", "TBD"])
   actually fires.

   Found and fixed a knock-on bug while testing this: the very first real
   reproduction hit a scenario with zero free agents and zero team-matched
   prospects available at that exact moment, so even the new replacement
   search came up empty -- and the existing race-entry-list builder only
   ever attempts to fill a blank OPEN seat (is_open_seat), never a blank
   CHARTERED one, since chartered seats are never expected to go empty
   under normal silly-season-driven gameplay. Without a fix, a worst-case
   "nobody available" career-ending injury would leave that car silently,
   permanently absent from every future race. Hardened build_race_entry_list()
   to also attempt filling a blank chartered seat via the existing
   sign_driver_to_open_seat() (confirmed safe to call on a chartered seat
   by reading its full body -- it only branches on the open_full_time
   flag, which is simply absent/falsy on a chartered seat, no different
   from any other non-full-time-open seat it already handles correctly).

Verified all three together, in sequence, through the real simulation
pipeline: live mid-season standings, the substitute correctly recorded
in injury_history with team/number, the season's standings_history entry
surviving past the season ending, and yearly_stats correctly populated on
the driver's page -- using an organically-occurring career-ending injury
found by running real seeded games, not a manually forced scenario.
Additionally stress-tested the replacement-search fallback chain directly
(forcing empty free-agent and team-prospect pools to hit the any-prospect
tier; forcing a fully empty candidate pool everywhere to confirm the
true last-resort case doesn't crash, just leaves the seat for the
hardened entry-list builder to pick up next race weekend).

## Phase 2 addendum 12: Career-veteran "prospects" bug (completed)
Reproduced and root-caused, rather than guessing: dumped the fresh-league
prospect pool's ages directly (sorted) and found the STATIC SEED DATA
itself already contains the bug -- 17 of 49 seed prospects (35%) are age
25-40, several with real pre-2026 Cup career stats already wired in via
get_pre_2026_cup_stats() (e.g. Justin Allgaier age 40 with 83 real
career starts, Justin Haley age 27 with 180 starts and a win, Harrison
Burton age 25 with 109 starts and a win) -- these are real NASCAR
veterans mislabeled as untested "prospects" from the moment a new league
is created, exactly matching both halves of the reported symptom
(too-old, and has real multi-year Cup history).

Two precise causes, both fixed:

1. OFF-BY-ONE: graduate_prospects_to_free_agents_age_25() used `> 25`
   (kept exactly-25-year-olds as prospects forever), inconsistent with
   should_return_driver_to_prospects() elsewhere in the same file, which
   already uses `>= 25` as the prospect-eligibility cutoff. Fixed to
   `>= 25` for consistency with the rest of the codebase and with what
   the user described ("<25").

2. TIMING: that same cleanup function (and its sibling,
   retire_unsigned_prospects_age_30(), an explicitly-documented "legacy
   safety net for old saves with age-30 prospects still in the prospect
   pool") only ever ran once per OFFSEASON -- meaning the static seed
   data's pre-existing veteran entries sat completely untouched and
   fully eligible for every promotion path (none of which check a
   MAXIMUM age -- can_driver_sign_cup_seat()/is_driver_eligible_for_cup_relief()
   only enforce a MINIMUM age) for the entire first season of any new
   league. Fixed in state.new_state_dict() (not by hand-editing the seed
   data, which would only fix the symptom for the specific named
   entries and not the underlying timing gap, and would risk drifting
   out of sync with the engine's own logic later): load the draft state
   into engine.py just long enough to call the same two
   already-tested cleanup functions, then read the corrected result back
   out via dump_state(). Confirmed this doesn't leave any stray state
   behind (current_offseason_events, which retire_unsigned_prospects_age_30
   touches via record_offseason_event, gets unconditionally reset to []
   at the start of every real offseason() call, so nothing leaks into
   the first real silly season's recap).

Verified: fresh-league prospect pool now spans ages 11-24 only (was
11-40); all 17 veteran entries correctly landed in BOTH drivers and
free_agents with their real pre-2026 career stats intact (so they're
properly signable as experienced free agents, not lost); a full 10-year
simulation produced zero "promotes prospect" events naming anyone age
25+ or with more than 5 real career starts; the age<25 invariant holds
after every single offseason across that same 10-year run, not just at
game start (confirming the off-by-one fix handles organically-aging
prospects correctly too, not just the initial seed cleanup); and the
full save/load JSON round-trip works correctly with the larger
driver/free-agent population this produces.

## Phase 3: Team Creation + Upgrade Shop (completed)
The last deferred Phase 1 item: owning a real team instead of pure
spectator mode. Read engine.py's original create_team()/upgrade_shop()/
buy_user_charter() in full before building anything -- confirmed the
is_player/is_user_team_data protections audited in Phase 1 (29 + 33
reference sites) were already fully built and correct, just dormant
since no driver ever had is_player=True. This phase activates them
rather than building new protection logic.

DESIGN DECISIONS (confirmed with the user before building):
- Team creation flow matches the original exactly: team name, car number,
  driver name; $500,000 budget; car rating 70; OPEN (uncharted) entry --
  not guaranteed a starting spot until a $50,000,000 charter is bought.
- Departure from the original: the player CAN recreate their team
  mid-league (the original only ever calls create_team() once, inside
  main()). Old driver becomes a free agent (not deleted -- stays in the
  league as an AI-controlled signing candidate); old team's seat opens up
  for the AI to staff normally going forward (team itself isn't deleted,
  it's just no longer the player's). New team always starts at the same
  fresh defaults ($500,000 / rating 70), no carryover from the old team.

BACKEND: api_create_team() / api_recreate_team() / api_team_status() /
api_upgrade_shop_status() / api_buy_upgrade() / api_buy_charter() in
api_adapters.py, reusing engine.py's exact numbers (budget, rating gains,
charter cost from the existing USER_CHARTER_PURCHASE_COST constant) and
exact mechanics (drivers.append/teams.append/initialize_extra_cars,
ensure_driver_records for proper season_stats/career_stats setup --
chosen over hand-copying main()'s leaner inline dict since it also
handles finish_total/avg_finish_starts that downstream formatting code
expects). Car number collision checking via api_team_number_taken(),
exposed as its own endpoint so the frontend can validate live as the
user types. 8 new endpoints in main.py under "Player team" section.

Real bug found and fixed while integration-testing (not assumed-working
from the Phase 1 fix): run_race()'s prize-money-crediting line checks
session.get("team") and result["driver"] == session["team"]["driver"] --
but BOTH places that build a race session (api_get_or_create_pending_session
for the real race-weekend flow, and _run_one_race_quietly for Skip Ahead)
hardcoded create_race_session(track, None), since at the time those were
written (Phase 1) no player team could exist. This silently meant prize
money would NEVER be credited even after team creation existed. Fixed
both call sites to pass engine.team instead of None; confirmed spectator
mode (engine.team genuinely None) is unaffected since that's the same
value being passed either way. Verified a player correctly earning
$47,500 for a 23rd-place finish (matching the real prize_money table
exactly), and Skip Ahead also correctly crediting money across multiple
races.

Verified together end-to-end through the real request-handler pattern:
team creation -> race weekend (qualify/DNQ both occur realistically for
an uncharted car, confirmed via the existing FULL_TIME_OPEN_SEAT_CAR_RATING_PENALTY
mechanic, not a bug) -> upgrade purchases (engine/aero/headquarters, with
insufficient-funds correctly rejected) -> charter purchase -> full season
-> silly season (player team and driver fully protected from AI roster
logic across 3 simulated years, confirmed via is_player) -> save -> load
-> team recreation (old driver correctly becomes a free agent, old seat
correctly opens for the AI, new team starts at fresh defaults) -> full
JSON save/load round-trip with an active player team.

FRONTEND: My Team page (creation form with live car-number-availability
checking, status view, recreate flow with a clear warning about what
happens to the old team/driver) and Upgrade Shop page (current status,
the 3 car upgrades with cost/gain shown from the backend rather than
hardcoded, charter purchase). Added to nav, plus a budget/team badge in
the header (shown only once a team exists) and a "create your team"
prompt on the Menu page for spectator-mode users.

## Phase 3 addendum: Header/Menu budget staleness + season points fund payout (completed)
Two requests:

1. STALE BUDGET ON MENU/HEADER. Traced the actual data flow before
   patching anything -- every individual action handler (Race Weekend,
   Skip Ahead, Upgrade Shop purchases) WAS already correctly calling
   refreshTeamStatus() after changing the budget, and Layout.jsx/MenuPage.jsx
   both correctly read teamStatus from the same shared GameContext. The
   real gap: GameContext only ever fetches menuState/teamStatus ONCE, on
   initial app mount (App.jsx's checkActiveLeague() effect had an empty-ish
   dependency array). So the budget shown on Menu/header was only ever as
   fresh as the last action that happened to explicitly call
   refreshTeamStatus() -- any navigation in between showed stale data,
   while UpgradeShopPage looked perpetually correct only because IT
   happens to run its own independent fetch on every mount (a separate,
   parallel data path from the shared context, not itself buggy, just
   inconsistent with how Menu/header get their data). Fixed systemically
   rather than chasing every handler: App.jsx now re-fetches
   menuState/teamStatus via a useLocation()-keyed effect on every route
   change, so navigating to ANY page re-syncs the shared context with
   whatever the backend actually has, independent of whether the specific
   action that changed it remembered to call refreshTeamStatus() itself.
   Also added the (previously missing) refreshTeamStatus() call to
   OffseasonPage's silly-season handler for immediacy, since the points
   fund payout (see below) changes the budget there too.

2. LARGER END-OF-SEASON PAYOUT BY POINTS POSITION. Investigated before
   building anything new -- engine.py already has a complete, correct
   implementation: SEASON_POINTS_FUND (a realistic 40-position payout
   table, $10M for the championship down to a $150,000 floor),
   get_season_points_fund_payout(position), and
   pay_player_season_points_fund(team, completed_year), which is already
   CALLED inside api_run_silly_season() and already returns
   player_season_payout in that endpoint's response. None of this was
   ever surfaced on the frontend, so the payout was happening (budget
   changing correctly) with no visible explanation -- indistinguishable
   from the staleness bug above unless you went looking at Upgrade Shop
   specifically. Verified the backend logic directly: correct payout
   amount for a real 37th-place finish, $10M for a forced championship
   case, and correctly NO payout for a team that started zero races that
   season (mirrors run_race()'s prize-money pattern intentionally, per
   the function's own docstring). Added a "YOUR SEASON POINTS FUND" box
   to OffseasonPage's post-silly-season results screen, showing position/
   points/payout in plain language. Added a small ordinal() formatting
   helper (frontend/src/format.js, handles the 11th/12th/13th exception
   correctly) for the "you finished Nth" phrasing, reusable elsewhere
   later. Not surfaced in historical Season Recap lookups -- the payout
   itself isn't persisted anywhere past the moment it's paid (by design;
   would be separate scope to add a permanent historical record of it).

## Phase 3 addendum 2: Upgrade cost rebalance + Upgrade Driver + critical prize-money bug (completed)
Started from the user's own uploaded copy (NMAlpha-0.0.6.9), which had
hand-edited engine.py's CLI upgrade_shop() function's display text and
cost constants directly. Diffed against the working copy before doing
anything and found those edits had ZERO effect on the actual running web
app: api_adapters.py's UPGRADE_OPTIONS dict (what the real API/frontend
serve) is a completely separate, hardcoded table that was never touched.
Worth remembering for next time: engine.py's original CLI functions
(create_team/upgrade_shop/etc.) are dead code in this app -- only ever
reused for the data/logic they call into, never executed directly -- so
hand-edits there don't reach the player.

1. UPGRADE COST REBALANCE. Directly simulated several full uncharted-team
   seasons to ground the rebalance in real numbers rather than guessing:
   confirmed ~$1.0-1.15M total prize money per realistic season, only
   ~$295-450k earned by the literal halfway point of the regular season.
   User wanted a meaningful upgrade affordable within the first HALF
   season specifically (not just "more affordable than before"). Designed
   a new cost table anchored to that ($450k Aero, $1.25M Engine, $3.7M
   Headquarters -- down from $1M/$2.75M/$9M), preserving the original's
   per-rating-point efficiency curve (bigger upgrades cost slightly less
   per point, rewarding saving toward them) rather than just scaling every
   price down by the same flat factor. Charter cost kept at the user's own
   $30M figure (down from $50M) -- confirmed via simulation that even $30M
   remains a genuine multi-season goal, not trivial, satisfying "not too
   easy." Synced engine.py's now-dead-but-still-readable upgrade_shop()
   display text to match, for future-maintenance consistency even though
   it's never executed.

2. UPGRADE DRIVER (new feature). Read run_qualifying()/run_race() directly
   to confirm exactly which driver stats affect race outcomes before
   designing anything: "skill" (full weight, every race), the 4 track-type
   categories (track-dependent weight, 0.25-1.0x equivalent), "consistency"
   (straightforward, no downside), and "aggression" (confirmed via reading
   the actual formulas -- a genuine risk/reward stat: boosts
   overtaking/performance above a threshold but ALSO raises wreck/spin
   chance above that same threshold, not simply "higher is better" like
   the other six -- user explicitly chose to include it after this was
   flagged, with the UI calling out the tradeoff explicitly rather than
   implying max-it-out is correct). 7 upgradeable stats total, confirmed
   with the user before building. Cost-per-point uses exponential growth
   anchored at the practical floor (60) so early gains are cheap (~$23k at
   the player's starting 65) while pushing toward the elite tier real top
   drivers occupy (confirmed via direct distribution check: 94-99) costs
   several million -- calibrated the same way as the team upgrades, off
   real season-earnings data. User wanted a quantity input (not a flat
   "+1 per click"), so built api_quote_driver_upgrade() (preview total
   cost for N points without buying, used for the live UI total) alongside
   api_buy_driver_upgrade() (buys as many of the requested points as the
   budget allows, at least 1, rather than rejecting the whole purchase if
   the player can't afford the full requested quantity -- mirrors how a
   quantity input should actually behave). Capped purchases at 99 (not the
   wider 60-120 range aging mechanics use for the 4 track categories) to
   keep the player within the same realistic ceiling as the league's best
   real drivers. Added as a second tab ("Upgrade Driver") alongside the
   existing Upgrade Team content on UpgradeShopPage.jsx, per the user's
   request that it live as "a section" of the existing Upgrade Team menu.

3. CRITICAL BUG FOUND DURING INTEGRATION TESTING: player prize money
   silently stopped being credited specifically when a race weekend spans
   multiple separate requests (the real way the app always works --
   View Entry List, Run Qualifying, Run Race are three distinct calls,
   each with a full state dump/reload in between via
   PENDING_RACE_SESSION_KEY). Root cause: run_race()'s prize-money line
   mutated session["team"]["budget"], and session["team"] is only the
   SAME OBJECT as the live engine.team global at the moment
   create_race_session() first runs -- the moment that session gets
   JSON-serialized into pending_race_session and reloaded for the next
   request (entirely necessary for the multi-step race weekend flow,
   and for save/load mid-race-weekend), session["team"] becomes a
   disconnected snapshot copy. Mutating it after that point silently
   updates a dict nothing else references; the player's actual budget
   never changes. This is exactly why earlier single-process-call tests
   (Phase 3's initial build) never caught it -- they never exercised the
   real multi-request pattern. Fixed by crediting the live module-level
   `team` global directly instead of session["team"] -- matches how
   every other player-team check in the codebase already works
   (is_player, is_user_team_data, etc. all reference the live global,
   never a session snapshot). Audited every other place player budget
   gets touched (pay_player_season_points_fund, buy_upgrade, buy_charter,
   buy_driver_upgrade) for the same pattern -- all safe, since none of
   them persist a `team` reference across a request boundary the way the
   race-weekend session does; this bug was isolated to the one spot.
   Verified the fix specifically through a real save-to-SQLite-and-reload
   mid-race-weekend scenario (not just an in-memory dump/reload), and
   added a permanent regression test (check_player_prize_money_across_request_boundary
   in tests/verify_state_roundtrip.py) that drives a full race weekend
   through the real 3-request pattern and asserts the budget actually
   increased for a real prize-money-eligible finish -- tolerant of the
   legitimate DNQ case (an uncharted car can fairly miss the field, which
   earns no money either way and isn't a bug) by continuing to the next
   scheduled race on the same continuing random stream rather than
   treating DNQ as a failure or relying on a small fixed list of "lucky"
   seeds (which itself turned out to be flaky across multiple runs before
   landing on the continuing-stream approach -- caught by actually running
   the test suite 5 times in a row rather than trusting one passing run).

## Phase 4 (smaller changes batch): nav reorder, rookie badge, winless streak, ordinals, suspension release, manufacturer charter fix, prize money (completed)
7 changes in one pass:

1. NAV REORDER + UPGRADE SHOP MOVED. Upgrade Shop removed from top nav;
   accessible via My Team page's existing "GO TO UPGRADE SHOP" button.
   Nav order changed to: Home, Race Weekend, My Team, Teams/Drivers,
   Standings, Schedule, History, Offseason, Skip Ahead, Save/Load.

2. ROOKIE (R) BADGE. Added `"rookie": is_rookie_driver(driver)` to
   api_standings() rows and to run_race()'s live race_results entries
   (it was already in build_saved_race_result for history). Badge shows
   in StandingsPage, RaceResultSummary (live + historical results), and
   SeriesHistory year-detail standings rows (historical data already had
   the field from save_completed_season_history).

3. WINLESS STREAK STORYLINE. When winner has 50+ race streak entering
   this race, article now reads "[Driver] snapped a [N]-race winless
   streak at [Track], earning his [Nth] career win." Computed by scanning
   race_history backward (current season) then race_winner_history
   (prior seasons) to find the previous win. Uses the same data the
   MiscStats winless streaks lookup uses.

4. ORDINALS IN RACE RECAP. Fixed three places in generate_race_article():
   "after starting 6" → "after starting 6th", "climbing from 3 to 1" →
   "climbing from 3rd to 1st" (biggest mover line). ordinal() already
   existed in engine.py, just wasn't being called for these values.
   Had to use Python file manipulation to apply two of these changes
   due to a Unicode curly apostrophe (U+2019) in the surrounding string
   that prevented str_replace from matching.

5. OFF-TRACK SUSPENSION → TEAM RELEASE. After an "Off-track incident"
   suspension is recorded (not wrecking/contact incidents -- only
   behavioural ones), there's now a 25% chance the driver is immediately
   released by their team via move_driver_to_free_agent_or_prospect().
   Player's own driver is excluded. Release adds a second note to
   suspension_news and appends to the return value note so the existing
   display code surfaces it without changes.

6. MANUFACTURER EXIT → CHARTER SALE. close_factory_team_after_manufacturer_exit
   now sells charters through get_charter_buyer_candidate_for_closure()
   (same function already used by maybe_merge_struggling_teams) before
   shutting down, instead of just calling set_seat_status("inactive") and
   voiding the charter. Each chartered seat gets a buyer if one exists;
   if none is found for a given seat the charter is still lost (unavoidable
   when the whole market is at capacity) but the common case is now
   correctly handled. Notes are recorded in charter_transfer_history and
   via record_offseason_event("charter", ...).

7. PRIZE MONEY DOUBLED. 1st place $250k→$500k, last place $5k→$10k,
   proportionally scaled across all 40 positions. Keeps the same relative
   spread between positions. A typical uncharted-car season now earns
   roughly $2M total (up from $1M), making upgrade investment pacing more
   natural now that the upgrade costs were already rebalanced last session.
