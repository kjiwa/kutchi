"""Judging whether two sources' words are the same word: a spelling both can be read in, a shared word of meaning, and
how unlike two spellings are. Also the join of Grierson's Kutchi column to the columns beside it, by item number."""

import re
import unicodedata
from collections import namedtuple

from kosh import books
from kosh.entries import Pages, entries
from kosh.latin import GUJARATI, comparable

ASIDE = re.compile(r"\([^()]*\)")
# Remarks on the form of a word, and words too common to say what one means.
NOT_MEANING = set(
    "a an and are be for from he her him his in is it may of on one or she some that the their them they this to "
    "was who will with you as at by not imp obl kind type".split()
)
# The short vowels Grierson raises above the line, which are hardly said.
RAISED = re.compile("[\u1d43\u1d49\u2071\u1d58]")
# Dotted r, the flap, is written with the letter for the retroflex d in Gujarati script.
FLAP = ("r\u0323", "d\u0323")
GUJARATI_WORD = re.compile(r"[\u0a80-\u0aff]+")
# Words too common in a definition to say what is defined.
COMMON = set(
    "અને એક એવું એવી એવો જે તે તેમ કે કોઈ કોઇ કરવું કરવી કરવો કરેલ થવું થયેલ થયેલું માટે પણ વગેરે નું ની નો ના માં થી પર હોય જવું ગયેલ ગયેલું આપવું લેવું".split()
)
# A longer word is held by its start, so that its endings do not keep it from itself.
STEM = 4

Held = namedtuple("Held", "book entry meaning")
# One cell of a column; `entry` is the id of the book's own entry, where the cell is one.
Cell = namedtuple("Cell", "number english text status leaf entry", defaults=(None,))


def key(form, phonemic=True):
    """A spelling in which a Latin source's letters and a book's script can be compared. In phonemic letters, as
    Rohra's are, c is ch and ch is chh; Grierson writes ch and chh as they are said."""
    text = unicodedata.normalize("NFD", RAISED.sub("", ASIDE.sub("", form)).lower()).replace(*FLAP)
    if phonemic and not GUJARATI.search(text):
        text = re.sub(r"c(h?)", lambda found: "chh" if found.group(1) else "ch", text)
    return re.sub(r"[\s\-~?!.]", "", comparable(unicodedata.normalize("NFC", text)))


def keys(headword):
    """The key of each form of a headword; a colon or a comma joins two."""
    return {key(form) for form in re.split("[:,]", headword) if key(form)}


def meaning_words(text):
    """The words that say what is meant. Where a meaning has only common words, as "one" or "they", those are it."""
    found = re.findall("[a-z]+", ASIDE.sub(" ", text.lower()))
    stems = [(word, word if word in NOT_MEANING else word.removesuffix("s")) for word in found if len(word) > 1]
    telling = {stem for _, stem in stems if stem not in NOT_MEANING}
    return telling or {stem for _, stem in stems}


def gloss_words(text):
    return {word[:STEM] for word in GUJARATI_WORD.findall(text) if len(word) > 1 and word not in COMMON}


def headwords(entry):
    """Every reader's headword, the one shown first."""
    return list(dict.fromkeys([entry.headword, *(headword for headword, _, _ in entry.others)]))


def by_key(held):
    index = {}
    for each in held:
        for found in {found for headword in headwords(each.entry) for found in keys(headword)}:
            index.setdefault(found, []).append(each)
    return index


def distance(left, right):
    """Letters to add, drop or change to turn one spelling into the other."""
    previous = list(range(len(right) + 1))
    for row, a in enumerate(left, 1):
        current = [row]
        for column, b in enumerate(right, 1):
            current.append(min(previous[column] + 1, current[-1] + 1, previous[column - 1] + (a != b)))
        previous = current
    return previous[-1]


def apart(left, right):
    """How unlike two spellings are: the letters to change, as a share of the longer one."""
    return distance(left, right) / max(len(left), len(right))


def side_of(to_gujarati, to_sindhi, cut):
    """The neighbour a word is spelled like: the nearer one, unless it is further than the cut from both."""
    if min(to_gujarati, to_sindhi) > cut:
        return "neither"
    if to_gujarati == to_sindhi:
        return "either"
    return "gujarati" if to_gujarati < to_sindhi else "sindhi"


def gloss_key(text):
    return re.sub(r"[^a-z]", "", text.lower())


def column(directory):
    return entries(Pages(directory.name, directory, {}))


def numbered(directory):
    """A column whose readers kept each item's number, by number."""
    found = {}
    for each in column(directory):
        head = re.match(r"\s*(\d+)\.\s*(.*)", each.gloss)
        if head:
            found[int(head[1])] = Cell(int(head[1]), head[2], each.headword, each.status, each.leaf)
    return found


def kutchi(sindhi):
    """Kutchi faces Sindhi a leaf on and carries no numbers, so each row takes the number of the meaning it faces."""
    facing = {(cell.leaf + 1, gloss_key(cell.english)): cell.number for cell in sindhi.values()}
    found = {}
    for each in column(books.book("grierson").directory):
        number = facing.get((each.leaf, gloss_key(each.gloss)))
        if number:
            found[number] = Cell(number, each.gloss, each.headword, each.status, each.leaf, each.id)
    return found
