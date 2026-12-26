"""
Save-slot storage for NManager, backed by a local SQLite file.

Each save slot stores one full game state (the JSON-serialized dict produced
by state.serialize_for_json) under a user-chosen name. Saving to an existing
name overwrites it. Saving is normally manual; the optional autosave (an
app setting, see get_app_setting()/set_app_setting()) writes a separate
"(Autosave)" slot after each completed season -- see main.py.
"""

import json
import os
import pickle
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

try:
    import sqlite3
except ImportError:  # the browser version (Pyodide) has no SQLite -- see below
    sqlite3 = None

DB_PATH = Path(__file__).resolve().parent.parent / "nmanager_saves.db"

# ---------------------------------------------------------------------------
# File storage (the browser version)
# ---------------------------------------------------------------------------
# In the browser the game keeps its saves as plain files in a folder that
# lives in the browser's permanent storage (see browser_runtime.py), instead
# of a SQLite database. browser_runtime sets FILE_STORAGE_DIR; every
# function below uses the files when it's set. Each save is its JSON,
# zlib-compressed; index.json lists them (name/year/race/date) so the Load
# Game list never opens the saves themselves.
FILE_STORAGE_DIR: Optional[str] = None


def _files_on():
    return FILE_STORAGE_DIR is not None


def _saves_dir():
    return os.path.join(FILE_STORAGE_DIR, "saves")


# (Browser version) Where save files are put while one is being read or
# written. The browser keeps them in its own storage the rest of the time
# (see engine-worker.js), so a phone isn't holding every save in memory.
# None: alongside index.json.
SAVE_BLOB_DIR: Optional[str] = None


def _blob_dir():
    path = SAVE_BLOB_DIR or _saves_dir()
    os.makedirs(path, exist_ok=True)
    return path


def _save_file(slot_name: str):
    return os.path.join(_blob_dir(), slot_name.encode("utf-8").hex() + ".json.z")


