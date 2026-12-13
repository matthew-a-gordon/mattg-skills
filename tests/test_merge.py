import unittest

from support import CONFIG, GOOD_NOTES, HASH, SpecRun, comment


class Case(unittest.TestCase):
    config = CONFIG

    def setUp(self):
        self.run_ = SpecRun(self.config)
        self.addCleanup(self.run_.cleanup)

    def merge(self, issue="7", *extra, gate=True):
        r = self.run_
        if gate:
            r.gate(r.worker, "feat/spec")
        return r.run("factory-merge", r.integration, r.worker, issue, "--model", "sonnet", *extra)


class LocalIntegration(Case):
    def test_it_fast_forwards_to_the_verified_commit_and_records_it(self):
        r = self.run_
        commit = r.head(r.worker)
        done = self.merge("7", "--stack", "0m", "--total", "41m")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(r.head(r.integration), commit)
        self.assertEqual(r.calls("git-remote"), [])
        self.assertEqual(
            r.ledger(),
            "issue\tbranch\tcommit\tmodel\tstack\ttotal\tfollowups\tevidence\treview\n"
            f"7\tfeat/spec-t2\t{commit}\tsonnet\t0m\t41m\tno\t-\t-\n",
        )

    def assert_refused(self, done, code, before):
        r = self.run_
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.assertEqual(r.head(r.integration), before)
        self.assertIsNone(r.ledger())

    def test_a_failed_check_moves_nothing(self):
        self.run_.set_comments()
        before = self.run_.head(self.run_.integration)
        done = self.merge()
        self.assertRegex(done.stdout, "(?m)^FAIL issue 7 has no comment")
        self.assert_refused(done, 1, before)

    def test_a_worker_that_commits_during_the_checks_is_refused(self):
        r = self.run_
        r.on_first_gh_call(
            f"cd {r.worker} && echo late > late.ts && git add -A && git commit -q -m 'feat: late'")
        before = r.head(r.integration)
        done = self.merge()
        self.assertIn("moved while it was checked", done.stderr)
        self.assert_refused(done, 3, before)

    def test_a_branch_that_no_longer_fast_forwards_is_refused(self):
        r = self.run_
        r.on_first_gh_call(
            f"cd {r.integration} && echo o > other.ts && git add -A && git commit -q -m 'feat: other'")
        done = self.merge()
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("does not fast-forward", done.stderr)
        self.assertIsNone(r.ledger())

    def test_a_dirty_integration_worktree_is_refused(self):
        (self.run_.integration / "stray.ts").write_text("x\n")
        before = self.run_.head(self.run_.integration)
        self.assert_refused(self.merge(), 4, before)

    def test_a_detached_integration_worktree_is_refused(self):
        self.run_.git(self.run_.integration, "switch", "-q", "--detach")
        before = self.run_.head(self.run_.integration)
        self.assert_refused(self.merge(), 4, before)

    def test_it_never_lands_on_the_default_branch(self):
        r = self.run_
        before = r.head(r.main)
        done = r.run("factory-merge", r.main, r.worker, "7", "--model", "sonnet")
        self.assertEqual(done.returncode, 4)
        self.assertEqual(r.head(r.main), before)

    def test_a_missing_worker_worktree_is_a_usage_error(self):
        r = self.run_
        done = r.run("factory-merge", r.integration, r.root / "gone", "7", "--model", "sonnet")
        self.assertEqual(done.returncode, 2)

    def test_a_worker_with_no_ticket_lands(self):
        self.run_.set_comments()
        done = self.merge("-")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertRegex(self.run_.ledger(), "(?m)^-\tfeat/spec-t2\t")

    def test_the_ledger_records_followups_evidence_and_review(self):
        r = self.run_
        url = f"https://github.com/acme/widgets/issues/7{HASH}issuecomment-"
        r.set_labels("has-followups")
        r.set_comments(comment(GOOD_NOTES, url=url + "9"))
        done = self.merge("7", "--review", url + "10")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(r.ledger().splitlines()[-1].split("\t")[-3:], ["yes", url + "9", url + "10"])


class PushedIntegration(Case):
    config = CONFIG + "\n[integration]\npush = true\n"

    def test_it_pushes_the_integration_branch(self):
        r = self.run_
        remote = r.add_remote()
        commit = r.head(r.worker)
        done = self.merge()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(r.git(remote, "rev-parse", "feat/spec").strip(), commit)

    def test_a_failed_push_puts_the_branch_back(self):
        r = self.run_
        remote = r.add_remote()
        hook = remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        before = r.head(r.integration)
        done = self.merge()
        self.assertEqual(done.returncode, 5, done.stdout + done.stderr)
        self.assertEqual(r.head(r.integration), before)
        self.assertIsNone(r.ledger())

    def test_unpushed_commits_on_the_integration_branch_are_refused(self):
        r = self.run_
        r.add_remote()
        r.commit(r.integration, "src/notes/local.ts", "x\n", "feat: unverified")
        done = self.merge()
        self.assertEqual(done.returncode, 4, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
