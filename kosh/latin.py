"""Gujarati script to Latin letters: ISO 15919 by table, every inherent a kept, and a plain spelling without diacritics.

A word already in Latin letters keeps its source's spelling and only loses its diacritics, its capitals and its phonetic
vowel letters.
"""

import re
import unicodedata

from kosh.entries import DIGITS

INDEPENDENT_VOWELS = dict(zip("અઆઇઈઉઊઋઍએઐઑઓઔ", "a ā i ī u ū r̥ ê ē ai ô ō au".split(), strict=True))
SIGNS = dict(zip("ાિીુૂૃૄૅેૈૉોૌ", "ā i ī u ū r̥ r̥̄ ê ē ai ô ō au".split(), strict=True))
CONSONANTS = dict(
    zip(
        "કખગઘઙચછજઝઞટઠડઢણતથદધનપફબભમયરલળવશષસહ",
        "k kh g gh ṅ c ch j jh ñ ṭ ṭh ḍ ḍh ṇ t th d dh n p ph b bh m y r l ḷ v ś ṣ s h".split(),
        strict=True,
    )
)
MARKS = {"\u0a81": "m\u0310", "\u0a82": "ṁ", "\u0a83": "ḥ"}
NUKTA = "\u0abc"
VIRAMA = "\u0acd"
# The book's under-dot has no ISO 15919 letter; a line below the letter stands for it.
UNDERLINE = "\u0331"


def translit(text):
    out = []
    bare = False  # a consonant still owed its inherent a
    for char in unicodedata.normalize("NFC", text):
        if char == NUKTA:
            out.append(UNDERLINE)
            continue
        if bare and char not in SIGNS and char != VIRAMA:
            out.append("a")
        bare = char in CONSONANTS
        if char != VIRAMA:
            out.append(CONSONANTS.get(char) or SIGNS.get(char) or INDEPENDENT_VOWELS.get(char) or MARKS.get(char) or char)
    if bare:
        out.append("a")
    return unicodedata.normalize("NFC", "".join(out))


GUJARATI = re.compile(r"[\u0a80-\u0aff]")
ANUSVARA = "ṁ"
CANDRABINDU = "m\u0310"
LABIALS = "pbm"
STOPS = "kgcjṭḍtdpb"
# Script text writes the anusvara before any consonant but a nasal; a Latin source's spelling keeps it for stops alone.
NOT_NASAL = "".join(sorted({letter[0] for letter in CONSONANTS.values()} - set("ṅñṇnm")))
VOWELS = "aāiīuūeēêoōô"
# An anusvara still in a word is the nasal of the vowel before it, and no consonant.
CONSONANT = f"[^{VOWELS}{ANUSVARA}]"
FINAL_CLUSTER = re.compile(f"{CONSONANT}[ryvl]a$")
MEDIAL_A = re.compile(f"(?<=[{VOWELS}][^{VOWELS}])a(?=[^{VOWELS}][{VOWELS}])")
LETTERS = {"ṅ": "ng", "ñ": "ny", "r̥": "ru", "ḥ": "h", "ś": "sh", "ṣ": "sh"}
# Vowel letters of the two theses' transcriptions; a capital there is a short vowel.
PHONETIC = str.maketrans({"ə": "a", "ә": "a", "ɔ": "o", "ɨ": "i", "ɛ": "e"})
# A vowel the theses write under a tilde is nasal, as one under an anusvara is.
OTHER_MARKS = "[\u0300-\u0302\u0304-\u036f]*"
NASAL_VOWEL = re.compile(f"([aeiouəɔɨɛ]{OTHER_MARKS})\u0303({OTHER_MARKS})", re.IGNORECASE)


def nasal(word, before, later=""):
    """The anusvara as n or m before the letters of `before`; it stays before those of `later`, to be written afterwards.
    A nasal vowel elsewhere is not marked."""
    out = []
    for index, char in enumerate(word):
        following = word[index + 1] if index + 1 < len(word) else ""
        if char != ANUSVARA:
            out.append(char)
        elif following and following in before:
            out.append("m" if following in LABIALS else "n")
        elif following and following in later:
            out.append(char)
    return "".join(out)


def drop_inherent_a(word):
    """The unwritten a that Gujarati does not say: at the end of a word, and between single consonants inside one.

    A final a stays after a cluster that ends in r, y, v or l, which cannot close a word without it: putra.
    """
    if word.endswith("a") and any(vowel in word[:-1] for vowel in VOWELS) and not FINAL_CLUSTER.search(word):
        word = word[:-1]
    return MEDIAL_A.sub("", word)


def strip_marks(text):
    return "".join(char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char))


def from_latin(text):
    marked = NASAL_VOWEL.sub(rf"\1\2{ANUSVARA}", unicodedata.normalize("NFD", text))
    return strip_marks(nasal(marked, STOPS)).lower().translate(PHONETIC)


def from_iso(word):
    # A nasal vowel before s, h, y, r, l or v is written n only once the unwritten a is dropped: its n makes no cluster
    # that would keep a final a.
    word = nasal(word.replace(CANDRABINDU, ""), STOPS, later=NOT_NASAL)
    # ફ is one consonant, so it becomes f before the unwritten a is looked for between single consonants.
    word = drop_inherent_a(word.replace("ph", "f")).replace(ANUSVARA, "n")
    for letter, plain_letter in LETTERS.items():
        word = word.replace(letter, plain_letter)
    return strip_marks(word)


def comparable(text):
    """A spelling in which two sources' words can be compared: no diacritics, lower case, ચ as ch, and ફ and ph as f
    in every language, since Gujarati script writes both sounds with the one letter."""
    if not GUJARATI.search(text):
        return from_latin(text).replace("ph", "f")
    text = re.sub(r"[^\s\-\u2013]+", lambda part: from_iso(part.group()), translit(text))
    return from_latin(re.sub(r"c(h?)", lambda match: "chh" if match.group(1) else "ch", text))


def plain(text):
    """The spelling the post prints. A word already in Latin letters keeps its source's spelling."""
    return comparable(text) if GUJARATI.search(text) else from_latin(text)


SCRIPT = re.compile(r"[\u0a80-\u0aff]+")


def headword_spelling(headword):
    """A headword in its plain spelling, whether its book prints it in Gujarati script or in Latin letters."""
    return spelled(headword) if SCRIPT.search(headword) else from_latin(headword)


def spelled(text):
    """Running text with each stretch of Gujarati script in its plain spelling and its digits as Western ones."""
    return SCRIPT.sub(lambda run: plain(run[0]), text).translate(DIGITS)


def exact(text):
    """Running text with each stretch of Gujarati script letter for letter in ISO 15919, its digits as Western ones."""
    return SCRIPT.sub(lambda run: translit(run[0]), text).translate(DIGITS)
