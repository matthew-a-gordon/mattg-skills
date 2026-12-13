import json
import unittest

from support import SpecRun

CONFIG = """
[gate]
commands = ["echo lint", "test ! -e broken"]

[[gate.when]]
changed = ["db/**"]
commands = ["echo database"]
"""


class Gate(unittest.TestCase):
    def setUp(self):
        self.run_ = SpecRun(CONFIG)
        self.addCleanup(self.run_.cleanup)

    def records(self, worktree):
        sha = self.run_.head(worktree)
        path = self.run_.main / ".git" / "factory" / "gate" / f"{sha}.jsonl"
        if not path.exists():
            return []
        lines = [json.loads(line) for line in path.read_text().splitlines()]
        # The last record of a command is the one that counts.
        return list({line["command"]: line for line in lines}.values())

    def test_it_records_each_command_with_its_exit_code_and_commit(self):
        done = self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        records = self.records(self.run_.worker)
        self.assertEqual([(r["command"], r["exit"]) for r in records],
                         [("echo lint", 0), ("test ! -e broken", 0)])
        self.assertEqual({r["commit"] for r in records}, {self.run_.head(self.run_.worker)})

    def test_it_runs_a_conditional_command_when_the_diff_matches(self):
        self.run_.commit(self.run_.worker, "db/001.sql", "x\n", "feat: db")
        done = self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("echo database", [r["command"] for r in self.records(self.run_.worker)])

    def test_a_failing_command_is_recorded_and_shown(self):
        self.run_.commit(self.run_.worker, "broken", "x\n", "chore: break")
        done = self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.records(self.run_.worker)[-1]["exit"], 1)
        self.assertIn("FAIL", done.stdout)

    def test_it_checks_the_whole_worktree_when_run_from_a_subdirectory(self):
        self.run_.set_config('[gate]\ncommands = ["! git grep -q FORBIDDEN -- ."]\n')
        self.run_.commit(self.run_.worker, "root.txt", "FORBIDDEN\n", "chore: add")
        done = self.run_.run("factory-gate", self.run_.worker / "src", "--base", "feat/spec")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)

    def test_a_later_failing_run_replaces_an_earlier_pass(self):
        flag = self.run_.root / "fail-now"
        self.run_.set_config(
            f'[gate]\ncommands = ["test ! -e \'{flag}\' || {{ echo x > junk; false; }}"]\n')
        self.assertEqual(self.run_.gate(self.run_.worker, "feat/spec").returncode, 0)
        flag.write_text("x")
        self.assertEqual(self.run_.gate(self.run_.worker, "feat/spec").returncode, 1)
        self.assertNotEqual(self.records(self.run_.worker)[-1]["exit"], 0)

    def test_an_interrupted_run_does_not_leave_the_earlier_pass_standing(self):
        flag = self.run_.root / "die-now"
        self.run_.set_config(
            f'[gate]\ncommands = ["test ! -e \'{flag}\' || kill -KILL $PPID"]\n')
        self.run_.gate(self.run_.worker, "feat/spec")
        flag.write_text("x")
        self.run_.gate(self.run_.worker, "feat/spec")
        self.assertIsNone(self.records(self.run_.worker)[-1]["exit"])

    def test_it_refuses_a_dirty_tree(self):
        (self.run_.worker / "stray").write_text("x")
        done = self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual(done.returncode, 2)
        self.assertEqual(self.records(self.run_.worker), [])

    def test_a_command_that_edits_the_tree_records_nothing_for_it(self):
        self.run_.set_config('[gate]\ncommands = ["echo x >> README.md"]\n')
        done = self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertNotIn(0, [r["exit"] for r in self.records(self.run_.worker)])

    def test_origin_head_pointing_at_a_local_branch_is_ignored(self):
        self.run_.commit(self.run_.worker, ".claude/factory.toml",
                         '[gate]\ncommands = ["echo loose"]\n', "chore: loosen")
        self.run_.git(self.run_.worker, "symbolic-ref", "refs/remotes/origin/HEAD",
                      "refs/heads/feat/spec-t2")
        self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual([r["command"] for r in self.records(self.run_.worker)],
                         ["echo lint", "test ! -e broken"])

    def test_the_commands_come_from_the_default_branch_not_the_worktree(self):
        self.run_.commit(self.run_.worker, ".claude/factory.toml",
                         '[gate]\ncommands = ["echo loose"]\n', "chore: loosen")
        self.run_.gate(self.run_.worker, "feat/spec")
        self.assertEqual([r["command"] for r in self.records(self.run_.worker)],
                         ["echo lint", "test ! -e broken"])


if __name__ == "__main__":
    unittest.main()
