import hashlib
import unittest

from kosh.books import BOOKS


def repeated(book):
    """Each leaf whose image is an earlier leaf's, byte for byte, with that leaf."""
    first, found = {}, {}
    for path in sorted((book.directory / "images").glob("n*.jpg")):
        leaf = int(path.stem[1:])
        earlier = first.setdefault(hashlib.sha256(path.read_bytes()).digest(), leaf)
        if earlier != leaf:
            found[leaf] = earlier
    return found


class ImagesTest(unittest.TestCase):
    def test_repeats_names_every_repeated_image(self):
        for book in BOOKS:
            if not (book.directory / "images").is_dir():
                continue
            with self.subTest(book=book.key):
                self.assertEqual(repeated(book), book.repeats)


if __name__ == "__main__":
    unittest.main()
