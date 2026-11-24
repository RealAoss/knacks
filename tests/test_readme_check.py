import json
import tempfile
import unittest
from pathlib import Path

from _util import ROOT, load, run_main, snapshot

rc = load("honest-readme", "readme_check.py")

GOOD = """# rowcount

rowcount is a command-line tool that counts the rows of CSV files. It is for
checking exports before they are loaded somewhere else.

## Example

```
python rowcount.py data.csv
data.csv: 1200 rows
```

## Install

Not on a package index. Copy `rowcount.py`, or:

```
pip install git+https://example.com/someone/rowcount
```

## Usage

See [the guide](docs/guide.md) and the [website](https://example.com/rowcount).

## Results

On the 50 hand-made files in `tests/data`, 47 of 50 (94%) were counted
correctly; measured once with `python tests/run.py`.

## Limits

- Quoted line breaks are counted as rows. This is not guaranteed to change.

## Licence

MIT, see [LICENSE](LICENSE).
"""

BAD = """# SuperTool

[![build](https://example.com/badge.svg)](https://example.com)

## Features

A blazing fast, revolutionary and seamless toolkit. It is 99.9% accurate and
10x faster than anything else.

```
$ pip install supertool
$ supertool run
```

Read the [manual](docs/manual.md) and see ![shot](img/shot.png).

[ref]: missing/ref.md
"""


def kinds(text: str, base: Path | None = None) -> list[str]:
    return [f.kind for f in rc.check(text, base)]


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "docs").mkdir()
        (self.dir / "docs" / "guide.md").write_text("guide\n", encoding="utf-8")
        (self.dir / "LICENSE").write_text("MIT\n", encoding="utf-8")

    def test_a_careful_readme_has_no_findings(self):
        self.assertEqual(rc.check(GOOD, self.dir), [])

    def test_a_careless_readme(self):
        found = rc.check(BAD, self.dir)
        got = [f.kind for f in found]
        self.assertEqual(got.count("missing-section"), 4)
        self.assertEqual(got.count("hype"), 3)
        self.assertEqual(got.count("unmeasured-number"), 2)
        self.assertEqual(got.count("dead-link"), 3)
        for kind in ("no-summary", "prompt-in-code", "install-claim"):
            self.assertEqual(got.count(kind), 1, kind)
        self.assertNotIn("no-example", got)
        by_kind = {f.kind: f for f in found}
        self.assertEqual(by_kind["prompt-in-code"].line, 11)
        self.assertIn("2 line(s)", by_kind["prompt-in-code"].message)
        self.assertIn("supertool", by_kind["install-claim"].message)
        self.assertEqual(by_kind["hype"].line, 7)

    def test_sections_can_be_named_in_several_ways(self):
        text = ("Tool\n====\n\nA tool that does one thing and says so in enough "
                "words here.\n\nGetting started\n---------------\n\n```\nrun\n```\n\n"
                "## Known issues\n\n## License\n")
        self.assertEqual(kinds(text), [])

    def test_hype_is_not_flagged_when_negated_or_inside_code(self):
        base = GOOD + "\n## Notes\n\n"
        self.assertEqual(kinds(base + "It is not production-ready.\n", self.dir), [])
        self.assertEqual(kinds(base + "There is no guarantee of that.\n", self.dir), [])
        self.assertEqual(kinds(base + "The flag `--blazing` exists.\n", self.dir), [])
        self.assertEqual(kinds(base + "```\necho seamless\n```\n", self.dir), [])
        self.assertEqual(kinds(base + "It is production-ready.\n", self.dir), ["hype"])
        self.assertEqual(kinds(base + "Battle-tested and powerful.\n", self.dir),
                         ["hype", "hype"])

    def test_numbers_need_a_method_nearby(self):
        base = GOOD + "\n## More\n\n"
        self.assertEqual(kinds(base + "Cuts memory use by 40%.\n", self.dir),
                         ["unmeasured-number"])
        self.assertEqual(kinds(base + "It is 3 times faster.\n", self.dir),
                         ["unmeasured-number"])
        self.assertEqual(kinds(base + "Cuts memory use by 40%.\n\nMeasured with "
                                      "`bench.py` on the sample file.\n", self.dir), [])
        self.assertEqual(kinds(base + "Version 2.0 has 3 options.\n", self.dir), [])

    def test_install_commands(self):
        def claims(line: str) -> int:
            return kinds(GOOD + f"\n```\n{line}\n```\n", self.dir).count("install-claim")
        self.assertEqual(claims("pip install rowcount"), 1)
        self.assertEqual(claims("npm install --save rowcount"), 1)
        self.assertEqual(claims("pip install git+https://example.com/x/rowcount"), 0)
        self.assertEqual(claims("pip install -r requirements.txt"), 0)
        self.assertEqual(claims("pip install -e ."), 0)
        self.assertEqual(claims("pip install ."), 0)
        self.assertEqual(kinds(GOOD + "\nRun `pip install rowcount` first.\n", self.dir),
                         ["install-claim"])

    def test_links(self):
        text = GOOD + ("\n[a](docs/guide.md#part) [b](#usage) [c](mailto:x@example.com) "
                       "[d](nope.md) `[e](code.md)`\n")
        found = [f for f in rc.check(text, self.dir) if f.kind == "dead-link"]
        self.assertEqual(len(found), 1)
        self.assertIn("nope.md", found[0].message)
        self.assertEqual(kinds(text, None), [])        # links not checked without a base

    def test_no_example(self):
        text = "# x\n\nOne tool that does a single thing, described in a sentence.\n"
        self.assertIn("no-example", kinds(text))


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.readme = self.dir / "README.md"
        self.readme.write_text(BAD, encoding="utf-8")

    def test_findings_are_advisory_unless_strict(self):
        before = snapshot(self.dir)
        code, out, _ = run_main(rc, [self.readme])
        self.assertEqual(code, 0)
        self.assertIn(f"{self.readme}:7: hype: 'blazing fast'", out)
        self.assertIn(f"{self.readme}: missing-section: no heading about limits", out)
        self.assertIn("advisory finding(s)", out)
        self.assertEqual(run_main(rc, [self.readme, "--strict"])[0], 1)
        self.assertEqual(before, snapshot(self.dir), "readme_check.py must not write")

    def test_json_and_no_links(self):
        code, out, _ = run_main(rc, [self.readme, "--json", "--no-links"])
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue(data["advisory"])
        got = {f["kind"] for f in data["findings"]}
        self.assertIn("hype", got)
        self.assertNotIn("dead-link", got)

    def test_clean_file_and_missing_file(self):
        clean = self.dir / "clean.md"
        clean.write_text(GOOD, encoding="utf-8")
        code, out, _ = run_main(rc, [clean, "--no-links", "--strict"])
        self.assertEqual((code, out), (0, "no findings\n"))
        self.assertEqual(run_main(rc, [self.dir / "missing.md"])[0], 2)

    def test_this_pack_follows_its_own_advice(self):
        found = rc.check((ROOT / "README.md").read_text(encoding="utf-8"), ROOT)
        self.assertEqual([f for f in found if f.kind != "install-claim"], [])
        notes = rc.check((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), ROOT)
        self.assertEqual([f for f in notes if f.kind in ("hype", "unmeasured-number",
                                                         "dead-link")], [])


if __name__ == "__main__":
    unittest.main()
