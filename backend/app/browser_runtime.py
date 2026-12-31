"""
Runs NManager's backend inside the browser.

The browser version of the game runs this same Python code with Pyodide
(Python compiled for the web), in a background thread of the page (see
frontend/public/engine-worker.js). There is no server: every request the
app makes ("POST /api/race-weekend/run", ...) is handed to handle() here,
which calls the same main.py function a server would and returns its JSON.

What this file provides:
  - Small stand-ins for FastAPI and pydantic (main.py only uses route
    decorators, HTTPException and simple request models), so main.py runs
    unchanged without those packages.
  - The router: path/query/body -> the main.py route function's arguments.
  - Keeping the league in progress: persist_current() writes it (pickled,
    compressed) to the browser's permanent storage, and start() puts it
    back, so the game reopens where you left off. Save slots are files in
    the same storage (db.FILE_STORAGE_DIR).
"""
import inspect
import json
import os
import pickle
import re
import sys
import types
import typing
import zlib
from urllib.parse import parse_qs, unquote, urlparse

CURRENT_FILE = "current.nms"
# Save files live here only while being read or written; the worker keeps
# them in the browser's storage otherwise (engine-worker.js).
SAVE_BLOB_DIR = "/nmsaves"
LEGACY_CURRENT_FILE = "current.pkl.z"  # before NMAlpha-0.2.3.9.0
_routes = []
_main = None
_data_dir = None
# Set when the stored league in progress couldn't be reopened for lack of
# memory: the file is fine, so it must not be removed while no league is
# open (it comes back the next time the app starts).
_keep_current_file = False


# ---------------------------------------------------------------------------
# Stand-ins for FastAPI and pydantic
# ---------------------------------------------------------------------------

class HTTPException(Exception):
    def __init__(self, status_code=500, detail=None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class FastAPI:
    def __init__(self, *args, **kwargs):
        self.route_list = []

    def _register(self, method, path):
        def decorator(fn):
            self.route_list.append((method, path, fn))
            return fn
        return decorator

    def get(self, path, **kwargs):
        return self._register("GET", path)

    def post(self, path, **kwargs):
        return self._register("POST", path)

    def put(self, path, **kwargs):
        return self._register("PUT", path)

    def delete(self, path, **kwargs):
        return self._register("DELETE", path)

    def patch(self, path, **kwargs):
        return self._register("PATCH", path)

    def add_middleware(self, *args, **kwargs):
        pass

    def on_event(self, *args):
        return lambda fn: fn

    def mount(self, *args, **kwargs):
        pass


class _Unused:
    def __init__(self, *args, **kwargs):
        pass


def _unwrap_optional(annotation):
    if typing.get_origin(annotation) is typing.Union:
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def _coerce(annotation, value):
    """The few conversions pydantic would make that the app relies on."""
    base, _optional = _unwrap_optional(annotation)
    if value is None:
        return None
    if base is int and isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value)
    if base is int and isinstance(value, float) and value.is_integer():
        return int(value)
    if base is float and isinstance(value, (int, str)) and not isinstance(value, bool):
        try:
            return float(value)
        except ValueError:
            return value
    if base is str and isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if base is bool and isinstance(value, str):
        return value.lower() in ("1", "true", "yes", "on")
    return value


class BaseModel:
    """Enough of pydantic.BaseModel for main.py's request bodies."""

    @classmethod
    def _fields(cls):
        hints = {}
        for klass in reversed(cls.__mro__):
            if klass in (BaseModel, object):
                continue
            hints.update(typing.get_type_hints(klass))
        return hints

    def __init__(self, **data):
        for name, annotation in self._fields().items():
            if name in data:
                value = data[name]
            elif hasattr(type(self), name):
                value = getattr(type(self), name)
            elif _unwrap_optional(annotation)[1]:
                value = None
            else:
                raise HTTPException(status_code=422, detail=f"Missing field: {name}")
            setattr(self, name, _coerce(annotation, value))

    @classmethod
    def model_validate(cls, obj):
        return cls(**(obj or {}))

    def model_dump(self, exclude_none=False, **_ignored):
        out = {name: getattr(self, name) for name in self._fields()}
        return {k: v for k, v in out.items() if v is not None} if exclude_none else out

    def dict(self, **kwargs):
        return self.model_dump(**kwargs)


