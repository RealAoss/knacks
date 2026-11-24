import tempfile
import unittest
from pathlib import Path

from _util import load, run_main

bidi = load("rtl-docs", "bidi_check.py")

# Written with escapes so the invisible characters are visible in this source.
AR1 = "\u0645\u0631\u062d\u0628\u0627"          # Arabic word
AR2 = "\u0628\u0627\u0644\u0639\u0627\u0644\u0645"  # Arabic word
AR3 = "\u0647\u0627\u062a\u0641"                # Arabic word
HE = "\u05e9\u05dc\u05d5\u05dd"                 # Hebrew word
LRM, RLM = "\u200e", "\u200f"
RLO, PDF = "\u202e", "\u202c"
LRI, RLI, FSI, PDI = "\u2066", "\u2067", "\u2068", "\u2069"
ZWSP, ZWNJ, BOM = "\u200b", "\u200c", "\ufeff"
CONTROLS = (LRM, RLM, RLO, PDF, LRI, RLI, FSI, PDI)


def kinds(text: str, strict: bool = False, level: str = "warning") -> list[str]:
    findings, _ = bidi.check_text(text, strict)
    return [f.kind for f in findings if f.level == level]


class LineChecks(unittest.TestCase):
    def test_single_direction_lines_are_clean(self):
        self.assertEqual(kinds("Plain ASCII, with 123 and (brackets)."), [])
        self.assertEqual(kinds(f"{AR1} {AR2}."), [])
        self.assertEqual(kinds(f"{AR1} 2026/11/24 {AR2} 15"), [])

    def test_safe_mixed_line_only_flagged_in_strict_mode(self):
        line = f"The word {AR1} is a greeting."
        self.assertEqual(kinds(line), [])
        self.assertEqual(kinds(line, strict=True), ["mixed-direction"])

    def test_number_after_rtl_run_in_ltr_line(self):
        self.assertEqual(kinds(f"Total for {AR1} 5 items in the list"),
                         ["number-after-rtl"])
        # A number between two right-to-left words stays inside that phrase.
        self.assertEqual(kinds(f"The long English phrase {AR1} 5 {AR2} goes on here"), [])

    def test_first_strong_mismatch(self):
        self.assertEqual(kinds(f"iPhone {AR1} {AR2} {AR3}"), ["first-strong-mismatch"])
        self.assertEqual(kinds(f"{AR1} is a common greeting in the language"),
                         ["first-strong-mismatch"])

    def test_phone_number_in_arabic(self):
        self.assertEqual(kinds(f"{AR3} +1 (555) 123-4567"), ["number-reorder"])
        self.assertEqual(kinds(f"{AR3} 123-4567"), ["number-reorder"])
        self.assertEqual(kinds(f"{AR3} 2020 - 2021"), ["number-reorder"])
        self.assertEqual(kinds(f"{AR3} -5"), ["number-reorder"])

    def test_hebrew_keeps_hyphenated_digits_together(self):
        # After Hebrew letters European digits keep their class, so a hyphen
        # between two groups does not split them; spaces still do.
        self.assertEqual(kinds(f"{HE} 123-4567"), [])
        self.assertEqual(kinds(f"{HE} 123 4567"), ["number-reorder"])

    def test_number_after_latin_run_in_rtl_line_is_left_alone(self):
        self.assertEqual(kinds(f"{AR1} {AR2} Windows 11 22 {AR3}"), [])

    def test_isolates_and_marks_silence_the_warning(self):
        self.assertEqual(kinds(f"Total for {FSI}{AR1}{PDI} 5 items in the list"), [])
        self.assertEqual(kinds(f"Total for {AR1}{LRM} 5 items in the list"), [])
        self.assertEqual(kinds(f"{AR3} {LRI}+1 (555) 123-4567{PDI}"), [])

    def test_unbalanced_controls(self):
        self.assertEqual(kinds(f"abc {RLI}{AR1}"), ["unbalanced"])
        self.assertEqual(kinds(f"abc {PDI} def"), ["unbalanced"])
        self.assertEqual(kinds(f"abc {PDF} def"), ["unbalanced"])
        self.assertEqual(kinds(f"abc {FSI}{AR1}{PDI} def"), [])
        # An isolate opened on one line is not closed by a PDI on the next.
        self.assertEqual(kinds(f"a {RLI}b\nc{PDI}"), ["unbalanced", "unbalanced"])

    def test_override_and_invisible_characters(self):
        self.assertEqual(kinds(f"abc {RLO}def{PDF}"), ["override"])
        self.assertEqual(kinds(f"abc{ZWSP}def"), ["invisible"])
        self.assertEqual(kinds(f"abc{ZWNJ}def"), [])
        self.assertEqual(kinds(f"abc{ZWNJ}def{RLM}", level="note"),
                         ["invisible", "invisible"])

    def test_bom_only_reported_inside_the_text(self):
        self.assertEqual(kinds(BOM + "abc\n"), [])
        self.assertEqual(kinds("abc" + BOM + "def\n"), ["invisible"])

    def test_positions(self):
        findings, _ = bidi.check_text("ok\nab" + ZWSP + "c\n")
        self.assertEqual([(f.line, f.col) for f in findings], [(2, 3)])
        self.assertIn("U+200B", findings[0].message)


