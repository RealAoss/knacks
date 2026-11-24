---
name: spreadsheet-safe-csv
description: Producing CSV files that Excel, LibreOffice Calc and Google Sheets open without damaging the data, with a read-only audit script. Covers encoding for non-Latin text (UTF-8 with a byte order mark, or UTF-16 with tabs), formula injection through cells that start with =, +, - or @ and how to neutralise it, long digit strings and leading zeros turning into numbers or scientific notation, text silently converted to dates, separators and regional settings, line breaks inside cells, and when to stop using CSV and write a typed xlsx file instead. Use whenever a CSV or TSV export will be opened by a person in a spreadsheet program, when writing export code, when the user reports garbled characters, lost leading zeros, phone numbers or IDs shown as 1.23E+11, product codes or gene names turned into dates, everything in one column, or asks about CSV injection, and before sending a CSV that contains user-supplied text.
---

# Spreadsheet-safe CSV

A CSV file has no types, no encoding declaration and no agreed dialect.
A spreadsheet program guesses all three when the file is opened, and it
guesses per cell: text that looks like a number becomes a number, text that
looks like a date becomes a date, text that starts with an equals sign
becomes a formula. The original text is then gone from the sheet, and if
the user saves, gone from the file.

The reliable rule is short: **CSV is safe for programs to read and risky
for people to open.** When a person will open the file in a spreadsheet,
either prepare the CSV for that, accepting the trade-offs below, or give
them a real workbook.

## Decide first

| Situation | Produce |
|---|---|
| Another program will parse it | Plain RFC 4180 CSV, UTF-8, no byte order mark, no neutralising. Do not "protect" data a program needs intact |
| A person will open it in a spreadsheet, and the data has identifiers, codes, phone numbers, long numbers or free text | A typed `.xlsx` with those columns written as text |
| A person will open it, the data is plain words and ordinary numbers | CSV with the precautions below |
| Both | Two files, or an `.xlsx` for people and a CSV for programs |

Writing a typed workbook is covered by whatever spreadsheet library or
skill is available; the point here is to choose it when CSV cannot carry
the data safely.

## The hazards

1. **Encoding.** Excel on Windows has long opened a UTF-8 CSV without a
   byte order mark in the local legacy code page, which turns Arabic,
   Cyrillic, accented and CJK text into wrong characters. A UTF-8 byte
   order mark at the start fixes that in Excel and is accepted by
   LibreOffice and Google Sheets. Some other programs treat the mark as
   part of the first header name, so do not add it to files meant for
   programs.

2. **Formula injection.** A cell that starts with `=`, `+`, `-` or `@`
   (also a tab or carriage return) is read as a formula. With text from
   users, a cell like `=1+1` is the harmless case; formulas can also pull
   in outside data or, in older setups, start programs. Treat any
   user-supplied text in a file that people open as untrusted.

3. **Leading zeros and long numbers.** `00123` becomes 123. A digit string
   of 12 or more digits is shown in scientific notation, and beyond 15
   digits the remaining digits are replaced with zeros and cannot be
   recovered. Card numbers, IBAN digits, phone numbers, postal codes,
   barcodes, tracking and national ID numbers are all affected. A leading
   plus sign is dropped.

4. **Dates.** `1-2`, `3/4`, `10-12-2020`, `MAR1`, `SEPT2`, `Oct-4` become
   dates, and which of day and month comes first depends on the regional
   setting of the machine. `1E5` and `12E3` become numbers. Once converted,
   the original string is not stored.

5. **Separators and regional settings.** Where the decimal separator is a
   comma, Excel expects semicolons between fields, so a comma-separated
   file opens in one column, and `1,5` means one and a half in one region
   and something else in another.

6. **Line breaks in cells.** Legal when the cell is quoted, and
   spreadsheets handle them, but line-based tools, simple splitters and
   some importers break the row.

`references/applications.md` describes what each program does and the
import settings that avoid conversion.

## Writing a CSV that people will open

- Encode as UTF-8 with a byte order mark (`utf-8-sig` in Python). Use
  UTF-16 with tab separators only when a specific old Excel needs it.
- Use a real CSV writer, never string joining. Quote every field that
  contains the separator, a quote or a line break; double the quotes.
- Use CRLF line endings.
- Write dates as ISO 8601 (`2026-11-24`), which is unambiguous.
- Write numbers with a dot as the decimal separator and no thousands
  separator, and say so to the recipient if their region uses a comma.
- Neutralise formulas in text columns (next section).
- Do not rely on CSV for identifier columns. If the file must be CSV, tell
  the recipient to import it with those columns set to Text instead of
  double-clicking the file.

## Neutralising formulas

For every text cell whose first character is `=`, `+`, `-`, `@`, tab or
carriage return, put a single quote `'` in front of it, and let the CSV
writer quote the field. This is the commonly recommended defence.

Be honest about what it costs:

- It changes the data. The quote is part of the cell's text in the file,
  and spreadsheet programs may show it. Anything that reads the file back
  must strip it, and only where it was added.
- It must not be applied to genuine numbers: `-5` in a numeric column
  should stay a number.
- It is not a defence for a program that parses the file; that program
  should treat cells as data in the first place.
- A typed workbook, where the cell is stored as a string, has none of
  these problems.

Use inert examples such as `=1+1` or `=SUM(A1:A2)` when testing. Do not put
working exploit strings in test data, tickets or documentation.

## Auditing a file

```
python scripts/csv_audit.py export.csv
python scripts/csv_audit.py export.csv --json
python scripts/csv_audit.py data.txt --delimiter tab
```

One line per risky cell:
`file:Rrow:Ccolumn (letter 'header'): kind: value: message`, row 1 being the
header, then counts per kind. Kinds: `formula`, `leading-zero`,
`long-number`, `plus-dropped`, `scientific`, `date-like`, `locale-number`,
`newline`, and for the file `no-bom`, `not-utf8`, `utf16-separator`,
`sep-line`, `ragged-row`. Exit code 0 means nothing found, 1 means
findings, 2 means the file could not be read. The script only reads.

Read the result by column: one `date-like` hit in a column of product codes
means the whole column should be text.

Limits to state:

- The rules describe common default behaviour. They were written from the
  programs' documented and widely reported behaviour and are covered by
  unit tests of the rules themselves; they were not verified by opening
  files in each program and version.
- The audit cannot know which columns are meant to be numbers or dates. A
  real date column in `10/12/2020` form is reported, correctly, as
  ambiguous. ISO dates are not reported.
- Negative and signed plain numbers are not reported as formulas.
- It reads one file in one encoding, and guesses the separator from the
  first line unless `--delimiter` is given.

## A fuller tool

A separate, optional tool for this job is at
`https://github.com/RealAoss/cellsafe`. It is not bundled and not needed by
this skill. See its README for what it does and how to run it.

## Files

- `scripts/csv_audit.py` - the audit described above (`--delimiter`,
  `--max-list`, `--json`).
- `references/applications.md` - Excel, LibreOffice Calc and Google Sheets:
  what each converts, how to import without conversion, encodings,
  separators, and a Python writing recipe. Read it when writing export code
  or explaining to a user how to open a file safely.
