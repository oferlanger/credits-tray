"""Credits Tray.

  pythonw -m credits_tray            start the tray app (a second start opens "Add or edit tools")
  python  -m credits_tray demo       see it with made-up sample balances (your own setup is not touched)
  python  -m credits_tray list       the configured tools and their last reading
  python  -m credits_tray add NAME   find a tool (catalog or web), ask for its key, test, add
  python  -m credits_tray remove ID  remove a tool and its saved key
  python  -m credits_tray test ID    read one tool now
  python  -m credits_tray import-env FILE
                                     copy keys from a KEY=value file (.env) into Credential Manager for the
                                     configured tools whose fields name that variable; values are never printed
  python  -m credits_tray export FILE  write the tool list (no keys) to move it to another PC or account
  python  -m credits_tray import FILE  read such a list (keys are asked again with `add` or the window)
"""
from __future__ import annotations

import getpass
import json
import sys

from . import config, keystore, readers
from .spec import find_in_catalog, normalize


def _add(name: str) -> None:
    spec = find_in_catalog(name)
    if spec:
        print(f"{spec['name']}: found in the built-in list.")
    else:
        from .discover import discover
        print(f"{name}: looking it up on the web...")
        spec = discover(name)
        print(f"{spec['name']}: {spec['kind']}, confidence {spec.get('confidence')}. {spec.get('notes')}")
    for f in spec["fields"]:
        have = keystore.get_secret(spec["id"], f["key"], f.get("env", ""))
        prompt = f"{f['label']} ({f.get('where')})" + (" [Enter keeps the saved one]" if have else "") + ": "
        val = (getpass.getpass(prompt) if f.get("secret") else input(prompt)).strip()
        if val:
            keystore.set_secret(spec["id"], f["key"], val)
    config.upsert_service({k: v for k, v in spec.items() if k != "found"})
    _test(spec["id"])


def _test(sid: str) -> None:
    spec = next((s for s in config.load_services() if s["id"] == sid), None)
    if not spec:
        sys.exit(f"No tool with id {sid}")
    if spec["kind"] in ("browser", "link"):
        print(f"{spec['name']}: read in Chrome / opens a page; nothing to test here.")
        return
    try:
        reading = readers.read_now(spec)
        readers.record(spec, reading)
        row = readers.row_for(spec, config.load_readings().get(sid))
        print(f"{spec['name']}: {row['value']} {row['unit']}  ({row['sub']})")
    except Exception as e:  # noqa: BLE001
        readers.record(spec, None, str(e))
        print(f"{spec['name']}: did not work: {e}")


def _import_env(path: str) -> None:
    pairs = {}
    for line in open(path, encoding="utf-8"):
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            pairs[k.strip()] = v.strip().strip("'\"")
    for spec in config.load_services():
        for f in spec["fields"]:
            if f.get("env") and pairs.get(f["env"]):
                keystore.set_secret(spec["id"], f["key"], pairs[f["env"]])
                print(f"{spec['name']}: {f['label']} saved")


def main(argv: list[str]) -> None:
    if not argv:
        from .app import main as run
        run()
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "demo":
        from .demo import run
        run()
    elif cmd == "list":
        readings = config.load_readings()
        for s in config.load_services():
            row = readers.row_for(s, readings.get(s["id"]))
            print(f"{s['id']:<16} {s['kind']:<16} {row['value']} {row['unit']}")
    elif cmd == "add" and rest:
        _add(" ".join(rest))
    elif cmd == "remove" and rest:
        spec = next((s for s in config.load_services() if s["id"] == rest[0]), None)
        for f in (spec or {}).get("fields", []):
            keystore.delete_secret(rest[0], f["key"])
        config.remove_service(rest[0])
    elif cmd == "test" and rest:
        _test(rest[0])
    elif cmd == "import-env" and rest:
        _import_env(rest[0])
    elif cmd == "export" and rest:
        with open(rest[0], "w", encoding="utf-8") as f:
            json.dump({"version": 1, "services": config.load_services()}, f, indent=2, ensure_ascii=False)
        print(f"Saved {len(config.load_services())} tools (no keys) to {rest[0]}")
    elif cmd == "import" and rest:
        data = json.load(open(rest[0], encoding="utf-8"))
        for s in data.get("services", []):
            config.upsert_service(normalize(s, s.get("id")))
        print("Imported. Paste each tool's key again in Add or edit tools.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
