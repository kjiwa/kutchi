# kutchi

The source of [kutchi.org](https://kutchi.org/), a reference for the Kutchi language. Its words come from printed
books, transcribed with [variorum](https://github.com/kjiwa/variorum), with Latin spellings and English. The
English is machine-made. Nobody who reads Gujarati has checked it or the readings.

## Layout

- `books/`: one directory a book, as variorum read it (`book.toml`, `readings/`, `pages/`), with two files more:
  - `about.toml`: author, title and its English, year, publisher, rights and `rights_note`, whether the site
    shows the book at all (`publish`) and its page images (`page_images`), what is wrong with its scan (`scan_note`), its word types in English, and
    what "Entries" below keeps there.
  - `english.json`: the English of each entry's Gujarati definition, by entry id.
  - `books/grierson/`: the Kachchhi column of the word list in George Abraham Grierson's *Linguistic Survey of India*,
    Volume VIII, Part I (1919), the right-hand pages of leaves 235 to 251, scaled down. Its words are in Latin letters
    and its meanings in English, so it has no `english.json`.
  - `books/grierson-sindhi/` and `books/grierson-gujarati/`: the Standard Sindhi and Standard Gujarati columns
    beside it. Each has a `columns.toml` in place of `about.toml`: the word list reads it, and the site does not.
  - `books/jobanputra/`: the word pairs of Narayanji Tulsidas Jobanputra's grammar, *Kachchhi Bhashani Lipi ane
    Vyakaran* (1922), leaves 27 to 35, with page images.
  - `books/ranchhodji/`: Parbhudas Ranchhodji's *Kachchhi Shabdavali* (1886), leaves 7 to 68, without page images.
- `../kutchi-private/books/`: a private repository checked out beside this one, laid out as `books/`, for the books
  that may not be published. It is read where it is there, and nothing here needs it. Dulerai Karani's *Sankshipta
  Kutchi-Gujrati Shabda Kosh* (1982) is one: it is in copyright, so the site does not show it.
- `kosh/`: the books and their entries, the entry ids, the Latin spelling, the word types, the OpenRouter client,
  `match.py`, which judges whether two sources' words are the same word, and `english.py`, which has one model put each
  Gujarati definition into English. `lexicon.py` makes one word list of the books.
- `lexicon/`: the word list's ids (`words.tsv`) and a person's rulings on it (`rulings.tsv`).
- `site/`: the site.
  - `build.py` makes each kind of page from `templates/`; `exports.py` writes the data files, the search index, the
    sitemap and the icon.
  - `tokens.css` holds every colour, size and space; `site.css` styles the pages from those tokens alone.
  - `search.js` finds entries by a spelling or an English word; `lookup.js` draws what it finds.
  - `glosses.py` takes from each meaning the English words listed under `/english/`.
  - `fixture.py` writes the pages of a few entries that each strain the design in one way; `fonts.py` cuts the
    typefaces to the characters the written pages hold.
  - `links.py` and `personal.py` check a built site.
  - `card.png` is what a shared link shows and `icon.png` the icon where an SVG will not do; `draw.mjs` draws both.
- `fonts/`: the typefaces, with their licences. The site is set in Rasa and Noto Sans.

## Setup

[uv](https://docs.astral.sh/uv/) installs the package and the pinned tools.

```sh
uv sync
make check
```

`make check` lints, checks the format and runs the tests; the tests of the search need [Node](https://nodejs.org/).
`uv run variorum check books/ranchhodji`, or `books/grierson` or `books/jobanputra`, lists what still needs a person.

## Adding a Source

A book of words is a new directory under `books/`; the pages, the search and the data files take it up from there.

1. Make `books/<name>/` with `book.toml`, as [variorum's README](https://github.com/kjiwa/variorum#booktoml) says.
   Give it `source`, which the site links to, and `images/` unless `source` is an archive.org item.
2. With `OPENROUTER_API_KEY` set, run `uv run variorum fetch`, `read`, `merge` and `check`, each on `books/<name>`;
   `fetch` is only for an archive.org item.
3. Write `books/<name>/about.toml` with the keys of `books/ranchhodji/about.toml`, starting from `last_id = 0`,
   `withdrawn = []` and `repeats = {}`. The site shows the book only where `publish = true`.
4. Give the entries their ids with `uv run python -m kosh.ids`, then their English with `uv run python -m kosh.english`
   and their words with `uv run python -m kosh.lexicon ids`.
   A book whose `gloss_language` is `English` needs none: its words are taken to be in Latin letters.
5. Run `make check` and `make site`.

A page of other writing, such as history or custom, needs a template, a function in `site/build.py` and a line in
that file's `SECTIONS`.

## Entries

An entry is a row of a page in `pages/`, with two exceptions. A leaf that `repeats` in `about.toml` names as another
leaf's image gives no entries. A first row of a page that no reader gave a headword or a mark is the end of the entry
before it, run on from the page before, and is read as part of that entry.

Each entry's row carries an `id` that never changes and is never given again. `about.toml` keeps `last_id`, the last
id given, and `withdrawn`, the ids of entries that are gone. After `variorum merge` adds pages:

```sh
uv run python -m kosh.ids
```

To settle a page number or a disputed row, edit its page as variorum's README says; an agreed row is shown as the page
holds it, and a disputed row as the one reader read it who agrees most with the others. A leaf merged again has new rows
without ids: put each old id back on its row before `kosh.ids` runs, and list under `withdrawn` the id of any entry that
is gone. `kosh.ids` gives none while an id is lost.

## English

Run `uv run python -m kosh.english --missing` after the pages change and their entries have ids: it prints how many
entries have no English yet, and `uv run python -m kosh.english` with `OPENROUTER_API_KEY` set translates them. A file
of English is from one model; `--out` tries another in a directory of its own. The site is not built while an entry's
definition has no English.

## Lexicon

Entries of two books are one word where a spelling and a word of meaning agree, in English or in Gujarati. A word's
support is the books that give it in Kutchi; a column beside a book adds what it says and no support.

```sh
uv run python -m kosh.lexicon build out --published
uv run python -m kosh.lexicon find father
```

`build` writes `sources.csv`, `words.csv` (word type and how unlike the Kutchi and the Gujarati or Sindhi spellings
are) and `forms.csv`, one row a form an entry gives. Its `basis` is `printed` for what the book prints, `meaning` for
the English made of a Gujarati definition, and `generated` for a Latin spelling made by rule. Without `--published`
the books of `../kutchi-private` are read too.

A line of `lexicon/rulings.tsv` joins two entries (`same`) or keeps them apart (`apart`); a ruling that names a book
that may not be published is kept in `../kutchi-private/lexicon/`. After pages change, `uv run python -m kosh.lexicon
ids` records the id of each new entry's word. An id is never given again; where two words become one, the lower id is
kept and the other leads to it.

## Site

```sh
make site
make serve
```

`make site` writes the whole site to `site/_site/`: a page for every entry, letter, book and scanned page, the search
page and its index, the about and data pages, the data files, the sitemap and the host's `CNAME`. It then cuts the
fonts, and fails if a link inside the site leads nowhere or if a page holds a personal detail: the name or address
git commits under, the owner of `origin`, or a line of the environment variable `PERSONAL`. `make serve` serves the
site at http://localhost:8000/.

A merge to `main` publishes the site: `.github/workflows/pages.yml` runs `make check` and `make site` and hands
`site/_site/` to GitHub Pages. It needs the repository secret `PERSONAL` and stops without it.

After the card's page or the favicon changes, draw `card.png` and `icon.png` again and commit them. With `make fixture`
built and `make serve` running, and the path of a directory whose `node_modules` holds Playwright:

```sh
node site/draw.mjs <directory> http://localhost:8000/
```

`make fixture` adds the design fixture to `site/_site/`; `/fixture/` lists its pages, and it is enough on its own to
work on a template. The book's own words are set in Rasa, in Gujarati script and in Latin letters, and
everything the site adds is set in Noto Sans. A link, a button and the focus ring carry the one red line; no text is
red.

## Ranchhodji's Page Images

`books/ranchhodji/` holds no page images. The scan is rekhtagujarati.org's, and its terms do not allow copies. A page
link of a Ranchhodji entry goes to the book's page there, the `source` in its `book.toml`. Git ignores
`books/ranchhodji/images/`, and the site never shows what it holds: `page_images` in the book's `about.toml` is false.

## Licences

- The code is MIT (`LICENSE`).
- The Latin spellings and the English that the site makes, apart from Gujarati quoted in the English, are CC BY 4.0
  (`LICENSE-CONTENT`).
- Each book's own text, including Gujarati quoted inside the English and Grierson's Latin headwords and English, is under the `rights` line of its `about.toml`.
- The fonts in `fonts/`, IBM Plex Sans, Noto Sans, Noto Sans Gujarati and Rasa, are under the SIL Open Font License;
  the texts are beside them.

Send a correction or a request for removal to contact@kutchi.org.
