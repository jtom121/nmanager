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

def start(data_dir, quiet=True):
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
    return {"restored": restore_current()}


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
        return _tidy(_handle(method, path, body_text))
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


# Requests that aren't GETs but don't change anything worth saving (or that
# note for themselves that the league's just been saved).
_LEAVES_LEAGUE_ALONE = re.compile(
    r"^/api/(save|load|saves/.*|new-league|app-settings|season-preview|race-weekend/entry-list|upgrade-driver/quote|skip-ahead/st(art|op))$")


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
            unsaved_before = _main.UNSAVED_CHANGES
            if method != "GET" and not _LEAVES_LEAGUE_ALONE.match(url.path):
                _main.UNSAVED_CHANGES = True
            if method != "GET":
                state.forget_live_check()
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

    Past seasons (most of a long league) go in files of their own, 25
    seasons in each, rewritten only when they change: a quick check of the
    contents decides, so a small change (an Editor edit) writes and stores
    just the rest. (Browsers won't store one item over about 127 MB, which
    a single file of every past season got to.)"""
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
    current, archive = _split_archive(_main.CURRENT_STATE)
    digests = []
    for part in _archive_parts(archive):
        digest = _archive_digest(part)
        if not os.path.exists(_archive_path(digest)):   # (written whole or not at all)
            db.write_state_file(_archive_path(digest), {"format": "nmanager-archive", "version": 1, "state": part})
        digests.append(digest)
    db.write_state_file(path, {"format": "nmanager-current", "version": 3, "state": current,
                               "slot_name": _main.CURRENT_SLOT_NAME, "last_saved": _main.LAST_SAVED,
                               "unsaved": _main.UNSAVED_CHANGES, "archive": digests,
                               "archive_order": {name: list(past) for name, past in archive.items()}})
    keep = {os.path.basename(_archive_path(d)) for d in digests}
    for p in _archive_files():
        if os.path.basename(p) not in keep:
            os.remove(p)
    _keep_current_file = False
    if os.path.exists(_legacy_current_path()):
        os.remove(_legacy_current_path())
    return True


ARCHIVE_PREFIX = "current-archive-"
ARCHIVE_PART_SEASONS = 25


def _archive_parts(archive):
    """The past seasons in files of 25 seasons, oldest first."""
    parts = {}
    for name, past in archive.items():
        for key, item in past.items():
            parts.setdefault(int(key) // ARCHIVE_PART_SEASONS, {}).setdefault(name, {})[key] = item
    return [parts[k] for k in sorted(parts)]


def _archive_path(digest):
    return os.path.join(_data_dir, f"{ARCHIVE_PREFIX}{digest}.bin")


def _archive_files():
    try:
        return [os.path.join(_data_dir, n) for n in os.listdir(_data_dir) if n.startswith(ARCHIVE_PREFIX)]
    except OSError:
        return []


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
    """Put a current file's past seasons (its archive files) back in."""
    from app import db
    digests = payload.get("archive")
    if not digests:
        return payload
    if isinstance(digests, str):   # one file for all of them, before 0.0.18.8
        digests = [digests]
    archive = {}
    for digest in digests:
        for name, past in db.read_state_file(_archive_path(digest))["state"].items():
            archive.setdefault(name, {}).update(past)
    live = payload["state"]
    order = payload.get("archive_order") or {}
    for name, past in archive.items():
        merged = {k: past[k] for k in order.get(name) or () if k in past}
        merged.update(past)
        merged.update(live.get(name) or {})
        live[name] = merged
    return payload


def _restore_after_failure():
    """A request failed partway: go back to the league as last stored (the
    worker stores it right after each change; see engine-worker.js)."""
    from app.simulation import state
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
        return True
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
