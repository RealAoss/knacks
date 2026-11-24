# CSV in Excel, LibreOffice Calc and Google Sheets

Behaviour differs between versions, platforms and regional settings, and
vendors change it. What follows is the commonly documented and reported
behaviour; it was not re-tested for this pack against each program. When a
detail matters, open a small test file in the recipient's actual program.

## What gets converted on a default open

| Cell text | Typical result |
|---|---|
| `00123` | number 123 |
| `123456789012` (12 to 15 digits) | number, shown as 1.23457E+11 until the column is widened or formatted |
| more than 15 digits | number with every digit after the 15th set to zero |
| `+15550100` | number without the plus sign |
| `1E5`, `12e3` | numbers 100000 and 12000 |
| `1-2`, `3/4`, `MAR1`, `SEPT2`, `Oct-4` | dates |
| `10-12-2020` | a date; 10 December or 12 October depending on the region |
| `2026-11-24` | a date, shown in the regional format |
| `1,5` | 1.5, or text, or 15, depending on separators |
| `TRUE`, `false` | a boolean |
| `=1+1`, `+1+1`, `-1+1`, `@SUM(A1:A2)` | a formula |

Saving the file from the spreadsheet writes the converted values, not the
original text.

## Excel

- **Opening by double-click** uses the regional list separator and decimal
  separator of the machine, and converts cells as in the table.
- **Encoding.** A UTF-8 byte order mark makes Excel read the file as UTF-8.
  Without it, Excel for Windows has traditionally used the legacy code
  page. Recent versions handle more cases, but the mark remains the
  dependable choice.
- **UTF-16.** Excel's own "Unicode Text" format is UTF-16 little-endian
  with a byte order mark and tab separators. A file in that form opens in
  columns with all scripts intact. UTF-16 with commas usually lands in one
  column.
- **Importing instead of opening.** Data > From Text/CSV (or the older text
  import wizard) lets the user choose the encoding, the separator, and the
  type of each column. Setting a column to Text keeps leading zeros and
  long digit strings. This is the instruction to give a recipient when the
  file has to stay CSV.
- **Automatic conversion settings.** Recent Microsoft 365 versions have
  options under File > Options > Data to turn off some automatic
  conversions (leading zeros, long numbers, "E" notation, letter-and-number
  dates). They are per installation; do not assume the recipient changed
  them.
- **The `sep=` line.** A first line `sep=;` tells Excel the separator. It
  is not part of CSV, other programs read it as a data row, and it has been
  reported to interfere with byte order mark detection in some Excel
  versions. Avoid it unless the file is only ever opened in Excel.
- **The `="00123"` form.** Writing a cell as a formula that returns text
  keeps the digits in Excel, but it is a formula: other programs show it
  literally, and it defeats formula neutralising. Not recommended.
- **Limits.** 1,048,576 rows and 16,384 columns per sheet; rows beyond
  that are not loaded. A cell holds at most 32,767 characters.

## LibreOffice Calc

- Opening a CSV shows the Text Import dialog: character set, separators,
  and a preview in which each column can be given a type. Choosing Text for
  a column prevents conversion.
- The dialog has an option to detect special numbers (dates and scientific
  notation); with it off, fewer cells are converted. Recent versions also
  have an option controlling whether cells starting with `=` are evaluated
  as formulas.
- It reads UTF-8 with or without a byte order mark when UTF-8 is chosen in
  the dialog, and remembers the last settings used.

## Google Sheets

- File > Import shows a separator choice and a checkbox to convert text to
  numbers, dates and formulas. Unticking it keeps cells as text.
- Uploading a CSV to Drive and opening it converts with the defaults.
- It reads UTF-8 with or without a byte order mark. The spreadsheet's
  locale decides date order and decimal separator.
- A sheet has a total cell limit; very large exports do not load.

## Choosing an encoding

| Encoding | Use when |
|---|---|
| UTF-8, no byte order mark | a program reads the file |
| UTF-8 with byte order mark | people open it in a spreadsheet; the general choice for non-Latin text |
| UTF-16 little-endian with byte order mark, tab-separated | a specific Excel setup fails with UTF-8, or the file is exchanged as Excel "Unicode Text" |
| a legacy code page | only when the receiving system demands it, and then say which one |

## Choosing a separator

Comma is the default in the standard. For recipients whose region uses a
decimal comma, either send semicolon-separated values, or tell them to
import with the separator chosen explicitly. Tab-separated files avoid the
question in most programs, at the price of a less familiar extension.
Never choose a separator that occurs unquoted in the data.

## A Python recipe

For a file people will open, with text columns neutralised:

```
import csv

RISKY = ("=", "+", "-", "@", "\t", "\r")

def neutralise(value):
    if isinstance(value, str) and value.startswith(RISKY):
        return "'" + value
    return value

def write_for_people(path, header, rows, text_columns):
    # "x" refuses to replace an existing file.
    with open(path, "x", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow([neutralise(v) if i in text_columns else v
                             for i, v in enumerate(row)])
```

`text_columns` holds the indexes of columns containing text; numeric
columns are left alone so that `-5` stays a number. The quote that
`neutralise` adds is data: document it, and strip it on the way back in.

This recipe does nothing for leading zeros, long digit strings or
date-like text. Those cannot be protected inside a CSV in a way every
program respects. For such columns write an `.xlsx` with the cells stored
as text, or instruct the recipient to import with the column type set to
Text.

## Checking before sending

1. Run `scripts/csv_audit.py` on the file and read the findings by column.
2. Open the file in the program the recipient uses, if available, and
   compare a few awkward rows with the source.
3. Tell the recipient how the file is encoded and separated, and how to
   import it if any column needs to stay text.
