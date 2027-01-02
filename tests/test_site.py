import datetime
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

from markupsafe import escape

from kosh.books import BOOKS, PUBLISHED
from kosh.books import book as book_of
from kosh.entries import Entry

ROOT = Path(__file__).resolve().parent.parent
# What the page of each strained entry has to say.
SAYS = {
    ".": (
        "<title>Kutchi Reference: Kutchi Dictionary With English Meanings</title>",
        'id="sources"',
        "a language of Kutch",
        "nobody who reads Gujarati has checked",
        "Kutchi Vocabulary",
        'href="/about/#read"',
    ),
    "grierson/1": ("The meaning as the book prints it.", 'lang="kfr-Latn"'),
    "grierson/letter/h": ("<title>Kutchi Words That Start With H, in Grierson, 1919 | Kutchi Reference</title>",),
    "ranchhodji/3": ("Readers Differ", "These readings differ", "Page not numbered (scan 7)"),
    "ranchhodji/19": ("Another Reading", "This reading differs"),
    "ranchhodji/1": ("Definition not read",),
    "ranchhodji/199": ("The translator did not recognise",),
    "ranchhodji/2": ("Headword not read", "[Entry with an unread headword]"),
    "jobanputra/162": (
        "<title>vado વડો: Big, large | Kutchi Reference</title>",
        'content="vado (વડો) in Kutchi: Big, large. From Narayanji Tulsidas Jobanputra&#39;s book, ',
        "Machine translation, not checked",
        "Same Plain Spelling in Ranchhodji, 1886",
        "See the Printed Page",
        "No AI model gave a different reading of this entry.",
        '<a href="/about/#spelling">Letter for Letter</a>',
        "The same line in Latin letters",
        'More on <a href="/about/#licence">what the licence covers</a>.',
        "that this site made, apart from any Gujarati quoted in the English",
    ),
    "ranchhodji/1002": (
        "rekhtagujarati.org",
        "Same Plain Spelling in Jobanputra, 1922",
        "the word type's abbreviation, then the definition",
    ),
    "jobanputra/scan/29": ("58 Entries on This Page", "Page 12"),
    "fixture/search/results": ("Exact Spelling", "Close Spelling", "Found in a Meaning"),
    "fixture/search/nothing": ("No entry matches", "xyzzy"),
    "fixture/search/failed": ("The word list did not load", "Search Again"),
    "fixture/search/loading": ("Loading the word list",),
    "jobanputra": (
        "<title>Kachchhi Bhashani Lipi ane Vyakaran by Narayanji Tulsidas Jobanputra, 1922 | Kutchi Reference</title>",
        "338 entries. On 279 of them (83%), two AI models from different makers gave the same reading.",
        "The Script and Grammar of the Kutchi Language, Book One",
    ),
    "ranchhodji": (
        "1,206 entries",
        'The scan is at <a href="https://rekhtagujarati.org',
        "book are damaged",
        "Kutchi Vocabulary",
        "indeclinable",
    ),
    "ranchhodji/letter/sa": (
        "<title>Kutchi Words That Start With સ (sa), in Ranchhodji, 1886 | Kutchi Reference</title>",
        "80 entries whose headword starts with this letter",
    ),
    "ranchhodji/letter/e": ("1 entry whose headword starts with this letter",),
    "ranchhodji/letter/other": ("No first letter read", "11 entries. No headword was read on them", "Headword not read"),
    "about": (
        "book are damaged",
        "Two of the models are from one maker",
        "whose terms do not allow copies",
        "google/gemini-3.8-flash",
        "a language of Kutch",
        'id="read"',
        'id="spelling"',
        "ISO 15919",
        "by more than spacing or punctuation",
        'id="copyright"',
        "in the United States its Gujarati text may be copied",
        'id="licence"',
        "apart from any Gujarati quoted in the English",
        "including any quoted inside its English",
        "vaḍō",
    ),
    "data": (
        "JSON Lines File",
        "CSV File",
        "headword_latin",
        "other_readings",
        "adjective; masculine",
        "That text is not under the licence",
    ),
    "fixture/withdrawn": ("Entry 99999 of Ranchhodji, 1886 Was Withdrawn", '<meta name="robots" content="noindex">'),
    "404.html": ("No Page at This Address", 'href="/english/"'),
    "english": (
        "<title>English Words in Kutchi | Kutchi Reference</title>",
        "not checked by a reader of Gujarati",
        'href="/english/w/"',
    ),
    "english/s": ("<title>English Words Starting With S, in Kutchi | Kutchi Reference</title>", "Ranchhodji, 1886"),
}
TITLE = re.compile("<title>(.*?)</title>")
CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)">')
PREVIEW = re.compile(r'<meta (?:property|name)="((?:og|twitter):[^"]+)" content="([^"]*)">')
# A JSON-LD block is data, which no browser runs.
INLINE = re.compile(r'\sstyle=|<style|<script(?![^>]*\s(?:src=|type="application/ld\+json"))|\son[a-z]+=', re.IGNORECASE)
LEAF = re.compile(r"\bleaf\b|\bleaves\b", re.IGNORECASE)
TAG = re.compile(r"<[^>]+>")
# The book's definitions in English, and the data block that repeats one, may speak of a plant's leaf.
DEFINED = re.compile(r'<(?:span class="row-meaning"|p class="meaning"|dt class="gloss-word"|script type)[^\n]*\n')


