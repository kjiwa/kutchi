"""One word list from every book: the entries judged the same word, with what each gives for it.

uv run python -m kosh.lexicon build OUT [--published]
uv run python -m kosh.lexicon find WORD [--published]
uv run python -m kosh.lexicon ids
"""

import argparse
import csv
import re
import shutil
import sys
import textwrap
from collections import defaultdict, namedtuple
from itertools import combinations
from pathlib import Path

from kosh import wordtypes
from kosh.books import BOOKS, COLUMNS, ROOT
from kosh.english import meanings
from kosh.entries import entries
from kosh.latin import GUJARATI, headword_spelling
from kosh.match import GUJARATI_WORD, apart, gloss_words, headwords, key, kutchi, meaning_words, numbered

# The word ids and the rulings kept by hand. Rulings that name a book that may not be published are kept with it.
LEXICON = ROOT / "lexicon"
PRIVATE_LEXICON = ROOT.parent / "kutchi-private" / "lexicon"
# A word no published book has is numbered from here, so that it takes no id from one that has.
UNPUBLISHED = 100000
ID_COLUMNS = ("word_id", "book", "entry")

Form = namedtuple("Form", "language script text basis")
# One entry of one book; `keys` and `senses` are what it is matched on.
Claim = namedtuple("Claim", "book entry status pos forms keys senses")
Word = namedtuple("Word", "id claims")

# Punctuation, and the words for "or" and "that is", between the forms of a headword.
BETWEEN_FORMS = re.compile(r"[:,;]|(?<!\S)(?:or|અથવા|યાને)(?!\S)")
ASIDES = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
BETWEEN_MEANINGS = re.compile("[,;.]")
# A letter in brackets on a word, and a longer run of letters there.
ENDING = re.compile(r"(?<=\S)\((\w)\)")
ADDED_WORD = re.compile(r"(?<=\S)\(([^()\s.]{2,})\)")
# A headword of more forms than this lists different words, as the numbers from one to ten, and is joined to none.
MOST_FORMS = 5


def ref(claim):
    return (claim.book, claim.entry)


def forms_of(headword):
    """The forms a headword gives. An ending printed by itself, as -thī, is not one where a word stands with it."""
    parts = [part for part in (part.strip(" .") for part in BETWEEN_FORMS.split(headword)) if part]
    return [part for part in parts if not part.startswith("-")] or parts


def cell_forms(text):
    """The forms a column's cell gives: a letter in brackets on a word is one it may end in, more letters there are
    another word, and a remark in brackets apart from a word is left out."""
    text = ADDED_WORD.sub(r", \1", text)
    both = (ENDING.sub("", text), ENDING.sub(r"\1", text))
    return list(dict.fromkeys(form for each in both for form in forms_of(ASIDES.sub("", each))))


def spelled(form):
    """The key of a form. No book of the word list yet writes phonemic letters."""
    return key(form, phonemic=False)


def without_marks(definition, word_types):
    """A definition without the word-type mark that opens a sense, as ન. in "માતા, ન. અમૃત". A mark that nothing follows
    is a word of the definition."""
    marks = {part for mark in word_types for part in GUJARATI_WORD.findall(mark)}
    if not marks:
        return definition
    longest_first = "|".join(sorted(marks, key=len, reverse=True))
    return re.sub(rf"(?<![\u0a80-\u0aff])(?:{longest_first})\.\s*(?=[^\s.,;])", "", definition)


def equivalents(definition, word_types=()):
    """The Gujarati words a definition gives as the whole of a meaning."""
    plain = without_marks(ASIDES.sub("", definition), word_types)
    parts = (part.strip(" .:!?\"'-") for part in BETWEEN_MEANINGS.split(plain))
    return [part for part in dict.fromkeys(parts) if GUJARATI_WORD.fullmatch(part) and not part.isdigit()]


def script(text):
    return "Gujr" if GUJARATI.search(text) else "Latn"


def claim(book, entry, english):
    meaning = entry.gloss if book.in_english else english.get(str(entry.id), {}).get("meaning", "")
    gujarati = "" if book.in_english else entry.gloss
    forms = [Form("kfr", script(each), each, "printed") for each in forms_of(entry.headword)]
    forms += [Form("gu", "Gujr", each, "printed") for each in equivalents(gujarati, book.word_types)]
    if meaning:
        forms.append(Form("en", "Latn", meaning, "printed" if book.in_english else "meaning"))
    keys = {spelled(form) for headword in headwords(entry) for form in forms_of(headword)} - {""}
    pos = wordtypes.word_type(book, entry.pos) if entry.pos else ()
    kinds = ", ".join(english_kind for _, english_kind in pos if english_kind)
    senses = meaning_words(meaning) | gloss_words(gujarati)
    return Claim(book.key, entry.id, entry.status, kinds, tuple(forms), frozenset(keys), frozenset(senses))


def claims(books):
    found = []
    for book in books:
        english = {} if book.in_english else meanings(book)
        found += [claim(book, entry, english) for entry in entries(book)]
    return found


