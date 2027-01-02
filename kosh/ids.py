"""A permanent id for every entry: an entry that has none takes the number after the last its book ever gave.

uv run python -m kosh.ids
"""

import json
import re
from collections import defaultdict

from kosh.books import BOOKS
from kosh.entries import entries

LAST = re.compile(r"^last_id = \d+$", re.MULTILINE)


def survey(book):
    """The ids a book's entries carry, and the rows that are entries without one, as row numbers by leaf."""
    carried, without = set(), defaultdict(list)
    for entry in entries(book):
        if entry.id is None:
            without[entry.leaf].append(entry.number)
        else:
            carried.add(entry.id)
    return carried, without


def last_given(book, carried):
    """The last id the book ever gave. The pages may be ahead of `last_id`, which a run writes after them."""
    last = max([book.last_id, *carried, *book.withdrawn])
    lost = sorted(set(range(1, last + 1)) - carried - set(book.withdrawn))
    if lost:
        where = book.directory / "about.toml"
        raise SystemExit(
            f"{book.key}: no entry has the ids {lost}; put each back on its row, or list it under withdrawn in {where}"
        )
    return last


def write_ids(path, numbers, last):
    """Put the ids after `last` on these rows of a page, as each row's first key, and return the last one given."""
    page = json.loads(path.read_text(encoding="utf-8"))
    for number in numbers:
        last += 1
        page["entries"][number - 1] = {"id": last, **page["entries"][number - 1]}
    path.write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return last


def write_last(book, last):
    path = book.directory / "about.toml"
    text, lines = LAST.subn(f"last_id = {last}", path.read_text(encoding="utf-8"))
    if lines != 1:
        raise SystemExit(f"{path}: {lines} last_id lines, not one")
    path.write_text(text, encoding="utf-8")


def number(book):
    """Give every entry without an id the next one and return how many were given."""
    carried, without = survey(book)
    last = given = last_given(book, carried)
    for leaf, numbers in without.items():
        given = write_ids(book.directory / "pages" / f"n{leaf:04d}.json", numbers, given)
    if given != book.last_id:
        write_last(book, given)
    return given - last


def main():
    for book in BOOKS:
        print(f"{book.key}: {number(book)} ids given")


if __name__ == "__main__":
    main()
