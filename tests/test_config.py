import unittest

from support import SpecRun


class Config(unittest.TestCase):
    def refusal(self, config):
        run = SpecRun(config)
        self.addCleanup(run.cleanup)
        done = run.gate(run.worker, "feat/spec")
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        return done.stderr

    def test_a_missing_file_names_the_ref(self):
        self.assertIn("no .claude/factory.toml on origin/main", self.refusal(None))

    def test_a_misspelled_table_is_refused(self):
        self.assertIn("unknown key 'sensitve'",
                      self.refusal('[gate]\ncommands = ["true"]\n[sensitve]\npaths = []\n'))

    def test_a_misspelled_key_is_refused(self):
        self.assertIn("unknown key 'sensitive.path'",
                      self.refusal('[gate]\ncommands = ["true"]\n[sensitive]\npath = []\n'))

    def test_a_gate_with_no_commands_is_refused(self):
        self.assertIn("gate.commands", self.refusal("[gate]\ncommands = []\n"))

    def test_a_wrong_type_is_refused(self):
        self.assertIn("gate.commands", self.refusal('[gate]\ncommands = "true"\n'))

    def test_a_bad_pattern_is_refused(self):
        self.assertIn("sensitive.path_patterns",
                      self.refusal('[gate]\ncommands = ["true"]\n[sensitive]\npath_patterns = ["("]\n'))

    def test_broken_toml_is_refused(self):
        self.assertIn("factory.toml", self.refusal("[gate\n"))


if __name__ == "__main__":
    unittest.main()
