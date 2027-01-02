import json
import unittest
from itertools import combinations

from kosh.books import BOOKS
from kosh.entries import given, letters, shown, tidy


def definitions(row):
    """Each reader who gave the row, with the letters of the definition it read."""
    return {reader: letters(tidy(variant["gloss"])) for reader, variant in row["variants"].items() if variant}


def split(book):
    """Rows of one leaf that share a definition and a reader gave only one of: one printed entry in two rows."""
    found = []
    for path in sorted((book.directory / "pages").glob("n*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        rows = enumerate((definitions(row) for row in page["entries"]), 1)
        for (first, one), (second, other) in combinations(rows, 2):
            if not one.keys() & other.keys() and set(one.values()) & set(other.values()) - {""}:
                found.append(f"{page['leaf']}/{first} and {page['leaf']}/{second}")
    return found


def composed(book):
    """Disputed rows whose shown reading no reader gave."""
    found = []
    for path in sorted((book.directory / "pages").glob("n*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        if page["leaf"] in book.repeats:
            continue
        for number, row in enumerate(page["entries"], 1):
            if row["status"] != "agreed" and shown(given(row)) not in given(row):
                found.append(f"{page['leaf']}/{number}")
    return found


class RowsTest(unittest.TestCase):
    def test_no_entry_is_split_into_two_rows(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                self.assertEqual(split(book), [])

    def test_a_disputed_row_is_shown_as_some_reader_gave_it(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                rows = composed(book)
                self.assertEqual(len(rows), 0, f"{len(rows)} rows, first {rows[:5]}")


if __name__ == "__main__":
    unittest.main()
