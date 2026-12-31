"""
NManager FastAPI backend.

Architecture recap (see simulation/state.py for full rationale):
  - engine.py's simulation logic is reused almost entirely as-is.
  - The "live" game lives in engine.py's module-level globals.
  - Every request that touches game state goes through `with game_lock:` and
    calls state.load_state(CURRENT_STATE) first, runs engine logic, then
    captures the result back out with state.dump_state() into CURRENT_STATE
    (references to the live game's objects, not a copy -- saving to a slot
    is what makes a full, independent copy; see state.serialize_for_json()).
  - This keeps one game "active" in memory per server process (fine for a
    local, single-user app) while still giving clean save/load via SQLite.

Phase 1 scope: league spectator mode. No team creation, no player team, no
upgrade shop -- see PLAN.md. The user starts a league, watches race weekends
play out, runs full offseason/silly season, and can dig through league
history. Save/load lets them keep multiple league "saves" going.
"""
import copy
import pickle
from contextlib import contextmanager
from datetime import datetime, timezone

import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db
from app.simulation import state
from app.simulation import engine
from app.simulation import api_adapters as api
from app.simulation import collectibles, crew_chiefs, documentary, driver_documentary, driver_stats, evolution, pickem, takeover, trading_cards, trophies

app = FastAPI(title="NManager API")

# CORS is left open for the case where someone runs the frontend's own dev
# server (npm run dev) against this backend while editing the UI. When the
# backend serves the built frontend directly (the normal "just play the
# game" path), everything is same-origin and this middleware does nothing.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Guards against two requests racing to load/run/dump state at the same
# time, which would corrupt engine.py's shared module globals.
game_lock = threading.Lock()


def dump_state_keeping_race_weekend():
    """state.dump_state() plus the race weekend in progress (entry list,
    qualifying), which isn't an engine global, so dump_state() alone drops
    it -- and then the next step re-rolls qualifying. Every route that
    changes the game but isn't itself a race-weekend step uses this. A
    session for a race that's since been run (Skip Ahead) is discarded
    when it's next read (api_get_or_create_pending_session)."""
    old = CURRENT_STATE or {}
    new_state = state.dump_state()
    # The All-Star weekend in progress (Open run, fan vote) likewise.
    new_state[state.PENDING_RACE_SESSION_KEY] = old.get(state.PENDING_RACE_SESSION_KEY)
    allstar = old.get(state.PENDING_ALLSTAR_SESSION_KEY)
    done = (engine.allstar_result_cache or {}).get("year") == engine.current_year
    if allstar and (done or allstar.get("year", engine.current_year) != engine.current_year):
        allstar = None  # that All-Star weekend is over (e.g. Skip Ahead ran it)
    new_state[state.PENDING_ALLSTAR_SESSION_KEY] = allstar
    return new_state


@contextmanager
def guarded_state():
    """Run a game-changing request all-or-nothing: if it fails partway (an
    exception after, say, the Cup race ran but before the week finished),
    the game goes back to exactly where it was, instead of keeping the
    half-run week's stats and re-running it on the next click. Use inside
    `with game_lock` (snapshot and restore happen under the lock)."""
    global CURRENT_STATE
    if RESTORE_AFTER_FAILURE is not None:
        # The browser version: copying the whole league before every
        # click cost a long league ~150 MB -- more than a phone can spare.
        # The league in progress is already kept in storage (written right
        # after every change), so a failed request goes back to that.
        try:
            yield
        except BaseException:
            RESTORE_AFTER_FAILURE()
            raise
        return
    snapshot = pickle.dumps(CURRENT_STATE, pickle.HIGHEST_PROTOCOL)
    try:
        yield
    except BaseException:
        CURRENT_STATE = pickle.loads(snapshot)
        state.load_state(CURRENT_STATE)
        raise


# Set by the browser version (browser_runtime): how to put the league back
# after a request fails partway, instead of keeping a copy up front.
RESTORE_AFTER_FAILURE = None

# The currently active game, held in memory as a plain dict between
# requests. None until /api/new-league or /api/load is called.
CURRENT_STATE: Optional[dict] = None
# Save slot the current game was last saved to or loaded from (None for a
# brand-new league that hasn't been saved yet) -- names its autosave slot.
CURRENT_SLOT_NAME: Optional[str] = None
AUTOSAVE_SUFFIX = " (Autosave)"
# When the league was last written to a save (its own or its autosave):
# {"slot_name", "at", "year", "race"}, and whether anything has changed in
# the league since. The browser version keeps both with the league in
# progress, so LOAD can warn before it throws progress away.
LAST_SAVED: Optional[dict] = None
UNSAVED_CHANGES = True


def note_saved(slot_name):
    global LAST_SAVED, UNSAVED_CHANGES
    LAST_SAVED = {"slot_name": slot_name, "at": datetime.now(timezone.utc).isoformat(),
                  "year": CURRENT_STATE.get("current_year"), "race": CURRENT_STATE.get("current_race")}
    UNSAVED_CHANGES = False


# ---------------------------------------------------------------------------
# Autosave (after every completed season, unless turned off in Settings)
# ---------------------------------------------------------------------------

def is_autosave_enabled() -> bool:
    return bool(db.get_app_setting("autosave_enabled", True))


def get_autosave_slot_name() -> str:
    """"<save name> (Autosave)" for a game that was saved/loaded under a
    name (an autosave slot itself maps back to the same autosave slot), or
    plain "Autosave" for a new league that hasn't been saved yet."""
    base = (CURRENT_SLOT_NAME or "").strip()
    if base.endswith(AUTOSAVE_SUFFIX):
        base = base[: -len(AUTOSAVE_SUFFIX)].strip()
    return f"{base}{AUTOSAVE_SUFFIX}" if base else "Autosave"


def maybe_autosave_after_seasons(year_before: int, result):
    """Call (holding game_lock) after anything that can finish a season.
    If at least one season was completed and autosave is on, write the
    current game to its autosave slot, and note that in the response."""
    if CURRENT_STATE is None or CURRENT_STATE.get("current_year", year_before) <= year_before:
        return result
    if not is_autosave_enabled():
        return result
    slot = get_autosave_slot_name()
    try:
        db.save_game_state(slot, CURRENT_STATE, CURRENT_STATE["current_year"], CURRENT_STATE["current_race"])
        note_saved(slot)
        info = {"saved": True, "slot_name": slot}
    except Exception as exc:  # never let a failed autosave break the season itself
        info = {"saved": False, "slot_name": slot, "error": str(exc)}
    if isinstance(result, dict):
        result = {**result, "autosave": info}
    return result


class AppSettingsRequest(BaseModel):
    autosave_enabled: Optional[bool] = None
    replay_keep_seasons: Optional[int] = None
    trading_cards: Optional[bool] = None


REPLAY_KEEP_CHOICES = (0, 25, 10, 5)


def apply_replay_setting():
    """Settings > Memory: hand the device's choice to the engine."""
    try:
        value = int(db.get_app_setting("replay_keep_seasons", 0) or 0)
    except Exception:
        value = 0
    engine.REPLAY_KEEP_SEASONS = value if value in REPLAY_KEEP_CHOICES else 0
    return engine.REPLAY_KEEP_SEASONS


def trading_cards_on() -> bool:
    try:
        return bool(db.get_app_setting("trading_cards", True))
    except Exception:
        return True


trading_cards.is_on = trading_cards_on


@app.get("/api/app-settings")
def get_app_settings():
    return {"autosave_enabled": is_autosave_enabled(), "autosave_slot_name": get_autosave_slot_name() if CURRENT_STATE else None,
            "replay_keep_seasons": apply_replay_setting(), "trading_cards": trading_cards_on()}


@app.post("/api/app-settings")
def update_app_settings(req: AppSettingsRequest):
    if req.autosave_enabled is not None:
        db.set_app_setting("autosave_enabled", bool(req.autosave_enabled))
    if req.trading_cards is not None:
        db.set_app_setting("trading_cards", bool(req.trading_cards))
    if req.replay_keep_seasons is not None and int(req.replay_keep_seasons) in REPLAY_KEEP_CHOICES:
        db.set_app_setting("replay_keep_seasons", int(req.replay_keep_seasons))
        apply_replay_setting()
        if CURRENT_STATE is not None:
            engine.trim_old_replays(engine.current_year)
    return get_app_settings()


def engine_current_year() -> int:
    return CURRENT_STATE.get("current_year", 0) if CURRENT_STATE else 0


def require_active_game():
    if CURRENT_STATE is None:
        raise HTTPException(
            status_code=409,
            detail="No active league. Call POST /api/new-league or POST /api/load first.",
        )


@app.on_event("startup")
def on_startup():
    db.init_db()


# ---------------------------------------------------------------------------
# League lifecycle
# ---------------------------------------------------------------------------

class NewLeagueRequest(BaseModel):
    schedule_length: Optional[int] = None
    schedule_style: Optional[str] = None   # "default" | "modern"
    parity: Optional[str] = None           # "wide_open" | "default" | "dynasty"
    chase_enabled: Optional[bool] = None
    start_year: Optional[int] = None
    # Full Customize League overrides -- see state.new_state_dict for shapes.
    custom_teams: Optional[list] = None
    custom_drivers: Optional[list] = None
    custom_schedule: Optional[list] = None
    points_system: Optional[list] = None
    stage_points_system: Optional[list] = None
    chase_field_size: Optional[int] = None
    championship_format: Optional[str] = None  # "chase" | "full_season" | "playoffs"
    race_field_size: Optional[int] = None
    charter_system_enabled: Optional[bool] = None
    silly_season_enabled: Optional[bool] = None
    stages_enabled: Optional[bool] = None
    real_history: Optional[bool] = None   # False: careers, records and the rest start from nothing
    # The name the new game is saved under right away (later saves and its
    # autosave follow it).
    save_name: Optional[str] = None