def column_claims(columns, all_claims):
    """A claim for each cell of the columns beside Grierson's Kutchi one, paired by number with the claim of the row it
    faces. Kutchi carries no numbers and faces Sindhi, so the Sindhi column numbers it."""
    beside = [column for column in columns if column.of == "grierson"]
    sindhi = next((column for column in beside if column.language == "sd"), None)
    if not sindhi:
        return [], []
    rows = {number: cell.entry for number, cell in kutchi(numbered(sindhi.directory)).items()}
    number_of = {ref(each): number for number, each in enumerate(all_claims)}
    found, pairs = [], []
    for column in beside:
        for number, cell in sorted(numbered(column.directory).items()):
            parent = number_of.get((column.of, rows.get(number)))
            if parent is None:
                continue
            forms = tuple(Form(column.language, script(each), each, "printed") for each in cell_forms(cell.text))
            pairs.append((parent, len(all_claims) + len(found)))
            found.append(Claim(column.key, number, cell.status, "", forms, frozenset(), frozenset()))
    return found, pairs


def support(all_claims):
    """The books that give a word in Kutchi."""
    return {each.book for each in all_claims if each.keys}


def links(all_claims):
    """Pairs of claims from two books with a spelling and a word of meaning in common. Entries of one book are homonyms
    until a ruling or another book's entry says otherwise."""
    spelled = defaultdict(list)
    for number, each in enumerate(all_claims):
        if sum(form.language == "kfr" for form in each.forms) > MOST_FORMS:
            continue
        for found in each.keys:
            spelled[found].append(number)
    pairs = set()
    for group in spelled.values():
        for a, b in combinations(group, 2):
            first, second = all_claims[a], all_claims[b]
            if first.book != second.book and first.senses & second.senses:
                pairs.add((a, b))
    return sorted(pairs)


def words(all_claims, pairs, rulings=()):
    """The claims in groups, one a word, and the joins that a ruling refused. `rulings` are (ref, ref, "same"|"apart")."""
    number_of = {ref(each): number for number, each in enumerate(all_claims)}
    held = [(number_of[a], number_of[b], verdict) for a, b, verdict in rulings if a in number_of and b in number_of]
    apart_pairs = [(a, b) for a, b, verdict in held if verdict == "apart"]
    parent = list(range(len(all_claims)))

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    refused = []
    for a, b in [(a, b) for a, b, verdict in held if verdict == "same"] + pairs:
        joined = {root(a), root(b)}
        if len(joined) == 2 and any({root(x), root(y)} == joined for x, y in apart_pairs):
            refused.append((ref(all_claims[a]), ref(all_claims[b])))
        else:
            parent[root(a)] = root(b)
    groups = defaultdict(list)
    for number, each in enumerate(all_claims):
        groups[root(number)].append(each)
    return sorted(groups.values(), key=lambda group: number_of[ref(group[0])]), refused


def bridged(group):
    """Whether a word holds two entries of one book, which another book's entry has joined."""
    return len(support(group)) < sum(bool(each.keys) for each in group)


def identified(groups, recorded, published):
    """Each group as a word with its id: the lowest one recorded for its claims that no other word has, else the next.
    `published` are the keys of the books whose words may be given a recorded id."""

    def held_ids(group):
        return {recorded[ref(each)] for each in group if ref(each) in recorded}

    def choice(group):
        # A group with one recorded id takes it before a group that could take another.
        ids = held_ids(group)
        return (len(ids) or UNPUBLISHED, min(ids, default=0))

    taken, found = set(), []
    last, unpublished = max(recorded.values(), default=0), UNPUBLISHED
    for group in sorted(groups, key=choice):
        held = held_ids(group) - taken
        if held:
            number = min(held)
        elif any(each.book in published for each in group):
            last = number = last + 1
        else:
            unpublished = number = unpublished + 1
        taken.add(number)
        found.append(Word(number, tuple(group)))
    return sorted(found)


