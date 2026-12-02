"""Source pixel art for the TodoCheck pet and icons.

Each sprite is a grid of single-character pixels drawn at its native size
(24x24) and exported scaled up with nearest-neighbour sampling, so every
source pixel becomes a crisp square. Edit the grids here and run

    python tools/sprites.py [output-dir]

to write preview PNGs to the current directory, or

    python tools/sprites.py --export

to regenerate the pet frames and tray icons under app/resources/
(requires Pillow, listed in requirements-dev.txt, for the .ico file).
"""

from __future__ import annotations

import sys
from pathlib import Path

PALETTE = {
    ".": None,
    "O": "#5A3A1E",  # outline
    "Y": "#FFD84A",  # body
    "y": "#EBA92C",  # body shade / wing
    "H": "#FFF4B0",  # highlight
    "B": "#F08A24",  # beak
    "F": "#E0761C",  # feet
    "E": "#2B1A10",  # eye
    "C": "#FF9C8C",  # cheek
    "W": "#FFFFFF",  # eye shine
    "R": "#E2483A",  # comb / exclamation
    "w": "#FBF3E4",  # hen body
    "g": "#E3D3B8",  # hen shade
    "S": "#FFC93C",  # sparkle
    "P": "#F0928A",  # pencil eraser
    "T": "#F7DFB0",  # bare wood (pencil tip)
    "X": "#C2463C",  # delete cross
    "o": "#6B4A2B",  # UI outline (matches styles.OUTLINE)
}

CHICK_IDLE = """
........................
........................
...........O.O..........
..........OYOYO.........
.........OOYYYOO........
.......OOYYYYYYYOO......
......OYYHHYYYYYYYO.....
.....OYHHYYYYYYYEYYO....
.....OYHYYYYYYYYEYYOO...
....OYYYYYYYYYYYYYYBBO..
....OYYYYYYYYYYYYCYBBBO.
....OYYYYYYYYYYYYYYOOO..
...OYYYYYYYYYYYYYYYYO...
...OYYYYYyyyyYYYYYYYO...
...OYYYYyyYYyyYYYYYYO...
...OYYYyyYYYYyYYYYYYO...
...OYYYYyyyyyYYYYYyyO...
....OYYYYYYYYYYYYYyO....
....OyyYYYYYYYYYyyyO....
.....OOyyyyyyyyyyOO.....
.......OOOOOOOOOO.......
.........F....F.........
........FFF..FFF........
........................
"""

HEN_IDLE = """
........................
..............RR........
.............RRRR.......
............ORRRO.......
...........OwwwwwO......
..........OwwwwwwwO.....
..........OwwwwwEwwO....
..........OwwwwwEwwBBO..
...OO.....OwwwwwwwwBBBO.
..OwwO....OwwwwwwwRROO..
..OwwwO..OwwwwwwwwRO....
..OwwwwOOwwwwwwwwwwO....
..OwwwwwwwwwwwwwwwwO....
...OwwwwwwgggggwwwwO....
...OwwwwwggwwwggwwwO....
...OwwwwgwwwwwwgwwwO....
....OwwwwgggggggwwO.....
....OgwwwwwwwwwwwgO.....
.....OggwwwwwwwggO......
......OOgggggggOO.......
........OOOOOOO.........
.........F...F..........
........FFF.FFF.........
........................
"""



def parse(art: str) -> list[str]:
    rows = [row for row in art.strip("\n").split("\n")]
    width = max(len(row) for row in rows)
    for index, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"row {index} has {len(row)} pixels, expected {width}")
        unknown = set(row) - PALETTE.keys()
        if unknown:
            raise ValueError(f"row {index} uses unknown pixels {sorted(unknown)}")
    return rows


def stamp(art: str, patch: str, left: int, top: int) -> str:
    """Overlay ``patch`` onto ``art``; '.' in the patch keeps the pixel below."""
    rows = [list(row) for row in parse(art)]
    for dy, line in enumerate(patch.strip("\n").split("\n")):
        for dx, pixel in enumerate(line):
            if pixel != ".":
                rows[top + dy][left + dx] = pixel
    return "\n".join("".join(row) for row in rows)


def shift_up(art: str, amount: int) -> str:
    rows = parse(art)
    blank = "." * len(rows[0])
    return "\n".join(rows[amount:] + [blank] * amount)


EXCLAMATION = """
OOOO
ORRO
ORRO
ORRO
OOOO
ORRO
OOOO
"""

HAPPY_EYE = """
.E.
E.E
"""

OPEN_EYE_ROWS = """
www
www
"""

STAR = """
.S.
SSS
.S.
"""

HEN_ATTENTION = stamp(HEN_IDLE, EXCLAMATION, 4, 0)

