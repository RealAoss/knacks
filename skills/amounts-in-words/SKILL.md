---
name: amounts-in-words
description: Writing numbers and money amounts in words for invoices, cheques, receipts and contracts in English and Arabic, with a script that verifies an English amount against its figure. Covers English hyphenation and the use of "and", Arabic number grammar (gender polarity for three to ten, the dual, the form of the counted noun, hundreds and thousands), currency subunits with two or three decimals such as fils and baisa, rounding, and the closing "only" convention. Use whenever an amount has to be spelled out or checked, for example "write 1,250.500 KWD in words", "amount in words" on an invoice or cheque, tafqit, the sum in letters in a contract, or when reviewing a document where the figures and the words might disagree.
---

# Amounts in words

An amount in words exists so that a figure cannot be misread or altered,
and on cheques and in contracts the words commonly prevail when the two
disagree. So the words must be exactly right: the same value as the figure,
in the right currency units, in grammar that a native reader accepts.

## Procedure

1. **Fix the figure first.** Know the currency and how many decimals its
   minor unit has (2 for most, 3 for dinars and the Omani rial, 0 for yen).
   Round to that many decimals using the document's rounding rule before
   writing any words. Never spell out an unrounded figure, and never round
   in the words only. See `references/currencies.md`.

2. **Split into major and minor units as integers.** 1,250.500 KWD is
   1,250 dinars and 500 fils, not 50 fils and not "point five". This is the
   most common error with three-decimal currencies.

3. **Write the words** following the rules for the language:
   `references/english.md` or `references/arabic.md`. Read the Arabic
   reference every time; its rules are not ones to reconstruct from memory.

4. **Apply the document's conventions**: capitalisation, the closing
   "only" (English) or the opening and closing words used in Arabic
   documents, whether zero minor units are written, cheque fraction style.
   Follow an existing house style when the user has one.

5. **Verify.** For English, run the script. For Arabic, re-derive each part
   against the reference and say plainly that it was not machine-checked.

6. **Show figure and words together** so the reader can compare them.

## English in brief

- Hyphenate twenty-one to ninety-nine.
- "and": British usage puts it after "hundred" (one hundred and five);
  American usage omits it. On cheques it is commonly kept for the join
  between major and minor units only. Pick one style and keep it.
- No plural on hundred, thousand, million after a number (two thousand).
- Singular unit for exactly one (one dollar, one cent).
- Minor units: "and fifty-six cents", or cheque style "and 56/100".
- Close with "only" where the convention applies, so nothing can be added.

Example: 1,234.56 USD is "One thousand two hundred thirty-four dollars and
fifty-six cents only".

## Arabic in brief

The traps, each explained with examples in `references/arabic.md`:

- 1 and 2 agree in gender with the counted noun; for 2 the noun itself
  takes the dual and the number word is usually dropped.
- 3 to 10 take the opposite gender to the noun, and the noun is plural.
- 11 to 99 take a singular noun in the accusative; the units part of
  13 to 19 still reverses gender while the "ten" part agrees.
- Units come before tens, joined by the conjunction.
- After hundreds and thousands the noun is singular; the form of the noun
  follows the last number word spoken.
- 100, 200, 1,000 and 2,000 have their own forms, and the dual loses its
  final letter before the noun.
- Major and minor units each follow these rules separately, and their
  genders may differ.

Example: 1,250.500 KWD is
"ألف ومئتان وخمسون ديناراً وخمسمئة فلس".

## Verifying English with the script

```
python scripts/check_amount.py 1234.56 "One thousand two hundred thirty-four dollars and fifty-six cents only"
python scripts/check_amount.py 1250.500 "One thousand two hundred and fifty dinars and five hundred fils" --currency KWD
python scripts/check_amount.py 980.00 "Nine hundred eighty and 00/100 dollars"
```

It parses the English words back into a number and compares it with the
figure. Exit code 0 means they agree, 1 means they disagree, 2 means it
could not parse the input. `--currency CODE` sets the decimals and checks
the unit words for a small built-in list of currencies (`--help` shows it);
`--decimals N` sets the decimals alone. Style problems, such as a missing
hyphen or a plural after "one", are printed as warnings and do not change
the verdict.

What the script does not do:

- **It does not verify Arabic.** Given Arabic words it stops with exit
  code 2 and the message NOT VERIFIED. Do not describe an Arabic amount as
  checked on the strength of this script.
- It does not generate words, round figures, or handle lakh and crore,
  ordinals or fractions other than the cheque form.
- Agreement means the value matches. It does not mean the wording meets a
  particular bank's or jurisdiction's requirements.

## Optional generator

A separate library can produce the words:

```
pip install git+https://github.com/RealAoss/spelledout
```

It provides `words(n, lang=...)` and `money(amount, currency, lang=...)`.
See its README for supported languages, currencies and options. It is not
required by this skill. If you use it for English, still run
`check_amount.py` on the result as an independent check; for Arabic, review
the output against `references/arabic.md`.

## Files

- `scripts/check_amount.py` - figure versus English words.
- `references/english.md` - English rules, styles and worked examples.
- `references/arabic.md` - Arabic number grammar with tables and worked
  examples.
- `references/currencies.md` - decimals and unit names for common
  currencies, rounding, and zero or missing minor units.
