import json
import tempfile
import unittest
from pathlib import Path

from _util import ROOT, SKILLS, load, run_main, snapshot

fh = load("hidden-unicode-check", "find_hidden.py")

# Every special character is written as an escape so that this file stays
# reviewable. The hidden samples are inert.
RLO, PDF = "\u202e", "\u202c"
RLI, PDI, LRM = "\u2067", "\u2069", "\u200e"
ZWSP, ZWNJ, ZWJ, BOM = "\u200b", "\u200c", "\u200d", "\ufeff"
VS16 = "\ufe0f"
ESC = "\x1b"
AR = "\u0645\u0631\u062d\u0628\u0627"                    # an Arabic word
FA = "\u0645\u06cc" + ZWNJ + "\u062e\u0648\u0627\u0647\u0645"  # Persian, with its ZWNJ
HI = "\u0915\u094d" + ZWJ + "\u0937"                      # Devanagari, with ZWJ
MAN, WOMAN, FLAG = "\U0001F468", "\U0001F469", "\U0001F3F4"
HIDDEN = "sample hidden text"
TAGS = "".join(chr(0xE0000 + ord(c)) for c in HIDDEN)
CYR_A = "\u0430"
NEW_SKILLS = ("hidden-unicode-check", "redact-before-sharing", "spreadsheet-safe-csv",
              "honest-readme", "subagent-brief")


def found(text: str, strict: bool = False) -> list[tuple[str, str]]:
    return [(f.level, f.kind) for f in fh.check_text(text, "t", strict)]


