"""The tray app: tray icon, taskbar chip, panel, background readings, and the local receiver."""
from __future__ import annotations

import ctypes
import json
import queue
import sys
import threading
import time
import tkinter as tk
import winreg
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

from . import config, readers, theme as t
from .ui import Chip, Panel

RECEIVER_PORT = 47811
TICK_S = 60
DEMO = False  # set by demo.py: sample data, no single-instance lock, no receiver


def draw_icon(rows: list[dict]) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=6, fill=t.NAVY_900, outline=t.GOLD_500, width=2)
    shown = [r for r in rows if r.get("tone") != "link"][:6] or [{}]
    n, gap, pad = len(shown), 3, 8
    bw = (size - 2 * pad - gap * (n - 1)) / n
    top, bottom = 10, size - 9
    for i, r in enumerate(shown):
        x0 = pad + i * (bw + gap)
        d.rectangle((x0, top, x0 + bw, bottom), fill=t.NAVY_700)
        h = t.health(r)
        frac = 1.0 if h is None and r.get("tone") == "ok" else (h if h is not None else 0.08)
        frac = max(0.08, min(1.0, frac))
        d.rectangle((x0, bottom - (bottom - top) * frac, x0 + bw, bottom), fill=t.color_for(r))
    return img


def tooltip(rows: list[dict]) -> str:
    parts = [f"{r['service']} {r.get('value') or '-'}" for r in rows if r.get("tone") != "link"]
    return ("Credits: " + " · ".join(parts))[:127] if parts else "Credits Tray"


class App:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.events: queue.Queue = queue.Queue()
        self.services: list[dict] = config.load_services()
        self.rows = readers.rows(self.services)
        self.updated = int(time.time() * 1000)
        self.busy: set[str] = set()
        self.setup_win = None
        self.panel = Panel(self.root, self)
        self.chip = Chip(self.root, self)
        self.icon = pystray.Icon(
            "CreditsTrayDemo" if DEMO else "CreditsTray",
            draw_icon(self.rows),
            tooltip(self.rows),
            menu=pystray.Menu(
                pystray.MenuItem("Show credits", lambda: self.events.put("toggle"), default=True),
                pystray.MenuItem("Refresh now", lambda: self.events.put("refresh")),
                pystray.MenuItem("Add or edit tools", lambda: self.events.put("setup")),
                pystray.MenuItem("Quit", lambda: self.events.put("quit")),
            ),
        )

    def spec(self, sid: str) -> dict | None:
        return next((s for s in self.services if s["id"] == sid), None)

    # ---------- loop ----------

    def run(self) -> None:
        if not DEMO:
            start_receiver(self)
        self.icon.run_detached()
        self.root.after(200, self._pump)
        self.root.after(1000, self._tick)
        self.root.after(5000, promote_icon)
        if not DEMO and not config.SERVICES.exists():
            self.root.after(1500, self.open_setup)
        self.root.mainloop()

    def _pump(self) -> None:
        try:
            while True:
                ev = self.events.get_nowait()
                if ev == "toggle":
                    self.panel.toggle()
                elif ev == "refresh":
                    self.refresh(force=True)
                elif ev == "setup":
                    self.open_setup()
                elif ev == "quit":
                    self.quit()
                    return
                elif ev == "reload":
                    self.refresh(reopen=bool(self.panel.win))
        except queue.Empty:
            pass
        self.root.after(200, self._pump)

    def _tick(self) -> None:
        self.read_due()
        self.refresh()
        self.root.after(TICK_S * 1000, self._tick)

    def read_due(self, force: bool = False) -> None:
        now = int(time.time() * 1000)
        for spec in self.services:
            if spec["id"] in self.busy or spec["kind"] not in ("api", "claude_connector", "local_file"):
                continue
            if force and spec["kind"] == "claude_connector" and not readers.due(spec, now - 10 * 60_000):
                continue  # a manual refresh does not re-ask Claude more than every 10 minutes
            if force or readers.due(spec, now):
                self.busy.add(spec["id"])
                threading.Thread(target=self._read_one, args=(spec,), daemon=True).start()

    def _read_one(self, spec: dict) -> None:
        try:
            readers.record(spec, readers.read_now(spec))
        except Exception as e:  # noqa: BLE001  a failed reading keeps the last good one
            readers.record(spec, None, str(e))
            config.log(f"{spec['id']}: {e}")
        finally:
            self.busy.discard(spec["id"])
            self.events.put("reload")

    def refresh(self, force: bool = False, reopen: bool = False) -> None:
        if force:
            self.read_due(force=True)
        self.services = config.load_services()
        self.rows = readers.rows(self.services)
        self.updated = int(time.time() * 1000)
        self.icon.icon = draw_icon(self.rows)
        self.icon.title = tooltip(self.rows)
        self.chip.update(self.rows)
        self.chip.place()
        if reopen and self.panel.win:
            self.panel.open()

    # ---------- actions ----------

    def open_setup(self) -> None:
        from .setup import SetupWindow
        self.panel.close()
        if self.setup_win and self.setup_win.win.winfo_exists():
            self.setup_win.win.deiconify()
            self.setup_win.win.lift()
            return
        self.setup_win = SetupWindow(self.root, on_saved=lambda: self.refresh(force=True))

    def menu_at(self, x: int, y: int) -> None:
        m = tk.Menu(self.root, tearoff=0, bg=t.NAVY_900, fg=t.IVORY, activebackground=t.NAVY_700,
                    activeforeground=t.GOLD_400, font=(t.FONT, 10))
        m.add_command(label="Show credits", command=self.panel.toggle)
        m.add_command(label="Refresh now", command=lambda: self.refresh(force=True))
        m.add_command(label="Add or edit tools", command=self.open_setup)
        m.add_separator()
        m.add_command(label="Quit", command=self.quit)
        m.tk_popup(x, y)

    def quit(self) -> None:
        self.panel.close()
        try:
            self.icon.stop()
        except Exception:
            pass
        self.root.quit()


