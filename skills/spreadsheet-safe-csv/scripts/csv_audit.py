#!/usr/bin/env python3
"""Report cells in a CSV file that a spreadsheet is likely to change or run.

File-level kinds
  no-bom            UTF-8 with non-ASCII text and no byte order mark
  not-utf8          bytes that are not valid UTF-8 and no byte order mark
  utf16-separator   UTF-16 with a separator other than tab
  sep-line          the first line is a "sep=" hint
  ragged-row        a row with a different number of fields than the header

Cell-level kinds
  formula           starts with =, @, tab or carriage return, or with + or -
                    and is not a plain number: read as a formula
  leading-zero      digits with a leading zero: the zero is dropped
  long-number       12 or more digits: shown in scientific notation, and
                    digits after the 15th are replaced by zeros
  plus-dropped      a number with a leading plus sign: the sign is dropped
  scientific        looks like 1E5: becomes a number
  date-like         looks like a day and month, or a month name and a
                    number: becomes a date
  locale-number     a number with a comma, or with dots as thousands
                    separators: its value depends on regional settings
  newline           a line break inside the cell

The rules describe what spreadsheet programs commonly do on a default open.
They are heuristics: behaviour differs between programs, versions and
regional settings, and this script opens no spreadsheet program to check.

Read-only. Exit code: 0 = nothing found, 1 = findings, 2 = usage or read
error. Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|"
         r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
PLAIN_NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][+-]?\d+)?%?")
LEADING_ZERO = re.compile(r"[+-]?0\d+")
LONG_NUMBER = re.compile(r"[+-]?\d{12,}")
PLUS_NUMBER = re.compile(r"\+\d+(?:\.\d+)?")
SCIENTIFIC = re.compile(r"[+-]?\d+(?:\.\d+)?[eE][+-]?\d+")
NUMERIC_DATE = re.compile(r"(\d{1,2})([-/.])(\d{1,2})(?:\2(\d{2}|\d{4}))?")
MONTH_DATE = re.compile(
    rf"{MONTH}[ \-/.]?\d{{1,4}}|\d{{1,2}}[ \-/.]?{MONTH}(?:[ \-/.]?\d{{2,4}})?",
    re.IGNORECASE)
LOCALE_NUMBER = re.compile(r"[+-]?(?:\d+,\d+|\d{1,3}(?:,\d{3})+(?:\.\d+)?|"
                           r"\d{1,3}(?:\.\d{3}){2,}(?:,\d+)?)")

MESSAGES = {
    "formula": "read as a formula",
    "leading-zero": "leading zero is dropped when the cell becomes a number",
    "long-number-display": "12 to 15 digits: shown in scientific notation "
                           "unless the column is formatted",
    "long-number-loss": "more than 15 digits: digits after the 15th become zeros",
    "plus-dropped": "the plus sign is dropped when the cell becomes a number",
    "scientific": "read as a number in scientific notation",
    "date-like": "read as a date; day and month order depends on regional settings",
    "locale-number": "value depends on the regional decimal and thousands "
                     "separators",
    "newline": "line break inside the cell; line-based tools and some importers "
               "split the row here",
}


@dataclass(frozen=True)
class Finding:
    row: int          # 1 = header row; 0 for the file as a whole
    column: int       # 1-based; 0 when not about one cell
    column_letter: str
    header: str
    kind: str
    value: str        # ascii()-escaped, shortened
    message: str


def column_letter(n: int) -> str:
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def cell_kinds(value: str) -> list[tuple[str, str]]:
    """(kind, message) pairs for one cell; empty when nothing is risky."""
    found: list[tuple[str, str]] = []
    if "\n" in value or "\r" in value:
        found.append(("newline", MESSAGES["newline"]))
    s = value.strip(" ")
    if not s or s in ("-", "+"):
        return found
    if value[0] in "=@\t\r" or (value[0] in "+-" and not PLAIN_NUMBER.fullmatch(s)):
        return found + [("formula", MESSAGES["formula"])]
    if LEADING_ZERO.fullmatch(s):
        kind = "leading-zero"
    elif LONG_NUMBER.fullmatch(s):
        digits = len(s.lstrip("+-"))
        key = "long-number-loss" if digits > 15 else "long-number-display"
        return found + [("long-number", MESSAGES[key])]
    elif PLUS_NUMBER.fullmatch(s):
        kind = "plus-dropped"
    elif SCIENTIFIC.fullmatch(s):
        kind = "scientific"
    elif _date_like(s):
        kind = "date-like"
    elif LOCALE_NUMBER.fullmatch(s):
        kind = "locale-number"
    else:
        return found
    return found + [(kind, MESSAGES[kind])]


def _date_like(s: str) -> bool:
    if MONTH_DATE.fullmatch(s):
        return True
    m = NUMERIC_DATE.fullmatch(s)
    if not m:
        return False
    a, sep, b, year = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
    if sep == "." and year is None:
        return False            # 1.5 is a decimal number, not a date
    return 1 <= a <= 31 and 1 <= b <= 31 and (a <= 12 or b <= 12)


def decode(data: bytes) -> tuple[str, str, bool, bool]:
    """(text, encoding label, has BOM, valid)."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace"), "utf-8", True, True
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace"), "utf-16", True, True
    try:
        return data.decode("utf-8"), "utf-8", False, True
    except UnicodeDecodeError:
        return data.decode("latin-1"), "unknown", False, False


