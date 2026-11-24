---
name: blind-eval
description: Honest evaluation protocol for matchers, classifiers, detectors and scoring heuristics, with a scoring script. Keeps a dev set for tuning apart from a blind set written by someone who never sees the implementation, runs the blind set once, freezes the engine afterwards, gives every baseline its best threshold, and reports precision, recall and F1 with every miss listed. Use whenever the user wants to evaluate, benchmark, measure accuracy, pick a threshold, or compare against a baseline for a fuzzy matcher, deduper, classifier, regex or rule, and whenever a number such as accuracy, F1 or "beats X" is about to go into a README, report or release note, even if nobody says the word blind.
---

# Blind evaluation

A number measured on examples you tuned against tells you how well you
tuned, not how well the thing works. This skill is a small protocol that
keeps the two apart, plus a script that does the arithmetic and prints the
misses so they cannot be quietly left out.

It applies to anything that turns an input into a score or a yes/no: name
matchers, duplicate detectors, spam rules, regex extractors, LLM-based
classifiers.

## The protocol

Follow the steps in order. The order is the point: each step removes one way
of fooling yourself.

1. **Write the task down first.** One paragraph: what is the unit (an item,
   or a pair), what counts as positive, and the awkward cases (is a nickname
   a match? a maiden name? a subsidiary?). Labels made before this exists
   drift toward whatever the engine happens to do.

2. **Build a dev set and tune on it freely.** Look at errors, change code,
   move thresholds. Dev numbers are for you; if they are published at all
   they are labelled "dev (tuned)".

3. **Get a blind set from someone who has not seen the implementation.**
   A colleague, a domain expert, or a fresh sub-agent. Give them only the
   task paragraph, the labelling rules, the file format and the quotas (how
   many positives, how many hard negatives). Do not give them the code, the
   dev set, the dev errors or the threshold. If you wrote the engine, you
   cannot write the blind set in the same conversation: you already know
   which cases it handles. A ready-to-use brief is in
   `references/protocol.md`.

   If no independent author is available, say so in the report and call the
   set "held-out, same author" rather than blind.

4. **Freeze before you look.** Record the engine version (commit or file
   hash) and the threshold chosen on dev. Only then open the blind set.

5. **Run once.** Produce a file of item or pair, gold label and score, and
   score it:

   ```
   python scripts/score.py blind_results.csv --threshold 0.82
   ```

   The script prints precision, recall and F1 at your frozen threshold, the
   best-F1 threshold for that file, and every false positive and false
   negative.

6. **Give each baseline its best threshold.** Run every baseline on the same
   blind set and report it at the best-F1 threshold that `score.py` finds
   for it on that set. That is generous to the baseline, since your engine
   is held to a threshold fixed in advance, and it removes the objection
   that the baseline was handicapped. Say in the report that this is what
   was done.

7. **Report the misses.** Publish the counts (TP, FP, FN, TN), the three
   metrics, the size and authorship of each set, the frozen version and
   threshold, and the full list of false positives and false negatives. A
   reader learns more from ten listed misses than from a third decimal
   place. Template in `references/protocol.md`.

8. **The engine stays frozen for this blind set.** Once you have seen the
   blind errors, the set is no longer blind. If you fix those errors, the
   old blind set becomes part of dev, and a new claim needs a new blind set
   from an author who has not seen the fixes. Report the first run, not the
   best of several.

## Input format for score.py

CSV with a header, or JSONL. It needs a `gold` column and a `score` column;
all other columns name the row in the error lists.

```
a,b,gold,score
Jon Smith,John Smith,1,0.91
Jon Smith,Joan Smith,0,0.88
```

Gold accepts 1/0, true/false, yes/no, same/different. A row is predicted
positive when `score >= threshold`. For a distance (lower means more alike)
store the negative. Useful flags: `--gold-col`, `--score-col`, `--id-cols`,
`--json`, `--max-list`. Run `python scripts/score.py --help` for all of
them. The script only reads its input.

## Reading the output honestly

- "Best-F1 threshold on this file" is computed with the labels in view. On
  dev it is how you tune. On a blind set it is an upper bound, to be used
  for baselines or quoted as "oracle"; do not adopt it as the engine's
  result.
- Precision or recall shows as `n/a` when its denominator is zero. Report it
  that way instead of as 0 or 1.
- With few positives, each miss moves recall a lot (one miss in twenty is
  five points). Always give the counts next to the percentages.
- A label you now believe is wrong stays in the first report. Correct it in
  a separate, documented pass, apply corrections in both directions, and
  show both sets of numbers.

## What this does not do

It does not build the test sets, check that the blind author really was
independent, or compute confidence intervals. Those depend on people and on
sample design; the protocol only makes the claims checkable.

## Files

- `scripts/score.py` - metrics, best-F1 threshold and error lists.
- `references/protocol.md` - the brief for the blind-set author, the freeze
  record, the report template, and common ways the protocol gets broken.
  Read it when preparing a blind set or writing up results.
