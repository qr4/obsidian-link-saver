#!/usr/bin/env python3
"""Example plan: split two oversized folders into subfolders.

A template - the folder and note names below are made up. Copy it outside
the skill directory and replace them with what diag.py / taxonomy.py
flagged in your vault.

Before writing a plan like this:

- Check every new subfolder name against every note basename in Areas/.
  A subfolder named like an existing note elsewhere makes short [[links]]
  ambiguous; prefix it (`rust-editors/` rather than `editors/`).
- Never name a subfolder after a note it will contain: a note named like its
  own folder is the Waypoint folder note, and gets overwritten.
- Leave a folder flat when its notes mirror a source site's own taxonomy or
  already carry many entries each: it didn't grow by accident.
- Notes that share no family with anything else stay at the folder's root.

Basenames don't change in a move, so [[wikilinks]] in index notes still
resolve by name. `with Migration() as m` holds the vault lock across the
whole read-plan-write cycle and flushes on the way out; see Migration's
docstring for why the read has to be inside the lock too.
"""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent  # in a copy elsewhere: Path("<skill dir>/scripts")
sys.path.insert(0, str(SCRIPTS))
import migrate
from migrate import Migration, log

BOOKS = "hobbies/reading"
TOOLS = "programming/developer-tools"


def plan(m):
    # ── hobbies/reading: by genre, with pieces about an author split off
    # from the books they wrote.
    m.move_many(BOOKS, ["space-opera-trilogy", "first-contact-novel",
                        "near-future-thriller"], f"{BOOKS}/science-fiction")
    m.move_many(BOOKS, ["epic-fantasy-series", "urban-fantasy-novel"],
                f"{BOOKS}/fantasy")
    m.move_many(BOOKS, ["author-interview", "author-biography"],
                f"{BOOKS}/authors-and-criticism")

    # ── developer-tools: the groups its notes already form; one-of-a-kind
    # tools stay at the top level.
    m.move_many(TOOLS, ["package-manager", "linter", "formatter"],
                f"{TOOLS}/python-tooling")
    m.move_many(TOOLS, ["terminal-emulator", "json-cli", "pipe-viewer"],
                f"{TOOLS}/cli-tools")


def main():
    migrate.DRY = "--apply" not in sys.argv
    with Migration() as m:
        before_e = sum(len(m.content(r)) for r in m.notes)
        before_n = len([r for r in m.notes if m.content(r)])
        plan(m)
    after_e = sum(len(m.content(r)) for r in m.notes)
    after_n = len([r for r in m.notes if m.content(r)])
    for line in log:
        print(line)
    print(f"\n{len(log)} ops | notes {before_n} -> {after_n} | "
          f"entries {before_e} -> {after_e}"
          f"{'  (DRY RUN)' if migrate.DRY else '  APPLIED'}")
    if before_e != after_e:
        print("!! entry count changed - nothing here was meant to drop an entry")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