@app.post("/api/new-league")
def new_league(req: Optional[NewLeagueRequest] = None):
    """Start a brand new league: fresh drivers/teams/schedule.
    Defaults to a 36-race schedule, year 2027, Chase on, default parity --
    see NewLeagueRequest for available customization at creation."""
    global CURRENT_STATE, CURRENT_SLOT_NAME, LAST_SAVED, UNSAVED_CHANGES
    settings = req.dict(exclude_none=True) if req else {}
    save_name = (settings.pop("save_name", None) or "").strip() or None
    with game_lock:
        CURRENT_SLOT_NAME = None
        CURRENT_STATE = state.new_state_dict(settings)
        state.load_state(CURRENT_STATE)
        # Series on from the start (ARCA East/West...) need their drivers now.
        extra_on = [k for k in engine.EXTRA_SERIES_KEYS if engine.is_series_enabled(k)]
        for key in extra_on:
            engine.prepare_enabled_series(key)
        if extra_on:
            CURRENT_STATE = dump_state_keeping_race_weekend()
        if save_name:
            db.save_game_state(save_name, CURRENT_STATE, CURRENT_STATE["current_year"], CURRENT_STATE["current_race"])
            CURRENT_SLOT_NAME = save_name
            note_saved(save_name)
        else:
            LAST_SAVED, UNSAVED_CHANGES = None, True
        result = api.api_menu_state()
    return result


@app.get("/api/league-defaults")
def league_defaults():
    """Seed data for the Customize League screen: default teams, drivers,
    schedule, the full track pool (for swapping races in/out), and default
    points-system/Chase settings. Works with no active game -- always reads
    the pristine engine defaults, never whatever league happens to be live
    in this process."""
    return state.get_league_defaults()


@app.get("/api/league-export")
def league_export():
    """Export the active league's teams/drivers/schedule/points/Chase
    configuration as a shareable JSON bundle a friend can drop into their
    own Customize League screen (Import) to start a league with the same
    rules. Does not include standings/history -- see /api/save for a full
    save."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        # Only the bundle is copied (a long league's whole history isn't).
        return copy.deepcopy(state.export_league_bundle(state.dump_state()))


@app.get("/api/menu-state")
def menu_state():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return {**api.api_menu_state(), "trophy_case": trading_cards.status()}


# ---------------------------------------------------------------------------
# Trophy Case (trading_cards.py)
# ---------------------------------------------------------------------------

class OpenPacksRequest(BaseModel):
    count: int = 1
    index: Optional[int] = None


def _trophy(fn, *args):
    """Run a Trophy Case call; anything it sets up or changes is kept."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        # The league's usually live already (a long one takes a while to
        # check over again, and cards don't change anything else).
        if not all(CURRENT_STATE.get(k) is getattr(engine, k) for k in ("trophy_case", "drivers", "teams", "race_winner_history", "race_history")) \
                or (CURRENT_STATE.get("current_year"), CURRENT_STATE.get("current_race")) != (engine.current_year, engine.current_race):
            state.load_state(CURRENT_STATE)
        result = fn(*args)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


def _trophy_or_error(fn, *args):
    result, error = _trophy(fn, *args)
    if error:
        raise HTTPException(status_code=409, detail=error)
    return result


@app.get("/api/trophy-case")
def trophy_case_overview():
    return _trophy(trading_cards.overview)


@app.get("/api/trophy-case/set/{year}")
def trophy_case_set(year: int):
    return _trophy(trading_cards.set_cards, year)


@app.get("/api/trophy-case/cards")
def trophy_case_cards(driver: Optional[str] = None, team: Optional[str] = None):
    return _trophy(trading_cards.my_cards, driver, team)


@app.get("/api/trophy-case/card")
def trophy_case_card(id: str):
    try:
        found = _trophy(trading_cards.card_detail, trading_cards.from_id(id))
    except (ValueError, KeyError):
        found = None
    if not found:
        raise HTTPException(status_code=404, detail="That card isn't in this league.")
    return found


@app.get("/api/trophy-case/trophies")
def trophy_case_trophies(driver: Optional[str] = None, team: Optional[str] = None):
    return _trophy(trophies.case, driver, team)


@app.get("/api/trophy-case/trophy")
def trophy_case_trophy(race: str, driver: Optional[str] = None, team: Optional[str] = None):
    return _trophy(trophies.trophy, race, driver, team)


@app.get("/api/trophy-case/collectibles")
def trophy_case_collectibles(driver: Optional[str] = None, team: Optional[str] = None):
    return _trophy(collectibles.case, driver, team)


@app.get("/api/trophy-case/collectible")
def trophy_case_collectible(id: str, driver: Optional[str] = None, team: Optional[str] = None):
    return _trophy(collectibles.collectible, id, driver, team)


@app.get("/api/trophy-case/holders")
def trophy_case_holders():
    return _trophy(trophies.holders)


@app.post("/api/trophy-case/open")
def trophy_case_open(req: OpenPacksRequest):
    return _trophy(trading_cards.open_packs, req.count, req.index)


class CardRequest(BaseModel):
    id: str
    count: int = 1


class BuyPackRequest(BaseModel):
    year: Optional[int] = None   # (any season)
    type: Optional[str] = None   # (every type)
    count: int = 1


def _card_ref(text):
    try:
        return trading_cards.from_id(text)
    except ValueError:
        raise HTTPException(status_code=404, detail="That card isn't in this league.")


@app.post("/api/trophy-case/pick")
def trophy_case_pick(req: CardRequest):
    return _trophy_or_error(trading_cards.pick_card, _card_ref(req.id))


@app.post("/api/trophy-case/sell")
def trophy_case_sell(req: CardRequest):
    return _trophy_or_error(trading_cards.sell_card, _card_ref(req.id), req.count)


class SellCardsRequest(BaseModel):
    cards: list


@app.post("/api/trophy-case/sell-many")
def trophy_case_sell_many(req: SellCardsRequest):
    return _trophy_or_error(trading_cards.sell_cards, [(_card_ref(c.get("id")), int(c.get("count") or 1)) for c in req.cards])


@app.post("/api/trophy-case/sell-duplicates")
def trophy_case_sell_duplicates():
    return _trophy_or_error(trading_cards.sell_duplicates)


@app.post("/api/trophy-case/buy-pack")
def trophy_case_buy_pack(req: BuyPackRequest):
    return _trophy_or_error(trading_cards.buy_pack, req.year, req.type or "", req.count)


@app.post("/api/trophy-case/buy-card")
def trophy_case_buy_card(req: CardRequest):
    return _trophy_or_error(trading_cards.buy_card, _card_ref(req.id))


@app.get("/api/nascar-news")
def nascar_news():
    """Returns 2-3 generated headlines for the current race week (or
    offseason), cached until the year/race index changes -- this mutates
    engine.nascar_news_cache, so it goes through the normal load/dump
    cycle like any other state-touching request."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_nascar_news()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/nascar-news/full")
def nascar_news_full():
    """Returns 6 generated headlines for the newspaper page."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_nascar_news(full=True)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/nascar-news/history")
def nascar_news_history():
    """List every past week's NASCAR News generated so far, for the 'past
    week' dropdown on the newspaper page. Read-only -- doesn't touch the
    live news cache, so no state needs saving back."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_nascar_news_history_list()


@app.get("/api/nascar-news/history/{key}")
def nascar_news_history_entry(key: str):
    """Return one archived week's news by its history key."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        try:
            return api.api_nascar_news_history_entry(key)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/season-preview")
def season_preview():
    """Season Chase field prediction for the current year."""
    return season_preview_keep()


@app.post("/api/season-preview")
def season_preview_keep():
    """The season preview, generated the first time it's asked for each
    season and kept with the game from then on (a POST, so the browser
    version saves it rather than making a new one next time)."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_season_preview()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    if result is None:
        raise HTTPException(status_code=404, detail="Season preview unavailable.")
    return result


# ---------------------------------------------------------------------------
# Teams / Drivers / Ratings
# ---------------------------------------------------------------------------

@app.get("/api/teams")
def teams():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_view_teams()


@app.get("/api/drivers")
def drivers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_view_drivers()


@app.get("/api/prospects")
def prospects():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_view_prospects()


@app.get("/api/free-agents")
def free_agents():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_view_free_agents()


RATING_KEY_TITLES = {
    "skill": "Overall",
    "intermediate": "Intermediate",
    "short_track": "Short Track",
    "superspeedway": "Superspeedway",
    "road_course": "Road Course",
}


@app.get("/api/ratings/by-type/{rating_key}")
def ratings_by_type(rating_key: str):
    require_active_game()
    if rating_key not in RATING_KEY_TITLES:
        raise HTTPException(status_code=400, detail=f"Unknown rating type: {rating_key}")
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_view_ratings_by_type(rating_key, RATING_KEY_TITLES[rating_key])


@app.get("/api/ratings/driver/{driver_name}")
def ratings_for_driver(driver_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_driver_full_ratings(driver_name)
    if result is None:
        raise HTTPException(status_code=404, detail="Driver not found")
    return result


@app.get("/api/ratings/search")
def ratings_search(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_search_drivers_by_name(q)


# ---------------------------------------------------------------------------
# Player team: creation, upgrade shop, charter purchase
# ---------------------------------------------------------------------------

class CreateTeamRequest(BaseModel):
    team_name: str
    car_number: str
    driver_name: Optional[str] = None
    number_colors: Optional[dict] = None
    manufacturer: Optional[str] = None


@app.get("/api/team-status")
def team_status():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_team_status()
    if result is None:
        raise HTTPException(status_code=404, detail="No player team has been created yet.")
    return result


@app.get("/api/team-number-taken")
def team_number_taken(number: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return {"taken": api.api_team_number_taken(number)}


@app.post("/api/team/create")
def create_team(req: CreateTeamRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_create_team(req.team_name, req.car_number, req.driver_name, req.number_colors, req.manufacturer)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class TakeOverRequest(BaseModel):
    team_name: str


@app.get("/api/team/takeover")
def takeover_options():
    """The teams the player can take over, what each costs and who's there."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return takeover.page()


