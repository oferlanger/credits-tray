"""The panel above the taskbar and the always-visible taskbar chip."""
from __future__ import annotations

import ctypes
import os
import time
import tkinter as tk
from ctypes import wintypes
from datetime import datetime
from typing import TYPE_CHECKING

from . import config, theme as t

if TYPE_CHECKING:
    from .app import App

PANEL_W = 400
user32 = ctypes.windll.user32
# Pointer-sized arguments: without them HWND_TOPMOST (-1) goes in as a 32-bit int, Windows reads an invalid
# handle (error 1400) and the window is never raised.
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_uint]
user32.SetWindowPos.restype = wintypes.BOOL
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t


def short_name(row: dict, spec: dict | None) -> str:
    if spec and spec.get("short"):
        return spec["short"]
    words = row.get("service", "").split()
    return "".join(w[0] for w in words[:2]).upper() if len(words) > 1 else row.get("service", "")[:2].upper()


def urgent(rows: list[dict]) -> tuple[str, str]:
    """The one service that most needs a look, as short text and its color."""
    best, best_score = None, 2.0
    for r in rows:
        if r.get("tone") == "link":
            continue
        if r.get("tone") in ("missing", "error"):
            score = -1.0
        else:
            if t.color_for(r) == t.GOLD_500:
                continue
            h = t.health(r)
            score = h if h is not None else 0.5
        if score < best_score:
            best, best_score = r, score
    if not best:
        return "All balances fine", t.SLATE
    if best.get("tone") in ("missing", "error"):
        return f"{best['service']}: {best.get('value', '').lower()}", t.GOLD_400
    return f"{best['service']} {best.get('value') or ''}".strip(), t.color_for(best)


# ---------- panel ----------

