---
name: redact-before-sharing
description: Masking personal and secret values in text before it is pasted into an AI assistant, a ticket, a chat or a forum, and restoring them in the answer afterwards, with a script that does both. Replaces emails, phone numbers, card numbers, IBANs, IP addresses, tokens and keys, passwords in config lines, home-directory user names and names supplied by the user with stable placeholders such as [EMAIL_1], keeps the placeholder mapping in a local file that is never shared, and explains what masking does not protect against. Use whenever logs, stack traces, config files, customer records, emails or database rows are about to leave the machine or be shown to a third party, when the user asks to anonymise, redact, mask, scrub or sanitise text, to remove PII or secrets before sharing, or to put the real values back into a reply, and before quoting real data in a bug report or support request.
---

# Redact before sharing

Text that is pasted into an assistant, a ticket or a chat is copied to
systems the author does not control. Most of the time the helper needs the
shape of the data, not the data: that the field holds an email, not whose
email it is. Masking replaces each sensitive value with a placeholder,
keeps the way back in a local file, and restores the values in whatever
comes back.

## Workflow

1. **Decide what must not leave.** Personal data (names, emails, phone
   numbers, addresses, account and card numbers, IDs), secrets (tokens,
   keys, passwords), and things that describe a private system (internal
   hosts, user names in paths, customer names). `references/what-to-mask.md`
   has the list and which items the script can and cannot find.

2. **Count first.** See what the script finds, without writing anything:

   ```
   python scripts/mask.py mask incident.log --dry-run --name "Jane Roe"
   ```

3. **Mask.** Name the mapping file yourself and put it somewhere that will
   not be shared or committed:

   ```
   python scripts/mask.py mask incident.log --map ../private/incident.map.json \
       --out incident.masked.log --name "Jane Roe" --name "Example Widgets Ltd"
   ```

   The same value always becomes the same placeholder, so the masked text
   still shows that two lines refer to the same person or host:

   ```
   before:  mail from jane.roe@example.com via 203.0.113.7, cc jane.roe@example.com
   after:   mail from [EMAIL_1] via [IP_1], cc [EMAIL_1]
   ```

   Names of people and organisations are **not** detected automatically.
   Ask the user for them and pass each with `--name`, or one per line in a
   file with `--names-file`.

4. **Read the masked text before it goes anywhere.** The script matches
   patterns and misses what has no pattern: a name it was not given, a
   street address, a customer number, a secret with an unfamiliar shape, a
   description that identifies someone. Mask those by hand or with another
   `--name`, and run again into new files.

5. **Share only the masked text.** Never the mapping file. If the masked
   text is going to an assistant, say that bracketed placeholders stand for
   real values and must be kept exactly as written.

6. **Restore.**

   ```
   python scripts/mask.py unmask reply.txt --map ../private/incident.map.json --out reply.restored.txt
   ```

   Exit code 1 means the reply contains a placeholder the mapping does not
   have (an invented `[EMAIL_9]`), or one that `mask` produced written
   without its brackets.
   Read those places; do not guess the value.

7. **Tidy.** The mapping file holds every original value in one place. The
   user decides when to remove it; do not delete it for them.

To mask a second document consistently with the first, pass the same
`--map` and add `--update-map`, which lets new values be added while
existing entries are kept. Without that flag an existing mapping is only
read.

## What the script does and does not write

- It never modifies the input and never replaces an existing `--out` file.
- The mapping file is written only at the path given with `--map`, with
  owner-only permissions where the system supports them. There is no
  default location.
- The mapping is never printed. The summary on standard error gives counts
  and line numbers per kind, not values.
- `unmask` prints or writes the restored text, which contains the real
  values again. That output is private.
- An input that already contains placeholder-shaped text with brackets
  (`[EMAIL_1]`) is refused, because restoring it could put values in the
  wrong places. The same name without brackets (`EMAIL_1`) is ordinary text:
  it is kept, never reused for a new placeholder, and recorded in the
  mapping, so `unmask` warns about a name without brackets only when `mask`
  produced it.
- Line endings (LF, CRLF) are kept byte for byte, on files and on standard
  input and output.

## What masking does not protect against

Tell the user these plainly; a masked file is safer, not anonymous.

- **Context identifies people.** "The only cardiologist in [NAME_1]'s
  village" or a job title with an employer and a date can identify someone
  with every name masked.
- **Structure and rare values leak.** Timestamps, amounts, order numbers,
  free-text notes and file names are left as they are.
- **Consistent placeholders are linkable on purpose.** Anyone reading the
  masked text learns that `[EMAIL_1]` appears in twelve lines.
- **It is not anonymisation in the legal sense.** With the mapping the data
  is fully recoverable; this is pseudonymisation. Whether sharing is
  allowed at all is a question for the data owner, not for the script.
- **A leaked secret is still leaked.** If a token was already pasted
  somewhere, masking it now changes nothing; it must be revoked.
- **Binary and rich formats are not handled.** Screenshots, PDFs, office
  documents and their metadata need other tools.

## Limits of detection

- Phone numbers need a leading plus sign or separators between groups; a
  bare run of digits is not treated as a phone number. Long grouped numbers
  can be masked as phones by mistake. `--skip PHONE` turns a kind off.
- Card numbers and IBANs are found only when their checksum is valid.
- IPv4 only. Every valid dotted quad except the loopback address is
  masked, including four-part version numbers.
- Tokens are recognised by a short list of well-known prefixes and by
  quoted values assigned to names containing key, secret, token or
  password. Other secrets pass through.
- In a Windows path the user name may contain up to two spaces only when
  the path continues after it.
- Matching is exact: the same email in different capitalisation gets two
  placeholders, so that restoring gives back exactly the original text.
- UTF-8 text only. The detection rules have unit tests; the miss rate on
  real documents has not been measured.

## A fuller tool

A separate, optional tool for this job is at
`https://github.com/RealAoss/blackbar`. It is not bundled and not needed by
this skill. See its README for what it detects and how to run it.

## Files

- `scripts/mask.py` - `mask` and `unmask`. `python scripts/mask.py mask --help`
  lists the options (`--map`, `--update-map`, `--out`, `--name`,
  `--names-file`, `--skip`, `--dry-run`).
- `references/what-to-mask.md` - what to look for by kind of document, what
  the script detects, the placeholder kinds, the mapping file, and how to
  brief an assistant about placeholders. Read it before masking anything
  that holds customer or patient data.
