#!/usr/bin/env python3
"""Check that an amount in figures and the same amount in ENGLISH words agree.

  check_amount.py 1234.56 "One thousand two hundred thirty-four dollars and fifty-six cents only"
  check_amount.py 1250.500 "One thousand two hundred and fifty dinars and five hundred fils" --currency KWD
  check_amount.py 980.00 "Nine hundred eighty and 00/100 dollars"

It parses the words back into a number with a small English parser and
compares that with the figure. It understands cardinal numbers up to the
trillions, "and", hyphens, a major and a minor currency unit, cheque-style
fractions (56/100), "point" decimals, and filler words such as "only".

An amount below one major unit written with the minor unit alone, such as
"seventy-five cents", is only understood when --currency is given.

It does NOT verify Arabic or any other language: a words string containing
Arabic letters is rejected with exit code 2, never reported as agreeing.
It does not handle lakh/crore or ordinals.

Read-only: it reads its arguments and prints a verdict.
Exit code: 0 = agree, 1 = disagree, 2 = could not parse or usage error.
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9}
TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90}
SCALES = {"thousand": 10 ** 3, "million": 10 ** 6, "billion": 10 ** 9,
          "trillion": 10 ** 12}
ZERO = {"zero", "nil", "no"}
POINT_DIGITS = {"zero": "0", **{w: str(v) for w, v in UNITS.items()}}
NUMBER_WORDS = set(UNITS) | set(TEENS) | set(TENS) | set(SCALES) | ZERO | {"hundred"}
MULTIPLIERS = set(SCALES) | {"hundred"}
FILLERS = {"only", "exactly", "just"}
SIGNS = {"minus", "negative"}
MISSPELLINGS = {"fourty": "forty", "ninty": "ninety", "forteen": "fourteen",
                "ninteen": "nineteen", "fivety": "fifty", "eightteen": "eighteen",
                "thousands": "thousand", "hundreds": "hundred", "millions": "million"}

# code: (major singular, major plural, minor singular, minor plural, decimals)
CURRENCIES: dict[str, tuple[set[str], set[str], set[str], set[str], int]] = {
    "USD": ({"dollar"}, {"dollars"}, {"cent"}, {"cents"}, 2),
    "EUR": ({"euro"}, {"euros", "euro"}, {"cent"}, {"cents", "cent"}, 2),
    "GBP": ({"pound"}, {"pounds"}, {"penny"}, {"pence"}, 2),
    "AED": ({"dirham"}, {"dirhams"}, {"fils"}, {"fils"}, 2),
    "SAR": ({"riyal"}, {"riyals"}, {"halala", "halalah"}, {"halalas", "halalahs"}, 2),
    "QAR": ({"riyal"}, {"riyals"}, {"dirham"}, {"dirhams"}, 2),
    "EGP": ({"pound"}, {"pounds"}, {"piastre"}, {"piastres"}, 2),
    "ILS": ({"shekel"}, {"shekels"}, {"agora"}, {"agorot"}, 2),
    "KWD": ({"dinar"}, {"dinars"}, {"fils"}, {"fils"}, 3),
    "BHD": ({"dinar"}, {"dinars"}, {"fils"}, {"fils"}, 3),
    "JOD": ({"dinar"}, {"dinars"}, {"fils"}, {"fils"}, 3),
    "TND": ({"dinar"}, {"dinars"}, {"millime"}, {"millimes"}, 3),
    "OMR": ({"rial"}, {"rials"}, {"baisa", "baiza"}, {"baisa", "baiza", "baisas"}, 3),
    "JPY": ({"yen"}, {"yen"}, set(), set(), 0),
}

TOKEN = re.compile(r"\d+\s*/\s*\d+|\d+(?:\.\d+)?|[a-z]+")
ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")
UNHYPHENATED = re.compile(
    r"\b(" + "|".join(TENS) + r")\s+(" + "|".join(UNITS) + r")\b")
# A figure: an optional minus and an optional currency sign or three-letter
# code before the number (in either order), or a code after it; digits with
# optional thousands grouping by commas or by spaces (not mixed), and at most
# one '.' decimal point. Nothing else is accepted, nothing is stripped.
_NUMBER = (r"(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
           r"(?:\.\d+)?")
_SYMBOL = r"[$\u20ac\u00a3\u00a5]"
FIGURE = re.compile(
    r"(?P<minus1>-)?"
    r"(?:(?P<symbol>" + _SYMBOL + r")\s?|(?P<code>[A-Z]{3})\s?)?"
    r"(?P<minus2>-)?"
    r"(?P<number>" + _NUMBER + r")"
    r"(?:\s?(?P<code_after>[A-Z]{3}))?")


class ParseError(ValueError):
    """The words or the figure could not be understood."""


class UnsupportedLanguage(ParseError):
    """The words are not English."""


@dataclass
class Parsed:
    value: Decimal
    major: int
    minor: int | None = None            # in minor units, e.g. cents
    major_units: list[str] = field(default_factory=list)
    minor_units: list[str] = field(default_factory=list)
    fraction: bool = False              # minor part was written as n/d
    warnings: list[str] = field(default_factory=list)


def _below_100(tokens: list[str], i: int) -> tuple[int | None, int]:
    if i >= len(tokens):
        return None, i
    t = tokens[i]
    if t in TENS:
        if i + 1 < len(tokens) and tokens[i + 1] in UNITS:
            return TENS[t] + UNITS[tokens[i + 1]], i + 2
        return TENS[t], i + 1
    if t in TEENS:
        return TEENS[t], i + 1
    if t in UNITS:
        return UNITS[t], i + 1
    if t in ("a", "an"):
        return 1, i + 1
    return None, i


def _below_1000(tokens: list[str], i: int) -> tuple[int, int]:
    x, j = _below_100(tokens, i)
    if x is None:
        raise ParseError(f"expected a number word, found {tokens[i]!r}"
                         if i < len(tokens) else "number words end unexpectedly")
    if j < len(tokens) and tokens[j] == "hundred":
        value, j = x * 100, j + 1
        k = j + 1 if j < len(tokens) and tokens[j] == "and" else j
        y, k2 = _below_100(tokens, k)
        if y is not None:
            return value + y, k2
        if k != j:
            raise ParseError("'and' after 'hundred' must be followed by a number "
                             "below one hundred")
        return value, j
    return x, j


def words_to_int(tokens: list[str]) -> int:
    """Parse English cardinal number words (already lower-case, no hyphens)."""
    if not tokens:
        raise ParseError("no number words")
    if len(tokens) == 1 and tokens[0] in ZERO:
        return 0
    total, i, last_scale, first = 0, 0, None, True
    while i < len(tokens):
        after_and = False
        if tokens[i] == "and":
            if first or i + 1 >= len(tokens):
                raise ParseError("misplaced 'and'")
            after_and, i = True, i + 1
        value, i = _below_1000(tokens, i)
        if i < len(tokens) and tokens[i] in SCALES:
            scale = SCALES[tokens[i]]
            if after_and:
                raise ParseError(f"'and' cannot come before a {tokens[i]} group")
            if value > 999:
                raise ParseError(f"{value} {tokens[i]} is not a standard form")
            if last_scale is not None and scale >= last_scale:
                raise ParseError(f"{tokens[i]!r} is out of order")
            total, last_scale, i = total + value * scale, scale, i + 1
        else:
            if i != len(tokens):
                raise ParseError(f"unexpected {tokens[i]!r} in the number")
            if last_scale is not None and value > 999:
                raise ParseError("a 'hundred' count above nine cannot follow "
                                 "a larger group")
            if after_and and value >= 100:
                raise ParseError("'and' may only introduce a number below one hundred")
            total += value
        first = False
    return total


def _number_value(tokens: list[str]) -> Decimal:
    if "point" in tokens:
        at = tokens.index("point")
        digits = tokens[at + 1:]
        if not digits or any(d not in POINT_DIGITS for d in digits):
            raise ParseError("after 'point' expected single digits (zero to nine)")
        whole = words_to_int(tokens[:at])
        return Decimal(f"{whole}." + "".join(POINT_DIGITS[d] for d in digits))
    return Decimal(words_to_int(tokens))


def parse_words(text: str, decimals: int = 2) -> Parsed:
    """Parse an English amount in words into a Decimal."""
    if ARABIC.search(text):
        raise UnsupportedLanguage(
            "the words contain Arabic script; this script verifies English only "
            "and has NOT checked this amount")
    low = text.lower()
    warnings = []
    for m in UNHYPHENATED.finditer(low):
        warnings.append(f"write '{m.group(1)}-{m.group(2)}' with a hyphen")
    tokens = [re.sub(r"\s+", "", t) for t in
              TOKEN.findall(re.sub(r"[-\u2010-\u2015]", " ", low))]
    for t in tokens:
        if t in MISSPELLINGS:
            raise ParseError(f"{t!r} is not a number word (did you mean "
                             f"{MISSPELLINGS[t]!r}?)")
    negative = bool(tokens) and tokens[0] in SIGNS
    if negative:
        tokens = tokens[1:]

    def numeric(i: int) -> bool:
        t = tokens[i]
        if t in NUMBER_WORDS or t == "point":
            return True
        return t in ("a", "an") and i + 1 < len(tokens) and tokens[i + 1] in MULTIPLIERS

    numbers: list[Decimal] = []
    fraction: tuple[int, int] | None = None
    units: list[list[str]] = [[]]      # unit words before/after each number
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if "/" in t:
            if fraction is not None:
                raise ParseError("more than one fraction")
            n, d = (int(x) for x in t.split("/"))
            fraction = (n, d)
            i += 1
        elif t[0].isdigit():
            raise ParseError(f"found the figure {t!r} inside the words; write the "
                             "amount in words (a fraction such as 56/100 is accepted)")
        elif numeric(i):
            j = i
            while j < len(tokens) and (
                    numeric(j) or (tokens[j] == "and" and j > i and j + 1 < len(tokens)
                                   and numeric(j + 1))):
                j += 1
            numbers.append(_number_value(tokens[i:j]))
            units.append([])
            i = j
        else:
            if t != "and" and t not in FILLERS:
                units[-1].append(t)
            i += 1

    if not numbers:
        raise ParseError("no number words found")
    if len(numbers) > 2:
        raise ParseError("found more than two separate numbers; expected a major "
                         "amount and at most one minor amount")
    scale = 10 ** decimals
    major_d = numbers[0]
    parsed = Parsed(Decimal(0), 0, warnings=warnings)
    if fraction is not None:
        if len(numbers) != 1 or major_d != major_d.to_integral_value():
            raise ParseError("a fraction can only follow a single whole number")
        n, d = fraction
        if d != scale:
            raise ParseError(f"fraction {n}/{d}: with {decimals} decimal place(s) the "
                             f"denominator should be {scale}")
        if n >= d:
            raise ParseError(f"fraction {n}/{d} is one whole unit or more")
        parsed.major, parsed.minor, parsed.fraction = int(major_d), n, True
        parsed.major_units = units[0] + units[1]
        parsed.value = major_d + Decimal(n) / Decimal(d)
    elif len(numbers) == 2:
        minor_d = numbers[1]
        if any(x != x.to_integral_value() for x in numbers):
            raise ParseError("'point' decimals cannot be combined with a minor unit")
        if decimals == 0:
            raise ParseError("this currency has no minor unit, but the words "
                             "contain a second amount")
        if minor_d >= scale:
            raise ParseError(f"minor amount {minor_d} is not below {scale}; it should "
                             "be carried into the major unit")
        parsed.major, parsed.minor = int(major_d), int(minor_d)
        parsed.major_units = units[0] + units[1]
        parsed.minor_units = units[2]
        parsed.value = major_d + minor_d / Decimal(scale)
    else:
        parsed.major = int(major_d)
        parsed.major_units = units[0] + units[1]
        parsed.value = major_d
    if negative:
        parsed.value = -parsed.value
    return parsed


def parse_figure(text: str, decimals: int = 2) -> Decimal:
    """Parse a figure such as '1,234.56', '$1234.5', 'USD -12' or '(5.00)'.

    Accounting parentheses mean a negative amount. Anything that is not a
    plain figure (letters, exponents, stray symbols, two minus signs) is
    refused rather than stripped. Never rounds.
    """
    core = text.strip()
    negative = False
    if core.startswith("(") and core.endswith(")"):
        negative, core = True, core[1:-1].strip()
    m = FIGURE.fullmatch(core)
    if (not m or (m["minus1"] and m["minus2"]) or (negative and (m["minus1"] or m["minus2"]))
            or ((m["symbol"] or m["code"]) and m["code_after"])):
        raise ParseError(f"cannot parse figure {text!r}; use digits with '.' as the "
                         "decimal point, optional ',' or spaces between thousands, "
                         "and optionally a leading minus, a currency sign or code, "
                         "or accounting parentheses for a negative amount")
    try:
        value = Decimal(re.sub(r"[ ,\u00a0\u202f]", "", m["number"]))
    except InvalidOperation:
        raise ParseError(f"cannot parse figure {text!r}") from None
    if negative or m["minus1"] or m["minus2"]:
        value = -value
    quantum = Decimal(1).scaleb(-decimals)
    if value != value.quantize(quantum):
        raise ParseError(f"the figure {text!r} has more than {decimals} decimal "
                         "place(s); round it first with your document's rounding "
                         "rule, then write the rounded figure in words")
    return value.quantize(quantum)


def check_units(parsed: Parsed, code: str) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) about the currency words for a known code."""
    major_s, major_p, minor_s, minor_p, _ = CURRENCIES[code]
    errors, warnings = [], []
    minor_alone = parsed.minor is not None and parsed.major == 0         and not parsed.major_units and not parsed.fraction

    def one(words: list[str], singular: set[str], plural: set[str], count: int,
            label: str) -> None:
        used = [w for w in words if w in singular | plural]
        if not used:
            expected = "/".join(sorted(singular | plural))
            errors.append(f"{label} unit for {code} should be {expected}; found "
                          f"{' '.join(words) or 'none'}")
            return
        word = used[0]
        if count == 1 and word not in singular:
            warnings.append(f"one {label} unit: use the singular, not '{word}'")
        elif count != 1 and word not in plural:
            warnings.append(f"{count} {label} units: use the plural, not '{word}'")

    if not minor_alone:
        one(parsed.major_units, major_s, major_p, parsed.major, "major")
    if parsed.minor is not None and not parsed.fraction:
        one(parsed.minor_units, minor_s, minor_p, parsed.minor, "minor")
    return errors, warnings


