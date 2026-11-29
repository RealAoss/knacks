#!/usr/bin/env python3
"""Mask personal and secret values in text, and restore them afterwards.

  mask.py mask   INPUT --map MAP [--out FILE] [--name NAME ...]
  mask.py unmask INPUT --map MAP [--out FILE]

`mask` replaces each detected value with a stable placeholder such as
[EMAIL_1] (the same value always gets the same placeholder) and stores the
placeholder-to-value mapping in the file named by --map. `unmask` puts the
values back.

Detected by pattern: email addresses, phone numbers, payment card numbers
(Luhn-checked), IBANs (checksum-checked), IPv4 addresses, tokens and keys of
well-known shapes, private-key blocks, quoted values assigned to names such
as password or api_key, passwords inside URLs, and the user name in
C:\\Users\\<name>, /home/<name> and /Users/<name> paths. Names of people and
organisations are masked only when given with --name or --names-file.

What it writes: the mapping file, and the output file when --out is given.
Nothing else. It never changes the input, never replaces an existing output
file, and never prints the mapping. An existing mapping file is read and
reused; it is extended only when --update-map is given. The mapping holds
the original values, so keep it private and out of anything you share.

Placeholders are unambiguous. Text that is already shaped like a placeholder
with brackets ([EMAIL_1]) is refused. A name without brackets (EMAIL_1) in
the input is left alone, is never used for a new placeholder, and is kept in
the mapping as a literal, so `unmask` reports a name without brackets only
when `mask` produced it and the brackets were lost. Line endings are kept
byte for byte, also on standard input and output.

Pattern matching misses things. Read the masked text before sharing it.

Exit code: 0 = done, 1 = unmask met placeholders it could not restore,
2 = usage or file error. Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

KINDS = ("PRIVATE_KEY", "TOKEN", "SECRET", "EMAIL", "IBAN", "CARD", "IP", "PHONE",
         "USER", "NAME")
PLACEHOLDER = re.compile(r"\[(" + "|".join(KINDS) + r")_(\d+)\]")
BARE_PLACEHOLDER = re.compile(r"(?<![\[\w])(?:" + "|".join(KINDS) + r")_\d+(?![\]\w])")
MAP_FORMAT = "knacks-mask-map"
GENERIC_USERS = {"public", "default", "shared", "all users", "default user"}

PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"
    r".*?(?:-----END (?:[A-Z0-9]+ )*PRIVATE KEY-----|\Z)", re.DOTALL)
TOKENS = [re.compile(p) for p in (
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})",
    r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    r"\bAIza[0-9A-Za-z_\-]{35}",
    r"\b[sr]k_(?:live|test)_[0-9A-Za-z]{16,}",
    r"\bsk-[A-Za-z0-9_\-]{20,}",
    r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}",
)]
SECRETS = [re.compile(p) for p in (
    r"\b[A-Za-z][A-Za-z0-9+.\-]*://[^/\s:@]+:([^/\s:@]+)@",
    r"(?i)(?:api[_-]?key|secret|token|passwd|password)[\w\-]*[\"']?\s*[:=]\s*"
    r"[\"']([^\"'\s]{6,})[\"']",
)]
EMAIL = re.compile(
    r"(?<![\w.+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*"
    r"\.[A-Za-z]{2,}\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,3})?\b")
CARD = re.compile(r"(?<![\w\-])\d(?:[ \-]?\d){12,18}(?![\w\-])")
IPV4 = re.compile(r"(?<![\d.])\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?!\d|\.\d)")
PHONE = re.compile(r"(?<![\w+])\+?\(?\d[\d\-.() ]{6,}\d(?!\w)")
NOT_A_PHONE = re.compile(
    r"\d{4}[-.]\d{2}[-.]\d{2}"                 # a date, year first
    r"|\d{1,2}[-./]\d{1,2}[-./]\d{2,4}"        # a date, year last
    r"|\d{1,3}(?: \d{3})+(?:[.,]\d+)?"         # a number grouped in thousands
    r"|\d+\.\d+")                              # a decimal number
_SEG = r"[^\\/\s\"'<>|:*?`,;)\]]+"
WIN_USER = [
    re.compile(r"(?i)\b[A-Z]:[\\/]{1,2}Users[\\/]{1,2}(" + _SEG + r"(?: " + _SEG
               + r"){0,2})(?=[\\/])"),
    re.compile(r"(?i)\b[A-Z]:[\\/]{1,2}Users[\\/]{1,2}(" + _SEG + r")"),
]
UNIX_USER = re.compile(r"(?<![\w.])/(?:home|Users)/([A-Za-z_][\w.\-]*)")


class MaskError(Exception):
    """A problem to report to the user with exit code 2."""


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def iban_ok(text: str) -> bool:
    s = text.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def _phone_ok(text: str) -> bool:
    digits = sum(c.isdigit() for c in text)
    if text.startswith("+"):
        return 8 <= digits <= 15
    if not 9 <= digits <= 15 or text.isdigit():
        return False
    return not NOT_A_PHONE.fullmatch(text)


def _ip_ok(text: str) -> bool:
    parts = [int(p) for p in text.split(".")]
    return max(parts) <= 255 and parts not in ([127, 0, 0, 1], [0, 0, 0, 0])


def name_pattern(name: str) -> re.Pattern[str]:
    words = [re.escape(w) for w in name.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", re.IGNORECASE)


def find_spans(text: str, names: list[str], skip: frozenset[str] = frozenset()
               ) -> list[tuple[int, int, str]]:
    """Non-overlapping (start, end, kind) spans, in text order."""
    by_kind: dict[str, list[tuple[int, int]]] = {k: [] for k in KINDS}
    by_kind["PRIVATE_KEY"] = [m.span() for m in PRIVATE_KEY.finditer(text)]
    for pattern in TOKENS:
        by_kind["TOKEN"] += [m.span() for m in pattern.finditer(text)]
    for pattern in SECRETS:
        by_kind["SECRET"] += [m.span(1) for m in pattern.finditer(text)]
    by_kind["EMAIL"] = [m.span() for m in EMAIL.finditer(text)]
    for m in IBAN.finditer(text):
        candidate = m.group()      # drop trailing words the pattern swallowed
        while candidate and not iban_ok(candidate):
            candidate = candidate.rpartition(" ")[0]
        if candidate:
            by_kind["IBAN"].append((m.start(), m.start() + len(candidate)))
    by_kind["CARD"] = [
        m.span() for m in CARD.finditer(text)
        if 13 <= len(d := re.sub(r"\D", "", m.group())) <= 19 and luhn_ok(d)]
    by_kind["IP"] = [m.span() for m in IPV4.finditer(text) if _ip_ok(m.group())]
    by_kind["PHONE"] = [m.span() for m in PHONE.finditer(text) if _phone_ok(m.group())]
    users: list[tuple[int, int]] = []
    for pattern in (*WIN_USER, UNIX_USER):
        users += [m.span(1) for m in pattern.finditer(text)
                  if m.group(1).lower() not in GENERIC_USERS]
    by_kind["USER"] = sorted(users, key=lambda s: (s[0], -(s[1] - s[0])))
    for name in sorted({n.strip() for n in names if n.strip()}, key=len, reverse=True):
        by_kind["NAME"] += [m.span() for m in name_pattern(name).finditer(text)]

    taken: list[tuple[int, int, str]] = []
    for kind in KINDS:
        if kind in skip:
            continue
        for start, end in by_kind[kind]:
            if start < end and all(end <= s or start >= e for s, e, _ in taken):
                taken.append((start, end, kind))
    return sorted(taken)


def literal_names(text: str) -> set[str]:
    """Placeholder names without brackets (EMAIL_1) already present in text."""
    return set(BARE_PLACEHOLDER.findall(text))


def mask_text(text: str, entries: dict[str, str], names: list[str],
              skip: frozenset[str] = frozenset(),
              literal: frozenset[str] | set[str] = frozenset()
              ) -> tuple[str, dict[str, str], list[tuple[str, int]]]:
    """Return (masked text, complete mapping, [(kind, line)] per replacement).

    `entries` is an existing placeholder-to-value mapping; it is not changed.
    A new placeholder never reuses a name that already appears without
    brackets in the text (or in `literal`), so that `unmask` can tell a
    placeholder whose brackets were dropped from ordinary text.
    """
    if PLACEHOLDER.search(text):
        raise MaskError("the input already contains text shaped like a placeholder "
                        "(for example [EMAIL_1]); masking it again could not be "
                        "undone reliably")
    avoid = literal_names(text) | set(literal)
    mapping = dict(entries)
    by_value = {value: key for key, value in mapping.items()}
    counters = {k: 0 for k in KINDS}
    for key in mapping:
        m = PLACEHOLDER.fullmatch(key)
        counters[m.group(1)] = max(counters[m.group(1)], int(m.group(2)))
    out: list[str] = []
    seen: list[tuple[str, int]] = []
    pos = 0
    for start, end, kind in find_spans(text, names, skip):
        value = text[start:end]
        key = by_value.get(value)
        if key is None:
            counters[kind] += 1
            while f"{kind}_{counters[kind]}" in avoid:
                counters[kind] += 1
            key = f"[{kind}_{counters[kind]}]"
            mapping[key] = value
            by_value[value] = key
        out.append(text[pos:start])
        out.append(key)
        seen.append((key[1:].rsplit("_", 1)[0], text.count("\n", 0, start) + 1))
        pos = end
    out.append(text[pos:])
    return "".join(out), mapping, seen


def unmask_text(text: str, entries: dict[str, str],
                literal: frozenset[str] | set[str] = frozenset()
                ) -> tuple[str, list[str], list[str]]:
    """Return (restored text, unknown placeholders, placeholders without brackets).

    A name without brackets is reported only when `mask` produced it (its
    bracketed form is in `entries`) and it was not already present, without
    brackets, in a masked input (`literal`, kept in the mapping file).
    """
    unknown: list[str] = []

    def put_back(m: re.Match[str]) -> str:
        key = m.group(0)
        if key in entries:
            return entries[key]
        if key not in unknown:
            unknown.append(key)
        return key

    restored = PLACEHOLDER.sub(put_back, text)
    bare = sorted(name for name in literal_names(text)
                  if f"[{name}]" in entries and name not in literal)
    return restored, unknown, bare


def load_map(path: Path) -> dict[str, str]:
    return load_map_full(path)[0]


def load_map_full(path: Path) -> tuple[dict[str, str], set[str]]:
    """(entries, literal names) from a mapping file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise MaskError(f"cannot read mapping {path}: {exc.strerror or exc}") from None
    except ValueError:
        raise MaskError(f"{path} is not a mapping file written by this script") from None
    entries = data.get("entries") if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get("format") != MAP_FORMAT
            or not isinstance(entries, dict)
            or not all(isinstance(v, str) and PLACEHOLDER.fullmatch(k)
                       for k, v in entries.items())):
        raise MaskError(f"{path} is not a mapping file written by this script")
    literal = data.get("literal", [])
    if (not isinstance(literal, list)
            or not all(isinstance(n, str) and BARE_PLACEHOLDER.fullmatch(n)
                       for n in literal)):
        raise MaskError(f"{path} is not a mapping file written by this script")
    return entries, set(literal)


