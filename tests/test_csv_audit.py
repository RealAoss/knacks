import json
import tempfile
import unittest
from pathlib import Path

from _util import load, run_main, snapshot

audit = load("spreadsheet-safe-csv", "csv_audit.py")

AR = "\u0645\u0631\u062d\u0628\u0627"   # an Arabic word, written with escapes


def kinds(value: str) -> list[str]:
    return [kind for kind, _ in audit.cell_kinds(value)]


class CellRules(unittest.TestCase):
    def test_safe_cells(self):
        for value in ("", "hello", "Widget, large", "42", "-5", "+5%", "3.14", "-0.5",
                      "0", "0.5", "12345678901", "2026-11-24", "1.5", "13-45", "A-1",
                      "-", "+", "March", "1/2 cup", "N/A", "user@example.com",
                      "x=1", "E5", "1E", "12:30"):
            self.assertEqual(kinds(value), [], value)

    def test_formulas(self):
        # Inert examples only.
        for value in ("=1+1", "=SUM(A1:A2)", "@SUM(A1:A2)", "+1+1", "-1+2", "-A1",
                      "\t=1+1", "\r=1+1", "- item", "--1"):
            self.assertIn("formula", kinds(value), value)

    def test_numbers_that_change(self):
        self.assertEqual(kinds("00123"), ["leading-zero"])
        self.assertEqual(kinds(" 007 "), ["leading-zero"])
        self.assertEqual(kinds("0012345678901234567"), ["leading-zero"])
        self.assertEqual(kinds("123456789012"), ["long-number"])
        self.assertEqual(kinds("+15550100"), ["plus-dropped"])
        self.assertEqual(kinds("1E5"), ["scientific"])
        self.assertEqual(kinds("12e-3"), ["scientific"])
        self.assertEqual(kinds("1,5"), ["locale-number"])
        self.assertEqual(kinds("1,234,567.89"), ["locale-number"])
        self.assertEqual(kinds("1.234.567"), ["locale-number"])

    def test_long_number_messages_differ_at_fifteen_digits(self):
        (_, short), = audit.cell_kinds("1" * 15)
        (_, long), = audit.cell_kinds("1" * 16)
        self.assertIn("scientific notation", short)
        self.assertIn("become zeros", long)

    def test_date_like(self):
        for value in ("1-2", "3/4", "10-12-2020", "1/2/20", "24.11.2026", "MAR1",
                      "SEPT2", "Oct-4", "dec 1", "5 May", "1-Jan-2026", "March 3"):
            self.assertEqual(kinds(value), ["date-like"], value)

    def test_newline_is_reported_with_other_kinds(self):
        self.assertEqual(kinds("line one\nline two"), ["newline"])
        self.assertEqual(kinds("=1+1\nmore"), ["newline", "formula"])

    def test_column_letters(self):
        self.assertEqual([audit.column_letter(n) for n in (1, 26, 27, 52, 703)],
                         ["A", "Z", "AA", "AZ", "AAA"])


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, text: str, encoding: str = "utf-8", name: str = "data.csv") -> Path:
        path = self.dir / name
        path.write_text(text, encoding=encoding, newline="")
        return path

    def test_clean_file(self):
        path = self.write("id,name,amount\r\n1,Widget,3.50\r\n2,\"Gadget, big\",-4\r\n")
        before = snapshot(self.dir)
        code, out, _ = run_main(audit, [path])
        self.assertEqual(code, 0, out)
        self.assertIn("3 row(s), 3 column(s), separator ',', utf-8, no BOM", out)
        self.assertIn("no findings", out)
        self.assertEqual(before, snapshot(self.dir), "csv_audit.py must not write")

    def test_risky_cells_are_located(self):
        path = self.write("code,phone,note\n00123,+15550100,=1+1\nMAR1,555,\"a\nb\"\n")
        code, out, _ = run_main(audit, [path])
        self.assertEqual(code, 1)
        self.assertIn(f"{path}:R2:C1 (A 'code'): leading-zero: '00123':", out)
        self.assertIn(f"{path}:R2:C2 (B 'phone'): plus-dropped:", out)
        self.assertIn(f"{path}:R2:C3 (C 'note'): formula: '=1+1':", out)
        self.assertIn(f"{path}:R3:C1 (A 'code'): date-like: 'MAR1':", out)
        self.assertIn(f"{path}:R3:C3 (C 'note'): newline: 'a\\nb':", out)
        self.assertIn("5 finding(s): date-like 1, formula 1, leading-zero 1, "
                      "newline 1, plus-dropped 1", out)

    def test_encoding_findings(self):
        text = f"name\n{AR}\n"
        code, out, _ = run_main(audit, [self.write(text)])
        self.assertEqual(code, 1)
        self.assertIn("no-bom", out)
        self.assertTrue(out.isascii())
        code, out, _ = run_main(audit, [self.write(text, "utf-8-sig", "bom.csv")])
        self.assertEqual(code, 0, out)
        self.assertIn("utf-8 with BOM", out)
        latin = self.dir / "latin.csv"
        latin.write_bytes(b"name\ncaf\xe9\n")
        code, out, _ = run_main(audit, [latin])
        self.assertEqual(code, 1)
        self.assertIn("not-utf8", out)

    def test_utf16_needs_tabs(self):
        code, out, _ = run_main(audit, [self.write(f"a,b\n{AR},1\n", "utf-16")])
        self.assertEqual(code, 1)
        self.assertIn("utf16-separator", out)
        code, out, _ = run_main(audit, [self.write(f"a\tb\n{AR}\t1\n", "utf-16", "t.csv")])
        self.assertEqual(code, 0, out)
        self.assertIn("separator tab, utf-16 with BOM", out)

    def test_separator_is_guessed_or_given(self):
        path = self.write("id;price\n1;1,5\n2;007\n")
        code, out, _ = run_main(audit, [path])
        self.assertEqual(code, 1)
        self.assertIn("2 column(s), separator ';'", out)
        self.assertIn("R2:C2 (B 'price'): locale-number", out)
        self.assertIn("R3:C2 (B 'price'): leading-zero", out)
        code, out, _ = run_main(audit, [path, "--delimiter", ","])
        self.assertIn("separator ','", out)
        self.assertIn("ragged-row", out)          # "1;1,5" now has two fields, not one
        tsv = self.write("id\tcode\n1\t0042\n", name="data.tsv")
        code, out, _ = run_main(audit, [tsv, "--delimiter", "tab"])
        self.assertIn("R2:C2 (B 'code'): leading-zero", out)
        self.assertEqual(run_main(audit, [path, "--delimiter", "ab"])[0], 2)

    def test_sep_line_and_ragged_rows(self):
        path = self.write("sep=;\nid;name\n1;x;extra\n2;y\n")
        code, out, _ = run_main(audit, [path])
        self.assertEqual(code, 1)
        self.assertIn("sep-line", out)
        self.assertIn(f"{path}:R2: ragged-row: 3 field(s), the header has 2", out)
        self.assertNotIn("R3", out)

    def test_json_and_max_list(self):
        path = self.write("code\n" + "".join(f"00{n}\n" for n in range(1, 8)))
        code, out, _ = run_main(audit, [path, "--json"])
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["counts"], {"leading-zero": 7})
        self.assertEqual(data["findings"][0]["row"], 2)
        self.assertEqual(data["findings"][0]["column_letter"], "A")
        self.assertEqual((data["rows"], data["delimiter"], data["bom"]), (8, ",", False))
        code, out, _ = run_main(audit, [path, "--max-list", "3"])
        self.assertEqual(out.count(": leading-zero: '"), 3)
        self.assertIn("leading-zero: 4 more not shown", out)
        self.assertIn("7 finding(s)", out)

    def test_unreadable_input(self):
        self.assertEqual(run_main(audit, [self.dir / "missing.csv"])[0], 2)
        blob = self.dir / "blob.csv"
        blob.write_bytes(b"a,b\x00\x00\x01\n")
        code, _, err = run_main(audit, [blob])
        self.assertEqual(code, 2)
        self.assertIn("looks binary", err)


if __name__ == "__main__":
    unittest.main()