# ---------- receiver: the Chrome extension posts readings of browser-kind services here ----------

def start_receiver(app: App) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: object | None = None) -> None:
            data = json.dumps(body).encode() if body is not None else b""
            self.send_response(code)
            if body is not None:
                self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _own(self) -> bool:
            # A custom header that web pages cannot send without a CORS preflight, which is never answered:
            # only the extension (or a local program) can talk to the receiver.
            return self.headers.get("x-credits-tray") == "1"

        def do_GET(self):  # noqa: N802
            if self.path == "/browser-specs" and self._own():
                specs = [{"id": s["id"], "name": s["name"], "url": s["request"]["url"], "method": s["request"]["method"],
                          "body": s["request"]["body"], "login_url": s["login_url"]}
                         for s in config.load_services() if s["kind"] == "browser"]
                return self._send(200, {"services": specs})
            if self.path == "/ping":
                return self._send(200, {"app": "credits-tray"})
            self._send(404)

        def do_POST(self):  # noqa: N802
            try:
                size = min(int(self.headers.get("content-length") or 0), 500_000)
                payload = json.loads(self.rfile.read(size) or b"{}")
            except Exception:
                return self._send(400)
            if self.path.startswith("/reading/") and self._own():
                spec = app.spec(self.path.split("/", 2)[2])
                if not spec or spec["kind"] != "browser":
                    return self._send(404)
                readers.ingest_browser(spec, payload)
            elif self.path == "/open-setup" and self._own():
                app.events.put("setup")
            elif self.path == "/heygen" and app.spec("heygen"):
                legacy_heygen(app.spec("heygen"), payload)  # the first, HeyGen-only extension
            else:
                return self._send(404)
            app.events.put("reload")
            self._send(204)

        def log_message(self, *args):
            pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", RECEIVER_PORT), Handler)
    except OSError as e:
        config.log(f"receiver port busy: {e}")
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()


def legacy_heygen(spec: dict, p: dict) -> None:
    if p.get("status") == "ok" and isinstance(p.get("remaining"), (int, float)):
        readers.record(spec, {"status": "ok", "remaining": float(p["remaining"]), "total": p.get("total"),
                              "used": p.get("used"), "currency": "", "plan": p.get("tier") or "",
                              "resets_at": p.get("resetsAt")})
    else:
        readers.record(spec, None, "signed out" if p.get("status") == "signed_out" else "error")


def promote_icon() -> None:
    """Windows 11 hides new tray icons in the overflow; ask for ours to be shown (Windows may ignore it)."""
    exe = str(Path(sys.executable)).lower()
    try:
        base = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\NotifyIconSettings")
    except OSError:
        return
    i = 0
    while True:
        try:
            name = winreg.EnumKey(base, i)
        except OSError:
            break
        i += 1
        try:
            with winreg.OpenKey(base, name, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                if str(winreg.QueryValueEx(k, "ExecutablePath")[0]).lower() == exe:
                    winreg.SetValueEx(k, "IsPromoted", 0, winreg.REG_DWORD, 1)
        except OSError:
            continue


def single_instance() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\CreditsTrayApp")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def main() -> None:
    if not DEMO and not single_instance():
        # Already running: a second start opens the setup window in the running app.
        try:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{RECEIVER_PORT}/open-setup", data=b"{}",
                                                          headers={"x-credits-tray": "1"}, method="POST"), timeout=3)
        except Exception:
            pass
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    t.load_font()
    try:
        App().run()
    except Exception as e:
        config.log(f"crash: {e!r}")
        raise
