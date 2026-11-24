---
name: honest-readme
description: Writing a README, release notes or a changelog entry that a reader can trust, with an advisory lint script. Says what the project is in the first two sentences, shows one real example that was actually run, states scope and non-goals, reports measured numbers together with how and on what they were measured, lists known failures, marks what was not tested, avoids hype words and invented statistics, and keeps install instructions true, for example not claiming a package index listing that does not exist. Use whenever a README, project description, release announcement, changelog or package summary is being written, reviewed or updated, before publishing a repository or a release, when the user asks to make documentation more honest, less like marketing or more credible, and whenever a claim such as fast, accurate, tested or production-ready is about to be written down.
---

# Honest README

A README is a set of claims a stranger will act on: they will install the
thing, run the example, and rely on the numbers. Each claim that turns out
false costs them time and costs the project its credibility, and readers
generalise: one invented benchmark makes them doubt the true ones.

The standard is simple to state. **Write only what you checked, say how you
checked it, and say what you did not check.**

## Before writing: collect the facts

Do these in the session, not from memory. If one cannot be done, the
README says so instead of asserting the result.

1. **Run the example you intend to show.** Copy the command and its real
   output. If it cannot be run here, label it "not run" or leave it out.
2. **Run the install steps as written**, in a clean place if possible. If
   the package is not on a package index, the install line must not use
   the index form; install from the repository URL or from source instead.
   Never write `pip install name` or `npm install name` for a name that has
   not been published. Someone else may own that name.
3. **Run the tests** and note the count, the command, the platform and the
   language version.
4. **For every number** you want to quote, find the data, the method and
   the date. No source, no number.
5. **List what fails**: open bugs, inputs that give wrong results,
   platforms never tried.

## What the README contains

In this order; `references/template.md` has a skeleton and a release-notes
skeleton.

1. **What it is, in two sentences.** What kind of thing (library, command,
   service), what it does, for whom. No adjectives doing the work of
   facts. A reader should be able to stop here and know whether to go on.
2. **One real example.** Input and actual output. Short enough to read,
   complete enough to paste.
3. **Install.** Commands that work as written, with the required versions.
   Code blocks without shell prompt characters, so they paste cleanly.
4. **Usage.** The common cases. Link to more instead of listing every
   option.
5. **Scope and non-goals.** What it is for, and what it deliberately does
   not do. This saves the most reader time per line.
6. **Results, if any are claimed.** Each number with: what was measured,
   on what data or machine, how many cases, by which command, and when.
   Counts next to percentages. If the test set was also used for tuning,
   say so (the `blind-eval` skill in this pack covers doing this properly).
7. **Limits and known failures.** Concrete: "fails on files over 2 GB",
   not "may have some limitations".
8. **Not tested.** Platforms, versions, sizes, languages and
   configurations that were never tried. "Not tested on macOS" is useful
   and costs nothing.
9. **Status and maintenance.** Experimental or stable, who maintains it,
   whether issues are answered.
10. **Licence.** And the licence of bundled data or code if different.

## Wording

- Replace an adjective with the fact behind it. "Fast" becomes "processes
  the 10,000-row sample in 0.4 s on the machine described below". If there
  is no fact behind it, delete the adjective.
- Hedge exactly as much as the evidence requires: "works" if tested,
  "should work, not tested" if not, nothing if unknown.
- Heuristics are called heuristics. A check that can miss things says that
  a clean result is not proof.
- Do not write for search engines or for applause. No "blazing",
  "revolutionary", "seamless", "production-ready", "battle-tested",
  "state-of-the-art", no rocket emoji.
- Comparisons name the other tool, its version, and its settings, and give
  it its best configuration.
- A badge is a claim too. Only add badges that are generated from a real
  build, coverage run or published package.

## Release notes

- Say what changed for the user, grouped as added, changed, fixed,
  removed. Breaking changes first and marked.
- "Fixed" means a test or a reproduction now passes. Otherwise write
  "attempted fix, not confirmed".
- Include what is still broken in this release, and what was not tested.
- No version is "the best yet". Say what is different.

## The lint script

```
python scripts/readme_check.py README.md
python scripts/readme_check.py README.md --strict
python scripts/readme_check.py CHANGELOG.md --json
```

It reports, with line numbers: `missing-section` (install, usage, limits,
licence), `no-summary`, `no-example`, `hype` (a fixed word list),
`unmeasured-number` (a percentage or "N times faster" with no word nearby
about measurement), `prompt-in-code` (code blocks with `$` or `>` prompts),
`dead-link` (relative links to files that do not exist) and `install-claim`
(an install command that names a package index, as a reminder to confirm
the listing; the script does not use the network).

Findings are advisory. The exit code is 0 even with findings, unless
`--strict` is given. The script only reads.

What it cannot do, and you must: tell whether the example was run, whether
a number is true, whether the limits section is complete, or whether an
honest sentence is also a clear one. A README can pass the lint and still
mislead. A changelog will get `missing-section` findings that do not apply;
ignore those.

## Before publishing

Read the README as a stranger who will do exactly what it says. Run the
example again from the text of the README, not from memory. Check every
number against its source one more time. Then say in your own report to the
user which claims you verified in this session and which you took on trust.

## Files

- `scripts/readme_check.py` - the advisory lint (`--strict`, `--no-links`,
  `--json`).
- `references/template.md` - a README skeleton, a release-notes skeleton,
  hype words with what to write instead, and how to report a measurement.
  Read it when drafting from scratch.
