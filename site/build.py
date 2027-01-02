"""The site's pages, one function a page kind giving the page's HTML, and the writing of the whole site.

uv run python site/build.py site/_site
"""

import json
import re
import shutil
import struct
import subprocess
import sys
import textwrap
import tomllib
import unicodedata
from collections import Counter, namedtuple
from datetime import date
from itertools import pairwise
from pathlib import Path
from urllib.parse import quote, urlsplit

import glosses
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from kosh import english as translations
from kosh import wordtypes
from kosh.books import PUBLISHED
from kosh.entries import entries, letters
from kosh.latin import SCRIPT, exact, from_latin, headword_spelling, spelled

SITE = Path(__file__).resolve().parent
NAME = "Kutchi Reference"
ORIGIN = "https://kutchi.org"
CONTACT = "contact@kutchi.org"
# The parts of the site, which the header and the footer lead to.
SECTIONS = (("English to Kutchi", "/english/"), ("Sources", "/#sources"), ("About", "/about/"))
# The language's other spellings, which a search may use.
ALSO_SPELLED = ("Kachchi", "Kachchhi")
# The most characters of a meaning that an entry's title holds.
TITLE_MEANING = 60
# Words the home page offers to try, in plain spelling; each is a headword of a published book.
TRIES = ("adha", "bha", "vado")
# What the pages load and what a link to them shows, copied to the site's root.
ASSETS = ("tokens.css", "site.css", "search.js", "lookup.js", "card.png", "icon.png")
# What the search page says in each state; its script reads these from the page and fills {count} and {query}.
SAID = {
    "loading": "Loading the word list.",
    "one": '1 entry matches "{query}".',
    "many": '{count} entries match "{query}".',
    "nothing": 'No entry matches "{query}".',
    "failed": "The word list did not load. Check the connection, then search again.",
}
# The groups of a search's results, in the order search.js gives them.
GROUPS = ("Exact Spelling", "Close Spelling", "Found in a Meaning")
SHOW_ALL = "Show All {count}"
PHRASE = re.compile(r"[\u0a80-\u0aff]+(?:\s+[\u0a80-\u0aff]+)*")
# An agreed entry that some reader read otherwise, by whether those readers gave one other reading or more.
DISSENT = ("Another Reading", "Other Readings")
NUMBER_WORDS = ("no", "one", "two", "three", "four", "five")
# JPEG markers that open a frame header, which holds the image's size.
FRAMES = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}

Shelf = namedtuple("Shelf", "book entries meanings places")
Library = namedtuple("Library", "shelves spellings")


def same_spelling(entry):
    """What two entries share when they are one word: the letters of the plain spelling."""
    return letters(headword_spelling(entry.headword))


def library(books=PUBLISHED):
    """Every book with its entries and English, and the entries of all books by spelling."""
    shelves, spellings = [], {}
    for book in books:
        found = tuple(entries(book))
        shelf = Shelf(book, found, translations.meanings(book), {entry.id: place for place, entry in enumerate(found)})
        shelves.append(shelf)
        for entry in found:
            if entry.headword:
                spellings.setdefault(same_spelling(entry), []).append((shelf, entry))
    return Library(tuple(shelves), spellings)


def colour(role):
    """A colour of tokens.css in each theme, for what cannot read the style sheet's own properties."""
    light, dark = re.findall(rf"--color-{role}:\s*(#[0-9a-f]{{6}});", (SITE / "tokens.css").read_text(encoding="utf-8"))
    return {"light": light, "dark": dark}


def listed(items, last="and"):
    """Items as prose lists them: commas, and `last` before the final one."""
    *rest, final = items
    return f"{', '.join(rest)} {last} {final}" if rest else final