def _read_json_file(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_file(path, data: bytes):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _index_path():
    return os.path.join(_saves_dir(), "index.json")


def _read_index():
    return _read_json_file(_index_path(), {})


def _write_index(index):
    _write_file(_index_path(), json.dumps(index).encode("utf-8"))


def _settings_path():
    return os.path.join(FILE_STORAGE_DIR, "settings.json")


# ---------------------------------------------------------------------------
# Save files (the browser version)
# ---------------------------------------------------------------------------
# A save is the game state itself, written as a compressed stream: pickled
# straight into zlib in small chunks, so saving never builds a second copy
# of the league or one giant block of text in memory. (The older JSON
# saves did, and a league a couple of decades in needed several hundred MB
# extra to save -- more than a phone browser allows.) The same file is the
# export/import format. Loading accepts only plain data (no code), so a
# save file from someone else can't run anything.
SAVE_MAGIC_V2 = b"NMSAVE2\n"
# Since NMAlpha-0.2.3.9.5 the state is written one entry at a time (each
# season's results, each driver...), each pickled on its own: pickling the
# whole league at once kept a note of every object in it (~100 MB extra for
# a long league), which phones couldn't spare.
SAVE_MAGIC = b"NMSAVE3\n"
SAVE_FORMAT = "nmanager-save"
# An exported league whose finished seasons are kept in pieces: a line of
# JSON saying how long each piece is, then the pieces (see engine-worker.js).
BUNDLE_MAGIC = b"NMSAVE4\n"

# (Browser version, set by browser_runtime) Finished seasons never change, so
# they're stored once, in pieces every save of the league shares.
# SPLIT_STATE(state) -> (the rest of the state, {"archive": [...], ...});
# JOIN_STATE(payload) puts the pieces back in payload["state"].
SPLIT_STATE = None
JOIN_STATE = None


class _ZlibWriter:
    def __init__(self, f, level=1):
        self._f = f
        self._c = zlib.compressobj(level)

    def write(self, data):
        self._f.write(self._c.compress(data))
        return len(data)

    def finish(self):
        self._f.write(self._c.flush())


class _ZlibReader:
    def __init__(self, f):
        self._f = f
        self._d = zlib.decompressobj()
        self._buf = bytearray()
        self._eof = False

    def _fill(self, n):
        while len(self._buf) < n and not self._eof:
            chunk = self._f.read(1 << 16)
            if chunk:
                self._buf += self._d.decompress(chunk)
            else:
                self._buf += self._d.flush()
                self._eof = True

    def read(self, n=-1):
        if n is None or n < 0:
            self._fill(1 << 62)
            n = len(self._buf)
        else:
            self._fill(n)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def readline(self):
        while b"\n" not in self._buf and not self._eof:
            self._fill(len(self._buf) + (1 << 16))
        i = self._buf.find(b"\n")
        n = i + 1 if i >= 0 else len(self._buf)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out


class _PlainDataUnpickler(pickle.Unpickler):
    """Only plain data: dicts, lists, strings, numbers, sets... -- no
    classes or functions, so loading a file can't run any code."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"Not an NManager save (contains {module}.{name}).")


def write_state_file(path, payload: dict):
    """Write payload (a dict holding the game state under "state") as a
    save file: the rest of the payload first, then the state one entry at a
    time -- a list or dict item by item -- each pickled separately, so
    saving needs little memory however long the league has run."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(SAVE_MAGIC)
        writer = _ZlibWriter(f)
        pickler = pickle.Pickler(writer, pickle.HIGHEST_PROTOCOL)

        def put(obj):
            pickler.dump(obj)
            pickler.clear_memo()

        put(("head", {k: v for k, v in payload.items() if k != "state"}))
        for name, value in (payload.get("state") or {}).items():
            if isinstance(value, dict):
                put(("dict", name))
                # A SeasonArchive unpacks one season at a time here.
                items = value.items_transient() if hasattr(value, "items_transient") else value.items()
                for key, item in items:
                    put(("item", name, key, item))
            elif type(value) is list:
                put(("list", name))
                for item in value:
                    put(("item", name, None, item))
            else:
                put(("var", name, value))
        put(("end",))
        writer.finish()
    os.replace(tmp, path)


_PACKED_ON_READ = ("race_winner_history", "lower_series_race_archive")


def _pack_season_events(archive, newest):
    from app.simulation.engine import pack_finished_race

    def pack_list(races, cup, rows):
        for i, race in enumerate(races or []):
            if isinstance(race, dict) and (race.get("race_events") or (rows and not race.get("rows_z"))):
                races[i] = pack_finished_race(race, cup=cup, rows=rows)
    for year in list(archive):
        if isinstance(year, int) and year < newest:
            season = archive[year]
            if isinstance(season, list):   # the Cup Series (race_winner_history)
                pack_list(season, True, year < newest - 1)
            elif isinstance(season, dict):
                for races in season.values():
                    pack_list(races, False, True)


def read_state_file(path) -> dict:
    """Read a save file written by write_state_file() (or the 0.2.3.9.0-
    0.2.3.9.4 format, one pickle of the whole payload)."""
    with open(path, "rb") as f:
        magic = f.read(len(SAVE_MAGIC))
        if magic == SAVE_MAGIC_V2:
            payload = _PlainDataUnpickler(_ZlibReader(f)).load()
        elif magic == SAVE_MAGIC:
            reader = _ZlibReader(f)
            payload, live, packing = {}, {}, []
            while True:
                # A fresh unpickler per entry (each was pickled on its own).
                entry = _PlainDataUnpickler(reader).load()
                if not isinstance(entry, tuple) or not entry:
                    raise ValueError("Not an NManager save file.")
                kind = entry[0]
                if kind == "end":
                    break
                if kind == "head":
                    payload.update(entry[1])
                elif kind == "dict":
                    live[entry[1]] = {}
                    if entry[1] in _PACKED_ON_READ:
                        packing.append(live[entry[1]])
                elif kind == "list":
                    live[entry[1]] = []
                elif kind == "item":
                    target = live[entry[1]]
                    if isinstance(target, dict):
                        target[entry[2]] = entry[3]
                        if any(target is t for t in packing) and isinstance(entry[2], int):
                            # Past seasons' Race Events are packed as
                            # they're read (all but the newest season, which
                            # load_state() sees to), so a long league's
                            # history is never all unpacked at once.
                            _pack_season_events(target, entry[2])
                    else:
                        target.append(entry[3])
                elif kind == "var":
                    live[entry[1]] = entry[2]
            payload["state"] = live
        else:
            raise ValueError("Not an NManager save file.")
    if not isinstance(payload, dict) or not isinstance(payload.get("state"), dict):
        raise ValueError("Not an NManager save file.")
    return payload


def read_state_head(path) -> dict:
    """What a save file says about itself, without reading the league."""
    with open(path, "rb") as f:
        if f.read(len(SAVE_MAGIC)) != SAVE_MAGIC:
            return {}
        entry = _PlainDataUnpickler(_ZlibReader(f)).load()
    return entry[1] if isinstance(entry, tuple) and entry[0] == "head" else {}


def read_bundle(path) -> dict:
    """A NMSAVE4 export, put back together (its payload, like
    read_state_file()'s)."""
    import tempfile
    with open(path, "rb") as f:
        if f.read(len(BUNDLE_MAGIC)) != BUNDLE_MAGIC:
            raise ValueError("Not an NManager save file.")
        about = json.loads(f.readline())

        def piece(size):
            with tempfile.NamedTemporaryFile(delete=False) as t:
                t.write(f.read(size))
            try:
                return read_state_file(t.name)
            finally:
                os.remove(t.name)
        payload = piece(about["main"])
        seasons = {}
        for _digest, size in about["parts"]:
            for name, past in piece(size)["state"].items():
                seasons.setdefault(name, {}).update(past)
    return join_seasons(payload, seasons)


def join_seasons(payload, seasons):
    """Put finished seasons ({var: {year: ...}}) back in a payload's state,
    in the order they were in."""
    live = payload["state"]
    order = payload.get("archive_order") or {}
    for name, past in seasons.items():
        merged = {k: past[k] for k in order.get(name) or () if k in past}
        merged.update(past)
        merged.update(live.get(name) or {})
        live[name] = merged
    return payload


def _state_file(slot_name: str):
    return os.path.join(_blob_dir(), slot_name.encode("utf-8").hex() + ".nms")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if _files_on():
        os.makedirs(_saves_dir(), exist_ok=True)
        return
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS saves (
            slot_name TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            current_year INTEGER,
            current_race INTEGER,
            updated_at TEXT NOT NULL
        )
        """
    )
    # The Load Game list reads only this small index (name/year/race/date).
    # Reading those columns from `saves` itself means SQLite walks through
    # every save's whole multi-megabyte state_json to reach them (they come
    # after it in each row), which made the list take seconds or more.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS save_index (
            slot_name TEXT PRIMARY KEY,
            current_year INTEGER,
            current_race INTEGER,
            updated_at TEXT NOT NULL
        )
        """
    )
    # Saves made before the index existed are added once (the only time
    # their full rows are read for this), and stale entries dropped.
    conn.execute(
        "INSERT INTO save_index (slot_name, current_year, current_race, updated_at) "
        "SELECT slot_name, current_year, current_race, updated_at FROM saves "
        "WHERE slot_name NOT IN (SELECT slot_name FROM save_index)"
    )
    conn.execute("DELETE FROM save_index WHERE slot_name NOT IN (SELECT slot_name FROM saves)")
    # App-wide preferences (not tied to any one league), e.g. autosave.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def get_app_setting(key: str, default=None):
    if _files_on():
        return _read_json_file(_settings_path(), {}).get(key, default)
    conn = get_connection()
    conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    if row is None:
        return default
    return json.loads(row["value"])