def _install_stand_ins():
    fastapi = types.ModuleType("fastapi")
    fastapi.FastAPI = FastAPI
    fastapi.HTTPException = HTTPException
    middleware = types.ModuleType("fastapi.middleware")
    cors = types.ModuleType("fastapi.middleware.cors")
    cors.CORSMiddleware = _Unused
    staticfiles = types.ModuleType("fastapi.staticfiles")
    staticfiles.StaticFiles = _Unused
    responses = types.ModuleType("fastapi.responses")
    responses.FileResponse = _Unused
    pydantic = types.ModuleType("pydantic")
    pydantic.BaseModel = BaseModel
    sys.modules.update({
        "fastapi": fastapi, "fastapi.middleware": middleware, "fastapi.middleware.cors": cors,
        "fastapi.staticfiles": staticfiles, "fastapi.responses": responses, "pydantic": pydantic,
    })


class _Quiet:
    """The engine prints a running commentary meant for the old text
    version; in the browser it would only flood the console."""

    def write(self, text):
        return len(text)

    def flush(self):
        pass


# ---------------------------------------------------------------------------
# Start-up and requests
# ---------------------------------------------------------------------------

def start(data_dir, quiet=True, restore=True):
    """Load the game. data_dir is a folder in the browser's permanent
    storage (saves, settings and the league in progress live there)."""
    global _main, _data_dir
    _data_dir = data_dir
    os.makedirs(data_dir, exist_ok=True)
    _install_stand_ins()
    if quiet:
        sys.stdout = _Quiet()
    from app import db
    db.FILE_STORAGE_DIR = data_dir
    db.SAVE_BLOB_DIR = SAVE_BLOB_DIR
    from app import main
    _main = main
    main.RESTORE_AFTER_FAILURE = _restore_after_failure
    main.on_startup()
    try:
        main.apply_replay_setting()
    except Exception:
        pass
    _routes.clear()
    for method, path, fn in main.app.route_list:
        if not path.startswith("/api/"):
            continue  # the old version's "serve the built app" route
        pattern = "^" + re.sub(
            r"\{(\w+)(:path)?\}",
            lambda m: f"(?P<{m.group(1)}>.+)" if m.group(2) else f"(?P<{m.group(1)}>[^/]+)",
            path,
        ) + "$"
        _routes.append((method, re.compile(pattern), fn, inspect.signature(fn)))
    return {"restored": restore_current() if restore else False}


def _json_default(obj):
    if isinstance(obj, BaseModel):
        return obj.model_dump()
    if isinstance(obj, (set, frozenset, tuple)):
        return list(obj)
    if isinstance(obj, (bytes, bytearray)):
        return None   # a packed blob; never meant for the page
    return str(obj)


def _reply(status, body):
    return '{"status":%d,"body":%s}' % (status, json.dumps(body, default=_json_default, separators=(",", ":")))


def handle(method, path, body_text=None):
    """One request: returns '{"status": <code>, "body": <json>}'."""
    global _looked_up
    before = _made_on_demand()
    try:
        return _named(path, _tidy(_handle(method, path, body_text)))
    finally:
        # Past seasons unpacked for this request go back to packed-only,
        # and a season just finished is packed (phones' memory).
        try:
            from app.simulation import engine as _engine
            _engine.pack_season_archives()
            _engine.archive_cache_clear()
            _engine.clear_request_caches()
        except Exception:
            pass
        _looked_up = _made_on_demand() != before


# Some things are written the first time a page asks for them (the week's
# news, the card shop's stock). The worker stores the league after those too
# (wants_storing), or reopening the game would write different ones.
_looked_up = False


def _made_on_demand():
    from app.simulation import engine
    news, cards = engine.nascar_news_cache or {}, engine.trophy_case or {}
    return id(news), len(news), id((cards.get("shop") or {}).get("cards"))


def wants_storing():
    return _looked_up


_JR = re.compile(r"\b(Jr|Sr)\.\.(?!\.)")


