"""The English words of the entries' meanings, by which a reader goes from English to Kutchi."""

import re

# A remark in brackets, innermost first.
ASIDE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
PHRASE = re.compile(r"[A-Za-z][A-Za-z' -]*")
ARTICLE = re.compile(r"^(?:(?:to|a|an|the) )+", re.IGNORECASE)
# A longer part of a meaning is an explanation, which nobody looks a word up by.
MOST_WORDS = 3
# A stretch that quotes Gujarati script glosses that word, often another form, and not the headword.
STRETCH = re.compile(r"[.;!?]")
GUJARATI = re.compile(r"[\u0a80-\u0aff]")
TRAILING = re.compile(r"\s+etc$", re.IGNORECASE)
# What the translator wrote around the words: the end of a list, and a grammar label.
NO_WORD = {"etc", "noun"}


def listed(part):
    """A part of a meaning as a word to look up by; empty where it is none."""
    word = TRAILING.sub("", ARTICLE.sub("", " ".join(part.split()).strip(" '\"")))
    if not PHRASE.fullmatch(word) or len(word.split()) > MOST_WORDS or word.casefold() in NO_WORD:
        return ""
    tail = word.casefold().startswith(("and ", "or ")) and word.casefold() != "or else"
    return "" if tail else word


def english_words(meaning):
    """The parts of a meaning that are short enough to look up by, each once."""
    asides = 1
    while asides:
        meaning, asides = ASIDE.subn("", meaning)
    found = {}
    for stretch in STRETCH.split(meaning):
        if GUJARATI.search(stretch):
            continue
        for word in filter(None, map(listed, stretch.split(","))):
            found.setdefault(word.casefold(), word)
    return list(found.values())


def shown(spellings, plain):
    """The spelling a word is listed in: without a capital, where its first word is written without one somewhere."""
    word = max(spellings)
    first = word.split()[0]
    return word[0].lower() + word[1:] if first.istitle() and first.lower() in plain else word


def index(meanings):
    """From (meaning, item) pairs: each letter's words in order, each with the items whose meaning holds it."""
    spellings, held, plain = {}, {}, set()
    for meaning, item in meanings:
        plain.update(token for token in re.findall("[A-Za-z]+", meaning) if token.islower())
        for word in english_words(meaning):
            key = word.casefold()
            spellings.setdefault(key, set()).add(word)
            held.setdefault(key, []).append(item)
    letters = {}
    for key in sorted(held):
        letters.setdefault(key[0], []).append((shown(spellings[key], plain), held[key]))
    return letters
