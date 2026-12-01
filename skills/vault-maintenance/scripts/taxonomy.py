#!/usr/bin/env python3
"""Taxonomy audit: where the tag vocabulary and the Areas/ tree could be
tidier. Read-only - it suggests, a migration plan decides.

  python3 taxonomy.py              # full report
  python3 taxonomy.py --misfiled   # just the notes that look misfiled

Sections:
  TAG VARIANTS     spellings of one concept (ray-marching / raymarching,
                   llm / llms) - pick one and retag
  RARE TAGS        tags on one entry only: either a variant above or a
                   one-off the tagging prompt should have avoided
  MISFILED NOTES   notes that fit their own folder badly and a folder in
                   another top-level area well (a software-design note
                   filed under finance/ because one tag said finance)
  FRAGMENTED       folders full of one-entry notes on the same few tags:
                   candidates to merge into fewer, fuller notes
  THIN FOLDERS     a folder holding one or two notes and no subfolders:
                   usually better folded into its parent
  SPLIT CANDIDATES oversized folders, with the tag groups a split could follow

Heuristics, not verdicts: read the notes before moving anything.
"""
import math
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import PurePosixPath

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from vault import Vault, is_folder_note  # noqa: E402

OVERSIZED = 15       # leaf notes in one folder (diag.py uses the same bar)
# A misfit fits its own folder badly and a folder in another top-level area
# well. Within one area, tag overlap between sibling folders is too noisy.
MISFIT_MAX_OWN = 0.15
MISFIT_MIN_OTHER = 0.5
GENERIC_TAG_SHARE = 0.04  # tags on more entries than this are too broad to place a note


def folder_of(note):
    return str(PurePosixPath(note).parent)


def stem(tag):
    """Collapse spelling variants: separators, plural s, common suffixes."""
    t = re.sub(r"[-_]", "", tag.lower())
    for suffix in ("ies", "es", "s"):
        if len(t) > 4 and t.endswith(suffix):
            t = t[: -len(suffix)] + ("y" if suffix == "ies" else "")
            break
    return t