@app.post("/api/team/takeover")
def take_over_team(req: TakeOverRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        error = takeover.take_over(req.team_name)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        return api.api_team_status()


@app.post("/api/team/recreate")
def recreate_team(req: CreateTeamRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_recreate_team(req.team_name, req.car_number, req.driver_name, req.number_colors, req.manufacturer)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class ExpandTeamRequest(BaseModel):
    number: Optional[str] = None


@app.get("/api/team/free-numbers")
def team_free_numbers():
    """Car numbers no Cup team is using (creating a team, adding a car)."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_team_free_numbers()


@app.post("/api/team/expand")
def expand_team(req: Optional[ExpandTeamRequest] = None):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_expand_team(req.number if req else None)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/team/teammate-candidates")
def teammate_candidates():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_teammate_candidates()
    if result is None:
        raise HTTPException(status_code=404, detail="No player team has been created yet.")
    return result


class HireTeammateRequest(BaseModel):
    seat_number: str
    driver_name: str


@app.post("/api/team/hire-teammate")
def hire_teammate(req: HireTeammateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_hire_teammate(req.seat_number, req.driver_name)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class ReleaseTeammateRequest(BaseModel):
    seat_number: str


@app.post("/api/team/release-teammate")
def release_teammate(req: ReleaseTeammateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_release_teammate(req.seat_number)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


def _team_action(fn, *args):
    """Run a My Team action that changes the game: (result, error) -> result,
    or a 409 with the error."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = fn(*args)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


def _team_view(fn):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = fn()
    if result is None:
        raise HTTPException(status_code=404, detail="No player team has been created yet.")
    return result


@app.get("/api/team/driver-market")
def team_driver_market():
    return _team_view(api.api_driver_market)


@app.get("/api/team/crew-chief-market")
def team_crew_chief_market():
    return _team_view(api.api_crew_chief_market)


class NegotiateDriverRequest(BaseModel):
    driver_name: str
    car_number: str
    salary: int
    years: int
    stake: bool = False


@app.post("/api/team/negotiate-driver")
def team_negotiate_driver(req: NegotiateDriverRequest):
    return _team_action(api.api_negotiate_driver, req.driver_name, req.car_number, req.salary, req.years, req.stake)


class CarNumberRequest(BaseModel):
    car_number: str


@app.post("/api/team/release-driver")
def team_release_driver(req: CarNumberRequest):
    return _team_action(api.api_release_driver, req.car_number)


class OfferDecisionRequest(BaseModel):
    driver_name: str
    decision: str


@app.post("/api/team/offer-decision")
def team_offer_decision(req: OfferDecisionRequest):
    return _team_action(api.api_offer_decision, req.driver_name, req.decision)


class HireCrewChiefRequest(BaseModel):
    cc_id: str
    car_number: str


@app.post("/api/team/hire-crew-chief")
def team_hire_crew_chief(req: HireCrewChiefRequest):
    return _team_action(api.api_hire_crew_chief, req.cc_id, req.car_number)


@app.post("/api/team/fire-crew-chief")
def team_fire_crew_chief(req: CarNumberRequest):
    return _team_action(api.api_fire_crew_chief, req.car_number)


@app.post("/api/team/upgrade-pit-crew")
def team_upgrade_pit_crew(req: CarNumberRequest):
    return _team_action(api.api_upgrade_pit_crew, req.car_number)


class DriverNameRequest(BaseModel):
    driver_name: str


@app.post("/api/team/sign-dev-prospect")
def team_sign_dev_prospect(req: DriverNameRequest):
    return _team_action(api.api_sign_dev_prospect, req.driver_name)


@app.post("/api/team/release-dev-prospect")
def team_release_dev_prospect(req: DriverNameRequest):
    return _team_action(api.api_release_dev_prospect, req.driver_name)


@app.get("/api/team/poach-market")
def team_poach_market(car_number: str):
    return _team_view(lambda: api.api_poach_market(car_number))


@app.post("/api/team/poach-offer")
def team_poach_offer(req: NegotiateDriverRequest):
    return _team_action(api.api_poach_offer, req.driver_name, req.car_number, req.salary, req.years, req.stake)


@app.post("/api/team/cancel-poach")
def team_cancel_poach(req: DriverNameRequest):
    return _team_action(api.api_cancel_poach, req.driver_name)


class CarPartRequest(BaseModel):
    key: str


@app.post("/api/upgrade-shop/buy-part")
def shop_buy_part(req: CarPartRequest):
    return _team_action(api.api_buy_car_part, req.key)


class CarProjectRequest(BaseModel):
    area: str
    size: str
    aggressive: Optional[bool] = False


@app.post("/api/upgrade-shop/start-project")
def shop_start_project(req: CarProjectRequest):
    return _team_action(api.api_start_car_project, req.area, req.size, bool(req.aggressive))


class CarProjectIdRequest(BaseModel):
    project_id: str


@app.post("/api/upgrade-shop/cancel-project")
def shop_cancel_project(req: CarProjectIdRequest):
    return _team_action(api.api_cancel_car_project, req.project_id)


@app.post("/api/upgrade-shop/build-facility")
def shop_build_facility(req: CarPartRequest):
    return _team_action(api.api_build_facility, req.key)


@app.get("/api/team/manufacturers")
def team_manufacturers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_team_manufacturers()


class ManufacturerDecisionRequest(BaseModel):
    make: Optional[str] = None


@app.post("/api/team/manufacturer-decision")
def team_manufacturer_decision(req: ManufacturerDecisionRequest):
    return _team_action(api.api_manufacturer_decision, req.make)


class ResignCrewChiefRequest(BaseModel):
    car_number: str
    salary: int
    years: int


@app.post("/api/team/resign-crew-chief")
def team_resign_crew_chief(req: ResignCrewChiefRequest):
    return _team_action(api.api_resign_crew_chief, req.car_number, req.salary, req.years)


class SponsorRequest(BaseModel):
    car_number: str
    name: Optional[str] = None


@app.post("/api/team/take-loan")
def team_take_loan():
    return _team_action(api.api_take_loan)


@app.post("/api/team/repay-loan")
def team_repay_loan():
    return _team_action(api.api_repay_loan)


@app.post("/api/team/sign-sponsor")
def team_sign_sponsor(req: SponsorRequest):
    return _team_action(api.api_sign_sponsor, req.car_number, req.name)


@app.post("/api/team/renew-sponsor")
def team_renew_sponsor(req: SponsorRequest):
    return _team_action(api.api_renew_sponsor, req.car_number)


@app.get("/api/upgrade-shop")
def upgrade_shop_status():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_upgrade_shop_status()
    if result is None:
        raise HTTPException(status_code=404, detail="No player team has been created yet.")
    return result


class UpgradeRequest(BaseModel):
    upgrade_key: str


@app.post("/api/upgrade-shop/buy")
def buy_upgrade(req: UpgradeRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_buy_upgrade(req.upgrade_key)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class BuyCharterRequest(BaseModel):
    car_number: Optional[str] = None


@app.post("/api/upgrade-shop/buy-charter")
def buy_charter(req: Optional[BuyCharterRequest] = None):
    global CURRENT_STATE
    require_active_game()
    car_number = req.car_number if req else None
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_buy_charter(car_number)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/upgrade-driver")
def upgrade_driver_status(driver_name: Optional[str] = None):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_upgrade_driver_status(driver_name)
    if result is None:
        raise HTTPException(status_code=404, detail="No player team has been created yet.")
    return result


class DriverUpgradeRequest(BaseModel):
    stat_key: str
    points: int
    driver_name: Optional[str] = None


@app.post("/api/upgrade-driver/quote")
def quote_driver_upgrade(req: DriverUpgradeRequest):
    """Returns the total cost for a quantity without buying -- used for the
    live cost preview as the user adjusts the quantity input."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_quote_driver_upgrade(req.stat_key, req.points, req.driver_name)
        if error:
            raise HTTPException(status_code=409, detail=error)
    return result


@app.post("/api/upgrade-driver/buy")
def buy_driver_upgrade(req: DriverUpgradeRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_buy_driver_upgrade(req.stat_key, req.points, req.driver_name)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


# ---------------------------------------------------------------------------
# Race weekend
# ---------------------------------------------------------------------------

@app.get("/api/race-weekend")
def race_weekend_info():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_race_weekend_info()
        if result is None:
            raise HTTPException(status_code=409, detail="Season is complete. Run the offseason to continue.")

        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        # A pending session only counts if it's for the race we're actually
        # on -- if Skip Ahead or anything else moved current_race past it,
        # it's stale and the page should show "not started yet" instead.
        if api.is_current_race_session(pending):
            result["entry_list_viewed"] = bool(pending.get("entry_list"))
            result["qualifying_done"] = bool(pending.get("qualifying_done"))
        else:
            result["entry_list_viewed"] = False
            result["qualifying_done"] = False
    return result


@app.post("/api/race-weekend/entry-list")
def race_weekend_entry_list():
    """Step 1: View Entry List."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_race_weekend_entry_list(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/qualifying")
def race_weekend_run_qualifying():
    """Step 2: Run Qualifying -> Starting Lineup + DNQs."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_race_weekend_run_qualifying(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/race")
def race_weekend_run_race(hold: bool = False):
    """Step 3: Run Race. Completes the race weekend and advances current_race
    -- or, with hold (the Race Weekend page), keeps the week open until
    NEXT WEEKEND."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        # The All-Star Race is part of its race weekend: anything left of it
        # (The Open, the fan vote, the race) runs before the Cup race.
        if api.api_allstar_is_available():
            api.api_allstar_finish(CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY))
        result, session = api.api_race_weekend_run_race(pending, hold=hold)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.get("/api/race-weekend/overview")
def race_weekend_overview(history: str = "cup"):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_race_weekend_overview(CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY), history)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is complete. Proceed to offseason.")
        return result


