# Currencies, decimals and rounding

## Decimals of the minor unit

The number of decimals is a property of the currency, not of the document.
The table lists common cases; for anything else, look up the currency's
entry in ISO 4217 rather than assuming two.

| Code | Major unit | Minor unit | Decimals | Arabic major / minor |
|---|---|---|---|---|
| USD | dollar | cent | 2 | دولار / سنت |
| EUR | euro | cent | 2 | يورو / سنت |
| GBP | pound | penny (pence) | 2 | جنيه / بنس |
| AED | dirham | fils | 2 | درهم / فلس |
| SAR | riyal | halala | 2 | ريال / هللة |
| QAR | riyal | dirham | 2 | ريال / درهم |
| EGP | pound | piastre | 2 | جنيه / قرش |
| ILS | shekel | agora (agorot) | 2 | شيكل / أغورة |
| KWD | dinar | fils | 3 | دينار / فلس |
| BHD | dinar | fils | 3 | دينار / فلس |
| JOD | dinar | fils | 3 | دينار / فلس |
| IQD | dinar | fils | 3 | دينار / فلس |
| LYD | dinar | dirham | 3 | دينار / درهم |
| TND | dinar | millime | 3 | دينار / مليم |
| OMR | rial | baisa | 3 | ريال / بيسة |
| JPY | yen | none | 0 | ين |
| KRW | won | none | 0 | وون |

Notes:

- English spellings of unit names vary (riyal and rial, baisa and baiza,
  halala and halalah). Use the spelling of the issuing country or of the
  document's template.
- Some currencies have a third, intermediate unit in everyday speech
  (Jordan's piastre or qirsh, one hundredth of a dinar). Formal amounts
  normally use the units in the table; follow local practice when the user
  states it.
- Having three decimals in the standard does not mean coins that small
  circulate. Invoices may still be issued to three decimals.

`check_amount.py --currency` knows a subset of these codes; `--help` lists
them. For any other currency pass `--decimals`.

## Splitting the figure

Convert to integer minor units before writing words.

| Figure | Decimals | Major | Minor |
|---|---|---|---|
| 1,234.56 | 2 | 1,234 | 56 |
| 1,234.5 | 2 | 1,234 | 50 |
| 1,234.05 | 2 | 1,234 | 5 |
| 12.500 | 3 | 12 | 500 |
| 12.050 | 3 | 12 | 50 |
| 12.5 | 3 | 12 | 500 |
| 1,500 | 0 | 1,500 | none |

A figure written with fewer decimals than the currency has (12.5 KWD) is
the commonest source of a wrong minor amount. Pad it mentally to the full
number of decimals first.

## Rounding

- Round the figure, then write the words from the rounded figure. The two
  must show the same amount.
- Round once, at the end. Rounding each line of an invoice and then the
  total can give a different result from rounding the total alone; follow
  the rule the invoice states, or the applicable tax rule.
- Which rule (half up, half to even, always down) is set by law, by
  contract or by the organisation. If the user has not said and the
  difference matters, ask. Do not choose silently.
- Use decimal arithmetic. Binary floating point misrounds values such as
  2.675. In Python, use the `decimal` module and construct values from
  strings.
- Cash rounding to the smallest coin in circulation is a separate step from
  rounding to the currency's decimals and applies only where the law or the
  parties say so.

`check_amount.py` refuses a figure with more decimals than the currency
allows rather than rounding it, so that a rounding decision is never made
by the tool.

## Zero and missing minor units

- Whole amounts: write the major unit only, and close with "only" (or the
  equivalent Arabic formula) where the document type expects it.
- Amounts below one major unit: write the minor unit alone ("seventy-five
  cents"), or "zero dollars and seventy-five cents" on forms that require
  both parts.
- Currencies with no minor unit: there is no second part. If the figure has
  decimals, something is wrong upstream.
