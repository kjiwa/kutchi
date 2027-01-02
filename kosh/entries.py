"""The transcribed books as a reader meets them: every entry, in one of the readings its readers gave."""

import json
import unicodedata
from collections import Counter, namedtuple

FIELDS = ("headword", "pos", "gloss")
DIGITS = str.maketrans("૦૧૨૩૪૫૬૭૮૯", "0123456789")

Entry = namedtuple("Entry", "book id leaf number printed_page status headword pos gloss others asked answered")
# What `entries` reads of a book, for pages that are not one of the books.
Pages = namedtuple("Pages", "key directory repeats")


def tidy(text):
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def reading(variant):
    return tuple(tidy(variant.get(field)) for field in FIELDS)


def given(row):
    """The row as each reader who found it read it."""
    return [reading(variant) for variant in row["variants"].values() if variant]


def letters(text):
    """A reading without its spacing and punctuation, which readers differ on without differing on the word."""
    return "".join(char for char in text if unicodedata.category(char)[0] in "LMN")


def shown(readings):
    """The one reading that gives the most fields as most readers did, the first reader's on a tie. A reading is taken
    whole: fields picked one by one can make an entry that no reader saw on the page."""
    most = [Counter(letters(value) for value in values).most_common(1)[0][0] for values in zip(*readings, strict=True)]
    return max(readings, key=lambda each: sum(letters(value) == common for value, common in zip(each, most, strict=True)))


def continues(row):
    """Whether the row is the end of the entry before it, run on from the page before: it has no headword and no mark, as
    the page holds it if it is agreed and as every reader who found it gave it if not."""
    readings = [reading(row)] if row["status"] == "agreed" else given(row)
    return not any(headword or pos for headword, pos, _ in readings)


def printed_page(page):
    return (page.get("printed_page") or "").translate(DIGITS)


def next_after(book, held, page):
    """Whether a page is the one printed next after an entry's: only repeats lie between the two leaves, and the printed
    number, where both pages have one, is the next."""
    printed = (held.printed_page, printed_page(page))
    successive = not all(printed) or int(printed[1]) == int(printed[0]) + 1
    return successive and all(leaf in book.repeats for leaf in range(held.leaf + 1, page["leaf"]))


def entry(book, page, number, row):
    """A row as an entry. An agreed row is shown as the page holds it, which is where a person settles one."""
    readings = given(row)
    chosen = reading(row) if row["status"] == "agreed" else shown(readings)
    others = tuple(dict.fromkeys(each for each in readings if each != chosen))
    place = (book.key, row.get("id"), page["leaf"], number, printed_page(page))
    return Entry(*place, row["status"], *chosen, others, len(row["variants"]), len(readings))


def run_on(start, rest):
    """A definition with the lines that finish it. A hyphen that ends a page divides one word between the two."""
    return start[:-1] + rest if start.endswith("-") and rest else tidy(f"{start} {rest}")


def joined(first, rest):
    """An entry with the lines that finish it on the next page. A reader who gave no such lines has no say in them."""
    status = "agreed" if first.status == rest.status == "agreed" else "disputed"
    others = [(headword, pos, run_on(gloss, rest.gloss)) for headword, pos, gloss in first.others]
    others += [(first.headword, first.pos, run_on(first.gloss, gloss)) for _, _, gloss in rest.others]
    return first._replace(
        status=status,
        gloss=run_on(first.gloss, rest.gloss),
        others=tuple(dict.fromkeys(others)),
        answered=min(first.answered, rest.answered),
    )


def entries(book):
    """Every entry of a book in page order, without the leaves that repeat another. `others` holds the readings that
    differ from the one shown; `asked` and `answered` count the readers of the page and those of them who found the
    entry. An entry stays in hand until the row after it is read, which may be the rest of it."""
    held = None
    for path in sorted((book.directory / "pages").glob("n*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        if page["leaf"] in book.repeats:
            continue
        for number, row in enumerate(page["entries"], 1):
            found = entry(book, page, number, row)
            if held and number == 1 and continues(row) and next_after(book, held, page):
                held = joined(held, found)
                continue
            if held:
                yield held
            held = found
    if held:
        yield held
