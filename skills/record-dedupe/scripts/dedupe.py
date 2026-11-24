#!/usr/bin/env python3
"""Find likely duplicate names in one column of a CSV file.

Pipeline: normalise each value -> group exact matches -> pick candidate
pairs with blocking keys -> score each candidate pair (0..1) -> merge pairs
scoring at or above --same into clusters, refusing merges that would put two
clearly different records in one cluster (the chaining guard) -> write

  * a clusters CSV (one row per record that has at least one duplicate), and
  * a review CSV (pairs that are neither clearly the same nor clearly
    different, plus merges the guard refused).

The input file is only read. The two output files are new files; an existing
file is not overwritten unless --overwrite is given.

The built-in scorer is a general string similarity (characters and tokens).
It knows nothing about nicknames, transliteration or legal forms. Use
--scorer module:function to plug in a domain scorer.

Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import os
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

ARABIC_FOLD = str.maketrans({
    "\u0640": None,      # tatweel (kashida)
    "\u0671": "\u0627",  # alef wasla -> alef
    "\u0649": "\u064a",  # alef maqsura -> ya
    "\u0629": "\u0647",  # ta marbuta -> ha
})


def normalise(value: str, drop_tokens: frozenset[str] = frozenset()) -> str:
    """Canonical form used for comparison and blocking.

    Unicode NFKC, case-folded, combining marks removed (accents, Arabic
    vowel marks and hamza-on-carrier), a few Arabic letter variants folded,
    punctuation and symbols turned into spaces, whitespace collapsed,
    tokens listed in drop_tokens removed.
    """
    text = unicodedata.normalize("NFKC", value).casefold()
    text = "".join(c for c in unicodedata.normalize("NFD", text)
                   if unicodedata.category(c) != "Mn")
    text = unicodedata.normalize("NFC", text).translate(ARABIC_FOLD)
    text = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text)
    return " ".join(t for t in text.split() if t not in drop_tokens)


def similarity(a: str, b: str) -> float:
    """Built-in score in 0..1 for two normalised strings.

    0.6 x character similarity (the better of as-written and token-sorted
    order) + 0.4 x Dice overlap of the token sets.
    """
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ta, tb = a.split(), b.split()
    sa, sb = " ".join(sorted(ta)), " ".join(sorted(tb))
    char = max(SequenceMatcher(None, a, b, autojunk=False).ratio(),
               SequenceMatcher(None, sa, sb, autojunk=False).ratio())
    sta, stb = set(ta), set(tb)
    token = 2 * len(sta & stb) / (len(sta) + len(stb))
    return 0.6 * char + 0.4 * token


def load_scorer(spec: str, scale: float = 1.0) -> Callable[[str, str], float]:
    """Load 'module:function'. The function takes two strings and returns a
    number or an object with a numeric .score attribute."""
    module_name, _, func_name = spec.partition(":")
    if not module_name or not func_name:
        raise ValueError("--scorer must look like module:function")
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    func = getattr(importlib.import_module(module_name), func_name)

    def scorer(a: str, b: str) -> float:
        result = func(a, b)
        value = getattr(result, "score", result)
        return 0.0 if value is None else float(value) / scale

    return scorer


def blocking_keys(norm: str, prefix: int = 3) -> set[str]:
    """Keys under which a value is filed; only values sharing a key are compared."""
    return {tok[:prefix] for tok in norm.split()}


def candidate_pairs(norms: list[str], prefix: int = 3, max_block: int = 200
                    ) -> tuple[set[tuple[int, int]], int]:
    """Pairs sharing a blocking key. Returns (pairs, number of skipped blocks)."""
    blocks: dict[str, list[int]] = defaultdict(list)
    for i, norm in enumerate(norms):
        for key in blocking_keys(norm, prefix):
            blocks[key].append(i)
    pairs: set[tuple[int, int]] = set()
    skipped = 0
    for members in blocks.values():
        if len(members) > max_block:
            skipped += 1
            continue
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                pairs.add((members[x], members[y]))
    return pairs, skipped


def all_pairs(n: int) -> set[tuple[int, int]]:
    return {(i, j) for i in range(n) for j in range(i + 1, n)}


@dataclass
class Clustering:
    clusters: list[list[int]]                       # every item, singletons included
    refused: list[tuple[int, int, float, float]] = field(default_factory=list)
    # refused: (i, j, pair score, lowest cross-pair score that blocked the merge)


def cluster(n: int, scores: dict[tuple[int, int], float],
            score_fn: Callable[[int, int], float], same: float, guard: float
            ) -> Clustering:
    """Connected components over pairs scoring >= same, with a chaining guard.

    Pairs are taken from the highest score down. Two groups are merged only
    if every cross pair between them scores >= guard. Without this, A~B and
    B~C would put A and C together even when A and C are clearly different.
    guard <= 0 disables the check (plain connected components).
    """
    parent = list(range(n))
    members: dict[int, list[int]] = {i: [i] for i in range(n)}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def pair_score(x: int, y: int) -> float:
        key = (x, y) if x < y else (y, x)
        if key not in scores:
            scores[key] = score_fn(*key)
        return scores[key]

    result = Clustering([])
    edges = sorted(((s, i, j) for (i, j), s in scores.items() if s >= same),
                   key=lambda e: (-e[0], e[1], e[2]))
    for s, i, j in edges:
        ri, rj = find(i), find(j)
        if ri == rj:
            continue
        if guard > 0:
            worst = min(pair_score(x, y) for x in members[ri] for y in members[rj])
            if worst < guard:
                result.refused.append((i, j, s, worst))
                continue
        if len(members[ri]) < len(members[rj]):
            ri, rj = rj, ri
        parent[rj] = ri
        members[ri].extend(members.pop(rj))
    result.clusters = sorted((sorted(m) for m in members.values()), key=lambda m: m[0])
    return result


@dataclass
class Result:
    records: int = 0
    blank: int = 0
    unique: int = 0
    compared: int = 0
    skipped_blocks: int = 0
    cluster_rows: list[dict] = field(default_factory=list)
    review_rows: list[dict] = field(default_factory=list)
    clusters: int = 0
    refused: int = 0


def run(rows: list[dict], column: str, id_column: str | None = None,
        same: float = 0.90, review: float = 0.75, guard: float | None = None,
        scorer: Callable[[str, str], float] | None = None, blocking: str = "prefix",
        prefix: int = 3, max_block: int = 200,
        drop_tokens: frozenset[str] = frozenset(),
        include_singletons: bool = False) -> Result:
    """Deduplicate `rows` (dicts from csv.DictReader) on `column`."""
    if not 0 <= review <= same:
        raise ValueError("need 0 <= --review <= --same")
    guard = review if guard is None else guard
    res = Result(records=len(rows))

    # Units: one per distinct normalised value. Rows are numbered as in a
    # spreadsheet: the header is row 1, the first record is row 2.
    unit_of: dict[str, int] = {}
    norms: list[str] = []
    unit_rows: list[list[int]] = []
    for n, row in enumerate(rows):
        norm = normalise(row.get(column) or "", drop_tokens)
        if not norm:
            res.blank += 1
            continue
        if norm not in unit_of:
            unit_of[norm] = len(norms)
            norms.append(norm)
            unit_rows.append([])
        unit_rows[unit_of[norm]].append(n)
    res.unique = len(norms)

    def raw(u: int) -> str:
        return rows[unit_rows[u][0]].get(column) or ""

    if scorer is None:
        def score_fn(i: int, j: int) -> float:
            return similarity(norms[i], norms[j])
    else:
        def score_fn(i: int, j: int) -> float:
            return scorer(raw(i), raw(j))

    if blocking == "none":
        pairs = all_pairs(len(norms))
    else:
        pairs, res.skipped_blocks = candidate_pairs(norms, prefix, max_block)
    scores = {pair: score_fn(*pair) for pair in sorted(pairs)}
    res.compared = len(scores)
    banded = sorted(((s, i, j) for (i, j), s in scores.items() if review <= s < same),
                    key=lambda e: (-e[0], e[1], e[2]))

    clustering = cluster(len(norms), scores, score_fn, same, guard)
    res.refused = len(clustering.refused)
    unit_cluster = {u: c for c, group in enumerate(clustering.clusters) for u in group}

    cid = 0
    for group in clustering.clusters:
        size = sum(len(unit_rows[u]) for u in group)
        if size < 2 and not include_singletons:
            continue
        cid += 1
        if size >= 2:
            res.clusters += 1
        for u in group:
            for n in unit_rows[u]:
                res.cluster_rows.append({
                    "cluster_id": cid, "cluster_size": size, "row": n + 2,
                    "id": rows[n].get(id_column, "") if id_column else "",
                    "value": rows[n].get(column) or "", "normalised": norms[u]})

    def review_row(i: int, j: int, score: float, reason: str) -> dict:
        return {"row_a": unit_rows[i][0] + 2, "row_b": unit_rows[j][0] + 2,
                "value_a": raw(i), "value_b": raw(j),
                "score": f"{score:.4f}", "reason": reason}

    for i, j, s, worst in clustering.refused:
        res.review_rows.append(review_row(
            i, j, s, f"chaining-guard (a cross pair scores {worst:.4f})"))
    for s, i, j in banded:
        if unit_cluster[i] != unit_cluster[j]:
            res.review_rows.append(review_row(i, j, s, "review-band"))
    return res


CLUSTER_FIELDS = ["cluster_id", "cluster_size", "row", "id", "value", "normalised"]
REVIEW_FIELDS = ["row_a", "row_b", "value_a", "value_b", "score", "reason"]


def write_csv(path: Path, fields: list[str], rows: list[dict], overwrite: bool) -> None:
    mode = "w" if overwrite else "x"
    with path.open(mode, encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dedupe.py",
        description="Cluster likely duplicates in one CSV column and list the "
                    "uncertain pairs for human review. The input is only read.",
        epilog="Example:\n"
               "  dedupe.py customers.csv --column name --id-column customer_id\n"
               "  dedupe.py people.csv --column full_name --scorer mymodule:score\n"
               "A --scorer function receives the two original values and returns a "
               "number or an object with .score. Importing it runs that module's "
               "code, so only name modules you trust.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv_file", type=Path, help="input CSV with a header row (UTF-8)")
    p.add_argument("--column", required=True, help="column holding the name to compare")
    p.add_argument("--id-column", help="column to copy into the clusters file as 'id'")
    p.add_argument("--same", type=float, default=0.90,
                   help="score at or above which two records are the same "
                        "(default 0.90)")
    p.add_argument("--review", type=float, default=0.75,
                   help="lower edge of the review band; pairs in [review, same) go "
                        "to the review file (default 0.75)")
    p.add_argument("--guard", type=float, default=None,
                   help="chaining guard: merge two groups only if every cross pair "
                        "scores at least this (default: same as --review; 0 disables)")
    p.add_argument("--scorer", metavar="MODULE:FUNCTION",
                   help="use this function instead of the built-in similarity")
    p.add_argument("--score-scale", type=float, default=1.0,
                   help="divide the --scorer result by this (use 100 for a 0-100 "
                        "scorer; default 1)")
    p.add_argument("--blocking", choices=("prefix", "none"), default="prefix",
                   help="prefix: compare only values sharing the first letters of "
                        "some token (default); none: compare every pair")
    p.add_argument("--prefix-length", type=int, default=3,
                   help="letters used for the prefix blocking key (default 3)")
    p.add_argument("--max-block", type=int, default=200,
                   help="skip blocking keys shared by more than this many distinct "
                        "values; the count of skipped keys is reported (default 200)")
    p.add_argument("--drop-tokens", default="",
                   help="comma-separated tokens to ignore, e.g. 'ltd,llc,inc,co'")
    p.add_argument("--include-singletons", action="store_true",
                   help="also write records with no duplicate to the clusters file")
    p.add_argument("--clusters-out", type=Path, default=Path("dedupe_clusters.csv"),
                   help="clusters CSV to create (default: dedupe_clusters.csv)")
    p.add_argument("--review-out", type=Path, default=Path("dedupe_review.csv"),
                   help="review CSV to create (default: dedupe_review.csv)")
    p.add_argument("--overwrite", action="store_true",
                   help="allow replacing existing output files")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    outs = (args.clusters_out, args.review_out)
    try:
        if len({p.resolve() for p in (args.csv_file, *outs)}) < 3:
            raise ValueError("input and the two outputs must be three different files")
        if not args.overwrite:
            for out in outs:
                if out.exists():
                    raise ValueError(f"{out} already exists (use --overwrite to "
                                     "replace it)")
        with args.csv_file.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)
            columns = reader.fieldnames or []
        for col in filter(None, (args.column, args.id_column)):
            if col not in columns:
                raise ValueError(f"no column {col!r} (found: {', '.join(columns)})")
        if args.score_scale <= 0:
            raise ValueError("--score-scale must be positive")
        scorer = load_scorer(args.scorer, args.score_scale) if args.scorer else None
        drop = frozenset(normalise(t) for t in args.drop_tokens.split(",") if t.strip())
        res = run(rows, args.column, args.id_column, args.same, args.review,
                  args.guard, scorer, args.blocking, max(1, args.prefix_length),
                  args.max_block, drop, args.include_singletons)
        write_csv(args.clusters_out, CLUSTER_FIELDS, res.cluster_rows, args.overwrite)
        write_csv(args.review_out, REVIEW_FIELDS, res.review_rows, args.overwrite)
    except (OSError, ValueError, ImportError, AttributeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"records: {res.records}  blank (skipped): {res.blank}  "
          f"distinct after normalisation: {res.unique}")
    print(f"pairs scored: {res.compared}  (same >= {args.same:g}, "
          f"review >= {args.review:g})")
    if res.skipped_blocks:
        print(f"warning: {res.skipped_blocks} blocking key(s) were shared by more than "
              f"{args.max_block} values and were skipped; duplicates that share only "
              "those keys are not found. Raise --max-block, use --drop-tokens for "
              "very common words, or use --blocking none on small files.")
    print(f"duplicate clusters: {res.clusters}  -> {args.clusters_out}")
    print(f"pairs for review: {len(res.review_rows)} "
          f"(of which {res.refused} refused by the chaining guard)  -> {args.review_out}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