def edit1(a, b):
    """True when a and b differ by one insertion, deletion or substitution."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = j = diff = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            diff += 1
            if diff > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return diff + (len(b) - j) <= 1


def cosine(a, b):
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def main():
    only_misfiled = "--misfiled" in sys.argv
    v = Vault()
    entries = [e for e in v.entries if e.tags and not is_folder_note(e.note)]
    tag_count = Counter(t for e in entries for t in set(e.tags))
    n_entries = len(entries)
    generic = {t for t, c in tag_count.items() if c > GENERIC_TAG_SHARE * n_entries}

    note_tags = defaultdict(Counter)
    for e in entries:
        note_tags[e.note].update(t for t in e.tags if t not in generic)
    folder_notes = defaultdict(list)
    for note in note_tags:
        folder_notes[folder_of(note)].append(note)

    if not only_misfiled:
        print(f"{n_entries} tagged entries, {len(note_tags)} notes, {len(folder_notes)} folders, "
              f"{len(tag_count)} distinct tags")
        print(f"too broad to place a note (> {GENERIC_TAG_SHARE:.0%} of entries): "
              + ", ".join(f"{t} ({tag_count[t]})" for t in sorted(generic, key=lambda t: -tag_count[t])))

        # ── tag variants ───────────────────────────────────────────────
        groups = defaultdict(set)
        for t in tag_count:
            groups[stem(t)].add(t)
        variants = [sorted(g, key=lambda t: -tag_count[t]) for g in groups.values() if len(g) > 1]
        long_tags = sorted(t for t in tag_count if len(t) >= 6)
        seen = {t for g in variants for t in g}
        for a, b in combinations(long_tags, 2):
            if a not in seen and b not in seen and edit1(a, b) and not (a[-1].isdigit() or b[-1].isdigit()):
                variants.append(sorted([a, b], key=lambda t: -tag_count[t]))
        variants.sort(key=lambda g: -sum(tag_count[t] for t in g))
        print(f"\n### TAG VARIANTS: {len(variants)}")
        for g in variants:
            print("  " + "  ~  ".join(f"{t} ({tag_count[t]})" for t in g))

        rare = sorted(t for t, c in tag_count.items() if c == 1)
        print(f"\n### RARE TAGS (on one entry): {len(rare)} of {len(tag_count)}")
        print("  " + ", ".join(rare[:150]) + (" ..." if len(rare) > 150 else ""))

    # ── misfiled notes ─────────────────────────────────────────────────
    profiles = {}
    for folder, notes in folder_notes.items():
        prof = Counter()
        for n in notes:
            prof.update(note_tags[n])
        profiles[folder] = prof
    misfits = []
    for note, tags in note_tags.items():
        if sum(tags.values()) < 2:
            continue
        own = folder_of(note)
        if len(folder_notes[own]) < 2:
            continue  # alone in its folder: THIN FOLDERS covers it
        own_fit = cosine(tags, profiles[own] - tags)  # the folder without this note
        if own_fit > MISFIT_MAX_OWN:
            continue
        area = own.split("/")[0]
        best, best_fit = None, 0.0
        for folder, prof in profiles.items():
            if folder.split("/")[0] == area or len(folder_notes[folder]) < 2:
                continue
            fit = cosine(tags, prof)
            if fit > best_fit:
                best, best_fit = folder, fit
        if best and best_fit >= MISFIT_MIN_OTHER:
            misfits.append((best_fit - own_fit, note, own_fit, best, best_fit,
                            [t for t, _ in tags.most_common(4)]))
    misfits.sort(reverse=True)
    print(f"\n### MISFILED NOTES (own folder <= {MISFIT_MAX_OWN}, another area >= {MISFIT_MIN_OTHER}): "
          f"{len(misfits)}")
    for gap, note, own_fit, best, best_fit, top in misfits[:60]:
        print(f"  {note}\n      own {own_fit:.2f}  ->  {best}/ {best_fit:.2f}   [{', '.join(top)}]")
    if only_misfiled:
        return

    # ── fragmented folders ─────────────────────────────────────────────
    print("\n### FRAGMENTED (most notes hold one entry)")
    frag = []
    for folder, notes in folder_notes.items():
        singles = [n for n in notes if len(v.by_note[n]) == 1]
        if len(notes) >= 6 and len(singles) / len(notes) >= 0.7:
            frag.append((len(singles), folder, len(notes)))
    for singles, folder, total in sorted(frag, reverse=True):
        top = Counter(t for n in folder_notes[folder] for t in note_tags[n]).most_common(5)
        print(f"  {folder}: {singles}/{total} single-entry notes   [{', '.join(t for t, _ in top)}]")

    # ── thin folders ───────────────────────────────────────────────────
    all_dirs = {folder_of(n) for n in v.by_note}
    has_sub = {str(PurePosixPath(d).parent) for d in all_dirs}
    thin = sorted(f for f, notes in folder_notes.items()
                  if len(notes) <= 2 and f not in has_sub and f.count("/") >= 1)
    print(f"\n### THIN FOLDERS (<= 2 notes, no subfolders): {len(thin)}")
    for f in thin:
        print(f"  {f}: " + ", ".join(PurePosixPath(n).name for n in folder_notes[f]))

    # ── split candidates ───────────────────────────────────────────────
    print(f"\n### SPLIT CANDIDATES (> {OVERSIZED} leaf notes)")
    for folder, notes in sorted(folder_notes.items(), key=lambda kv: -len(kv[1])):
        if len(notes) <= OVERSIZED:
            continue
        by_tag = defaultdict(list)
        for n in notes:
            for t in set(note_tags[n]):
                by_tag[t].append(n)
        groups = sorted(((len(ns), t) for t, ns in by_tag.items() if 3 <= len(ns) < len(notes) * 0.8),
                        reverse=True)[:5]
        print(f"  {folder} ({len(notes)}): " +
              ("; ".join(f"{t} x{c}" for c, t in groups) or "no clear tag groups"))


if __name__ == "__main__":
    main()
