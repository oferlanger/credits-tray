"""Double-click (or the Startup shortcut) starts Credits Tray without a console window."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from credits_tray.__main__ import main  # noqa: E402

main(sys.argv[1:])
