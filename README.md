# knacks

A small pack of Agent Skills for Claude. Each skill is a folder with a
`SKILL.md` that tells the model how to approach one kind of task, reference
notes it reads when needed, and a Python script that does the mechanical
part. The scripts also work on their own from a terminal.

The five skills cover tasks where a plausible-looking answer is easy to
produce and a correct one takes care.

## The skills

| Skill | What it is for | Script |
|---|---|---|
| [`blind-eval`](skills/blind-eval/SKILL.md) | Evaluating a matcher, classifier or heuristic without fooling yourself: tuned dev set, independently written blind set run once, baselines at their best threshold, every miss listed | `score.py`: precision, recall and F1 at a threshold, the best-F1 threshold, false positives and negatives |
| [`release-leak-check`](skills/release-leak-check/SKILL.md) | Checking a repository before it is published: personal data, secrets, missing licence, wrong commit identity, in the files and in saved git history | `scan.py`: read-only scanner with redacted output |
| [`rtl-docs`](skills/rtl-docs/SKILL.md) | Mixing Arabic or Hebrew with Latin text and numbers in HTML, Word, Markdown, terminals and spreadsheets | `bidi_check.py`: reports unisolated mixed-direction text, unbalanced bidi controls and invisible characters |
| [`record-dedupe`](skills/record-dedupe/SKILL.md) | Finding duplicate people or companies in a list, with a review band and a guard against chaining | `dedupe.py`: clusters one CSV column and writes a review list |
| [`amounts-in-words`](skills/amounts-in-words/SKILL.md) | Writing money amounts in words in English and Arabic for invoices, cheques and contracts | `check_amount.py`: checks that an English amount in words equals the figure |

## Installing a skill

Copy the skill's folder, with everything in it, into a skills directory:

- for yourself, in every project: `~/.claude/skills/`
- for one project: `.claude/skills/` inside that project

For example, on Linux or macOS:

```
cp -r skills/rtl-docs ~/.claude/skills/
```

On Windows, copy the folder with File Explorer or with
`Copy-Item -Recurse skills\rtl-docs $HOME\.claude\skills\`.

The folder name must stay the same as the `name` in its `SKILL.md`. Skills
are independent; install only the ones you want. The model loads a skill
when a request matches its description.

## Running the scripts on their own

The scripts need Python 3.10 or later and nothing else. Each has `--help`.

```
python skills/blind-eval/scripts/score.py results.csv --threshold 0.8
python skills/release-leak-check/scripts/scan.py path/to/repo
python skills/rtl-docs/scripts/bidi_check.py document.txt
python skills/record-dedupe/scripts/dedupe.py people.csv --column name
python skills/amounts-in-words/scripts/check_amount.py 1234.56 "One thousand two hundred thirty-four dollars and fifty-six cents"
```

Safe defaults:

- `score.py`, `scan.py` and `check_amount.py` only read.
- `bidi_check.py` only reads unless `--fix-out FILE` is given, and then
  writes a new file and refuses to replace an existing one.
- `dedupe.py` writes two new CSV files and refuses to replace existing
  files unless `--overwrite` is given.
- No script deletes anything, runs other programs, or uses the network.
  `dedupe.py --scorer` imports the module you name, which runs that
  module's code.

Exit codes: 0 for success or "nothing found", 1 when the check found
something (`scan.py`, `bidi_check.py`) or the amounts disagree
(`check_amount.py`), 2 for bad input or usage.

## Optional libraries

Two skills mention separate libraries that can do more than the bundled
scripts. They are not needed, not bundled, and are installed from their
repositories:

```
pip install git+https://github.com/RealAoss/ismatch
pip install git+https://github.com/RealAoss/samename
pip install git+https://github.com/RealAoss/tradename
pip install git+https://github.com/RealAoss/spelledout
```

The first three are name scorers that can be plugged into `dedupe.py`; the
last generates amounts in words. See each README for what it does.

## Limits

- The scripts are helpers, not guarantees. `scan.py` and `bidi_check.py`
  match patterns and apply heuristics: a clean result lowers risk and does
  not prove there is nothing to find.
- `check_amount.py` verifies English only. Arabic amounts are written from
  the rules in the skill's reference and are not machine-checked.
- `dedupe.py` compares a single column with a general string similarity.
  Its default thresholds are starting points and have not been validated
  on any particular data.
- `scan.py` does not run git. History is scanned only from text you save
  and pass in, and binary files are skipped.
- The skills have been tested as code (see `tests/`). How reliably a model
  picks up each skill from its description has not been measured.

## Development

```
python -m unittest discover -s tests -v
```

The tests use only the standard library and temporary directories. They
cover each script, check every `SKILL.md` front matter and file reference,
and run `scan.py` on this repository. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT. See [LICENSE](LICENSE).
