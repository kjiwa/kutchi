"""No built page or file names a person: the committer, the owner of origin, or a line of $PERSONAL.

uv run python site/personal.py site/_site
"""

import os
import re
import subprocess
import sys
from pathlib import Path

OWNER = re.compile(r"[:/]([^/:]+)/[^/]+?/?$")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def values():
    """(kind, value) for each value that must not appear; a kind with no value is left out."""
    owner = OWNER.search(git("remote", "get-url", "origin"))
    found = [
        ("git user name", git("config", "user.name")),
        ("git user email", git("config", "user.email")),
        ("owner of origin", owner[1] if owner else ""),
        *(("line of $PERSONAL", line.strip()) for line in os.environ.get("PERSONAL", "").splitlines()),
    ]
    return [(kind, value) for kind, value in found if value]


def text(path):
    """A file's text in one case; empty for a file that is not text."""
    try:
        return path.read_text(encoding="utf-8").casefold()
    except UnicodeDecodeError:
        return ""


def hits(out, wanted):
    """(file, kind) for each value a file holds."""
    for path in sorted(out.rglob("*")):
        if path.is_file():
            held = text(path)
            yield from ((path.relative_to(out).as_posix(), kind) for kind, value in wanted if value.casefold() in held)


def main():
    found = list(hits(Path(sys.argv[1]), values()))
    for file, kind in found:
        print(f"{file}: {kind}")
    print(f"{len(found)} personal details")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
