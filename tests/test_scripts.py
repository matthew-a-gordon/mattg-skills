import unittest

from support import BIN, ROOT


class Scripts(unittest.TestCase):
    def test_every_script_says_why_it_is_a_script(self):
        scripts = list(BIN.iterdir()) + list((ROOT / ".github").glob("*.py"))
        self.assertTrue(scripts)
        for path in scripts:
            with self.subTest(path.name):
                head = path.read_text().split('"""')
                self.assertGreater(len(head), 2, "no docstring")
                self.assertIn("Why a script:", head[1])

    def test_every_command_is_executable_and_prefixed(self):
        for path in BIN.iterdir():
            with self.subTest(path.name):
                self.assertTrue(path.name.startswith("factory-"))
                self.assertTrue(path.stat().st_mode & 0o111, "not executable")

    def test_the_docs_cover_every_command(self):
        text = (ROOT / "docs" / "scripts.md").read_text()
        for path in BIN.iterdir():
            with self.subTest(path.name):
                self.assertIn(f"`{path.name}`", text)


if __name__ == "__main__":
    unittest.main()
