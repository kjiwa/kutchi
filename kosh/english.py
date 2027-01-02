"""The English of each entry's Gujarati definition, from one model through OpenRouter; entries already done are skipped.

uv run python -m kosh.english [--model ID] [--reasoning low] [--sample N] [--out DIR] [--missing]
"""

import argparse
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kosh.books import BOOKS
from kosh.entries import entries
from kosh.openrouter import call

MODEL = "google/gemini-3.8-flash"
REASONING = "low"
BATCH = 100
WORKERS = 4
# Entries a sample always holds: the kin words a person has already read against the page.
ALWAYS = {"ranchhodji": (21, 26, 611, 641, 821, 854, 1118)}

PROMPT = """Each item is one entry of a dictionary of Kachchi (Kutchi) printed in Gujarati script: the Kachchi \
headword, its part-of-speech mark, and its definition in Gujarati. The definitions are in the Gujarati of their \
time and may use Kathiawadi words. For each item return:
meaning: the definition in plain English, as short as a dictionary would give it. Translate what the definition \
says and add nothing it does not say; the headword and the mark are there only to settle which sense of a Gujarati \
word is meant. Do not correct spelling. A remark in square brackets is part of the definition: translate it. A \
Kachchi form or example phrase inside the definition stays as written, in Gujarati script. Write in no script but \
Latin and Gujarati. Where a word cannot be translated, leave it out and write "(unrecognised word)".
unrecognised: the Gujarati words of the definition that you do not recognise, as written; empty if there are none.
Return every id once."""

# The books whose definitions are in Gujarati.
TRANSLATED = tuple(book for book in BOOKS if not book.in_english)

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "meaning": {"type": "string"},
                    "unrecognised": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "meaning", "unrecognised"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def place(entry):
    """An entry's key in a file of meanings."""
    if entry.id is None:
        raise SystemExit(f"{entry.book} leaf {entry.leaf}, row {entry.number}: no id yet; run uv run python -m kosh.ids")
    return str(entry.id)


def target(book, out=None):
    return out / f"{book.key}.json" if out else book.directory / "english.json"


def saved_meanings(path):
    return json.loads(path.read_text(encoding="utf-8"))["meanings"] if path.exists() else {}


def keep_to_one_model(path, model):
    """Stop before a second model's meanings join a file, which names one model for all of them."""
    if path.exists() and (made_by := json.loads(path.read_text(encoding="utf-8"))["model"]) != model:
        raise SystemExit(f"{path}: its meanings are from {made_by}, not {model}; try another model with --out")


def meanings(book):
    return saved_meanings(target(book))


def sampled(found, book, size):
    stride = max(1, len(found) // size)
    return [entry for index, entry in enumerate(found) if index % stride == 0 or entry.id in ALWAYS.get(book.key, ())]


def wanted(book, saved, sample):
    """Entries with a definition whose English is not saved, or was made from another reading of it."""
    found = [entry for entry in entries(book) if entry.gloss]
    if sample:
        found = sampled(found, book, sample)
    return [entry for entry in found if saved.get(place(entry), {}).get("gloss") != entry.gloss]


def ask(batch, model, reasoning, key):
    listing = json.dumps(
        [
            {"id": index, "headword": entry.headword, "mark": entry.pos, "definition": entry.gloss}
            for index, entry in enumerate(batch)
        ],
        ensure_ascii=False,
    )
    body = {
        "model": model,
        "messages": [{"role": "user", "content": f"{PROMPT}\n\n{listing}"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "meanings", "strict": True, "schema": SCHEMA}},
        "max_tokens": 32000,
    }
    if reasoning:
        body["reasoning"] = {"effort": reasoning}
    response = call("/chat/completions", key, body)
    if "error" in response:
        raise SystemExit(json.dumps(response["error"])[:500])
    items = json.loads(response["choices"][0]["message"]["content"])["items"]
    answered = {item["id"]: item for item in items}
    if sorted(answered) != list(range(len(batch))):
        raise SystemExit(f"{len(answered)} meanings for {len(batch)} entries")
    meanings = {
        place(entry): {
            "gloss": entry.gloss,
            "meaning": answered[index]["meaning"],
            "unrecognised": answered[index]["unrecognised"],
        }
        for index, entry in enumerate(batch)
    }
    return meanings, response["usage"].get("cost") or 0


def translate(book, args, key):
    path = target(book, args.out)
    keep_to_one_model(path, args.model)
    saved = saved_meanings(path)
    todo = wanted(book, saved, args.sample)
    batches = [todo[start : start + BATCH] for start in range(0, len(todo), BATCH)]
    lock, spent = threading.Lock(), 0

    def run(batch):
        nonlocal spent
        answered, cost = ask(batch, args.model, args.reasoning, key)
        with lock:
            saved.update(answered)
            spent += cost
            ordered = sorted(saved.items(), key=lambda item: int(item[0]))
            record = {"model": args.model, "meanings": dict(ordered)}
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run, batches))
    print(f"{book.key}: {len(todo)} translated, {spent:.4f} USD")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--reasoning", default=REASONING, help="empty for none")
    parser.add_argument("--sample", type=int, default=0, help="about this many entries a book, at a fixed stride")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--missing", action="store_true", help="print how many entries have no English and stop")
    args = parser.parse_args()
    if args.missing:
        for book in TRANSLATED:
            saved = saved_meanings(target(book, args.out))
            print(f"{book.key}: {len(wanted(book, saved, args.sample))} missing")
        return
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    for book in TRANSLATED:
        translate(book, args, os.environ["OPENROUTER_API_KEY"])


if __name__ == "__main__":
    main()
