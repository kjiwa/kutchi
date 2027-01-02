import unicodedata
import unittest

from kosh.latin import headword_spelling, plain, translit

TRANSLIT = {
    "કચ્છી": "kacchī",
    "ગુજરાતી": "gujarātī",
    "અંગ્રેજ": "aṁgrēja",
    "ગ\u0abcા": "g\u0331ā",
    "જ\u0abc": "j\u0331a",
    "ડ\u0abcોલી": "ḍ\u0331ōlī",
    "સૅર સૉ": "sêra sô",
    "રઙ ઇઞ": "raṅa iña",
    "તિઞણું": "tiñaṇuṁ",
    "ભાળ ૧૨, 'ઋ'": "bhāḷa ૧૨, 'r̥'",
    "દુઃખ": "duḥkha",
    "ઐ ઔ ઑ": "ai au ô",
}
PLAIN = {
    "વડો પાટો": "vado pato",
    "વડી ટા": "vadi ta",
    "ચોટોમ": "chotom",
    "તુફી": "tufi",
    "ફેઈ": "fei",
    "ફેઓ": "feo",
    "ટાંમું": "tamu",
    "માટી": "mati",
    "ભા": "bha",
    "ભેણ": "bhen",
    "ખેનર": "khenar",
    "અધા": "adha",
    "અઘી": "aghi",
    "છાત્રીઓ": "chhatrio",
    "ખેણુઈયો": "khenuiyo",
    "સાલ": "sal",
    "ડેમ": "dem",
    "ડેમાણી": "demani",
    "નિમાન": "niman",
    "મૉરો": "moro",
    "સસ": "sas",
    "ડાખો": "dakho",
    "ડામીટા": "damita",
    "નાનાટોપી": "nanatopi",
    "નાની મા": "nani ma",
    "સુમર": "sumar",
    "મોતરો": "motro",
    "ટીંગરો": "tingaro",
    "ધી": "dhi",
    "સિયાંણી": "siyani",
    "ટઉ": "tau",
    "ટાકાઈ": "takai",
    "તાવર": "tavar",
    "પે": "pe",
    "ડ\u0abcોલી": "doli",
    "છોમ": "chhom",
    "રઙ": "rang",
    "સસ-ભા": "sas-bha",
    "સંઢુ": "sandhu",
    "નોં": "no",
    "મત્રઈ": "matrai",
    "પૂત્ર": "putra",
    "સંસાર": "sansar",
    "સિંહ": "sinh",
    "કાંસી": "kansi",
    "આંલા": "anla",
    "શબ્દ": "shabd",
    "વિષ": "vish",
    "ઉપહાર": "uphar",
    "છાંય": "chhany",
    "ટોંર": "tonr",
    "મંત્ર": "mantra",
    "mũhā": "muha",
    "tātā": "tata",
    "kheṇivo": "khenivo",
    "phiphu": "phiphu",
    "mUtər": "mutar",
    "b̄ipa": "bipa",
    "ḍ̄iḍ̄a": "dida",
    "mɔto": "moto",
    "tɨṇam": "tinam",
    "võ": "vo",
    "kəṇḍhi phojəi": "kandhi phojai",
    "mãḍho": "mandho",
    "ma\u0304\u0303ḍho": "mandho",
    "ma\u0303\u0304ḍho": "mandho",
}


class LatinTest(unittest.TestCase):
    def test_translit(self):
        for source, want in TRANSLIT.items():
            with self.subTest(source=source):
                self.assertEqual(translit(source), unicodedata.normalize("NFC", want))

    def test_plain(self):
        for source, want in PLAIN.items():
            with self.subTest(source=source):
                self.assertEqual(plain(source), want)


class HeadwordTest(unittest.TestCase):
    def test_a_headword_in_latin_letters_loses_its_diacritics_and_keeps_its_words(self):
        self.assertEqual(headword_spelling("M\u0101\u1e0d\u016b, m\u0101\u1e5b\u016b"), "madu, maru")


if __name__ == "__main__":
    unittest.main()
