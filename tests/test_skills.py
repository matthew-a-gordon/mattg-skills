import re
import unittest

from support import BIN, ROOT

SKILLS = ROOT / "skills"
DOCUMENTS = sorted([*SKILLS.rglob("*.md"), *(ROOT / "docs").glob("*.md"), ROOT / "README.md"])


class Skills(unittest.TestCase):
    def test_each_skill_is_named_for_its_directory(self):
        skills = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(path.parent.name):
                self.assertRegex(path.read_text(), rf"(?m)^name: {path.parent.name}$")

    def test_every_command_a_document_names_exists(self):
        commands = {path.name for path in BIN.iterdir()}
        for path in DOCUMENTS:
            named = set(re.findall(r"(?<![\w./-])(factory-[a-z]+)(?![\w.-])", path.read_text()))
            with self.subTest(path.name):
                self.assertEqual(named - commands, set())

    def test_every_relative_link_resolves(self):
        for path in DOCUMENTS:
            for link in re.findall(r"\]\((?!https?://|#)([^)#]+)", path.read_text()):
                with self.subTest(f"{path.name} -> {link}"):
                    self.assertTrue((path.parent / link).exists())

    def test_every_plugin_path_a_skill_names_exists(self):
        for path in SKILLS.rglob("*.md"):
            for name in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]*\w)", path.read_text()):
                with self.subTest(f"{path.parent.name}: {name}"):
                    self.assertTrue((ROOT / name).exists())

    def test_the_brief_has_placeholders_that_launch_refuses(self):
        self.assertIn("[[FILL", (SKILLS / "implement-spec-run" / "brief.md").read_text())


if __name__ == "__main__":
    unittest.main()
