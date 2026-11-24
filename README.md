# knacks

A small pack of Agent Skills for Claude. Each skill is a folder with a
`SKILL.md` that tells the model how to approach one kind of task, reference
notes it reads when needed, and a Python script that does the mechanical
part. The scripts also work on their own from a terminal.

The ten skills cover tasks where a plausible-looking answer is easy to
produce and a correct one takes care.

## The skills

| Skill | What it is for | Script |
|---|---|---|
| [`blind-eval`](skills/blind-eval/SKILL.md) | Evaluating a matcher, classifier or heuristic without fooling yourself: tuned dev set, independently written blind set run once, baselines at their best threshold, every miss listed | `score.py`: precision, recall and F1 at a threshold, the best-F1 threshold, false positives and negatives |
| [`release-leak-check`](skills/release-leak-check/SKILL.md) | Checking a repository before it is published: personal data, secrets, missing licence, wrong commit identity, in the files and in saved git history | `scan.py`: read-only scanner with redacted output |
| [`rtl-docs`](skills/rtl-docs/SKILL.md) | Mixing Arabic or Hebrew with Latin text and numbers in HTML, Word, Markdown, terminals and spreadsheets | `bidi_check.py`: reports unisolated mixed-direction text, unbalanced bidi controls and invisible characters |
| [`record-dedupe`](skills/record-dedupe/SKILL.md) | Finding duplicate people or companies in a list, with a review band and a guard against chaining | `dedupe.py`: clusters one CSV column and writes a review list |
| [`amounts-in-words`](skills/amounts-in-words/SKILL.md) | Writing money amounts in words in English and Arabic for invoices, cheques and contracts | `check_amount.py`: checks that an English amount in words equals the figure |
| [`hidden-unicode-check`](skills/hidden-unicode-check/SKILL.md) | Finding invisible and deceptive characters in code, docs, prompts and skill files: bidi controls, tag characters, zero-width characters, variation-selector runs, look-alike letters; and the legitimate uses to leave alone | `find_hidden.py`: read-only scanner that prints positions and code points, never the character |
| [`redact-before-sharing`](skills/redact-before-sharing/SKILL.md) | Masking personal and secret values before text goes to an AI assistant, a ticket or a chat, and restoring them afterwards | `mask.py`: `mask` and `unmask` with stable placeholders and a mapping file you name |
| [`spreadsheet-safe-csv`](skills/spreadsheet-safe-csv/SKILL.md) | CSV files that Excel, LibreOffice and Google Sheets open without damage: encoding, formula injection, leading zeros, long numbers, dates, separators; and when to write an xlsx instead | `csv_audit.py`: read-only report of risky cells by row and column |
| [`honest-readme`](skills/honest-readme/SKILL.md) | A README and release notes a reader can trust: one real example, scope, measured numbers with their method, known failures, what was not tested, true install steps | `readme_check.py`: advisory lint for missing sections, hype words, unexplained percentages, prompts in code blocks, dead relative links |
| [`subagent-brief`](skills/subagent-brief/SKILL.md) | Delegating to another agent: a brief that stands on its own, explicit boundaries, a factual report, blind review, and checking the result before calling it done | `brief_check.py`: lint of a draft brief for goal, location, boundaries, definition of done, report format and vague phrases |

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
python skills/hidden-unicode-check/scripts/find_hidden.py path/to/folder --strict
python skills/redact-before-sharing/scripts/mask.py mask notes.txt --map private.map.json --out notes.masked.txt
python skills/spreadsheet-safe-csv/scripts/csv_audit.py export.csv
python skills/honest-readme/scripts/readme_check.py README.md
python skills/subagent-brief/scripts/brief_check.py brief.md
```

Safe defaults:

- `score.py`, `scan.py`, `check_amount.py`, `find_hidden.py`,
  `csv_audit.py`, `readme_check.py` and `brief_check.py` only read.
- `mask.py` writes the mapping file at the path given with `--map`, and
  the output file when `--out` is given. It refuses to replace an existing
  output file, changes an existing mapping only with `--update-map` (which
  adds entries and keeps the old ones), and never prints the mapping. The
  mapping holds the original values; keep it out of anything you share.
- `bidi_check.py` only reads unless `--fix-out FILE` is given, and then
  writes a new file and refuses to replace an existing one.
- `dedupe.py` writes two new CSV files and refuses to replace existing
  files unless `--overwrite` is given.
- No script deletes anything, runs other programs, or uses the network.
  `dedupe.py --scorer` imports the module you name, which runs that
  module's code.

Exit codes: 0 for success or "nothing found", 1 when the check found
something (`scan.py`, `bidi_check.py`, `find_hidden.py`, `csv_audit.py`,
`brief_check.py`), the amounts disagree (`check_amount.py`) or a
placeholder could not be restored (`mask.py unmask`), 2 for bad input or
usage. `readme_check.py` is advisory and exits with 0 unless `--strict` is
given.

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

Three other skills point to separate, optional tools with a wider scope
than the bundled scripts. They are not needed and not bundled; see each
repository's README for what the tool does and how to install and run it:

- `hidden-unicode-check`: https://github.com/RealAoss/ghostglyph
- `redact-before-sharing`: https://github.com/RealAoss/blackbar
- `spreadsheet-safe-csv`: https://github.com/RealAoss/cellsafe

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
- `find_hidden.py` uses a short hand-picked table of look-alike letters,
  not the full Unicode confusables data, and does not report unusual
  spaces. Its rules for what is legitimate can be gamed; `--strict`
  reports everything.
- `mask.py` finds values that have a recognisable shape. Names are masked
  only when you supply them, and masked text can still identify a person
  through context. Its miss rate on real documents has not been measured.
- `csv_audit.py` encodes how spreadsheet programs commonly treat cells. The
  rules were not verified by opening files in each program and version.
- `readme_check.py` and `brief_check.py` match words and structure. They
  cannot tell whether a claim is true or a brief is clear.
- The skills have been tested as code (see `tests/`). How reliably a model
  picks up each skill from its description has not been measured.

## Development

```
python -m unittest discover -s tests -v
```

The tests use only the standard library and temporary directories. They
cover each script, check every `SKILL.md` front matter and file reference,
and run `scan.py`, `find_hidden.py` and `readme_check.py` on this
repository. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT. See [LICENSE](LICENSE).