class PickRequest(BaseModel):
    win: str
    longshot: str


def _cup_session():
    pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
    return pending if api.is_current_race_session(pending) else None


@app.get("/api/pickem")
def pickem_page():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = pickem.view(_cup_session())
    if result is None:
        raise HTTPException(status_code=409, detail="The season is over.")
    return result


@app.post("/api/pickem")
def pickem_lock(req: PickRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        error = pickem.lock(_cup_session(), req.win, req.longshot)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        return pickem.view(_cup_session())


@app.post("/api/race-weekend/next-weekend")
def race_weekend_next_weekend():
    """NEXT WEEKEND: run whatever's left this week, then move on."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        if api.api_allstar_is_available():
            api.api_allstar_finish(CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY))
        result, _ = api.api_race_weekend_next_weekend(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = None
    return result


@app.get("/api/race-weekend/lower-series/{series}/entry-list")
def lower_series_entry_list(series: str, slot: Optional[int] = None):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_lower_series_entry_list(series, slot)
        if error:
            raise HTTPException(status_code=409, detail=error)
        return result


@app.post("/api/race-weekend/lower-series/{series}/qualify")
def lower_series_qualify(series: str, slot: Optional[int] = None):
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        result, error = api.api_lower_series_qualify(series, slot)
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


# ---------------------------------------------------------------------------
# National Series / Truck Series race weekends
# ---------------------------------------------------------------------------

@app.get("/api/race-weekend/lower-series/{series}/status")
def lower_series_status(series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_lower_series_status(series)


@app.post("/api/race-weekend/lower-series/{series}/run")
def lower_series_run(series: str, slot: Optional[int] = None):
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        result, error = api.api_run_lower_series_race(series, slot)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/race-weekend/lower-series/{series}/last-result")
def lower_series_last_result(series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_lower_series_last_result(series)


@app.get("/api/history/lower-series/{series}/standings")
def lower_series_standings(series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_lower_series_standings(series)


@app.get("/api/history/lower-series/{series}/schedule")
def lower_series_schedule(series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_lower_series_schedule(series)


@app.get("/api/history/race-winners/{series}")
def race_past_winners(series: str, race_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_past_winners(series, race_name)


@app.get("/api/history/lower-series/{series}/race/{race_index}")
def lower_series_race_result(series: str, race_index: int, year: int = None):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_lower_series_race_result(series, race_index, year)


# ---------------------------------------------------------------------------
# Speedweeks (Daytona 500 only)
# ---------------------------------------------------------------------------

@app.get("/api/race-weekend/speedweeks/status")
def speedweeks_status():
    """Read-only -- what's already been simulated this Daytona week. Used
    to restore the UI's button state correctly on load/navigation, without
    re-running anything."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_status(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.get("/api/race-weekend/speedweeks/clash-field")
def speedweeks_clash_field():
    """View The Clash field: previous season's pole winners, Chase field,
    and active past Daytona 500 winners."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_clash_field(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/speedweeks/run-clash")
def speedweeks_run_clash():
    """Run The Clash (non-points exhibition). Auto-runs nothing before it --
    it's the first step of Speedweeks."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_run_clash(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/speedweeks/run-qualifying")
def speedweeks_run_qualifying():
    """Run Daytona 500 qualifying (front row only). Auto-runs The Clash
    first if it hasn't happened yet."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_run_qualifying(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/speedweeks/run-duel-1")
def speedweeks_run_duel_1():
    """Run Duel 1. Auto-runs The Clash and Qualifying first if needed."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_run_duel(pending, 1)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/speedweeks/run-duel-2")
def speedweeks_run_duel_2():
    """Run Duel 2. Auto-runs The Clash, Qualifying, and Duel 1 first if needed."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_run_duel(pending, 2)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.get("/api/race-weekend/speedweeks/starting-lineup")
def speedweeks_starting_lineup():
    """View the assembled 40-car Daytona 500 grid. Auto-runs anything not
    yet simulated (Clash, Qualifying, both Duels) so the grid is always
    complete when viewed."""
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_starting_lineup(pending)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


@app.post("/api/race-weekend/speedweeks/run-race")
def speedweeks_run_race(hold: bool = False):
    """Run the Daytona 500 itself. Auto-runs anything not yet simulated
    first, then completes the race weekend exactly like any other race."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        result, session = api.api_speedweeks_run_race(pending, hold=hold)
        if result is None:
            raise HTTPException(status_code=409, detail="Season is already complete.")
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_RACE_SESSION_KEY] = session
    return result


# ---------------------------------------------------------------------------
# Standings / Schedule
# ---------------------------------------------------------------------------

@app.get("/api/standings")
def standings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_standings()


@app.get("/api/standings/extra")
def standings_extra(kind: str = "cup", year: Optional[int] = None):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_standings_extra(kind, year)


@app.get("/api/standings/non-chase")
def non_chase_standings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_non_chase_standings()


@app.get("/api/standings/chase-stats")
def chase_stats():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_chase_stats()
    if result is None:
        raise HTTPException(status_code=409, detail="The Chase hasn't started yet.")
    return result


@app.get("/api/schedule")
def schedule():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_schedule()


@app.get("/api/clash-results")
def clash_results():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_clash_results()
    if result is None:
        raise HTTPException(status_code=404, detail="The Clash hasn't been run yet this season.")
    return result


