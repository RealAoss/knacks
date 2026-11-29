#!/usr/bin/env python3
"""Scan a folder (and optionally saved git history text) before publishing.

Looks for things that should not leave your machine: email addresses,
user-home paths, private IP addresses and internal hostnames, API keys and
tokens, private-key blocks, .env files and large files. Also checks that a
README and a LICENSE exist and, when history text is supplied, that every
commit was made with the identity you expect.

Read-only: it opens files for reading and prints findings. It never writes,
deletes or changes anything, and it runs no git commands. The matched secret
is redacted in the output.

Exit code: 0 = nothing found, 1 = findings, 2 = usage or read error.
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
             ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea"}
ENV_OK_SUFFIXES = (".example", ".sample", ".template", ".dist", ".defaults")
RESERVED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net")
RESERVED_TLDS = (".example", ".test", ".invalid", ".localhost")
NOT_A_TLD = {"png", "jpg", "jpeg", "gif", "svg", "webp", "ico", "css", "js", "json",
             "html", "md", "py", "txt"}
PLACEHOLDER_USERS = {"name", "user", "username", "yourname", "your-name", "your_name",
                     "you", "me", "example", "someone", "public", "shared", "default",
                     "%username%", "all users", "xxx"}
PLACEHOLDER_SECRET_WORDS = {"password", "passwd", "pass", "secret", "token", "apikey",
                            "api_key", "api-key"}
PLACEHOLDER_SECRET_MARKS = ("example", "changeme", "change-me", "placeholder", "your_",
                            "your-", "xxxx", "****", "....", "${", "{{", "<", "%(")

TOKEN_KINDS = {"aws-access-key", "github-token", "slack-token", "google-api-key",
               "stripe-key", "sk-key", "jwt"}

# (kind, compiled pattern). When the pattern has a group, group 1 is the
# sensitive part; otherwise the whole match is.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("stripe-key", re.compile(r"\b[sr]k_live_[0-9A-Za-z]{16,}")),
    ("sk-key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("jwt", re.compile(
        r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")),
    ("url-credentials", re.compile(r"\b[A-Za-z][A-Za-z0-9+.\-]*://[^/\s:@]+:([^/\s:@]+)@")),
    # The name is checked by secret_name(); the value is the sensitive part.
    ("secret-assignment", re.compile(
        r"(?<![\w\-])(?P<name>[A-Za-z_][\w\-]*)[\"']?\s*[:=]\s*"
        r"[\"'](?P<value>[^\"'\s]{12,})[\"']")),
    ("email", re.compile(
        r"(?<![\w.+\-])([A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*"
        r"\.[A-Za-z]{2,})\b")),
    ("win-home-path", re.compile(
        r"(?i)\b[A-Z]:[\\/]{1,2}Users[\\/]{1,2}([^\\/\s\"'<>|:*?`,;)\]]+)")),
    ("unix-home-path", re.compile(r"(?<![\w.])/(?:home|Users)/([A-Za-z_][\w.\-]*)")),
    ("private-ip", re.compile(
        r"(?<![\d.])(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?!\d|\.\d)")),
    ("private-hostname", re.compile(
        r"(?i)(?<![\w.\-@])((?:[a-z0-9\-]+\.)+"
        r"(?:internal|corp|lan|local|intranet|localdomain))(?![\w\-(]|\.[\w\-])")),
]

SECRET_NAME = re.compile(r"(?i)api[_-]?key|secret|token|passwd|password")
NAME_PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
# Compound words that end in "key" and name a secret.
SECRET_KEY_WORDS = {"apikey", "privatekey", "secretkey", "accesskey", "signingkey",
                    "encryptionkey", "masterkey", "authkey", "clientkey", "licensekey"}
# Name parts that make a "key" something other than a secret: database and
# data-structure keys, translation keys, keyboard keys, public keys, and
# names that hold a key's name, id, path or type rather than the key itself.
NOT_SECRET_KEY_PARTS = {
    "primary", "foreign", "sort", "partition", "range", "hash", "cache", "lookup",
    "dict", "map", "group", "order", "row", "column", "unique", "composite",
    "idempotency", "i18n", "translation", "label", "message", "hot", "short",
    "shortcut", "public", "pub", "object", "bucket", "field", "attr", "attribute",
    "index", "name", "names", "path", "file", "type", "size", "length", "len",
    "format", "prefix", "suffix", "id", "ids", "store"}


WORDY_VALUE = re.compile(r"[a-z][a-z_.\-]*")


def secret_name(name: str, value: str = "") -> bool:
    """True for a name whose quoted value is likely a secret: it contains
    api_key, secret, token or password, or has "key" as a word of its own
    (signing_key, ENCRYPTION_KEY, accessKey) and no part that marks an
    ordinary key (primary_key, sort_key, key_name, public_key).

    For a "key" name, a lowercase variable called just `key` (usually a
    dictionary key) and a value that is a plain lowercase word or slug such
    as "long-number-loss" are not reported."""
    if SECRET_NAME.search(name):
        return True
    parts = [p.lower() for p in NAME_PART.findall(name)]
    if not ("key" in parts or any(p in SECRET_KEY_WORDS for p in parts)):
        return False
    if name in ("key", "_key") or WORDY_VALUE.fullmatch(value):
        return False
    return not any(p in NOT_SECRET_KEY_PARTS for p in parts)


IDENTITY_LINE = re.compile(r"^\s*(Author|Commit|Committer):\s*(.*?)\s*<([^<>]*)>")


@dataclass(frozen=True)
class Finding:
    where: str          # relative path, or the history label
    line: int           # 0 when the finding is about the file as a whole
    kind: str
    shown: str          # redacted, safe to print
    raw: str            # the real matched text; never printed


def mask(text: str, keep: int = 0) -> str:
    """Redact text, keeping at most `keep` leading characters."""
    keep = max(0, min(keep, len(text) // 4))
    return f"{text[:keep]}***({len(text)} chars)"


def redact(kind: str, sensitive: str, whole: str) -> str:
    if kind == "private-key":
        return "private key block header"
    if kind in TOKEN_KINDS:
        return mask(sensitive, 4)
    if kind == "email":
        local, _, domain = sensitive.partition("@")
        return f"{local[:1]}***@***.{domain.rsplit('.', 1)[-1]}"
    if kind in ("win-home-path", "unix-home-path"):
        return whole[: len(whole) - len(sensitive)] + sensitive[:1] + "***"
    if kind == "private-ip":
        return sensitive.split(".", 1)[0] + ".*.*.*"
    if kind == "private-hostname":
        return "***." + sensitive.rsplit(".", 1)[-1]
    return mask(sensitive, 0)


def _placeholder_secret(value: str) -> bool:
    low = value.lower()
    return (low in PLACEHOLDER_SECRET_WORDS or len(set(low)) <= 2
            or any(m in low for m in PLACEHOLDER_SECRET_MARKS))


def is_default_ignored(kind: str, sensitive: str) -> bool:
    """Built-in exceptions for documentation placeholders and public values."""
    low = sensitive.lower()
    if kind == "email":
        local, _, domain = low.partition("@")
        if domain in RESERVED_EMAIL_DOMAINS or domain.endswith(RESERVED_TLDS):
            return True
        if any(domain.endswith("." + d) for d in RESERVED_EMAIL_DOMAINS):
            return True
        if domain == "users.noreply.github.com" or local in ("noreply", "no-reply", "git"):
            return True
        return False
    if kind in ("win-home-path", "unix-home-path"):
        return low in PLACEHOLDER_USERS
    if kind in ("secret-assignment", "url-credentials"):
        return _placeholder_secret(sensitive)
    return False


def is_real(kind: str, sensitive: str) -> bool:
    """Checks that hold whether or not default ignores are enabled."""
    if kind == "email":
        return sensitive.rsplit(".", 1)[-1].lower() not in NOT_A_TLD
    if kind == "private-ip":
        a, b, c, d = (int(part) for part in sensitive.split("."))
        if max(a, b, c, d) > 255:
            return False
        # RFC 1918 ranges plus the carrier-grade NAT range (RFC 6598).
        return (a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)
                or (a == 100 and 64 <= b <= 127))
    if kind == "private-hostname":
        return sensitive.split(".", 1)[0].lower() not in ("self", "this", "cls")
    return True


class Allow:
    """Known false positives, loaded from an --allow file.

    One entry per line; blank lines and lines starting with # are ignored.
      path:GLOB   suppress every finding in files whose relative path matches
      kind:NAME   suppress every finding of that kind
      anything else: suppress findings whose matched text contains this text
                     (case-insensitive)
    """

    def __init__(self, lines: list[str] | None = None) -> None:
        self.paths: list[str] = []
        self.kinds: set[str] = set()
        self.texts: list[str] = []
        for raw in lines or []:
            entry = raw.strip()
            if not entry or entry.startswith("#"):
                continue
            if entry.startswith("path:"):
                self.paths.append(entry[5:].strip())
            elif entry.startswith("kind:"):
                self.kinds.add(entry[5:].strip())
            else:
                self.texts.append(entry.lower())

    def allows(self, f: Finding) -> bool:
        if f.kind in self.kinds:
            return True
        if any(fnmatch.fnmatch(f.where, g) for g in self.paths):
            return True
        raw = f.raw.lower()
        return any(t in raw for t in self.texts)


def scan_line(text: str, where: str, line: int, default_ignores: bool = True,
              skip_kinds: frozenset[str] = frozenset()) -> list[Finding]:
    found: list[Finding] = []
    for kind, pattern in PATTERNS:
        if kind in skip_kinds:
            continue
        for m in pattern.finditer(text):
            whole = m.group(0)
            if "value" in pattern.groupindex:
                if not secret_name(m.group("name"), m.group("value")):
                    continue
                sensitive = m.group("value")
            else:
                sensitive = m.group(1) if pattern.groups else whole
            if not is_real(kind, sensitive):
                continue
            if default_ignores and is_default_ignored(kind, sensitive):
                continue
            found.append(Finding(where, line, kind, redact(kind, sensitive, whole), whole))
    return found


def scan_text(text: str, where: str, default_ignores: bool = True) -> list[Finding]:
    found: list[Finding] = []
    for n, line in enumerate(text.splitlines(), 1):
        found.extend(scan_line(line, where, n, default_ignores))
    return found


def read_text(path: Path) -> str | None:
    """Return the file's text, or None when it looks binary."""
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def is_env_file(name: str) -> bool:
    low = name.lower()
    if low != ".env" and not low.startswith(".env.") and not low.endswith(".env"):
        return False
    return not low.endswith(ENV_OK_SUFFIXES)


