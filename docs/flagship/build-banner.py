"""Render the flagship Web card from two verified public-view capture files.

Usage: python build-banner.py --fonts /path/to/fonts
Requires Pillow; font files Georgia, Georgia italic, Arial and Consolas.
The screen JPEGs are unaltered except for resizing and lossy encoding.
"""

from argparse import ArgumentParser
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
parser = ArgumentParser(description=__doc__)
parser.add_argument("--fonts", type=Path, required=True)
args = parser.parse_args()

INK, PAPER, LAVENDER, MUTE = "#100d18", "#f6f1ff", "#cab7ff", "#b5abc6"
canvas = Image.new("RGB", (1280, 640), INK)
draw = ImageDraw.Draw(canvas)


def font(name, size):
    return ImageFont.truetype(str(args.fonts / name), size)


def write(x, y, value, name, size, color=PAPER):
    draw.text((x, y), value, font=font(name, size), fill=color)


# The triangular aperture opens toward the movie screen.
draw.polygon([(0, 180), (1280, 80), (1280, 640), (0, 430)], fill="#1c152a")
draw.line((42, 100, 1238, 100), fill="#504664", width=1)
draw.polygon([(44, 40), (86, 40), (78, 63), (36, 63)], outline=LAVENDER, width=2)
draw.line((70, 45, 66, 58), fill=LAVENDER, width=2)
write(102, 29, "CineVault", "georgiai.ttf", 35)
write(1000, 43, "RT0705 / WEB", "consola.ttf", 19, LAVENDER)

write(50, 139, "Auteur", "georgiai.ttf", 88)
write(52, 231, "Edition", "georgia.ttf", 62)
draw.line((53, 324, 331, 324), fill=LAVENDER, width=2)
write(53, 347, "Explorer, emprunter,", "arialbd.ttf", 28)
write(53, 389, "gérer les films.", "arialbd.ttf", 28)
write(54, 465, "Flask / Jinja", "consola.ttf", 23, LAVENDER)
write(54, 498, "Interface responsive", "consola.ttf", 19, MUTE)
write(54, 550, "Capture de démonstration", "arial.ttf", 19, MUTE)


# Preserve the aspect ratio and full contents of each capture.
def mount(name, width, origin):
    screenshot = Image.open(HERE / name).convert("RGB")
    height = round(width * screenshot.height / screenshot.width)
    screenshot = screenshot.resize((width, height), Image.Resampling.LANCZOS)
    x, y = origin
    draw.rectangle(
        (x - 8, y - 8, x + width + 8, y + height + 8), fill="#302744", outline="#807098", width=1
    )
    canvas.paste(screenshot, origin)


mount("accueil.jpg", 614, (407, 159))
mount("accueil-mobile.jpg", 181, (1045, 147))
draw.line((407, 583, 1230, 583), fill="#675578", width=1)
write(407, 592, "ORDINATEUR 1440 PX", "consola.ttf", 18, MUTE)
write(1042, 592, "MOBILE 390 PX", "consola.ttf", 18, MUTE)
canvas.save(HERE / "banner.png", optimize=True)
