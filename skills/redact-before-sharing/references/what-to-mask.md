# What to mask, and what the script finds

## Placeholder kinds

| Placeholder | What `scripts/mask.py` replaces | How it is recognised |
|---|---|---|
| `[PRIVATE_KEY_n]` | a whole private-key block | the BEGIN line to the END line |
| `[TOKEN_n]` | access keys and tokens | well-known prefixes and shapes, and three-part web tokens |
| `[SECRET_n]` | the quoted value in lines such as `password = "..."`, and the password in a URL of the form `scheme://user:password@host` | the name on the left contains key, secret, token or password |
| `[EMAIL_n]` | email addresses | pattern |
| `[IBAN_n]` | bank account numbers in IBAN form | pattern and checksum |
| `[CARD_n]` | payment card numbers, 13 to 19 digits | pattern and Luhn checksum |
| `[IP_n]` | IPv4 addresses | four numbers from 0 to 255 |
| `[PHONE_n]` | phone numbers | leading plus sign, or grouped digits |
| `[USER_n]` | the user name in a home-directory path | the folder after `Users` or `home` |
| `[NAME_n]` | names you supply | exact words, any capitalisation, whole words only |

When two kinds overlap, the one higher in the table wins.

## What it does not find

Look for these yourself and pass them with `--name` (the option masks any
literal text, not only names of people):

- names of people, companies, products, projects and customers;
- postal addresses, dates of birth, national identity and tax numbers,
  passport and licence numbers, vehicle plates;
- account, customer, patient, order and ticket numbers;
- internal host names and URLs of private systems;
- IPv6 addresses and hardware addresses;
- secrets with no recognisable shape, such as a password in a sentence or
  a key in an unquoted configuration value;
- free text that describes a person (role, employer, place, a medical or
  legal detail).

## By kind of document

**Logs and stack traces.** User names in paths, host names, IP addresses,
session and request identifiers, tokens in URLs and headers, emails in
login lines. Check query strings: values after `token=`, `key=` and `sig=`
are often unquoted and not caught.

**Configuration files.** Every value, not only the ones named password.
Connection strings carry a user, a password and a host in one line. It is
often simpler to share the keys with all values removed.

**Database rows and CSV exports.** Mask whole columns, not individual
matches: decide per column whether it identifies a person, and replace the
column. A spreadsheet tool or a short script does this better than pattern
matching.

**Emails and chat transcripts.** Names in greetings and signatures, phone
numbers in signatures, quoted earlier messages, attachment names.

**Code.** Sample data in tests and comments, author names in file headers,
internal package registries and URLs.

## Briefing an assistant about placeholders

Put this, or its equivalent, with the masked text:

```
Values in square brackets such as [EMAIL_1] or [NAME_2] are placeholders
for real values that have been removed. Keep each placeholder exactly as
written, including the brackets, when you refer to it. Do not invent new
placeholders and do not try to guess the original values.
```

Then check the reply: `unmask` exits with code 1 and names any placeholder
it could not restore.

## The mapping file

JSON, one object: a format marker, a version, and `entries`, which maps
each placeholder to its original text.

- It contains everything that was removed. Treat it like the unmasked
  document.
- Keep it outside any folder that is shared, synced or under version
  control. If it must live in a repository folder, add its name to the
  ignore file first.
- One mapping per case or per conversation keeps placeholders consistent
  across several documents (`--update-map`) and makes it clear when the
  mapping can be removed.
- The script does not encrypt it.

## Checking the result

A second pass with a different tool catches different things. After
masking, the `release-leak-check` skill's scanner in this pack can be run
on the folder holding the masked file; it should report nothing in that
file. Then read the text once as an outsider would: could you tell who or
which company this is about?
