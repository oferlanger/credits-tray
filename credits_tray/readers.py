"""Read each service's balance and turn it into one panel row."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import config
from .discover import CREATE_NO_WINDOW, claude_path
from .keystore import missing_fields, values_for
from .spec import fill, get_path

UA = "CreditsTray/1.0 (+balance check)"


# ---------- fetching ----------

def fetch_api(spec: dict, values: dict[str, str] | None = None) -> object:
    values = values if values is not None else values_for(spec)
    req = spec["request"]
    url = fill(req["url"], values)
    headers = {"user-agent": UA, "accept": "application/json"}
    headers.update({k: fill(v, values) for k, v in req["headers"].items()})
    if req["basic_auth"]:
        token = base64.b64encode(fill(req["basic_auth"], values).encode()).decode()
        headers["authorization"] = f"Basic {token}"
    body = fill(req["body"], values).encode() if req["body"] else None
    if body and "content-type" not in {k.lower() for k in headers}:
        headers["content-type"] = "application/json"
    r = urllib.request.Request(url, data=body, headers=headers, method=req["method"])
    try:
        with urllib.request.urlopen(r, timeout=25) as res:
            return json.loads(res.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        hint = "the key was refused" if e.code in (401, 403) else f"HTTP {e.code}"
        raise RuntimeError(hint) from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"no connection ({e.reason})") from None


CONNECTOR_PROMPT = (
    "Call the tool named \"{tool}\" of the MCP connector whose name contains \"{connector}\" exactly once, with no "
    "arguments. Then reply with nothing but the exact text the tool returned. If you cannot find or call it, reply "
    "with exactly: UNAVAILABLE"
)


def fetch_connector(spec: dict) -> object:
    exe = claude_path()
    if not exe:
        raise RuntimeError("Claude Code is not installed")
    conn = spec["connector"]
    under = conn.replace(" ", "_")
    allowed = [f"mcp__claude_ai_{under}__{spec['tool']}", f"mcp__{under.lower()}__{spec['tool']}", f"mcp__{under}__{spec['tool']}"]
    args = [exe, "-p", CONNECTOR_PROMPT.format(tool=spec["tool"], connector=conn), "--output-format", "json",
            "--tools", "", "--allowedTools", *allowed, "--setting-sources", "", "--no-session-persistence",
            "--model", "haiku"]
    with tempfile.TemporaryDirectory(prefix="credits-tray-") as cwd:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=180,
                              creationflags=CREATE_NO_WINDOW)
    try:
        text = (json.loads(proc.stdout).get("result") or "").strip()
    except Exception:
        raise RuntimeError("Claude Code returned nothing readable") from None
    if not text or "UNAVAILABLE" in text:
        raise RuntimeError(f"the {conn} connector is not connected in your Claude account")
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start: end + 1])
    raise RuntimeError("the connector's reply had no numbers")


def fetch_file(spec: dict) -> object:
    path = os.path.expandvars(os.path.expanduser(spec["path"]))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------- extracting ----------

def _num(v) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", "").replace("$", "").strip())
        except ValueError:
            return None
    return None


def _when(v, fmt: str) -> int | None:
    if v in (None, ""):
        return None
    try:
        if fmt == "unix":
            return int(float(v) * 1000)
        if fmt == "unix_ms":
            return int(float(v))
        if fmt == "iso":
            return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except Exception:
        return None
    n = _num(v)  # guess: seconds or milliseconds
    if n:
        return int(n * 1000) if n < 1e12 else int(n)
    return None


def extract(spec: dict, data: object) -> dict:
    """Numbers out of a JSON reply, by the spec's paths. Raises when nothing usable is there."""
    rd = spec["read"]
    remaining = _num(get_path(data, rd["remaining"]))
    used = _num(get_path(data, rd["used"]))
    total = _num(get_path(data, rd["total"]))
    if total is None and rd.get("total_fixed") is not None:
        total = float(rd["total_fixed"])
    if remaining is None and used is not None and total is not None:
        remaining = max(0.0, total - used)
    if used is None and remaining is not None and total is not None:
        used = max(0.0, total - remaining)
    if remaining is None:
        raise RuntimeError("the reply did not contain the balance")
    cur = rd["currency"]
    currency = get_path(data, cur) if cur and not (cur.isupper() and len(cur) == 3) else cur
    plan = get_path(data, rd["plan"]) if rd["plan"] else None
    detail = get_path(data, rd.get("detail", "")) if rd.get("detail") else None
    return {
        "detail": str(detail)[:80] if detail not in (None, "") else "",
        "remaining": remaining,
        "used": used,
        "total": total,
        "currency": str(currency or ""),
        "plan": str(plan) if plan not in (None, "") else "",
        "resets_at": _when(get_path(data, rd["resets_at"]), rd["resets_at_format"]),
    }


def read_now(spec: dict) -> dict:
    """Fetch and extract one service. Returns a reading dict (status ok) or raises RuntimeError."""
    kind = spec["kind"]
    if kind == "api":
        if missing_fields(spec):
            raise RuntimeError("needs its key")
        data = fetch_api(spec)
    elif kind == "claude_connector":
        data = fetch_connector(spec)
    elif kind == "local_file":
        try:
            data = fetch_file(spec)
        except FileNotFoundError:
            raise RuntimeError("its app is not installed on this PC") from None
    else:
        raise RuntimeError(f"{kind} services are not read here")
    return {"status": "ok", **extract(spec, data)}


