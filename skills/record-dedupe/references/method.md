# Deduplication method in more detail

## Normalisation

What `dedupe.py` does, in order:

1. Unicode NFKC: full-width letters, ligatures and presentation forms
   become their ordinary equivalents.
2. Case folding.
3. Decompose, remove combining marks, recompose: Latin accents and Arabic
   vowel marks disappear, and hamza written on a carrier letter reduces to
   the carrier.
4. Arabic folding: tatweel removed; alef wasla to alef; alef maqsura to ya;
   ta marbuta to ha.
5. Everything that is not a letter or digit becomes a space; spaces are
   collapsed.
6. Tokens listed in `--drop-tokens` are removed.

Things it deliberately does not do, because they depend on the data:

- transliterate between scripts;
- expand abbreviations or nicknames;
- drop titles and honorifics (add them to `--drop-tokens`);
- reorder "surname, given name" (the scorer compares token-sorted forms,
  which handles simple cases);
- split or join compound names.

Look at the `normalised` column for a sample before trusting a run. If two
values that should be equal are not, fix the normalisation before touching
thresholds.

For companies, legal forms (Ltd, LLC, Inc, GmbH, SA, Co) and generic words
(company, group, trading, international) dominate the string and make
unrelated companies look alike. Drop the legal forms with `--drop-tokens`.
Be more careful with generic words: dropping "trading" merges companies
that differ only in that word.

## Blocking

The built-in key is the first three letters of every token, so two values
are compared if any of their tokens start alike. Consequences:

- very common tokens create very large blocks; blocks above `--max-block`
  are skipped and counted in the output. Raise the limit, or drop the
  common token, when the count is not zero;
- a pair whose tokens all differ in their first three letters is never
  compared.

Other strategies, when the built-in one is not enough (these need your own
code or the all-pairs mode):

- several passes with different keys (prefix, suffix, a phonetic code,
  another field such as postcode or birth year), taking the union of
  candidate pairs;
- sorted neighbourhood: sort by a key and compare each record with its
  neighbours within a window;
- for a few thousand distinct values, no blocking at all.

Always state the blocking used. "No duplicates found" means "none among the
pairs that were compared".

## Choosing thresholds

1. Run once with a low `--review` (for example 0.5) and `--same` at 1.0, so
   that nearly everything goes to the review file with its score.
2. Label a sample of those pairs as same or different, including pairs
   near where you expect the thresholds to be.
3. Score that labelled file with the `blind-eval` script to see precision
   and recall at candidate thresholds.
4. Set `--same` where precision is high enough to merge without looking,
   and `--review` where recall stops improving enough to justify the
   review effort.
5. Validate on a second sample that was not used for the choice.

Thresholds do not transfer between scorers, and often not between data
sets.

## Clustering and the chaining guard

Pairs at or above `--same` are processed from the highest score down. Two
groups are merged only if every pair of records across the two groups
scores at least `--guard`. Cross pairs that blocking never compared are
scored at that moment.

- A refused merge appears in the review file with reason `chaining-guard`
  and the low cross-pair score that caused the refusal.
- `--guard 0` gives plain connected components. Use it only to see the
  difference.
- Raising `--guard` towards `--same` makes clusters tighter (closer to
  requiring that everything in a cluster matches everything else).
- A very large cluster is a warning sign in any setting. Look at clusters
  by size, largest first.

## Review

Give the reviewer both original values, the score, the reason, and the
other fields of both records. Ask for one of three answers: same,
different, cannot tell. Record the decisions; they are labelled data for
the next threshold choice and for evaluating a better scorer.

## Cases that go wrong

People:

- common names: many different people share one; the name alone cannot
  separate them, so require a second field before merging;
- relatives at the same address with similar names, and children named
  after parents;
- name order, missing middle names, initials;
- names written in another script or transliterated in different ways;
- name changes over time;
- data-entry habits: a title or a note typed into the name field.

Companies:

- branches and subsidiaries that share most of the name and are different
  legal entities;
- trading names versus registered names;
- names differing only by a place or a number;
- abbreviations and acronyms versus the full name.

## Reporting

A useful report contains the counts printed by the script, the thresholds
and scorer, the blocking and what it skipped, the number of clusters by
size, a few example clusters, the size of the review list, and a plain
statement of what was not attempted (other fields, other scripts, cross-file
matching).

## Matching two lists

To find records of list A that also appear in list B, concatenate them with
a source column, run the script, and keep the clusters that contain rows
from both sources. Duplicates inside each list will appear too.
