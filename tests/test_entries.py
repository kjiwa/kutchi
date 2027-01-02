import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from kosh.entries import FIELDS, entries


def variants(readings):
    return {f"reader{n}": each and dict(zip(FIELDS, each, strict=True), uncertain=False) for n, each in enumerate(readings)}


def disputed(*readings):
    return {"status": "disputed", "variants": variants(readings)}


def agreed(*readings):
    return {"status": "agreed", **dict(zip(FIELDS, readings[0], strict=True)), "variants": variants(readings)}


def read(pages, repeats=(), printed=None):
    """The entries of a book that has these rows on its leaves, numbered from 1; a leaf with no rows has no page. A
    page prints its leaf's number unless `printed` gives each page's."""
    with tempfile.TemporaryDirectory() as directory:
        book = SimpleNamespace(key="book", directory=Path(directory), repeats=dict.fromkeys(repeats, 1))
        (book.directory / "pages").mkdir()
        for leaf, rows in enumerate(pages, 1):
            if rows:
                page = {"leaf": leaf, "printed_page": printed[leaf - 1] if printed else str(leaf), "entries": rows}
                (book.directory / "pages" / f"n{leaf:04d}.json").write_text(json.dumps(page), encoding="utf-8")
        return list(entries(book))


WORD = ("શબ્દ", "ન.", "પહેલો ભાગ")
REST = ("", "", "બીજો ભાગ")


class EntriesTest(unittest.TestCase):
    def test_a_repeating_leaf_is_left_out(self):
        found = read([[agreed(WORD)], [agreed(WORD)], [agreed(WORD)]], repeats=[2])
        self.assertEqual([entry.leaf for entry in found], [1, 3])

    def test_lines_at_the_top_of_a_page_finish_the_entry_before(self):
        (found,) = read([[agreed(WORD, WORD)], [agreed(REST, REST)]])
        self.assertEqual((found.leaf, found.number, found.status), (1, 1, "agreed"))
        self.assertEqual(found.gloss, "પહેલો ભાગ બીજો ભાગ")

    def test_an_entry_finished_by_one_reader_alone_is_disputed(self):
        (found,) = read([[agreed(WORD, WORD)], [disputed(REST, None)]])
        self.assertEqual((found.status, found.gloss), ("disputed", "પહેલો ભાગ બીજો ભાગ"))
        self.assertEqual((found.asked, found.answered, found.others), (2, 1, ()))

    def test_a_word_divided_between_two_pages_is_one_word(self):
        (found,) = read([[agreed(("શબ્દ", "ન.", "નવી ચોપ-"))], [agreed(("", "", "ડી વાંચી"))]])
        self.assertEqual(found.gloss, "નવી ચોપડી વાંચી")

    def test_an_entry_run_on_past_a_repeating_leaf_is_finished(self):
        pages = [[agreed(WORD)], [agreed(WORD)], [agreed(REST), agreed(WORD)]]
        found = read(pages, repeats=[2], printed=["1", "1", "2"])
        self.assertEqual([entry.gloss for entry in found], ["પહેલો ભાગ બીજો ભાગ", "પહેલો ભાગ"])
        self.assertEqual(len(read([[agreed(WORD)], [agreed(REST)]], printed=["", "2"])), 1)

    def test_lines_that_finish_an_entry_of_a_page_the_book_lacks_finish_no_other(self):
        for name, book in {
            "a leaf with no page": {"pages": [[agreed(WORD)], [], [agreed(REST)]]},
            "a printed page the scan lacks": {"pages": [[agreed(WORD)], [agreed(REST)]], "printed": ["53", "55"]},
        }.items():
            with self.subTest(name):
                self.assertEqual([entry.gloss for entry in read(**book)], ["પહેલો ભાગ", "બીજો ભાગ"])

    def test_a_person_settles_whether_a_first_row_finishes_an_entry(self):
        settled = {"status": "agreed", **dict(zip(FIELDS, REST, strict=True)), "variants": variants([("", "ભૂ.", "ભાગ")])}
        named = {"status": "agreed", **dict(zip(FIELDS, WORD, strict=True)), "variants": variants([REST, REST])}
        self.assertEqual(len(read([[agreed(WORD)], [settled]])), 1)
        self.assertEqual(len(read([[agreed(WORD)], [named]])), 2)

    def test_a_row_without_a_headword_is_an_entry_where_it_finishes_none(self):
        marked = ("", "ન.", "બીજો ભાગ")
        for name, pages in {
            "first in the book": [[agreed(REST), agreed(WORD)]],
            "not first on its page": [[agreed(WORD), agreed(REST)]],
            "with a mark": [[agreed(WORD)], [agreed(marked)]],
            "with a headword from one reader": [[agreed(WORD)], [disputed(REST, WORD)]],
        }.items():
            with self.subTest(name):
                self.assertEqual(len(read(pages)), 2)

    def test_an_agreed_row_is_shown_as_the_page_holds_it(self):
        settled = ("શબ્દ", "ન.", "ખરો ભાગ")
        row = {"status": "agreed", **dict(zip(FIELDS, settled, strict=True)), "variants": variants([WORD, WORD])}
        (found,) = read([[row]])
        self.assertEqual((found.gloss, found.others), ("ખરો ભાગ", (WORD,)))

    def test_a_disputed_row_is_shown_as_most_readers_gave_it(self):
        other = ("શબ્દ", "ન.", "બીજો ભાગ")
        (found,) = read([[disputed(other, WORD, WORD)]])
        self.assertEqual((found.gloss, found.others), ("પહેલો ભાગ", (other,)))

    def test_a_disputed_row_is_one_readers_whole_reading(self):
        first, second, third = ("શબ્દ", "ન.", "બીજો ભાગ"), ("શબ્દ", "સ્ત્રી.", "પહેલો ભાગ"), ("સબ્દ", "ન.", "પહેલો ભાગ")
        (found,) = read([[disputed(first, second, third)]])
        self.assertEqual((found.headword, found.pos, found.gloss), first)
        self.assertEqual(found.others, (second, third))


if __name__ == "__main__":
    unittest.main()
