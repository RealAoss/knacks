# Templates and wording

Angle brackets mark what to fill in. Delete any section that would be
empty, except Limits and Not tested: if those are empty, the project has
not been looked at closely enough.

## README skeleton

```
# <name>

<What kind of thing it is and what it does, in one sentence.> <Who it is
for, or the situation it is for, in a second sentence.>

## Example

<One command or call, exactly as run.>

<Its actual output, copied, shortened only with a visible "...".>

## Install

<Commands that were run and worked. Required language and system versions.
If it is not published to a package index, install from the repository or
from source and say so.>

## Usage

<The two or three common cases. A pointer to the rest.>

## Scope

<What it is for.>

Not goals:

- <Something a reader might expect that it deliberately does not do.>

## Results

<Only if a number is claimed. See "Reporting a measurement" below.>

## Limits and known failures

- <A concrete input, size, platform or case where it fails or is wrong.>

## Not tested

- <Platforms, versions, sizes, languages or configurations never tried.>

## Status

<Experimental, in use by the author, or stable. Whether issues are read.>

## Licence

<Name of the licence and the file it is in.>
```

## Release notes skeleton

```
## <version> - <date>

<One sentence: what this release is about.>

### Breaking

- <What stops working, and what to do instead.>

### Added

- <New thing, from the user's point of view.>

### Changed

- <Behaviour that differs from the previous version.>

### Fixed

- <What was wrong, and how the fix was confirmed.>

### Known problems

- <What is still wrong in this release.>

### Not tested

- <What this release was not checked on.>
```

## Reporting a measurement

A number is usable when the reader could, in principle, get it again. Give:

- **What**: the quantity and its unit (seconds per file, recall, memory).
- **On what**: the data set or inputs, their size, where they come from,
  and whether they were also used while developing.
- **How**: the command or script, the number of runs, and whether the
  figure is a mean, a median or a best run.
- **Where**: machine, operating system and language version, for timings.
- **When**: the date and the version or commit measured.
- **Counts**: "47 of 50", not only "94%". With few cases, say so.
- **Misses**: the cases that failed, or where they are listed.

A sentence that carries all of it:

> On the 50 hand-labelled pairs in `eval/blind.csv` (written by someone who
> had not seen the code), version 0.3.1 matched 47 and missed 3; the misses
> are listed in `eval/misses.md`. Measured once, on 2026-11-24, with
> `python eval/run.py`.

If any part is missing, either go and get it or do not publish the number.
"About twice as fast in my use" is acceptable when labelled as an
impression and not as a measurement.

## Words to replace

| Instead of | Write |
|---|---|
| fast, blazing, lightning-fast | the time, the input size and the machine |
| lightweight | the installed size, the dependency count |
| simple, easy, effortless | the number of steps, shown |
| powerful, flexible | the specific things it can do |
| robust, reliable, battle-tested | what it was tested against, and for how long it has been used and by whom |
| production-ready, enterprise-grade | who runs it, at what scale, since when; or delete |
| secure | the threat it addresses, and what it does not address |
| accurate, state-of-the-art | the measurement, as above, and the baseline |
| seamless integration | the systems it was actually connected to |
| supports X | "tested with X version N", or "should work with X, not tested" |
| fully tested, 100% coverage | the test count, the coverage figure and what produced it |
| always, never, guaranteed | the conditions under which it holds |
| coming soon | nothing; a README describes what exists |

## Common false statements, usually unintended

- An install command for a package index where the project was never
  published, copied from habit.
- A badge copied from another project that points to nothing or to someone
  else's build.
- An example written by hand that was never run, with output that the code
  does not produce.
- "Works on Windows, macOS and Linux" after running it on one of them.
- A feature list that includes planned features.
- A benchmark from an old version, left in after the code changed.
- A licence named in the README that differs from the licence file.
- Screenshots of an earlier interface.

Each of these is found by doing what the README says and comparing.
