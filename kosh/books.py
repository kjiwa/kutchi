"""The transcribed books: every directory that has an about.toml under books/, and under the books/ of a kutchi-private
checkout beside this one where there is one, in directory-name order."""

import tomllib
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The private repository holds the books that may not be published.
DIRECTORIES = (ROOT / "books", ROOT.parent / "kutchi-private" / "books")

Book = namedtuple(
    "Book",
    "key directory author cited_as title title_english year publisher place rights source publish page_images repeats last_id "
    "withdrawn "
    "scan_note rights_note word_types_note word_types in_english role dialect",
    # What an about.toml need not say: a book of Kutchi words, whose dialect it does not name.
    defaults=("kutchi", ""),
)


# A column beside a book's own on its pages. What it gives stands with that book's words; it makes none.
Column = namedtuple("Column", "key directory of language author title year rights publish role dialect")


def load(path):
    about = tomllib.loads(path.read_text(encoding="utf-8"))
    repeats = {int(leaf): earlier for leaf, earlier in about.pop("repeats").items()}
    read = tomllib.loads((path.parent / "book.toml").read_text(encoding="utf-8"))
    # A book that gives its meanings in English prints its words in Latin letters, and has no English to make.
    found = {"source": read["source"], "in_english": read["gloss_language"] == "English"}
    return Book(key=path.parent.name, directory=path.parent, repeats=repeats, **found, **about)


FOUND = (path for directory in DIRECTORIES for path in directory.glob("*/about.toml"))
BOOKS = tuple(load(path) for path in sorted(FOUND, key=lambda path: path.parent.name))
# The books the site shows.
PUBLISHED = tuple(book for book in BOOKS if book.publish)


def load_column(path):
    about = tomllib.loads(path.read_text(encoding="utf-8"))
    parent = book(about["of"])
    held = {"author": parent.author, "role": "columns", "dialect": ""}
    return Column(key=path.parent.name, directory=path.parent, **held, **about)


def book(key):
    return {each.key: each for each in BOOKS}[key]


COLUMNS = tuple(load_column(path) for directory in DIRECTORIES for path in sorted(directory.glob("*/columns.toml")))
