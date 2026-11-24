---
name: rtl-docs
description: Getting documents and user interfaces right when Arabic, Hebrew, Persian or Urdu is mixed with Latin text and numbers. Covers how the Unicode bidirectional algorithm orders text, the marks and isolates (LRM, RLM, FSI, PDI), the usual breakages (punctuation jumping sides, numbers and phone numbers reversing, parentheses flipping, a line starting with an English word), and the right mechanism in HTML and CSS, Word docx, Markdown, terminals and CSV or Excel, with a checker script for text files. Use whenever output will contain right-to-left text, including bilingual documents, Arabic or Hebrew UI strings, invoices, templates with inserted names or numbers, and any report that text looks reversed, jumbled, mirrored or in the wrong order.
---

# Right-to-left and mixed-direction text

Arabic and Hebrew text is stored in the order it is read and typed (logical
order). The renderer decides where each character is drawn, using the
Unicode Bidirectional Algorithm. Almost every "the text is scrambled" bug is
one of two things: the renderer was not told the base direction of the
paragraph, or two fragments of different direction were placed next to each
other with nothing to keep them apart.

## The model in five sentences

1. Letters are strong: Latin letters are left-to-right, Arabic and Hebrew
   letters are right-to-left.
2. Digits are weak: they are always drawn left-to-right inside the number,
   but where the number sits depends on the letters around it.
3. Spaces, punctuation and brackets are neutral: they take the direction of
   the text on both sides when those agree, and the base direction of the
   paragraph when they do not.
4. Each paragraph has a base direction. It is either declared, or guessed
   from the first strong character.
5. An isolate is a stretch of text that is ordered on its own and treated by
   the surrounding text as one neutral object.

Rule 3 is where punctuation "jumps", rule 2 where numbers "move", rule 4
where a whole line flips because it happens to start with a brand name.

## Working rules

- **Keep logical order.** Never reverse a string or reorder words to make
  it look right in one viewer. It will be wrong everywhere else, and
  search, sorting and copy-paste break.
- **Declare the base direction at the highest level the format offers**
  (`dir` on the element, the paragraph property in Word, the sheet setting
  in Excel). Use guessing (`dir="auto"`) only for content whose language
  you do not know, such as user input.
- **Isolate every inserted fragment**: names, numbers with units, phone
  numbers, dates, codes, file paths, URLs, anything from a variable. Prefer
  markup (`<bdi>`, `dir` on a `span`). In plain text use the isolate
  characters FSI...PDI, or LRI...PDI for things that are always
  left-to-right such as phone numbers and paths. Use the single marks LRM
  and RLM only when isolates are not supported.
- **Keep invisible characters out of stored data.** A name saved with a
  mark in it no longer equals the same name without one, so lookups, joins
  and duplicate detection fail. Add isolation where text is displayed.
- **Test with hostile strings**, not just a clean sentence: see the list at
  the end.

Code points and details of each control character are in
`references/bidi-controls.md`.

## Symptom, cause, fix

| What you see | Why | Fix |
|---|---|---|
| A full stop or "!" ending an English phrase shows on its left, inside an Arabic paragraph | The mark sits between the phrase and the paragraph edge, so it takes the paragraph's direction | If it belongs to the phrase, isolate phrase and mark together. If it ends the Arabic sentence, it is already correct |
| An Arabic sentence that starts with a Latin word is laid out left-to-right | Base direction was guessed from the first strong character | Declare the direction, or isolate the leading word |
| In an English line, the number after an Arabic word is drawn to the left of that word | The number joins the right-to-left run before it | Isolate the Arabic run, or put LRM between it and the number |
| Phone number groups come out reversed in Arabic text | The groups are separate numbers and are ordered right-to-left; after Arabic letters a hyphen no longer holds them together | Wrap the whole number in a left-to-right isolate or `<span dir="ltr">` |
| A minus or plus sign moves to the other side of the number | A sign next to only one number is treated as neutral | Same: left-to-right isolate around sign and number |
| Brackets look unmatched or point the wrong way | Brackets are mirrored according to their resolved direction, and one of them fell into the neighbouring run | Isolate the bracketed text including both brackets |
| "Label: value" lists show fields in a different order per row | Each row's order depends on the directions of its values | Isolate each value; in HTML put each in its own element or `<bdi>` |
| Paths, URLs or code are shuffled around "/" and "." | Separators are neutral or weak | Left-to-right isolate, or a code element with `dir="ltr"` |
| Letters appear unjoined or in reverse order | The viewer does no bidi reordering or shaping at all (some terminals and PDF tools) | Nothing in the text can fix this; change the viewer or the font, or provide a fallback |

