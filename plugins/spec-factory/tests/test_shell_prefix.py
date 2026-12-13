"""`[shell] prefix` puts every configured command inside the repo's own tool environment."""

import subprocess
import sys
import unittest

from support import BIN, SpecRun

# `env NAME=value` changes the environment of what it runs, as a tool manager's `exec` does.
PREFIX = """
[shell]
prefix = ["env", "TOOLENV=on"]
"""
IN_ENV = 'test "$TOOLENV" = on'


class Case(unittest.TestCase):
    def repo(self, config):
        run = SpecRun(config)
        self.addCleanup(run.cleanup)
        return run


class Gate(Case):
    def test_the_gate_runs_every_part_of_a_compound_command_in_the_environment(self):
        command = f"if true; then cd src && {IN_ENV}; fi"
        run = self.repo(f"[gate]\ncommands = ['{command}']\n" + PREFIX)
        done = run.gate(run.worker, "feat/spec")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        # The record names the configured command alone, which is what factory-verify looks up.
        self.assertIn(f"PASS `{command}`", done.stdout)


class Setup(Case):
    def test_worktree_setup_runs_in_the_environment(self):
        run = self.repo(f"[gate]\ncommands = [\"true\"]\n[worktree]\nsetup = ['{IN_ENV}']\n" + PREFIX)
        brief = run.root / "brief.md"
        brief.write_text("Ticket 3.\n")
        done = run.run("factory-launch", "ticket-3", "--branch", "feat/spec-t3", "--base",
                       "feat/spec", "--model", "sonnet", "--brief", brief,
                       env={"HC_TERMINAL_ID": "t1", "SHELL": "/bin/bash",
                            "FACTORY_LAUNCH_POLL_SECONDS": "0.01"})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class Verify(Case):
    def test_a_verify_check_runs_in_the_environment(self):
        run = self.repo(f"[gate]\ncommands = [\"true\"]\n[verify]\ncommands = ['{IN_ENV}']\n" + PREFIX)
        done = run.run("factory-verify", run.worker, "7", "--base", "feat/spec")
        self.assertIn(f"PASS repo check `{IN_ENV}`", done.stdout, done.stderr)


class Stacks(Case):
    def test_a_prefix_that_fails_leaves_the_stack_unknown_and_shows_its_error(self):
        run = self.repo('[gate]\ncommands = ["true"]\n[stacks.test]\nrunning = "true"\n'
                        '[shell]\nprefix = ["sh", "-c", "echo config is not trusted >&2; exit 1", "x"]\n')
        run.run("factory-stack", "join", "a")
        done = run.run("factory-stack", "release", "a")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("config is not trusted", done.stderr)

    def test_the_running_probe_runs_in_the_environment(self):
        run = self.repo(f"[gate]\ncommands = [\"true\"]\n[stacks.test]\nrunning = 'echo \"tool-env=$TOOLENV\"'\n"
                        + PREFIX)
        done = run.run("factory-stack", "status")
        self.assertIn("tool-env=on", done.stdout, done.stderr)


MISSING = """
[shell]
prefix = ["no-such-tool", "exec", "--"]
"""


class MissingPrefixProgram(Case):
    """It stops with a message, and a stack it cannot probe is never read as down."""

    def assert_stops(self, done, status):
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        self.assertIn("cannot run `no-such-tool`", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_the_gate_stops_and_records_no_pass(self):
        run = self.repo('[gate]\ncommands = ["true"]\n' + MISSING)
        self.assert_stops(run.gate(run.worker, "feat/spec"), 2)
        done = run.run("factory-verify", run.worker, "7", "--base", "feat/spec")
        self.assertIn("FAIL no passing gate record for `true`", done.stdout)

    def test_setup_stops_the_launch_before_a_worker_starts(self):
        run = self.repo('[gate]\ncommands = ["true"]\n[worktree]\nsetup = ["true"]\n' + MISSING)
        brief = run.root / "brief.md"
        brief.write_text("Ticket 3.\n")
        done = run.run("factory-launch", "ticket-3", "--branch", "feat/spec-t3", "--base",
                       "feat/spec", "--model", "sonnet", "--brief", brief,
                       env={"HC_TERMINAL_ID": "t1"})
        self.assert_stops(done, 4)
        self.assertNotIn('"run"', " ".join(run.calls("hc")))

    def test_verify_stops(self):
        run = self.repo('[gate]\ncommands = ["true"]\n[verify]\ncommands = ["true"]\n' + MISSING)
        self.assert_stops(run.run("factory-verify", run.worker, "7", "--base", "feat/spec"), 2)

    def test_a_stack_is_not_released_and_the_reason_is_shown(self):
        run = self.repo('[gate]\ncommands = ["true"]\n[stacks.test]\nrunning = "true"\n' + MISSING)
        run.run("factory-stack", "join", "a")
        done = run.run("factory-stack", "release", "a")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("cannot tell whether the test stack is down", done.stderr)
        self.assertIn("cannot run `no-such-tool`", done.stderr)
        self.assertIn("1. a", run.run("factory-stack", "status").stdout)

    def test_a_waiter_shows_the_reason_once_and_is_not_granted(self):
        run = self.repo('[gate]\ncommands = ["true"]\n[stacks.test]\nrunning = "true"\n' + MISSING)
        waiter = subprocess.Popen(
            [sys.executable, str(BIN / "factory-stack"), "wait", "a"], cwd=run.main,
            env={**run.env, "FACTORY_STACK_POLL_SECONDS": "0.02"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(waiter.kill)
        with self.assertRaises(subprocess.TimeoutExpired):
            waiter.wait(timeout=1)
        waiter.kill()
        out, err = waiter.communicate(timeout=10)
        self.assertNotIn("granted", out)
        self.assertEqual(err.count("cannot run `no-such-tool`"), 1, err)


if __name__ == "__main__":
    unittest.main()
