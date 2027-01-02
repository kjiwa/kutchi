"""A part-of-speech mark in English by the book's table of word types."""

import re

WORD = re.compile(r"[\u0a80-\u0aff]+")


def word_type(book, pos):
    """(mark, English) pairs: the whole mark where the table has it, else its parts. English is None where the table
    has no such mark."""
    known = book.word_types
    parts = WORD.findall(pos)
    whole = ". ".join(parts)
    if whole in known:
        return ((whole, known[whole]),)
    if not any(part in known for part in parts):
        return ((pos, None),)
    return tuple((f"{part}.", known.get(part)) for part in parts)
