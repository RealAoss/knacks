"""Checks on the pack itself: SKILL.md front matter, links, script --help."""
import re
import subprocess
import sys
import unittest

from _util import ROOT, SKILLS

EXPECTED = {"amounts-in-words", "blind-eval", "hidden-unicode-check", "honest-readme",
            "record-dedupe", "redact-before-sharing", "release-leak-check", "rtl-docs",
            "spreadsheet-safe-csv", "subagent-brief"}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LOCAL_REF = re.compile(r"\b((?:references|scripts)/[A-Za-z0-9_.\-]+\.(?:md|py))\b")
MAX_BODY_LINES = 300


def front_matter(text: str) -> tuple[dict[str, str], str]:
    """Parse the simple `key: value` front matter this pack uses."""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with a --- line")
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        raise ValueError("front matter is not closed with a --- line")
    fields = {}
    for line in head.splitlines():
        key, colon, value = line.partition(":")
        if not colon or not key.strip() or line[0].isspace():
            raise ValueError(f"front matter line is not 'key: value': {line!r}")
        fields[key.strip()] = value.strip()
    return fields, body


class SkillLayout(unittest.TestCase):
    def skill_dirs(self):
        return sorted(p for p in SKILLS.iterdir() if p.is_dir())

    def test_the_ten_skills_exist(self):
        self.assertEqual({p.name for p in self.skill_dirs()}, EXPECTED)

    def test_front_matter(self):
        for folder in self.skill_dirs():
            with self.subTest(skill=folder.name):
                text = (folder / "SKILL.md").read_text(encoding="utf-8")
                fields, body = front_matter(text)
                self.assertEqual(fields.get("name"), folder.name)
                self.assertRegex(fields["name"], NAME)
                self.assertLessEqual(len(fields["name"]), 64)
                description = fields.get("description", "")
                self.assertGreater(len(description), 80, "description too thin")
                self.assertLess(len(description), 1024)
                self.assertIn("Use ", description, "say when to use the skill")
                # keep the value a valid one-line plain YAML scalar
                self.assertNotIn(": ", description)
                self.assertNotIn(" #", description)
                self.assertNotRegex(description, r"^[\"'>|&*!%@`\[{]")
                self.assertTrue(body.strip())
                self.assertLessEqual(len(body.splitlines()), MAX_BODY_LINES)

    def test_referenced_files_exist_and_nothing_is_orphaned(self):
        for folder in self.skill_dirs():
            with self.subTest(skill=folder.name):
                text = (folder / "SKILL.md").read_text(encoding="utf-8")
                mentioned = set(LOCAL_REF.findall(text))
                self.assertTrue(any(m.startswith("scripts/") for m in mentioned))
                for rel in mentioned:
                    self.assertTrue((folder / rel).is_file(), f"missing {rel}")
                present = {p.relative_to(folder).as_posix()
                           for sub in ("references", "scripts")
                           for p in (folder / sub).glob("*") if p.is_file()}
                self.assertEqual(present - mentioned, set(),
                                 "files not mentioned in SKILL.md")
                for ref in (folder / "references").glob("*.md"):
                    for rel in LOCAL_REF.findall(ref.read_text(encoding="utf-8")):
                        self.assertTrue((folder / rel).is_file(),
                                        f"{ref.name} points to missing {rel}")

    def test_scripts_have_help_and_use_only_the_standard_library(self):
        allowed = set(sys.stdlib_module_names)
        scripts = sorted(SKILLS.glob("*/scripts/*.py"))
        self.assertEqual(len(scripts), len(EXPECTED))
        for script in scripts:
            with self.subTest(script=script.name):
                done = subprocess.run([sys.executable, "-B", str(script), "--help"],
                                      capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("usage:", done.stdout)
                source = script.read_text(encoding="utf-8")
                imports = re.findall(r"^(?:from|import)\s+([A-Za-z_]\w*)", source,
                                     flags=re.MULTILINE)
                self.assertEqual(set(imports) - allowed, set())
                for banned in ("rmtree", "os.remove", "unlink(", "os.rmdir",
                               "shutil.move"):
                    self.assertNotIn(banned, source)

    def test_top_level_files(self):
        for name in ("README.md", "LICENSE", "CONTRIBUTING.md", "CHANGELOG.md",
                     ".gitignore", ".github/workflows/ci.yml"):
            self.assertTrue((ROOT / name).is_file(), name)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for skill in EXPECTED:
            self.assertIn(skill, readme)
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