def minor_only(parsed: Parsed, code: str, decimals: int) -> Parsed:
    """Re-read 'seventy-five cents' as 0.75 when the only unit named is the
    currency's minor unit. Needs a known currency to tell the units apart."""
    major_s, major_p, minor_s, minor_p, _ = CURRENCIES[code]
    words = set(parsed.major_units)
    if (parsed.minor is not None or parsed.value != parsed.major or decimals == 0
            or not words & (minor_s | minor_p) or words & (major_s | major_p)):
        return parsed
    if parsed.major >= 10 ** decimals:
        raise ParseError(f"minor amount {parsed.major} is not below {10 ** decimals}; "
                         "it should be carried into the major unit")
    return Parsed(Decimal(parsed.major) / Decimal(10 ** decimals), 0, parsed.major,
                  [], parsed.major_units, parsed.warnings)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="check_amount.py",
        description="Verify that a figure and an amount written in ENGLISH words "
                    "agree. Does not verify Arabic or any other language.",
        epilog="Exit code 0 = agree, 1 = disagree, 2 = cannot parse.\n"
               "Known --currency codes: " + ", ".join(sorted(CURRENCIES)) + ".\n"
               "A negative figure may need '--' before it, for example:\n"
               "  check_amount.py -- -5.00 \"minus five dollars\"",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("figure", help="the amount in digits, e.g. 1,234.56")
    p.add_argument("words", help="the amount in English words (quote it)")
    p.add_argument("--currency", metavar="CODE",
                   help="ISO 4217 code; sets the number of decimals and checks the "
                        "unit words")
    p.add_argument("--decimals", type=int, default=None,
                   help="decimal places of the minor unit (default 2, or the "
                        "currency's own when --currency is given)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    code = args.currency.upper() if args.currency else None
    if code and code not in CURRENCIES:
        print(f"error: unknown currency {code}; known: "
              f"{', '.join(sorted(CURRENCIES))}. Use --decimals instead.",
              file=sys.stderr)
        return 2
    decimals = args.decimals
    if decimals is None:
        decimals = CURRENCIES[code][4] if code else 2
    if not 0 <= decimals <= 6:
        print("error: --decimals must be between 0 and 6", file=sys.stderr)
        return 2
    try:
        figure = parse_figure(args.figure, decimals)
        parsed = parse_words(args.words, decimals)
        if code:
            parsed = minor_only(parsed, code, decimals)
    except UnsupportedLanguage as exc:
        print(f"NOT VERIFIED: {exc}", file=sys.stderr)
        return 2
    except ParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    errors: list[str] = []
    warnings = list(parsed.warnings)
    if parsed.value != figure:
        errors.append(f"the words say {parsed.value:f}, the figure says {figure:f}")
    if code:
        unit_errors, unit_warnings = check_units(parsed, code)
        errors.extend(unit_errors)
        warnings.extend(unit_warnings)

    print(f"figure: {figure:f}")
    detail = f"major {parsed.major}"
    if parsed.minor is not None:
        detail += f", minor {parsed.minor} of {10 ** decimals}"
    shown = parsed.value
    if shown == shown.quantize(figure):
        shown = shown.quantize(figure)
    print(f"words:  {shown:f}  ({detail})")
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"mismatch: {e}")
    print("result: " + ("DISAGREE" if errors else "AGREE"))
    return 1 if errors else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