class FixTests(unittest.TestCase):
    SAMPLE = (BOM + f"Total for {AR1} 5 items in the list\r\n"
              f"iPhone {AR1} {AR2} {AR3}\n"
              f"{AR3} +1 (555) 123-4567\n"
              f"{AR1} {AR2} Windows 11 {AR3}\n"
              f"abc {RLI}{AR1}\n"
              "plain line\n")

    def test_fixed_text_is_clean_and_only_adds_controls(self):
        findings, fixed = bidi.check_text(self.SAMPLE)
        self.assertTrue([f for f in findings if f.level == "warning"])
        again, fixed_twice = bidi.check_text(fixed)
        self.assertEqual([f for f in again if f.level == "warning"], [])
        self.assertEqual(fixed_twice, fixed)
        stripped_fixed, stripped_orig = fixed, self.SAMPLE
        for c in CONTROLS:
            stripped_fixed = stripped_fixed.replace(c, "")
            stripped_orig = stripped_orig.replace(c, "")
        self.assertEqual(stripped_fixed, stripped_orig)
        self.assertIn("\r\n", fixed)

    def test_latin_run_keeps_its_trailing_number(self):
        _, fixed = bidi.check_text(f"{AR1} {AR2} Windows 11 {AR3}\n")
        self.assertIn(f"{FSI}Windows 11{PDI}", fixed)

    def test_cli_reports_without_writing_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.txt"
            path.write_text(self.SAMPLE, encoding="utf-8", newline="")
            original = path.read_bytes()
            code, out, _ = run_main(bidi, [path])
            self.assertEqual(code, 1)
            self.assertIn("doc.txt:1:", out)
            self.assertIn("number-after-rtl", out)
            self.assertIn("warning(s)", out)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["doc.txt"])

    def test_cli_fix_out_writes_new_file_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.txt"
            fixed = Path(tmp) / "doc.fixed.txt"
            path.write_text(self.SAMPLE, encoding="utf-8", newline="")
            original = path.read_bytes()
            code, out, _ = run_main(bidi, [path, "--fix-out", fixed])
            self.assertEqual(code, 1)  # the input still has the problems
            self.assertEqual(path.read_bytes(), original)
            self.assertNotEqual(fixed.read_bytes(), original)
            self.assertEqual(run_main(bidi, [fixed, "--no-notes"])[0], 0)
            kept = fixed.read_bytes()
            code, _, err = run_main(bidi, [path, "--fix-out", fixed])
            self.assertEqual(code, 2)
            self.assertIn("refusing to overwrite", err)
            self.assertEqual(fixed.read_bytes(), kept)
            code, _, err = run_main(bidi, [path, "--fix-out", path])
            self.assertEqual(code, 2)
            self.assertEqual(path.read_bytes(), original)

    def test_clean_file_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clean.txt"
            path.write_text("nothing to see\n", encoding="utf-8")
            code, out, _ = run_main(bidi, [path])
            self.assertEqual(code, 0)
            self.assertIn("0 warning(s), 0 note(s)", out)
            self.assertEqual(run_main(bidi, [Path(tmp) / "missing.txt"])[0], 2)


if __name__ == "__main__":
    unittest.main()
