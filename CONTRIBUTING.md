# Contributing

Corrections are especially welcome: a wrong grammar rule, a pattern that
misses or over-reports, a format detail that is out of date.

## Ground rules

- **Say only what is true and checked.** No accuracy figures without the
  data and method behind them. If something is a heuristic, call it one.
  If something was not tested, say so.
- **Scripts**: Python 3.10+, standard library only, a `--help`, read-only
  unless a flag says otherwise, never overwrite or delete a user's file by
  default, clear exit codes.
- **Skills**: one folder per skill under `skills/`, named like the `name`
  in its `SKILL.md`. The description says what the skill does and when to
  use it, on one line, at most 1024 characters. Keep `SKILL.md` under about
  300 lines and move detail into `references/`. In a skill with a script,
  every file in `references/` and `scripts/` must be mentioned in
  `SKILL.md`. An instruction-only skill has only `SKILL.md` and
  `references/example.md`.
- **Nothing personal** in the repository: no real names, emails, machine
  paths or hostnames, in files or in examples. Use reserved example
  domains and placeholders.
- **Tests**: every script change comes with a `unittest` test. Use
  `tempfile.TemporaryDirectory()` for files. Fake secrets in tests must be
  obviously fake and built by joining pieces, so that `scan.py` run on this
  repository stays clean. Write invisible and special characters in tests
  as escapes, never raw; the suite runs `find_hidden.py --strict` on the
  test files.

## Before opening a pull request

```
python -m unittest discover -s tests -v
python skills/release-leak-check/scripts/scan.py .
```

Both should pass. The test suite also runs the scanner on the repository
and validates every `SKILL.md`.

Add a line to `CHANGELOG.md` under an "Unreleased" heading.

## Reporting a problem

Include the command, the smallest input that shows the problem, what you
expected and what happened. For language rules, a reference or a native
speaker's confirmation helps. Do not paste real secrets or personal data
into an issue; replace them with fakes of the same shape.
