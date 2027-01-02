import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
COLOUR = re.compile(r"--color-([a-z-]+):\s*(#[0-9a-f]{6});")
DARK = "@media (prefers-color-scheme: dark)"
GROUNDS = ("canvas", "wash")
# WCAG 2 minimums: text, then a line or a border a person must be able to see.
MINIMUMS = {"ink": 4.5, "ink-muted": 4.5, "rule": 3, "line": 3}
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
# Safari drops a text-decoration that sets a thickness, so the shorthand only ever takes the line away.
UNDERLINE = re.compile(r"text-decoration:(?!\s*none;)")
LITERAL = re.compile(r"#[0-9a-f]{3,8}\b|\b\d*\.?\d+(?:px|rem|em|vw|vh|ch)\b|\b(?:rgb|hsl)a?\(", re.IGNORECASE)


def luminance(colour):
    channels = [int(colour[place : place + 2], 16) / 255 for place in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one, other):
    lighter, darker = sorted((luminance(one), luminance(other)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def themes():
    light, _, dark = (SITE / "tokens.css").read_text(encoding="utf-8").partition(DARK)
    colours = dict(COLOUR.findall(light))
    return {"light": colours, "dark": colours | dict(COLOUR.findall(dark))}


class TokensTest(unittest.TestCase):
    def test_every_ink_and_line_can_be_seen_on_every_ground_in_both_themes(self):
        for theme, colours in themes().items():
            for role, minimum in MINIMUMS.items():
                for ground in GROUNDS:
                    with self.subTest(theme=theme, role=role, ground=ground):
                        self.assertGreaterEqual(contrast(colours[role], colours[ground]), minimum)

    def test_the_dark_theme_sets_every_colour(self):
        light, _, dark = (SITE / "tokens.css").read_text(encoding="utf-8").partition(DARK)
        self.assertEqual(dict(COLOUR.findall(light)).keys(), dict(COLOUR.findall(dark)).keys())

    def test_component_styles_take_colours_and_lengths_from_tokens(self):
        for name in ("site.css", "fixture.css"):
            sheet = COMMENT.sub("", (SITE / name).read_text(encoding="utf-8"))
            found = [
                line.strip() for line in sheet.splitlines() if LITERAL.search(line) and not line.lstrip().startswith("@media")
            ]
            with self.subTest(sheet=name):
                self.assertEqual(found, [])

    def test_an_underline_is_set_by_its_own_properties(self):
        for name in ("site.css", "fixture.css"):
            sheet = COMMENT.sub("", (SITE / name).read_text(encoding="utf-8"))
            with self.subTest(sheet=name):
                self.assertEqual([line.strip() for line in sheet.splitlines() if UNDERLINE.search(line)], [])


if __name__ == "__main__":
    unittest.main()
