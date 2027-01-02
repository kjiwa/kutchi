"""The faces the pages ask for, each cut to the characters the built pages hold, as WOFF2 under fonts/.

uv run python site/fonts.py site/_site
"""

import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FONTS = Path(__file__).resolve().parent.parent / "fonts"
# The file tokens.css names, with the face it is cut from and the axes it keeps: weights 400 to 600, one width.
FACES = {
    "rasa.woff2": ("Rasa.ttf", {"wght": (400, 600)}),
    "noto-sans.woff2": ("NotoSans.ttf", {"wght": (400, 600), "wdth": 100}),
}


def characters(out):
    return {ord(char) for path in out.rglob("*.html") for char in path.read_text(encoding="utf-8")}


def cut(source, axes, wanted, target):
    font = TTFont(source)
    options = subset.Options(flavor="woff2")
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=wanted)
    cutter.subset(font)
    subset.save_font(instancer.instantiateVariableFont(font, axes), target, options)


def main():
    out = Path(sys.argv[1])
    wanted = characters(out)
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for name, (source, axes) in FACES.items():
        target = out / "fonts" / name
        cut(FONTS / source, axes, wanted, target)
        print(f"{target.relative_to(out)}: {target.stat().st_size / 1000:.0f} KB")


if __name__ == "__main__":
    main()
