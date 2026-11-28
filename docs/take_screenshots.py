"""Takes docs/images/chip.png, panel.png and setup.png from the app in demo mode (sample numbers only).
Run it with nothing else covering the bottom of the screen, then run make_images.py."""
import ctypes, sys, time
from ctypes import wintypes
ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab
from credits_tray import demo, theme, app as appmod
demo.prepare()
appmod.DEMO = True
theme.load_font()
OUT = str(ROOT / "docs" / "images")
u = ctypes.windll.user32
A = appmod.App()

def rect(win):
    win.update_idletasks()
    h = int(win.wm_frame(), 16)
    r = wintypes.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 9, ctypes.byref(r), ctypes.sizeof(r))
    return (r.left, r.top, r.right, r.bottom)

def grab(win, name, pad=0):
    l, t, r, b = rect(win)
    ImageGrab.grab(bbox=(l - pad, t - pad, r + pad, b + pad), all_screens=True).save(f"{OUT}\{name}.png")
    print(name, (l, t, r, b))

steps = []
def s1():
    A.read_due(force=True)
def s2():
    A.refresh(); grab(A.chip.win, "chip")
def s3():
    A.panel.open()
    A.panel.win.geometry("+700+60")
def s4():
    grab(A.panel.win, "panel")
    A.panel.close()
    import json
    from credits_tray import config
    from credits_tray.spec import load_catalog
    cat = load_catalog()
    config.save_services([cat[k] for k in ("elevenlabs", "openrouter", "heygen", "twilio", "wispr-flow", "midjourney")])
    A.open_setup()
    w = A.setup_win
    w.names.insert("1.0", "OpenRouter\nRunPod")
    w.find()
def s5():
    w = A.setup_win.win
    w.geometry("+200+40")
def s6():
    grab(A.setup_win.win, "setup")
    A.quit()
seq = [(1500, s1), (4000, s2), (5000, s3), (6500, s4), (8000, s5), (9500, s6)]
for ms, fn in seq:
    A.root.after(ms, fn)
A.icon.run_detached()
A.root.after(200, A._pump)
A.root.mainloop()
