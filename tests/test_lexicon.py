import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from kosh import lexicon
from kosh.books import BOOKS


def book(root, key, rows, publish=True, in_english=False):
    """A book of agreed rows, each (id, headword, definition, meaning)."""
    directory = root / key
    (directory / "pages").mkdir(parents=True)
    page = {"leaf": 1, "entries": []}
    for number, headword, gloss, _ in rows:
        reading = {"headword": headword, "pos": "", "gloss": gloss}
        page["entries"].append({"id": number, "status": "agreed", **reading, "variants": {"reader": reading}})
    (directory / "pages" / "n0001.json").write_text(json.dumps(page), encoding="utf-8")
    english = {str(number): {"meaning": meaning} for number, _, _, meaning in rows}
    (directory / "english.json").write_text(json.dumps({"meanings": english}), encoding="utf-8")
    about = {"author": f"Author of {key}", "title": key, "year": 1900, "rights": "Public domain"}
    held = {"publish": publish, "in_english": in_english, "word_types": {}, "role": "kutchi", "dialect": ""}
    return SimpleNamespace(key=key, directory=directory, repeats={}, **about, **held)


def grouped(books, rulings=()):
    found = lexicon.claims(books)
    groups, refused = lexicon.words(found, lexicon.links(found), rulings)
    return [sorted(lexicon.ref(each) for each in group) for group in groups], refused


class LexiconTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.first = book(self.root, "first", [(1, "પે", "બાપ, પિતા.", "father"), (2, "પે", "પાણી.", "water")])
        self.second = book(self.root, "second", [(1, "પે", "બાપ.", "father")])

    def test_entries_of_two_books_join_and_homonyms_stay_apart(self):
        groups, _ = grouped([self.first, self.second])
        self.assertEqual(groups, [[("first", 1), ("second", 1)], [("first", 2)]])

    def test_a_headword_that_lists_many_words_joins_none(self):
        listed = book(self.root, "list", [(1, "પે, બ, ત્રે, ચાર, પંજ, છ", "બાપ.", "father")])
        groups, _ = grouped([self.first, listed])
        self.assertIn([("list", 1)], groups)

    def test_a_ruling_keeps_two_entries_apart(self):
        groups, refused = grouped([self.first, self.second], [(("first", 1), ("second", 1), "apart")])
        self.assertEqual(len(groups), 3)
        self.assertEqual(refused, [(("first", 1), ("second", 1))])

    def test_a_join_of_two_entries_of_one_book_is_seen(self):
        bridge = book(self.root, "third", [(1, "પે", "બાપ, પાણી.", "father, water")])
        found = lexicon.claims([self.first, bridge])
        groups, _ = lexicon.words(found, lexicon.links(found))
        self.assertEqual([lexicon.bridged(group) for group in groups], [True])

    def test_each_one_word_meaning_of_a_definition_is_an_equivalent(self):
        self.assertEqual(lexicon.equivalents("બાપ. [મોટાભાઇને પણ કહેછે] ઘણું મોટું, પિતા; ૧"), ["બાપ", "પિતા"])

    def test_a_word_type_mark_is_no_equivalent(self):
        marks = {"ન. પૂ": "", "સ્ત્રી": ""}
        self.assertEqual(lexicon.equivalents("માતા, ન. અમૃત", marks), ["માતા", "અમૃત"])
        self.assertEqual(lexicon.equivalents("બૈરી, સ્ત્રી.", marks), ["બૈરી", "સ્ત્રી"])

    def test_an_ending_by_itself_is_no_form(self):
        self.assertEqual(lexicon.forms_of("Pē-thī, -nū̃"), ["Pē-thī"])
        self.assertEqual(lexicon.forms_of("-nū̃"), ["-nū̃"])

    def test_brackets_in_a_cell_give_each_form_printed(self):
        self.assertEqual(lexicon.cell_forms("Bāp(ō)nō"), ["Bāpnō", "Bāpōnō"])
        self.assertEqual(lexicon.cell_forms("Ṭē(ṭrē)"), ["Ṭē", "ṭrē"])
        self.assertEqual(lexicon.cell_forms("Bbakarᵃ, (fem.) bbakiriū̃"), ["Bbakarᵃ", "bbakiriū̃"])

    def test_headwords_joined_by_or_are_two_forms(self):
        self.assertEqual(lexicon.forms_of("ગનુ અથવા ગનો"), ["ગનુ", "ગનો"])

    def test_a_ruling_on_no_entry_stops_the_build(self):
        rulings = [(("first", 1), ("first", 9), "apart")]
        self.assertEqual(lexicon.unheld(rulings, lexicon.claims([self.first])), [("first", 9)])

    def test_a_headword_gives_each_of_its_forms(self):
        self.assertEqual(lexicon.forms_of("પછોટી, અથવા પીછોટી."), ["પછોટી", "પીછોટી"])

    def test_only_a_printed_english_meaning_is_printed(self):
        latin = book(self.root, "latin", [(1, "Pē", "Father", "")], in_english=True)
        english = [form for each in lexicon.claims([latin, self.second]) for form in each.forms if form.language == "en"]
        self.assertEqual([form.basis for form in english], ["printed", "meaning"])

    def test_closeness_is_to_the_nearest_printed_word(self):
        _, found, _ = lexicon.lexicon([self.second])
        self.assertEqual([lexicon.closeness(word, "gu") for word in found], [1.0])
        self.assertEqual([lexicon.closeness(word, "sd") for word in found], [""])

    def test_a_word_is_found_in_each_language_and_script(self):
        _, found, _ = lexicon.lexicon([self.second])
        for query in ("પે", "pe", "બાપ", "bap", "father"):
            with self.subTest(query):
                self.assertEqual(len(lexicon.find(found, query)), 1)
        self.assertEqual(lexicon.find(found, "water"), [])

    def test_a_book_that_may_not_be_published_leaves_no_trace(self):
        hidden = book(self.root, "hidden", [(1, "પે", "બાપ, વડીલ.", "father"), (2, "નર", "પુરુષ.", "man")], publish=False)
        written = []
        for name, books in (("without", [self.first, self.second]), ("with", [self.first, hidden, self.second])):
            chosen, found, _ = lexicon.lexicon(books, published_only=True)
            lexicon.write(found, chosen, self.root / name)
            written.append({path.name: path.read_bytes() for path in (self.root / name).iterdir()})
        self.assertEqual(written[0], written[1])
        self.assertNotIn(b"hidden", b"".join(written[1].values()))


