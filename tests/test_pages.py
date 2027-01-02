import json
import unittest
from itertools import pairwise

from kosh.books import BOOKS


def printed(book):
    """Each page's printed page number by leaf, in leaf order."""
    pages = sorted((book.directory / "pages").glob("n*.json"))
    return {int(path.stem[1:]): json.loads(path.read_text(encoding="utf-8"))["printed_page"] for path in pages}


def out_of_order(numbers):
    """Each pair of successive numbered leaves whose numbers do not rise."""
    return [(a, b) for a, b in pairwise(sorted(numbers)) if numbers[a] >= numbers[b]]


class PagesTest(unittest.TestCase):
    def test_printed_page_numbers_are_settled_and_rise(self):
        for book in BOOKS:
            with self.subTest(book=book.key):
                pages = printed(book)
                unsettled = [leaf for leaf, value in pages.items() if value is None]
                malformed = {leaf: value for leaf, value in pages.items() if value and not value.isdecimal()}
                numbers = {leaf: int(v) for leaf, v in pages.items() if v and v.isdecimal() and leaf not in book.repeats}
                self.assertEqual(
                    (unsettled, malformed, out_of_order(numbers)), ([], {}, []), "leaves unsettled, not digits, out of order"
                )


if __name__ == "__main__":
    unittest.main()
