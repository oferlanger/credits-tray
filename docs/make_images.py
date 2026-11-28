"""Builds docs/images/hero.png from the screenshots taken in demo mode (`python -m credits_tray demo`):
docs/images/panel.png and docs/images/chip.png. Sample numbers only."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent / "images"
FONT = str(Path(__file__).resolve().parent.parent / "fonts" / "Assistant.ttf")


def font(size, weight=b"Regular"):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_name(weight)
    return f


def hero():
    W, H, tb = 1280, 760, 48
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 14 * k), int(30 + 18 * k), int(48 + 24 * k)))
    d.rectangle([0, H - tb, W, H], fill=(238, 240, 244))
    d.line([0, H - tb, W, H - tb], fill=(210, 214, 220))
    small = font(14)
    d.text((W - 80, H - 41), "10:42 AM", font=small, fill=(30, 30, 30))
    d.text((W - 82, H - 23), "12/3/2026", font=small, fill=(30, 30, 30))
    for cx in (W - 130, W - 158, W - 186):
        d.ellipse([cx - 7, H - 31, cx + 7, H - 17], outline=(90, 90, 90), width=2)
    for i in range(5):
        x = W // 2 - 110 + i * 48
        d.rounded_rectangle([x, H - 38, x + 28, H - 10], radius=6, fill=(200, 206, 214))
    chip = Image.open(HERE / "chip.png")
    bg.paste(chip, (W - 210 - chip.width, H - tb + (tb - chip.height) // 2))
    panel = Image.open(HERE / "panel.png")
    px, py = W - panel.width - 14, H - tb - panel.height - 12
    sh = Image.new("RGBA", (panel.width + 40, panel.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([20, 20, panel.width + 20, panel.height + 20], fill=(0, 0, 0, 140))
    sh = sh.filter(ImageFilter.GaussianBlur(12))
    bg.paste(sh, (px - 20, py - 12), sh)
    bg.paste(panel, (px, py))
    d = ImageDraw.Draw(bg)
    d.text((70, 140), "Every balance,", font=font(50, b"SemiBold"), fill=(244, 241, 233))
    d.text((70, 200), "one glance away.", font=font(50, b"SemiBold"), fill=(212, 182, 114))
    d.line([70, 282, 150, 282], fill=(198, 161, 91), width=2)
    for i, line in enumerate(["Credits, characters, dollars and words left", "on every paid AI and API service you use,",
                              "right on the Windows taskbar."]):
        d.text((70, 300 + i * 34), line, font=font(23), fill=(195, 205, 214))
    d.text((70, 440), "Type the names of your tools.", font=font(20, b"SemiBold"), fill=(244, 241, 233))
    d.text((70, 470), "It finds how to read each one.", font=font(20, b"SemiBold"), fill=(212, 182, 114))
    d.text((70, H - tb - 40), "Bottom right: the readout on your taskbar. Click it to open the panel.",
           font=font(17), fill=(138, 153, 168))
    bg.save(HERE / "hero.png")
    chip.resize((chip.width * 2, chip.height * 2), Image.LANCZOS).save(HERE / "chip-2x.png")


if __name__ == "__main__":
    hero()