def table(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def recorded_ids(directory=LEXICON):
    return {(row["book"], int(row["entry"])): int(row["word_id"]) for row in table(directory / "words.tsv")}


def read_rulings(directories):
    found = [
        ((row["book"], int(row["entry"])), (row["other_book"], int(row["other_entry"])), row["ruling"])
        for directory in directories
        for row in table(directory / "rulings.tsv")
    ]
    for each in found:
        if each[2] not in ("same", "apart"):
            raise SystemExit(f"a ruling is same or apart: {each}")
    return found


def unheld(rulings, all_claims):
    """The entries the rulings name that no book has."""
    held = {ref(each) for each in all_claims}
    return sorted({entry for first, second, _ in rulings for entry in (first, second)} - held)


def lexicon(books, published_only=False, columns=COLUMNS):
    """The sources the word list is read from, its words, and the joins refused."""
    chosen = [book for book in books if book.publish] if published_only else list(books)
    keys = {book.key for book in chosen}
    beside = [column for column in columns if column.of in keys and (column.publish or not published_only)]
    rulings = read_rulings([LEXICON] if published_only else [LEXICON, PRIVATE_LEXICON])
    found = claims(chosen)
    faced, facing = column_claims(beside, found)
    pairs = links(found) + facing
    found += faced
    if missing := unheld(rulings, found):
        raise SystemExit(f"rulings name entries that no book has: {missing}")
    groups, refused = words(found, pairs, rulings)
    return chosen + beside, identified(groups, recorded_ids(), {book.key for book in books if book.publish}), refused


def closeness(word, language):
    """How unlike the word's nearest printed forms in Kutchi and in a language are, from 0 for the same spelling."""
    printed = [form for each in word.claims for form in each.forms if form.basis == "printed"]
    kutchi, other = ({spelled(form.text) for form in printed if form.language == each} - {""} for each in ("kfr", language))
    return round(min(apart(a, b) for a in kutchi for b in other), 3) if kutchi and other else ""


def form_rows(word):
    """The word's rows of forms.csv: every claim, and the Latin spelling made of each one in Gujarati script."""
    for each in word.claims:
        for form in each.forms:
            yield (word.id, *form, each.book, each.entry, each.status)
            if form.script == "Gujr":
                latin = headword_spelling(form.text)
                yield (word.id, form.language, "Latn", latin, "generated", each.book, each.entry, each.status)


def write_table(path, columns, rows, delimiter=","):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def write(found, books, out):
    out.mkdir(parents=True, exist_ok=True)
    write_table(
        out / "sources.csv",
        ("id", "citation", "year", "role", "dialect", "rights"),
        [(book.key, f"{book.author}, {book.title}", book.year, book.role, book.dialect, book.rights) for book in books],
    )
    write_table(
        out / "words.csv",
        ("word_id", "pos", "gujarati_distance", "sindhi_distance"),
        [
            (word.id, next((each.pos for each in word.claims if each.pos), ""), closeness(word, "gu"), closeness(word, "sd"))
            for word in found
        ],
    )
    write_table(
        out / "forms.csv",
        ("word_id", "language", "script", "form", "basis", "source", "entry", "status"),
        [row for word in found for row in form_rows(word)],
    )


def gives(form, wanted, senses):
    """Whether a form is what was asked for: by its spelling, or in English by its words."""
    if form.language == "en":
        return bool(senses) and senses <= meaning_words(form.text)
    return spelled(form.text) == wanted


def find(found, query):
    wanted, senses = spelled(query), meaning_words(query)
    return [word for word in found if wanted and any(gives(form, wanted, senses) for each in word.claims for form in each.forms)]


def shown(word, width):
    """A word as `find` prints it: each form once, with the entries that give it."""
    sources = defaultdict(list)
    for each in word.claims:
        for form in each.forms:
            marked = " (disputed)" if each.status == "disputed" else ""
            sources[form].append(f"{each.book} {each.entry}{marked}")
    out = [f"word {word.id}"]
    for form, given in sorted(sources.items(), key=lambda item: ("kfr gu sd en".split().index(item[0].language), item[0])):
        latin = f" [{headword_spelling(form.text)}]" if form.script == "Gujr" else ""
        basis = "" if form.basis == "printed" else f" ({form.basis})"
        line = f"{form.language:3} {form.text}{latin}{basis}: {', '.join(given)}"
        out += textwrap.wrap(line, width, initial_indent="  ", subsequent_indent="      ")
    return "\n".join(out)


def record(found, published, directory=LEXICON):
    """Write the id of every published entry's word. An entry keeps the id it was first given, which is how an id that
    two words have since merged under still leads to the word, unless another word now has that id."""
    recorded = recorded_ids(directory)
    assigned = {word.id for word in found}
    for word in found:
        for each in word.claims:
            held = recorded.get(ref(each))
            if each.book in published and (held is None or (held != word.id and held in assigned)):
                recorded[ref(each)] = word.id
    directory.mkdir(exist_ok=True)
    rows = sorted((number, *entry) for entry, number in recorded.items())
    write_table(directory / "words.tsv", ID_COLUMNS, rows, delimiter="\t")


def report_joins(found, refused):
    for word in found:
        if bridged(word.claims):
            held = ", ".join(f"{each.book} {each.entry}" for each in word.claims)
            print(f"word {word.id} holds two entries of one book: {held}", file=sys.stderr)
    for a, b in refused:
        print(f"not joined, by a ruling: {a[0]} {a[1]} and {b[0]} {b[1]}", file=sys.stderr)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("out", type=Path)
    lookup = commands.add_parser("find")
    lookup.add_argument("word")
    for each in (build, lookup):
        each.add_argument("--published", action="store_true", help="from the books that may be published")
    commands.add_parser("ids")
    return parser.parse_args()


def main():
    args = arguments()
    if args.command == "ids":
        _, found, _ = lexicon(BOOKS, published_only=True)
        record(found, {book.key for book in BOOKS if book.publish})
        return
    books, found, refused = lexicon(BOOKS, args.published)
    if args.command == "find":
        width = shutil.get_terminal_size().columns
        print("\n".join(shown(word, width) for word in find(found, args.word)) or "not found")
        return
    write(found, books, args.out)
    report_joins(found, refused)
    shared = sum(len(support(word.claims)) > 1 for word in found)
    print(f"{len(found)} words from {len(books)} sources; {shared} in two or more books")


if __name__ == "__main__":
    main()