def _tidy(text):
    """Wording slips in text older versions wrote into a save: "Jr..",
    "Motorsports's", typewriter dashes, and a recap's empty line."""
    if "r.." in text:
        text = _JR.sub(r"\1.", text)
    return text.replace("Motorsports's", "Motorsports'").replace(" -- ", " \\u2014 ").replace("\\n- \\n-", "\\n-")


# The player's own names for the series (Commissioner). Stories, histories and
# records are written with the game's names, so they're swapped on the way out,
# in old text too. A value that's only the label ("Truck Series") is how the
# pages tell the series apart, and stays; saves and the editors aren't touched.
_NAMES_ALONE = re.compile(r"^/api/(save|load|league-export|editor|commissioner|throwback-lab)")
_NOT_OURS = ("World", "Winston", "Nextel", "Sprint", "Monster", "Energy")


def _named(path, text):
    from app.simulation import engine
    renamed = {}
    for key in engine.series_names or {}:
        old, new = engine.SERIES_DEFAULT_NAMES.get(key), engine.get_series_name(key)
        if old and new != old:
            renamed[old] = json.dumps(new)[1:-1]
    if not renamed or _NAMES_ALONE.match(path):
        return text
    # (a new name with an old one inside it, "Winston Cup Series", isn't redone)
    words = sorted(set(renamed) | set(renamed.values()), key=len, reverse=True)

    def swap(m):
        a, b = m.span()
        lone = text[b] == '"' and (text[a - 1] == '"' and text[a - 2] != "\\" or text[a - 8:a] == '"NASCAR ')
        return m.group(0) if lone else renamed.get(m.group(0), m.group(0))

    text = re.sub(r"(?<![A-Za-z])(?:" + "|".join(map(re.escape, words)) + r")(?![A-Za-z])", swap, text)
    cup = renamed.get(engine.SERIES_DEFAULT_NAMES["cup"])
    if cup and "Cup" not in cup:   # "his first Cup win"
        short = re.sub(r"\s+Series$", "", cup)
        text = re.sub(r"(\b[A-Z][a-z]+ )?\bCup(?= [a-z])", lambda m: m.group(0) if (m.group(1) or "").strip() in _NOT_OURS else (m.group(1) or "") + short, text)
    return text


# Requests that aren't GETs but don't change anything worth saving (or that
# note for themselves that the league's just been saved).
_LEAVES_LEAGUE_ALONE = re.compile(
    r"^/api/(save|load|saves/.*|new-league|app-settings|season-preview|race-weekend/entry-list|upgrade-driver/quote|skip-ahead/st(art|op))$")


# Requests that only ever add to the past (anything else, like the Editor,
# might rename a driver all through it: every piece is checked again).
_LEAVES_PAST_ALONE = re.compile(r"^/api/(race-weekend|allstar|speedweeks|skip-ahead|silly-season|trophy-case|save|app-settings|special-event)(/.*)?$")


def _handle(method, path, body_text=None):
    from app.simulation import state
    url = urlparse(path)
    query = parse_qs(url.query)
    for route_method, pattern, fn, signature in _routes:
        if route_method != method:
            continue
        match = pattern.match(url.path)
        if not match:
            continue
        unsaved_before = _main.UNSAVED_CHANGES
        try:
            body = json.loads(body_text) if body_text else None
            kwargs = {}
            params = match.groupdict()
            for name, param in signature.parameters.items():
                annotation, optional = _unwrap_optional(param.annotation)
                if name in params:
                    kwargs[name] = _coerce(annotation, unquote(params[name]))
                elif name in query:
                    kwargs[name] = _coerce(annotation, query[name][0])
                elif inspect.isclass(annotation) and issubclass(annotation, BaseModel):
                    if body is None and optional:
                        kwargs[name] = None
                    else:
                        kwargs[name] = annotation.model_validate(body if isinstance(body, dict) else {})
                elif param.default is inspect.Parameter.empty:
                    kwargs[name] = None
            # (Set first: a request that autosaves clears it again.)
            if method != "GET" and not _LEAVES_LEAGUE_ALONE.match(url.path):
                _main.UNSAVED_CHANGES = True
            if method != "GET":
                state.forget_live_check()
                if not _LEAVES_PAST_ALONE.match(url.path):
                    _digests.clear()
            result = fn(**kwargs)
            return _reply(200, result)
        except HTTPException as exc:
            _main.UNSAVED_CHANGES = unsaved_before
            return _reply(exc.status_code, {"detail": exc.detail})
        except Exception as exc:  # report it like a server would
            import traceback
            traceback.print_exc(file=sys.stderr)
            return _reply(500, {"detail": f"{type(exc).__name__}: {exc}"})
    return _reply(404, {"detail": f"Not found: {method} {url.path}"})


