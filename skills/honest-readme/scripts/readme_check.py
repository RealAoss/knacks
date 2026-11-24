#!/usr/bin/env python3
"""Advisory lint for a README or release notes written in Markdown.

Kinds
  missing-section    no heading for install, usage, limits or licence
  no-summary         nothing between the title and the first section that
                     says what the project is
  no-example         no code block at all
  hype               promotional or absolute wording (a fixed word list)
  unmeasured-number  a percentage or an "N times faster" claim with no word
                     nearby about how it was measured
  prompt-in-code     a code block whose lines start with a shell prompt, so
                     the block does not paste cleanly
  dead-link          a relative link or image whose target does not exist
  install-claim      an install command that names a package index; a
                     reminder to confirm the package is published there
                     (this script does not use the network)

Every finding is a place to look, not a verdict. The script reads words and
structure. It cannot tell whether an example was really run, whether a
number is true, or whether the limits section is complete.

Read-only. Exit code: 0, also when there are findings, unless --strict is
given (then 1 when there are findings); 2 = usage or read error.
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SECTIONS = {
    "install": r"install|setup|set up|getting started|quick ?start|requirements",
    "usage": r"usage|using|use|example|quick ?start|getting started|how to|running|"
             r"tutorial",
    "limits": r"limit|known (?:issue|problem|failure|bug)|caveat|non-goal|"
              r"not (?:do|tested|supported|covered)|scope|does not|out of scope",
    "license": r"licen[sc]e|copying",
}
SECTION_HINT = {
    "install": "Install, Setup, Getting started, Requirements",
    "usage": "Usage, Example, Quick start, How to",
    "limits": "Limits, Known issues, Scope, Non-goals",
    "license": "License, Licence",
}
NEGATED = re.compile(r"(?:\b(?:no|not|never|without|nor)|n't)\s+(?:\w+\s+){0,2}$",
                     re.IGNORECASE)
INLINE_CODE = re.compile(r"`[^`]*`")
HYPE = (
    r"blazing(?:ly)?(?:[ -]fast)?|lightning[ -]fast|revolutionary|revolutioni[sz]\w+|"
    r"game[ -]chang\w+|cutting[ -]edge|state[ -]of[ -]the[ -]art|world[ -]class|"
    r"best[ -]in[ -]class|seamless(?:ly)?|effortless(?:ly)?|supercharg\w+|"
    r"next[ -]gen(?:eration)?|unparalleled|unmatched|unrivall?ed|magic(?:al(?:ly)?)?|"
    r"production[ -]ready|enterprise[ -]grade|military[ -]grade|battle[ -]tested|"
    r"rock[ -]solid|bullet[ -]?proof|fool[ -]?proof|flawless(?:ly)?|"
    r"powerful|incredibl[ey]|amazing(?:ly)?|awesome|ultimate|"
    r"bug[ -]free|zero bugs|never fails|always works|guaranteed?|"
    r"100 ?% (?:accurate|accuracy|reliable|safe|secure|correct)|"
    r"works (?:everywhere|out of the box)|fully tested|perfect(?:ly)?"
)
HYPE_RE = re.compile(rf"(?<![\w-])(?:{HYPE})(?![\w-])", re.IGNORECASE)
NUMBER_CLAIM = re.compile(
    r"\d+(?:[.,]\d+)?\s?%|\b\d+(?:\.\d+)?\s?x\s+(?:faster|smaller|better|more|less)\b"
    r"|\b\d+(?:\.\d+)?\s+times\s+(?:faster|smaller|better|more|less)\b", re.IGNORECASE)
MEASURED = re.compile(
    r"measur|benchmark|tested on|evaluat|data ?set|sample|\bn ?= ?\d|out of \d|"
    r"\bof \d+\b|\d+ ?/ ?\d+|method|blind|dev set|hardware|machine|median|\bmean\b|"
    r"average|\bruns?\b|reproduc|script|command|coverage report|see \[", re.IGNORECASE)
PROMPT = re.compile(r"^\s*(?:\$ |> |PS(?: [^>]*)?> |[A-Za-z]:\\[^>]*> ?)")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
SCHEME = re.compile(r"^(?:[a-z][a-z0-9+.\-]*:|//|#)", re.IGNORECASE)
INDEX_INSTALL = re.compile(
    r"\b(pip3?|pipx|uv pip|npm|pnpm|yarn|cargo|gem|brew)\s+"
    r"(?:install|add|i)\s+(?:-{1,2}[\w-]+\s+)*([A-Za-z0-9@][\w.@/\-]*)")
BADGE = re.compile(r"^\s*(?:\[?!\[[^\]]*\]\([^)]*\)\]?(?:\([^)]*\))?\s*)+$")


@dataclass(frozen=True)
class Finding:
    line: int      # 0 for the file as a whole
    kind: str
    message: str


def split_markdown(text: str) -> tuple[list[tuple[int, str]], list[list[tuple[int, str]]]]:
    """Return (prose lines, code blocks), each line as (line number, text)."""
    prose: list[tuple[int, str]] = []
    blocks: list[list[tuple[int, str]]] = []
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        m = FENCE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            blocks.append([])
        elif fence is not None and m and m.group(1).startswith(fence) \
                and not m.group(2).strip():
            fence = None
        elif fence is not None:
            blocks[-1].append((n, line))
        else:
            prose.append((n, line))
    return prose, blocks


def headings(prose: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """(line, level, title) for ATX and underlined headings."""
    found = []
    for i, (n, line) in enumerate(prose):
        m = HEADING.match(line)
        if m:
            found.append((n, len(m.group(1)), m.group(2)))
        elif (i and prose[i - 1][1].strip() and re.fullmatch(r"\s{0,3}(=+|-{2,})\s*", line)
              and prose[i - 1][0] == n - 1 and not HEADING.match(prose[i - 1][1])):
            found.append((n - 1, 1 if "=" in line else 2, prose[i - 1][1].strip()))
    return sorted(found)


def check(text: str, base: Path | None = None) -> list[Finding]:
    """Lint Markdown text. `base` is the folder relative links start from."""
    out: list[Finding] = []
    prose, blocks = split_markdown(text)
    heads = headings(prose)
    head_lines = {n for n, _, _ in heads}

    titles = " \n ".join(t.lower() for _, _, t in heads)
    for name, pattern in SECTIONS.items():
        if not re.search(rf"(?<![a-z])(?:{pattern})", titles):
            out.append(Finding(0, "missing-section",
                               f"no heading about {name} (for example: "
                               f"{SECTION_HINT[name]})"))

    # Something that says what this is, before the first section.
    first_sub = next((n for n, level, _ in heads[1:] if level >= 1), None)
    start = heads[0][0] if heads else 0
    intro = [line for n, line in prose
             if n > start and (first_sub is None or n < first_sub)
             and line.strip() and n not in head_lines
             and not BADGE.match(line) and not re.fullmatch(r"\s{0,3}(=+|-+)\s*", line)]
    if not heads or len(" ".join(intro).split()) < 8:
        out.append(Finding(start, "no-summary",
                           "say what the project is in a sentence or two under the "
                           "title, before the first section"))

    if not blocks:
        out.append(Finding(0, "no-example", "no code block; show one real command "
                                            "or call with its real output"))

    plain = [(n, INLINE_CODE.sub(" ", line)) for n, line in prose]
    for n, line in plain:
        for m in HYPE_RE.finditer(line):
            if NEGATED.search(line[:m.start()]):
                continue
            out.append(Finding(n, "hype", f"'{m.group().lower()}': replace with what "
                                          "it does, or with a measured fact"))

    # Percentages and speed-ups need a nearby word about how they were measured.
    by_line = dict(prose)
    for n, line in prose:
        m = NUMBER_CLAIM.search(line)
        if not m:
            continue
        near = " ".join(by_line.get(k, "") for k in range(n - 3, n + 4))
        near = near.replace(m.group(), " ", 1)
        if not MEASURED.search(near):
            out.append(Finding(n, "unmeasured-number",
                               f"'{m.group().strip()}' with nothing nearby about how "
                               "it was measured, on what, and how many cases"))

    for block in blocks:
        hits = [(n, line) for n, line in block if PROMPT.match(line)]
        if hits:
            out.append(Finding(hits[0][0], "prompt-in-code",
                               f"{len(hits)} line(s) in this block start with a shell "
                               "prompt; a copied block will not run as pasted"))
    code_lines = [pair for block in blocks for pair in block]
    code_lines += [(n, span) for n, line in prose for span in INLINE_CODE.findall(line)]
    for n, line in code_lines:
        m = INDEX_INSTALL.search(PROMPT.sub("", line))
        if m and not re.search(r"git\+|://|\s-r\s|\s-e\s|\s\.(?:\s|$)|[\\/]", line):
            out.append(Finding(n, "install-claim",
                               f"'{m.group(1)} ... {m.group(2)}' installs from a "
                               "package index; confirm the package is published "
                               "there under that name (not checked here)"))

    if base is not None:
        targets = [(n, m.group(1)) for n, line in plain for m in LINK.finditer(line)]
        targets += [(n, m.group(1)) for n, line in plain
                    if (m := REF_DEF.match(line))]
        for n, target in targets:
            if SCHEME.match(target):
                continue
            rel = re.split(r"[#?]", target, maxsplit=1)[0]
            if rel and not (base / rel.replace("%20", " ")).exists():
                out.append(Finding(n, "dead-link", f"'{rel}' does not exist relative "
                                                   "to this file"))
    return sorted(out, key=lambda f: (f.line, f.kind))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="readme_check.py",
        description="Read-only, advisory lint of a Markdown README or release "
                    "notes: missing sections, hype wording, percentages with no "
                    "mention of how they were measured, shell prompts in code "
                    "blocks, dead relative links.",
        epilog="Findings are places to look, not verdicts; the script cannot tell "
               "whether a claim is true.\nExit code is 0 unless --strict is given.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", type=Path, help="the Markdown file, usually README.md")
    p.add_argument("--strict", action="store_true",
                   help="exit with code 1 when there are findings")
    p.add_argument("--no-links", action="store_true",
                   help="do not check that relative link targets exist")
    p.add_argument("--json", action="store_true", help="print a JSON report")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = args.file.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    findings = check(text, None if args.no_links else args.file.resolve().parent)
    code = 1 if findings and args.strict else 0
    if args.json:
        print(json.dumps({"file": str(args.file), "advisory": True,
                          "findings": [asdict(f) for f in findings]}, indent=2))
        return code
    for f in findings:
        place = f"{args.file}:{f.line}" if f.line else str(args.file)
        print(f"{place}: {f.kind}: {f.message}")
    print(f"{len(findings)} advisory finding(s)" if findings else "no findings")
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