@app.get("/api/schedule/{race_index}")
def race_result_detail(race_index: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_race_result_detail(race_index)
    if result is None:
        raise HTTPException(status_code=404, detail="That race has not been completed yet.")
    return result


@app.get("/api/history/race-result/{year}/{race_index}")
def race_result_detail_by_year(year: int, race_index: int):
    """Year-aware version of /api/schedule/{race_index}, for historical
    races from any completed season -- used by Race Winner Lookup's
    by-track results, which can span many different years."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_race_result_detail_by_year(year, race_index)
    if result is None:
        raise HTTPException(status_code=404, detail="No race result found for that year and race.")
    return result


# ---------------------------------------------------------------------------
# Offseason / Silly Season
# ---------------------------------------------------------------------------

@app.get("/api/offseason-status")
def offseason_status():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_offseason_status()


@app.post("/api/silly-season/run")
def run_silly_season():
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        year_before = engine_current_year()
        status = api.api_offseason_status()
        if not status["season_complete"]:
            raise HTTPException(
                status_code=409,
                detail="The season isn't finished yet. Complete all race weekends first.",
            )
        result = api.api_run_silly_season()
        CURRENT_STATE = dump_state_keeping_race_weekend()
        result = maybe_autosave_after_seasons(year_before, result)
    return result


# ---------------------------------------------------------------------------
# Skip Ahead
# ---------------------------------------------------------------------------

class SkipAheadRacesRequest(BaseModel):
    races: int


class SkipAheadYearsRequest(BaseModel):
    years: int


@app.post("/api/skip-ahead/races")
def skip_ahead_races(req: SkipAheadRacesRequest):
    """Simulate forward by a fixed number of races. If the count runs past
    the end of the current season, the offseason runs automatically and
    simulation continues into the next season -- same as if you'd clicked
    'Run Silly Season' and kept going. Used for 'Sim 6 Races', 'Sim
    Half-Season', 'Sim to End of Season', and 'Sim to Chase', which the
    frontend computes as specific race counts before calling this."""
    global CURRENT_STATE
    require_active_game()
    if req.races <= 0:
        raise HTTPException(status_code=400, detail="Number of races must be positive.")
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        year_before = engine_current_year()
        result = api.api_skip_ahead_races(req.races)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        result = maybe_autosave_after_seasons(year_before, result)
    return result


@app.post("/api/skip-ahead/stop")
def skip_ahead_stop():
    """Stop a running Skip Ahead after the race (or offseason) it's on.
    Doesn't take the game lock -- the running sim is holding it."""
    require_active_game()
    api.request_skip_ahead_stop()
    return {"ok": True}


@app.post("/api/skip-ahead/years")
def skip_ahead_years(req: SkipAheadYearsRequest):
    """Simulate forward by N full seasons (races + offseason each),
    capped at api.MAX_SKIP_YEARS. Used for 'Skip Way Ahead'."""
    global CURRENT_STATE
    require_active_game()
    if req.years <= 0:
        raise HTTPException(status_code=400, detail="Number of years must be positive.")
    if req.years > api.MAX_SKIP_YEARS:
        raise HTTPException(
            status_code=400,
            detail=f"Can't simulate more than {api.MAX_SKIP_YEARS} years at once.",
        )
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        year_before = engine_current_year()
        result = api.api_skip_ahead_years(req.years)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        result = maybe_autosave_after_seasons(year_before, result)
    return result


class SkipAheadStartRequest(BaseModel):
    mode: str  # "races" | "years" | "to"
    races: Optional[int] = None
    years: Optional[int] = None
    year: Optional[int] = None
    race: Optional[int] = None


@app.post("/api/skip-ahead/start")
def skip_ahead_start(req: SkipAheadStartRequest):
    """Set up a Skip Ahead that the app then runs with repeated
    /api/skip-ahead/step calls (showing progress in between, and letting
    Stop Sim in). Same validation as the one-call versions."""
    global CURRENT_STATE, SKIP_STARTED_YEAR
    require_active_game()
    if req.mode == "races" and (req.races or 0) <= 0:
        raise HTTPException(status_code=400, detail="Number of races must be positive.")
    if req.mode == "years":
        if (req.years or 0) <= 0:
            raise HTTPException(status_code=400, detail="Number of years must be positive.")
        if req.years > api.MAX_SKIP_YEARS:
            raise HTTPException(status_code=400, detail=f"Can't simulate more than {api.MAX_SKIP_YEARS} years at once.")
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_skip_ahead_start(req.mode, races=req.races, years=req.years, year=req.year, race=req.race)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        SKIP_STARTED_YEAR = engine_current_year()
    return result


# The year the Skip Ahead in progress began: it autosaves once, when it's
# done (or stopped), if it finished a season -- not after every season.
SKIP_STARTED_YEAR: Optional[int] = None


@app.post("/api/skip-ahead/step")
def skip_ahead_step():
    """Run the current Skip Ahead for a moment (see api_skip_ahead_step)."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        year_before = engine_current_year()
        result, error = api.api_skip_ahead_step()
        if error:
            raise HTTPException(status_code=409, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        if result.get("done"):
            result = maybe_autosave_after_seasons(SKIP_STARTED_YEAR or year_before, result)
    return result


class SkipAheadToRequest(BaseModel):
    year: int
    race: int = 1

@app.post("/api/skip-ahead/to")
def skip_ahead_to(req: SkipAheadToRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        year_before = engine_current_year()
        result = api.api_skip_ahead_to(req.year, req.race)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        result = maybe_autosave_after_seasons(year_before, result)
    return result


@app.get("/api/standings/owner")
def owner_standings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_owner_standings()


@app.get("/api/standings/manufacturer")
def manufacturer_standings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_manufacturer_standings()


@app.get("/api/manufacturer/{manufacturer}")
def manufacturer_lookup(manufacturer: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_manufacturer_lookup(manufacturer)
    if result is None:
        raise HTTPException(status_code=404, detail="No manufacturer found.")
    return result


@app.get("/api/standings/roty")
def roty_standings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_roty_standings()


@app.get("/api/manufacturers")
def manufacturers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_manufacturer_teams()


# ---------------------------------------------------------------------------
# Throwback Lab (Editor) -- custom throwback schemes stored app-wide, so they
# apply to every league, not just the one that's loaded.
# ---------------------------------------------------------------------------

THROWBACK_LAB_SETTING = "throwback_lab"
_throwback_cache = None


def get_lab_throwbacks():
    global _throwback_cache
    if _throwback_cache is None:
        _throwback_cache = db.get_app_setting(THROWBACK_LAB_SETTING, []) or []
    return _throwback_cache


def _save_lab_throwbacks(items):
    global _throwback_cache
    items = api.sort_throwbacks(items)
    db.set_app_setting(THROWBACK_LAB_SETTING, items)
    _throwback_cache = items
    return items


engine.custom_throwbacks_provider = get_lab_throwbacks


class ThrowbackRequest(BaseModel):
    id: Optional[str] = None
    number: Optional[str] = None
    year: Optional[int] = None
    driver: Optional[str] = None
    colors: Optional[dict] = None


class ThrowbackImportRequest(BaseModel):
    data: dict


def _throwback_lab_payload():
    payload = {
        "throwbacks": get_lab_throwbacks(),
        "base": api.sort_throwbacks(engine.BASE_THROWBACKS),
        "export_type": api.THROWBACK_EXPORT_TYPE,
        "league": None,
    }
    if CURRENT_STATE is not None:
        with game_lock:
            state.load_state(CURRENT_STATE)
            payload["league"] = api.api_league_throwback_schemes()
    return payload


@app.get("/api/throwback-lab")
def throwback_lab():
    return _throwback_lab_payload()


@app.post("/api/throwback-lab/add")
def throwback_lab_add(req: ThrowbackRequest):
    item, error = api.clean_throwback(req.model_dump())
    if error:
        raise HTTPException(status_code=400, detail=error)
    import uuid
    item["id"] = uuid.uuid4().hex
    _save_lab_throwbacks(get_lab_throwbacks() + [item])
    return _throwback_lab_payload()


@app.post("/api/throwback-lab/update")
def throwback_lab_update(req: ThrowbackRequest):
    items = get_lab_throwbacks()
    if not any(t.get("id") == req.id for t in items):
        raise HTTPException(status_code=404, detail="That throwback no longer exists.")
    item, error = api.clean_throwback(req.model_dump())
    if error:
        raise HTTPException(status_code=400, detail=error)
    item["id"] = req.id
    _save_lab_throwbacks([item if t.get("id") == req.id else t for t in items])
    return _throwback_lab_payload()


@app.post("/api/throwback-lab/delete")
def throwback_lab_delete(req: ThrowbackRequest):
    _save_lab_throwbacks([t for t in get_lab_throwbacks() if t.get("id") != req.id])
    return _throwback_lab_payload()


@app.post("/api/throwback-lab/import")
def throwback_lab_import(req: ThrowbackImportRequest):
    data = req.data
    if isinstance(data, dict) and data.get("type") not in (None, api.THROWBACK_EXPORT_TYPE):
        raise HTTPException(status_code=400, detail="That file isn't a throwback export.")
    merged, added, skipped, error = api.merge_imported_throwbacks(get_lab_throwbacks(), data)
    if error:
        raise HTTPException(status_code=400, detail=error)
    _save_lab_throwbacks(merged)
    result = _throwback_lab_payload()
    result["imported"] = {"added": added, "skipped": skipped}
    return result


@app.get("/api/history/manufacturers")
def history_manufacturers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_manufacturer_history()


@app.get("/api/history/allstar-winners")
def history_allstar_winners():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_allstar_winners()


@app.get("/api/history/clash-winners")
def history_clash_winners():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_history_clash_winners()


@app.get("/api/history/duel-winners")
def history_duel_winners():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_history_duel_winners()


@app.get("/api/history/exhibition-results/{kind}/{year}")
def history_exhibition_results(kind: str, year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_exhibition_results(kind, year)
    if result is None:
        raise HTTPException(status_code=404, detail="No results on record for that race.")
    return result


@app.get("/api/history/regular-season-champs")
def history_regular_season_champs():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_regular_season_champs()


@app.get("/api/history/hall-of-fame")
def history_hall_of_fame():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_hall_of_fame()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/hof/pending-vote")
def hof_pending_vote():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_hof_pending_vote()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/hof/vote-available")
def hof_vote_available():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_hof_vote_available()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"available": result}


class HofVoteRequest(BaseModel):
    drivers: list

@app.post("/api/hof/vote")
def hof_vote(req: HofVoteRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_hof_cast_vote(req.drivers)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/hof/auto-induct")
def hof_auto_induct():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_hof_auto_induct()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/hof/dismiss")
def hof_dismiss():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        api.api_hof_dismiss()
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"ok": True}


# ---------------------------------------------------------------------------
# History menu
# ---------------------------------------------------------------------------

@app.get("/api/history/driver/search")
def history_driver_search(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_search_drivers_for_lookup(q)


@app.get("/api/history/driver/{driver_name}/extra")
def history_driver_extra(driver_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_driver_extra_stats(driver_name)


@app.get("/api/history/driver/{driver_name}")
def history_driver(driver_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_driver_lookup(driver_name)
    if result is None:
        raise HTTPException(status_code=404, detail="No driver found.")
    return result


@app.get("/api/history/standings/{year}")
def history_standings(year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_standings_lookup(year)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No standings history found for {year}.")
    return result


@app.get("/api/history/standings-tabs/{year}")
def history_standings_tabs(year: int):
    """Every standings tab (Cup, Chase Stats, Non-Chase, Manufacturer,
    Rookie of the Year, National, Truck) for a completed season."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_season_standings_tabs(year)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No standings history found for {year}.")
    return result


@app.get("/api/history/series")
def history_series():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_series_history()


