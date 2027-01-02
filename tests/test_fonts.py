import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

from kosh.books import BOOKS
from kosh.entries import entries
from kosh.latin import exact, spelled

FONTS = Path(__file__).resolve().parent.parent / "fonts"
SERIF = "Rasa.ttf"
SANS = "NotoSans.ttf"
# The Gujarati abbreviation sign, in one definition of Ranchhodji's; the reader's own Gujarati face draws it.
GAPS = {"૰"}


def drawn(name):
    return {chr(code) for code in TTFont(FONTS / name).getBestCmap()}


def absent(face, texts):
    return {char for text in texts for char in text if not char.isspace()} - face


class FontsTest(unittest.TestCase):
    def test_the_serif_draws_the_books_words_in_script_and_in_plain_spelling(self):
        face = drawn(SERIF)
        for book in BOOKS:
            with self.subTest(book=book.key):
                words = [field for entry in entries(book) for field in (entry.headword, entry.pos, entry.gloss)]
                self.assertEqual(absent(face, words + [spelled(field) for field in words]) - GAPS, set())

    def test_the_sans_draws_every_headwords_exact_spelling(self):
        face = drawn(SANS)
        for book in BOOKS:
            with self.subTest(book=book.key):
                self.assertEqual(absent(face, [exact(entry.headword) for entry in entries(book)]), set())

    def test_the_sans_draws_the_line_that_stands_for_an_under_dot(self):
        self.assertEqual(absent(drawn(SANS), [exact("\u0aa1\u0abc\u0acb\u0ab2\u0ac0")]), set())


if __name__ == "__main__":
    unittest.main()
