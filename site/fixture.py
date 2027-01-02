"""The design fixture: real entries that each strain a page in one way, written through build.py at their own addresses.

uv run python site/fixture.py site/_site
"""

import re
import sys
from pathlib import Path

import build
import exports

from kosh.books import BOOKS, book
from kosh.latin import exact, headword_spelling, spelled

ENTRIES = {
    "grierson": {
        1: "An entry of a book in Latin letters with English meanings",
    },
    "jobanputra": {
        162: "An entry of the usual kind, whose spelling is in two books",
        178: "The longest headword, of many forms",
    },
    "ranchhodji": {
        1002: "An entry of a book without page images",
        3: "Readers who all differ, on a page that prints no number",
        19: "Readers who agree, and one other reading",
        1: "No definition, so no English",
        199: "Words the translator did not recognise",
        2: "No headword",
        555: "A headword of three forms",
        655: "A headword of two forms",
        954: "The longest definition",
    },
}
SCANS = {"jobanputra": {29: "A page of 58 entries"}}
LETTERS = {
    "grierson": {"h": "A Latin letter"},
    "ranchhodji": {"sa": "A letter of many entries", "e": "A letter of one entry", "other": "No first letter read"},
}
# An id no book has reached, for the page of a withdrawn entry: no book has withdrawn one yet.
WITHDRAWN = 99999
# A query that is a Kutchi word and an English one, so that every group of results has rows.
QUERY = "man"
CLOSE = ("mana", "mani")
MOST = 5
SIZES = (6, 5, 4, 3, 2, 1)
ROLES = ("canvas", "wash", "ink", "ink-muted", "rule", "line")
SAMPLE = ("ranchhodji", 3)


def results(found):
    """Rows for the three groups of a search, picked by hand-sized rules and not by the search itself."""
    whole = re.compile(rf"\b{QUERY}\b")
    same, near, meant = [], [], []
    for shelf in found.shelves:
        for entry in shelf.entries:
            english = shelf.meanings.get(str(entry.id), {}).get("meaning", "")
            if headword_spelling(entry.headword) == QUERY:
                same.append(build.row(shelf, entry))
            elif headword_spelling(entry.headword) in CLOSE:
                near.append(build.row(shelf, entry))
            elif whole.search(english):
                meant.append(build.row(shelf, entry))
    return [(name, rows[:MOST]) for name, rows in zip(build.GROUPS, (same, near, meant), strict=True)]


def specimen(found):
    shelf = next(shelf for shelf in found.shelves if shelf.book.key == SAMPLE[0])
    entry = shelf.entries[shelf.places[SAMPLE[1]]]
    sample = {
        "plain": spelled(entry.headword),
        "script": entry.headword,
        "exact": exact(entry.headword),
        "definition": entry.gloss,
        "meaning": shelf.meanings[str(entry.id)]["meaning"],
    }
    return build.render("specimen.html", "/fixture/type/", "Type and colour.", sample=sample, sizes=SIZES, roles=ROLES)


def pages(found, files):
    """Every page of the fixture as (address, what it shows, HTML)."""
    yield "/", "Home", build.home(found)
    groups = results(found)
    yield "/fixture/search/results/", "Search: results in three groups", build.search(QUERY, "results", groups)
    yield "/fixture/search/loading/", "Search: loading", build.search(QUERY, "loading")
    yield "/fixture/search/nothing/", "Search: nothing found", build.search("xyzzy", "nothing")
    yield "/fixture/search/failed/", "Search: the word list did not load", build.search(QUERY, "failed")
    yield "/search/", "Search: before a word is typed", build.search()
    for shelf in found.shelves:
        yield build.book_address(shelf.book), f"Book: {shelf.book.cited_as}", build.book(shelf)
        for name, shows in LETTERS.get(shelf.book.key, {}).items():
            yield build.letter_address(shelf.book, name), f"Letter: {shows}", build.letter(shelf, name)
        for number, name in ENTRIES.get(shelf.book.key, {}).items():
            entry = shelf.entries[shelf.places[number]]
            yield build.address(entry), f"Entry: {name} ({shelf.book.cited_as} {number})", build.entry(found, shelf, entry)
        for leaf, name in SCANS.get(shelf.book.key, {}).items():
            yield build.scan_address(shelf.book, leaf), f"Scan page: {name}", build.scan(shelf, leaf)
    dated = build.made_on()
    index = build.english_index(found)
    yield "/english/", "English: the letters", build.english(index)
    yield "/english/s/", "English: the largest letter", build.english(index, "s")
    yield "/about/", "About", build.about(found, dated)
    yield "/data/", "Data", build.data(found, files, dated)
    yield "/fixture/withdrawn/", "Entry: withdrawn", build.withdrawn(book(SAMPLE[0]), WITHDRAWN)
    yield "/404.html", "No page at this address", build.missing()
    yield "/fixture/type/", "Type and colour", specimen(found)
    yield "/fixture/card/", "Share card", build.render("card.html", "/fixture/card/", "The card a shared link shows.")


def main():
    out = Path(sys.argv[1])
    found = build.library(BOOKS)
    cases = []
    for where, name, page in pages(found, exports.data_files(found, out)):
        build.write(out, where, page)
        cases.append({"href": where, "name": name})
        print(where)
    build.write(out, "/fixture/", build.render("fixture.html", "/fixture/", "The design fixture.", cases=cases))
    for shelf in found.shelves:
        for leaf in SCANS.get(shelf.book.key, {}):
            build.write_image(out, shelf.book, leaf)
    exports.favicon(out)
    build.write_assets(out, (*build.ASSETS, "fixture.css"))
    print(f"{len(cases) + 1} pages in {out}")


if __name__ == "__main__":
    main()
