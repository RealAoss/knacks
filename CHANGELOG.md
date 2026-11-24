# Changelog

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
