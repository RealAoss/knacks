import unittest
from decimal import Decimal

from _util import load, run_main

ca = load("amounts-in-words", "check_amount.py")


def to_int(words: str) -> int:
    return ca.words_to_int(words.replace("-", " ").lower().split())


class WordsToInt(unittest.TestCase):
    def test_valid_numbers(self):
        cases = {
            "zero": 0, "seven": 7, "thirteen": 13, "forty": 40, "ninety-nine": 99,
            "one hundred": 100, "one hundred and five": 105, "one hundred five": 105,
            "nine hundred ninety-nine": 999, "one thousand": 1000,
            "one thousand and five": 1005,
            "one thousand two hundred thirty-four": 1234,
            "twelve hundred": 1200,
            "a hundred": 100,
            "two million three hundred thousand and one": 2_300_001,
            "nine hundred ninety-nine thousand nine hundred ninety-nine": 999_999,
            "one billion": 1_000_000_000,
        }
        for words, expected in cases.items():
            self.assertEqual(to_int(words), expected, words)

    def test_malformed_numbers_are_rejected(self):
        for words in ("twenty eleven", "one hundred hundred", "thousand",
                      "five thousand two million", "one two", "and five",
                      "one thousand and two hundred", "hundred", "ten three",
                      "one zero", "two thousand twelve hundred", ""):
            with self.assertRaises(ca.ParseError, msg=words):
                to_int(words)


class ParseAmounts(unittest.TestCase):
    def test_major_and_minor(self):
        p = ca.parse_words("One thousand two hundred thirty-four dollars "
                           "and fifty-six cents only")
        self.assertEqual((p.value, p.major, p.minor), (Decimal("1234.56"), 1234, 56))
        self.assertEqual((p.major_units, p.minor_units), (["dollars"], ["cents"]))
        self.assertEqual(p.warnings, [])

    def test_leading_currency_and_fraction(self):
        p = ca.parse_words("US Dollars Five Thousand and 07/100 Only")
        self.assertEqual(p.value, Decimal("5000.07"))
        self.assertTrue(p.fraction)

    def test_three_decimals(self):
        p = ca.parse_words("twelve dinars and five hundred fils", decimals=3)
        self.assertEqual(p.value, Decimal("12.5"))
        with self.assertRaises(ca.ParseError):
            ca.parse_words("twelve dollars and five hundred cents", decimals=2)

    def test_figures(self):
        self.assertEqual(ca.parse_figure("$1,234.56"), Decimal("1234.56"))
        self.assertEqual(ca.parse_figure("1234.5"), Decimal("1234.50"))
        self.assertEqual(ca.parse_figure("0.500", 3), Decimal("0.500"))
        for bad in ("1.234,56", "12,34", "abc", "10.005", "1..2"):
            with self.assertRaises(ca.ParseError, msg=bad):
                ca.parse_figure(bad)

    def test_figures_are_never_silently_stripped(self):
        good = {"(5.00)": "-5.00", "($1,234.50)": "-1234.50", "-$5": "-5.00",
                "$-5": "-5.00", "USD 1,234.56": "1234.56", "1 234.56 EUR": "1234.56",
                "\u20ac12.5": "12.50", "1\u00a0000": "1000.00", " 42 ": "42.00"}
        for text, value in good.items():
            self.assertEqual(ca.parse_figure(text), Decimal(value), ascii(text))
        for bad in ("1e3", "1E3", "5.00abc", "12x", "--5", "-(5)", "(-5)", "5-",
                    "1,234 567", "1, 234", "$USD 5", "USD 5 EUR", "#5", "5%",
                    "1.2.3", "(5", "five", "0x10", "+5", "1_000", "$$5"):
            with self.assertRaises(ca.ParseError, msg=bad):
                ca.parse_figure(bad)

    def test_cli_parentheses_and_exponents(self):
        code, out, _ = run_main(ca, ["(5.00)", "five dollars"])
        self.assertEqual(code, 1)
        self.assertIn("result: DISAGREE", out)
        self.assertEqual(run_main(ca, ["(5.00)", "minus five dollars"])[0], 0)
        for figure in ("1e3", "13abc"):
            code, out, err = run_main(ca, [figure, "thirteen dollars"])
            self.assertEqual(code, 2, figure)
            self.assertNotIn("AGREE", out)
            self.assertIn("cannot parse figure", err)


