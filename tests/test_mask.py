import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _util import load, run_main, snapshot

mask = load("redact-before-sharing", "mask.py")


def luhn_digit(body: str) -> str:
    return next(str(d) for d in range(10) if mask.luhn_ok(body + str(d)))


def iban_for(country: str, bban: str) -> str:
    return next(f"{country}{n:02d}{bban}" for n in range(2, 99)
                if mask.iban_ok(f"{country}{n:02d}{bban}"))


# Every value is fake and is assembled from pieces at run time, so that no
# realistic credential or personal value appears literally in this file.
EMAIL = "jane.roe" + "@" + "example.com"
EMAIL2 = "ops" + "@" + "example.org"
PHONE = "+1 (555) " + "010-0199"
PHONE2 = "(555) " + "010 0142"
CARD_BODY = "9999" + "0000" + "0000" + "001"
CARD = CARD_BODY + luhn_digit(CARD_BODY)
BAD_CARD = CARD_BODY + str((int(CARD[-1]) + 1) % 10)     # fails the checksum
CARD_SPACED =" ".join(CARD[i:i + 4] for i in range(0, 16, 4))
IBAN = iban_for("GB", "FAKE" + "00000012345678")
IBAN_SPACED = " ".join(IBAN[i:i + 4] for i in range(0, len(IBAN), 4))
IP = ".".join(["203", "0", "113", "7"])            # documentation range
GH_TOKEN = "gh" + "p_" + "FAKEfake" * 5
AWS_KEY = "AKIA" + "FAKE" * 4
SK_KEY = "sk" + "-" + "fakeFAKE" * 4
KEY_BLOCK = ("-----BEGIN " + "RSA PRIVATE KEY-----\nFAKEFAKEFAKE\n"
             "-----END " + "RSA PRIVATE KEY-----")
PASSWORD = "FAKEpw" + "0rd99"
ASSIGNMENT = "pass" + "word = " + '"' + PASSWORD + '"'
URL = "https://bot:" + PASSWORD + "@" + "git.example.com/x.git"
WIN_PATH = "C:" + "\\Users\\" + "fakeperson" + "\\project\\app.log"
WIN_PATH_SPACE = "D:" + "\\Users\\" + "Fake Person" + "\\notes.txt"
UNIX_PATH = "/ho" + "me/" + "fakeuser" + "/project"
NAME = "Jane Roe"

SAMPLE = (
    f"From {NAME} <{EMAIL}>, phone {PHONE}, office {PHONE2}.\r\n"
    f"Card {CARD_SPACED} and account {IBAN_SPACED} on file.\n"
    f"Login from {IP} by {EMAIL}; cc {EMAIL2}\n"
    f"export TOKEN={GH_TOKEN}\n{AWS_KEY} {SK_KEY}\n"
    f"{ASSIGNMENT}\nremote = {URL}\n"
    f"Traceback: {WIN_PATH} and {UNIX_PATH}/x.py and {WIN_PATH_SPACE}\n"
    f"{KEY_BLOCK}\n"
    "Order 20261124 of 2026-11-24, total 1 250 000.50, v1.2.3, jane roe again.\n")
SECRETS = [EMAIL, EMAIL2, PHONE, PHONE2, CARD_SPACED, IBAN_SPACED, IP, GH_TOKEN,
           AWS_KEY, SK_KEY, PASSWORD, "fakeperson", "Fake Person", "fakeuser",
           "FAKEFAKEFAKE"]
NAMES = [NAME, "jane roe"]