class Characters(unittest.TestCase):
    def test_plain_text_is_clean(self):
        self.assertEqual(found("Plain ASCII with\ttabs, 123 and (brackets).\r\nTwo.\n"), [])
        self.assertEqual(found(f"{AR} {AR}\n"), [])

    def test_bidi_override_is_always_a_warning(self):
        self.assertEqual(found(f"access = {RLO}user{PDF}"),
                         [("warning", "bidi-override"), ("warning", "bidi-control")])
        self.assertEqual(found(f"{AR} {RLO}abc")[0], ("warning", "bidi-override"))

    def test_bidi_controls_depend_on_right_to_left_text(self):
        self.assertEqual(found(f"if x: {RLI}# note{PDI}"),
                         [("warning", "bidi-control"), ("warning", "bidi-control")])
        self.assertEqual(found(f"word{LRM} 5"), [("warning", "bidi-mark")])
        self.assertEqual(found(f"Total {RLI}{AR}{PDI}{LRM} 5"),
                         [("note", "bidi-control"), ("note", "bidi-control"),
                          ("note", "bidi-mark")])

    def test_tag_run_is_one_warning_and_is_not_decoded(self):
        findings = fh.check_text("visible" + TAGS + " more\n", "t")
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual((f.level, f.kind, f.line, f.col, f.count),
                         ("warning", "tag-character", 1, 8, len(HIDDEN)))
        self.assertEqual(f.codepoint, "U+E0073")
        self.assertEqual(f.name, "TAG LATIN SMALL LETTER S")
        self.assertNotIn(HIDDEN, fh.format_finding(f))

    def test_emoji_flag_tag_sequence_is_a_note(self):
        flag = FLAG + "".join(chr(0xE0000 + ord(c)) for c in "gbsct") + "\U000E007F"
        self.assertEqual(found(f"flag {flag} here"), [("note", "tag-character")])

    def test_hidden_text_after_a_black_flag_is_a_warning(self):
        cancel = "\U000E007F"

        def tags(s):
            return "".join(chr(0xE0000 + ord(c)) for c in s)

        for name in ("gbeng", "gbwls", "usca06"):
            self.assertEqual(found(FLAG + tags(name) + cancel),
                             [("note", "tag-character")], name)
        for body in (HIDDEN, "GBENG", "gb", "gbengland", "gb-sc", "gb eng"):
            self.assertEqual(found(FLAG + tags(body) + cancel),
                             [("warning", "tag-character")], body)
        self.assertEqual(found(FLAG + tags("gbsct")), [("warning", "tag-character")])
        self.assertEqual(found("x" + tags("gbsct") + cancel),
                         [("warning", "tag-character")])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name)
        (path / "flag.md").write_text(FLAG + tags(HIDDEN) + cancel + "\n", encoding="utf-8")
        code, out, _ = run_main(fh, [path / "flag.md"])
        self.assertEqual(code, 1, out)

    def test_zero_width_and_bom(self):
        self.assertEqual(found(f"pass{ZWSP}word"), [("warning", "zero-width")])
        self.assertEqual(found("a\u2060b"), [("warning", "zero-width")])
        self.assertEqual(found(BOM + "abc\n"), [])
        self.assertEqual(found("abc" + BOM + "def\n"), [("warning", "zero-width")])

    def test_joiners_are_notes_where_they_belong(self):
        self.assertEqual(found(FA), [("note", "joiner")])
        self.assertEqual(found(HI), [("note", "joiner")])
        self.assertEqual(found(MAN + ZWJ + WOMAN), [("note", "joiner")])
        self.assertEqual(found(f"ab{ZWNJ}cd"), [("warning", "joiner")])
        self.assertEqual(found(f"ab{ZWJ}cd"), [("warning", "joiner")])
        self.assertEqual(found(f"{AR}{ZWNJ}{ZWNJ}{AR}"), [("warning", "joiner")])

    def test_variation_selectors(self):
        self.assertEqual(found("\u2764" + VS16), [])          # heart, emoji style
        self.assertEqual(found("#" + VS16 + "\u20e3"), [])    # keycap
        self.assertEqual(found("a" + VS16), [("warning", "variation-selector")])
        self.assertEqual(found(VS16 + "abc"), [("warning", "variation-selector")])
        run = fh.check_text("\u2764" + VS16 + "\ufe01\ufe02", "t")
        self.assertEqual([(f.kind, f.count) for f in run], [("variation-selector", 3)])

    def test_single_selector_after_a_non_ascii_letter_is_a_warning(self):
        for base in ("\u05d0", "\u00e9", "\u0416", AR[0], " ", ".", "\u00e9\u0301"):
            self.assertEqual(found(base + VS16), [("warning", "variation-selector")],
                             ascii(base))
        self.assertEqual(found("\u05d0\ufe0e"), [("warning", "variation-selector")])
        # legitimate bases stay silent
        for seq in ("\u2764" + VS16, "\u263a\ufe0e", "\u00a9" + VS16, "\u2122" + VS16,
                    "\U0001F600" + VS16, "1" + VS16 + "\u20e3", "*" + VS16 + "\u20e3",
                    "\u2229\ufe00", "\u8fbb\U000E0100", "\U00020000\U000E0101",
                    "\u25b6" + VS16, "\U0001F3F3" + VS16):
            self.assertEqual(found(seq), [], ascii(seq))

    def test_controls_and_fillers(self):
        self.assertEqual(found(f"ok{ESC}[2K"), [("warning", "control")])
        self.assertEqual(found("a\u2028b"), [("warning", "control")])
        self.assertEqual(found("x\u3164y"), [("warning", "invisible-filler")])
        self.assertEqual(found("soft\u00adhyphen"), [("note", "soft-hyphen")])

    def test_look_alike_letters(self):
        f = fh.check_text(f"import p{CYR_A}ypal", "t")[0]
        self.assertEqual((f.level, f.kind, f.col, f.codepoint),
                         ("warning", "look-alike", 9, "U+0430"))
        self.assertIn("CYRILLIC SMALL LETTER A", f.name)
        self.assertTrue(f.message.isascii())
        # a whole label of look-alikes in a domain-like name
        spoof = "\u0430\u0440\u0440\u04cf\u0435" + ".example"
        self.assertEqual(found(f"see {spoof} now"), [("warning", "look-alike")])
        # ordinary text in another script is left alone
        self.assertEqual(found("\u041f\u0440\u0438\u0432\u0435\u0442, \u043c\u0438\u0440"), [])
        self.assertEqual(found("\u0444\u0430\u0439\u043b.txt"), [])
        self.assertEqual(found("\u0394x = 2\u03c0r"), [])

    def test_strict_turns_notes_into_warnings(self):
        self.assertEqual(found(FA, strict=True), [("warning", "joiner")])

    def test_positions_across_line_endings(self):
        findings = fh.check_text(f"one\r\ntwo\nab{ZWSP}c\n", "t")
        self.assertEqual([(f.line, f.col) for f in findings], [(3, 3)])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        return path

    def test_reports_code_points_and_never_the_character(self):
        path = self.write("code.py", f"x = 1\nok = {RLO}True{PDF}\nname{TAGS}\n")
        before = snapshot(self.dir)
        code, out, _ = run_main(fh, [path])
        self.assertEqual(code, 1)
        self.assertIn(f"{path}:2:6: warning: bidi-override: "
                      "U+202E RIGHT-TO-LEFT OVERRIDE", out)
        self.assertIn(f"(run of {len(HIDDEN)})", out)
        self.assertTrue(out.isascii(), "raw characters were printed")
        self.assertNotIn(HIDDEN, out)
        self.assertIn("3 warning(s), 0 note(s) in 1 file(s)", out)
        self.assertEqual(before, snapshot(self.dir), "find_hidden.py must not write")

    def test_notes_do_not_fail_and_are_listed_only_with_all(self):
        path = self.write("fa.txt", FA + "\n")
        code, out, _ = run_main(fh, [path])
        self.assertEqual(code, 0)
        self.assertNotIn("joiner", out)
        self.assertIn("0 warning(s), 1 note(s)", out)
        self.assertIn("use --all", out)
        code, out, _ = run_main(fh, [path, "--all"])
        self.assertEqual(code, 0)
        self.assertIn("note: joiner: U+200C ZERO WIDTH NON-JOINER", out)
        self.assertEqual(run_main(fh, [path, "--strict"])[0], 1)

    def test_folders_binaries_and_skipped_directories(self):
        self.write("a/clean.txt", "nothing here\n")
        self.write("a/b/bad.md", f"zero{ZWSP}width\n")
        self.write(".git/config", f"zero{ZWSP}width\n")
        (self.dir / "blob.bin").write_bytes(b"\x00\x01" + ZWSP.encode() + b"\x00")
        code, out, _ = run_main(fh, [self.dir])
        self.assertEqual(code, 1)
        self.assertIn("bad.md:1:5: warning: zero-width: U+200B ZERO WIDTH SPACE", out)
        self.assertNotIn(".git", out)
        self.assertIn("1 warning(s), 0 note(s) in 2 file(s)", out)
        self.assertIn("1 binary file(s) skipped", out)

    def test_json_and_max_per_file(self):
        path = self.write("many.txt", "".join(f"a{ZWSP}b\n" for _ in range(5)))
        code, out, _ = run_main(fh, [path, "--json", "--max-per-file", "2"])
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual((data["warnings"], data["findings_not_listed"]), (5, 3))
        self.assertEqual(len(data["findings"]), 2)
        self.assertEqual(data["findings"][0]["codepoint"], "U+200B")
        self.assertEqual(data["findings"][1]["line"], 2)

    def test_utf16_and_invalid_utf8(self):
        (self.dir / "u16.txt").write_text(f"a{ZWSP}b\n", encoding="utf-16")
        code, out, _ = run_main(fh, [self.dir / "u16.txt"])
        self.assertEqual(code, 1)
        self.assertIn("u16.txt:1:2:", out)
        (self.dir / "latin.txt").write_bytes(b"caf\xe9\n")
        code, out, _ = run_main(fh, [self.dir / "latin.txt"])
        self.assertEqual(code, 0)
        self.assertIn("not valid UTF-8", out)

    def test_clean_file_and_missing_path(self):
        path = self.write("clean.txt", "nothing to see\n")
        code, out, _ = run_main(fh, [path])
        self.assertEqual(code, 0)
        self.assertIn("0 warning(s), 0 note(s) in 1 file(s)", out)
        self.assertEqual(run_main(fh, [self.dir / "missing.txt"])[0], 2)

    def test_the_new_skills_and_tests_use_escapes_only(self):
        paths = [SKILLS / name for name in NEW_SKILLS]
        paths += sorted((ROOT / "tests").glob("test_*.py"))
        paths += [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "CONTRIBUTING.md"]
        code, out, _ = run_main(fh, [*paths, "--strict"])
        self.assertEqual(code, 0, out)
        for name in NEW_SKILLS:
            for path in sorted((SKILLS / name).rglob("*")):
                if path.is_file() and path.suffix in (".md", ".py"):
                    self.assertTrue(path.read_bytes().isascii(), f"{path} is not ASCII")


if __name__ == "__main__":
    unittest.main()