def sniff_delimiter(line: str) -> str:
    counts = {d: line.count(d) for d in (",", ";", "\t", "|")}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] else ","


def audit(data: bytes, delimiter: str | None = None) -> tuple[dict, list[Finding]]:
    """Audit CSV bytes. Returns (file facts, findings)."""
    findings: list[Finding] = []

    def whole(kind: str, message: str, row: int = 0) -> None:
        findings.append(Finding(row, 0, "", "", kind, "", message))

    text, encoding, bom, valid = decode(data)
    if not valid:
        whole("not-utf8", "not valid UTF-8 and no byte order mark; the encoding "
                          "is unknown and non-ASCII text may be misread")
    elif not bom and not text.isascii():
        whole("no-bom", "UTF-8 with non-ASCII text and no byte order mark; Excel "
                        "may read it in the local legacy code page")
    first, _, rest = text.partition("\n")
    sep_line = re.fullmatch(r"sep=(.)\r?", first)
    if sep_line:
        whole("sep-line", "first line is a 'sep=' hint; Excel uses it, other "
                          "programs read it as data; rows are numbered after it")
        text = rest
        delimiter = delimiter or sep_line.group(1)
    delimiter = delimiter or sniff_delimiter(text.partition("\n")[0])
    if encoding == "utf-16" and delimiter != "\t":
        whole("utf16-separator", "UTF-16 with a separator other than tab; Excel "
                                 "usually puts each row in a single column")
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    header = rows[0] if rows else []
    for r, row in enumerate(rows, 1):
        if not any(row):
            continue
        if len(row) != len(header):
            whole("ragged-row", f"{len(row)} field(s), the header has {len(header)}", r)
        for c, value in enumerate(row, 1):
            for kind, message in cell_kinds(value):
                shown = ascii(value if len(value) <= 30 else value[:30] + "...")
                findings.append(Finding(
                    r, c, column_letter(c), header[c - 1] if c <= len(header) else "",
                    kind, shown, message))
    facts = {"encoding": encoding, "bom": bom, "delimiter": delimiter,
             "rows": len(rows), "columns": len(header)}
    return facts, findings


def format_finding(path: str, f: Finding) -> str:
    if not f.column:
        place = f"{path}:R{f.row}" if f.row else path
        return f"{place}: {f.kind}: {f.message}"
    head = f" {ascii(f.header)}" if f.header and f.row > 1 else ""
    return (f"{path}:R{f.row}:C{f.column} ({f.column_letter}{head}): {f.kind}: "
            f"{f.value}: {f.message}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csv_audit.py",
        description="Read-only audit of a CSV file for cells that a spreadsheet "
                    "program is likely to run as a formula or silently change: "
                    "leading zeros, long digit strings, date-like and "
                    "locale-dependent values, and encoding problems.",
        epilog="Output: file:Rrow:Ccolumn (letter 'header'): kind: value: message. "
               "Row 1 is the header.\nHeuristics; see the module docstring for the "
               "kinds. Exit code 1 means findings.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", type=Path, help="the CSV file")
    p.add_argument("--delimiter", metavar="CHAR",
                   help="field separator; 'tab' for a tab. Default: guessed from "
                        "the first line among comma, semicolon, tab and |")
    p.add_argument("--max-list", type=int, default=20, metavar="N",
                   help="list at most N findings per kind (default 20, 0 = all); "
                        "the counts still include everything")
    p.add_argument("--json", action="store_true",
                   help="print a JSON report with every finding")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    delimiter = "\t" if args.delimiter in ("tab", "\\t") else args.delimiter
    if delimiter is not None and len(delimiter) != 1:
        print("error: --delimiter takes one character, or 'tab'", file=sys.stderr)
        return 2
    try:
        data = args.file.read_bytes()
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    if b"\x00" in data[:4096] and data[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        print(f"error: {args.file} looks binary, or is UTF-16 without a byte "
              "order mark", file=sys.stderr)
        return 2
    try:
        facts, findings = audit(data, delimiter)
    except csv.Error as exc:
        print(f"error: cannot parse {args.file} as CSV: {exc}", file=sys.stderr)
        return 2
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.kind] = counts.get(f.kind, 0) + 1
    if args.json:
        print(json.dumps({"file": str(args.file), **facts, "counts": counts,
                          "findings": [asdict(f) for f in findings]}, indent=2))
        return 1 if findings else 0
    shown: dict[str, int] = {}
    for f in findings:
        shown[f.kind] = shown.get(f.kind, 0) + 1
        if not args.max_list or shown[f.kind] <= args.max_list:
            print(format_finding(str(args.file), f))
    for kind, n in counts.items():
        if args.max_list and n > args.max_list:
            print(f"{kind}: {n - args.max_list} more not shown")
    name = {"\t": "tab"}.get(facts["delimiter"], repr(facts["delimiter"]))
    print(f"{facts['rows']} row(s), {facts['columns']} column(s), separator {name}, "
          f"{facts['encoding']}{' with BOM' if facts['bom'] else ', no BOM'}")
    if not findings:
        print("no findings")
        return 0
    print(f"{len(findings)} finding(s): "
          + ", ".join(f"{k} {n}" for k, n in sorted(counts.items())))
    return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
