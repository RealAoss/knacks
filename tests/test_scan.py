import tempfile
import unittest
from pathlib import Path

from _util import ROOT, load, run_main, snapshot

scan = load("release-leak-check", "scan.py")

# Every planted value is fake and is assembled from pieces, so that this file
# itself contains nothing the scanner would report.
FAKE = {
    "aws-access-key": "AKIA" + "FAKE" * 4,
    "github-token": "gh" + "p_" + "FAKEfake" * 5,
    "sk-key": "sk" + "-" + "fakeFAKE" * 4,
    "email": "fake.person" + "@" + "fake-corp.io",
    "win-home-path": "C:" + "\\Users\\" + "fakeperson" + "\\project",
    "unix-home-path": "/ho" + "me/" + "fakeperson" + "/project",
    "private-ip": ".".join(["10", "20", "30", "40"]),
    "private-hostname": "db01" + ".fake" + ".internal",
    "private-key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "secret-assignment": "api_key = " + '"' + "FAKEfake0123456789" + '"',
    "url-credentials": "https://bot:" + "FAKEpw0rd99" + "@" + "git.fake-corp.io/x.git",
}
# The part of each planted value that must never appear in the output.
SECRET_PART = {
    "aws-access-key": "FAKE" * 4,
    "github-token": "FAKEfake" * 5,
    "sk-key": "fakeFAKE" * 4,
    "email": "fake.person",
    "win-home-path": "fakeperson",
    "unix-home-path": "fakeperson",
    "private-ip": "20.30.40",
    "private-hostname": "db01",
    "secret-assignment": "FAKEfake" + "0123456789",
    "url-credentials": "FAKEpw0rd99",
}


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        (self.repo / "README.md").write_text("# demo\n", encoding="utf-8")
        (self.repo / "LICENSE").write_text("MIT\n", encoding="utf-8")

    def plant(self, name: str, text: str) -> Path:
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_clean_tree_exits_zero(self):
        self.plant("src/app.py", "print('hello')\n")
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 0, out)
        self.assertIn("no findings", out)
        self.assertIn("history not scanned", out)

    def test_finds_every_planted_kind_and_redacts(self):
        kinds = list(FAKE)
        self.plant("notes/secrets.txt",
                   "first line is clean\n" + "".join(f"x {FAKE[k]} y\n" for k in kinds))
        before = snapshot(self.repo)
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 1)
        for n, kind in enumerate(kinds, start=2):
            self.assertIn(f"notes/secrets.txt:{n}: {kind}: ", out)
        for kind, secret in SECRET_PART.items():
            self.assertNotIn(secret, out, f"{kind} was printed unredacted")
        self.assertEqual(before, snapshot(self.repo), "scan.py must not change files")

    def test_quoted_values_assigned_to_names_containing_key(self):
        value = "FAKE" + "q8Zr3TnW5vLp2KxY"
        flagged = ["signing_key", "ENCRYPTION_KEY", "access_key", "accessKey", "KEY",
                   "private-key", "aws_secret_access_key", "masterkey", "api_key",
                   "client_secret", "db_password"]
        quiet = ["primary_key", "sort_key", "foreign_key", "partition_key", "key_name",
                 "public_key", "keyboard", "keyword", "monkey", "cache_key",
                 "translation_key", "key_path", "username"]
        lines = [f'{n} = "{value}"' for n in flagged + quiet]
        lines += ['secret_key = "short"', 'primary_key = "id"',
                  'key = "' + value + '"', 'storage_key = "long-number-loss"',
                  'access_key: "' + "FAKE" + 'q8Zr3TnW5vLp2KxY"']
        found = [f.line for f in scan.scan_text("\n".join(lines), "cfg.py")
                 if f.kind == "secret-assignment"]
        expected = list(range(1, len(flagged) + 1)) + [len(lines)]
        self.assertEqual(found, expected)
        self.plant("config.py", "\n".join(lines) + "\n")
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 1)
        self.assertNotIn(value, out)

    def test_skips_git_internals_and_binaries(self):
        self.plant(".git/config", FAKE["email"] + "\n")
        (self.repo / "blob.bin").write_bytes(
            b"\x00\x01" + FAKE["aws-access-key"].encode() + b"\x00")
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 0, out)

    def test_utf16_text_is_scanned(self):
        (self.repo / "notes.txt").write_text(FAKE["email"] + "\n", encoding="utf-16")
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 1)
        self.assertIn("notes.txt:1: email", out)

    def test_env_files(self):
        self.plant(".env", "DEBUG=1\n")
        self.plant("config/.env.production", "DEBUG=0\n")
        self.plant(".env.example", "DEBUG=\n")
        code, out, _ = run_main(scan, [self.repo])
        self.assertEqual(code, 1)
        self.assertIn(".env: env-file", out)
        self.assertIn("config/.env.production: env-file", out)
        self.assertNotIn(".env.example", out)

    def test_large_file(self):
        self.plant("big.dat", "a" * 5000)
        code, out, _ = run_main(scan, [self.repo, "--max-file-mb", "0.001"])
        self.assertEqual(code, 1)
        self.assertIn("big.dat: large-file", out)

    def test_missing_readme_and_license(self):
        bare = self.base / "bare"
        bare.mkdir()
        (bare / "main.py").write_text("x = 1\n", encoding="utf-8")
        code, out, _ = run_main(scan, [bare])
        self.assertEqual(code, 1)
        self.assertIn("no README", out)
        self.assertIn("no LICENSE", out)
        self.assertEqual(run_main(scan, [bare, "--no-required-files"])[0], 0)

    def test_placeholders_ignored_unless_asked(self):
        homes = "C:" + "\\Users\\" + "name" + "\\docs and " + "/ho" + "me/name/x"
        loopback = ".".join(["127", "0", "0", "1"])
        public = ".".join(["8"] * 4)
        self.plant("doc.md", "mail someone" + "@" + "example.com\n" + homes + "\n"
                   + f"see {loopback} and {public} and icon" + "@" + "2x.png\n")
        self.assertEqual(run_main(scan, [self.repo])[0], 0)
        code, out, _ = run_main(scan, [self.repo, "--no-default-ignores"])
        self.assertEqual(code, 1)
        self.assertIn("doc.md:1: email", out)
        self.assertIn("doc.md:2: win-home-path", out)
        self.assertIn("doc.md:2: unix-home-path", out)
        self.assertNotIn("doc.md:3", out)

    def test_allow_file(self):
        self.plant("a.txt", FAKE["email"] + "\n")
        self.plant("fixtures/b.txt", FAKE["private-ip"] + "\n")
        self.plant("c.txt", FAKE["private-hostname"] + "\n")
        allow = self.base / "allow.txt"
        allow.write_text("# known false positives\n" + FAKE["email"].upper() + "\n"
                         "path:fixtures/*\n", encoding="utf-8")
        code, out, _ = run_main(scan, [self.repo, "--allow", allow])
        self.assertEqual(code, 1)
        self.assertNotIn("a.txt", out)
        self.assertNotIn("fixtures/b.txt", out)
        self.assertIn("c.txt:1: private-hostname", out)
        self.assertIn("2 suppressed by --allow", out)
        allow.write_text("kind:private-hostname\nkind:email\nkind:private-ip\n",
                         encoding="utf-8")
        self.assertEqual(run_main(scan, [self.repo, "--allow", allow])[0], 0)

    def test_history_secrets_and_identity(self):
        good = "release.bot" + "@" + "fake-project.io"
        bad = "private.person" + "@" + "fake-mail.io"
        history = self.base / "history.txt"
        history.write_text(
            "commit 1111111\n"
            f"Author:     Release Bot <{good}>\n"
            f"Commit:     Release Bot <{good}>\n"
            "\n    first commit\n\n"
            "commit 2222222\n"
            f"Author:     Somebody Else <{bad}>\n"
            f"Commit:     Release Bot <{good}>\n"
            "\n    add config\n\n"
            f"+KEY={FAKE['aws-access-key']}\n", encoding="utf-8")
        code, out, _ = run_main(scan, [self.repo, "--history", history,
                                       "--expect-email", good,
                                       "--expect-name", "Release Bot"])
        self.assertEqual(code, 1)
        self.assertIn("history:8: commit-identity", out)
        self.assertIn("history:13: aws-access-key", out)
        self.assertEqual(out.count("commit-identity"), 1)
        self.assertNotIn("private.person", out)
        self.assertNotIn("release.bot", out)
        self.assertNotIn("not scanned", out)
        # Without an expected identity, author emails are reported as emails.
        code, out, _ = run_main(scan, [self.repo, "--history", history])
        self.assertEqual(out.count(": email: "), 4)

    def test_usage_errors(self):
        self.assertEqual(run_main(scan, [self.base / "nope"])[0], 2)
        self.assertEqual(run_main(scan, [self.repo, "--expect-email", "x"])[0], 2)

    def test_this_repository_is_clean(self):
        code, out, _ = run_main(scan, [ROOT])
        self.assertEqual(code, 0, "the knacks repository itself has findings:\n" + out)


if __name__ == "__main__":
    unittest.main()