# ---------------------------------------------------------------------------
# The league in progress
# ---------------------------------------------------------------------------

def _current_path():
    return os.path.join(_data_dir, CURRENT_FILE)


def _legacy_current_path():
    return os.path.join(_data_dir, LEGACY_CURRENT_FILE)


def persist_current():
    """Write the league in progress to storage (or remove the file when
    there's none). Called by the worker shortly after anything changes.
    Streamed straight to the file (db.write_state_file), so it needs little
    memory however long the league has run.

    Finished seasons (most of a long league) never change, so they're kept
    in pieces, each stored once and shared with the league's saves (see
    split_state). The worker has stored the new ones already (persist_plan)."""
    global _keep_current_file
    from app import db
    path = _current_path()
    if _main.CURRENT_STATE is None:
        if _keep_current_file:
            return False
        for p in [path, _legacy_current_path()] + _archive_files():
            if os.path.exists(p):
                os.remove(p)
        return False
    current, pieces = split_state(_main.CURRENT_STATE)
    db.write_state_file(path, {"format": "nmanager-current", "version": 3, "state": current,
                               "slot_name": _main.CURRENT_SLOT_NAME, "last_saved": _main.LAST_SAVED,
                               "unsaved": _main.UNSAVED_CHANGES, **pieces})
    if _stored is None:
        keep = {os.path.basename(_archive_path(d)) for d in pieces["archive"]}
        for p in _archive_files():
            if os.path.basename(p) not in keep:
                os.remove(p)
    _keep_current_file = False
    if os.path.exists(_legacy_current_path()):
        os.remove(_legacy_current_path())
    return True


# --- Finished seasons, in pieces -------------------------------------------------
# 25 seasons to a piece once all 25 are over, five to a piece until then, so
# the end of a season only ever writes a small one. A piece is named after
# what's in it. The browser keeps them in its own storage and the engine only
# sees one while it's being read or written: a century of seasons is over
# 100 MB even packed, and a phone can't hold that several times over.

ARCHIVE_PREFIX = "current-archive-"
ARCHIVE_PART_SEASONS = 25
ARCHIVE_SMALL_PART = 5
# What the browser has stored (the worker says). None: there's no worker
# (tests), so pieces are files next to current.nms.
_stored = None
_ready_pieces = {}      # {name: its seasons}, handed over before a league is opened
_digests = {}           # {(first season, how many): (what was in it, its name)}
_restore_later = False  # a request failed: the worker has to put the league back


class MissingSeasons(Exception):
    """A piece of the league isn't in storage."""


def _pieces_dir():
    path = os.path.join(SAVE_BLOB_DIR, "parts")
    os.makedirs(path, exist_ok=True)
    return path