_HEN_HAPPY = stamp(stamp(HEN_IDLE, OPEN_EYE_ROWS, 15, 6), HAPPY_EYE, 15, 5)
HEN_CELEBRATE_1 = stamp(stamp(_HEN_HAPPY, STAR, 1, 2), STAR, 20, 12)
# Hop: lift the whole bird one pixel and let the legs dangle.
_HEN_HOP = stamp(
    shift_up(_HEN_HAPPY, 1),
    """
.F...F.
F.....F
""",
    8,
    20,
)
HEN_CELEBRATE_2 = stamp(stamp(_HEN_HOP, STAR, 3, 0), STAR, 21, 10)

# 8x8 UI icons, exported at 2x (16 px) and 4x (32 px, @2x).
ICON_PENCIL = """
.....oo.
....oPPo
...oYoPo
..oYYYo.
.oYYYo..
oTYYo...
oTTo....
ooo.....
"""

ICON_CROSS = """
XX....XX
XXX..XXX
.XXXXXX.
..XXXX..
..XXXX..
.XXXXXX.
XXX..XXX
XX....XX
"""

ICON_CALENDAR = """
.o....o.
oooooooo
oRRRRRRo
oooooooo
oWWWWWWo
oWoWoWWo
oWWWWWWo
oooooooo
"""

UI_ICONS = {"pencil": ICON_PENCIL, "cross": ICON_CROSS, "calendar": ICON_CALENDAR}

SPRITES = {
    "icon_pencil": ICON_PENCIL,
    "icon_cross": ICON_CROSS,
    "icon_calendar": ICON_CALENDAR,
    "chick_idle": CHICK_IDLE,
    "hen_idle": HEN_IDLE,
    "hen_attention": HEN_ATTENTION,
    "hen_celebrate_1": HEN_CELEBRATE_1,
    "hen_celebrate_2": HEN_CELEBRATE_2,
}


def render(art: str, scale: int):
    from PySide6.QtGui import QColor, QImage

    rows = parse(art)
    image = QImage(len(rows[0]) * scale, len(rows) * scale, QImage.Format.Format_ARGB32)
    image.fill(0)
    for y, row in enumerate(rows):
        for x, pixel in enumerate(row):
            colour = PALETTE[pixel]
            if colour is None:
                continue
            for dy in range(scale):
                for dx in range(scale):
                    image.setPixelColor(x * scale + dx, y * scale + dy, QColor(colour))
    return image


ROOT = Path(__file__).resolve().parents[1]
PET_DIR = ROOT / "app" / "resources" / "pets" / "chicken_default"
RESOURCE_DIR = ROOT / "app" / "resources"
ICON_DIR = RESOURCE_DIR / "icons"

# Exported pet frames (24 px art x4 = the manifest's 96 px canvas).
PET_FRAMES = {
    "idle.png": "hen_idle",
    "attention.png": "hen_attention",
    "celebrate_1.png": "hen_celebrate_1",
    "celebrate_2.png": "hen_celebrate_2",
}
ICON_SPRITE = "hen_idle"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def icon_image(art: str, size: int):
    """Largest whole-number upscale that fits ``size``, centred and padded."""
    from PySide6.QtGui import QImage, QPainter

    rows = parse(art)
    scale = max(1, size // max(len(rows), len(rows[0])))
    sprite = render(art, scale)
    canvas = QImage(size, size, QImage.Format.Format_ARGB32)
    canvas.fill(0)
    painter = QPainter(canvas)
    if sprite.width() > size:
        from PySide6.QtCore import Qt

        sprite = sprite.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    painter.drawImage((size - sprite.width()) // 2, (size - sprite.height()) // 2, sprite)
    painter.end()
    return canvas


def export_resources() -> None:
    """Write the pet frames, the tray PNG and the multi-size Windows .ico."""
    import io

    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice

    ICON_DIR.mkdir(exist_ok=True)
    for name, art in UI_ICONS.items():
        render(art, 2).save(str(ICON_DIR / f"{name}.png"))
        render(art, 4).save(str(ICON_DIR / f"{name}@2x.png"))
        print("wrote", ICON_DIR / f"{name}.png", "(+@2x)")

    for filename, name in PET_FRAMES.items():
        render(SPRITES[name], 4).save(str(PET_DIR / filename))
        print("wrote", PET_DIR / filename)

    icon_image(SPRITES[ICON_SPRITE], 256).save(str(RESOURCE_DIR / "chick.png"))
    print("wrote", RESOURCE_DIR / "chick.png")

    frames = []
    for size in ICO_SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        icon_image(SPRITES[ICON_SPRITE], size).save(buffer, "PNG")
        frames.append(Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA"))
    largest = frames[-1]
    largest.save(
        RESOURCE_DIR / "chick.ico",
        format="ICO",
        sizes=[(size, size) for size in ICO_SIZES],
        append_images=frames[:-1],
    )
    print("wrote", RESOURCE_DIR / "chick.ico")


if __name__ == "__main__":
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication(sys.argv[:1])
    if len(sys.argv) > 1 and sys.argv[1] == "--export":
        export_resources()
        raise SystemExit(0)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    for name, art in SPRITES.items():
        render(art, 4).save(str(out / f"{name}.png"))
        print("wrote", out / f"{name}.png")
