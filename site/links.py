"""Every root-relative link of the built pages resolves to a file, and its fragment to an id there.

uv run python site/links.py site/_site
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        self.found += [value for name, value in attrs if name in ("href", "src") and value and value.startswith("/")]
        self.ids |= {value for name, value in attrs if name == "id"}


def parsed(path):
    page = Links()
    page.feed(path.read_text(encoding="utf-8"))
    return page


def resolves(out, link):
    address, _, fragment = link.partition("#")
    where = unquote(address.split("?")[0])
    target = out / where.lstrip("/")
    if where.endswith("/"):
        target /= "index.html"
    return target.is_file() and (not fragment or fragment in parsed(target).ids)


def broken(out):
    """(page, link) for each link that leads to no file."""
    known = {}
    for path in sorted(out.rglob("*.html")):
        for link in parsed(path).found:
            if link not in known:
                known[link] = resolves(out, link)
            if not known[link]:
                yield path.relative_to(out).as_posix(), link


def main():
    found = list(broken(Path(sys.argv[1])))
    for page, link in found:
        print(f"{page}: {link}")
    print(f"{len(found)} broken links")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
