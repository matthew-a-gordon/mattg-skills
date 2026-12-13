import json
import unittest

from support import SpecRun

CONFIG = """
[gate]
commands = ["true"]

[worktree]
copy = [".env.local"]
setup = ["touch setup-ran"]
"""


class Launch(unittest.TestCase):
    def setUp(self):
        self.run_ = SpecRun(CONFIG)
        r = self.run_
        self.addCleanup(r.cleanup)
        r.commit(r.main, ".gitignore", ".env.local\nsetup-ran\n", "chore: ignore")
        r.publish_main()
        (r.main / ".env.local").write_text("KEY=1\n")
        self.brief = r.root / "brief.md"
        self.brief.write_text("Ticket 3. Branch is checked out.\nUse `$(not run)` literally.\n")
        self.home = r.root / "home"
        self.dir = self.home / ".herdr" / "worktrees" / "widgets" / "feat-spec-t3"

    def launch(self, *extra, name="ticket-3", branch="feat/spec-t3", env=None):
        return self.run_.run(
            "factory-launch", name, "--branch", branch, "--base", "feat/spec",
            "--model", "sonnet", "--brief", self.brief, *extra,
            env={"HC_TERMINAL_ID": "t1", "SHELL": "/bin/bash",
                 "FACTORY_LAUNCH_POLL_SECONDS": "0.01", "FACTORY_LAUNCH_TIMEOUT_SECONDS": "0.3",
                 **(env or {})})

    def hc_run(self):
        calls = [json.loads(line) for line in self.run_.calls("hc")]
        return next((c for c in calls if c[0] == "run"), None)

    def claude_argv(self):
        argv = self.hc_run()
        return argv[argv.index("claude"):]

    def set_status(self, **get):
        (self.run_.stubs / "hc-get.json").write_text(json.dumps({"address": "t9", **get}))

    def test_it_makes_the_worktree_sets_it_up_and_starts_the_worker(self):
        done = self.launch("--effort", "high", "--prompt", "/mattpocock-skills:implement #3")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        r = self.run_
        self.assertEqual(r.git(self.dir, "branch", "--show-current").strip(), "feat/spec-t3")
        self.assertEqual(r.head(self.dir), r.head(r.integration))
        self.assertEqual((self.dir / ".env.local").read_text(), "KEY=1\n")
        self.assertTrue((self.dir / "setup-ran").exists())

        argv = self.hc_run()
        for flag in ["--bg", "--json", "--no-parent", "--keep"]:
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--name") + 1], "ticket-3")
        self.assertEqual(argv[argv.index("--cwd") + 1], str(self.dir))
        labels = [argv[i + 1].split("=")[0] for i, a in enumerate(argv) if a == "--label"]
        self.assertEqual(labels, ["herdr.space", "herdr.tab"])
        self.assertEqual(argv[argv.index("--") + 1:argv.index("claude")],
                         ["/bin/bash", "-lic", '"$@"; exec "$0" -li', "/bin/bash"])
        self.assertEqual(self.claude_argv(), [
            "claude", "--model", "sonnet", "--effort", "high",
            "--append-system-prompt", self.brief.read_text(),
            "/mattpocock-skills:implement #3"])
        out = json.loads(done.stdout.splitlines()[-1])
        self.assertEqual((out["address"], out["dir"]), ("t9", str(self.dir)))

    def test_with_no_prompt_the_brief_is_the_launch_prompt(self):
        self.assertEqual(self.launch().returncode, 0)
        self.assertEqual(self.claude_argv(), ["claude", "--model", "sonnet", self.brief.read_text()])

    def test_it_passes_the_worker_settings_file_when_there_is_one(self):
        settings = self.home / ".claude" / "worker-settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text("{}")
        self.launch()
        argv = self.claude_argv()
        self.assertEqual(argv[argv.index("--settings") + 1], str(settings))

    def test_it_reads_the_worktree_directory_from_the_app_settings(self):
        settings = self.home / ".config" / "herdr-app" / "settings.json"
        settings.parent.mkdir(parents=True)
        elsewhere = self.run_.root / "elsewhere"
        settings.write_text(json.dumps({"worktrees": {"directory": str(elsewhere)}}))
        self.launch()
        self.assertTrue((elsewhere / "widgets" / "feat-spec-t3").is_dir())

    def test_a_worker_at_a_prompt_is_reported_for_a_person(self):
        self.set_status(state="live", status={"state": "blocked", "kind": "permission",
                                              "msg": "trust this folder"})
        done = self.launch()
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("trust this folder", done.stderr)
        self.assertIn('"address": "t9"', done.stdout)

    def test_a_worker_that_never_reports_is_not_called_started(self):
        self.set_status(state="live", status=None)
        self.assertEqual(self.launch().returncode, 6)

    def test_a_worker_that_exits_is_a_failure(self):
        self.set_status(state="finished", status=None, exit_code=1)
        self.assertEqual(self.launch().returncode, 5)

    def test_a_failed_setup_starts_no_worker(self):
        self.run_.set_config('[gate]\ncommands=["true"]\n[worktree]\nsetup=["false"]\n')
        done = self.launch()
        self.assertEqual(done.returncode, 4, done.stdout + done.stderr)
        self.assertIsNone(self.hc_run())

    def test_a_relaunch_reuses_the_worktree(self):
        self.set_status(state="finished", status=None)
        self.launch()
        (self.run_.stubs / "hc-get.json").unlink()
        done = self.launch()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_a_worktree_with_a_busy_worker_is_not_given_a_second_one(self):
        self.launch()
        (self.run_.stubs / "hc.calls").unlink()
        for status in ["working", "blocked"]:
            with self.subTest(status):
                (self.run_.stubs / "hc-ls.json").write_text(json.dumps(
                    [{"name": "ticket-3", "cwd": str(self.dir), "state": "live", "status": status}]))
                done = self.launch(name="review-3")
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                self.assertIsNone(self.hc_run())

    def test_a_settled_worker_does_not_hold_its_worktree(self):
        self.launch()
        (self.run_.stubs / "hc-ls.json").write_text(json.dumps(
            [{"name": "ticket-3", "cwd": str(self.dir), "state": "live", "status": "done"}]))
        done = self.launch(name="review-3")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_refusals_before_anything_is_created(self):
        unfilled = self.run_.root / "unfilled.md"
        unfilled.write_text("Ticket [[FILL: number]].\n")
        cases = {
            "outside Herdr": dict(env={"HC_TERMINAL_ID": ""}),
            "a name shaped like an address": dict(name="t12"),
            "a name with capitals": dict(name="Ticket-3"),
            "an unfilled brief": dict(extra=["--brief", unfilled]),
        }
        for label, case in cases.items():
            with self.subTest(label):
                done = self.launch(*case.pop("extra", []), **case)
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                self.assertIsNone(self.hc_run())
                self.assertFalse(self.dir.exists())

    def add_stack(self, mcp_config=True):
        r = self.run_
        line = 'mcp_config = ".claude/mcp-db.json"\n' if mcp_config else ""
        r.set_config(CONFIG + '\n[stacks.db]\nrunning = "true"\n' + line)
        r.commit(r.main, ".claude/mcp-db.json", '{"mcpServers": {"db": {"command": "db-mcp"}}}',
                 "chore: servers")
        r.publish_main()

    def test_a_stack_worker_gets_only_the_servers_the_stack_names(self):
        self.add_stack()
        done = self.launch("--stack", "db", "--prompt", "go")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        argv = self.claude_argv()
        at = argv.index("--mcp-config")
        self.assertIn("db-mcp", argv[at + 1])
        # --mcp-config takes several values, so a flag has to end it before the prompt.
        self.assertEqual(argv[at + 2], "--strict-mcp-config")

    def test_a_stack_with_no_server_list_leaves_the_servers_alone(self):
        self.add_stack(mcp_config=False)
        self.assertEqual(self.launch("--stack", "db").returncode, 0)
        self.assertNotIn("--strict-mcp-config", self.claude_argv())

    def test_an_unknown_stack_or_a_missing_server_file_starts_nothing(self):
        self.assertEqual(self.launch("--stack", "nope").returncode, 2)
        self.run_.set_config(CONFIG + '\n[stacks.db]\nrunning = "true"\nmcp_config = "gone.json"\n')
        done = self.launch("--stack", "db")
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIsNone(self.hc_run())

    def test_a_live_terminal_with_the_same_name_is_refused(self):
        (self.run_.stubs / "hc-ls.json").write_text(json.dumps([{"name": "ticket-3"}]))
        self.assertEqual(self.launch().returncode, 2)


if __name__ == "__main__":
    unittest.main()