class MaskText(unittest.TestCase):
    def test_every_kind_is_masked_and_the_round_trip_is_exact(self):
        masked, mapping, seen = mask.mask_text(SAMPLE, {}, [NAME])
        for secret in SECRETS + NAMES:
            self.assertNotIn(secret, masked)
        kinds = {kind for kind, _ in seen}
        self.assertEqual(kinds, set(mask.KINDS))
        restored, unknown, bare = mask.unmask_text(masked, mapping)
        self.assertEqual(restored, SAMPLE)
        self.assertEqual((unknown, bare), ([], []))

    def test_placeholders_are_stable_and_numbered_in_order(self):
        masked, mapping, _ = mask.mask_text(SAMPLE, {}, [])
        self.assertEqual(masked.count("[EMAIL_1]"), 2)
        self.assertEqual(mapping["[EMAIL_1]"], EMAIL)
        self.assertEqual(mapping["[EMAIL_2]"], EMAIL2)
        self.assertEqual(mapping["[PHONE_1]"], PHONE)
        self.assertEqual(mapping["[CARD_1]"], CARD_SPACED)
        self.assertEqual(mapping["[IBAN_1]"], IBAN_SPACED)
        self.assertEqual(mapping["[USER_1]"], "fakeperson")
        self.assertEqual(mapping["[USER_3]"], "Fake Person")
        self.assertEqual(mapping["[SECRET_1]"], PASSWORD)
        self.assertIn("C:" + "\\Users\\" + "[USER_1]" + "\\project", masked)
        self.assertIn("bot:[SECRET_1]@", masked)
        self.assertTrue(mapping["[PRIVATE_KEY_1]"].endswith("PRIVATE KEY-----"))

    def test_ordinary_values_are_left_alone(self):
        text = ("Order 20261124 of 2026-11-24 and 24/11/2026, total 1 250 000.50, "
                "ratio 1234.5678, v1.2.3, port 8080, " + ".".join(["127", "0", "0", "1"])
                + ", 999.1.1.1, card " + BAD_CARD + ", GB00NOPE0000000000, "
                "C:\\Users\\Public\\x, 5551234567.\n")
        masked, mapping, seen = mask.mask_text(text, {}, [])
        self.assertEqual(masked, text)
        self.assertEqual((mapping, seen), ({}, []))

    def test_names_are_masked_only_when_supplied(self):
        text = "Jane Roe met jane  roe and Janet Roebuck.\n"
        self.assertEqual(mask.mask_text(text, {}, [])[0], text)
        masked, mapping, _ = mask.mask_text(text, {}, ["jane roe"])
        self.assertEqual(masked, "[NAME_1] met [NAME_2] and Janet Roebuck.\n")
        self.assertEqual(mapping, {"[NAME_1]": "Jane Roe", "[NAME_2]": "jane  roe"})

    def test_existing_mapping_is_reused_and_extended(self):
        first = {"[EMAIL_1]": EMAIL2, "[IP_4]": IP}
        masked, mapping, _ = mask.mask_text(f"{EMAIL} {EMAIL2} {IP} 198.51.100.9", first, [])
        self.assertEqual(masked, "[EMAIL_2] [EMAIL_1] [IP_4] [IP_5]")
        self.assertEqual(first, {"[EMAIL_1]": EMAIL2, "[IP_4]": IP}, "input was changed")
        self.assertEqual(len(mapping), 4)

    def test_skip_and_placeholder_collision(self):
        masked, _, _ = mask.mask_text(f"{PHONE} {EMAIL}", {}, [], frozenset({"PHONE"}))
        self.assertEqual(masked, f"{PHONE} [EMAIL_1]")
        with self.assertRaises(mask.MaskError):
            mask.mask_text("already [EMAIL_1] here", {}, [])

    def test_unmask_reports_what_it_cannot_restore(self):
        restored, unknown, bare = mask.unmask_text(
            "Ask [EMAIL_1] or [EMAIL_7], see NAME_2 and [NAME_2].",
            {"[EMAIL_1]": EMAIL, "[NAME_2]": NAME})
        self.assertEqual(restored, f"Ask {EMAIL} or [EMAIL_7], see NAME_2 and {NAME}.")
        self.assertEqual((unknown, bare), (["[EMAIL_7]"], ["NAME_2"]))

    def test_checksums(self):
        self.assertTrue(mask.luhn_ok(CARD))
        self.assertFalse(mask.luhn_ok(CARD[:-1] + str((int(CARD[-1]) + 1) % 10)))
        self.assertTrue(mask.iban_ok(IBAN_SPACED))
        self.assertFalse(mask.iban_ok(IBAN[:-1] + ("0" if IBAN[-1] != "0" else "1")))


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.src = self.dir / "incident.log"
        self.src.write_text(SAMPLE, encoding="utf-8", newline="")
        self.map = self.dir / "private.map.json"
        self.out = self.dir / "incident.masked.log"

    def assert_no_secrets(self, text: str, names: bool = True):
        for secret in SECRETS + (NAMES if names else []):
            self.assertNotIn(secret, text)

    def test_mask_then_unmask_with_files(self):
        original = self.src.read_bytes()
        code, out, err = run_main(mask, ["mask", self.src, "--map", self.map,
                                         "--out", self.out, "--name", NAME])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "")
        self.assert_no_secrets(err)          # the mapping is never printed
        self.assertIn("EMAIL: 3", err)
        self.assertIn("created", err)
        self.assertEqual(self.src.read_bytes(), original)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()),
                         ["incident.log", "incident.masked.log", "private.map.json"])
        self.assert_no_secrets(self.out.read_text(encoding="utf-8"))
        data = json.loads(self.map.read_text(encoding="utf-8"))
        self.assertEqual(data["format"], "knacks-mask-map")
        self.assertEqual(data["entries"]["[EMAIL_1]"], EMAIL)

        restored = self.dir / "restored.log"
        code, out, err = run_main(mask, ["unmask", self.out, "--map", self.map,
                                         "--out", restored])
        self.assertEqual((code, out, err), (0, "", ""))
        self.assertEqual(restored.read_bytes(), original)

    def test_masked_text_goes_to_stdout_without_out(self):
        code, out, err = run_main(mask, ["mask", self.src, "--map", self.map])
        self.assertEqual(code, 0)
        self.assertIn("[EMAIL_1]", out)
        self.assert_no_secrets(out + err, names=False)
        self.assertIn(NAME, out)             # not supplied, so not masked

    def test_never_overwrites_output_or_silently_changes_the_mapping(self):
        self.assertEqual(run_main(mask, ["mask", self.src, "--map", self.map,
                                         "--out", self.out])[0], 0)
        kept_out, kept_map = self.out.read_bytes(), self.map.read_bytes()
        code, _, err = run_main(mask, ["mask", self.src, "--map", self.map,
                                       "--out", self.out])
        self.assertEqual(code, 2)
        self.assertIn("refusing to overwrite", err)
        # Same input, same mapping: reused without being rewritten.
        again = self.dir / "again.log"
        code, _, err = run_main(mask, ["mask", self.src, "--map", self.map,
                                       "--out", again])
        self.assertEqual(code, 0)
        self.assertIn("reused, unchanged", err)
        self.assertEqual(again.read_bytes(), kept_out)
        # New values need --update-map.
        other = self.dir / "other.txt"
        other.write_text(f"new address new.person@example.net and {EMAIL}\n",
                         encoding="utf-8", newline="")
        other_out = self.dir / "other.masked.txt"
        code, _, err = run_main(mask, ["mask", other, "--map", self.map,
                                       "--out", other_out])
        self.assertEqual(code, 2)
        self.assertIn("--update-map", err)
        self.assertFalse(other_out.exists())
        self.assertEqual(self.map.read_bytes(), kept_map)
        code, _, err = run_main(mask, ["mask", other, "--map", self.map,
                                       "--out", other_out, "--update-map"])
        self.assertEqual(code, 0, err)
        self.assertIn("extended", err)
        self.assertEqual(other_out.read_text(encoding="utf-8"),
                         "new address [EMAIL_3] and [EMAIL_1]\n")
        old = json.loads(kept_map)["entries"]
        new = json.loads(self.map.read_text(encoding="utf-8"))["entries"]
        self.assertEqual({k: new[k] for k in old}, old)
        self.assertEqual(len(new), len(old) + 1)
        self.assertEqual(self.out.read_bytes(), kept_out)
        self.assertFalse((self.dir / "private.map.json.new").exists())

    def test_dry_run_writes_nothing_and_shows_no_values(self):
        before = snapshot(self.dir)
        code, out, err = run_main(mask, ["mask", self.src, "--dry-run", "--name", NAME])
        self.assertEqual(code, 0, err)
        self.assertIn("nothing was written", out)
        self.assertIn("EMAIL: 3 (line 1, 3)", out)
        self.assert_no_secrets(out + err)
        self.assertEqual(before, snapshot(self.dir))

    def test_names_file_and_standard_input(self):
        names = self.dir / "names.txt"
        names.write_text("# not special\nJane Roe\n\n", encoding="utf-8")
        real_stdin = sys.stdin
        sys.stdin = io.StringIO(f"{NAME} wrote to {EMAIL}\n")
        try:
            code, out, _ = run_main(mask, ["mask", "-", "--map", self.map,
                                           "--names-file", names])
        finally:
            sys.stdin = real_stdin
        self.assertEqual(code, 0)
        self.assertEqual(out, "[NAME_1] wrote to [EMAIL_1]\n")

    def test_unmask_exit_code_for_unknown_placeholders(self):
        run_main(mask, ["mask", self.src, "--map", self.map, "--out", self.out])
        reply = self.dir / "reply.txt"
        reply.write_text("Contact [EMAIL_1], not [EMAIL_99] or EMAIL_2.\n",
                         encoding="utf-8", newline="")
        code, out, err = run_main(mask, ["unmask", reply, "--map", self.map])
        self.assertEqual(code, 1)
        self.assertEqual(out, f"Contact {EMAIL}, not [EMAIL_99] or EMAIL_2.\n")
        self.assertIn("[EMAIL_99]", err)
        self.assertIn("without its brackets: EMAIL_2", err)

    def test_standard_output_and_input_keep_line_endings_exactly(self):
        script = str(Path(mask.__file__))
        for name, data in (("lf", b"mail " + EMAIL.encode() + b"\nend\n"),
                           ("crlf", b"mail " + EMAIL.encode() + b"\r\nend\r\n"),
                           ("mixed", b"a " + EMAIL.encode() + b"\r\nb\nc\r")):
            src = self.dir / f"in_{name}.txt"
            src.write_bytes(data)
            map_path = self.dir / f"map_{name}.json"
            masked = subprocess.run([sys.executable, script, "mask", str(src),
                                     "--map", str(map_path)],
                                    capture_output=True, check=True).stdout
            self.assertEqual(masked, data.replace(EMAIL.encode(), b"[EMAIL_1]"), name)
            back = subprocess.run([sys.executable, script, "unmask", "-",
                                   "--map", str(map_path)],
                                  input=masked, capture_output=True, check=True).stdout
            self.assertEqual(back, data, name)

    def test_bare_placeholder_names_in_the_input_are_not_reported(self):
        src = self.dir / "notes.txt"
        src.write_text(f"mail {EMAIL}\nsee EMAIL_1 and NAME_2 here\n",
                       encoding="utf-8", newline="")
        code, _, err = run_main(mask, ["mask", src, "--map", self.map, "--out", self.out])
        self.assertEqual(code, 0, err)
        masked = self.out.read_text(encoding="utf-8")
        self.assertEqual(masked, "mail [EMAIL_2]\nsee EMAIL_1 and NAME_2 here\n")
        restored = self.dir / "restored.txt"
        code, _, err = run_main(mask, ["unmask", self.out, "--map", self.map,
                                       "--out", restored])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(restored.read_bytes(), src.read_bytes())
        # a placeholder that mask produced is still reported without brackets
        reply = self.dir / "reply.txt"
        reply.write_text("write to EMAIL_2 (EMAIL_1 is literal, EMAIL_3 unknown)\n",
                         encoding="utf-8")
        code, _, err = run_main(mask, ["unmask", reply, "--map", self.map])
        self.assertEqual(code, 1)
        self.assertIn("without its brackets: EMAIL_2\n", err)
        # the literal names are kept with the mapping
        data = json.loads(self.map.read_text(encoding="utf-8"))
        self.assertEqual(data["literal"], ["EMAIL_1", "NAME_2"])
        # in-memory API: same rule
        _, mapping, _ = mask.mask_text("x EMAIL_1 " + EMAIL, {}, [])
        self.assertEqual(mask.unmask_text("EMAIL_1 [EMAIL_2]", mapping,
                                          {"EMAIL_1"})[1:], ([], []))

    def test_usage_and_file_errors(self):
        self.assertEqual(run_main(mask, ["mask", self.src])[0], 2)       # no --map
        self.assertEqual(run_main(mask, ["mask", self.dir / "nope", "--map",
                                         self.map])[0], 2)
        self.assertFalse(self.map.exists())
        self.assertEqual(run_main(mask, ["mask", self.src, "--map", self.map,
                                         "--skip", "EMAILS"])[0], 2)
        self.assertEqual(run_main(mask, ["unmask", self.src, "--map", self.map])[0], 2)
        bad = self.dir / "bad.json"
        bad.write_text('{"entries": {"x": "y"}}', encoding="utf-8")
        code, _, err = run_main(mask, ["unmask", self.src, "--map", bad])
        self.assertEqual(code, 2)
        self.assertIn("not a mapping file", err)
        self.assertEqual(run_main(mask, ["mask", bad, "--map", bad])[0], 2)
        masked_once = self.dir / "masked.txt"
        masked_once.write_text("see [NAME_1]\n", encoding="utf-8")
        code, _, err = run_main(mask, ["mask", masked_once, "--map", self.map])
        self.assertEqual(code, 2)
        self.assertIn("placeholder", err)
        self.assertFalse(self.map.exists())


if __name__ == "__main__":
    unittest.main()
