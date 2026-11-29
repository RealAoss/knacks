# knacks

A pack of 27 Agent Skills for Claude. Each skill is a folder with a
`SKILL.md` that tells the model how to approach one kind of task, and
reference notes it reads when needed. The skills cover tasks where a
plausible-looking answer is easy to produce and a correct one takes care.

There are two kinds:

- **With a tested helper script (10 skills).** These also have a Python
  script in `scripts/` that does the mechanical part, with unit tests in
  `tests/`. The scripts also work on their own from a terminal.
- **Instruction-only (17 skills).** These are a `SKILL.md` and a worked
  example in `references/example.md`, with no script. They were previously
  published as 17 separate repositories, one skill each, and now live here.
  Their instructions are unchanged.

## The skills

In the tables, a script name means the skill includes a tested helper
script; "instruction-only" means it does not.

### Checking and publishing

| Skill | What it does | Script |
|---|---|---|
| [`release-leak-check`](skills/release-leak-check/SKILL.md) | Checks a repository before it is published for personal data, secrets, a missing licence and the wrong commit identity, in the files and in saved git history | `scan.py` |
| [`hidden-unicode-check`](skills/hidden-unicode-check/SKILL.md) | Finds invisible and deceptive characters (bidi controls, tag characters, zero-width characters, look-alike letters) in code, docs, prompts and skill files, and leaves legitimate uses alone | `find_hidden.py` |
| [`redact-before-sharing`](skills/redact-before-sharing/SKILL.md) | Masks personal and secret values before text goes to an AI assistant, a ticket or a chat, and restores them afterwards | `mask.py` |
| [`honest-readme`](skills/honest-readme/SKILL.md) | Writes a README and release notes a reader can trust: a real example, scope, measured numbers with their method, known failures, true install steps | `readme_check.py` |
| [`release-note-editor`](skills/release-note-editor/SKILL.md) | Turns changelogs, pull requests and tickets into user-facing release notes that keep rollout, plan and platform limits accurate | instruction-only |

### Text and documents

| Skill | What it does | Script |
|---|---|---|
| [`amounts-in-words`](skills/amounts-in-words/SKILL.md) | Writes money amounts in words in English and Arabic for invoices, cheques and contracts | `check_amount.py` |
| [`policy-change-brief`](skills/policy-change-brief/SKILL.md) | Compares two versions of a policy or procedure and summarizes what changed, who is affected, timing and exceptions, quoting both versions | instruction-only |
| [`consent-copy-review`](skills/consent-copy-review/SKILL.md) | Reviews consent screens, cookie banners and opt-in text for clear choices, purpose, scope and withdrawal, and drafts a plain-language revision | instruction-only |
| [`form-error-copy`](skills/form-error-copy/SKILL.md) | Writes accessible, actionable form validation messages and error summaries from the field labels and the rules actually enforced | instruction-only |
| [`alt-text-context-editor`](skills/alt-text-context-editor/SKILL.md) | Writes alt text from an image's purpose and surrounding content, including linked images, icons, charts and decorative images | instruction-only |

### Data

| Skill | What it does | Script |
|---|---|---|
| [`spreadsheet-safe-csv`](skills/spreadsheet-safe-csv/SKILL.md) | Produces CSV files that Excel, LibreOffice and Google Sheets open without damage (encoding, formula injection, leading zeros, dates), and says when to write an xlsx instead | `csv_audit.py` |
| [`record-dedupe`](skills/record-dedupe/SKILL.md) | Finds duplicate people or companies in a list, with a review band and a guard against chaining | `dedupe.py` |
| [`dataset-dictionary-drafter`](skills/dataset-dictionary-drafter/SKILL.md) | Drafts a data dictionary (meaning, units, nulls, valid values) from a sample dataset and notes, separating observed facts from assumptions | instruction-only |
| [`quote-comparison`](skills/quote-comparison/SKILL.md) | Compares supplier quotes on a common quantity, currency and delivery scope, showing unit and total cost with the calculation and open questions | instruction-only |

