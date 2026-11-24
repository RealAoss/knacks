# Bidi control characters

All of these are invisible and have no width. Write them in source code as
escapes (`\u2068`), never as literal characters, so that they can be seen
and reviewed.

## Isolates (preferred)

| Name | Code point | Effect |
|---|---|---|
| LRI, left-to-right isolate | U+2066 | start a stretch ordered left-to-right, isolated from its surroundings |
| RLI, right-to-left isolate | U+2067 | the same, right-to-left |
| FSI, first-strong isolate | U+2068 | isolated; direction taken from the first strong character inside |
| PDI, pop directional isolate | U+2069 | end the most recent isolate |

An isolate behaves towards the text around it like a single neutral
character. What is inside cannot pull a neighbouring number or punctuation
mark into its run, and what is outside cannot reorder the inside. This is
the same behaviour as HTML's `<bdi>` and `dir` attribute on an inline
element.

- Use **FSI ... PDI** around text of unknown direction: a user name, a
  title, a search term.
- Use **LRI ... PDI** around things that are always left-to-right: phone
  numbers, file paths, URLs, code, part numbers, signed numbers.
- Use **RLI ... PDI** around a known right-to-left fragment in
  left-to-right text.

Every opener needs its PDI in the same paragraph. An unclosed isolate ends
at the paragraph end, so the damage is limited, but it usually means text
was truncated or concatenated carelessly.

## Marks

| Name | Code point | Effect |
|---|---|---|
| LRM, left-to-right mark | U+200E | an invisible strong left-to-right character |
| RLM, right-to-left mark | U+200F | an invisible strong right-to-left character |
| ALM, Arabic letter mark | U+061C | an invisible strong Arabic letter; affects how following digits are treated |

A mark does not isolate anything. It adds one strong character at one
point, which changes how the neutrals and numbers next to it resolve.
Typical uses:

- LRM after a Latin phrase's closing punctuation at the end of a
  right-to-left line, so that the punctuation stays with the phrase;
- LRM between a right-to-left word and a following number in a
  left-to-right line;
- RLM after a right-to-left phrase's punctuation in a left-to-right line.

Marks are a patch for one boundary. When both sides of a fragment need
protecting, an isolate is simpler and safer. Marks remain useful where
isolates are not supported; isolates were added in Unicode 6.3, and very
old renderers ignore them.

## Embeddings and overrides (avoid)

| Name | Code point | Effect |
|---|---|---|
| LRE, RLE | U+202A, U+202B | start an embedded run of the given direction |
| LRO, RLO | U+202D, U+202E | force every following character to the given direction |
| PDF, pop directional formatting | U+202C | end the most recent embedding or override |

Embeddings set direction but do not isolate: the embedded run still
interacts with its neighbours, which is why isolates replaced them.
Overrides display characters in an order unrelated to their logical order.
They have legitimate uses, such as showing a part number exactly as
printed, but they are also the mechanism behind attacks that make source
code or file names display differently from what they contain. Treat an
override in code, configuration or a file name as suspicious until
explained.

## Zero-width characters that are not bidi controls

| Name | Code point | Note |
|---|---|---|
| ZWNJ, zero width non-joiner | U+200C | legitimate and common in Persian and some Arabic-script spelling; do not strip blindly |
| ZWJ, zero width joiner | U+200D | legitimate in some scripts and in emoji sequences |
| ZWSP, zero width space | U+200B | usually an accident of copy-paste from web pages |
| WJ, word joiner | U+2060 | rare; usually unintended |
| BOM, byte order mark | U+FEFF | expected only as the first character of a file; elsewhere it is debris from concatenating files |
| SHY, soft hyphen | U+00AD | a hyphenation hint; harmless in prose, a bug in identifiers |

`bidi_check.py` lists all of these with line and column so that each can be
judged.

## Where controls belong

| Place | Controls? |
|---|---|
| Text shown to a person in a plain-text medium (messages, notifications, text files, subtitles, terminal output on a bidi-capable terminal) | yes, isolates around inserted fragments |
| HTML | no; use `dir` and `<bdi>` |
| Word, Excel | no; use the format's direction properties |
| Database fields, keys, identifiers, file names | no; they change the value |
| Source code and configuration | only as escapes inside display strings |
| CSV and other exchange files | no |

## How digits behave

European digits (0-9) and Arabic-Indic digits are both drawn left-to-right
within a number. The differences are in how they attach to their
surroundings:

- After Arabic letters, European digits are treated like Arabic numbers.
  A hyphen or plus between two such numbers no longer joins them, so the
  groups of "123-4567" are ordered right-to-left. After Hebrew letters the
  digits keep their own class and the hyphen keeps the groups together.
- A slash, colon, comma or full stop between digits keeps the number in
  one piece in both cases, which is why dates like 2026/11/24 and times
  like 10:30 usually survive.
- Spaces never join numbers. Two numbers separated by a space in
  right-to-left context appear in right-to-left order.

The safe habit is not to rely on these details: isolate anything that is
more than a single plain number.