def set_app_setting(key: str, value):
    if _files_on():
        settings = _read_json_file(_settings_path(), {})
        settings[key] = value
        _write_file(_settings_path(), json.dumps(settings).encode("utf-8"))
        return
    conn = get_connection()
    conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute(
        "INSERT INTO app_settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, json.dumps(value)),
    )
    conn.commit()
    conn.close()


def save_game(slot_name: str, state_dict: dict, current_year: int, current_race: int):
    updated_at = datetime.now(timezone.utc).isoformat()
    if _files_on():
        os.makedirs(_saves_dir(), exist_ok=True)
        data = zlib.compress(json.dumps(state_dict, separators=(",", ":")).encode("utf-8"), 3)
        _write_file(_save_file(slot_name), data)
        index = _read_index()
        index[slot_name] = {"current_year": current_year, "current_race": current_race, "updated_at": updated_at}
        _write_index(index)
        return
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO saves (slot_name, state_json, current_year, current_race, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(slot_name) DO UPDATE SET
            state_json=excluded.state_json,
            current_year=excluded.current_year,
            current_race=excluded.current_race,
            updated_at=excluded.updated_at
        """,
        (
            slot_name,
            json.dumps(state_dict),
            current_year,
            current_race,
            updated_at,
        ),
    )
    conn.execute(
        """
        INSERT INTO save_index (slot_name, current_year, current_race, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(slot_name) DO UPDATE SET
            current_year=excluded.current_year,
            current_race=excluded.current_race,
            updated_at=excluded.updated_at
        """,
        (slot_name, current_year, current_race, updated_at),
    )
    conn.commit()
    conn.close()


def load_game(slot_name: str) -> Optional[dict]:
    if _files_on():
        try:
            with open(_save_file(slot_name), "rb") as f:
                return json.loads(zlib.decompress(f.read()).decode("utf-8"))
        except OSError:
            return None
    conn = get_connection()
    row = conn.execute(
        "SELECT state_json FROM saves WHERE slot_name = ?", (slot_name,)
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return json.loads(row["state_json"])


def list_saves() -> list[dict]:
    if _files_on():
        rows = [{"slot_name": name, **info} for name, info in _read_index().items()]
        return sorted(rows, key=lambda r: r.get("updated_at") or "", reverse=True)
    conn = get_connection()
    rows = conn.execute(
        "SELECT slot_name, current_year, current_race, updated_at FROM save_index "
        "ORDER BY updated_at DESC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def delete_save(slot_name: str) -> bool:
    if _files_on():
        index = _read_index()
        existed = slot_name in index or os.path.exists(_save_file(slot_name)) or os.path.exists(_state_file(slot_name))
        index.pop(slot_name, None)
        _write_index(index)
        for path in (_save_file(slot_name), _state_file(slot_name)):
            try:
                os.remove(path)
            except OSError:
                pass
        return existed
    conn = get_connection()
    cur = conn.execute("DELETE FROM saves WHERE slot_name = ?", (slot_name,))
    conn.execute("DELETE FROM save_index WHERE slot_name = ?", (slot_name,))
    conn.commit()
    deleted = cur.rowcount > 0
    conn.close()
    return deleted


# ---------------------------------------------------------------------------
# Saving and loading the game state (both versions)
# ---------------------------------------------------------------------------

def save_game_state(slot_name: str, live_state: dict, current_year: int, current_race: int):
    """Save the game (live_state as made by state.dump_state())."""
    if not _files_on():
        from app.simulation import state as state_module
        save_game(slot_name, state_module.serialize_for_json(live_state), current_year, current_race)
        return
    os.makedirs(_saves_dir(), exist_ok=True)
    about = {"format": SAVE_FORMAT, "version": 2, "slot_name": slot_name, "current_year": current_year, "current_race": current_race}
    if SPLIT_STATE is not None:
        live_state, pieces = SPLIT_STATE(live_state)
        about.update(pieces)
    write_state_file(_state_file(slot_name), {**about, "state": live_state})
    try:
        os.remove(_save_file(slot_name))  # an older JSON save under this name
    except OSError:
        pass
    list_save(slot_name, current_year, current_race)


def list_save(slot_name: str, current_year, current_race):
    """(Browser version) Put a save on the Load list."""
    index = _read_index()
    index[slot_name] = {"current_year": current_year, "current_race": current_race,
                        "updated_at": datetime.now(timezone.utc).isoformat()}
    _write_index(index)


def save_exists(slot_name: str) -> bool:
    if _files_on():
        return os.path.exists(_state_file(slot_name)) or slot_name in _read_index()
    return any(s.get("slot_name") == slot_name for s in list_saves())


def load_game_state(slot_name: str) -> Optional[dict]:
    """A saved game, ready for state.load_state() (None if there's no such
    save). Reads older JSON saves too."""
    from app.simulation import state as state_module
    if _files_on() and os.path.exists(_state_file(slot_name)):
        payload = read_state_file(_state_file(slot_name))
        return (JOIN_STATE(payload) if payload.get("archive") else payload)["state"]
    loaded = load_game(slot_name)
    if loaded is None:
        return None
    return state_module.deserialize_from_json(loaded, copy=False)


def release_save_file_copy(slot_name: str):
    """(Browser version) Remove the in-memory copy of a save's file once it
    has been read -- the worker keeps the save in the browser's storage, and
    only writes back files the engine itself wrote."""
    if not SAVE_BLOB_DIR:
        return
    for path in (_state_file(slot_name), _save_file(slot_name)):
        if os.path.dirname(path) == SAVE_BLOB_DIR.rstrip("/"):
            try:
                os.remove(path)
            except OSError:
                pass


def save_file_path(slot_name: str) -> Optional[str]:
    """(Browser version) The save's file, for exporting -- an older JSON
    save is converted to the current format first."""
    if not os.path.exists(_state_file(slot_name)):
        live = load_game_state(slot_name)
        if live is None:
            return None
        info = _read_index().get(slot_name, {})
        save_game_state(slot_name, live, info.get("current_year", live.get("current_year")),
                        info.get("current_race", live.get("current_race", 0)))
    return _state_file(slot_name)


def import_save_file(slot_name: str, path: str) -> dict:
    """(Browser version) Add an exported save file as a save slot. Takes the
    current format, or an older JSON export."""
    from app.simulation import state as state_module
    with open(path, "rb") as f:
        head = f.read(len(SAVE_MAGIC))
    if head == BUNDLE_MAGIC:
        live = read_bundle(path)["state"]
    elif head in (SAVE_MAGIC, SAVE_MAGIC_V2):
        payload = read_state_file(path)  # checks it's a readable save
        live = payload["state"]
    elif head[:1] == b"{":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        saved = data.get("state") if isinstance(data, dict) and data.get("format") == SAVE_FORMAT else None
        if not isinstance(saved, dict):
            raise ValueError("That file isn't an NManager save.")
        live = state_module.deserialize_from_json(saved, copy=False)
    else:
        raise ValueError("That file isn't an NManager save.")
    if "current_year" not in live:
        raise ValueError("That file isn't an NManager save.")
    save_game_state(slot_name, live, live.get("current_year"), live.get("current_race", 0))
    return {"imported": True, "slot_name": slot_name}
