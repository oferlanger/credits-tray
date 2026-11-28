"""The "Add or edit tools" window: the user types the names of the paid tools they use; each one is matched
in the built-in catalog or looked up on the web, the user pastes its key once, tests it, and adds it."""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from typing import Callable

from . import config, keystore, readers, theme as t
from .discover import discover
from .spec import find_in_catalog, load_catalog

HOW = {
    "api": "Read with your own API key, straight from the service.",
    "browser": "Read in your own Chrome, where you are already signed in (Credits Tray extension). No key needed.",
    "claude_connector": "Read through the matching connector in your Claude account, once an hour.",
    "local_file": "Read from the service's desktop app on this PC.",
    "link": "This service has no way to read the balance automatically. The row opens its usage page.",
}
EXT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chrome-extension")


def _label(parent, text, size=10, color=t.MIST, bold=False, wrap=540, **kw):
    return tk.Label(parent, text=text, bg=kw.pop("bg", t.NAVY_900), fg=color,
                    font=(t.FONT, size, "bold" if bold else "normal"), justify="left", anchor="w",
                    wraplength=wrap, **kw)


def _button(parent, text, cmd, primary=False, bg=t.NAVY_900):
    b = tk.Label(parent, text=text, bg=t.GOLD_500 if primary else bg, fg=t.NAVY_950 if primary else t.GOLD_400,
                 font=(t.FONT, 9, "bold"), padx=12, pady=5, cursor="hand2",
                 highlightthickness=0 if primary else 1, highlightbackground=t.HAIRLINE)
    b.bind("<Button-1>", lambda e: cmd())
    return b


