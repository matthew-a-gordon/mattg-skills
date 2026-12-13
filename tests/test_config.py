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

    def test_the_new_settings_are_type_checked(self):
        gate = '[gate]\ncommands = ["true"]\n'
        self.assertIn("review.every_ticket", self.refusal(gate + '[review]\nevery_ticket = "yes"\n'))
        self.assertIn("sensitive.build_model", self.refusal(gate + "[sensitive]\nbuild_model = 1\n"))
        self.assertIn("stacks.db.mcp_config",
                      self.refusal(gate + '[stacks.db]\nrunning = "true"\nmcp_config = 1\n'))

    def test_broken_toml_is_refused(self):
        self.assertIn("factory.toml", self.refusal("[gate\n"))


class CheckConfig(unittest.TestCase):
    """A repo's first config can be checked before it is on the default branch."""

    def check(self, text):
        run = SpecRun(None)
        self.addCleanup(run.cleanup)
        draft = run.root / "draft.toml"
        draft.write_text(text)
        return run.run("factory-gate", "--check-config", draft)

    def test_a_good_file_passes(self):
        done = self.check('[gate]\ncommands = ["true"]\n')
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_bad_file_is_refused(self):
        done = self.check('[gate]\ncommand = ["true"]\n')
        self.assertEqual(done.returncode, 2)
        self.assertIn("unknown key 'gate.command'", done.stderr)


if __name__ == "__main__":
    unittest.main()
