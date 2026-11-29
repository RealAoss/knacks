# Changelog

## 0.3.0 - 2026-11-29

Seventeen instruction-only skills, 27 in total. They were previously
published as separate repositories, one skill each, and now live here. Each
has its `SKILL.md`, copied unchanged, and the worked example from its old
README in `references/example.md`. They have no scripts. The ten existing
skills and their scripts are unchanged.

- Added: `acceptance-criteria`, `alt-text-context-editor`,
  `arabic-ui-review`, `bug-report-distiller`, `consent-copy-review`,
  `dataset-dictionary-drafter`, `faq-from-tickets`, `form-error-copy`,
  `interview-evidence-coder`, `meeting-to-actions`, `policy-change-brief`,
  `quote-comparison`, `release-note-editor`, `research-claim-audit`,
  `study-from-notes`, `support-handoff`, `translation-glossary-builder`.
- README: the skills table is now grouped by kind of task and says which
  skills have a tested helper script and which are instruction-only.
- Tests: the front matter test covers all 27 skills and checks that each
  description says when to use the skill; the instruction-only skills must
  contain exactly `SKILL.md` and `references/example.md`. The file
  reference and script tests apply to the ten scripted skills.

Not tested: the tests check the files of the new skills, not the answers a
model gives with them. Some of the new `SKILL.md` files contain Arabic text;
the ASCII-only check still applies to the files it was written for.

## 0.2.1 - 2026-11-29

Bug fixes, each with a regression test.

- `find_hidden.py`: the emoji flag exemption for tag characters accepted
  any tag run after U+1F3F4, so hidden text after a black flag passed with
  exit code 0. Only a real subdivision flag (5 or 6 tag lowercase letters
  or digits, then U+E007F) is now a note; anything else is a
  `tag-character` warning.
- `find_hidden.py`: a single variation selector after a non-ASCII letter
  (for example Hebrew alef or e with acute) was not reported, although the
  documentation said it would be. A selector is now silent only after a
  base on a small built-in list (emoji and symbols, keycap bases,
  ideographs, math operators with a standardized variant, Myanmar,
  Phags-pa).
- `mask.py`: on Windows, masked or restored text written to standard
  output had its line endings translated (LF became CRLF, CRLF became
  CR CR LF). Standard output and standard input are now handled as bytes,
  so the round trip is byte for byte.
- `mask.py`: input that already contained a name such as `EMAIL_1`
  without brackets made `unmask` exit 1 with a misleading warning although
  everything was restored. Such names are no longer used for new
  placeholders, are recorded in the mapping file (`literal`), and `unmask`
  warns about a name without brackets only when `mask` produced it.
- `check_amount.py`: the figure was parsed by silently deleting characters,
  so `(5.00)` agreed with "five dollars" and `1e3` with "thirteen dollars".
  A figure is now digits with optional thousands grouping (commas or
  spaces), one decimal point, and an optional minus, currency sign or
  three-letter code; accounting parentheses mean a negative amount.
  Anything else exits 2 with "cannot parse figure".
- `scan.py`: `secret-assignment` matched only `api_key`-style names,
  although the skill promised any name containing key. Names with key as a
  word of their own (`signing_key`, `ENCRYPTION_KEY`, `accessKey`) are now
  reported; ordinary keys (`primary_key`, `sort_key`, `public_key`,
  `key_name`, a variable called just `key`, plain lowercase word values)
  are not. The 12-character minimum value length is unchanged.
- `score.py`: a CSV or JSONL file that is not UTF-8 crashed with a
  traceback. It is now an input error with exit code 2 and a clear
  message; a UTF-8 byte order mark is still accepted.

Tested on Windows with Python 3.14 only.

## 0.2.0 - 2026-11-24

Five more skills, ten in total. The first five are unchanged.

- `hidden-unicode-check`: invisible and deceptive characters, the
  legitimate uses to leave alone, and `find_hidden.py`.
- `redact-before-sharing`: masking before sharing and restoring afterwards,
  and `mask.py` (`mask`, `unmask`).
- `spreadsheet-safe-csv`: what spreadsheet programs do to CSV cells, when to
  write an xlsx instead, and `csv_audit.py`.
- `honest-readme`: what a trustworthy README and release notes contain, and
  the advisory `readme_check.py`.
- `subagent-brief`: briefs, boundaries, blind review and checking delegated
  work, and `brief_check.py`.
- Unit tests for the five new scripts. The test suite now also runs
  `find_hidden.py` on the new skills and the tests, and `readme_check.py`
  on this README.

Not tested: before this release the new scripts and tests were run only on
Windows with Python 3.14, not on Linux and not on Python 3.10 or 3.12. The
spreadsheet rules in `csv_audit.py` were not checked
against the programs themselves. How reliably a model picks up each skill
from its description has not been measured.

## 0.1.0 - 2026-11-24

First version.

- `blind-eval`: evaluation protocol and `score.py`.
- `release-leak-check`: pre-publication checklist and `scan.py`.
- `rtl-docs`: mixed-direction text guidance and `bidi_check.py`.
- `record-dedupe`: deduplication method and `dedupe.py`.
- `amounts-in-words`: English and Arabic amounts in words and
  `check_amount.py` (English verification only).
- Unit tests for every script and for the skill front matter; CI on Linux
  and Windows with Python 3.10, 3.12 and 3.14.