def record(spec: dict, reading: dict | None, error: str = "") -> None:
    """Keep the last good numbers; a failure only updates the status line."""
    old = config.load_readings().get(spec["id"], {})
    if reading:
        peak = max(old.get("peak") or 0, reading["remaining"])
        config.save_reading(spec["id"], {**reading, "peak": peak, "good_at": int(time.time() * 1000), "error": ""})
    else:
        config.save_reading(spec["id"], {**old, "status": old.get("status") if old.get("good_at") else "error", "error": error[:160]})


# ---------- rows ----------

def fmt(n: float) -> str:
    return f"{n:,.0f}" if float(n).is_integer() else f"{n:,.2f}"


def money(n: float, currency: str) -> str:
    sym = {"USD": "$", "EUR": "€", "GBP": "£", "ILS": "₪"}.get((currency or "USD").upper())
    return f"{sym}{n:,.2f}" if sym else f"{n:,.2f} {currency}"


def _date(ms: int) -> str:
    d = datetime.fromtimestamp(ms / 1000)
    return f"{d.day} {d:%b}"


def _plan(text: str) -> str:
    t = text.replace("FLOW_", "").replace("_", " ").strip()
    return f"{t[:1].upper()}{t[1:].lower()} plan" if t else ""


def row_for(spec: dict, rd: dict | None) -> dict:
    name = spec["name"]
    base = {"id": spec["id"], "service": name, "kind": spec["kind"], "link": spec["login_url"]}
    if spec["kind"] == "link":
        return {**base, "value": "Open", "unit": "", "sub": spec["notes"] or "No automatic reading.", "right": "",
                "ratio": None, "tone": "link"}
    if spec["kind"] == "api" and missing_fields(spec):
        return {**base, "value": "Add key", "unit": "", "sub": "Right-click the tray icon, Add or edit tools.",
                "right": "", "ratio": None, "tone": "missing"}
    if not rd or not rd.get("good_at"):
        if spec["kind"] == "browser":
            signed_out = (rd or {}).get("status") == "signed_out"
            return {**base, "value": "Sign in" if signed_out else "Waiting", "unit": "",
                    "sub": f"Sign in to {name} in Chrome; the Credits Tray extension reads it there."
                    if signed_out else "Arrives from the Credits Tray extension in Chrome.",
                    "right": "", "ratio": None, "tone": "missing"}
        err = (rd or {}).get("error")
        return {**base, "value": "n/a" if err else "Reading", "unit": "", "sub": err or "First reading in progress.",
                "right": "", "ratio": None, "tone": "error" if err else "missing"}

    remaining, total, used = rd["remaining"], rd.get("total"), rd.get("used")
    is_money = spec["read"]["money"]
    value = money(remaining, rd.get("currency")) if is_money else fmt(remaining)
    unit = "" if is_money else (spec["read"]["unit"] or "")
    if unit == "%":
        value, unit = f"{fmt(remaining)}%", "left"
    elif unit and not unit.endswith(("left", "week", "month")) and total:
        unit = f"{unit} left"
    if total and spec["read"]["unit"] == "%":
        ratio = remaining / total
        sub = f"{fmt(used if used is not None else total - remaining)}% used"
    elif total:
        ratio = remaining / total if total else None
        shown_used = used if used is not None else total - remaining
        sub = (f"{money(shown_used, rd.get('currency'))} of {money(total, rd.get('currency'))} used" if is_money
               else f"{fmt(shown_used)} of {fmt(total)} used")
    else:
        peak = rd.get("peak") or remaining
        ratio = remaining / peak if peak else None
        show = (lambda v: money(v, rd.get("currency"))) if is_money else fmt
        sub = f"{show(remaining)} of {show(peak)} since the last top-up"
    right = ", ".join(x for x in [_plan(rd.get("plan") or ""),
                                  f"renews {_date(rd['resets_at'])}" if rd.get("resets_at") else ""] if x) or rd.get("detail", "")
    tone = "warn" if ratio is not None and ratio < spec.get("low_below", 0.2) else "ok"
    if rd.get("error"):
        sub = f"Reading from {datetime.fromtimestamp(rd['good_at'] / 1000):%H:%M} (now: {rd['error']})"
    if rd.get("status") == "signed_out":
        sub = f"Last read {datetime.fromtimestamp(rd['good_at'] / 1000):%d %b %H:%M}; sign in to {name} in Chrome."
    return {**base, "value": value, "unit": unit, "sub": sub, "right": right, "ratio": ratio, "tone": tone,
            "amount": remaining}


def rows(services: list[dict]) -> list[dict]:
    readings = config.load_readings()
    return [row_for(s, readings.get(s["id"])) for s in services]


def due(spec: dict, now_ms: int) -> bool:
    if spec["kind"] not in ("api", "claude_connector", "local_file"):
        return False
    rd = config.load_readings().get(spec["id"]) or {}
    return now_ms - (rd.get("at") or 0) >= spec.get("every_minutes", 15) * 60_000


def ingest_browser(spec: dict, payload: dict) -> None:
    """A reading posted by the Chrome extension: the raw JSON reply of the spec's endpoint."""
    status = payload.get("status")
    if status == "ok":
        try:
            record(spec, {"status": "ok", **extract(spec, payload.get("data"))})
        except RuntimeError:
            record(spec, None, "signed out or the page changed")
            _mark(spec, "signed_out")
    else:
        record(spec, None, "signed out" if status == "signed_out" else str(payload.get("detail") or "error"))
        _mark(spec, "signed_out" if status == "signed_out" else "error")


def _mark(spec: dict, status: str) -> None:
    rd = config.load_readings().get(spec["id"]) or {}
    config.save_reading(spec["id"], {**rd, "status": status})


def utcnow_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)