def scan_tree(root: Path, max_bytes: int, default_ignores: bool = True,
              extra_skip: tuple[str, ...] = (), require_files: bool = True,
              never_scan: frozenset[Path] = frozenset()) -> list[Finding]:
    found: list[Finding] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, g) for g in extra_skip):
                continue
            if path.is_symlink() or path.resolve() in never_scan:
                continue
            if is_env_file(name):
                found.append(Finding(rel, 0, "env-file",
                                     "environment file; these usually hold secrets", name))
            try:
                size = path.stat().st_size
                if size > max_bytes:
                    found.append(Finding(
                        rel, 0, "large-file",
                        f"{size / 1_048_576:.1f} MB; contents not scanned", name))
                    continue
                text = read_text(path)
            except OSError as exc:
                found.append(Finding(rel, 0, "unreadable",
                                     f"could not read ({exc.strerror or exc})", name))
                continue
            if text is not None:
                found.extend(scan_text(text, rel, default_ignores))
    if require_files:
        top = [p.name.lower() for p in root.iterdir() if p.is_file()]
        if not any(n.startswith("readme") for n in top):
            found.append(Finding("(root)", 0, "missing-file", "no README at the top level",
                                 "README"))
        if not any(n.startswith(("license", "licence", "copying")) for n in top):
            found.append(Finding("(root)", 0, "missing-file",
                                 "no LICENSE at the top level", "LICENSE"))
    return found


