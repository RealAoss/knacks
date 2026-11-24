# English amounts in words

## Number words

- 21 to 99 that are not multiples of ten are hyphenated: twenty-one,
  ninety-nine. Nothing else is hyphenated: "one hundred", "two thousand".
- "hundred", "thousand", "million", "billion" stay singular after a number:
  three hundred, five million.
- Spelling that goes wrong: forty (not "fourty"), fourteen, nineteen,
  ninety, eighth, twelfth.
- Groups run from largest to smallest with no connecting word between
  them: one million two hundred thousand three hundred.
- "billion" is 1,000,000,000 in current usage. Older British usage differs;
  in a contract, give the figure alongside.

## "and"

| Style | 105 | 1,234 | 1,005 |
|---|---|---|---|
| British | one hundred and five | one thousand two hundred and thirty-four | one thousand and five |
| American | one hundred five | one thousand two hundred thirty-four | one thousand five |

Both are correct. In the British style "and" comes before the tens-and-units
part of each group, and before a final part below one hundred. It never
comes directly before "thousand" or "million".

On cheques and in formal amounts many writers keep "and" for one place
only, the join between the whole amount and the minor units, so that it
cannot be mistaken for anything else: "One thousand two hundred thirty-four
and 56/100 dollars". Choose a style per document and keep to it.

## Currency units

- Singular for exactly one: one dollar, one cent, one pound, one penny.
  Plural otherwise, including zero: zero dollars.
- Irregular or unchanged plurals: penny/pence, yen/yen, fils/fils,
  baisa/baisa, agora/agorot, euro/euros (EU legal texts use "euro" and
  "cent" unchanged in the plural).
- When a name is shared between countries, say which: "Kuwaiti dinars",
  "US dollars", "Egyptian pounds".
- Name the minor unit rather than using "point": "ten dollars and fifty
  cents", not "ten point five dollars".

## Minor units

Three accepted ways; use the one the document type expects.

1. Named: "... dollars and fifty-six cents".
2. Fraction (cheques, mainly American): "... and 56/100 dollars". The
   denominator matches the currency: 100 for two decimals, 1000 for three.
3. Zero minor units: either omit them ("One hundred dollars only"), write
   them out ("and zero cents"), or use "and 00/100". Omitting is normal in
   contracts; cheques often show them so that nothing can be inserted.

For three-decimal currencies the minor amount is in thousandths:
12.500 KWD is "twelve dinars and five hundred fils".

## "only" and other safeguards

- "only" after the amount closes it, so that words cannot be added:
  "Five thousand dirhams only".
- Some documents also open with the currency name: "US Dollars Five
  Thousand Only".
- On a cheque, start at the left edge of the line and draw a line through
  any unused space.
- Capitalisation is a matter of style: sentence case, title case and all
  capitals are all in use. Follow the template.

## Contracts

The usual form is words followed by the figure in brackets, or the
reverse: "five thousand US dollars (USD 5,000.00)". Many legal systems give
priority to the words when words and figures conflict; that is a reason to
check them, not something to rely on. When the rule matters, the governing
law decides.

## Negative amounts and zero

Amounts in words are rarely negative. For a credit, state it as a positive
amount with its direction ("a credit of two hundred dollars"). Zero is
"zero dollars" or "nil"; "no dollars" is informal.

## Worked examples

| Figure | Words |
|---|---|
| 21.00 USD | Twenty-one dollars only |
| 100.01 USD | One hundred dollars and one cent |
| 1,234.56 USD | One thousand two hundred thirty-four dollars and fifty-six cents |
| 1,234.56 USD (cheque) | One thousand two hundred thirty-four and 56/100 dollars |
| 1,005.00 GBP | One thousand and five pounds only |
| 0.75 EUR | Seventy-five cents |
| 2,000,000.00 AED | Two million dirhams only |
| 1,250.500 KWD | One thousand two hundred and fifty dinars and five hundred fils |
| 7.005 OMR | Seven rials and five baisa |
| 15,000 JPY | Fifteen thousand yen |

## What check_amount.py accepts

Cardinal numbers up to the trillions; "and" in the positions described
above; "a hundred", "a thousand"; "twelve hundred" style up to ninety-nine
hundred when it stands alone; one major and one minor amount; the fraction
form; "point" followed by single digits; a leading "minus" or "negative";
the fillers "only", "exactly" and "just". It rejects digits inside the
words, more than two amounts, a minor amount that should have been carried
(150 cents), and misspelled number words. It does not know lakh and crore,
ordinals, or "half" and "quarter".

An amount written with the minor unit alone ("Seventy-five cents" for 0.75)
is understood only with `--currency`, which tells the script that "cents"
is a minor unit. Without it the script reads 75 and reports a disagreement.