class ColumnTest(unittest.TestCase):
    def setUp(self):
        self.sources, self.found, _ = lexicon.lexicon(BOOKS, published_only=True)

    def test_grierson_rows_take_the_cells_beside_them(self):
        nose = [word for word in lexicon.find(self.found, "Nose") if any(each.book == "grierson" for each in word.claims)]
        languages = {form.language for word in nose for each in word.claims for form in each.forms}
        self.assertEqual(languages, {"kfr", "gu", "sd", "en"})
        self.assertIn("columns", {source.role for source in self.sources})

    def test_a_column_adds_no_support(self):
        for word in self.found:
            self.assertFalse({"grierson-sindhi", "grierson-gujarati"} & lexicon.support(word.claims))


class IdTest(unittest.TestCase):
    def claim(self, name, number):
        return lexicon.Claim(name, number, "agreed", "", (), frozenset(), frozenset())

    def ids(self, groups, recorded):
        return [(word.id, lexicon.ref(word.claims[0])) for word in lexicon.identified(groups, recorded, {"a", "b"})]

    def test_a_recorded_id_stays_and_a_new_word_takes_the_next(self):
        groups = [[self.claim("a", 1)], [self.claim("a", 2)], [self.claim("hidden", 1)]]
        self.assertEqual(self.ids(groups, {("a", 2): 7}), [(7, ("a", 2)), (8, ("a", 1)), (100001, ("hidden", 1))])

    def test_two_words_that_merge_keep_the_lower_id(self):
        groups = [[self.claim("a", 1), self.claim("b", 1)]]
        self.assertEqual(self.ids(groups, {("a", 1): 5, ("b", 1): 3}), [(3, ("a", 1))])

    def test_a_word_that_splits_gives_a_new_id_to_one_part(self):
        groups = [[self.claim("a", 1)], [self.claim("b", 1)]]
        found = lexicon.identified(groups, {("a", 1): 3, ("b", 1): 3}, {"a", "b"})
        self.assertEqual([word.id for word in found], [3, 4])
        with tempfile.TemporaryDirectory() as directory:
            lexicon.write_table(Path(directory) / "words.tsv", lexicon.ID_COLUMNS, [(3, "a", 1), (3, "b", 1)], delimiter="\t")
            lexicon.record(found, {"a", "b"}, Path(directory))
            self.assertEqual(lexicon.recorded_ids(Path(directory)), {("a", 1): 3, ("b", 1): 4})


class CommittedTest(unittest.TestCase):
    def test_every_published_entry_has_the_id_of_its_word_recorded(self):
        published = [each for each in BOOKS if each.publish]
        recorded = lexicon.recorded_ids()
        missing = [lexicon.ref(each) for each in lexicon.claims(published) if lexicon.ref(each) not in recorded]
        self.assertEqual(missing, [], "run uv run python -m kosh.lexicon ids")

    def test_the_rulings_name_published_books_only(self):
        published = {each.key for each in BOOKS if each.publish}
        for first, second, verdict in lexicon.read_rulings([lexicon.LEXICON]):
            self.assertTrue({first[0], second[0]} <= published and verdict in ("same", "apart"))


if __name__ == "__main__":
    unittest.main()
