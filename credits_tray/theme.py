"""Colors and type. Dark navy with gold accents; one font (Assistant, SIL Open Font License, bundled)."""
from __future__ import annotations

import ctypes
from pathlib import Path

NAVY_950 = "#040C14"
NAVY_900 = "#081826"
NAVY_800 = "#0D2236"
NAVY_700 = "#12314C"
GOLD_400 = "#D4B672"
GOLD_500 = "#C6A15B"
IVORY = "#F4F1E9"
MIST = "#C3CDD6"
SLATE = "#8A99A8"
WARNING = "#D4A054"
DANGER = "#C25E5E"
SUCCESS = "#7FA88A"
HAIRLINE = "#4A4430"  # gold at 30% over navy-900
BORDER_SUBTLE = "#26323D"  # mist at 14% over navy-900

FONT = "Assistant"
FONT_FILE = Path(__file__).resolve().parent.parent / "fonts" / "Assistant.ttf"


def load_font() -> str:
    """Load the bundled font for this process only (no system install). Falls back to Segoe UI."""
    global FONT
    if FONT_FILE.exists() and ctypes.windll.gdi32.AddFontResourceExW(str(FONT_FILE), 0x10, 0):  # FR_PRIVATE
        return FONT
    FONT = "Segoe UI"
    return FONT


def health(row: dict) -> float | None:
    """0..1, how much is left."""
    return row.get("ratio")


def color_for(row: dict) -> str:
    if row.get("tone") in ("error", "missing", "link"):
        return SLATE
    h = health(row)
    if h is None:
        return WARNING if row.get("tone") == "warn" else GOLD_500
    return DANGER if h < 0.15 else WARNING if h < 0.4 else GOLD_500
