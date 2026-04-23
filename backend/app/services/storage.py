from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import BASE_DIR, PARAMS

WATCHLIST_PATH = BASE_DIR / PARAMS['paths']['watchlist_store']
CLICK_LOG_PATH = BASE_DIR / PARAMS['paths']['click_log']


def _ensure_file(path: Path, default: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(json.dumps(default, indent=2), encoding='utf-8')


def load_json(path: Path, default: Any) -> Any:
    _ensure_file(path, default)
    return json.loads(path.read_text(encoding='utf-8'))


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding='utf-8')


def get_watchlist() -> list[int]:
    return load_json(WATCHLIST_PATH, [])


def add_to_watchlist(movie_id: int) -> list[int]:
    watchlist = get_watchlist()
    if movie_id not in watchlist:
        watchlist.append(movie_id)
        save_json(WATCHLIST_PATH, watchlist)
    return watchlist


def remove_from_watchlist(movie_id: int) -> list[int]:
    watchlist = [item for item in get_watchlist() if item != movie_id]
    save_json(WATCHLIST_PATH, watchlist)
    return watchlist


def log_click(movie_id: int, source: str) -> dict:
    payload = load_json(CLICK_LOG_PATH, {'events': []})
    payload['events'].append({'movie_id': movie_id, 'source': source})
    save_json(CLICK_LOG_PATH, payload)
    return payload