def _archive_parts(archive, before=None):
    """[((first season, how many), seasons)], oldest first."""
    before = 10 ** 6 if before is None else before
    parts = {}
    for name, past in archive.items():
        for key, item in past.items():
            first = int(key) // ARCHIVE_PART_SEASONS * ARCHIVE_PART_SEASONS
            span = (first, ARCHIVE_PART_SEASONS)
            if first + ARCHIVE_PART_SEASONS > before:
                span = (int(key) // ARCHIVE_SMALL_PART * ARCHIVE_SMALL_PART, ARCHIVE_SMALL_PART)
            parts.setdefault(span, {}).setdefault(name, {})[key] = item
    return [(span, parts[span]) for span in sorted(parts)]


def _named_parts(state_dict):
    """(the rest of the state, [(name, seasons)], the order of each table)."""
    current, archive = _split_archive(state_dict)
    named = []
    for span, part in _archive_parts(archive, int(state_dict["current_year"]) - 1 if archive else None):
        inside = [(name, key, item) for name in sorted(part) for key, item in part[name].items()]
        known = _digests.get(span)
        # The very same seasons as last time (they're held on to, so nothing
        # new can take their place in memory): no need to look inside again.
        if not (known and len(known[0]) == len(inside)
                and all(a[0] == b[0] and a[1] == b[1] and a[2] is b[2] for a, b in zip(known[0], inside))):
            known = _digests[span] = (inside, _archive_digest(part))
        named.append((known[1], part))
    return current, named, {name: list(past) for name, past in archive.items()}


def _write_piece(digest, part):
    from app import db
    path = _archive_path(digest) if _stored is None else os.path.join(_pieces_dir(), f"{digest}.bin")
    if not os.path.exists(path):   # (written whole or not at all)
        db.write_state_file(path, {"format": "nmanager-archive", "version": 1, "state": part})
    return path


def split_state(state_dict):
    """(what to write, {"archive": names of the pieces with the rest, ...}).
    Pieces the browser doesn't have yet are written for the worker to store."""
    current, named, order = _named_parts(state_dict)
    for digest, part in named:
        if _stored is None or digest not in _stored:
            _write_piece(digest, part)
    return current, {"archive": [d for d, _p in named], "archive_order": order}


def _archive_path(digest):
    return os.path.join(_data_dir, f"{ARCHIVE_PREFIX}{digest}.bin")


def _archive_files():
    try:
        return [os.path.join(_data_dir, n) for n in os.listdir(_data_dir) if n.startswith(ARCHIVE_PREFIX)]
    except OSError:
        return []


# What the worker calls (names go back and forth as JSON):

def set_stored(names):
    """The pieces in the browser's storage right now."""
    global _stored
    from app import db
    _stored = set(json.loads(names))
    db.SPLIT_STATE, db.JOIN_STATE = split_state, _merge_archive


def persist_plan():
    """Before persist_current(): {"parts": every piece the league in progress
    has (null: leave storage alone), "missing": the ones to store first}."""
    if _main.CURRENT_STATE is None:
        return json.dumps({"parts": None if _keep_current_file else [], "missing": []})
    _current, named, _order = _named_parts(_main.CURRENT_STATE)
    return json.dumps({"parts": [d for d, _p in named], "missing": [d for d, _p in named if d not in _stored]})


def write_missing_part(digest):
    """The file of one piece persist_plan() said is missing."""
    _current, named, _order = _named_parts(_main.CURRENT_STATE)
    return _write_piece(digest, dict(named)[digest])


def file_parts(path):
    """The pieces a save file (or current.nms) needs besides itself."""
    from app import db
    try:
        names = db.read_state_head(path).get("archive") or []
    except Exception:
        names = []
    return json.dumps([names] if isinstance(names, str) else list(names))


def current_parts():
    return file_parts(_current_path())


def give_part(digest, path):
    """A piece the league about to be opened needs: read and kept until then."""
    from app import db
    _ready_pieces[digest] = db.read_state_file(path)["state"]


def forget_given_parts():
    _ready_pieces.clear()


def release_league():
    """Let go of the league in progress before another one is read."""
    import gc
    from app.simulation import state
    _main.CURRENT_STATE = None
    _digests.clear()
    _ready_pieces.clear()
    state.release_state()
    gc.collect()


def needs_restore():
    global _restore_later
    now, _restore_later = _restore_later, False
    return now


def part_ok(path):
    """Whether a piece from someone's file is whole (without opening it)."""
    from app import db
    try:
        with open(path, "rb") as f:
            if f.read(len(db.SAVE_MAGIC)) != db.SAVE_MAGIC:
                return False
            d = zlib.decompressobj()
            while chunk := f.read(1 << 18):
                d.decompress(chunk)
            return d.eof
    except (OSError, zlib.error):
        return False


def add_imported_save(slot_name):
    """An exported league whose pieces the worker has stored: list it."""
    from app import db
    try:
        head = db.read_state_head(db._state_file(slot_name))
    except Exception:
        head = {}
    if not isinstance(head.get("current_year"), int):
        return _reply(400, {"detail": "That file isn't an NManager save, or it couldn't be read."})
    db.list_save(slot_name, head["current_year"], head.get("current_race") or 0)
    return _reply(200, {"imported": True, "slot_name": slot_name})


def split_full_save(slot_name, path):
    """A save file with everything in it (every version before 0.0.22.0 made
    those) becomes pieces and the rest, an entry at a time: importing a long
    league doesn't mean opening it next to the one in progress. False if
    it's older still and has to be opened after all."""
    from app import db
    head = db.read_state_head(path)
    if not isinstance(head.get("current_year"), int) or head.get("archive"):
        return False
    before = head["current_year"] - 1
    token = os.urandom(8).hex()
    outs, order = {}, {}

    class Out:
        def __init__(self, target, about):
            self.target, self.about = target, about
            self.f = open(target + ".tmp", "wb")
            self.f.write(db.SAVE_MAGIC)
            self.writer = db._ZlibWriter(self.f)
            self.pickler = pickle.Pickler(self.writer, pickle.HIGHEST_PROTOCOL)
            self.table = None
            self.put(("head", about))

        def put(self, entry):
            self.pickler.dump(entry)
            self.pickler.clear_memo()

        def item(self, name, key, value):
            if self.table != name:
                self.put(("dict", name))
                self.table = name
            self.put(("item", name, key, value))

        def close(self):
            self.put(("end",))
            self.writer.finish()
            self.f.close()
            os.replace(self.target + ".tmp", self.target)

    rest = os.path.join(SAVE_BLOB_DIR, "import-rest.tmp")
    main = Out(rest, {})
    names = {}
    with open(path, "rb") as f:
        f.read(len(db.SAVE_MAGIC))
        reader = db._ZlibReader(f)
        table, is_dict = None, False
        while True:
            entry = db._PlainDataUnpickler(reader).load()
            kind = entry[0]
            if kind == "end":
                break
            if kind == "head":
                continue
            if kind in ("dict", "list"):
                table, is_dict = entry[1], kind == "dict"
                main.put(entry)
                main.table = table
            elif kind == "item" and is_dict and _past_year(entry[2], before):
                _kind, name, key, value = entry
                if name in db._PACKED_ON_READ and isinstance(key, int):
                    season = {key: value}
                    db._pack_season_events(season, before + 1)
                    value = season[key]
                first = int(key) // ARCHIVE_PART_SEASONS * ARCHIVE_PART_SEASONS
                span = (first, 25) if first + ARCHIVE_PART_SEASONS <= before else (int(key) // ARCHIVE_SMALL_PART * ARCHIVE_SMALL_PART, 5)
                if span not in outs:
                    names[span] = f"i{token}{span[0]}"
                    outs[span] = Out(os.path.join(_pieces_dir(), f"{names[span]}.bin"), {"format": "nmanager-archive", "version": 1})
                outs[span].item(name, key, value)
                order.setdefault(name, []).append(key)
            else:
                main.put(entry)
    for out in outs.values():
        out.close()
    main.close()
    # The rest again, now that what it needs is known (it goes first).
    final = Out(db._state_file(slot_name), {**head, "slot_name": slot_name, "archive": [names[s] for s in sorted(names)], "archive_order": order})
    with open(rest, "rb") as f:
        f.read(len(db.SAVE_MAGIC))
        reader = db._ZlibReader(f)
        while (entry := db._PlainDataUnpickler(reader).load())[0] != "end":
            if entry[0] != "head":
                final.put(entry)
    final.close()
    os.remove(rest)
    db.list_save(slot_name, head["current_year"], head.get("current_race") or 0)
    return True


def _past_year(key, before):
    y = key if isinstance(key, int) else (int(key) if isinstance(key, str) and key.isdigit() else None)
    return y is not None and 1900 < y < before


def _split_archive(state_dict):
    """(current, archive): every year-keyed entry from before last season
    goes in the archive; everything else (and anything unusual) stays."""
    try:
        before = int(state_dict.get("current_year")) - 1
    except (TypeError, ValueError):
        return state_dict, {}
    current, archive = {}, {}
    for name, value in state_dict.items():
        if type(value) is dict and value:
            past = {k: v for k, v in value.items() if _past_year(k, before)}
            if past:
                archive[name] = past
                current[name] = {k: v for k, v in value.items() if k not in past}
                continue
        current[name] = value
    return current, archive


def _archive_digest(archive):
    import hashlib
    h = hashlib.blake2b(digest_size=12)
    for name in sorted(archive):
        for key, item in archive[name].items():
            h.update(repr((name, key)).encode())
            h.update(pickle.dumps(item, pickle.HIGHEST_PROTOCOL))
    return h.hexdigest()


def _merge_archive(payload):
    """Put a file's finished seasons (its pieces) back in."""
    from app import db
    digests = payload.get("archive")
    if not digests:
        return payload
    if isinstance(digests, str):   # one file for all of them, before 0.0.18.8
        digests = [digests]
    archive = {}
    for digest in digests:
        part = _ready_pieces.get(digest)
        if part is None:
            if not os.path.exists(_archive_path(digest)):
                raise MissingSeasons(digest)
            part = db.read_state_file(_archive_path(digest))["state"]
        for name, past in part.items():
            archive.setdefault(name, {}).update(past)
    return db.join_seasons(payload, archive)


def _restore_after_failure():
    """A request failed partway: go back to the league as last stored (the
    worker stores it right after each change; see engine-worker.js)."""
    global _restore_later
    from app.simulation import state
    if _stored is not None:   # (its pieces have to be fetched first: the worker sees to it)
        _restore_later = True
        return
    if restore_current():
        return
    if _main.CURRENT_STATE is not None:
        state.load_state(_main.CURRENT_STATE)


def restore_current(_retry=True):
    """Reopen the league that was in progress, if there is one."""
    global _keep_current_file
    from app import db
    from app.simulation import state
    path = _current_path()
    legacy = _legacy_current_path()
    if not os.path.exists(path) and not os.path.exists(legacy):
        return False
    try:
        if os.path.exists(path):
            payload = _merge_archive(db.read_state_file(path))
        else:
            with open(legacy, "rb") as f:
                payload = pickle.loads(zlib.decompress(f.read()))
        state.load_state(payload["state"])
        _main.CURRENT_STATE = state.dump_state()
        # The race weekend / All-Star weekend in progress comes back too.
        for key in (state.PENDING_RACE_SESSION_KEY, state.PENDING_ALLSTAR_SESSION_KEY):
            _main.CURRENT_STATE[key] = payload["state"].get(key)
        _main.CURRENT_SLOT_NAME = payload.get("slot_name")
        _main.LAST_SAVED = payload.get("last_saved")
        _main.UNSAVED_CHANGES = payload.get("unsaved", True)
        _ready_pieces.clear()
        return True
    except MissingSeasons:
        # Not opened, and not thrown away either.
        _ready_pieces.clear()
        _keep_current_file = True
        return False
    except MemoryError:
        # The file is fine; there just wasn't room. Free whatever league is
        # still in memory and try once more, else leave the file where it
        # is (it opens the next time the app starts).
        import gc
        payload = None
        _main.CURRENT_STATE = None
        state.release_state()
        gc.collect()
        if _retry:
            return restore_current(_retry=False)
        _ready_pieces.clear()
        _keep_current_file = True
        return False
    except Exception:
        import traceback
        traceback.print_exc(file=sys.stderr)
        # Keep the unreadable file aside rather than losing it.
        bad = path if os.path.exists(path) else legacy
        os.replace(bad, bad + ".unreadable")
        return False


# ---------------------------------------------------------------------------
# Exporting and importing save files
# ---------------------------------------------------------------------------

def export_save_path(slot_name):
    """Path of a save's file, which the worker hands to the app as the
    download (empty if there's no such save)."""
    from app import db
    return db.save_file_path(slot_name) or ""


def import_save_file(slot_name, path):
    """Add a save file (written to `path` by the worker) as a save slot.
    Returns a reply like handle()'s."""
    from app import db
    slot_name = (slot_name or "").strip()
    try:
        if not slot_name:
            return _reply(400, {"detail": "Save name cannot be empty."})
        if _stored is not None and split_full_save(slot_name, path):
            return _reply(200, {"imported": True, "slot_name": slot_name})
        return _reply(200, db.import_save_file(slot_name, path))
    except Exception as exc:
        import traceback
        traceback.print_exc(file=sys.stderr)
        return _reply(400, {"detail": "That file isn't an NManager save, or it couldn't be read."})
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
