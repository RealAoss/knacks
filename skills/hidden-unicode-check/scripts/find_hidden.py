#!/usr/bin/env python3
"""Find invisible and deceptive Unicode characters in text files.

Reports, per file, line and column, with the code point as U+XXXX and its
Unicode name (the raw character is never printed):

  bidi-override       U+202D, U+202E: force a display order
  bidi-control        embeddings, isolates and their closers
  bidi-mark           U+200E, U+200F, U+061C
  tag-character       U+E0000..U+E007F: invisible copies of ASCII
  zero-width          zero width space, word joiner, a byte order mark that
                      is not at the start of the file
  joiner              U+200C, U+200D
  variation-selector  a run of two or more, or one after a character that
                      has no variation sequences (a small built-in list of
                      bases: emoji and symbols, keycaps, ideographs, some
                      math operators, Myanmar, Phags-pa)
  invisible-filler    blank characters such as Hangul fillers, invisible
                      operators
  control             C0/C1 control characters (escape, backspace, ...) and
                      the line and paragraph separators U+2028, U+2029
  look-alike          a Cyrillic or Greek letter that looks like a Latin
                      letter, inside a word or domain name that is
                      otherwise Latin
  soft-hyphen, format-char   listed as notes

Levels. A warning is something that has no ordinary reason to be there. A
note is a character that is normal in its context: a joiner next to
Arabic-script or Indic letters or inside an emoji sequence, a bidi mark or
isolate on a line that contains right-to-left letters, an emoji flag tag
sequence, a soft hyphen. Notes are counted, and listed only with --all.
--strict turns every note into a warning; use it for source code.

This is a set of heuristics, not a security proof. The look-alike table is
small, unusual spaces are not reported, and the tag-character text is
deliberately not decoded (it is untrusted content).

Read-only. Exit code: 0 = no warnings, 1 = warnings, 2 = usage or read
error. Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
             ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea"}

OVERRIDES = {0x202D, 0x202E}
EMBEDS = {0x202A, 0x202B, 0x202C, 0x2066, 0x2067, 0x2068, 0x2069}
MARKS = {0x200E, 0x200F, 0x061C}
JOINERS = {0x200C, 0x200D}
ZERO_WIDTH = {0x200B, 0x2060, 0xFEFF, 0x180E}
FILLERS = ({0x115F, 0x1160, 0x3164, 0xFFA0, 0x2800}
           | set(range(0x2061, 0x2065)) | set(range(0x206A, 0x2070)))
ALLOWED_CONTROLS = {0x09, 0x0A, 0x0C, 0x0D}

# Scripts in which U+200C and U+200D are part of normal spelling.
JOINING_RANGES = ((0x0600, 0x06FF), (0x0700, 0x074F), (0x0750, 0x077F),
                  (0x07C0, 0x07FF), (0x08A0, 0x08FF), (0x0900, 0x0DFF),
                  (0x1780, 0x17FF), (0x1800, 0x18AF), (0xFB50, 0xFDFF),
                  (0xFE70, 0xFEFC))
EMOJI_RANGES = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2190, 0x21FF),
                (0x2300, 0x23FF), (0x2B00, 0x2BFF), (0xFE0F, 0xFE0F))

# Bases after which a single variation selector is ordinary. A small,
# conservative allowlist, not the Unicode StandardizedVariants or emoji data:
# emoji and symbol bases (emoji or text presentation, keycaps), ideographs
# (ideographic variation sequences and compatibility variants), the math
# operators with a standardized variant, Myanmar and Phags-pa.
VS_BASE_RANGES = EMOJI_RANGES[:-1] + (
    (0x25A0, 0x25FF),                      # geometric shapes used as emoji
    (0x2E80, 0x2FDF), (0x3000, 0x303F),    # CJK radicals, CJK symbols
    (0x3200, 0x33FF),                      # enclosed CJK, CJK compatibility
    (0x3400, 0x4DBF), (0x4E00, 0x9FFF),    # CJK ideographs
    (0xF900, 0xFAFF), (0x20000, 0x323AF),  # compatibility and extension B..H
    (0x1000, 0x109F), (0xA840, 0xA877),    # Myanmar, Phags-pa
)
VS_BASE_CHARS = (
    set(map(ord, "#*0123456789"))           # keycap sequences
    | {0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x24C2,
       0x2934, 0x2935}                      # emoji outside the ranges above
    | {0x2229, 0x222A, 0x2268, 0x2269, 0x2272, 0x2273, 0x228A, 0x228B,
       0x2293, 0x2294, 0x2295, 0x2297, 0x229C, 0x22DA, 0x22DB, 0x2A3C,
       0x2A3D, 0x2A9D, 0x2A9E, 0x2AAC, 0x2AAD, 0x2ACB, 0x2ACC}  # math
)

# A real subdivision flag: U+1F3F4, then 5 or 6 tag letters (lowercase a-z)
# or tag digits naming a region and subdivision (gbeng, gbsct, gbwls), then
# CANCEL TAG U+E007F.
FLAG_TAG_BODY = frozenset(range(0xE0030, 0xE003A)) | frozenset(range(0xE0061, 0xE007B))


def is_vs_base(ch: str) -> bool:
    """True if a single variation selector after ch can be legitimate."""
    cp = ord(ch)
    return cp in VS_BASE_CHARS or in_ranges(cp, VS_BASE_RANGES)

# Letters of another script that are drawn like a Latin letter. A small,
# hand-picked table; it is not the Unicode confusables data.
LOOKALIKES = {
    # Cyrillic small
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0443": "y", "\u0445": "x", "\u0456": "i", "\u0458": "j", "\u0455": "s",
    "\u04bb": "h", "\u0501": "d", "\u051b": "q", "\u051d": "w", "\u04cf": "l",
    # Cyrillic capital
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K", "\u041c": "M",
    "\u041d": "H", "\u041e": "O", "\u0420": "P", "\u0421": "C", "\u0422": "T",
    "\u0425": "X", "\u0406": "I", "\u0408": "J", "\u0405": "S", "\u04c0": "I",
    # Greek
    "\u03bf": "o", "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0396": "Z",
    "\u0397": "H", "\u0399": "I", "\u039a": "K", "\u039c": "M", "\u039d": "N",
    "\u039f": "O", "\u03a1": "P", "\u03a4": "T", "\u03a5": "Y", "\u03a7": "X",
}

WORD = re.compile(r"\w+")
DOMAIN = re.compile(r"(?:[\w\-]+\.)+[A-Za-z]{2,}(?![\w\-])")
LINE_END = re.compile(r"\r\n|\n|\r")

MESSAGES = {
    "bidi-override": "forces the display order of the text that follows; what "
                     "is shown can differ from what is stored and executed",
    "bidi-control": "changes the display order of the text around it",
    "bidi-mark": "invisible direction mark",
    "tag-character": "invisible tag characters can carry text that a person "
                     "does not see and a program or language model reads; the "
                     "content is not decoded here",
    "zero-width": "invisible; splits or joins words for search, comparison and "
                  "tokenisers",
    "joiner": "joiner between characters that do not join",
    "variation-selector": "variation selector with nothing to select, or a run "
                          "of them; runs can carry hidden data",
    "invisible-filler": "renders as blank or as nothing",
    "control": "control character; can hide or rewrite text in a terminal",
    "soft-hyphen": "invisible unless the word is broken at this point",
    "format-char": "format character with no visible glyph",
}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    col: int          # 1-based, counted in characters
    level: str        # "warning" or "note"
    kind: str
    codepoint: str    # U+XXXX of the first character
    name: str
    count: int        # characters in the run
    message: str


def in_ranges(cp: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def char_name(ch: str) -> str:
    return unicodedata.name(ch, "") or "<control>"


def classify(cp: int) -> str | None:
    if cp in OVERRIDES:
        return "bidi-override"
    if cp in EMBEDS:
        return "bidi-control"
    if cp in MARKS:
        return "bidi-mark"
    if 0xE0000 <= cp <= 0xE007F:
        return "tag-character"
    if cp in JOINERS:
        return "joiner"
    if cp in ZERO_WIDTH:
        return "zero-width"
    if 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
        return "variation-selector"
    if cp in FILLERS:
        return "invisible-filler"
    if cp == 0x00AD:
        return "soft-hyphen"
    if cp in (0x2028, 0x2029):
        return "control"
    if (cp < 0x20 and cp not in ALLOWED_CONTROLS) or 0x7F <= cp <= 0x9F:
        return "control"
    if cp > 0x7F and unicodedata.category(chr(cp)) == "Cf":
        return "format-char"
    return None


def _run_level(kind: str, line: str, start: int, end: int, has_rtl: bool
               ) -> tuple[str | None, str]:
    """Level ('warning', 'note' or None for 'do not report') and message."""
    message = MESSAGES[kind]
    prev = line[start - 1] if start else ""
    nxt = line[end] if end < len(line) else ""
    length = end - start
    if kind in ("bidi-control", "bidi-mark"):
        if has_rtl:
            return "note", message + "; the line has right-to-left letters"
        return "warning", message + "; the line has no right-to-left letters"
    if kind == "tag-character":
        body = [ord(c) for c in line[start:end]]
        if (prev == "\U0001F3F4" and body[-1] == 0xE007F
                and 5 <= len(body) - 1 <= 6
                and all(c in FLAG_TAG_BODY for c in body[:-1])):
            return "note", "emoji flag tag sequence"
        return "warning", message
    if kind == "joiner":
        if length == 1:
            around = [ord(c) for c in (prev, nxt) if c]
            if any(in_ranges(c, JOINING_RANGES) for c in around):
                return "note", "joiner next to a letter of a joining script"
            if (ord(line[start]) == 0x200D and len(around) == 2
                    and all(in_ranges(c, EMOJI_RANGES)
                            or unicodedata.category(chr(c)) == "So" for c in around)):
                return "note", "joiner inside an emoji sequence"
        return "warning", message
    if kind == "variation-selector":
        if length > 1:
            return "warning", message
        if not prev or not is_vs_base(prev):
            return "warning", message
        return None, ""
    if kind in ("soft-hyphen", "format-char"):
        return "note", message
    return "warning", message


def _lookalikes(line: str, path: str, lineno: int) -> list[Finding]:
    found: dict[int, Finding] = {}

    def add(token_start: int, token: str) -> None:
        hits = [i for i, c in enumerate(token) if c in LOOKALIKES]
        col0 = token_start + hits[0]
        ch = token[hits[0]]
        found.setdefault(col0, Finding(
            path, lineno, col0 + 1, "warning", "look-alike", f"U+{ord(ch):04X}",
            char_name(ch), len(hits),
            f"looks like Latin '{LOOKALIKES[ch]}' in a name that is otherwise "
            f"Latin; {len(hits)} look-alike letter(s) in {ascii(token)}"))

    for m in WORD.finditer(line):
        token = m.group()
        if (any(c in LOOKALIKES for c in token)
                and any(c.isascii() and c.isalpha() for c in token)):
            add(m.start(), token)
    for m in DOMAIN.finditer(line):
        pos = m.start()
        for label in m.group().split(".")[:-1]:
            letters = [c for c in label if c.isalpha()]
            if (any(c in LOOKALIKES for c in letters)
                    and all(c.isascii() or c in LOOKALIKES for c in letters)
                    and not any(pos <= col < pos + len(label) for col in found)):
                add(pos, label)
            pos += len(label) + 1
    return list(found.values())


def check_line(line: str, path: str = "", lineno: int = 1) -> list[Finding]:
    """Check one line (without its line ending)."""
    findings: list[Finding] = []
    has_rtl = any(unicodedata.bidirectional(c) in ("R", "AL") for c in line)
    i, n = 0, len(line)
    while i < n:
        if line[i].isascii() and (line[i].isprintable() or line[i] in "\t\f"):
            i += 1
            continue
        kind = classify(ord(line[i]))
        if kind is None:
            i += 1
            continue
        j = i + 1
        while j < n and classify(ord(line[j])) == kind:
            j += 1
        level, message = _run_level(kind, line, i, j, has_rtl)
        if level is not None:
            findings.append(Finding(path, lineno, i + 1, level, kind,
                                    f"U+{ord(line[i]):04X}", char_name(line[i]),
                                    j - i, message))
        i = j
    findings.extend(_lookalikes(line, path, lineno))
    findings.sort(key=lambda f: f.col)
    return findings


def check_text(text: str, path: str = "", strict: bool = False) -> list[Finding]:
    """Check a whole document. A byte order mark at the very start is fine."""
    if text.startswith("\ufeff"):
        text = text[1:]
    findings: list[Finding] = []
    for lineno, line in enumerate(LINE_END.split(text), 1):
        findings.extend(check_line(line, path, lineno))
    if strict:
        findings = [Finding(**{**asdict(f), "level": "warning"}) for f in findings]
    return findings


def read_text(path: Path) -> tuple[str | None, bool]:
    """(text, valid). text is None for a file that looks binary."""
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace"), True
    if b"\x00" in data[:8192]:
        return None, True
    try:
        return data.decode("utf-8"), True
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="replace"), False


def iter_files(paths: list[Path]):
    for path in paths:
        if path.is_dir():
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
                for name in sorted(filenames):
                    child = Path(dirpath) / name
                    if not child.is_symlink():
                        yield child
        else:
            yield path


def format_finding(f: Finding) -> str:
    run = f" (run of {f.count})" if f.count > 1 and f.kind != "look-alike" else ""
    return (f"{f.path}:{f.line}:{f.col}: {f.level}: {f.kind}: "
            f"{f.codepoint} {f.name}{run}: {f.message}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="find_hidden.py",
        description="Read-only search for invisible and deceptive Unicode "
                    "characters: bidi controls, tag characters, zero-width "
                    "characters, variation-selector runs, control characters "
                    "and look-alike letters. Prints file:line:column, the code "
                    "point and its name, never the raw character.",
        epilog="Exit code 1 means warnings. Notes (characters that are normal "
               "in their context) are counted, and listed with --all.\n"
               "Heuristics only: no warnings does not prove a file is safe.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="+", type=Path,
                   help="files or folders (folders are read recursively; "
                        "version-control and dependency folders are skipped)")
    p.add_argument("--strict", action="store_true",
                   help="treat every note as a warning; for source code, where "
                        "nothing invisible belongs")
    p.add_argument("--all", action="store_true", help="list notes as well")
    p.add_argument("--max-per-file", type=int, default=100, metavar="N",
                   help="list at most N findings per file (default 100, 0 = no "
                        "limit); the totals still count everything")
    p.add_argument("--json", action="store_true", help="print a JSON report")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for path in args.paths:
        if not path.exists():
            print(f"error: {path} does not exist", file=sys.stderr)
            return 2
    listed: list[Finding] = []
    caveats: list[str] = []
    warnings = notes = scanned = binary = hidden = 0
    for path in iter_files(args.paths):
        try:
            text, valid = read_text(path)
        except OSError as exc:
            print(f"error: cannot read {path}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        if text is None:
            binary += 1
            continue
        scanned += 1
        if not valid:
            caveats.append(f"{path}: not valid UTF-8; decoded with replacement "
                           "characters, so results for this file are unreliable")
        shown = 0
        for f in check_text(text, str(path), args.strict):
            if f.level == "note":
                notes += 1
                if not args.all:
                    continue
            else:
                warnings += 1
            if args.max_per_file and shown >= args.max_per_file:
                hidden += 1
                continue
            shown += 1
            listed.append(f)
    if args.json:
        print(json.dumps({"warnings": warnings, "notes": notes,
                          "files_scanned": scanned, "binary_files_skipped": binary,
                          "findings_not_listed": hidden, "caveats": caveats,
                          "findings": [asdict(f) for f in listed]}, indent=2))
        return 1 if warnings else 0
    for f in listed:
        print(format_finding(f))
    for line in caveats:
        print(line)
    extra = []
    if notes and not args.all:
        extra.append("notes not listed, use --all")
    if hidden:
        extra.append(f"{hidden} finding(s) over --max-per-file not listed")
    if binary:
        extra.append(f"{binary} binary file(s) skipped")
    tail = f" ({'; '.join(extra)})" if extra else ""
    print(f"{warnings} warning(s), {notes} note(s) in {scanned} file(s){tail}")
    return 1 if warnings else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
