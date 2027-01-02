import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from kosh import ids
from kosh.books import BOOKS
from kosh.entries import entries


def row(headword, **more):
    reading = {"headword": headword, "pos": "", "gloss": "અર્થ"}
    return {**more, "status": "agreed", **reading, "variants": {"reader": {**reading, "uncertain": False}}}


def rows_with_an_id(book):
    pages = sorted((book.directory / "pages").glob("n*.json"))
    return sum("id" in row for path in pages for row in json.loads(path.read_text(encoding="utf-8"))["entries"])


class IdsTest(unittest.TestCase):
    def test_every_entry_has_an_id_and_no_other_row_does(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                found = [entry.id for entry in entries(book)]
                self.assertEqual([each for each in found if type(each) is not int], [])
                self.assertEqual(rows_with_an_id(book), len(found))

    def test_ids_and_withdrawn_ids_are_each_number_up_to_the_last_once(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                used = [entry.id for entry in entries(book) if entry.id is not None] + list(book.withdrawn)
                self.assertEqual(sorted(used), list(range(1, book.last_id + 1)))

    def numbered(self, rows, last_id, withdrawn):
        """The ids of these rows after a book that holds them is numbered, with the `last_id` it then records."""
        with tempfile.TemporaryDirectory() as directory:
            book = SimpleNamespace(key="book", directory=Path(directory), repeats={}, last_id=last_id, withdrawn=withdrawn)
            about = book.directory / "about.toml"
            about.write_text(f'title = "Book"\nlast_id = {last_id}\nwithdrawn = {withdrawn}\n', encoding="utf-8")
            path = book.directory / "pages" / "n0001.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"leaf": 1, "printed_page": "1", "entries": rows}), encoding="utf-8")
            ids.number(book)
            given = [(next(iter(row)), row["id"]) for row in json.loads(path.read_text(encoding="utf-8"))["entries"]]
            return given, int(about.read_text(encoding="utf-8").split("last_id = ")[1].split()[0])

    def test_a_new_entry_takes_the_number_after_the_last_ever_given(self):
        rows = [row("ક", id=5), row("ખ"), row("", id=4), row("ગ")]
        self.assertEqual(self.numbered(rows, 7, [1, 2, 3, 6, 7]), ([("id", 5), ("id", 8), ("id", 4), ("id", 9)], 9))

    def test_ids_a_stopped_run_left_in_the_pages_are_not_given_again(self):
        rows = [row("ક", id=1), row("ખ", id=2), row("ગ")]
        self.assertEqual(self.numbered(rows, 1, []), ([("id", 1), ("id", 2), ("id", 3)], 3))

    def test_no_id_is_given_while_one_is_lost(self):
        with self.assertRaises(SystemExit) as stopped:
            self.numbered([row("ક", id=1), row("ખ")], 3, [2])
        self.assertIn("[3]", str(stopped.exception))


if __name__ == "__main__":
    unittest.main()