def load(name):
    """A script of site/ as a module; `site` itself is the standard library's."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "site" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    # A script that imports another finds it beside itself, as it does when run.
    sys.path.append(str(ROOT / "site"))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(ROOT / "site"))
    return module


# The words APA's title case leaves in lower case, except as the first word or after a colon.
MINOR = set("a an and as at but by for if in nor of on or per so the to via yet".split())
# What stands in for text that could not be read: a state, not a heading.
STATES = re.compile(r"Headword not read|Definition not read|Page not numbered \(scan \d+\)|No first letter read")
VOID = {"br", "img", "input", "link", "meta"}
HEADINGS = {"h1", "h2", "th", "button", "summary"}
# Links that hold an entry, a case of the fixture or a source: data, not a heading.
NOT_HEADINGS = {"book", "row", "cases", "gloss-source", "exact-spelling"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []

    def exempt(self):
        classes = set((self.attrs.get("class") or "").split())
        return bool(classes & NOT_HEADINGS) or (self.attrs.get("lang") or "").startswith(("kfr", "gu"))

    def words(self):
        if self.exempt():
            return ""
        return "".join(each if isinstance(each, str) else each.words() for each in self.children)

    def all(self):
        yield self
        for each in self.children:
            if not isinstance(each, str):
                yield from each.all()

    def within(self, test):
        node = self
        while node:
            if test(node):
                return True
            node = node.parent
        return False


class Tree(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.root = self.at = Node("html", (), None)
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.at)
        self.at.children.append(node)
        if tag not in VOID:
            self.at = node

    def handle_endtag(self, tag):
        node = self.at
        while node.parent and node.tag != tag:
            node = node.parent
        self.at = node.parent or node

    def handle_data(self, data):
        self.at.children.append(data)


def alone(link):
    """A link that is all its paragraph, list item or caption says."""
    parent = link.parent
    return parent.tag in ("p", "li", "figcaption", "body") and all(
        each is link or (isinstance(each, str) and not each.strip()) for each in parent.children
    )


def headings(page):
    for node in Tree(page).root.all():
        link = node.tag == "a" and (node.within(lambda each: each.tag == "nav") or alone(node))
        if (node.tag in HEADINGS or link) and not node.within(Node.exempt):
            yield " ".join(STATES.sub("", node.words()).split())


def lowered(heading):
    """The words of a heading that title case would capitalise and that are not."""
    found, first = [], True
    for token in re.split(r"[\s-]+", heading):
        word = token.strip("\"'()[],.:;?!")
        if word[:1].islower() and not re.search(r"[{@_.]", word) and (first or word not in MINOR):
            found.append(word)
        first = token.endswith(":")
    return found


def named(out, path):
    """A page by its address without the slashes: a directory for its index.html, else the file."""
    return (path.parent if path.name == "index.html" else path).relative_to(out).as_posix()


def read(status, others, answered=3):
    return Entry("ranchhodji", 1, 21, 1, "1", status, "\u0a95", "", "\u0a96", others, 3, answered)


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.out = Path(cls.directory.name)
        subprocess.run([sys.executable, ROOT / "site" / "fixture.py", cls.out], check=True, capture_output=True)
        cls.pages = {named(cls.out, path): path.read_text(encoding="utf-8") for path in cls.out.rglob("*.html")}

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_each_strained_page_says_what_its_case_requires(self):
        for where, phrases in SAYS.items():
            for phrase in phrases:
                with self.subTest(page=where, phrase=phrase):
                    self.assertIn(phrase, self.pages[where])

    def test_every_heading_and_action_is_in_title_case(self):
        for where, page in self.pages.items():
            for heading in headings(page):
                with self.subTest(page=where, heading=heading):
                    self.assertEqual(lowered(heading), [])

    def test_no_page_calls_the_site_an_edition(self):
        for where, page in self.pages.items():
            with self.subTest(page=where):
                self.assertNotRegex(DEFINED.sub("", page), r"(?i)\bedition\b")

    def test_no_template_names_a_book(self):
        for path in sorted((ROOT / "site" / "templates").glob("*.html")):
            text = path.read_text(encoding="utf-8")
            for book in BOOKS:
                with self.subTest(template=path.name, book=book.key):
                    self.assertNotIn(book.cited_as, text)
                    self.assertNotIn(book.author, text)

    def test_a_link_to_a_section_no_page_has_is_broken(self):
        links = load("links")
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            page = '<h2 id="there">T</h2><a href="/#there">a</a><a href="/#gone">b</a>'
            (out / "index.html").write_text(page, encoding="utf-8")
            self.assertEqual(list(links.broken(out)), [("index.html", "/#gone")])

    def test_every_page_says_what_a_link_to_it_shows(self):
        for where, page in self.pages.items():
            with self.subTest(page=where):
                shown = dict(PREVIEW.findall(page))
                self.assertEqual(shown.get("og:title"), TITLE.search(page)[1].removesuffix(" | Kutchi Reference"))
                self.assertEqual(shown.get("og:url"), CANONICAL.search(page)[1])
                self.assertEqual(shown.get("og:type"), "website")
                self.assertEqual(shown.get("og:site_name"), "Kutchi Reference")
                self.assertEqual(shown.get("og:image"), "https://kutchi.org/card.png")
                self.assertEqual(shown.get("twitter:card"), "summary_large_image")
                self.assertTrue(shown.get("og:description"))
                self.assertTrue(shown.get("og:image:alt"))

    def test_the_card_and_the_icon_are_the_sizes_the_pages_state(self):
        home = self.pages["."]
        shown = dict(PREVIEW.findall(home))
        stated = (int(shown["og:image:width"]), int(shown["og:image:height"]))
        icon = re.search(r'<link rel="icon" href="/icon.png" type="image/png" sizes="(\d+)x(\d+)">', home)
        for name, size in (("card.png", stated), ("icon.png", (int(icon[1]), int(icon[2])))):
            with self.subTest(file=name):
                self.assertEqual(struct.unpack_from(">II", (self.out / name).read_bytes(), 16), size)

    def test_no_two_pages_share_a_title(self):
        # The fixture holds the search page once for each of its states.
        titles = [TITLE.search(page)[1] for where, page in self.pages.items() if not where.startswith("fixture/search/")]
        self.assertEqual(sorted(titles), sorted(set(titles)))

    def test_the_home_page_names_the_site_for_a_search_engine(self):
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', self.pages["."])[1])
        self.assertEqual((data["@type"], data["name"], data["url"]), ("WebSite", "Kutchi Reference", "https://kutchi.org/"))

    def test_no_page_holds_a_style_or_a_script_of_its_own(self):
        for where, page in self.pages.items():
            with self.subTest(page=where):
                self.assertIsNone(INLINE.search(page))

    def test_no_page_names_a_leaf(self):
        for where, page in self.pages.items():
            with self.subTest(page=where):
                self.assertIsNone(LEAF.search(TAG.sub(" ", DEFINED.sub("", page))))

    def test_the_search_page_holds_what_its_script_copies_and_loads_the_script(self):
        page = self.pages["search"]
        self.assertIn('<script type="module" src="/lookup.js"></script>', page)
        for name in ("group", "row", "row-unread", "quoted", "loading", "nothing", "failed", "more"):
            with self.subTest(template=name):
                self.assertIn(f'<template id="{name}"', page)
        for name in ("lookup.js", "search.js"):
            with self.subTest(file=name):
                self.assertTrue((self.out / name).is_file())

    def test_a_book_whose_page_images_are_not_published_has_no_scan_page(self):
        for book in BOOKS:
            if book.page_images:
                continue
            for where, page in self.pages.items():
                with self.subTest(book=book.key, page=where):
                    self.assertFalse(where.startswith(f"{book.key}/scan/"))
                    self.assertNotIn(f"/{book.key}/scan/", page)


def built(root, env=None):
    """The paths of the site a checkout builds, and the text of each file that is not a picture."""
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory)
        subprocess.run([sys.executable, root / "site" / "build.py", out], check=True, capture_output=True, env=env)
        files = {path.relative_to(out).as_posix(): path for path in out.rglob("*") if path.is_file()}
        texts = {name: path.read_text(encoding="utf-8") for name, path in files.items() if path.suffix not in (".jpg", ".png")}
    return list(files), texts


def checkout(directory):
    """A copy of this checkout, with its books linked, and a kutchi-private beside it that holds one invented book."""
    root, private = directory / "kutchi", directory / "kutchi-private" / "books"
    for name in ("kosh", "site"):
        shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__", "_site"))
    (root / "fonts").symlink_to(ROOT / "fonts")
    (root / "books").mkdir()
    for path in (ROOT / "books").iterdir():
        (root / "books" / path.name).symlink_to(path)
    (private / "invented").mkdir(parents=True)
    about = {
        "author": "Invented Author",
        "cited_as": "Invented",
        "title": "Invented Title",
        "title_english": "",
        "year": 2000,
        "publisher": "",
        "place": "",
        "rights": "",
        "publish": False,
        "page_images": False,
        "last_id": 1,
        "withdrawn": [],
        "scan_note": "",
        "rights_note": "",
        "word_types_note": "",
    }
    # A JSON string, number, boolean or list is written the same in TOML.
    lines = [f"{key} = {json.dumps(value)}" for key, value in about.items()]
    tables = ["[repeats]", "[word_types]"]
    (private / "invented" / "about.toml").write_text("\n".join([*lines, *tables, ""]), encoding="utf-8")
    book = 'source = "https://example.org/invented"\ngloss_language = "English"\n'
    (private / "invented" / "book.toml").write_text(book, encoding="utf-8")
    return root


class PublishTest(unittest.TestCase):
    def assert_nothing_of(self, book, paths, texts):
        self.assertEqual([path for path in paths if path.startswith((f"{book.key}/", f"data/{book.key}."))], [])
        names = (book.cited_as, book.author, book.title, book.source)
        # A page holds a name escaped, and a data file holds it as it is.
        for mark in (f"/{book.key}/", f'"{book.key}"', *names, *(str(escape(name)) for name in names)):
            with self.subTest(book=book.key, mark=mark):
                self.assertEqual([path for path, text in texts.items() if mark in text][:5], [])

    def test_the_site_holds_nothing_of_a_book_it_does_not_publish(self):
        paths, texts = built(ROOT)
        for book in BOOKS:
            if book.publish:
                self.assertIn(f"data/{book.key}.csv", paths)
                continue
            self.assert_nothing_of(book, paths, texts)

    def test_a_book_of_a_private_checkout_beside_this_one_is_read_and_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = checkout(Path(directory).resolve())
            git = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, check=True, capture_output=True, text=True)
            env = {**os.environ, "PYTHONPATH": str(root), "GIT_DIR": git.stdout.strip()}
            listing = (
                "import json; from kosh.books import BOOKS; print(json.dumps([book._asdict() for book in BOOKS], default=str))"
            )
            read = subprocess.run([sys.executable, "-c", listing], cwd=root, env=env, check=True, capture_output=True, text=True)
            found = {each["key"]: SimpleNamespace(**each) for each in json.loads(read.stdout)}
            self.assertEqual(sorted(found), sorted(["invented", *(book.key for book in PUBLISHED)]))
            self.assert_nothing_of(found["invented"], *built(root, env))


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = load("build")
        cls.exports = load("exports")
        cls.found = cls.build.library(BOOKS)

    def shelf(self, key):
        return next(shelf for shelf in self.found.shelves if shelf.book.key == key)

    def test_every_english_word_leads_to_entries_whose_meaning_holds_it(self):
        index = self.build.english_index(self.found)
        self.assertGreater(len(index["w"]), 100)
        for letter, words in index.items():
            for word, held in words:
                self.assertEqual(word[0].lower(), letter)
                for shelf, entry in held:
                    meant = self.build.translation(shelf, entry)["meaning"]
                    self.assertIn(word.casefold(), [each.casefold() for each in self.build.glosses.english_words(meant)])

    def test_no_two_links_under_an_english_word_read_the_same(self):
        for letter, words in self.build.english_index(self.found).items():
            for word, held in words:
                with self.subTest(letter=letter, word=word):
                    links = [(link["word"]["script"], link["source"]) for link in self.build.english_links(held)]
                    self.assertEqual(len(links), len(set(links)))

    def test_the_sitemap_names_the_english_pages(self):
        exports = load("exports")
        named = set(exports.addresses(self.found))
        self.assertLessEqual({"/english/", "/english/a/", "/english/w/"}, named)

    def test_no_two_books_share_an_entry_title(self):
        titled = {}
        for shelf in self.found.shelves:
            for entry in shelf.entries:
                titled.setdefault(self.build.entry_title(self.found, shelf, entry), set()).add(shelf.book.key)
        self.assertEqual([title for title, books in titled.items() if len(books) > 1], [])

    def test_an_entry_description_does_not_double_its_punctuation(self):
        doubled = re.compile(r"[?!,;:]\. From ")
        for shelf in self.found.shelves:
            for entry in shelf.entries:
                with self.subTest(book=shelf.book.key, id=entry.id):
                    self.assertIsNone(doubled.search(self.build.summary(shelf, entry)))

    def test_a_reading_without_a_letter_is_not_another_reading(self):
        for status, said in (("agreed", None), ("disputed", "A reader was unsure of this entry")):
            with self.subTest(status=status):
                found = self.build.standing(read(status, (("", "", ""), ("", "", "."))))
                self.assertEqual(found and (found["summary"], found["readings"]), said and (said, []))

    def test_other_readings_are_counted_as_readings_not_as_readers(self):
        one, two = ("\u0a97", "", "\u0a96"), ("\u0a98", "", "\u0a96")
        self.assertEqual(self.build.standing(read("agreed", (one,)))["summary"], "Another Reading")
        self.assertEqual(self.build.standing(read("agreed", (one, two)))["summary"], "Other Readings")
        self.assertEqual(self.build.standing(read("disputed", (one, two)))["summary"], "Readers Differ")

    def test_a_book_in_english_shows_its_own_words_and_claims_no_translation(self):
        shelf = self.shelf("grierson")
        page = self.build.entry(self.found, shelf, shelf.entries[0])
        for absent in ("Machine translation", "in Gujarati", "Letter for Letter", "Definition not read"):
            self.assertNotIn(absent, page)

    def test_a_page_image_is_given_the_size_it_has(self):
        sizes = {
            "grierson": {"width": 1800, "height": 2607},
            "jobanputra": {"width": 2869, "height": 4046},
        }
        self.assertEqual([book.key for book in PUBLISHED if book.page_images], list(sizes))
        for key, size in sizes.items():
            path = next(iter(sorted((book_of(key).directory / "images").glob("n*.jpg"))))
            with self.subTest(book=key):
                self.assertEqual(self.build.size(path), size)

    def test_a_withdrawn_entry_says_so_and_leads_to_its_book_and_the_search(self):
        page = self.build.withdrawn(book_of("ranchhodji"), 12)
        for phrase in ("Entry 12 of Ranchhodji, 1886 Was Withdrawn", 'href="/ranchhodji/"', 'href="/search/"'):
            self.assertIn(phrase, page)

    def test_letters_are_named_from_unicode_and_ordered_by_code_point_with_other_last(self):
        headwords = ("\u0a95", "\u0ac7\u0a95", "", "\u0a9f", "\u0a85", "\u0a8d")
        entries = [read("agreed", ())._replace(headword=each) for each in headwords]
        found = self.build.lettered(self.build.Shelf(book_of("ranchhodji"), entries, {}, {}))
        self.assertEqual(list(found), ["a", "candra-e", "ka", "tta", "other"])
        self.assertEqual([entry.headword for entry in found["other"][1]], ["\u0ac7\u0a95", ""])

    def test_the_printed_numbers_a_scan_lacks_are_derived(self):
        # Leaf 6 is leaf 5's image again, so it is no page between 11 and 13.
        book = SimpleNamespace(repeats={6: 5})
        self.assertEqual(self.build.absent_pages(book, {3: "", 4: "10", 5: "11", 7: "13"}), [12])

    def test_a_books_page_says_which_numbers_its_scan_lacks_and_which_pages_print_none(self):
        leaves = ((1, "53"), (2, "55"), (3, ""))
        entries = [read("agreed", ())._replace(leaf=leaf, printed_page=number) for leaf, number in leaves]
        page = self.build.book(self.build.Shelf(book_of("jobanputra"), entries, {}, {}))
        for phrase in ("Printed page 54 is not in the scan.", "scan 3</a>, which prints no number."):
            self.assertIn(phrase, page)

    def test_a_latin_headword_is_listed_under_its_first_letter_whatever_opens_it(self):
        bracketed = read("agreed", ())._replace(headword="(Un-thi) khaso")
        self.assertEqual(self.build.first_letter(bracketed), "u")

    def test_a_latin_headword_is_not_given_as_an_iso_spelling(self):
        shelf = self.shelf("grierson")
        self.assertEqual(self.exports.record(shelf, shelf.entries[0])["headword_iso"], "")

    def test_the_words_the_home_page_offers_are_in_gujarati_script(self):
        page = self.build.home(self.found)
        tries = page.split('class="try"')[1].split("</p>")[0]
        self.assertEqual(tries.count('lang="kfr"'), len(self.build.TRIES))

    def test_a_page_that_holds_no_entry_is_not_one_the_scan_lacks(self):
        grierson = self.shelf("grierson")
        self.assertEqual(self.build.absent_pages(grierson.book, self.build.printed_pages(grierson)), [])

    def test_a_data_row_holds_the_entry_field_by_field(self):
        shelf = self.shelf("ranchhodji")
        row = self.exports.record(shelf, shelf.entries[shelf.places[1002]])
        self.assertEqual(
            list(row),
            [*self.exports.FIELDS, "other_readings"],
        )
        self.assertEqual((row["book"], row["id"], row["address"]), ("ranchhodji", 1002, "https://kutchi.org/ranchhodji/1002/"))
        self.assertIs(type(row["agreed"]), bool)
        self.assertTrue(row["headword"] and row["headword_latin"] and row["definition"] and row["english"])

    def test_every_data_field_holding_the_books_gujarati_is_outside_the_licence(self):
        records = [self.exports.record(shelf, entry) for shelf in self.found.shelves for entry in shelf.entries]
        held = {name for row in records for name, value in row.items() if re.search("[\u0a80-\u0aff]", str(value))}
        page = self.build.data(self.found, [], datetime.date(2027, 1, 1))
        stated = page.split(">Licence</h2>")[1].split("<dl")[0]
        self.assertEqual({name for name in held if not re.search(rf"\b{name}\b", stated)}, set())

    def test_the_sitemap_lists_every_entry_and_no_scan_page_of_an_unpublished_book(self):
        listed = set(self.exports.addresses(self.found))
        for book in BOOKS:
            with self.subTest(book=book.key):
                wanted = {f"/{book.key}/{number}/" for number in range(1, book.last_id + 1) if number not in book.withdrawn}
                self.assertEqual(wanted - listed, set())
                if not book.page_images:
                    self.assertEqual([each for each in listed if each.startswith(f"/{book.key}/scan/")], [])


if __name__ == "__main__":
    unittest.main()
