"""Where the user's own data lives: %APPDATA%\\CreditsTray (never inside the program folder or the repository).

  services.json   the user's list of services (specs, no secrets)
  readings.json   last good reading per service, peaks for bars, status
  settings.json   chip position and small preferences
  credits-tray.log
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

from .spec import normalize

APP_DIR = Path(os.environ.get("CREDITS_TRAY_HOME") or Path(os.environ.get("APPDATA", Path.home())) / "CreditsTray")
SERVICES = APP_DIR / "services.json"
READINGS = APP_DIR / "readings.json"
SETTINGS = APP_DIR / "settings.json"
LOG = APP_DIR / "credits-tray.log"

_lock = threading.RLock()  # readings are written from several reader threads


def log(msg: str) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except Exception:
        pass


def _read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write(path: Path, data) -> None:
    with _lock:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)


def load_services() -> list[dict]:
    return [normalize(s, s.get("id")) for s in _read(SERVICES, {"services": []}).get("services", [])]


def save_services(services: list[dict]) -> None:
    _write(SERVICES, {"version": 1, "services": services})


def upsert_service(spec: dict) -> None:
    services = [s for s in load_services() if s["id"] != spec["id"]]
    services.append(spec)
    save_services(services)


def remove_service(sid: str) -> None:
    save_services([s for s in load_services() if s["id"] != sid])


def load_readings() -> dict:
    return _read(READINGS, {})


def save_reading(sid: str, reading: dict) -> None:
    with _lock:  # load and write as one step, or two readers finishing together lose one reading
        data = load_readings()
        data[sid] = {**reading, "at": int(time.time() * 1000)}
        _write(READINGS, data)


def load_settings() -> dict:
    return _read(SETTINGS, {})


def save_settings(data: dict) -> None:
    _write(SETTINGS, data)


def use_home(path: Path) -> None:
    """Point every file at another folder (demo mode, tests)."""
    global APP_DIR, SERVICES, READINGS, SETTINGS, LOG
    APP_DIR = Path(path)
    SERVICES, READINGS, SETTINGS, LOG = (APP_DIR / n for n in ("services.json", "readings.json", "settings.json",
                                                                 "credits-tray.log"))