def templates():
    found = Environment(
        loader=FileSystemLoader(SITE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    found.globals.update(
        site_name=NAME,
        contact=CONTACT,
        books=PUBLISHED,
        english_books=tuple(book for book in PUBLISHED if book.in_english),
        sections=SECTIONS,
        origin=ORIGIN,
        canvas=colour("canvas"),
        card=ORIGIN + "/card.png",
    )
    found.globals.update(also_spelled=listed(ALSO_SPELLED))
    found.filters["listed"] = listed
    return found


TEMPLATES = templates()


def render(name, address, description, **values):
    """A template as the page at an address, which its canonical link and description name."""
    return TEMPLATES.get_template(name).render(canonical=ORIGIN + address, description=description, **values)


def address(entry):
    return f"/{entry.book}/{entry.id}/"


def book_address(book):
    return f"/{book.key}/"


def letter_address(book, name):
    return f"/{book.key}/letter/{name}/"


def scan_address(book, leaf):
    return f"/{book.key}/scan/{leaf}/"


def book_name(book):
    return f"{book.cited_as}, {book.year}"


def page_name(printed_page, leaf):
    return f"Page {printed_page}" if printed_page else f"Page not numbered (scan {leaf})"


def word(entry):
    """A headword in its three spellings; None where no reader could read one. The colon the book prints between two
    forms of a headword stays on the line of the form before it."""
    if not entry.headword:
        return None
    headword = entry.headword.replace(" :", "\u00a0:")
    lang = "kfr" if SCRIPT.search(headword) else "kfr-Latn"
    return {"plain": headword_spelling(headword), "script": headword, "exact": exact(headword), "lang": lang}


def letter_name(char):
    """The last part of a letter's address: a Latin letter itself, or a Gujarati one's Unicode name cut down; "other"
    for no first letter."""
    if not char:
        return "other"
    if char.isascii():
        return char
    return re.sub("^GUJARATI (LETTER|VOWEL) ", "", unicodedata.name(char)).lower().replace(" ", "-")


def first_letter(entry):
    """The letter an entry is listed under: the first of a Gujarati headword, or of a Latin one's plain spelling; empty for
    no headword, or one that starts with a sign and not a letter."""
    if not SCRIPT.search(entry.headword):
        # A Latin headword may open with a bracket, which is not its first letter.
        return next((char for char in from_latin(entry.headword) if char.isalpha()), "")
    first = entry.headword[:1]
    return first if unicodedata.category(first) == "Lo" else ""


def lettered(shelf):
    """A book's letters by name, each with its character and entries: in code-point order, with "other" last."""
    found = {}
    for entry in shelf.entries:
        found.setdefault(first_letter(entry), []).append(entry)
    return {letter_name(char): (char, found[char]) for char in sorted(found, key=lambda char: (not char, char))}


def letter_label(char):
    if not char:
        return None
    if char.isascii():
        return {"script": char.upper(), "exact": "", "lang": "kfr-Latn"}
    return {"script": char, "exact": exact(char), "lang": "kfr"}


def mixed(text):
    """English that quotes Gujarati script, as stretches: (None, English) or (script, its plain spelling)."""
    stretches, at = [], 0
    for quoted in PHRASE.finditer(text):
        stretches += [(None, text[at : quoted.start()]), (quoted[0], spelled(quoted[0]))]
        at = quoted.end()
    return [stretch for stretch in [*stretches, (None, text[at:])] if stretch[1]]


def prose(stretches):
    """Stretches of mixed text as one string, worded as the mixed macro draws them."""
    return "".join(f"{script} ({text})" if script else text for script, text in stretches)


def translation(shelf, entry):
    """What english.json holds for an entry's definition, or the definition itself where the book gives it in English;
    None without a definition."""
    if not entry.gloss:
        return None
    if shelf.book.in_english:
        return {"gloss": entry.gloss, "meaning": entry.gloss, "unrecognised": []}
    found = shelf.meanings.get(translations.place(entry))
    if not found or found["gloss"] != entry.gloss:
        raise SystemExit(f"{entry.book} {entry.id}: no English for this definition; run uv run python -m kosh.english")
    return found


def meaning(shelf, entry):
    """The English of an entry's definition and the words its translator did not recognise; None without a definition."""
    found = translation(shelf, entry)
    if not found:
        return None
    text = found["meaning"].strip().rstrip(".")
    return {"text": mixed(text[:1].upper() + text[1:]), "unrecognised": mixed(", ".join(found["unrecognised"]))}


def kinds(book, entry):
    """The word type in English; a mark the book's table does not have stays as printed."""
    found = wordtypes.word_type(book, entry.pos) if entry.pos else ()
    return [{"mark": mark, "plain": spelled(mark), "english": english} for mark, english in found]


def printed(*fields):
    """A mark and a definition as the book prints them, in script and in plain spelling."""
    script = " ".join(field for field in fields if field)
    return {"script": script, "plain": spelled(script), "marked": bool(fields[0])} if script else None


def differing(entry):
    """The other readings that differ in a letter, not only in spacing or punctuation; a reader who found the entry and
    read nothing of it gave no reading."""
    seen = {tuple(letters(field) for field in (entry.headword, entry.pos, entry.gloss))}
    others = []
    for other in entry.others:
        key = tuple(letters(field) for field in other)
        if any(key) and key not in seen:
            seen.add(key)
            others.append(other)
    return others


def reading(other):
    """Another reading of an entry as one line, with its headword and definition apart for a book that sets them apart."""
    return {**printed(*other), "headword": other[0], "gloss": other[2]}


def standing(entry):
    """How the readers stand on an entry, where they do not all give the reading shown."""
    others = differing(entry)
    if others:
        summary = "Readers Differ" if entry.status == "disputed" else DISSENT[len(others) > 1]
    elif entry.status == "agreed":
        return None
    else:
        summary = "Not every reader found this entry" if entry.answered < entry.asked else "A reader was unsure of this entry"
    return {"summary": summary, "asked": entry.asked, "readings": [reading(other) for other in others]}


def row(shelf, entry, source=True):
    found = meaning(shelf, entry)
    return {
        "href": address(entry),
        "word": word(entry),
        "meaning": found["text"] if found else [],
        "source": book_name(shelf.book) if source else "",
    }


def neighbour(shelf, place):
    if not 0 <= place < len(shelf.entries):
        return None
    return {"href": address(shelf.entries[place]), "word": word(shelf.entries[place])}


def elsewhere(found, shelf, entry):
    """The entries of each other book that spell their headword as this one does."""
    same = found.spellings.get(same_spelling(entry), []) if entry.headword else []
    return [
        {"name": book_name(other.book), "rows": [row(other, each, source=False) for held, each in same if held is other]}
        for other in found.shelves
        if other is not shelf and any(held is other for held, _ in same)
    ]


def image(book, leaf):
    return book.directory / "images" / f"n{leaf:04d}.jpg"


def size(path):
    """The pixel size of a JPEG."""
    data, at = path.read_bytes(), 2
    while data[at + 1] not in FRAMES:
        at += 2 + struct.unpack_from(">H", data, at + 2)[0]
    height, width = struct.unpack_from(">HH", data, at + 5)
    return {"width": width, "height": height}


def scan_link(book, entry):
    """The page of the site that shows the entry's printed page; for a book whose page images the site does not show,
    its scan elsewhere."""
    if book.page_images:
        return {"href": scan_address(book, entry.leaf), "name": "See the Printed Page"}
    return {"href": book.source, "name": f"See the Book's Scan at {urlsplit(book.source).hostname}"}


def cite(book, entry):
    """What an APA reference to the entry needs beyond the book's own details."""
    given = book.author.replace(book.cited_as, "").split()
    return {
        "author": f"{book.cited_as}, {' '.join(f'{name[0]}.' for name in given)}",
        "page": entry.printed_page,
        "address": ORIGIN + address(entry),
    }


def correction(book, entry):
    return f"mailto:{CONTACT}?subject={quote(f'Correction to {book.cited_as}, entry {entry.id}')}"


def gujarati(found, spelling):
    """The first entry under a plain spelling whose headword is in Gujarati script, which a Latin book's is not."""
    return next(entry for shelf, entry in found.spellings[spelling] if not shelf.book.in_english)


def home(found):
    missing = [tried for tried in TRIES if tried not in found.spellings]
    if missing:
        raise SystemExit(f"no book has the headword {', '.join(missing)}: change TRIES in site/build.py")
    sources = [
        {
            "href": book_address(shelf.book),
            "title": shelf.book.title,
            "title_english": shelf.book.title_english,
            "author": shelf.book.author,
            "place": shelf.book.place,
            "year": shelf.book.year,
            "entries": f"{len(shelf.entries):,}",
        }
        for shelf in found.shelves
    ]
    count = sum(len(shelf.entries) for shelf in found.shelves)
    return render(
        "home.html",
        "/",
        f"Kutchi (also spelled {TEMPLATES.globals['also_spelled']}) words from printed books: "
        f"{count:,} entries with Latin spellings and meanings in English.",
        website=website(),
        sources=sources,
        tries=[word(gujarati(found, tried)) for tried in TRIES],
    )


def search(query="", state="waiting", groups=()):
    """The search page as its script leaves it in each state: waiting, loading, results, nothing or failed."""
    count = sum(len(rows) for _, rows in groups)
    said = ("one" if count == 1 else "many") if state == "results" else state
    found = "" if state == "waiting" else SAID[said].format(count=f"{count:,}", query=query)
    return render(
        "search.html",
        "/search/",
        "Search printed Kutchi word lists by a Kutchi word in any spelling, or by an English word.",
        query=query,
        state=state,
        found=found,
        groups=[group for group in groups if group[1]],
        said=SAID,
        group_names=GROUPS,
        show_all=SHOW_ALL,
    )


def website():
    """The site as a schema.org WebSite, which is where a search engine takes its name from."""
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": NAME,
        "alternateName": urlsplit(ORIGIN).hostname,
        "url": ORIGIN + "/",
    }


def word_and_meaning(shelf, shown):
    """The word and what it means, as an entry's title gives them; None without a meaning."""
    found = meaning(shelf, shown)
    if not found:
        return None
    headword = f"{headword_spelling(shown.headword)} {shown.headword}" if shown.headword else "Headword not read"
    return f"{headword}: {textwrap.shorten(prose(found['text']), TITLE_MEANING, placeholder='…')}"


def entry_title(found, shelf, shown):
    """The word and what it means, with the book where that does not tell the entry from another book's."""
    headword = f"{headword_spelling(shown.headword)} {shown.headword}" if shown.headword else "Headword not read"
    title = word_and_meaning(shelf, shown)
    if not title:
        return f"{headword}, in {book_name(shelf.book)}"
    alike = not shown.headword or any(
        other is not shelf and word_and_meaning(other, each) == title
        for other, each in found.spellings.get(same_spelling(shown), [])
    )
    return f"{title}, in {book_name(shelf.book)}" if alike else title


def summary(shelf, shown):
    """What an entry's page holds: the word, its meaning and the book."""
    headword = (
        f"{headword_spelling(shown.headword)} ({shown.headword}) in Kutchi"
        if shown.headword
        else "A Kutchi entry whose headword was not read"
    )
    found = meaning(shelf, shown)
    said = (prose(found["text"]) if found else "definition not read").rstrip(",;: ")
    stop = "" if said.rstrip("'\"").endswith(("?", "!", ".")) else "."
    book = shelf.book
    return f"{headword}: {said}{stop} From {book.author}'s book, {book.place}, {book.year}."


def defined_term(shelf, shown):
    """The entry as a schema.org DefinedTerm; None without a headword, which is the term."""
    if not shown.headword:
        return None
    found = meaning(shelf, shown)
    described = prose(found["text"]) if found else shown.gloss
    book = shelf.book
    return {
        "@context": "https://schema.org",
        "@type": "DefinedTerm",
        "name": shown.headword,
        "alternateName": headword_spelling(shown.headword),
        **({"description": described} if described else {}),
        "url": ORIGIN + address(shown),
        "inDefinedTermSet": {"@type": "DefinedTermSet", "name": book.title, "url": ORIGIN + book_address(book)},
    }


def entry(found, shelf, shown):
    book, place = shelf.book, shelf.places[shown.id]
    return render(
        "entry.html",
        address(shown),
        summary(shelf, shown),
        title=entry_title(found, shelf, shown),
        term=defined_term(shelf, shown),
        book=book,
        headword=word(shown),
        kinds=kinds(book, shown),
        meaning=meaning(shelf, shown),
        printed=printed(shown.pos, shown.gloss) if shown.gloss and not book.in_english else None,
        page=page_name(shown.printed_page, shown.leaf),
        scan=scan_link(book, shown),
        standing=standing(shown),
        before=neighbour(shelf, place - 1),
        after=neighbour(shelf, place + 1),
        elsewhere=elsewhere(found, shelf, shown),
        cite=cite(book, shown),
        correction=correction(book, shown),
    )


def printed_pages(shelf):
    """The printed number of each scanned page that holds an entry, empty where it prints none, in the scan's order."""
    return dict(sorted({each.leaf: each.printed_page for each in shelf.entries}.items()))


def absent_pages(book, pages):
    """The printed numbers the scan lacks, from the number of each leaf: where the numbers of two numbered pages are
    further apart than their images are. A page that holds no entry is between them and is not lacking."""
    numbered = sorted((leaf, int(number)) for leaf, number in pages.items() if number)
    absent = []
    for (leaf, number), (later, following) in pairwise(numbered):
        images = later - leaf - sum(leaf < repeat < later for repeat in book.repeats)
        absent += range(number + images, following)
    return absent


def scan(shelf, leaf):
    """A page image beside the entries read from it, which start on that page."""
    book = shelf.book
    pages = printed_pages(shelf)
    leaves = sorted(pages)
    place = leaves.index(leaf)

    def beside(at):
        if not 0 <= at < len(leaves):
            return None
        return {"href": scan_address(book, leaves[at]), "name": page_name(pages[leaves[at]], leaves[at])}

    return render(
        "scan.html",
        scan_address(book, leaf),
        f"{page_name(pages[leaf], leaf)} of {book_name(book)}, as scanned, with the entries that start on it.",
        book=book,
        page=page_name(pages[leaf], leaf),
        image={"src": f"/{book.key}/scan/{leaf}.jpg", "host": urlsplit(book.source).hostname, **size(image(book, leaf))},
        found=[row(shelf, each, source=False) for each in shelf.entries if each.leaf == leaf],
        before=beside(place - 1),
        after=beside(place + 1),
    )


def agreement(shelf):
    """How many of a book's entries are agreed, and their share of all its entries."""
    agreed = sum(entry.status == "agreed" for entry in shelf.entries)
    return {"entries": f"{len(shelf.entries):,}", "agreed": f"{agreed:,}", "share": round(100 * agreed / len(shelf.entries))}


def book(shelf):
    """A book's title page: what it is, how many entries it holds, and the ways into them."""
    about = shelf.book
    pages = printed_pages(shelf) if about.page_images else {}
    held = "its word types and its entries by first letter" if about.word_types else "its entries by first letter"
    return render(
        "book.html",
        book_address(about),
        f"{about.title} by {about.author}, {about.place}, {about.year}: {held}.",
        book=about,
        host=urlsplit(about.source).hostname,
        count=agreement(shelf),
        types=[{"mark": mark, "exact": exact(mark), "english": english} for mark, english in about.word_types.items()],
        letters=[
            {"href": letter_address(about, name), "found": letter_label(char)} for name, (char, _) in lettered(shelf).items()
        ],
        pages=[{"href": scan_address(about, leaf), "name": number} for leaf, number in pages.items() if number],
        unnumbered=[{"href": scan_address(about, leaf), "name": f"scan {leaf}"} for leaf, number in pages.items() if not number],
        absent=absent_pages(about, pages),
    )


def lettering(char):
    """A letter as a sentence names it."""
    return char.upper() if char.isascii() else f"{char} ({exact(char)})"


def letter(shelf, name):
    """The entries whose headword starts with a letter, in the book's order."""
    about = shelf.book
    found = lettered(shelf)
    names = list(found)
    place = names.index(name)
    char, held = found[name]
    counted = f"{len(held):,} {'entry' if len(held) == 1 else 'entries'}"

    def beside(at):
        if not 0 <= at < len(names):
            return None
        return {"href": letter_address(about, names[at]), "found": letter_label(found[names[at]][0])}

    return render(
        "letter.html",
        letter_address(about, name),
        f"{counted} of {book_name(about)}, "
        + (f"whose headword starts with {lettering(char)}." if char else "with no first letter read."),
        book=about,
        counted=counted,
        found=letter_label(char),
        rows=[row(shelf, each, source=False) for each in held],
        before=beside(place - 1),
        after=beside(place + 1),
    )


def withdrawn(book, number):
    """What stands at the address of an entry that is gone."""
    said = f"Entry {number} of {book_name(book)} Was Withdrawn"
    return render("withdrawn.html", f"/{book.key}/{number}/", f"{said}.", said=said, book=book)


def english_index(found):
    """The English words of every meaning, each with the (shelf, entry) of every headword that means it."""
    return glosses.index(
        (translation(shelf, entry)["meaning"], (shelf, entry))
        for shelf in found.shelves
        for entry in shelf.entries
        if entry.headword and entry.gloss
    )


def english_address(letter=""):
    return f"/english/{letter}/" if letter else "/english/"


def english_links(held):
    """A link to each (shelf, entry) that means a word, with the entry's number where two would read the same."""
    alike = Counter((shelf.book.key, entry.headword) for shelf, entry in held)
    return [
        {
            "href": address(entry),
            "word": word(entry),
            "source": book_name(shelf.book) + (f", entry {entry.id}" if alike[shelf.book.key, entry.headword] > 1 else ""),
        }
        for shelf, entry in held
    ]


def english(index, letter=""):
    """The way from English: the letters, and under one of them its words with the Kutchi words for each."""
    words = [{"english": english, "kutchi": english_links(held)} for english, held in index.get(letter, [])]
    counted = f"{len(words) if letter else sum(map(len, index.values())):,}"
    return render(
        "english.html",
        english_address(letter),
        f"{counted} English words"
        + (f" starting with {letter.upper()}" if letter else "")
        + ", each with the Kutchi words for it from printed books.",
        letter=letter.upper(),
        counted=counted,
        letters=[{"href": english_address(each), "name": each.upper()} for each in index],
        words=words,
    )


def readers(books):
    """The models that read the pages, as each book's book.toml names them."""
    named = []
    for book in books:
        tables = tomllib.loads((book.directory / "book.toml").read_text(encoding="utf-8"))["readers"]
        named += [table["model"].removeprefix("openrouter:") for table in tables.values()]
    return list(dict.fromkeys(named))


def translators(books):
    """The models that put the definitions into English, as each book's english.json names them."""
    files = (translations.target(book).read_text(encoding="utf-8") for book in books if not book.in_english)
    return list(dict.fromkeys(json.loads(each)["model"] for each in files))


def about(found, dated):
    held = [shelf.book for shelf in found.shelves]
    models = readers(held)
    makers = Counter(model.split("/")[0] for model in models)
    books = [
        {
            "book": shelf.book,
            "href": book_address(shelf.book),
            "host": urlsplit(shelf.book.source).hostname,
            "share": agreement(shelf)["share"],
            "absent": absent_pages(shelf.book, printed_pages(shelf)),
        }
        for shelf in found.shelves
    ]
    return render(
        "about.html",
        "/about/",
        "Where the words on this site come from, how they were read, what is not checked, whose the text is and how to cite it.",
        shelves=books,
        shares=[f"{each['share']}% of {each['book'].cited_as}'s entries" for each in books],
        models=models,
        model_count=NUMBER_WORDS[len(models)],
        shared=NUMBER_WORDS[max(makers.values())] if max(makers.values()) > 1 else "",
        translators=translators(held),
        example=word(gujarati(found, TRIES[-1])),
        year=dated.year,
    )


def several_types(found):
    """A mark of more than one part that the site has English for throughout, with that English as a data file joins
    it: the most common one."""
    seen = Counter()
    for shelf in found.shelves:
        for shown in shelf.entries:
            parts = kinds(shelf.book, shown)
            if len(parts) > 1 and all(part["english"] for part in parts):
                seen[shown.pos, "; ".join(part["english"] for part in parts)] += 1
    (mark, english), _ = seen.most_common(1)[0]
    return {"mark": mark, "english": english}


def data(found, files, dated):
    """The downloads, as exports.data_files wrote them, and what each field of them holds."""
    return render(
        "data.html",
        "/data/",
        "Every entry as JSON Lines and CSV files, with each field described.",
        files=files,
        keys=[shelf.book.key for shelf in found.shelves],
        owned=[{"name": book_name(shelf.book), "rights": shelf.book.rights} for shelf in found.shelves],
        example=several_types(found),
        dated=f"{dated.day} {dated:%B %Y}",
    )


def missing():
    return render("missing.html", "/404.html", "This address has no page.")


def made_on():
    """The day of the last commit, which the data files are as of."""
    logged = subprocess.run(["git", "log", "-1", "--format=%cs"], cwd=SITE, check=True, capture_output=True, text=True)
    return date.fromisoformat(logged.stdout.strip())


def pages(found, files, dated):
    """Every page of the site as (kind, address, HTML)."""
    yield "home", "/", home(found)
    yield "search", "/search/", search()
    yield "about", "/about/", about(found, dated)
    yield "data", "/data/", data(found, files, dated)
    yield "not found", "/404.html", missing()
    index = english_index(found)
    for each in ("", *index):
        yield "english", english_address(each), english(index, each)
    for shelf in found.shelves:
        yield "book", book_address(shelf.book), book(shelf)
        for name in lettered(shelf):
            yield "letter", letter_address(shelf.book, name), letter(shelf, name)
        for shown in shelf.entries:
            yield "entry", address(shown), entry(found, shelf, shown)
        for number in shelf.book.withdrawn:
            yield "withdrawn", f"/{shelf.book.key}/{number}/", withdrawn(shelf.book, number)
        if shelf.book.page_images:
            for leaf in printed_pages(shelf):
                yield "scan", scan_address(shelf.book, leaf), scan(shelf, leaf)


def write(out, where, page):
    """A page at its address: one that ends in a slash is a directory's index.html, any other is a file."""
    path = out / where.strip("/")
    if where.endswith("/"):
        path /= "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")


def write_image(out, book, leaf):
    target = out / book.key / "scan" / f"{leaf}.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image(book, leaf), target)


def write_assets(out, names=ASSETS):
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copyfile(SITE / name, out / name)


def write_pages(out, found, files):
    """Every page of the site; the count written of each kind."""
    counts = Counter()
    for kind, where, page in pages(found, files, made_on()):
        write(out, where, page)
        counts[kind] += 1
    return counts


def write_images(out, found):
    for shelf in found.shelves:
        if shelf.book.page_images:
            for leaf in printed_pages(shelf):
                write_image(out, shelf.book, leaf)


def main():
    # exports imports this module, so it is imported only once this one is whole.
    import exports

    out = Path(sys.argv[1])
    found = library()
    counts = write_pages(out, found, exports.data_files(found, out))
    write_images(out, found)
    exports.write_rest(found, out)
    write_assets(out)
    for kind, count in counts.items():
        print(f"{kind}: {count:,}")
    print(f"{counts.total():,} pages in {out}")


if __name__ == "__main__":
    main()
