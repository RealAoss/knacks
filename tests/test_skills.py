"""Checks on the pack itself: SKILL.md front matter, links, script --help."""
import re
import subprocess
import sys
import unittest

from _util import ROOT, SKILLS

# Skills with a tested helper script under scripts/.
SCRIPTED = {"amounts-in-words", "blind-eval", "hidden-unicode-check", "honest-readme",
            "record-dedupe", "redact-before-sharing", "release-leak-check", "rtl-docs",
            "spreadsheet-safe-csv", "subagent-brief"}
# Instruction-only skills (formerly separate repositories): SKILL.md plus a
# worked example in references/example.md, no scripts.
INSTRUCTION_ONLY = {"acceptance-criteria", "alt-text-context-editor", "arabic-ui-review",
                    "bug-report-distiller", "consent-copy-review",
                    "dataset-dictionary-drafter", "faq-from-tickets", "form-error-copy",
                    "interview-evidence-coder", "meeting-to-actions",
                    "policy-change-brief", "quote-comparison", "release-note-editor",
                    "research-claim-audit", "study-from-notes", "support-handoff",
                    "translation-glossary-builder"}
EXPECTED = SCRIPTED | INSTRUCTION_ONLY
# Every description says when to use the skill. The instruction-only skills
# all say "Use when"; the scripted skills say "Use whenever" or "Use before
# ... and whenever".
TRIGGER = re.compile(r"\bUse (?:when|whenever|before)\b")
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

    def test_the_27_skills_exist(self):
        self.assertEqual(len(SCRIPTED), 10)
        self.assertEqual(len(INSTRUCTION_ONLY), 17)
        self.assertEqual(SCRIPTED & INSTRUCTION_ONLY, set())
        self.assertEqual({p.name for p in self.skill_dirs()}, EXPECTED)
        self.assertEqual(len(EXPECTED), 27)

    def test_instruction_only_skills_have_their_example_and_no_scripts(self):
        for name in sorted(INSTRUCTION_ONLY):
            with self.subTest(skill=name):
                folder = SKILLS / name
                files = {p.relative_to(folder).as_posix()
                         for p in folder.rglob("*") if p.is_file()}
                self.assertEqual(files, {"SKILL.md", "references/example.md"})
                example = (folder / "references" / "example.md").read_text(
                    encoding="utf-8")
                self.assertTrue(example.startswith("# Worked example\n"))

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
                self.assertLessEqual(len(description), 1024)
                self.assertRegex(description, TRIGGER, "say when to use the skill")
                if folder.name in INSTRUCTION_ONLY:
                    self.assertIn("Use when", description)
                # keep the value a valid one-line plain YAML scalar
                self.assertNotIn(": ", description)
                self.assertNotIn(" #", description)
                self.assertNotRegex(description, r"^[\"'>|&*!%@`\[{]")
                self.assertTrue(body.strip())
                self.assertLessEqual(len(body.splitlines()), MAX_BODY_LINES)

    def test_referenced_files_exist_and_nothing_is_orphaned(self):
        for folder in (SKILLS / name for name in sorted(SCRIPTED)):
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
        self.assertEqual({s.parent.parent.name for s in scripts}, SCRIPTED)
        self.assertEqual(len(scripts), len(SCRIPTED))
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
