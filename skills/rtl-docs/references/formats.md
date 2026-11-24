# Direction handling by format

Contents: HTML and CSS - Word (docx) - Markdown - Terminals and logs -
CSV and Excel - Source code, JSON and templates.

Details of specific applications change between versions. Where this file
says "check", open the result in the real target application before
relying on it.

## HTML and CSS

Declare direction and language on the root, and override on any element
whose content differs:

```html
<html lang="ar" dir="rtl">
...
<p>اسم الملف: <bdi>report-2026 (final).pdf</bdi></p>
<p>للتواصل: <span dir="ltr">+1 (555) 010-0199</span></p>
<blockquote lang="en" dir="ltr">An English quotation.</blockquote>
```

- `dir` on an element sets its base direction and isolates it from the
  surrounding text.
- `<bdi>` isolates its content and guesses the direction from the content.
  Put every inserted value of unknown direction in one: user names, titles,
  file names, search terms.
- `dir="auto"` guesses from the first strong character. Use it for user
  content (comments, form fields, chat messages): `<input dir="auto">`,
  `<textarea dir="auto">`. Do not use it for your own text, whose direction
  you know.
- `<bdo dir="...">` overrides the algorithm completely. It is almost never
  what you want.
- Do not set direction with CSS `direction` alone for content; the `dir`
  attribute carries meaning that survives without the stylesheet.

Layout: use logical properties and values so that one stylesheet serves
both directions.

| Instead of | Use |
|---|---|
| `margin-left`, `padding-right` | `margin-inline-start`, `padding-inline-end` |
| `left`, `right` (positioning) | `inset-inline-start`, `inset-inline-end` |
| `text-align: left` | `text-align: start` |
| `border-left` | `border-inline-start` |
| `float: left` | `float: inline-start` (check browser support) |

Flexbox and grid follow the direction automatically. Things that do not:
background positions, transforms, absolute coordinates, and icons that
imply direction (arrows, "back", progress). Mirror those deliberately;
leave icons with no direction (a clock, a camera, a logo) alone.

Numbers, code, e-mail addresses, URLs and phone numbers stay left-to-right
inside right-to-left pages: give them `dir="ltr"` on an inline element. For
alignment in tables, numbers usually still align to the end edge.

## Word (docx)

Word separates paragraph direction from run direction, and keeps a second
set of font properties for "complex script" text, which includes Arabic and
Hebrew.

Paragraph, in `w:pPr`:

```xml
<w:pPr>
  <w:bidi/>
</w:pPr>
```

Run, in `w:rPr`:

```xml
<w:rPr>
  <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Arial"/>
  <w:b/><w:bCs/>
  <w:sz w:val="24"/><w:szCs w:val="24"/>
  <w:rtl/>
  <w:lang w:bidi="ar-SA"/>
</w:rPr>
```

- `w:bidi` makes the paragraph right-to-left: base direction, alignment
  origin, indents, list numbering side.
- `w:rtl` marks a run as right-to-left text. Word then formats it with the
  complex-script properties.
- The complex-script properties are separate: font in `w:rFonts w:cs`,
  size in `w:szCs`, bold in `w:bCs`, italic in `w:iCs`. Setting only `w:b`
  and `w:sz` is the usual reason Arabic text comes out in the wrong font or
  size, or not bold.
- Put these in the style definitions (or document defaults) rather than on
  every run.
- Tables: `<w:bidiVisual/>` in `w:tblPr` lays the columns out
  right-to-left.
- Sections: `<w:bidi/>` in `w:sectPr` makes the section right-to-left,
  which affects column order and similar section-level layout.
- Alignment: in a right-to-left paragraph Word interprets `w:jc` values
  relative to the paragraph direction, so `left` and `right` may display
  the opposite of what the names suggest. Check in Word.
- Mixed runs: split a paragraph into runs by script, with `w:rtl` only on
  the right-to-left ones. A Latin phrase or a number inside an Arabic
  paragraph is a separate run without `w:rtl`.

Libraries that generate docx often expose only part of this. If a library
has no setter for the paragraph direction or the complex-script properties,
add the elements to the XML directly, then open the file in Word and check.

## Markdown