def scan_history(text: str, label: str = "history", expect_email: str | None = None,
                 expect_name: str | None = None,
                 default_ignores: bool = True) -> list[Finding]:
    """Scan saved `git log` text. Identity lines are checked against the
    expected name/email instead of being reported as plain emails."""
    found: list[Finding] = []
    for n, line in enumerate(text.splitlines(), 1):
        ident = IDENTITY_LINE.match(line)
        if ident and (expect_email or expect_name):
            role, name, email = ident.groups()
            problems = []
            if expect_email and email.strip().lower() != expect_email.strip().lower():
                problems.append("email " + redact("email", email, email))
            if expect_name and name.strip() != expect_name.strip():
                problems.append("name " + mask(name, 1))
            if problems:
                found.append(Finding(label, n, "commit-identity",
                                     f"{role} is not the expected identity: "
                                     + ", ".join(problems), line))
            found.extend(scan_line(line, label, n, default_ignores,
                                   skip_kinds=frozenset({"email"})))
            continue
        for f in scan_line(line, label, n, default_ignores):
            if (f.kind == "email" and expect_email
                    and expect_email.strip().lower() in f.raw.lower()):
                continue
            found.append(f)
    return found


def format_finding(f: Finding) -> str:
    place = f"{f.where}:{f.line}" if f.line else f.where
    return f"{place}: {f.kind}: {f.shown}"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scan.py",
        description="Read-only pre-publication scan of a folder for personal data, "
                    "secrets and missing release files. Prints file:line: kind: "
                    "redacted-match. Exit 1 when anything is found.",
        epilog="Save history first, then scan it too:\n"
               "  git log --all -p --format=fuller > history.txt\n"
               "  scan.py . --history history.txt --expect-email someone@example.com\n"
               "Keep history.txt outside the folder being scanned, or it will be "
               "scanned as a file as well.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path, help="folder to scan (the repository root)")
    p.add_argument("--history", metavar="FILE",
                   help="saved `git log` text to scan as well; '-' reads standard input")
    p.add_argument("--expect-email",
                   help="the only author/committer email that should appear in --history")
    p.add_argument("--expect-name",
                   help="the only author/committer name that should appear in --history")
    p.add_argument("--allow", metavar="FILE", type=Path,
                   help="file of known false positives: 'path:GLOB', 'kind:NAME', or "
                        "text contained in the match; # starts a comment")
    p.add_argument("--exclude", metavar="GLOB", action="append", default=[],
                   help="relative path glob to skip (repeatable)")
    p.add_argument("--max-file-mb", type=float, default=5.0,
                   help="report files larger than this and skip their contents "
                        "(default 5)")
    p.add_argument("--no-default-ignores", action="store_true",
                   help="also report documentation placeholders (reserved example "
                        "domains, noreply addresses, user names such as 'name')")
    p.add_argument("--no-required-files", action="store_true",
                   help="do not check that README and LICENSE exist")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.folder
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return 2
    never: set[Path] = set()
    allow = Allow()
    try:
        if args.allow:
            allow = Allow(args.allow.read_text(encoding="utf-8-sig").splitlines())
            never.add(args.allow.resolve())
        history = None
        if args.history == "-":
            history = sys.stdin.read()
        elif args.history:
            hpath = Path(args.history)
            history = read_text(hpath)
            if history is None:
                print(f"error: {hpath} looks binary, not git log text", file=sys.stderr)
                return 2
            never.add(hpath.resolve())
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    defaults = not args.no_default_ignores
    findings = scan_tree(root, int(args.max_file_mb * 1_048_576), defaults,
                         tuple(args.exclude), not args.no_required_files,
                         frozenset(never))
    if history is not None:
        findings.extend(scan_history(history, "history", args.expect_email,
                                     args.expect_name, defaults))
    elif args.expect_email or args.expect_name:
        print("error: --expect-email/--expect-name need --history", file=sys.stderr)
        return 2

    kept = [f for f in findings if not allow.allows(f)]
    for f in kept:
        print(format_finding(f))
    suppressed = len(findings) - len(kept)
    notes = []
    if suppressed:
        notes.append(f"{suppressed} suppressed by --allow")
    if history is None:
        notes.append("git history not scanned (no --history given)")
    tail = f" ({'; '.join(notes)})" if notes else ""
    if kept:
        files = len({f.where for f in kept})
        print(f"{len(kept)} finding(s) in {files} location(s){tail}")
        return 1
    print(f"no findings{tail}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