class CommandLine(unittest.TestCase):
    def run_cli(self, *argv):
        return run_main(ca, list(argv))

    def test_agree(self):
        cases = [
            ("1,234.56", "One thousand two hundred thirty-four dollars and "
                         "fifty-six cents only"),
            ("980.00", "Nine hundred eighty and 00/100 dollars"),
            ("100", "One hundred dollars only"),
            ("0.50", "Zero dollars and fifty cents"),
            ("3.14", "three point one four"),
            ("1000001.01", "One million and one pounds and one penny"),
        ]
        for figure, words in cases:
            code, out, err = self.run_cli(figure, words)
            self.assertEqual(code, 0, f"{figure} / {words}: {out}{err}")
            self.assertIn("result: AGREE", out)

    def test_disagree(self):
        cases = [
            ("1234.65", "One thousand two hundred thirty-four dollars and "
                        "fifty-six cents"),          # transposed digits
            ("1234.56", "One thousand three hundred thirty-four dollars and "
                        "fifty-six cents"),
            ("150.00", "One hundred fifteen dollars"),   # fifty / fifteen
            ("980.10", "Nine hundred eighty and 01/100 dollars"),
            ("-5.00", "five dollars"),
        ]
        for figure, words in cases:
            code, out, _ = self.run_cli("--", figure, words)
            self.assertEqual(code, 1, f"{figure} / {words}: {out}")
            self.assertIn("result: DISAGREE", out)
            self.assertNotIn("result: AGREE", out)

    def test_three_decimal_currency_trap(self):
        words = "One thousand two hundred and fifty dinars and five hundred fils"
        self.assertEqual(self.run_cli("1250.500", words, "--currency", "KWD")[0], 0)
        # 0.500 of a dinar is five hundred fils, not fifty
        wrong = "One thousand two hundred and fifty dinars and fifty fils"
        self.assertEqual(self.run_cli("1250.500", wrong, "--currency", "kwd")[0], 1)
        self.assertEqual(self.run_cli("1500", "One thousand five hundred yen",
                                      "--currency", "JPY")[0], 0)
        self.assertEqual(self.run_cli("1500", "One thousand five hundred yen and ten sen",
                                      "--currency", "JPY")[0], 2)

    def test_currency_words_are_checked(self):
        words = "Twenty dollars and ten cents"
        self.assertEqual(self.run_cli("20.10", words, "--currency", "USD")[0], 0)
        code, out, _ = self.run_cli("20.10", words, "--currency", "GBP")
        self.assertEqual(code, 1)
        self.assertIn("unit for GBP", out)
        self.assertEqual(self.run_cli("20.10", words, "--currency", "XXX")[0], 2)

    def test_minor_unit_alone_needs_the_currency(self):
        self.assertEqual(self.run_cli("0.75", "Seventy-five cents",
                                      "--currency", "USD")[0], 0)
        self.assertEqual(self.run_cli("0.005", "Five fils", "--currency", "KWD")[0], 0)
        self.assertEqual(self.run_cli("0.75", "Seventy-five cents")[0], 1)
        self.assertEqual(self.run_cli("75.00", "Seventy-five cents",
                                      "--currency", "USD")[0], 1)
        self.assertEqual(self.run_cli("1.50", "One hundred fifty cents",
                                      "--currency", "USD")[0], 2)

    def test_style_warnings_do_not_change_the_verdict(self):
        code, out, _ = self.run_cli("21.00", "Twenty one dollars")
        self.assertEqual(code, 0)
        self.assertIn("warning: write 'twenty-one' with a hyphen", out)
        code, out, _ = self.run_cli("1.00", "One dollars", "--currency", "USD")
        self.assertEqual(code, 0)
        self.assertIn("singular", out)

    def test_arabic_is_never_reported_as_verified(self):
        arabic = "\u0645\u0626\u0629 \u062f\u064a\u0646\u0627\u0631"
        code, out, err = self.run_cli("100", arabic)
        self.assertEqual(code, 2)
        self.assertNotIn("AGREE", out)
        self.assertIn("NOT VERIFIED", err)
        self.assertIn("English only", err)

    def test_unparseable_input(self):
        for figure, words in (("10.005", "ten dollars"),
                              ("1.234,56", "one thousand"),
                              ("5.00", "five dollars and one hundred fifty cents"),
                              ("40", "fourty dollars"),
                              ("12", "12 dollars"),
                              ("7", "dollars only"),
                              ("5.50", "five and 50/1000 dollars")):
            code, out, err = self.run_cli(figure, words)
            self.assertEqual(code, 2, f"{figure} / {words}: {out}{err}")
            self.assertNotIn("AGREE", out)


if __name__ == "__main__":
    unittest.main()
