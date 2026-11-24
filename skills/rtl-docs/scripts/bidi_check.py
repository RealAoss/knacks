#!/usr/bin/env python3
"""Report bidirectional-text hazards in UTF-8 text files.

For each line it reports:
  * invisible characters: bidi marks, embeddings, overrides, isolates and
    zero-width characters, with their code points;
  * unbalanced bidi controls: an isolate or embedding that is opened and not
    closed on the same line, or a closer with nothing to close;
  * mixed-direction text outside any isolate that is likely to render in the
    wrong order (see the kinds below).

Warning kinds
  first-strong-mismatch  the line starts with text of one direction but is
                         mostly the other, so auto-detected direction is wrong
  number-after-rtl       in a left-to-right line, a number follows
                         right-to-left text and will be drawn on its far side
  number-reorder         in right-to-left context, a signed number or digit
                         groups separated by spaces/hyphens (phone numbers,
                         ranges) will have their groups reordered
  unbalanced             unclosed or stray isolate/embedding control
  override               LRO/RLO forces a display order (also a known way to
                         disguise source code)
  invisible              zero-width space, word joiner or mid-file BOM
  mixed-direction        only with --strict: any line mixing directions
                         outside an isolate

These are heuristics based on the Unicode Bidirectional Algorithm, not a full
implementation of it. A clean report does not prove the text renders as
intended; a warning does not prove it is broken.

By default nothing is written. With --fix-out FILE a corrected copy is
written to FILE (which must not already exist); the input is never changed.

Exit code: 0 = no warnings, 1 = warnings, 2 = usage or read error.
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

LRM, RLM, ALM = "\u200e", "\u200f", "\u061c"
LRE, RLE, PDF, LRO, RLO = "\u202a", "\u202b", "\u202c", "\u202d", "\u202e"
LRI, RLI, FSI, PDI = "\u2066", "\u2067", "\u2068", "\u2069"

BIDI_NAMES = {
    LRM: "LRM left-to-right mark", RLM: "RLM right-to-left mark",
    ALM: "ALM Arabic letter mark",
    LRE: "LRE left-to-right embedding", RLE: "RLE right-to-left embedding",
    PDF: "PDF pop directional formatting",
    LRO: "LRO left-to-right override", RLO: "RLO right-to-left override",
    LRI: "LRI left-to-right isolate", RLI: "RLI right-to-left isolate",
    FSI: "FSI first-strong isolate", PDI: "PDI pop directional isolate",
}
# name, level
OTHER_INVISIBLE = {
    "\u200b": ("ZWSP zero width space", "warning"),
    "\u2060": ("WJ word joiner", "warning"),
    "\ufeff": ("BOM / zero width no-break space inside the text", "warning"),
    "\u200c": ("ZWNJ zero width non-joiner", "note"),
    "\u200d": ("ZWJ zero width joiner", "note"),
    "\u00ad": ("SHY soft hyphen", "note"),
}
MARKS = {LRM, RLM, ALM}
ISOLATE_OPEN = {LRI, RLI, FSI}
EMBED_OPEN = {LRE, RLE, LRO, RLO}
BARRIER = "\ufffc"  # stands for an isolated/embedded region in the depth-0 view

NUMBER = re.compile(r"[+\-\u2212(]*\d(?:[\d.,:/\u066b\u066c \-()+]*\d)?\)?")
DIGIT_GROUP = re.compile(r"\d[\d.,:/\u066b\u066c]*")
LTR_TAIL = re.compile(r"(?: ?\d(?:[\d.,:/\-]*\d)?)+")
LINE_END = re.compile(r"(\r\n|\n|\r)")


@dataclass(frozen=True)
class Finding:
    line: int
    col: int      # 1-based
    level: str    # "warning" or "note"
    kind: str
    message: str


def strong(ch: str) -> str | None:
    """'L', 'R' or 'AL' for strongly directional characters, else None."""
    cls = unicodedata.bidirectional(ch)
    return cls if cls in ("L", "R", "AL") else None


def _direction(cls: str | None) -> str | None:
    return "R" if cls in ("R", "AL") else cls


def analyze_line(text: str, lineno: int = 1, strict: bool = False
                 ) -> tuple[list[Finding], list[tuple[int, str]]]:
    """Check one line (without its line ending).

    Returns (findings, insertions). Insertions are (index, text) pairs that,
    applied to the line, isolate the risky runs and close unclosed controls.
    """
    findings: list[Finding] = []
    inserts: list[tuple[int, str]] = []

    def add(col0: int, level: str, kind: str, message: str) -> None:
        findings.append(Finding(lineno, col0 + 1, level, kind, message))

    # Pass 1: controls, balance, and the depth-0 view of the line.
    stack: list[tuple[str, int]] = []   # ("iso" | "emb", index)
    s0: list[str] = []                  # characters outside every isolate/embedding
    idx: list[int] = []                 # s0 position -> index in text

    def barrier(i: int) -> None:
        if not s0 or s0[-1] != BARRIER:
            s0.append(BARRIER)
            idx.append(i)

    for i, ch in enumerate(text):
        if ch in BIDI_NAMES:
            code = f"U+{ord(ch):04X} {BIDI_NAMES[ch]}"
            if ch in (LRO, RLO):
                add(i, "warning", "override", f"{code}: forces display order")
            else:
                add(i, "note", "invisible", code)
        elif ch in OTHER_INVISIBLE:
            name, level = OTHER_INVISIBLE[ch]
            add(i, level, "invisible", f"U+{ord(ch):04X} {name}")

        if ch in ISOLATE_OPEN:
            stack.append(("iso", i))
            barrier(i)
        elif ch in EMBED_OPEN:
            stack.append(("emb", i))
            barrier(i)
        elif ch == PDI:
            if any(kind == "iso" for kind, _ in stack):
                while stack[-1][0] != "iso":
                    _, at = stack.pop()
                    add(at, "warning", "unbalanced",
                        "embedding/override is not closed with PDF before the "
                        "enclosing isolate ends")
                stack.pop()
            else:
                add(i, "warning", "unbalanced", "PDI with no isolate to close")
            barrier(i)
        elif ch == PDF:
            if stack and stack[-1][0] == "emb":
                stack.pop()
            else:
                add(i, "warning", "unbalanced",
                    "PDF with no embedding or override to close")
            barrier(i)
        elif stack:
            barrier(i)
        else:
            s0.append(ch)
            idx.append(i)

    for kind, at in stack:
        what = "isolate (needs PDI)" if kind == "iso" else "embedding/override (needs PDF)"
        add(at, "warning", "unbalanced", f"{what} is not closed on this line")
    closers = "".join(PDI if kind == "iso" else PDF for kind, _ in reversed(stack))
    if closers:
        inserts.append((len(text), closers))

    # Pass 2: mixed-direction checks on the depth-0 view.
    view = "".join(s0)
    strongs = [(i, strong(ch)) for i, ch in enumerate(view) if strong(ch)]
    # Marks (LRM/RLM/ALM) count as strong context but are not text to isolate.
    letters = [c for i, c in strongs if view[i] not in MARKS]
    n_ltr = sum(1 for c in letters if c == "L")
    n_rtl = len(letters) - n_ltr
    if n_rtl == 0 and not any(unicodedata.bidirectional(c) == "AN" for c in view):
        return findings, inserts
    first = _direction(strongs[0][1]) if strongs else "R"
    base = "R" if n_rtl > n_ltr else "L" if n_ltr > n_rtl else first
    mixed = n_ltr > 0 and n_rtl > 0
    before = len(findings)

    if mixed and first != base:
        names = {"L": "left-to-right", "R": "right-to-left"}
        add(idx[strongs[0][0]], "warning", "first-strong-mismatch",
            f"line starts with {names[first]} text but is mostly {names[base]}; "
            "where direction is auto-detected from the first strong character the "
            "whole line is laid out the wrong way. Set the direction explicitly "
            "or isolate the leading run")

    for m in NUMBER.finditer(view):
        prev_cls = next((c for i, c in reversed(strongs) if i < m.start()), None)
        next_cls = next((c for i, c in strongs if i >= m.end()), None)
        token = m.group()
        if base == "L":
            if _direction(prev_cls) == "R" and _direction(next_cls) in (None, "L"):
                add(idx[m.start()], "warning", "number-after-rtl",
                    "number follows right-to-left text in a left-to-right line and "
                    "will be drawn on the far side of that text; isolate the "
                    "right-to-left run")
            continue
        context = prev_cls or "R"
        if context == "L":
            continue
        groups = DIGIT_GROUP.findall(token)
        seps = "".join(DIGIT_GROUP.split(token)[1:-1]) if len(groups) > 1 else ""
        lead = token[: len(token) - len(token.lstrip("+-\u2212("))]
        before_ch = view[m.start() - 1] if m.start() else " "
        signed = any(c in lead for c in "+-\u2212") and not before_ch.isalnum()
        arabic = context == "AL" or any(
            unicodedata.bidirectional(c) == "AN" for c in token)
        spaced = any(c in seps for c in " ()")
        hyphenated = any(c in seps for c in "-+")
        if signed or spaced or (arabic and hyphenated):
            add(idx[m.start()], "warning", "number-reorder",
                "signed number or digit groups separated by spaces/hyphens in "
                "right-to-left context; the groups or the sign will change sides. "
                "Wrap the number in a left-to-right isolate")
            inserts.append((idx[m.start()], LRI))
            inserts.append((idx[m.end() - 1] + 1, PDI))

    if strict and mixed and len(findings) == before:
        add(idx[strongs[0][0]], "warning", "mixed-direction",
            "line mixes left-to-right and right-to-left text outside any isolate")

    # Suggested isolation of the minority-direction runs.
    if mixed:
        start = last = None

        def close_run() -> None:
            nonlocal start, last
            if start is None:
                return
            end = last
            if base == "R":  # a left-to-right run keeps the number that follows it
                tail = LTR_TAIL.match(view, end + 1)
                if tail:
                    end = tail.end() - 1
            inserts.append((idx[start], FSI))
            inserts.append((idx[end] + 1, PDI))
            start = last = None

        for i, ch in enumerate(view):
            cls = None if ch in MARKS else _direction(strong(ch))
            if ch == BARRIER or cls == base:
                close_run()
            elif cls is not None:
                if start is None:
                    start = i
                last = i
        close_run()

    return findings, inserts


def apply_inserts(text: str, inserts: list[tuple[int, str]]) -> str:
    out = text
    order = sorted(enumerate(inserts), key=lambda e: (e[1][0], e[0]), reverse=True)
    for _, (pos, piece) in order:
        out = out[:pos] + piece + out[pos:]
    return out


def split_lines(text: str) -> list[tuple[str, str]]:
    """Split into (content, line ending) pairs on CR, LF and CRLF only."""
    parts = LINE_END.split(text)
    pairs = [(parts[i], parts[i + 1]) for i in range(0, len(parts) - 1, 2)]
    if parts[-1]:
        pairs.append((parts[-1], ""))
    return pairs


def check_text(text: str, strict: bool = False) -> tuple[list[Finding], str]:
    """Check a whole document. Returns (findings, fixed text)."""
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    findings: list[Finding] = []
    fixed: list[str] = [bom]
    for n, (content, ending) in enumerate(split_lines(text[len(bom):]), 1):
        found, inserts = analyze_line(content, n, strict)
        findings.extend(found)
        fixed.append(apply_inserts(content, inserts) + ending)
    findings.sort(key=lambda f: (f.line, f.col))
    return findings, "".join(fixed)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bidi_check.py",
        description="Report mixed-direction text lacking isolation, unbalanced bidi "
                    "controls and invisible characters in UTF-8 text files. "
                    "Reports only, unless --fix-out is given.",
        epilog="Output: path:line:col: level: kind: message. Columns count "
               "characters, including invisible ones.\n"
               "The checks are heuristics; see the module docstring for the kinds.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", type=Path, help="UTF-8 text file(s) to check")
    p.add_argument("--strict", action="store_true",
                   help="also warn about every line that mixes directions outside "
                        "an isolate, even when no specific hazard is recognised")
    p.add_argument("--no-notes", action="store_true",
                   help="hide notes (balanced marks/isolates, ZWJ/ZWNJ, soft hyphen)")
    p.add_argument("--fix-out", metavar="FILE", type=Path,
                   help="write a copy with risky runs wrapped in isolates and unclosed "
                        "controls closed. One input file only; FILE must not exist. "
                        "Meant for plain text: in HTML or source code prefer markup "
                        "or review the result by hand")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.fix_out is not None:
        if len(args.files) != 1:
            print("error: --fix-out takes exactly one input file", file=sys.stderr)
            return 2
        if args.fix_out.exists():
            print(f"error: {args.fix_out} already exists; refusing to overwrite",
                  file=sys.stderr)
            return 2
    warnings = notes = 0
    for path in args.files:
        try:
            text = path.read_bytes().decode("utf-8", errors="replace")
        except OSError as exc:
            print(f"error: cannot read {path}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        findings, fixed = check_text(text, args.strict)
        for f in findings:
            if f.level == "note":
                notes += 1
                if args.no_notes:
                    continue
            else:
                warnings += 1
            print(f"{path}:{f.line}:{f.col}: {f.level}: {f.kind}: {f.message}")
        if args.fix_out is not None:
            try:
                with args.fix_out.open("x", encoding="utf-8", newline="") as fh:
                    fh.write(fixed)
            except OSError as exc:
                print(f"error: cannot write {args.fix_out}: {exc.strerror or exc}",
                      file=sys.stderr)
                return 2
            state = "changed" if fixed != text else "identical to the input"
            print(f"wrote {args.fix_out} ({state}); {path} was not modified")
    print(f"{warnings} warning(s), {notes} note(s)")
    return 1 if warnings else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