class Panel:
    def __init__(self, root: tk.Tk, app: "App"):
        self.root = root
        self.app = app
        self.win: tk.Toplevel | None = None
        self.closed_at = 0.0

    def toggle(self) -> None:
        if self.win and self.win.winfo_exists():
            self.close()
        elif time.time() - self.closed_at > 0.4:  # a click on the chip just closed it by focus loss
            self.open()

    def close(self) -> None:
        if self.win and self.win.winfo_exists():
            self.win.destroy()
            self.closed_at = time.time()
        self.win = None

    def open(self) -> None:
        self.close()
        rows = self.app.rows
        w = tk.Toplevel(self.root)
        self.win = w
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=t.GOLD_500)  # 1px gold hairline frame
        body = tk.Frame(w, bg=t.NAVY_900)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(body, bg=t.NAVY_900)
        head.pack(fill="x", padx=20, pady=(16, 12))
        left = tk.Frame(head, bg=t.NAVY_900)
        left.pack(side="left")
        tk.Label(left, text="C R E D I T S", bg=t.NAVY_900, fg=t.IVORY, font=(t.FONT, 10, "bold")).pack(anchor="w")
        when = datetime.fromtimestamp(self.app.updated / 1000).strftime("%H:%M") if self.app.updated else "not yet"
        tk.Label(left, text=f"Paid services · updated {when}", bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9)).pack(anchor="w")
        btn = tk.Label(head, text="REFRESH", bg=t.NAVY_900, fg=t.GOLD_400, font=(t.FONT, 9, "bold"), padx=12, pady=5,
                       highlightthickness=1, highlightbackground=t.HAIRLINE, cursor="hand2")
        btn.pack(side="right")
        btn.bind("<Button-1>", lambda e: self.app.refresh(force=True, reopen=True))
        tk.Frame(body, bg=t.HAIRLINE, height=1).pack(fill="x")

        lst = tk.Frame(body, bg=t.NAVY_900)
        lst.pack(fill="x", padx=20, pady=(4, 4))
        if not rows:
            tk.Label(lst, text="No tools yet. Click \"Add tools\" below and type the services you pay for.",
                     bg=t.NAVY_900, fg=t.MIST, font=(t.FONT, 10), wraplength=PANEL_W - 40, justify="left").pack(anchor="w", pady=12)
        for i, r in enumerate(rows):
            self._row(lst, r, last=i == len(rows) - 1)

        tk.Frame(body, bg=t.HAIRLINE, height=1).pack(fill="x")
        foot = tk.Frame(body, bg=t.NAVY_900)
        foot.pack(fill="x", padx=20, pady=10)
        low = sum(1 for r in rows if t.color_for(r) in (t.DANGER, t.WARNING) or r.get("tone") in ("missing", "error"))
        tk.Label(foot, text=(f"{low} need{'s' if low == 1 else ''} attention" if low else "All balances fine"),
                 bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9)).pack(side="left")
        quit_ = tk.Label(foot, text="Quit", bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9), cursor="hand2")
        quit_.pack(side="right")
        quit_.bind("<Button-1>", lambda e: self.app.quit())
        add = tk.Label(foot, text="Add tools", bg=t.NAVY_900, fg=t.GOLD_400, font=(t.FONT, 9, "bold"), cursor="hand2")
        add.pack(side="right", padx=(0, 16))
        add.bind("<Button-1>", lambda e: (self.close(), self.app.open_setup()))

        w.update_idletasks()
        wa = wintypes.RECT()
        user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(wa), 0)  # SPI_GETWORKAREA
        scale = self.root.winfo_fpixels("1i") / 96
        width = int(PANEL_W * scale)
        height = min(w.winfo_reqheight(), wa.bottom - wa.top - int(24 * scale))
        w.geometry(f"{width}x{height}+{wa.right - width - int(12 * scale)}+{wa.bottom - height - int(12 * scale)}")
        w.bind("<Escape>", lambda e: self.close())
        w.bind("<FocusOut>", lambda e: self.root.after(150, self._maybe_close))
        w.focus_force()

    def _maybe_close(self) -> None:
        if self.win and self.win.winfo_exists() and self.win.focus_displayof() is None:
            self.close()

    def _row(self, parent: tk.Frame, r: dict, last: bool) -> None:
        f = tk.Frame(parent, bg=t.NAVY_900)
        f.pack(fill="x", pady=(10, 10))
        c = t.color_for(r)
        top = tk.Frame(f, bg=t.NAVY_900)
        top.pack(fill="x")
        tk.Label(top, text=(r.get("service") or "").upper(), bg=t.NAVY_900, fg=t.IVORY, font=(t.FONT, 10, "bold")).pack(side="left")
        value = tk.Label(top, text=f"{r.get('value') or ''} {r.get('unit') or ''}".strip(), bg=t.NAVY_900,
                         fg=t.IVORY if c == t.GOLD_500 else (t.GOLD_400 if r.get("tone") in ("link", "missing") else c),
                         font=(t.FONT, 11, "bold"))
        value.pack(side="right")
        if r.get("link") and r.get("tone") in ("link", "missing", "error"):
            value.configure(cursor="hand2")
            value.bind("<Button-1>", lambda e, url=r["link"]: (self.close(), os.startfile(url)))

        if r.get("tone") != "link":
            bar = tk.Canvas(f, height=6, bg=t.NAVY_700, highlightthickness=0, bd=0)
            bar.pack(fill="x", pady=(6, 6))
            ratio = r.get("ratio")

            def paint(_e=None, bar=bar, ratio=ratio, c=c):
                bar.delete("all")
                if ratio is not None:
                    bar.create_rectangle(0, 0, int(bar.winfo_width() * max(0.0, min(1.0, ratio))), 6, fill=c, width=0)
            bar.bind("<Configure>", paint)

        bot = tk.Frame(f, bg=t.NAVY_900)
        bot.pack(fill="x", pady=(4, 0) if r.get("tone") == "link" else 0)
        sub, right = r.get("sub") or "", r.get("right") or ""
        if len(sub) + len(right) > 56:  # too long for one line: stack them
            for text in (sub, right):
                if text:
                    tk.Label(bot, text=text, bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9), anchor="w", justify="left",
                             wraplength=PANEL_W - 40).pack(side="top", anchor="w")
        else:
            tk.Label(bot, text=sub, bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9), anchor="w").pack(side="left")
            tk.Label(bot, text=right, bg=t.NAVY_900, fg=t.SLATE, font=(t.FONT, 9), anchor="e").pack(side="right")
        if not last:
            tk.Frame(parent, bg=t.BORDER_SUBTLE, height=1).pack(fill="x")


# ---------- taskbar chip ----------

def taskbar_rects() -> tuple[wintypes.RECT, wintypes.RECT | None]:
    bar = wintypes.RECT()
    tray = user32.FindWindowW("Shell_TrayWnd", None)
    user32.GetWindowRect(tray, ctypes.byref(bar))
    note = user32.FindWindowExW(tray, 0, "TrayNotifyWnd", None)
    if note:
        r = wintypes.RECT()
        user32.GetWindowRect(note, ctypes.byref(r))
        if r.right > r.left:
            return bar, r
    return bar, None