class SetupWindow:
    def __init__(self, root: tk.Tk, on_saved: Callable[[], None]):
        self.root = root
        self.on_saved = on_saved
        self.events: queue.Queue = queue.Queue()
        self.catalog = load_catalog()
        w = tk.Toplevel(root)
        self.win = w
        w.title("Credits Tray: your tools")
        w.configure(bg=t.NAVY_950)
        scale = root.winfo_fpixels("1i") / 96
        w.geometry(f"{int(640 * scale)}x{int(760 * scale)}")
        w.minsize(int(560 * scale), int(500 * scale))

        outer = tk.Frame(w, bg=t.NAVY_950)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=t.NAVY_950, highlightthickness=0, bd=0)
        sb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(canvas, bg=t.NAVY_950)
        win_id = canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        w.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"), add="+")

        pad = {"padx": 24}
        _label(self.body, "Y O U R   T O O L S", 11, t.IVORY, True, bg=t.NAVY_950).pack(fill="x", pady=(22, 2), **pad)
        _label(self.body, "Type the paid tools you use. Each one is found in the built-in list or looked up on the web, "
                          "then you paste its key once. Keys stay in Windows Credential Manager on this PC.",
               9, t.SLATE, bg=t.NAVY_950).pack(fill="x", **pad)

        self.current = tk.Frame(self.body, bg=t.NAVY_950)
        self.current.pack(fill="x", pady=(14, 0), **pad)

        add = tk.Frame(self.body, bg=t.NAVY_900, highlightthickness=1, highlightbackground=t.HAIRLINE)
        add.pack(fill="x", pady=(18, 0), **pad)
        _label(add, "ADD TOOLS", 9, t.GOLD_400, True).pack(fill="x", padx=16, pady=(12, 2))
        _label(add, "One name per line, for example: ElevenLabs, Twilio, OpenRouter, HeyGen.", 9, t.SLATE).pack(fill="x", padx=16)
        self.names = tk.Text(add, height=4, bg=t.NAVY_800, fg=t.IVORY, insertbackground=t.GOLD_400, relief="flat",
                             font=(t.FONT, 11), highlightthickness=1, highlightbackground=t.BORDER_SUBTLE,
                             highlightcolor=t.GOLD_500, padx=10, pady=8)
        self.names.pack(fill="x", padx=16, pady=(8, 10))
        row = tk.Frame(add, bg=t.NAVY_900)
        row.pack(fill="x", padx=16, pady=(0, 14))
        _button(row, "FIND THEM", self.find, primary=True).pack(side="left")
        known = ", ".join(s["name"] for s in self.catalog.values())
        _label(row, f"Built in: {known}", 8, t.SLATE, wrap=380).pack(side="left", padx=12)

        self.results = tk.Frame(self.body, bg=t.NAVY_950)
        self.results.pack(fill="x", pady=(8, 24), **pad)

        self.draw_current()
        w.after(150, self._pump)
        w.lift()
        w.focus_force()
        self.names.focus_set()

    # ---------- current list ----------

    def draw_current(self) -> None:
        for c in self.current.winfo_children():
            c.destroy()
        services = config.load_services()
        if not services:
            _label(self.current, "No tools yet.", 10, t.SLATE, bg=t.NAVY_950).pack(fill="x")
            return
        for s in services:
            r = tk.Frame(self.current, bg=t.NAVY_950)
            r.pack(fill="x", pady=3)
            _label(r, s["name"], 10, t.IVORY, True, bg=t.NAVY_950, wrap=200).pack(side="left")
            kind = {"api": "API key", "browser": "Chrome", "claude_connector": "Claude connector",
                    "local_file": "desktop app", "link": "link only"}[s["kind"]]
            _label(r, kind, 9, t.SLATE, bg=t.NAVY_950, wrap=200).pack(side="left", padx=10)
            _button(r, "Remove", lambda sid=s["id"]: self.remove(sid), bg=t.NAVY_950).pack(side="right")
            if s["fields"]:
                _button(r, "Change key", lambda sp=s: self.card(sp, "Saved earlier. Paste a new key to replace it."),
                        bg=t.NAVY_950).pack(side="right", padx=6)

    def remove(self, sid: str) -> None:
        spec = next((s for s in config.load_services() if s["id"] == sid), None)
        if spec:
            for f in spec["fields"]:
                keystore.delete_secret(sid, f["key"])
        config.remove_service(sid)
        self.draw_current()
        self.on_saved()

    # ---------- finding ----------

    def find(self) -> None:
        raw = self.names.get("1.0", "end")
        names = [n.strip(" ,;\t") for line in raw.splitlines() for n in line.split(",") if n.strip(" ,;\t")]
        self.names.delete("1.0", "end")
        for name in dict.fromkeys(names):
            spec = find_in_catalog(name, self.catalog)
            if spec:
                self.card(spec, "Found in the built-in list.")
            else:
                holder = self.placeholder(name)
                threading.Thread(target=self._lookup, args=(name, holder), daemon=True).start()

    def placeholder(self, name: str) -> tk.Frame:
        f = tk.Frame(self.results, bg=t.NAVY_900, highlightthickness=1, highlightbackground=t.BORDER_SUBTLE)
        f.pack(fill="x", pady=6)
        _label(f, name, 11, t.IVORY, True).pack(fill="x", padx=16, pady=(12, 2))
        _label(f, "Looking it up on the web. This takes up to a minute or two.", 9, t.SLATE).pack(fill="x", padx=16, pady=(0, 12))
        return f

    def _lookup(self, name: str, holder: tk.Frame) -> None:
        try:
            spec = discover(name)
            self.events.put(("found", holder, spec, None))
        except Exception as e:  # noqa: BLE001
            self.events.put(("found", holder, None, f"{name}: {e}"))

    def _pump(self) -> None:
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "found":
                    _, holder, spec, err = ev
                    holder.destroy()
                    if spec:
                        conf = {"high": "Looked up on the web.", "medium": "Looked up on the web; please check the test result.",
                                "low": "Looked up on the web, but the answer is uncertain; test before adding."}
                        self.card(spec, conf.get(spec.get("confidence"), "Looked up on the web."))
                    else:
                        f = tk.Frame(self.results, bg=t.NAVY_900, highlightthickness=1, highlightbackground=t.BORDER_SUBTLE)
                        f.pack(fill="x", pady=6)
                        _label(f, err or "Lookup failed", 10, t.WARNING).pack(fill="x", padx=16, pady=12)
                elif ev[0] == "tested":
                    _, label, text, color = ev
                    if label.winfo_exists():
                        label.configure(text=text, fg=color)
        except queue.Empty:
            pass
        if self.win.winfo_exists():
            self.win.after(150, self._pump)

    # ---------- one service card ----------

    def card(self, spec: dict, origin: str) -> None:
        f = tk.Frame(self.results, bg=t.NAVY_900, highlightthickness=1, highlightbackground=t.HAIRLINE)
        f.pack(fill="x", pady=6)
        head = tk.Frame(f, bg=t.NAVY_900)
        head.pack(fill="x", padx=16, pady=(12, 0))
        _label(head, spec["name"], 12, t.IVORY, True, wrap=300).pack(side="left")
        _label(head, origin, 8, t.SLATE, wrap=260).pack(side="right")
        _label(f, HOW.get(spec["kind"], ""), 9, t.MIST).pack(fill="x", padx=16, pady=(6, 0))
        if spec.get("notes"):
            _label(f, spec["notes"], 9, t.SLATE).pack(fill="x", padx=16, pady=(4, 0))

        entries: dict[str, tk.Entry] = {}
        existing = keystore.values_for(spec) if spec["fields"] else {}
        for fld in spec["fields"]:
            _label(f, fld["label"].upper(), 8, t.GOLD_400, True).pack(fill="x", padx=16, pady=(10, 0))
            e = tk.Entry(f, bg=t.NAVY_800, fg=t.IVORY, insertbackground=t.GOLD_400, relief="flat", font=(t.FONT, 10),
                         show="•" if fld.get("secret") else "", highlightthickness=1,
                         highlightbackground=t.BORDER_SUBTLE, highlightcolor=t.GOLD_500)
            e.pack(fill="x", padx=16, pady=(3, 0), ipady=4)
            if existing.get(fld["key"]) and not fld.get("secret"):
                e.insert(0, existing[fld["key"]])
            entries[fld["key"]] = e
            hint = f"Where: {fld.get('where')}" if fld.get("where") else ""
            if existing.get(fld["key"]) and fld.get("secret"):
                hint = (hint + "  ·  " if hint else "") + "Already saved; leave empty to keep it."
            if hint:
                _label(f, hint, 8, t.SLATE).pack(fill="x", padx=16)

        if spec["kind"] == "browser":
            host = spec["request"]["url"].split("/")[2] if "//" in spec["request"]["url"] else ""
            _label(f, "Once: in Chrome open chrome://extensions, turn on Developer mode, Load unpacked, and pick the "
                      f"folder {EXT_DIR}. Then click the Credits Tray extension icon and allow {host}.",
                   9, t.MIST).pack(fill="x", padx=16, pady=(8, 0))

        result = _label(f, "", 9, t.SLATE)
        result.pack(fill="x", padx=16, pady=(8, 0))
        bar = tk.Frame(f, bg=t.NAVY_900)
        bar.pack(fill="x", padx=16, pady=(8, 14))

        def values() -> dict[str, str]:
            vals = dict(existing)
            for k, e in entries.items():
                if e.get().strip():
                    vals[k] = e.get().strip()
            return vals

        def test() -> None:
            if spec["kind"] in ("browser", "link"):
                result.configure(text="Nothing to test here: it is read in Chrome or opens a page.", fg=t.SLATE)
                return
            result.configure(text="Testing...", fg=t.SLATE)
            vals = values()

            def run() -> None:
                try:
                    if spec["kind"] == "api":
                        missing = [x["label"] for x in spec["fields"] if not vals.get(x["key"])]
                        if missing:
                            raise RuntimeError(f"fill in {', '.join(missing)} first")
                        reading = readers.extract(spec, readers.fetch_api(spec, vals))
                    else:
                        reading = readers.read_now(spec)
                    row = readers.row_for(spec, {**reading, "good_at": 1, "peak": reading["remaining"]})
                    self.events.put(("tested", result, f"Works: {row['value']} {row['unit']}".strip(), t.SUCCESS))
                except Exception as e:  # noqa: BLE001
                    self.events.put(("tested", result, f"Did not work: {e}", t.WARNING))
            threading.Thread(target=run, daemon=True).start()

        def add() -> None:
            vals = values()
            missing = [x["label"] for x in spec["fields"] if not vals.get(x["key"])]
            if missing:
                result.configure(text=f"Fill in {', '.join(missing)} first.", fg=t.WARNING)
                return
            try:
                for fld in spec["fields"]:
                    if entries[fld["key"]].get().strip():
                        keystore.set_secret(spec["id"], fld["key"], vals[fld["key"]])
            except OSError as e:
                result.configure(text=f"Could not save the key: {e}", fg=t.DANGER)
                return
            clean = {k: v for k, v in spec.items() if k not in ("found",)}
            config.upsert_service(clean)
            result.configure(text="Added. It shows in the panel within a minute.", fg=t.SUCCESS)
            self.draw_current()
            self.on_saved()

        _button(bar, "ADD", add, primary=True).pack(side="left")
        if spec["kind"] not in ("browser", "link"):
            _button(bar, "Test", test).pack(side="left", padx=8)
        link = spec.get("login_url") or spec.get("docs_url")
        if link:
            _button(bar, "Open its page", lambda: os.startfile(link)).pack(side="left")
