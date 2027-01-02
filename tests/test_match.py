import json
import tempfile
import unittest
from pathlib import Path

from kosh import books
from kosh.entries import Entry
from kosh.match import Cell, Held, apart, by_key, column, distance, key, keys, kutchi, meaning_words, numbered, side_of


def entry(headword, others=()):
    return Entry("b", 1, 1, 1, "1", "agreed", headword, "", "", tuple((other, "", "") for other in others), 3, 3)


def row(headword, gloss):
    return {"status": "agreed", "headword": headword, "gloss": gloss, "variants": {"a": {"headword": headword, "gloss": gloss}}}


class KeyTest(unittest.TestCase):
    def test_script_and_phonemic_spellings_meet(self):
        for latin, script in (("aḍ̄o", "અડો"), ("ag-gaṛi", "અગગાડી"), ("akhaṇi", "અખાણી"), ("ama", "અમા"), ("cɔk", "ચૉક")):
            with self.subTest(latin):
                self.assertEqual(key(latin), key(script))

    def test_ch_is_read_as_its_source_writes_it(self):
        self.assertEqual(key("Chhōkrō", phonemic=False), key("છોકરો"))
        self.assertEqual(key("Chār", phonemic=False), key("ચાર"))
        self.assertEqual(key("cɔk"), key("ચૉક"))

    def test_a_raised_vowel_is_not_compared(self):
        self.assertEqual(key("Gharᵘ", phonemic=False), key("Ghar", phonemic=False))

    def test_remarks_are_not_part_of_the_word(self):
        self.assertEqual(key("Uja (-y)"), key("uja"))

    def test_a_headword_of_two_forms_has_two_keys(self):
        self.assertEqual(keys("અમા : ચૉક"), {key("અમા"), key("ચૉક")})

    def test_remarks_are_not_meaning(self):
        self.assertEqual(meaning_words("they came (f)"), {"came"})

    def test_a_meaning_of_common_words_alone_keeps_them(self):
        self.assertEqual(meaning_words("One"), {"one"})
        self.assertEqual(meaning_words("not as"), {"not", "as"})
        self.assertEqual(meaning_words("not good"), {"good"})

    def test_punctuation_is_not_part_of_a_spelling(self):
        self.assertEqual(key("હલાં ?"), key("હલાં"))

    def test_every_reading_finds_the_entry(self):
        held = Held("b", entry("અમા", ["ચૉક"]), "")
        self.assertEqual(by_key([held]), {key("અમા"): [held], key("ચૉક"): [held]})


class DistanceTest(unittest.TestCase):
    def test_share_of_the_longer_spelling(self):
        self.assertEqual(distance("nak", "naku"), 1)
        self.assertEqual(apart("nak", "naku"), 0.25)

    def test_the_nearer_neighbour_within_the_cut(self):
        self.assertEqual(side_of(0.2, 0.4, 0.5), "gujarati")
        self.assertEqual(side_of(0.2, 0.2, 0.5), "either")
        self.assertEqual(side_of(0.6, 0.7, 0.5), "neither")


class ColumnTest(unittest.TestCase):
    def test_numbered_rows_keep_their_numbers(self):
        rows = [row("Hiku", "1. One"), row("Bau", "Two")]
        with tempfile.TemporaryDirectory() as directory:
            pages = Path(directory) / "pages"
            pages.mkdir()
            (pages / "n0001.json").write_text(json.dumps({"leaf": 1, "entries": rows}), encoding="utf-8")
            found = numbered(Path(directory))
        self.assertEqual([(cell.number, cell.english, cell.text) for cell in found.values()], [(1, "One", "Hiku")])

    def test_kutchi_takes_the_number_of_the_meaning_it_faces(self):
        first = next(column(books.book("grierson").directory))
        sindhi = {1: Cell(1, first.gloss, "x", "agreed", first.leaf - 1)}
        self.assertEqual(kutchi(sindhi)[1].text, first.headword)


if __name__ == "__main__":
    unittest.main()