### Arabic and right-to-left

| Skill | What it does | Script |
|---|---|---|
| [`rtl-docs`](skills/rtl-docs/SKILL.md) | Gets Arabic or Hebrew mixed with Latin text and numbers right in HTML, Word, Markdown, terminals and spreadsheets | `bidi_check.py` |
| [`arabic-ui-review`](skills/arabic-ui-review/SKILL.md) | Reviews Arabic interface strings against their source for meaning, grammar, placeholders and right-to-left rendering, and proofreads Arabic text | instruction-only |
| [`translation-glossary-builder`](skills/translation-glossary-builder/SKILL.md) | Builds a bilingual terminology glossary from aligned source and target text, marking terms approved, provisional or unresolved | instruction-only |

### Product and support

| Skill | What it does | Script |
|---|---|---|
| [`acceptance-criteria`](skills/acceptance-criteria/SKILL.md) | Turns a feature request or user story into testable acceptance criteria with boundary cases, and lists the decisions still missing | instruction-only |
| [`bug-report-distiller`](skills/bug-report-distiller/SKILL.md) | Turns a customer's account of a problem into an engineering bug report with reproduction steps, expected and actual behavior, and open questions | instruction-only |
| [`support-handoff`](skills/support-handoff/SKILL.md) | Summarizes an open support case for the next agent or shift: what was tried, the customer's current state and the single next check | instruction-only |
| [`faq-from-tickets`](skills/faq-from-tickets/SKILL.md) | Drafts FAQ or help-center entries by clustering anonymized support tickets and their resolutions, with source ticket IDs | instruction-only |
| [`meeting-to-actions`](skills/meeting-to-actions/SKILL.md) | Extracts decisions, action items, owners and deadlines from meeting notes, each with a supporting quote, keeping open proposals separate | instruction-only |

### Research and study

| Skill | What it does | Script |
|---|---|---|
| [`research-claim-audit`](skills/research-claim-audit/SKILL.md) | Checks claims in a draft against the supplied studies, flags mismatches in population, outcome, design and certainty, and proposes narrower wording | instruction-only |
| [`interview-evidence-coder`](skills/interview-evidence-coder/SKILL.md) | Codes user interview transcripts into observations, goals and themes, keeping participant IDs, quotes and counterexamples traceable | instruction-only |
| [`study-from-notes`](skills/study-from-notes/SKILL.md) | Quizzes a learner one question at a time, or builds a worksheet, using only their own notes and citing the note behind each answer | instruction-only |

### Agents and evaluation

| Skill | What it does | Script |
|---|---|---|
| [`subagent-brief`](skills/subagent-brief/SKILL.md) | Delegates to another agent with a brief that stands on its own, explicit boundaries, a factual report, and a check of the result before calling it done | `brief_check.py` |
| [`blind-eval`](skills/blind-eval/SKILL.md) | Evaluates a matcher, classifier or heuristic without fooling yourself: tuned dev set, blind set run once, baselines at their best threshold, every miss listed | `score.py` |

## Installing a skill

Copy the skill's folder, with everything in it, into a skills directory:

- for yourself, in every project: `~/.claude/skills/<name>/`
- for one project: `<project>/.claude/skills/<name>/`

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
- The instruction-only skills have no script. Their output depends on the
  model and on the material supplied; the worked example in each
  `references/example.md` shows the expected result for one input. The
  tests check only their front matter and files, not the answers a model
  gives with them.
- The scripts have been tested as code (see `tests/`). How reliably a model
  picks up each skill from its description has not been measured.

## Development

```
python -m unittest discover -s tests -v
```

The tests use only the standard library and temporary directories. They
cover each script, check the front matter of all 27 `SKILL.md` files and
the file references of the ten scripted skills,
and run `scan.py`, `find_hidden.py` and `readme_check.py` on this
repository. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT. See [LICENSE](LICENSE).
