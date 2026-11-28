"""Service specs: how one service's balance is read.

A spec is plain JSON with no secrets in it. Secrets (API keys, tokens) live in Windows Credential Manager,
keyed by the spec id and field key (see secrets.py). Built-in specs ship in catalog/; specs found on the web
by discover.py and the user's own edits live in the user's config folder.

Kinds:
  api               GET/POST an HTTP endpoint with the user's key, read numbers from the JSON reply.
  browser           The same, but fetched by the Chrome extension with the user's signed-in browser session
                    (for services whose balance has no public API). No key is stored anywhere.
  claude_connector  Ask Claude Code (headless) to call one tool of a claude.ai connector, e.g. a "balance" tool.
  local_file        Read numbers from a JSON file on this PC (another app's cache, a settings file).
  link              No way to read it automatically: the row only opens the service's usage page.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

KINDS = ("api", "browser", "claude_connector", "local_file", "link")

# JSON schema for a spec. discover.py hands it to Claude as the required output shape.
SPEC_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["found", "name", "kind", "fields", "request", "read", "login_url", "docs_url", "notes", "confidence"],
    "properties": {
        "found": {"type": "boolean", "description": "true when a working way to read the balance was found"},
        "name": {"type": "string", "description": "The service's proper name, e.g. ElevenLabs"},
        "kind": {"type": "string", "enum": list(KINDS)},
        "fields": {
            "type": "array",
            "description": "What the user must paste once (API key, account id). Empty for browser and link kinds.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["key", "label", "where", "secret"],
                "properties": {
                    "key": {"type": "string", "pattern": "^[a-z][a-z0-9_]{1,30}$"},
                    "label": {"type": "string"},
                    "where": {"type": "string", "description": "Where in the service's site the user finds it"},
                    "secret": {"type": "boolean"},
                    "env": {"type": "string", "description": "Conventional environment variable name, if any"},
                },
            },
        },
        "request": {
            "type": "object",
            "additionalProperties": False,
            "required": ["method", "url", "headers", "basic_auth", "body"],
            "properties": {
                "method": {"type": "string", "enum": ["GET", "POST"]},
                "url": {"type": "string", "description": "May contain {field_key} placeholders"},
                "headers": {"type": "object", "additionalProperties": {"type": "string"}},
                "basic_auth": {"type": "string", "description": "'{user_field}:{pass_field}' or empty"},
                "body": {"type": "string"},
            },
        },
        "read": {
            "type": "object",
            "additionalProperties": False,
            "required": ["remaining", "used", "total", "unit", "money", "currency", "plan", "resets_at", "resets_at_format"],
            "properties": {
                "remaining": {"type": "string", "description": "Dot path in the JSON reply, e.g. data.credits.remaining; empty if none"},
                "used": {"type": "string"},
                "total": {"type": "string"},
                "unit": {"type": "string", "description": "credits, characters, minutes, USD ..."},
                "money": {"type": "boolean"},
                "currency": {"type": "string", "description": "Dot path to the currency code, or a fixed code like USD"},
                "plan": {"type": "string", "description": "Dot path to the plan name, or empty"},
                "resets_at": {"type": "string", "description": "Dot path to the renewal date, or empty"},
                "resets_at_format": {"type": "string", "enum": ["", "unix", "unix_ms", "iso"]},
                "detail": {"type": "string", "description": "Optional dot path to a short text shown on the right"},
            },
        },
        "login_url": {"type": "string", "description": "The page where the user sees usage/billing"},
        "docs_url": {"type": "string", "description": "The documentation page the endpoint came from"},
        "connector": {"type": "string", "description": "claude_connector kind: connector name, e.g. Higgsfield"},
        "tool": {"type": "string", "description": "claude_connector kind: tool name, e.g. balance"},
        "notes": {"type": "string", "description": "One or two plain sentences for the user"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
}

CATALOG_DIR = Path(__file__).resolve().parent / "catalog"


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "service"


def normalize(raw: dict, sid: str | None = None) -> dict:
    """Fill defaults so readers never have to check for missing keys."""
    spec = dict(raw)
    spec.setdefault("name", sid or "Service")
    spec["id"] = sid or spec.get("id") or slug(spec["name"])
    spec.setdefault("kind", "link")
    spec.setdefault("fields", [])
    req = dict(spec.get("request") or {})
    req.setdefault("method", "GET")
    req.setdefault("url", "")
    req.setdefault("headers", {})
    req.setdefault("basic_auth", "")
    req.setdefault("body", "")
    spec["request"] = req
    read = dict(spec.get("read") or {})
    for k in ("remaining", "used", "total", "unit", "currency", "plan", "resets_at", "resets_at_format"):
        read.setdefault(k, "")
    read.setdefault("money", False)
    spec["read"] = read
    for k in ("login_url", "docs_url", "connector", "tool", "notes", "path"):
        spec.setdefault(k, "")
    spec.setdefault("every_minutes", 60 if spec["kind"] == "claude_connector" else 15)
    spec.setdefault("low_below", 0.2)
    return spec


def load_catalog() -> dict[str, dict]:
    out = {}
    for f in sorted(CATALOG_DIR.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        spec = normalize(data, f.stem)
        out[spec["id"]] = spec
    return out


def find_in_catalog(name: str, catalog: dict[str, dict] | None = None) -> dict | None:
    catalog = catalog if catalog is not None else load_catalog()
    want = slug(name).replace("-", "")
    for spec in catalog.values():
        names = [spec["id"], spec["name"], *spec.get("aliases", [])]
        if any(slug(n).replace("-", "") == want for n in names):
            return spec
    return None


def get_path(data: Any, path: str) -> Any:
    """Read `a.b[0].c` or `rows[name=Plan A].value` from parsed JSON. Returns None when any step is missing."""
    if not path:
        return None
    cur = data
    for part in re.findall(r"\[[^\]=]+=[^\]]*\]|\[\d+\]|[^.\[\]]+", path):
        if part.startswith("[") and "=" in part:
            key, want = part[1:-1].split("=", 1)
            if not isinstance(cur, list):
                return None
            cur = next((x for x in cur if isinstance(x, dict) and str(x.get(key)) == want), None)
            if cur is None:
                return None
        elif part.startswith("["):
            idx = int(part[1:-1])
            if not isinstance(cur, list) or idx >= len(cur):
                return None
            cur = cur[idx]
        else:
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
    return cur


def fill(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{([a-z][a-z0-9_]*)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def placeholders(spec: dict) -> set[str]:
    req = spec["request"]
    text = " ".join([req["url"], req["basic_auth"], req["body"], *req["headers"].values()])
    return set(re.findall(r"\{([a-z][a-z0-9_]*)\}", text))
