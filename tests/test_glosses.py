import unittest

from tests.test_site import load

CASES = {
    "tall, thin": ["tall", "thin"],
    "to come; to arrive.": ["come", "arrive"],
    "a dog [also written so], the hound (a kind (of) dog)": ["dog", "hound"],
    "water, Water": ["water"],
    "one who has a great deal to say, talkative": ["talkative"],
    "'ba', two": ["ba", "two"],
    "where?": ["where"],
    "Oil-presser (male). ચાકણ, oil-presser's wife.": ["Oil-presser"],
    "comb; ઓળીંધે, you will comb": ["comb"],
    "kites, paper lanterns, etc.": ["kites", "paper lanterns"],
    "crockery etc, and the rest, or cutlery, and, or else": ["crockery", "and", "or else"],
    "to keep an eye, a box of chalk": ["keep an eye", "box of chalk"],
    "": [],
}


class GlossesTest(unittest.TestCase):
    def test_a_meaning_gives_the_english_words_it_can_be_looked_up_by(self):
        glosses = load("glosses")
        for meaning, words in CASES.items():
            with self.subTest(meaning=meaning):
                self.assertEqual(glosses.english_words(meaning), words)

    def test_words_are_filed_by_first_letter_in_order_with_all_that_holds_them(self):
        found = load("glosses").index([("water, Aunt", 1), ("Water", 2)])
        self.assertEqual(found, {"a": [("Aunt", [1])], "w": [("water", [1, 2])]})

    def test_a_capital_is_kept_only_where_the_word_is_never_written_without_one(self):
        found = load("glosses").index([("Bananas", 1), ("ripe bananas", 2), ("Delhi", 3)])
        self.assertEqual([word for words in found.values() for word, _ in words], ["bananas", "Delhi", "ripe bananas"])


if __name__ == "__main__":
    unittest.main()