def _write_new(path: Path, text: str) -> None:
    """Create path with owner-only permissions; fail if it exists."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def save_map(path: Path, entries: dict[str, str], exists: bool,
             literal: set[str] | frozenset[str] = frozenset()) -> None:
    data: dict[str, object] = {"format": MAP_FORMAT, "version": 1, "entries": entries}
    if literal:
        data["literal"] = sorted(literal)
    body = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    try:
        if not exists:
            _write_new(path, body)
            return
        staged = path.with_name(path.name + ".new")
        _write_new(staged, body)
        os.replace(staged, path)
    except OSError as exc:
        raise MaskError(f"cannot write mapping {path}: {exc.strerror or exc}") from None


def read_input(source: str) -> str:
    try:
        if source == "-":
            # Bytes, so that line endings are kept exactly (no newline
            # translation); a replaced sys.stdin without a buffer is read as is.
            buffer = getattr(sys.stdin, "buffer", None)
            return buffer.read().decode("utf-8") if buffer else sys.stdin.read()
        return Path(source).read_bytes().decode("utf-8")
    except OSError as exc:
        raise MaskError(f"cannot read {source}: {exc.strerror or exc}") from None
    except UnicodeDecodeError:
        raise MaskError(f"{source} is not UTF-8 text") from None


def write_output(out: Path | None, text: str) -> None:
    if out is None:
        # Write UTF-8 bytes so that the platform does not translate line
        # endings (on Windows, text mode turns LF into CRLF and CRLF into
        # CR CR LF); a replaced sys.stdout without a buffer gets the text.
        buffer = getattr(sys.stdout, "buffer", None)
        if buffer is None:
            sys.stdout.write(text)
        else:
            sys.stdout.flush()
            buffer.write(text.encode("utf-8"))
            buffer.flush()
        return
    try:
        with out.open("x", encoding="utf-8", newline="") as fh:
            fh.write(text)
    except FileExistsError:
        raise MaskError(f"{out} already exists; refusing to overwrite") from None
    except OSError as exc:
        raise MaskError(f"cannot write {out}: {exc.strerror or exc}") from None


def _counts(seen: list[tuple[str, int]]) -> str:
    parts = []
    for kind in KINDS:
        lines = [line for k, line in seen if k == kind]
        if lines:
            shown = ", ".join(str(n) for n in sorted(set(lines))[:12])
            parts.append(f"  {kind}: {len(lines)} (line {shown})")
    return "\n".join(parts)


def cmd_mask(args: argparse.Namespace) -> int:
    names = list(args.name)
    if args.names_file:
        try:
            names += args.names_file.read_text(encoding="utf-8-sig").splitlines()
        except OSError as exc:
            raise MaskError(f"cannot read {args.names_file}: "
                            f"{exc.strerror or exc}") from None
    skip = frozenset(k.strip().upper() for part in args.skip for k in part.split(",")
                     if k.strip())
    if skip - set(KINDS):
        raise MaskError("unknown kind in --skip: " + ", ".join(sorted(skip - set(KINDS)))
                        + "; kinds are " + ", ".join(KINDS))
    if args.map is None and not args.dry_run:
        raise MaskError("--map FILE is required (or use --dry-run to only count)")
    text = read_input(args.input)
    exists = args.map is not None and args.map.exists()
    entries, literal = load_map_full(args.map) if exists else ({}, set())
    masked, mapping, seen = mask_text(text, entries, names, skip, literal)
    # Remember names such as EMAIL_1 that were in the input as ordinary text,
    # so that unmask does not mistake them for placeholders that lost their
    # brackets. Only names the mapping can produce matter.
    new_literal = literal | literal_names(text)
    added = len(mapping) - len(entries) + len(new_literal - literal)
    if args.dry_run:
        print(f"{len(seen)} value(s) would be masked; nothing was written")
        if seen:
            print(_counts(seen))
        return 0
    if args.out is not None and args.out.exists():
        raise MaskError(f"{args.out} already exists; refusing to overwrite")
    if exists and added and not args.update_map:
        raise MaskError(f"{args.map} exists and {added} new value(s) or literal "
                        "name(s) would be added to it; pass --update-map to extend "
                        "it, or name a new file")
    if not exists or added:
        save_map(args.map, mapping, exists, new_literal)  # before the text
    write_output(args.out, masked)
    state = "created" if not exists else "extended" if added else "reused, unchanged"
    print(f"masked {len(seen)} value(s); mapping {args.map} {state} "
          f"({len(mapping)} entries). Keep the mapping private.", file=sys.stderr)
    if seen:
        print(_counts(seen), file=sys.stderr)
    return 0


def cmd_unmask(args: argparse.Namespace) -> int:
    entries, literal = load_map_full(args.map)
    text = read_input(args.input)
    if args.out is not None and args.out.exists():
        raise MaskError(f"{args.out} already exists; refusing to overwrite")
    restored, unknown, bare = unmask_text(text, entries, literal)
    write_output(args.out, restored)
    if unknown:
        print("not restored, no such placeholder in the mapping: "
              + ", ".join(unknown), file=sys.stderr)
    if bare:
        print("not restored, placeholder written without its brackets: "
              + ", ".join(bare), file=sys.stderr)
    return 1 if unknown or bare else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mask.py",
        description="Mask personal and secret values in text with stable "
                    "placeholders such as [EMAIL_1], and restore them later from "
                    "a mapping file that you name and keep private.",
        epilog="Pattern matching misses things, and names are masked only when "
               "given with --name. Read the masked text before sharing it.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    m = sub.add_parser("mask", help="replace detected values with placeholders",
                       description="Replace detected values with placeholders. The "
                                   "masked text goes to standard output or --out; a "
                                   "count per kind goes to standard error.")
    m.add_argument("input", help="UTF-8 text file, or - for standard input")
    m.add_argument("--map", type=Path, metavar="FILE",
                   help="mapping file: created if missing, reused if present")
    m.add_argument("--update-map", action="store_true",
                   help="allow new values to be added to an existing mapping file "
                        "(existing entries are kept)")
    m.add_argument("--out", type=Path, metavar="FILE",
                   help="write the masked text here; the file must not exist")
    m.add_argument("--name", action="append", default=[], metavar="NAME",
                   help="a person or organisation name to mask (repeatable); "
                        "matched whole, ignoring case")
    m.add_argument("--names-file", type=Path, metavar="FILE",
                   help="file with one name to mask per line")
    m.add_argument("--skip", action="append", default=[], metavar="KINDS",
                   help="comma-separated kinds to leave alone, from: "
                        + ", ".join(KINDS))
    m.add_argument("--dry-run", action="store_true",
                   help="only count what would be masked, by kind and line; write "
                        "nothing")
    m.set_defaults(func=cmd_mask)

    u = sub.add_parser("unmask", help="put the original values back",
                       description="Replace placeholders with the values stored in "
                                   "the mapping. Exit code 1 when a placeholder in "
                                   "the text is not in the mapping.")
    u.add_argument("input", help="UTF-8 text file, or - for standard input")
    u.add_argument("--map", type=Path, metavar="FILE", required=True,
                   help="the mapping file written by `mask`")
    u.add_argument("--out", type=Path, metavar="FILE",
                   help="write the restored text here; the file must not exist")
    u.set_defaults(func=cmd_unmask)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except MaskError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