class Chip:
    """Always-visible readout on the taskbar, left of the clock. Click opens the panel; drag moves it."""

    hwnd = 0

    def __init__(self, root: tk.Tk, app: "App"):
        self.app = app
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        s = self.scale
        w = tk.Toplevel(root)
        self.win = w
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=t.HAIRLINE, cursor="hand2")
        inner = tk.Frame(w, bg=t.NAVY_900)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        self.bars = tk.Canvas(inner, width=int(41 * s), height=int(22 * s), bg=t.NAVY_900, highlightthickness=0, bd=0)
        self.bars.pack(side="left", padx=(int(8 * s), int(8 * s)))
        text = tk.Frame(inner, bg=t.NAVY_900)
        text.pack(side="left", padx=(0, int(10 * s)))
        self.line1 = tk.Label(text, bg=t.NAVY_900, fg=t.IVORY, font=(t.FONT, 9, "bold"), anchor="w")
        self.line1.pack(anchor="w")
        self.line2 = tk.Label(text, bg=t.NAVY_900, fg=t.DANGER, font=(t.FONT, 8), anchor="w")
        self.line2.pack(anchor="w")
        # Bound on the toplevel only: its bindings already fire for every widget inside it (bindtags). Binding the
        # children too ran the toggle twice per click, so the panel opened and closed at once.
        w.bind("<ButtonPress-1>", self._press)
        w.bind("<B1-Motion>", self._drag)
        w.bind("<ButtonRelease-1>", self._release)
        w.bind("<Button-3>", lambda e: self.app.menu_at(e.x_root, e.y_root))
        self._press_x = None
        self._moved = False
        self.x = self.y = self.w = self.h = 0
        self.update(app.rows)
        root.after(300, self.place)
        root.after(1500, self._keep_on_top)

    def update(self, rows: list[dict]) -> None:
        s = self.scale
        c = self.bars
        c.delete("all")
        shown = [r for r in rows if r.get("tone") != "link"][:6]
        bw, gap, hgt = int(4 * s), int(3 * s), int(22 * s)
        for i, r in enumerate(shown):
            x0 = i * (bw + gap)
            c.create_rectangle(x0, 0, x0 + bw, hgt, fill=t.NAVY_700, width=0)
            h = t.health(r)
            frac = 1.0 if h is None and r.get("tone") == "ok" else (h if h is not None else 0.1)
            frac = max(0.1, min(1.0, frac))
            c.create_rectangle(x0, hgt - int(hgt * frac), x0 + bw, hgt, fill=t.color_for(r), width=0)
        pick = config.load_settings().get("chipService")
        main = next((r for r in rows if r.get("id") == pick), None) or next(
            (r for r in rows if r.get("amount") is not None), None)
        self.line1.configure(text=f"{short_name(main, self.app.spec(main['id']))} {main['value']}" if main else "Credits")
        text, color = urgent(rows)
        self.line2.configure(text=text, fg=color)

    def place(self) -> None:
        w = self.win
        w.update_idletasks()
        bar, note = taskbar_rects()
        s = self.scale
        width, tb_h = w.winfo_reqwidth(), bar.bottom - bar.top
        height = max(int(32 * s), min(tb_h - int(8 * s), int(40 * s)))
        saved = config.load_settings().get("chipRight")
        if saved is not None:
            x = bar.right - int(saved) - width
        elif note:
            x = note.left - width - int(8 * s)
        else:
            x = bar.right - width - int(260 * s)
        y = bar.top + (tb_h - height) // 2 if tb_h < int(120 * s) else bar.bottom - height - int(4 * s)
        self.x, self.y, self.w, self.h = x, y, width, height
        self._attach()
        self._move()

    # The Windows 11 taskbar lifts itself over plain always-on-top windows and does not draw child windows.
    # What works: the chip is owned by the taskbar (an owned window stays above its owner) and re-raised
    # every second.
    def _attach(self) -> None:
        if not self.hwnd:
            self.win.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
            self.win.update_idletasks()
            self.hwnd = int(self.win.wm_frame(), 16)
        tray = user32.FindWindowW("Shell_TrayWnd", None)
        if tray and user32.GetWindow(self.hwnd, 4) != tray:  # GW_OWNER; Explorer may have restarted
            user32.SetWindowLongPtrW(self.hwnd, -8, tray)  # GWLP_HWNDPARENT sets the owner of a popup

    def _move(self) -> None:
        if self.hwnd:
            self.win.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
            self._raise()

    def _raise(self) -> None:
        flags = 0x0001 | 0x0002 | 0x0010 | 0x0040  # no size, no move, no activate, show
        user32.SetWindowPos(self.hwnd, -2, 0, 0, 0, 0, flags)  # HWND_NOTOPMOST
        user32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, flags)  # HWND_TOPMOST
        user32.BringWindowToTop(self.hwnd)

    def _keep_on_top(self) -> None:
        try:
            if self.hwnd:
                self._attach()
                if user32.GetForegroundWindow() != self.hwnd:
                    self._raise()
        except Exception as e:
            config.log(f"chip: {e!r}")
        self.root.after(1000, self._keep_on_top)

    def _press(self, e) -> None:
        self._press_x = e.x_root
        self._start_x = self.x
        self._moved = False

    def _drag(self, e) -> None:
        if self._press_x is None:
            return
        dx = e.x_root - self._press_x
        if abs(dx) > 4:
            self._moved = True
        if self._moved:
            self.x = self._start_x + dx
            self._move()

    def _release(self, e) -> None:
        if self._moved:
            bar, _ = taskbar_rects()
            config.save_settings({**config.load_settings(), "chipRight": bar.right - self.x - self.w})
        else:
            self.app.panel.toggle()
        self._press_x = None