@app.get("/api/history/race-winner/by-year/{year}")
def history_race_winner_by_year(year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_race_winner_lookup_by_year(year)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No race winner history found for {year}.")
    return result


@app.get("/api/history/race-winner/by-track")
def history_race_winner_by_track(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_winner_lookup_by_track(q)


@app.get("/api/history/race-winner/multi")
def history_race_winner_multi(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_winner_multi_search(q)


@app.get("/api/history/race-winner/by-driver")
def history_race_winner_by_driver(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_winner_lookup_by_driver(q)


@app.get("/api/history/race-winner/lower/{series}")
def history_race_winner_lower(series: str, q: str = ""):
    require_active_game()
    if series not in ("national", "truck", "arca", "ev", "junior"):
        raise HTTPException(status_code=404, detail="Unknown series.")
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_winner_lookup_lower(series, q)


@app.get("/api/history/tracks")
def history_tracks(series: str = "cup"):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_track_history(series)


@app.get("/api/history/tracks/{track_name}")
def history_track_detail(track_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_track_history_detail(track_name)


@app.get("/api/history/classics")
def history_classics():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_nascar_classics()


@app.get("/api/history/classics/catalog")
def history_classics_catalog():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_classics_catalog()


@app.get("/api/history/classics/races")
def history_classics_races(year: int, series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_classics_races(year, series)


@app.get("/api/history/race-winner/by-race-name")
def history_race_winner_by_race_name(q: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_race_winner_lookup_by_race_name(q)


@app.get("/api/history/documentary")
def history_documentary(year: Optional[int] = None):
    """A finished season's documentary (the latest one without a year)."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        have = documentary.years()
        if not have:
            return {"years": []}
        result = documentary.documentary(year or have[0])
    if result is None:
        raise HTTPException(status_code=404, detail=f"There's no documentary for {year}.")
    return result


@app.get("/api/history/driver-documentary")
def history_driver_documentary(id: Optional[str] = None, list_only: bool = False):
    """A driver's documentary (the latest one without an id), and which others there are."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        have = driver_documentary.films()
        if list_only or not have:
            return {"films": have}
        result = driver_documentary.film(id or have[0]["id"])
    if result is None:
        raise HTTPException(status_code=404, detail="That documentary isn't out.")
    return result


@app.get("/api/history/season-recap-latest")
def history_season_recap_latest():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_season_recap_latest()


@app.get("/api/history/series-moves/{year}")
def history_series_moves(year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_series_moves(year)


@app.get("/api/paint-schemes/seasons")
def paint_scheme_seasons():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_paint_scheme_seasons()


@app.get("/api/paint-schemes/{year}/{series}")
def paint_schemes(year: int, series: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_paint_schemes(year, series)
        if error:
            raise HTTPException(status_code=404, detail=error)
        return result


@app.get("/api/rumor-tracker")
def rumor_tracker():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_rumor_tracker()
        CURRENT_STATE = dump_state_keeping_race_weekend()
        return result


@app.get("/api/history/season-recap/{year}")
def history_season_recap(year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_season_recap_lookup(year)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No season recap found for {year}.")
    return result


@app.get("/api/history/driver-index")
def history_driver_index():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_driver_lookup_index()


@app.get("/api/history/team-index")
def history_team_index():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_team_lookup_index()


@app.get("/api/history/team/{team_name}")
def history_team(team_name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_team_lookup(team_name)
    if result is None:
        raise HTTPException(status_code=404, detail="No team found.")
    return result


@app.get("/api/history/misc/dominant-races")
def history_misc_dominant_races():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_dominant_races()


@app.get("/api/history/misc/pole-awards")
def history_misc_pole_awards():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_pole_awards()


@app.get("/api/history/misc/flips")
def history_misc_flips(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_flips(all_series=all_series)


@app.get("/api/history/misc/photo-finishes")
def history_misc_photo_finishes(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_photo_finishes(all_series=all_series)


@app.get("/api/history/misc/injuries")
def history_misc_injuries(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_injury_history(all_series=all_series)


@app.get("/api/history/misc/suspensions")
def history_misc_suspensions(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_suspension_history(all_series=all_series)


@app.get("/api/history/misc/rookies-of-the-year")
def history_misc_rookies_of_the_year():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_rookies_of_the_year()


@app.get("/api/history/misc/iron-man-streaks")
def history_misc_iron_man_streaks():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_iron_man_streaks()


@app.get("/api/history/misc/win-streaks")
def history_misc_win_streaks():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_win_streaks()


@app.get("/api/history/misc/winless-streaks")
def history_misc_winless_streaks():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_winless_streaks()


@app.get("/api/history/misc/transfers")
def history_misc_transfers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_transfer_history()


@app.get("/api/known-driver-names")
def known_driver_names():
    """Every active/prospect/retired/historical driver name, for frontend
    views that highlight driver names inside free text (HighlightedText)
    but don't already get the list bundled into their main response."""
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_known_driver_names()


@app.get("/api/history/misc/first-time-winners")
def history_misc_first_time_winners():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_first_time_winners()


@app.get("/api/history/misc/weekend-sweeps")
def history_misc_weekend_sweeps():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_weekend_sweeps()


@app.get("/api/history/misc/points-leaders")
def history_misc_points_leaders():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_points_leaders()


@app.get("/api/history/misc/other-format-champions")
def history_misc_other_format_champions():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_other_format_champions()


@app.get("/api/history/misc/colleges")
def history_misc_colleges():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_colleges()


@app.get("/api/history/misc/defunct-series")
def history_misc_defunct_series():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_defunct_series()


@app.get("/api/history/misc/most-popular-driver")
def history_misc_most_popular_driver():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_most_popular_driver()


@app.get("/api/history/misc/car-generations")
def history_misc_car_generations():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_car_generations()


@app.get("/api/history/misc/crown-jewels")
def history_misc_crown_jewels():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_crown_jewels()


@app.get("/api/history/misc/razzies")
def history_misc_razzies():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_razzies()


@app.get("/api/history/misc/rookie-classes")
def history_misc_rookie_classes():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_rookie_classes()


@app.get("/api/history/misc/schedule-changes")
def history_misc_schedule_changes():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_schedule_changes()


@app.get("/api/history/misc/disqualifications")
def history_misc_disqualifications(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_disqualifications(all_series=all_series)


@app.get("/api/history/misc/one-two-finishes")
def history_misc_one_two_finishes():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_one_two_finishes()


@app.get("/api/history/misc/grand-slams")
def history_misc_grand_slams():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_grand_slams()


@app.get("/api/history/misc/six-degrees")
def history_misc_six_degrees(first: Optional[str] = None, second: Optional[str] = None):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_six_degrees(first, second)


@app.get("/api/history/compare")
def history_compare(a: str = "", b: str = ""):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        pairs = driver_stats.suggestions()
        if not a and not b:
            return {"suggestions": pairs, "comparison": driver_stats.compare(*pairs[0]) if pairs else None}
        result = driver_stats.compare(a, b)
        if not result:
            raise HTTPException(status_code=404, detail="Pick two different drivers from the list.")
        return {"suggestions": pairs, "comparison": result}


@app.get("/api/history/record-watch")
def history_record_watch():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return driver_stats.record_watch()


@app.get("/api/crew-chiefs")
def crew_chiefs_page():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return crew_chiefs.page()


@app.get("/api/crew-chiefs/{cc_id}")
def crew_chief_profile(cc_id: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = crew_chiefs.profile(cc_id)
        if not result:
            raise HTTPException(status_code=404, detail="That crew chief has left the sport.")
        return result


@app.get("/api/rivalries")
def rivalries_page():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_rivalries()


@app.get("/api/rivalries/{pair_id}")
def rivalry_story(pair_id: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result = api.api_rivalry(pair_id)
        if not result:
            raise HTTPException(status_code=404, detail="That rivalry isn't around anymore.")
        return result


@app.get("/api/history/misc/families")
def history_misc_families():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_families()


@app.get("/api/history/misc/post-race-fights")
def history_misc_post_race_fights(all_series: bool = False):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_post_race_fights(all_series=all_series)


@app.get("/api/history/misc/female-drivers")
def history_misc_female_drivers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_misc_female_drivers()


@app.get("/api/history/all-time-records")
def history_all_time_records():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_all_time_records()


# ---------------------------------------------------------------------------
# Save / Load
# ---------------------------------------------------------------------------

class SaveRequest(BaseModel):
    slot_name: str


@app.post("/api/save")
def save_game(req: SaveRequest):
    global CURRENT_SLOT_NAME
    require_active_game()
    slot_name = req.slot_name.strip()
    if not slot_name:
        raise HTTPException(status_code=400, detail="Save name cannot be empty.")
    with game_lock:
        state.load_state(CURRENT_STATE)
        db.save_game_state(slot_name, CURRENT_STATE, CURRENT_STATE["current_year"], CURRENT_STATE["current_race"])
        CURRENT_SLOT_NAME = slot_name
        note_saved(slot_name)
    return {"saved": True, "slot_name": slot_name}


@app.get("/api/save-status")
def save_status():
    """The league in progress: which save it belongs to, when it was last
    saved, and whether it's changed since."""
    if CURRENT_STATE is None:
        return {"active": False}
    return {"active": True, "slot_name": CURRENT_SLOT_NAME, "last_saved": LAST_SAVED, "unsaved": bool(UNSAVED_CHANGES),
            "year": CURRENT_STATE.get("current_year"), "race": CURRENT_STATE.get("current_race"),
            "races": len(CURRENT_STATE.get("schedule") or [])}


def _note_loaded(slot_name):
    """Just opened from a save: nothing to lose yet."""
    global LAST_SAVED, UNSAVED_CHANGES
    info = next((s for s in db.list_saves() if s.get("slot_name") == slot_name), {})
    LAST_SAVED = {"slot_name": slot_name, "at": info.get("updated_at"),
                  "year": CURRENT_STATE.get("current_year"), "race": CURRENT_STATE.get("current_race")}
    UNSAVED_CHANGES = False


@app.get("/api/saves")
def list_saves():
    return db.list_saves()


@app.post("/api/load")
def load_game(req: SaveRequest):
    global CURRENT_STATE, CURRENT_SLOT_NAME
    slot_name = req.slot_name.strip()
    if not db.save_exists(slot_name):
        raise HTTPException(status_code=404, detail=f"No save found named '{slot_name}'.")
    if RESTORE_AFTER_FAILURE is not None:
        return _load_game_in_browser(slot_name)
    loaded = db.load_game_state(slot_name)
    if loaded is None:
        raise HTTPException(status_code=404, detail=f"No save found named '{slot_name}'.")
    with game_lock:
        state.load_state(loaded)
        CURRENT_STATE = state.dump_state()
        # A save made mid-race-weekend reopens where it left off.
        for key in (state.PENDING_RACE_SESSION_KEY, state.PENDING_ALLSTAR_SESSION_KEY):
            CURRENT_STATE[key] = loaded.get(key)
        CURRENT_SLOT_NAME = slot_name
        _note_loaded(slot_name)
        result = api.api_menu_state()
    return result


def _load_game_in_browser(slot_name):
    """The browser version's load. A phone can run out of memory opening a
    long league; when it does, nothing is written anywhere -- the save file
    is only ever read here -- and the league in progress comes back from
    storage, so neither is harmed."""
    global CURRENT_STATE, CURRENT_SLOT_NAME
    import gc
    # Let go of the league in progress before reading the save, so a phone
    # never holds two long leagues at once (it's already kept in storage).
    with game_lock:
        CURRENT_STATE = None
        state.release_state()
    gc.collect()
    loaded = None
    try:
        loaded = db.load_game_state(slot_name)
        if loaded is None:
            raise HTTPException(status_code=400, detail=f"The save '{slot_name}' couldn't be read.")
        # The engine is done with the file: free its copy in memory now
        # (the browser keeps the save in its own storage).
        db.release_save_file_copy(slot_name)
        with game_lock:
            state.load_state(loaded)
            CURRENT_STATE = state.dump_state()
            for key in (state.PENDING_RACE_SESSION_KEY, state.PENDING_ALLSTAR_SESSION_KEY):
                CURRENT_STATE[key] = loaded.get(key)
            CURRENT_SLOT_NAME = slot_name
            _note_loaded(slot_name)
            return api.api_menu_state()
    except BaseException as exc:
        out_of_memory = isinstance(exc, MemoryError)
        loaded = None
        with game_lock:
            CURRENT_STATE = None
            state.release_state()
        gc.collect()
        RESTORE_AFTER_FAILURE()
        if out_of_memory:
            raise HTTPException(status_code=507, detail=(
                f"Not enough memory to open '{slot_name}' right now. The save is unharmed: "
                "close and reopen the app, then load it before doing anything else."))
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=400, detail=f"The save '{slot_name}' couldn't be read.")


SAVE_FILE_FORMAT = "nmanager-save"


@app.get("/api/saves/{slot_name}/export")
def export_save(slot_name: str):
    """A save slot as a file the player can keep as a backup or open on
    another device (Import Save)."""
    live = db.load_game_state(slot_name)
    if live is None:
        raise HTTPException(status_code=404, detail=f"No save found named '{slot_name}'.")
    loaded = state.serialize_for_json(live)
    info = next((s for s in db.list_saves() if s.get("slot_name") == slot_name), {})
    return {
        "format": SAVE_FILE_FORMAT,
        "version": 1,
        "slot_name": slot_name,
        "current_year": info.get("current_year", loaded.get("current_year")),
        "current_race": info.get("current_race", loaded.get("current_race")),
        "state": loaded,
    }


class SaveImportRequest(BaseModel):
    slot_name: str
    data: dict


@app.post("/api/saves/import")
def import_save(req: SaveImportRequest):
    """Add a save file (from Export) as a save slot."""
    slot_name = req.slot_name.strip()
    if not slot_name:
        raise HTTPException(status_code=400, detail="Save name cannot be empty.")
    data = req.data or {}
    saved_state = data.get("state") if data.get("format") == SAVE_FILE_FORMAT else None
    if not isinstance(saved_state, dict) or "current_year" not in saved_state:
        raise HTTPException(status_code=400, detail="That file isn't an NManager save.")
    try:
        live = state.deserialize_from_json(saved_state, copy=False)  # make sure it opens before keeping it
    except Exception:
        raise HTTPException(status_code=400, detail="That save file couldn't be read.")
    db.save_game_state(slot_name, live, live.get("current_year"), live.get("current_race", 0))
    return {"imported": True, "slot_name": slot_name}


@app.delete("/api/saves/{slot_name}")
def delete_save(slot_name: str):
    deleted = db.delete_save(slot_name)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"No save found named '{slot_name}'.")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# All-Star Race
# ---------------------------------------------------------------------------

class FanVoteRequest(BaseModel):
    chosen_driver: str


@app.get("/api/allstar/status")
def allstar_status():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY)
        result = api.api_allstar_status(pending)
    return result


@app.post("/api/allstar/run-open")
def allstar_run_open():
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY)
        updated = api.api_allstar_run_open(pending)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_ALLSTAR_SESSION_KEY] = updated
    return api.api_allstar_status(updated)


@app.post("/api/allstar/fan-vote")
def allstar_fan_vote(req: FanVoteRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY)
        updated = api.api_allstar_cast_fan_vote(pending, req.chosen_driver)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_ALLSTAR_SESSION_KEY] = updated
    return api.api_allstar_status(updated)


@app.get("/api/allstar/overview")
def allstar_overview():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_allstar_overview(CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY))


@app.post("/api/allstar/finish")
def allstar_finish():
    """NEXT WEEKEND on the All-Star weekend: run whatever's left."""
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY)
        updated = api.api_allstar_finish(pending)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_ALLSTAR_SESSION_KEY] = updated
    return api.api_allstar_status(updated)


@app.post("/api/allstar/run-race")
def allstar_run_race():
    global CURRENT_STATE
    require_active_game()
    with game_lock, guarded_state():
        state.load_state(CURRENT_STATE)
        pending = CURRENT_STATE.get(state.PENDING_ALLSTAR_SESSION_KEY)
        updated = api.api_allstar_run_race(pending)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        CURRENT_STATE[state.PENDING_ALLSTAR_SESSION_KEY] = updated
    return api.api_allstar_status(updated)


# ---------------------------------------------------------------------------
# Editor
# ---------------------------------------------------------------------------

class DriverUpdateRequest(BaseModel):
    updates: dict


class TeamUpdateRequest(BaseModel):
    updates: dict


class MoveDriverRequest(BaseModel):
    team_name: str
    seat_number: str = None


@app.get("/api/editor/drivers")
def editor_get_drivers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_drivers()


@app.get("/api/editor/name-lists")
def editor_name_lists():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_name_lists()


@app.get("/api/editor/teams")
def editor_get_teams():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_teams()


@app.get("/api/editor/daytona-one-off-drivers")
def editor_daytona_one_off_drivers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_daytona_one_off_drivers()


@app.get("/api/editor/tracks")
def editor_get_tracks():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_tracks()


class TrackUpdateRequest(BaseModel):
    pool: str
    index: int
    updates: dict


@app.post("/api/editor/tracks/update")
def editor_update_track(req: TrackUpdateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_update_track(req.pool, req.index, req.updates)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class TrackAddRequest(BaseModel):
    pool: str
    track: dict


@app.post("/api/editor/tracks/add")
def editor_add_track(req: TrackAddRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_add_track(req.pool, req.track)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class TrackDeleteRequest(BaseModel):
    pool: str
    index: int


@app.post("/api/editor/tracks/delete")
def editor_delete_track(req: TrackDeleteRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        ok, error = api.api_editor_delete_track(req.pool, req.index)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"ok": ok}


@app.get("/api/editor/schedule")
def editor_get_schedule():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_schedule()


class ScheduleSaveRequest(BaseModel):
    weeks: list
    allstar_before_race: Optional[int] = None


@app.post("/api/editor/schedule")
def editor_save_schedule(req: ScheduleSaveRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_save_schedule(req.weeks, req.allstar_before_race)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/editor/track-catalog")
def editor_get_track_catalog():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_track_catalog()


class TrackInfoRequest(BaseModel):
    track: str
    updates: dict


@app.post("/api/editor/track-catalog/track")
def editor_update_track_info(req: TrackInfoRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_update_track_info(req.track, req.updates)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class RaceInfoRequest(BaseModel):
    race_name: str
    updates: dict


@app.post("/api/editor/track-catalog/race")
def editor_update_race_info(req: RaceInfoRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_update_race_info(req.race_name, req.updates)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class CatalogRaceAddRequest(BaseModel):
    track: str
    race: dict


@app.post("/api/editor/track-catalog/race/add")
def editor_add_catalog_race(req: CatalogRaceAddRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_add_catalog_race(req.track, req.race)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class CatalogRaceDeleteRequest(BaseModel):
    race_name: str


@app.post("/api/editor/track-catalog/race/delete")
def editor_delete_catalog_race(req: CatalogRaceDeleteRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_delete_catalog_race(req.race_name)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/editor/free-agents")
def editor_get_free_agents():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_free_agents()


@app.post("/api/editor/driver/{driver_name}")
def editor_update_driver(driver_name: str, req: DriverUpdateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_update_driver(driver_name, req.updates)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/editor/team/{team_name}")
def editor_update_team(team_name: str, req: TeamUpdateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_update_team(team_name, req.updates)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        pending = CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY)
        if (req.updates or {}).get("daytona_one_offs") is not None and api.is_current_race_session(pending) \
                and not pending.get("qualifying_done"):
            # Daytona 500 entry list not locked in yet: rebuild it with the change.
            pending.pop("entry_list", None)
    return result


@app.post("/api/editor/move-driver/{driver_name}")
def editor_move_driver(driver_name: str, req: MoveDriverRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_move_driver_to_team(driver_name, req.team_name, req.seat_number)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class PromoteProspectRequest(BaseModel):
    team_name: str
    seat_number: Optional[str] = None


@app.post("/api/editor/promote-prospect/{prospect_name}")
def editor_promote_prospect(prospect_name: str, req: PromoteProspectRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_promote_prospect_to_team(prospect_name, req.team_name, req.seat_number)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class CreateEditorTeamRequest(BaseModel):
    team: dict


class ManufacturerEditRequest(BaseModel):
    data: Optional[dict] = None


@app.get("/api/editor/manufacturers")
def editor_manufacturers():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_manufacturers()


def _editor_make_change(fn, *args):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = fn(*args)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/editor/manufacturers/create")
def editor_create_manufacturer(req: ManufacturerEditRequest):
    return _editor_make_change(api.api_editor_create_manufacturer, req.data or {})


@app.post("/api/editor/manufacturers/update/{make}")
def editor_update_manufacturer(make: str, req: ManufacturerEditRequest):
    return _editor_make_change(api.api_editor_update_manufacturer, make, req.data or {})


@app.get("/api/college/{name}")
def college_page(name: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_college(name)
        if error:
            raise HTTPException(status_code=404, detail=error)
        return result


@app.get("/api/commissioner/college")
def college_settings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_college_settings()


@app.post("/api/commissioner/college")
def update_college_settings(req: ManufacturerEditRequest):
    return _editor_make_change(api.api_set_college_settings, req.data or {})


@app.post("/api/editor/manufacturers/delete/{make}")
def editor_delete_manufacturer(make: str):
    return _editor_make_change(api.api_editor_delete_manufacturer, make)


@app.post("/api/editor/teams/create")
def editor_create_team(req: CreateEditorTeamRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_create_team(req.team)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/editor/teams/close/{team_name}")
def editor_close_team(team_name: str):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        ok, error = api.api_editor_close_team(team_name)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"ok": ok}


@app.post("/api/editor/teams/reopen/{team_name}")
def editor_reopen_team(team_name: str):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        ok, error = api.api_editor_reopen_team(team_name)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"ok": ok}


@app.post("/api/editor/teams/add-car/{team_name}")
def editor_add_car(team_name: str):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_editor_add_car_to_team(team_name)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class RemoveCarRequest(BaseModel):
    seat_number: str


@app.post("/api/editor/teams/remove-car/{team_name}")
def editor_remove_car(team_name: str, req: RemoveCarRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        ok, error = api.api_editor_remove_car_from_team(team_name, req.seat_number)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"ok": ok}


@app.get("/api/editor/silly-season")
def editor_silly_season():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_editor_get_silly_season_events()


# ---------------------------------------------------------------------------
# Commissioner Mode
# ---------------------------------------------------------------------------

@app.get("/api/commissioner/status")
def commissioner_status():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_commissioner_status()


class CommissionerConstraintRequest(BaseModel):
    type: str  # "keep_driver_at_team" | "protect_team"
    driver: Optional[str] = None
    team: Optional[str] = None


@app.post("/api/commissioner/constraint")
def add_commissioner_constraint(req: CommissionerConstraintRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_add_commissioner_constraint(req.type, req.driver, req.team)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.delete("/api/commissioner/constraint")
def remove_commissioner_constraint(req: CommissionerConstraintRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_remove_commissioner_constraint(req.type, req.driver, req.team)
        if error:
            raise HTTPException(status_code=404, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class CommissionerRulesRequest(BaseModel):
    rules: dict


@app.post("/api/commissioner/rules")
def update_commissioner_rules(req: CommissionerRulesRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_update_commissioner_rules(req.rules)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class EvolutionRequest(BaseModel):
    changes: dict


@app.get("/api/league-evolution")
def league_evolution_settings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return evolution.settings()


@app.post("/api/league-evolution")
def update_league_evolution(req: EvolutionRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        error = evolution.update(req.changes or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
        return evolution.settings()


class CommissionerFormatRequest(BaseModel):
    championship_format: Optional[str] = None
    race_field_size: Optional[int] = None
    chase_field_size: Optional[int] = None
    points_system: Optional[list] = None
    stage_points_system: Optional[list] = None
    charter_system_enabled: Optional[bool] = None
    silly_season_enabled: Optional[bool] = None
    stages_enabled: Optional[bool] = None
    stage_cautions_enabled: Optional[bool] = None
    national_chase_field_size: Optional[int] = None
    truck_chase_field_size: Optional[int] = None
    chase_seed_points: Optional[list] = None
    max_team_cars: Optional[int] = None
    max_team_charters: Optional[int] = None


@app.post("/api/commissioner/format")
def update_commissioner_format(req: CommissionerFormatRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_commissioner_update_format(
            championship_format=req.championship_format,
            race_field_size=req.race_field_size,
            chase_field_size=req.chase_field_size,
            points_system=req.points_system,
            stage_points_system=req.stage_points_system,
            charter_system_enabled=req.charter_system_enabled,
            silly_season_enabled=req.silly_season_enabled,
            stages_enabled=req.stages_enabled,
            stage_cautions_enabled=req.stage_cautions_enabled,
            national_chase_field_size=req.national_chase_field_size,
            truck_chase_field_size=req.truck_chase_field_size,
            chase_seed_points=req.chase_seed_points,
            max_team_cars=req.max_team_cars,
            max_team_charters=req.max_team_charters,
        )
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/series")
def series_info():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_series_info()


class SeriesUpdateRequest(BaseModel):
    key: str
    name: Optional[str] = None
    enabled: Optional[bool] = None


@app.post("/api/commissioner/series")
def update_series(req: SeriesUpdateRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_update_series(req.key, name=req.name, enabled=req.enabled)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class ExtraSeriesRequest(BaseModel):
    key: Optional[str] = None
    data: Optional[dict] = None


@app.post("/api/commissioner/extra-series/{action}")
def extra_series_action(action: str, req: ExtraSeriesRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_extra_series_action(action, req.key, req.data or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        if action != "get":
            CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/commissioner/series-export/{key}")
def export_series(key: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_export_series(key)
        if error:
            raise HTTPException(status_code=400, detail=error)
        return result


@app.post("/api/commissioner/series-import")
def import_series(req: ExtraSeriesRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_import_series(req.data or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


def _with_qualifying_done(view):
    """The weekend challenge, saying whether this week's Cup qualifying has
    already run (so a qualifying boost no longer counts)."""
    if view:
        view["qualifying_done"] = api.cup_qualifying_done(CURRENT_STATE.get(state.PENDING_RACE_SESSION_KEY))
    return view


@app.get("/api/team/minigame")
def team_minigame():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return {"minigame": _with_qualifying_done(engine.minigame_view())}


@app.post("/api/team/minigame")
def team_minigame_play(req: ExtraSeriesRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        view, error = engine.play_minigame((req.data or {}).get("action") or "play", req.data or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        view = _with_qualifying_done(view)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return {"minigame": view}


@app.post("/api/editor/track-pool")
def editor_set_track_pool(req: ExtraSeriesRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        data = req.data or {}
        result, error = api.api_editor_set_track_pool(data.get("track"), data.get("include"))
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/history/olympic-medals")
def history_olympic_medals():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_olympic_medals()


@app.get("/api/driver-countries")
def driver_countries():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_driver_countries()


@app.get("/api/commissioner/series-settings")
def series_settings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_series_settings()


class SeriesSettingsRequest(BaseModel):
    data: Optional[dict] = None


@app.post("/api/history/misc/car-generations/{gen}/name")
def rename_car_generation(gen: int, req: SeriesSettingsRequest):
    return _editor_make_change(lambda data: api.api_rename_car_generation(gen, (data or {}).get("name")), req.data or {})


@app.get("/api/special-event/{key}/field")
def special_event_field(key: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_special_event_field(key)


@app.post("/api/special-event/prelude/heats")
def prelude_heats():
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_prelude_heats(True)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/special-event/{key}/run")
def special_event_run(key: str):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_run_special_event(key)
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/special-event/{key}/results/{year}")
def special_event_results(key: str, year: int):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_special_event_results(key, year)
        if error:
            raise HTTPException(status_code=404, detail=error)
        return result


@app.get("/api/history/special-event/{key}")
def special_event_history(key: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_special_event_history(key)


@app.get("/api/commissioner/exhibitions")
def exhibition_settings():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return api.api_exhibition_settings()


@app.post("/api/commissioner/exhibitions")
def update_exhibition_settings(req: SeriesSettingsRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_set_exhibition_settings(req.data or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.post("/api/commissioner/series-settings/{key}")
def update_series_settings(key: str, req: SeriesSettingsRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_update_series_settings(key, req.data or {})
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


class OwnCarScheduleRequest(BaseModel):
    weeks: Optional[list] = None


@app.get("/api/commissioner/own-car-schedule/{key}")
def own_car_schedule(key: str):
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_own_car_schedule(key)
        if error:
            raise HTTPException(status_code=400, detail=error)
        return result


@app.post("/api/commissioner/own-car-schedule/{key}")
def update_own_car_schedule(key: str, req: OwnCarScheduleRequest):
    global CURRENT_STATE
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        result, error = api.api_own_car_schedule(key, req.weeks or [])
        if error:
            raise HTTPException(status_code=400, detail=error)
        CURRENT_STATE = dump_state_keeping_race_weekend()
    return result


@app.get("/api/commissioner/audit-log")
def commissioner_audit_log():
    require_active_game()
    with game_lock:
        state.load_state(CURRENT_STATE)
        return {"entries": api.api_commissioner_audit_log()}


# ---------------------------------------------------------------------------
# Serve the built frontend
# ---------------------------------------------------------------------------
# The frontend is built once (npm run build, or automatically by play.py)
# into frontend/dist/. This backend serves those files directly, so the
# whole app -- API and UI -- is a single process on a single port. Every
# /api/* route above takes precedence since it's registered first; anything
# else (including a hard refresh on any page) falls back to index.html,
# which is correct because the frontend uses HashRouter for client-side
# routing (e.g. /#/standings), not server-side routes.

_FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if _FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=_FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")
