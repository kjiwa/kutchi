"""What the site holds besides its pages: the data files, the search index, the sitemap, the host's files and the icon."""

import csv
import json

import build
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from kosh import wordtypes
from kosh.latin import exact, headword_spelling

FIELDS = (
    "book",
    "id",
    "address",
    "headword",
    "headword_latin",
    "headword_iso",
    "mark",
    "word_type",
    "definition",
    "english",
    "unrecognised",
    "printed_page",
    "scan",
    "agreed",
)
DOMAIN = "kutchi.org"
FONT = build.SITE.parent / "fonts" / "Rasa.ttf"
# The favicon's letter, and the empty space around it as a share of the letter's larger side.
LETTER = "\u0a95"
MARGIN = 0.2


def record(shelf, entry):
    """An entry as a data file gives it: FIELDS in order, then the other readings."""
    found = build.translation(shelf, entry)
    kinds = wordtypes.word_type(shelf.book, entry.pos) if entry.pos else ()
    values = (
        entry.book,
        entry.id,
        build.ORIGIN + build.address(entry),
        entry.headword,
        headword_spelling(entry.headword),
        "" if shelf.book.in_english else exact(entry.headword),
        entry.pos,
        "; ".join(english for _, english in kinds if english),
        entry.gloss,
        found["meaning"].strip() if found else "",
        found["unrecognised"] if found else [],
        entry.printed_page,
        entry.leaf,
        entry.status == "agreed",
    )
    others = [{"headword": headword, "mark": mark, "definition": gloss} for headword, mark, gloss in build.differing(entry)]
    return {**dict(zip(FIELDS, values, strict=True)), "other_readings": others}


def write_json_lines(path, records):
    path.write_text("".join(json.dumps(each, ensure_ascii=False) + "\n" for each in records), encoding="utf-8")


def cell(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return "; ".join(value) if isinstance(value, list) else value


def write_csv(path, records):
    with path.open("w", encoding="utf-8", newline="") as file:
        written = csv.writer(file, lineterminator="\n")
        written.writerow(FIELDS)
        written.writerows([cell(each[field]) for field in FIELDS] for each in records)


def size(path):
    held = path.stat().st_size
    return f"{held / 1e6:.1f} MB" if held >= 1e6 else f"{held / 1e3:.0f} KB"


def data_files(found, out):
    """Each book's data files under data/; what the data page says of them."""
    (out / "data").mkdir(parents=True, exist_ok=True)
    books = []
    for shelf in found.shelves:
        records = [record(shelf, entry) for entry in shelf.entries]
        files = []
        for kind, suffix, write in (("JSON Lines", "jsonl", write_json_lines), ("CSV", "csv", write_csv)):
            path = out / "data" / f"{shelf.book.key}.{suffix}"
            write(path, records)
            files.append({"kind": kind, "href": f"/data/{path.name}", "size": size(path)})
        books.append({"name": build.book_name(shelf.book), "count": f"{len(records):,}", "files": files})
    return books


def indexed(shelf, entry):
    """An entry's meaning as the search index holds it: a string, or the stretches where it quotes Gujarati script."""
    found = build.meaning(shelf, entry)
    if not found:
        return ""
    stretches = found["text"]
    return stretches if any(script for script, _ in stretches) else build.prose(stretches)


def search_index(found, out):
    index = {
        "books": [{"key": shelf.book.key, "name": build.book_name(shelf.book)} for shelf in found.shelves],
        "entries": [
            [place, entry.id, entry.headword, headword_spelling(entry.headword), indexed(shelf, entry)]
            for place, shelf in enumerate(found.shelves)
            for entry in shelf.entries
        ],
    }
    (out / "search").mkdir(parents=True, exist_ok=True)
    text = json.dumps(index, ensure_ascii=False, separators=(",", ":"))
    (out / "search" / "index.json").write_text(text, encoding="utf-8")


def addresses(found):
    """The address of every page a search engine is asked to keep."""
    yield "/"
    yield from (build.english_address(each) for each in ("", *build.english_index(found)))
    for shelf in found.shelves:
        book = shelf.book
        yield build.book_address(book)
        yield from (build.letter_address(book, name) for name in build.lettered(shelf))
        yield from (build.address(entry) for entry in shelf.entries)
        if book.page_images:
            yield from (build.scan_address(book, leaf) for leaf in build.printed_pages(shelf))
    yield "/about/"
    yield "/data/"


def host_files(found, out):
    """The sitemap, what a crawler may read, and the domain GitHub Pages serves."""
    urls = "".join(f"<url><loc>{build.ORIGIN}{where}</loc></url>\n" for where in addresses(found))
    sitemap = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'
    )
    (out / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    robots = f"User-agent: *\nAllow: /\nSitemap: {build.ORIGIN}/sitemap.xml\n"
    (out / "robots.txt").write_text(robots, encoding="utf-8")
    (out / "CNAME").write_text(f"{DOMAIN}\n", encoding="utf-8")


def favicon(out):
    """The letter ka of the books' face, ink on canvas in each theme, as an SVG."""
    font = instancer.instantiateVariableFont(TTFont(FONT), {"wght": 600})
    glyphs = font.getGlyphSet()
    glyph = glyphs[font.getBestCmap()[ord(LETTER)]]
    bounds, path = BoundsPen(glyphs), SVGPathPen(glyphs)
    glyph.draw(bounds)
    glyph.draw(path)
    left, bottom, right, top = bounds.bounds
    side = round(max(right - left, top - bottom) * (1 + 2 * MARGIN))
    # A font's y runs upwards and an SVG's downwards, so the glyph is flipped and its box with it.
    x, y = round((left + right - side) / 2), round((-top - bottom - side) / 2)
    ground, ink = build.colour("canvas"), build.colour("ink")
    style = (
        f"rect{{fill:{ground['light']}}}path{{fill:{ink['light']}}}"
        f"@media (prefers-color-scheme: dark){{rect{{fill:{ground['dark']}}}path{{fill:{ink['dark']}}}}}"
    )
    (out / "favicon.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {side} {side}"><style>{style}</style>'
        f'<rect x="{x}" y="{y}" width="{side}" height="{side}"/>'
        f'<path transform="scale(1 -1)" d="{path.getCommands()}"/></svg>\n',
        encoding="utf-8",
    )


def write_rest(found, out):
    search_index(found, out)
    host_files(found, out)
    favicon(out)
