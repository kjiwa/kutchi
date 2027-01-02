import json
import tempfile
import unicodedata
import unittest
from pathlib import Path
from types import SimpleNamespace

from kosh.books import BOOKS
from kosh.english import keep_to_one_model, meanings, place


def third_script(text):
    """Whether any letter of the text is neither Latin nor Gujarati."""
    return any(
        not char.isascii()
        and unicodedata.category(char)[0] in "LM"
        and not unicodedata.name(char).startswith(("LATIN", "GUJARATI"))
        for char in text
    )


class EnglishTest(unittest.TestCase):
    def test_the_english_is_in_latin_and_gujarati_script_alone(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                found = [
                    key
                    for key, each in meanings(book).items()
                    if any(third_script(text) for text in (each["meaning"], *each["unrecognised"]))
                ]
                self.assertEqual(found, [])

    def test_a_file_of_meanings_takes_no_second_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "english.json"
            keep_to_one_model(path, "one")
            path.write_text(json.dumps({"model": "one", "meanings": {}}), encoding="utf-8")
            keep_to_one_model(path, "one")
            with self.assertRaises(SystemExit) as stopped:
                keep_to_one_model(path, "another")
            self.assertIn("from one, not another", str(stopped.exception))

    def test_an_entry_without_an_id_has_no_place(self):
        self.assertEqual(place(SimpleNamespace(book="book", leaf=1, number=2, id=3)), "3")
        with self.assertRaises(SystemExit) as stopped:
            place(SimpleNamespace(book="book", leaf=1, number=2, id=None))
        self.assertIn("kosh.ids", str(stopped.exception))


if __name__ == "__main__":
    unittest.main()
