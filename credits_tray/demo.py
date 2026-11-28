"""`python -m credits_tray demo`: the real app with made-up sample balances, to see how it looks before adding
your own tools. Uses a throwaway folder; your own tool list, readings and keys are not touched."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

DAY = 86_400_000

SAMPLE = {
    "elevenlabs": {"used": 37600, "limit": 100000, "plan": "creator", "reset": 9},
    "openrouter": {"usage": 31.6, "credits": 50},
    "heygen": {"remain": 410, "total": 1500, "tier": "creator", "reset": 17},
    "twilio": {"balance": "4.10", "currency": "USD"},
    "wispr": {"words": 550},
}


def prepare() -> Path:
    home = Path(tempfile.mkdtemp(prefix="credits-tray-demo-"))
    os.environ["CREDITS_TRAY_HOME"] = str(home)
    from . import config
    config.use_home(home)
    now = int(time.time() * 1000)
    data = json.loads(json.dumps(SAMPLE))
    data["elevenlabs"]["reset"] = (now + SAMPLE["elevenlabs"]["reset"] * DAY) // 1000
    data["heygen"]["reset"] = (now + SAMPLE["heygen"]["reset"] * DAY) // 1000
    sample = home / "sample.json"
    sample.write_text(json.dumps(data), encoding="utf-8")
    path = str(sample)

    def svc(sid, name, short, read, notes=""):
        return {"id": sid, "name": name, "short": short, "kind": "local_file", "path": path, "read": read,
                "login_url": "", "notes": notes, "every_minutes": 1}

    services = [
        svc("elevenlabs", "ElevenLabs", "EL", {"used": "elevenlabs.used", "total": "elevenlabs.limit", "unit": "characters",
                                              "plan": "elevenlabs.plan", "resets_at": "elevenlabs.reset", "resets_at_format": "unix"}),
        svc("openrouter", "OpenRouter", "OR", {"used": "openrouter.usage", "total": "openrouter.credits", "money": True,
                                              "currency": "USD", "unit": "USD"}),
        svc("heygen", "HeyGen", "HG", {"remaining": "heygen.remain", "total": "heygen.total", "unit": "credits",
                                       "plan": "heygen.tier", "resets_at": "heygen.reset", "resets_at_format": "unix"}),
        svc("twilio", "Twilio", "TW", {"remaining": "twilio.balance", "money": True, "currency": "twilio.currency"}),
        svc("wispr-flow", "Wispr Flow", "WF", {"used": "wispr.words", "total_fixed": 2000, "unit": "words left this week"}),
        {"id": "midjourney", "name": "Midjourney", "short": "MJ", "kind": "link",
         "login_url": "https://www.midjourney.com/account", "notes": "No public balance reading; opens the usage page."},
    ]
    (home / "services.json").write_text(json.dumps({"version": 1, "services": services}), encoding="utf-8")
    # A higher earlier balance, so Twilio's bar shows how much of the last top-up is left
    (home / "readings.json").write_text(json.dumps({"twilio": {"peak": 25.0}}), encoding="utf-8")
    (home / "settings.json").write_text(json.dumps({"chipService": "heygen"}), encoding="utf-8")
    return home


def run() -> None:
    prepare()
    from . import app
    app.DEMO = True
    app.main()
