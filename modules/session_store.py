"""Temporary, in-memory storage of each visitor's results.

Nothing is written to disk. Data disappears after SESSION_TTL_MINUTES,
when the user presses "Delete my data", or when the server stops.
"""
import copy
import secrets
import threading
import time

import config

_store: dict = {}
_lock = threading.Lock()


def new_id() -> str:
    return secrets.token_urlsafe(24)


def _purge(now: float) -> None:
    limit = config.SESSION_TTL_MINUTES * 60
    for key in [k for k, v in _store.items() if now - v["used"] > limit]:
        del _store[key]
    while len(_store) > config.MAX_SESSIONS:
        del _store[min(_store, key=lambda k: _store[k]["used"])]


def get(session_id: str) -> dict:
    """Return a copy of the visitor's data: {'analysis': ..., 'profile': {...}}."""
    with _lock:
        _purge(time.time())
        entry = _store.get(session_id)
        if not entry:
            return {"analysis": None, "profile": {}}
        entry["used"] = time.time()
        return copy.deepcopy({"analysis": entry["analysis"], "profile": entry["profile"]})


def update(session_id: str, analysis: dict = None, profile: dict = None) -> None:
    with _lock:
        entry = _store.setdefault(session_id, {"analysis": None, "profile": {}, "used": 0})
        entry["used"] = time.time()
        if analysis is not None:
            entry["analysis"] = analysis
        if profile is not None:
            entry["profile"].update(profile)
        _purge(time.time())


def delete(session_id: str) -> None:
    with _lock:
        _store.pop(session_id, None)
