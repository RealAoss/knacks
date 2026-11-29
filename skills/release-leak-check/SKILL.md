---
name: release-leak-check
description: Pre-publication check of a repository or folder for things that must not become public, with a read-only scanner. Covers email addresses, user-home paths such as C:\Users\name or /home/name, private IP addresses and internal hostnames, API keys, tokens and private-key blocks, .env files, large binaries, missing LICENSE or README, and commits made under the wrong name or email, in the working tree and in saved git history text. Use before making a repo public, open-sourcing a project, pushing to GitHub for the first time, publishing a package or sharing a zip, and whenever the user asks whether a repo is safe to publish, whether it leaks anything personal, or to check for secrets or scrub personal information.
---

# Release leak check

Publishing is hard to undo: clones, forks, caches and package mirrors keep
what was pushed. This skill checks a folder before that step, covering both
the files as they are now and the history that would be pushed with them.

The scanner reports; it changes nothing. Deciding what to do about a finding
is a separate step that the user approves.

## Workflow

1. **Scan the working tree.**

   ```
   python scripts/scan.py <repo-folder>
   ```

   Output is one finding per line, `path:line: kind: redacted-match`, then a
   summary. Exit code 0 means nothing found, 1 means findings, 2 means the
   scan could not run. The secret itself is never printed, only its kind,
   its place and a masked form.

2. **Scan the history.** What is deleted from the working tree is still in
   old commits. The scanner does not run git; save the history as text and
   pass it in. Keep the saved file outside the repository.

   ```
   git log --all -p --format=fuller > ../history.txt
   python scripts/scan.py <repo-folder> --history ../history.txt \
       --expect-email <public commit email> --expect-name "<public name>"
   ```

   `--format=fuller` shows both author and committer. With `--expect-email`
   or `--expect-name`, every author/committer line that differs is reported
   as `commit-identity`. History findings are labelled `history:line`, the
   line being a line of the saved text.

   If you are not allowed to run git commands in this session, ask the user
   to produce the file. Do not skip the history silently: the summary line
   says "git history not scanned" when it was not, and your report should
   say the same.

3. **Triage every finding.** For each one decide: real and must be removed,
   real but intended to be public (a contact address, say), or a false
   positive. See `references/resolving.md` for what each kind means and how
   to fix it.

4. **Record accepted findings in an allow file** rather than ignoring the
   output, so the next run is clean and a new finding stands out:

   ```
   # allow.txt
   path:tests/fixtures/*
   kind:private-hostname
   security-contact
   ```

   `path:GLOB` suppresses a path, `kind:NAME` a whole kind, and any other
   line suppresses matches containing that text. Pass it with
   `--allow allow.txt`. Never put a real secret in the allow file.

5. **Fix, then rescan until clean.** A secret that reached any remote, or
   any other person, must be revoked and replaced at its issuer. Removing it
   from the files does not make it safe again.

6. **Report** what was scanned (tree, history or both), what was found by
   kind, what was fixed, what was accepted and why, and what the scanner
   cannot see (below).

## What the scanner checks

| Kind | Meaning |
|---|---|
| `email` | an email address |
| `win-home-path`, `unix-home-path` | a path containing a user name |
| `private-ip` | an address in the RFC 1918 ranges or the carrier-grade NAT range |
| `private-hostname` | a name ending in .internal, .corp, .lan, .local, .intranet or .localdomain |
| `aws-access-key`, `github-token`, `slack-token`, `google-api-key`, `stripe-key`, `sk-key`, `jwt` | a token with a recognisable shape |
| `secret-assignment` | a quoted value of 12 or more characters assigned to a name containing key (as a word of its own: `signing_key`, `ENCRYPTION_KEY`, `accessKey`), secret, token or password. Ordinary keys are skipped: `primary_key`, `sort_key`, `cache_key`, `public_key`, `key_name`, a variable called just `key`, or a value that is a plain lowercase word |
| `url-credentials` | a URL with a password before the host |
| `private-key` | the header line of a private-key block |
| `env-file` | a `.env`-style file (example and sample files are exempt) |
| `large-file` | bigger than `--max-file-mb` (default 5); contents are not scanned |
| `missing-file` | no README or no LICENSE at the top level |
| `commit-identity` | history has an author or committer other than the expected one |

Documentation placeholders are ignored by default: addresses at reserved
example domains, `noreply` addresses, and home paths whose user is a
placeholder such as `name` or `user`. `--no-default-ignores` reports those
too.

## Limits to state in the report

- Pattern matching finds known shapes. A password in a comment, a customer
  name, or a token with an unfamiliar format passes unnoticed. A clean scan
  lowers the risk; it is not proof.
- Binary files are skipped. Author names inside office documents and PDFs,
  location data in photos, and anything inside archives are not checked.
- The tree scan reads every file under the folder, including files git
  would ignore, and it skips `.git`, `node_modules`, virtual environments
  and caches. Something reported may not be tracked, and something inside a
  skipped folder is not reported.
- History is only as complete as the text supplied. Stashes, unreachable
  commits and other remotes are not in `git log --all`.

## Files

- `scripts/scan.py` - the scanner. `python scripts/scan.py --help` lists
  all options (`--history`, `--expect-email`, `--expect-name`, `--allow`,
  `--exclude`, `--max-file-mb`, `--no-default-ignores`,
  `--no-required-files`).
- `references/resolving.md` - what to do about each kind of finding,
  including secrets already in history and commits under the wrong
  identity. Read it when there are findings to resolve.
