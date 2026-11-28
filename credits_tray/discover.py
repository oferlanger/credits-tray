"""Find out, on the web, how a service's balance can be read.

Runs Claude Code headless (`claude -p`) with only the WebSearch and WebFetch tools, and asks for a spec that
matches spec.SPEC_SCHEMA. Nothing about the user is sent: only the service name the user typed.
Requires Claude Code installed and signed in (the same account this tool is used with).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile

from .spec import SPEC_SCHEMA, normalize, slug

CREATE_NO_WINDOW = 0x08000000

PROMPT = """You help a desktop widget show how much credit, quota or balance a person has left on an online service.

Service the person typed: "{name}"

Research it on the web (official API docs first) and return ONE spec that reads the remaining balance for the
person's own account. Rules:
- Prefer kind "api": a documented HTTPS endpoint that returns JSON with the remaining credits, quota, balance or usage
  and limit, authenticated with something the person can create in the service's settings (API key, token, account id).
  Put every value the person must paste in "fields" (secret=true for keys and tokens) and reference them in the request
  as {{field_key}} placeholders (in url, headers, basic_auth or body). Never invent an endpoint: it must appear in docs
  or reliable sources you actually read. Put that page in docs_url.
- If the balance is only visible in the signed-in web app (no public API), use kind "browser" ONLY when you found the
  exact JSON endpoint the web app calls; leave fields empty (the browser's own session is used).
- If the service has a claude.ai connector (MCP) with a balance/credits tool, you may use kind "claude_connector" with
  "connector" (connector name) and "tool" (tool name), and read paths into the tool's JSON reply.
- Otherwise use kind "link" with login_url = the page that shows usage or billing, found=false.
- "read" holds dot paths into the JSON reply (e.g. "data.subscription.remaining", arrays as "items[0].x").
  Give remaining, or used plus total, whichever the reply has. Empty string when not available.
- resets_at_format: unix (seconds), unix_ms, iso, or empty.
- notes: one or two plain sentences for a non-technical person (what will be shown, what they need to paste).
- confidence: high only when the endpoint and field names come straight from official docs.
Return only the structured result."""


def claude_path() -> str | None:
    found = shutil.which("claude")
    if found:
        return found
    for cand in (os.path.expanduser(r"~\.local\bin\claude.exe"), os.path.expandvars(r"%APPDATA%\npm\claude.cmd")):
        if os.path.exists(cand):
            return cand
    return None


def discover(name: str, timeout: int = 420, model: str = "sonnet") -> dict:
    """Returns a normalized spec. Raises RuntimeError with a plain message when the lookup could not run."""
    exe = claude_path()
    if not exe:
        raise RuntimeError("Claude Code is not installed on this PC, so services outside the catalog can't be looked up.")
    args = [
        exe, "-p", PROMPT.format(name=name.replace('"', "'")),
        "--output-format", "json",
        "--json-schema", json.dumps(SPEC_SCHEMA),
        "--tools", "WebSearch,WebFetch",
        "--allowedTools", "WebSearch,WebFetch",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--model", model,
    ]
    with tempfile.TemporaryDirectory(prefix="credits-tray-") as cwd:  # no project files nearby
        try:
            proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                                  timeout=timeout, creationflags=CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise RuntimeError("The web lookup took too long. Try again, or add the service by hand.")
    if proc.returncode != 0:
        raise RuntimeError(f"The web lookup failed: {(proc.stderr or proc.stdout).strip()[:200]}")
    try:
        outer = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("The web lookup returned something unreadable.")
    result = outer.get("structured_output")
    if not isinstance(result, dict):
        text = outer.get("result") or ""
        try:
            result = json.loads(text[text.index("{"): text.rindex("}") + 1])
        except Exception:
            raise RuntimeError("The web lookup returned no spec.")
    result["source"] = "web"
    return normalize(result, slug(result.get("name") or name))
