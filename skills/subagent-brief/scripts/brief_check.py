#!/usr/bin/env python3
"""Lint a draft brief written for another agent (or person) before sending it.

Looks for the five parts a brief needs, because the brief is the only
context its reader has:

  goal        what is wanted and why
  location    where to work: a folder, file, repository or URL
  boundaries  what must not be done or touched
  done        what finished looks like, in checkable terms
  report      what to send back and in what form

and warns about:

  vague-phrase     "fix everything", "as needed", "etc." and similar
  missing-context  "as discussed", "the file I mentioned": references to
                   something the reader has never seen
  no-verification  no step that checks the result (tests, a command, a
                   comparison)
  no-unverified    the report is not asked to say what was not verified

Notes (they do not change the exit code):

  boundary-unstated   nothing is said about writing outside a folder,
                      deleting, installing, the network, or version control
  no-known-facts      nothing about what is already known or ruled out
  leading-conclusion  the brief states the expected answer; leave it out
                      when an independent check is wanted

The checks are keyword matches. A brief can pass them and still be unclear,
and a good brief written in unusual words can fail them.

Read-only. Exit code: 0 = no warnings, 1 = warnings, 2 = usage or read
error. Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

LABEL = r"^\s*(?:[#>*\-\d.)\s]*)\**\s*"       # heading, list or bold prefix

ELEMENTS: dict[str, tuple[str, str]] = {
    "goal": (
        LABEL + r"(?:goal|objective|task|purpose|aim|outcome|what (?:i|we) "
                r"(?:want|need))\b"
        r"|\b(?:the goal is|your (?:task|job) is|i need you to|we need you to|"
        r"i want you to|please (?:find|write|build|add|review|check|investigate|"
        r"implement|fix|update|create|research|compare))\b",
        "state the goal: what is wanted, and what it is for"),
    "location": (
        LABEL + r"(?:where|location|working (?:dir|directory|folder)|workspace|"
                r"repo(?:sitory)?|project|files?|paths?)\b\**\s*(?::|$)"
        r"|(?:^|[\s`'\"(])(?:[A-Za-z]:[\\/]|~?/|\.{1,2}[\\/])[\w.\-]"
        r"|\bhttps?://\S+|`[^`\s]*[\\/][^`\s]*`",
        "say where to work: the folder, files, repository or URL"),
    "boundaries": (
        LABEL + r"(?:boundar\w+|constraints?|rules|limits|out of scope|"
                r"off[- ]limits|do not|don't|safety)\b"
        r"|\b(?:do not|don't|must not|never|read[- ]only|without (?:changing|"
        r"touching|deleting|installing)|only (?:write|edit|change|modify|touch|"
        r"inside|within)|nothing (?:else|outside)|out of scope|leave .{1,40} alone)\b",
        "set boundaries: what may be changed and what must not be touched"),
    "done": (
        LABEL + r"(?:done|definition of done|acceptance|success|deliverables?|"
                r"expected (?:output|result)s?|finish(?:ed)?|stop when)\b"
        r"|\b(?:done (?:means|looks like|when|is)|definition of done|"
        r"acceptance criteri\w+|success criteri\w+|(?:finished|complete|done) when|"
        r"you are (?:done|finished)|deliverables?|expected (?:output|result)s?|"
        r"stop when|must (?:still )?pass)\b",
        "say what done looks like, in terms that can be checked"),
    "report": (
        LABEL + r"(?:report|reply|response|return|output format|hand ?back|"
                r"what to send back|final (?:message|answer))\b"
        r"|\b(?:report (?:back|with|the|what|in)|reply with|respond with|"
        r"return (?:a|an|the|your|only)|send back|final report|in your "
        r"(?:report|reply|answer)|summar(?:y|ise|ize) (?:of )?(?:what|your)|"
        r"list (?:the|every|each|all) (?:files?|changes?|findings?))\b",
        "say what to send back: the form of the report and what it must include"),
}
VERIFY = re.compile(
    r"\b(?:verif\w+|tests?|re-?run|reproduc\w+|check(?:s|ed)? (?:that|by|with|it|the)|"
    r"confirm(?:s|ed)? (?:that|by|with)|compare|diff|lint|build (?:passes|must)|"
    r"exit code|assert\w*)\b", re.IGNORECASE)
UNVERIFIED = re.compile(
    r"\b(?:not (?:been )?(?:verified|tested|checked|run)|unverified|untested|"
    r"unchecked|could not (?:verify|check|test|run|confirm)|did not (?:verify|"
    r"check|test|run)|unable to (?:verify|check|test)|uncertain\w*|unsure|"
    r"not sure|assum(?:ed|ptions?)|guess(?:ed|es)?)\b", re.IGNORECASE)
KNOWN = re.compile(
    r"\b(?:already|so far|known|context|background|ruled out|tried|we know|"
    r"i know|currently|at the moment|existing)\b", re.IGNORECASE)
BOUNDARY_TOPICS = {
    "writing outside the working folder":
        r"\b(?:only (?:write|edit|change|modify|touch|inside|within)|"
        r"(?:write|edit|change|modify|touch)\w* (?:only|nothing|outside|anything)|"
        r"outside|read[- ]only|nowhere else|nothing else)\b",
    "deleting": r"\b(?:delet\w+|remov\w+|rm\b|overwrit\w+|destructive|read[- ]only)",
    "installing": r"\b(?:install\w*|dependenc\w+|packages?|read[- ]only)\b",
    "network use": r"\b(?:network|internet|online|download\w*|fetch\w*|web|"
                   r"offline|upload\w*|external)\b",
    "version control": r"\b(?:git|commit\w*|push\w*|branch\w*|pull request|merge)\b",
}
VAGUE = re.compile(
    r"\b(?:fix (?:everything|it all|all (?:the )?(?:bugs|issues|problems|errors))|"
    r"make (?:it|this|things) (?:work|better|good|nice|great|right)|"
    r"clean (?:it|things|everything|this) up|tidy (?:it |things )?up|"
    r"improve (?:it|things|everything|the code)|sort (?:it|this) out|"
    r"handle (?:it|everything|the rest)|take care of (?:it|everything)|"
    r"do (?:what|whatever) you think (?:is )?(?:best|right)|whatever it takes|"
    r"whatever is needed|as needed|as necessary|as appropriate|if necessary|"
    r"where (?:needed|appropriate)|and so on|and so forth|the usual|"
    r"you know what to do|use your judge?ment|asap)\b|\betc\.?(?!\w)",
    re.IGNORECASE)
MISSING_CONTEXT = re.compile(
    r"\b(?:as (?:discussed|mentioned|before|agreed|above|usual)|like (?:last time|"
    r"before)|same as (?:before|last time)|(?:the|that) (?:file|bug|issue|error|"
    r"thing|problem|approach|plan) (?:i|we) (?:mentioned|discussed|talked about|"
    r"saw)|see above|from earlier|you (?:already )?know)\b", re.IGNORECASE)
LEADING = re.compile(
    r"\b(?:confirm|verify|check|make sure) that\b.{0,60}\b(?:works?|is correct|"
    r"is right|is fine|is safe|passes|is good)\b"
    r"|\b(?:i|we) (?:think|believe|suspect|am sure|are sure|assume)\b"
    r"|\b(?:should be (?:fine|correct|ok|okay)|it is probably|the (?:bug|cause|"
    r"problem) is (?:in|that|the))\b", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    line: int      # 0 for the brief as a whole
    level: str     # "warning" or "note"
    kind: str
    message: str


def check(text: str) -> tuple[dict[str, int], list[Finding]]:
    """Return ({element: line where found, 0 if missing}, findings)."""
    lines = text.splitlines()
    out: list[Finding] = []
    elements: dict[str, int] = {}
    for name, (pattern, advice) in ELEMENTS.items():
        rx = re.compile(pattern, re.IGNORECASE)
        elements[name] = next((n for n, line in enumerate(lines, 1) if rx.search(line)), 0)
        if not elements[name]:
            out.append(Finding(0, "warning", f"missing-{name}", advice))

    for n, line in enumerate(lines, 1):
        for m in VAGUE.finditer(line):
            out.append(Finding(n, "warning", "vague-phrase",
                               f"'{m.group().lower()}': say exactly what, and how "
                               "the reader will know it is enough"))
        for m in MISSING_CONTEXT.finditer(line):
            out.append(Finding(n, "warning", "missing-context",
                               f"'{m.group().lower()}': the reader has not seen it; "
                               "put the content in the brief"))
        m = LEADING.search(line)
        if m:
            out.append(Finding(n, "note", "leading-conclusion",
                               f"'{m.group().lower()}': for an independent check, "
                               "leave your expected answer out"))

    if not VERIFY.search(text):
        out.append(Finding(0, "warning", "no-verification",
                           "no step that checks the result; name the tests, command "
                           "or comparison that shows the work is right"))
    if not UNVERIFIED.search(text):
        out.append(Finding(0, "warning", "no-unverified",
                           "ask the report to say what was not verified, not run, or "
                           "assumed"))
    if not KNOWN.search(text):
        out.append(Finding(0, "note", "no-known-facts",
                           "nothing about what is already known, tried or ruled out"))
    for topic, pattern in BOUNDARY_TOPICS.items():
        if not re.search(pattern, text, re.IGNORECASE):
            out.append(Finding(0, "note", "boundary-unstated",
                               f"nothing said about {topic}"))
    out.sort(key=lambda f: (f.level != "warning", f.line))
    return elements, out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="brief_check.py",
        description="Read-only lint of a draft brief for another agent: does it "
                    "state a goal, a working location, boundaries, a definition "
                    "of done and a report format; flags vague phrases, references "
                    "to context the reader lacks, and missing verification.",
        epilog="Keyword matching only: passing does not make a brief clear, and "
               "findings are prompts to reread, not errors.\n"
               "Exit code 1 means warnings; notes do not change the exit code.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", help="the brief as a text or Markdown file, or - for "
                                "standard input")
    p.add_argument("--no-notes", action="store_true", help="hide notes")
    p.add_argument("--json", action="store_true", help="print a JSON report")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.read()
        else:
            text = Path(args.file).read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    if not text.strip():
        print("error: the brief is empty", file=sys.stderr)
        return 2
    elements, findings = check(text)
    warnings = sum(f.level == "warning" for f in findings)
    notes = len(findings) - warnings
    if args.no_notes:
        findings = [f for f in findings if f.level == "warning"]
    if args.json:
        print(json.dumps({"file": args.file, "words": len(text.split()),
                          "elements": elements, "warnings": warnings, "notes": notes,
                          "findings": [asdict(f) for f in findings]}, indent=2))
        return 1 if warnings else 0
    for name, line in elements.items():
        print(f"{name + ':':<12}{'line ' + str(line) if line else 'not found'}")
    for f in findings:
        place = f"{args.file}:{f.line}" if f.line else args.file
        print(f"{place}: {f.level}: {f.kind}: {f.message}")
    print(f"{warnings} warning(s), {notes} note(s)")
    return 1 if warnings else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
