import subprocess
import sys
import unittest

from support import BIN, SpecRun

CONFIG = """
[gate]
commands = ["true"]

[stacks.test]
running = "cat '{flag}' 2>/dev/null || true"
down = "make test-down"
"""


class Stack(unittest.TestCase):
    def setUp(self):
        self.run_ = SpecRun()
        self.addCleanup(self.run_.cleanup)
        self.flag = self.run_.root / "containers"
        self.run_.set_config(CONFIG.format(flag=self.flag))

    def stack(self, *args):
        return self.run_.run("factory-stack", *args, env={"FACTORY_STACK_POLL_SECONDS": "0.05"})

    def test_the_first_to_join_is_granted_and_the_queue_is_in_order(self):
        self.assertIn("#1", self.stack("join", "a").stdout)
        self.assertIn("#2", self.stack("join", "b").stdout)
        self.assertIn("#1", self.stack("join", "a").stdout)
        done = self.stack("wait", "a")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("granted", done.stdout)

    def test_only_the_holder_releases(self):
        self.stack("join", "a")
        self.stack("join", "b")
        self.assertEqual(self.stack("release", "b").returncode, 1)
        self.assertEqual(self.stack("release", "a").returncode, 0)
        self.assertIn("granted", self.stack("wait", "b").stdout)

    def test_release_refuses_while_the_stack_is_up(self):
        self.stack("join", "a")
        self.flag.write_text("web-1\n")
        done = self.stack("release", "a")
        self.assertEqual(done.returncode, 1)
        self.assertIn("make test-down", done.stderr)

    def test_a_waiter_holds_back_until_the_holder_releases_and_the_stack_is_down(self):
        self.stack("join", "a")
        waiter = subprocess.Popen(
            [sys.executable, str(BIN / "factory-stack"), "wait", "b"], cwd=self.run_.main,
            env={**self.run_.env, "FACTORY_STACK_POLL_SECONDS": "0.05"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(waiter.kill)
        with self.assertRaises(subprocess.TimeoutExpired):
            waiter.wait(timeout=0.5)
        self.assertEqual(self.stack("release", "a").returncode, 0)
        out, err = waiter.communicate(timeout=10)
        self.assertEqual(waiter.returncode, 0, err)
        self.assertIn("granted: b", out)

    def test_an_unknown_state_is_never_read_as_down(self):
        self.run_.set_config('[gate]\ncommands=["true"]\n[stacks.test]\nrunning = "false"\n')
        self.stack("join", "a")
        self.assertEqual(self.stack("release", "a").returncode, 1)

    def test_drop_removes_a_dead_holder(self):
        self.stack("join", "a")
        self.stack("join", "b")
        self.stack("drop", "a")
        self.assertIn("1. b", self.stack("status").stdout)

    def test_clones_with_different_url_forms_share_one_queue(self):
        r = self.run_
        for url, name in [("https://github.com/acme/widgets.git", "a"),
                          ("git@github.com:acme/widgets.git", "b"),
                          ("ssh://git@GitHub.com/acme/widgets/", "c")]:
            r.git(r.main, "remote", "set-url", "origin", url)
            self.stack("join", name)
        self.assertIn("3. c", self.stack("status").stdout)

    def test_an_unknown_stack_is_a_usage_error(self):
        self.assertEqual(self.stack("-s", "prod", "join", "a").returncode, 2)


if __name__ == "__main__":
    unittest.main()