## By format

Read `references/formats.md` for the format you are producing. In short:

- **HTML and CSS**: `dir` and `lang` on the root, `<bdi>` around inserted
  values, `dir="auto"` on inputs and user content, CSS logical properties
  (`margin-inline-start`, `text-align: start`) instead of left and right.
- **Word (docx)**: `w:bidi` on the paragraph, `w:rtl` on right-to-left
  runs, a complex-script font in `w:rFonts w:cs` with `w:szCs` and `w:bCs`,
  `w:bidiVisual` on tables.
- **Markdown**: no direction syntax; wrap in HTML with `dir` where the
  renderer allows it and expect differences between renderers.
- **Terminals and logs**: support varies from full to none; keep structure
  left-to-right and put right-to-left values last on the line.
- **CSV and Excel**: CSV carries no direction; save as UTF-8, set the sheet
  to right-to-left in the workbook, store phone numbers as text, and keep
  marks out of cells.

## The checker

```
python scripts/bidi_check.py file.txt [more files]
python scripts/bidi_check.py file.txt --strict
python scripts/bidi_check.py file.txt --fix-out file.isolated.txt
```

It reports, per line and column: invisible characters (bidi controls,
zero-width characters) with their code points, isolates and embeddings that
are opened but not closed on the line or closed without being opened, and
mixed-direction text outside any isolate that matches a known hazard
(`first-strong-mismatch`, `number-after-rtl`, `number-reorder`). `--strict`
reports every mixed line. Exit code 1 means warnings.

It only reports unless `--fix-out FILE` is given. Then it writes a new file
with the risky runs wrapped in isolates and unclosed controls closed. It
refuses to write over an existing file and never changes the input.

Limits, to keep in mind and to tell the user:

- The checks are heuristics drawn from the bidirectional algorithm, not an
  implementation of it. No warning does not mean correct rendering, and a
  warning is a place to look, not a proven fault.
- It reads plain text. It does not understand HTML attributes, docx XML or
  Markdown structure, so it cannot know that a `dir` attribute already
  handles a line.
- `--fix-out` inserts invisible characters. That suits plain-text output
  (messages, text files, subtitles). For HTML, source code and data files,
  use the format's own mechanism and leave the text clean.
- Use it the other way round as well: run it on data files to find marks
  that should not be there.

## Test strings

Try these inside both a left-to-right and a right-to-left paragraph, with
your real font and viewer:

- a right-to-left sentence starting with a Latin brand name;
- a Latin phrase ending in "!" or "?" at the end of a right-to-left line;
- a phone number with a plus sign, brackets, spaces and hyphens;
- a negative number, a percentage, a date range, an amount with a currency
  code;
- a file path and a URL;
- brackets around text of the other direction;
- a list of "label: value" rows where some values are Latin and some not;
- a name in one script inserted into a sentence in the other, followed by
  a number.

## Files

- `scripts/bidi_check.py` - the checker described above.
- `references/bidi-controls.md` - the control characters, what each does,
  and when each is appropriate.
- `references/formats.md` - HTML and CSS, docx, Markdown, terminals, CSV
  and Excel, source code and JSON.