Markdown has no syntax for direction. What happens depends on the renderer.

- Where inline HTML is allowed, wrap right-to-left content:

  ```markdown
  <div dir="rtl" lang="ar">

  ## عنوان

  نص الفقرة مع كلمة English في الوسط.

  </div>
  ```

  The blank lines after the opening tag and before the closing tag matter
  in CommonMark-style renderers; without them the content is treated as raw
  HTML and its Markdown is not processed.
- Some renderers apply automatic direction to each block. That handles a
  paragraph that starts with a right-to-left letter and gets wrong any
  paragraph, heading or list item that starts with a Latin word or a
  number. Do not rely on it for mixed content.
- Some renderers strip `dir` attributes or HTML altogether. Check the
  actual target.
- Tables: column order follows the direction of the containing block, and
  pipes in the source may look out of order in an editor without changing
  the rendered result. Judge the rendered output.
- Code spans and code blocks should stay left-to-right. Inside a
  right-to-left block, check that the renderer does so.
- For inline fragments use `<bdi>` or `<span dir="ltr">` where HTML is
  allowed; otherwise fall back to isolate characters and say so in a
  comment, since the next editor will not see them.

## Terminals and logs

Terminal support ranges from full bidi reordering with Arabic shaping,
through reordering without shaping, to none. The same output can be correct
in one terminal and unreadable in the next, and the program producing the
output usually cannot tell which it is running in.

- Never pre-reverse text to suit a terminal without bidi support. It will
  be wrong in every terminal that does support it, and in every file the
  output is redirected to.
- Keep the structure of each line left-to-right and ASCII: timestamp,
  level, key names. Put a right-to-left value last on the line, or on a
  line of its own, so that reordering cannot move the structural parts.
- For tabular output, alignment by counting characters fails with
  combining marks and with terminals that reorder. Prefer one field per
  line, or a machine-readable format, for right-to-left data.
- Where it matters, offer a plain fallback (an escaped or transliterated
  form) and state that display quality depends on the terminal.
- Logs are data. Do not insert bidi controls into log lines; they make
  searching and parsing unreliable.

## CSV and Excel

CSV has no way to say anything about direction, fonts or cell types.

- Encoding: UTF-8. Excel on Windows may read a CSV without a byte order
  mark in a legacy encoding and show Arabic as garbage; writing a BOM
  (Python's `utf-8-sig`) avoids that. Other consumers may not expect the
  BOM, so choose per consumer.
- Column order is logical. In a sheet set to right-to-left, the first
  column appears on the right. Do not reverse the column order in the file
  to imitate that.
- Phone numbers, identifiers and postal codes: a spreadsheet opening a CSV
  will turn them into numbers, dropping a leading plus sign or zeros. That
  is a typing problem, not a direction problem; produce a real workbook
  with those cells typed as text when it matters.
- Keep bidi controls out of cells. They survive into lookups and
  comparisons and make equal-looking values unequal.

In a real workbook (xlsx) direction is a property of the sheet and of the
cell:

- sheet: the sheet view's right-to-left flag (`rightToLeft` in the file
  format) puts column A on the right;
- cell: the alignment's reading order (`readingOrder`: 0 from context,
  1 left-to-right, 2 right-to-left) sets the base direction of the cell's
  text. Mixed-content cells that must not flip, such as codes and phone
  numbers, should be left-to-right.

Spreadsheet libraries generally expose both; look for those two names in
the library's documentation.

## Source code, JSON and templates

- Put no literal bidi controls in source code. Use escapes inside strings.
  A literal override or isolate in code can make the displayed order of
  tokens differ from the real one; reviewers and linters rightly reject
  them.
- JSON and other data formats: values hold clean logical-order text.
  Direction is applied by whatever displays the value.
- Message templates: isolate each placeholder, not the whole message.
  In HTML templates wrap the placeholder in `<bdi>`; in plain-text
  templates put FSI before and PDI after it. Do this in the template or the
  formatting function so that every call site gets it.
- Translated strings may reorder placeholders. Use named placeholders so
  that translators can move them.
- Concatenating fragments ("label" + value + unit) is where most breakage
  starts. Format whole messages from one template per language.
