#!/usr/bin/env python3
"""Score a matcher or classifier from a file of (item, gold label, score).

Reads a CSV (with a header row) or a JSONL file. Each row needs a gold label
and a numeric score; every other column is used to name the row in the
error lists. A row is predicted positive when score >= threshold.

Prints precision, recall and F1 at the chosen threshold, the threshold that
would have given the best F1 on this same file, and every false positive
and false negative.

The file must be UTF-8 (a byte order mark is accepted). Exit code: 0 =
scored, 2 = usage, read or input error (including a file that is not
UTF-8). Read-only: this script never writes or changes any file.
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

TRUE_WORDS = {"1", "true", "t", "yes", "y", "same", "match", "positive", "pos",
              "dup", "duplicate"}
FALSE_WORDS = {"0", "false", "f", "no", "n", "different", "diff", "nonmatch",
               "non-match", "negative", "neg", "distinct"}


class InputError(Exception):
    """The input file cannot be scored as given."""


@dataclass(frozen=True)
class Row:
    label: str
    gold: bool
    score: float
    line: int


@dataclass(frozen=True)
class Counts:
    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def precision(self) -> float | None:
        d = self.tp + self.fp
        return self.tp / d if d else None

    @property
    def recall(self) -> float | None:
        d = self.tp + self.fn
        return self.tp / d if d else None

    @property
    def f1(self) -> float | None:
        d = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / d if d else None


def parse_gold(value: object, line: int) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("1.0", "0.0"):
        text = text[0]
    if text in TRUE_WORDS:
        return True
    if text in FALSE_WORDS:
        return False
    raise InputError(f"line {line}: cannot read gold label {value!r} "
                     "(use 1/0, true/false, yes/no, same/different)")


def parse_score(value: object, line: int) -> float:
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        raise InputError(f"line {line}: missing or non-numeric score {value!r}")
    try:
        score = float(value)
    except (TypeError, ValueError):
        raise InputError(f"line {line}: score {value!r} is not a number") from None
    if math.isnan(score) or math.isinf(score):
        raise InputError(f"line {line}: score {value!r} is not finite")
    return score


def _records(path: Path, fmt: str) -> list[tuple[int, dict]]:
    """Records of a UTF-8 file (a UTF-8 byte order mark is accepted)."""
    try:
        return _read_records(path, fmt)
    except UnicodeDecodeError as exc:
        raise InputError(f"{path} is not UTF-8 text (byte 0x{exc.object[exc.start]:02x} "
                         f"at offset {exc.start}); save it as UTF-8 and run again "
                         "(a UTF-8 byte order mark is fine)") from None
    except csv.Error as exc:
        raise InputError(f"{path} cannot be read as CSV: {exc}") from None


def _read_records(path: Path, fmt: str) -> list[tuple[int, dict]]:
    if fmt == "auto":
        fmt = "jsonl" if path.suffix.lower() in (".jsonl", ".ndjson") else "csv"
    out: list[tuple[int, dict]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        if fmt == "jsonl":
            for n, raw in enumerate(fh, 1):
                if not raw.strip():
                    continue
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise InputError(f"line {n}: invalid JSON ({exc.msg})") from None
                if not isinstance(obj, dict):
                    raise InputError(f"line {n}: each JSONL line must be an object")
                out.append((n, obj))
        else:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise InputError("the CSV file is empty")
            for rec in reader:
                out.append((reader.line_num, rec))
    return out


def load_rows(path: Path, fmt: str = "auto", gold_col: str = "gold",
              score_col: str = "score", id_cols: list[str] | None = None) -> list[Row]:
    rows: list[Row] = []
    for line, rec in _records(path, fmt):
        for col in (gold_col, score_col):
            if col not in rec:
                raise InputError(f"line {line}: no column {col!r} "
                                 f"(found: {', '.join(map(str, rec)) or 'none'})")
        cols = id_cols if id_cols else [c for c in rec if c not in (gold_col, score_col)]
        missing = [c for c in cols if c not in rec]
        if missing:
            raise InputError(f"line {line}: no column {missing[0]!r}")
        label = " | ".join(str(rec[c]) for c in cols) or f"line {line}"
        rows.append(Row(label, parse_gold(rec[gold_col], line),
                        parse_score(rec[score_col], line), line))
    if not rows:
        raise InputError("no rows to score")
    return rows


def confusion(rows: list[Row], threshold: float) -> Counts:
    tp = fp = fn = tn = 0
    for r in rows:
        predicted = r.score >= threshold
        if predicted and r.gold:
            tp += 1
        elif predicted:
            fp += 1
        elif r.gold:
            fn += 1
        else:
            tn += 1
    return Counts(tp, fp, fn, tn)


def best_threshold(rows: list[Row]) -> tuple[float, Counts] | None:
    """Threshold with the highest F1 on these rows.

    Candidates are the distinct scores in the file. Ties go to the higher
    threshold. Returns None when no threshold gives a defined, non-zero F1
    (for example when the file has no gold positives).
    """
    best: tuple[float, Counts] | None = None
    best_f1 = 0.0
    for thr in sorted({r.score for r in rows}):
        counts = confusion(rows, thr)
        f1 = counts.f1 or 0.0
        if f1 > 0 and f1 >= best_f1:
            best, best_f1 = (thr, counts), f1
    return best


def errors(rows: list[Row], threshold: float) -> tuple[list[Row], list[Row]]:
    fps = [r for r in rows if r.score >= threshold and not r.gold]
    fns = [r for r in rows if r.score < threshold and r.gold]
    fps.sort(key=lambda r: (-r.score, r.line))
    fns.sort(key=lambda r: (r.score, r.line))
    return fps, fns


def _fmt(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def _metrics(c: Counts) -> str:
    return f"precision {_fmt(c.precision)}  recall {_fmt(c.recall)}  F1 {_fmt(c.f1)}"


def report(rows: list[Row], threshold: float, max_list: int = 0) -> str:
    counts = confusion(rows, threshold)
    pos = sum(r.gold for r in rows)
    lines = [
        f"rows: {len(rows)}  gold positive: {pos}  gold negative: {len(rows) - pos}",
        f"At threshold {threshold:g} (positive when score >= threshold)",
        f"  TP {counts.tp}  FP {counts.fp}  FN {counts.fn}  TN {counts.tn}",
        f"  {_metrics(counts)}",
    ]
    best = best_threshold(rows)
    if best is None:
        lines.append("Best-F1 threshold on this file: none (F1 is zero or undefined "
                     "at every threshold)")
    else:
        lines.append(f"Best-F1 threshold on this file: {best[0]:g}")
        lines.append(f"  {_metrics(best[1])}")
        lines.append("  This is chosen with the gold labels in view. Use it to tune on a "
                     "dev set or to give a baseline its best case; on a blind set, report "
                     "it only as an upper bound.")
    fps, fns = errors(rows, threshold)
    for title, items in (("False positives", fps), ("False negatives", fns)):
        lines.append(f"{title} ({len(items)}):")
        shown = items if max_list <= 0 else items[:max_list]
        lines.extend(f"  {r.score:.4g}\t{r.label}" for r in shown)
        if len(shown) < len(items):
            lines.append(f"  ... {len(items) - len(shown)} more not shown "
                         "(raise --max-list or use 0 for all)")
    return "\n".join(lines)


def as_json(rows: list[Row], threshold: float) -> dict:
    def pack(c: Counts) -> dict:
        return {"tp": c.tp, "fp": c.fp, "fn": c.fn, "tn": c.tn,
                "precision": c.precision, "recall": c.recall, "f1": c.f1}

    best = best_threshold(rows)
    fps, fns = errors(rows, threshold)
    return {
        "rows": len(rows),
        "threshold": threshold,
        "at_threshold": pack(confusion(rows, threshold)),
        "best_f1_threshold": None if best is None else
        {"threshold": best[0], **pack(best[1])},
        "false_positives": [{"label": r.label, "score": r.score, "line": r.line}
                            for r in fps],
        "false_negatives": [{"label": r.label, "score": r.score, "line": r.line}
                            for r in fns],
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="score.py",
        description="Precision, recall and F1 for a file of (item, gold label, score), "
                    "plus the best-F1 threshold and the list of misses. Read-only.",
        epilog="Example: score.py blind_results.csv --threshold 0.82\n"
               "If your tool outputs a distance (lower = more alike), store its "
               "negative as the score.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", type=Path, help="CSV with a header row, or JSONL")
    p.add_argument("-t", "--threshold", type=float, default=0.5,
                   help="predict positive when score >= this (default 0.5)")
    p.add_argument("--gold-col", default="gold", help="gold label column (default: gold)")
    p.add_argument("--score-col", default="score", help="score column (default: score)")
    p.add_argument("--id-cols", default="",
                   help="comma-separated columns that name a row in the error lists "
                        "(default: every column except gold and score)")
    p.add_argument("--format", choices=("auto", "csv", "jsonl"), default="auto",
                   help="input format (default: by file extension)")
    p.add_argument("--max-list", type=int, default=0,
                   help="show at most this many errors of each kind; 0 = all (default)")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    id_cols = [c.strip() for c in args.id_cols.split(",") if c.strip()]
    try:
        rows = load_rows(args.file, args.format, args.gold_col, args.score_col, id_cols)
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(as_json(rows, args.threshold), ensure_ascii=False, indent=2))
    else:
        print(f"file: {args.file}")
        print(report(rows, args.threshold, args.max_list))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
