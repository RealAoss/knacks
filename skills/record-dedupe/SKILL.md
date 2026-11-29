---
name: record-dedupe
description: Method and script for finding duplicate people or companies in a list. Normalises names, limits comparisons with blocking keys, scores candidate pairs, clusters them by connected components with a guard against chaining unrelated records together, keeps a review band between "same" and "different" for a person to decide, and reports what was and was not compared. Use whenever the user wants to deduplicate, merge or clean a customer, contact, supplier, patient or company list, find the same person or company entered twice or spelled differently, do fuzzy name matching or entity resolution on a CSV or spreadsheet, or reconcile two lists of names, even if they only say that a list has duplicates.
---

# Record deduplication

Finding duplicates is a sequence of small decisions, each of which can lose
true duplicates or invent false ones. The method below keeps every decision
visible and leaves the uncertain cases to a person. Merging two different
people is usually worse than leaving two records for one person, so the
defaults lean towards not merging.

## Method

1. **Normalise.** Compare canonical forms, not raw text: one Unicode form,
   one case, no accents or vowel marks, punctuation and repeated spaces
   removed, known letter variants folded. Keep the original value; the
   normalised form is only a comparison key.

2. **Group exact matches.** Records whose normalised forms are identical
   are the cheap, certain duplicates. Handle them first; later steps then
   work on distinct values only.

3. **Block.** Comparing every pair grows with the square of the list.
   File each value under one or more blocking keys and compare only values
   that share a key. A blocking key trades speed for recall: a duplicate
   pair that shares no key is never compared and never found. Report how
   blocking was done and what it skipped.

4. **Score pairs.** A score from 0 to 1 for each candidate pair. A general
   string similarity catches typos and word order. It does not know that
   two spellings are the same name in another script, that one is a
   nickname of the other, or that "Ltd" and "Limited" are the same word;
   a domain scorer does (see below).

5. **Two thresholds, three outcomes.** At or above `same`: treated as the
   same. Below `review`: different. In between: the review band, listed for
   a person. Choose the thresholds on labelled examples from the user's own
   data, not by feel; the `blind-eval` skill in this pack describes how.

6. **Cluster with a chaining guard.** Linking every "same" pair into
   connected components has a known failure: A matches B, B matches C, C
   matches D, and A ends up merged with D though they have nothing in
   common. The guard merges two groups only if every pair across them
   scores at least a floor. Merges it refuses go to the review file.

7. **Review.** A person decides the review band and the refused merges,
   ideally with other fields beside the name (date of birth, phone, city,
   registration number).

8. **Report.** Records read, blanks skipped, distinct values, pairs scored,
   blocks skipped, clusters found, pairs sent to review, thresholds and
   scorer used. Say what was not compared.

Do not delete or merge records as part of detection. Produce the clusters
and the review list; merging, and which record survives, is a separate
decision for the data owner.

## The script

```
python scripts/dedupe.py customers.csv --column name --id-column customer_id
```

It reads the CSV and writes two new files (it refuses to replace existing
files unless `--overwrite` is given, and never modifies the input):

- `dedupe_clusters.csv`: one row per record that has at least one
  duplicate, with `cluster_id`, `cluster_size`, `row` (spreadsheet row
  number, header being row 1), `id`, `value`, `normalised`;
- `dedupe_review.csv`: `row_a`, `row_b`, `value_a`, `value_b`, `score`,
  `reason`, where reason is `review-band` or `chaining-guard`.

Main options (see `python scripts/dedupe.py --help` for the rest):

| Option | Default | Meaning |
|---|---|---|
| `--same` | 0.90 | score at or above which a pair is the same |
| `--review` | 0.75 | lower edge of the review band |
| `--guard` | same as `--review` | lowest cross-pair score allowed inside a cluster; 0 disables the guard |
| `--blocking` | `prefix` | `prefix` compares values sharing the first letters of any token; `none` compares all pairs (fine up to a few thousand distinct values) |
| `--max-block` | 200 | blocking keys shared by more values than this are skipped, and the count is printed |
| `--drop-tokens` | none | tokens to ignore, e.g. `ltd,llc,inc,co` for companies |
| `--scorer` | built-in | `module:function` to score pairs instead |
| `--score-scale` | 1 | divide the scorer's result by this (100 for a 0-100 scorer) |

The built-in scorer is 0.6 x character similarity (best of as-written and
token-sorted order) plus 0.4 x token overlap, on normalised text. The
default thresholds are starting points for that scorer, not validated
values; a different scorer needs its own.

## Domain scorers (optional)

The built-in scorer is language-neutral and shallow. For names it helps to
plug in a scorer that knows the domain. Three optional libraries can be
installed from their repositories:

```
pip install git+https://github.com/RealAoss/ismatch     # Arabic personal names
pip install git+https://github.com/RealAoss/samename    # Ukrainian, Russian and Belarusian names
pip install git+https://github.com/RealAoss/tradename   # company names
```

Each provides `compare(a, b)`, which returns a match object with a `.score`,
and `score(a, b)`. See each README for what the library covers, the range
of its scores and its other options. `dedupe.py` accepts either kind of
function, since it uses the `.score` attribute when the result has one:

```
python scripts/dedupe.py people.csv --column full_name --scorer ismatch:score --blocking none
```

`--blocking none` matters here: the default blocking key is a prefix of the
normalised text, so the same name in Arabic and in Latin letters never lands
in the same block and is never scored. Without blocking every pair is
compared, which is fine for a few thousand rows.

That example assumes the package is imported under its repository name;
confirm the import name in the README. Check the score range there too and
set `--score-scale`, `--same` and `--review` to match. Any function of your own that takes two strings works
the same way. `--scorer` imports the named module, which runs its code, so
only name modules you trust.

Nothing in this skill requires these libraries, and the skill makes no
claim about their accuracy. Measure on your data.

## Limits

- One column. Real identity resolution uses several fields; here the other
  fields come in at review time.
- Blocking by token prefix misses duplicates whose every token starts
  differently (a typo in the first letters, or a different script). Use
  `--blocking none` on small lists.
- The normaliser removes combining marks, which is right for Latin accents
  and Arabic vowel marks and wrong for scripts where such marks carry
  vowels. Check the `normalised` column on a sample first.
- Scores are similarity, not probability. A score of 0.9 does not mean a
  90 percent chance of being the same entity.

## Files

- `scripts/dedupe.py` - the pipeline described above.
- `references/method.md` - more on each step: normalisation choices,
  blocking strategies, picking thresholds, reviewing, and the cases that
  routinely go wrong for people and for companies. Read it when tuning or
  when the first run gives poor results.
