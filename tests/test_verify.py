import unittest

from support import (BEFORE_FIRST_COMMIT, CLOSES_7, CONFIG, GOOD_NOTES, HASH, SpecRun, comment)


class Case(unittest.TestCase):
    config = CONFIG

    def setUp(self):
        self.run_ = SpecRun(self.config)
        self.addCleanup(self.run_.cleanup)

    def verify(self, *extra, model="sonnet", gate=True):
        r = self.run_
        if gate:
            r.gate(r.worker, "feat/spec")
        args = [r.worker, "7", "--base", "feat/spec"] + (["--model", model] if model else [])
        return r.run("factory-verify", *args, *extra)

    def assert_fails(self, done, text):
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertRegex(done.stdout, f"(?m)^FAIL {text}")

    def assert_passes(self, done):
        self.assertNotIn("FAIL", done.stdout)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class SpecWorker(Case):
    def test_a_finished_worker_passes(self):
        done = self.verify()
        self.assert_passes(done)
        self.assertEqual(self.run_.calls("gh"), ["issue view 7 --json comments,labels"])

    def test_uncommitted_changes_fail(self):
        for name, content in [("stray.ts", "x\n"), ("src/notes/second.ts", "x\n")]:
            with self.subTest(name):
                self.run_.gate(self.run_.worker, "feat/spec")
                (self.run_.worker / name).write_text(content)
                self.assert_fails(self.verify(gate=False), "tree has uncommitted changes")
                self.run_.git(self.run_.worker, "checkout", "--", ".")
                self.run_.git(self.run_.worker, "clean", "-qfd")

    def test_a_branch_behind_the_integration_tip_fails(self):
        self.run_.commit(self.run_.integration, "src/notes/third.ts", "x\n", "feat: three")
        self.assert_fails(self.verify(), "branch does not contain the tip of feat/spec")

    def test_a_closing_keyword_in_the_workers_own_commit_fails(self):
        for trailer in [f"Closes {HASH}7", f"fixes {HASH}7", f"Resolved: {HASH}7", "Closes GH-7",
                        f"Fixes acme/widgets{HASH}7",
                        "Closes https://github.com/acme/widgets/issues/7"]:
            with self.subTest(trailer):
                self.run_.commit(self.run_.worker, "src/notes/second.ts", f"// {trailer}\n",
                                 f"fix: tweak\n\n{trailer}")
                self.assert_fails(self.verify(), "a commit message closes an issue")
                self.run_.git(self.run_.worker, "reset", "-q", "--hard", "HEAD~1")

    def test_a_closing_keyword_already_on_the_integration_branch_is_not_the_workers(self):
        self.run_.commit(self.run_.integration, "src/notes/third.ts", "x\n",
                         f"feat: three\n\nCloses {HASH}3")
        self.run_.git(self.run_.worker, "merge", "-q", "--no-edit", "feat/spec")
        self.assert_passes(self.verify())


EVERY_TICKET = CONFIG + """
[review]
every_ticket = true
"""


class Evidence(Case):
    config = EVERY_TICKET

    def test_no_comment_since_the_first_commit_fails(self):
        for comments in [[], [comment(GOOD_NOTES, at=BEFORE_FIRST_COMMIT)],
                         [comment(GOOD_NOTES, mine=False)]]:
            with self.subTest(comments=comments):
                self.run_.set_comments(*comments)
                self.assert_fails(self.verify(), "issue 7 has no comment from this gh account")

    def test_notes_without_a_code_review_fail(self):
        self.run_.set_comments(comment("Mutation-result: red"))
        self.assert_fails(self.verify(), "the notes have no 'Code-review:' line")

    def test_before_the_review_only_the_code_review_line_is_missing(self):
        self.run_.set_comments(comment("Mutation-result: red"))
        done = self.verify()
        self.assertEqual([line for line in done.stdout.splitlines() if line.startswith("FAIL")],
                         ["FAIL the notes have no 'Code-review:' line with a result"])

    def test_prose_about_a_review_or_a_failure_is_not_a_result(self):
        self.run_.set_comments(comment(
            "Code review: not run. Mutation: dropped the guard. No test failed, 0 failed."))
        self.assert_fails(self.verify(), "the notes have no 'Code-review:' line")
        self.assert_fails(self.verify(), "the notes have no 'Mutation-result: red' line")

    def test_a_review_that_was_skipped_fails(self):
        self.run_.set_comments(comment("Code-review: not run\nMutation-result: red"))
        self.assert_fails(self.verify(), "the notes have no 'Code-review:' line")

    def test_a_surviving_mutation_fails_until_a_later_result_is_red(self):
        survived = comment("Code-review: clean\nMutation-result: survived")
        self.run_.set_comments(survived)
        self.assert_fails(self.verify(), "the notes have no 'Mutation-result: red' line")
        self.run_.set_comments(survived, comment("**Mutation-result:** red"))
        self.assert_passes(self.verify())

    def test_evidence_may_span_two_comments(self):
        self.run_.set_comments(comment("- Code-review: no findings."),
                               comment("- Mutation-result: red, the guard test."))
        self.assert_passes(self.verify())

    def test_the_followups_label_is_a_note(self):
        self.run_.set_labels("p3", "has-followups")
        done = self.verify()
        self.assert_passes(done)
        self.assertRegex(done.stdout, "(?m)^NOTE issue 7 carries has-followups")

    def test_a_worker_with_no_ticket_skips_the_issue(self):
        self.run_.set_comments()
        r = self.run_
        r.gate(r.worker, "feat/spec")
        done = r.run("factory-verify", r.worker, "-", "--base", "feat/spec", "--model", "sonnet")
        self.assert_passes(done)
        self.assertEqual(r.calls("gh"), [])


class ReviewByRisk(Case):
    config = CONFIG + """
[sensitive]
paths = ["db/**"]
"""
    MISSING = "the notes have no 'Code-review:' line"

    def setUp(self):
        super().setUp()
        self.run_.set_comments(comment("Mutation-result: red"))

    def touch(self, path):
        self.run_.commit(self.run_.worker, path, "x\n", "feat: touch")

    def test_a_routine_ticket_in_a_spec_run_needs_no_review_of_its_own(self):
        done = self.verify()
        self.assert_passes(done)
        self.assertRegex(done.stdout, "(?m)^NOTE no review of its own")

    def test_a_sensitive_ticket_needs_one_even_when_it_was_built_on_the_sensitive_model(self):
        self.touch("db/001.sql")
        self.assert_fails(self.verify(model="opus"), self.MISSING)
        self.run_.set_comments(comment("Code-review: clean\nMutation-result: red"))
        self.assert_passes(self.verify(model="opus"))

    def test_a_ticket_with_its_own_pr_needs_one_unless_it_is_called_routine(self):
        r = self.run_
        r.gate(r.ticket)
        ticket = ["factory-verify", r.ticket, "7", "--model", "sonnet"]
        self.assert_fails(r.run(*ticket), self.MISSING)
        self.assert_passes(r.run(*ticket, "--routine"))

    def test_calling_a_sensitive_ticket_routine_changes_nothing(self):
        r = self.run_
        r.commit(r.ticket, "db/001.sql", "x\n", "feat: touch")
        r.set_pr(body=f"{CLOSES_7}\n", head=r.head(r.ticket))
        r.gate(r.ticket)
        done = r.run("factory-verify", r.ticket, "7", "--model", "opus", "--routine")
        self.assert_fails(done, self.MISSING)


class EveryTicketInTheBacklog(Case):
    config = CONFIG + "\n[review]\nevery_ticket = true\n"

    def test_a_routine_ticket_still_needs_no_review(self):
        r = self.run_
        r.set_comments(comment("Mutation-result: red"))
        r.gate(r.ticket)
        done = r.run("factory-verify", r.ticket, "7", "--model", "sonnet", "--routine")
        self.assert_passes(done)


class StackServerList(Case):
    config = CONFIG + """
[stacks.db]
running = "true"
mcp_config = "tools/servers.json"
"""

    def test_a_change_to_it_is_sensitive(self):
        self.run_.commit(self.run_.worker, "tools/servers.json", "{}\n", "feat: servers")
        self.assert_fails(self.verify(), "the diff is sensitive and the worker ran on 'sonnet'")


class RepoEvidence(Case):
    config = CONFIG + """
[[evidence]]
comment_must_include = "lane"

[[evidence]]
when_changed = "**/*.test.ts"
comment_must_include = "falsifiability"
"""

    def test_an_unconditional_rule_applies_to_every_diff(self):
        self.assert_fails(self.verify(), "the notes never mention 'lane'")

    def test_a_conditional_rule_applies_only_when_its_paths_change(self):
        self.run_.set_comments(comment(GOOD_NOTES + "\nLane: unit."))
        self.assert_passes(self.verify())
        self.run_.commit(self.run_.worker, "src/notes/second.test.ts", "x\n", "test: second")
        self.assert_fails(self.verify(), "the notes never mention 'falsifiability'")


class GateRecords(Case):
    def test_a_commit_with_no_record_fails(self):
        self.assert_fails(self.verify(gate=False), "no passing gate record for `true`")

    def test_a_record_for_an_earlier_commit_does_not_count(self):
        self.run_.gate(self.run_.worker, "feat/spec")
        self.run_.commit(self.run_.worker, "src/notes/second.ts", "x\n", "fix: later")
        self.assert_fails(self.verify(gate=False), "no passing gate record for `true`")

    def test_a_comment_claiming_the_gate_passed_does_not_count(self):
        self.run_.set_comments(comment(GOOD_NOTES + "\n`true` passed, exit 0."))
        self.assert_fails(self.verify(gate=False), "no passing gate record")


class NothingToLand(Case):
    def test_a_worker_with_no_commit_of_its_own_fails(self):
        r = self.run_
        r.git(r.worker, "reset", "-q", "--hard", "feat/spec")
        r.gate(r.worker, "feat/spec")
        done = r.run("factory-verify", r.worker, "-", "--base", "feat/spec", "--model", "sonnet")
        self.assert_fails(done, "the branch has no commit that feat/spec lacks")

    def test_a_merge_of_the_default_branch_that_fast_forwards_is_something_to_land(self):
        r = self.run_
        r.git(r.integration, "reset", "-q", "--hard", "origin/main")
        r.git(r.worker, "reset", "-q", "--hard", "origin/main")
        r.commit(r.main, "hotfix.ts", "x\n", f"fix: hotfix\n\nCloses {HASH}4")
        r.publish_main()
        r.git(r.worker, "merge", "-q", "origin/main")
        r.gate(r.worker, "feat/spec")
        done = r.run("factory-verify", r.worker, "-", "--base", "feat/spec", "--model", "opus")
        self.assert_passes(done)


class Sensitive(Case):
    config = CONFIG + """
[sensitive]
paths = ["db/migrations/**", "src/gateway.ts"]
path_patterns = ["(^|/)billing/"]
line_patterns = ["org_id", "create policy"]
files_with_all = [["'use job'", "createAdminClient"]]
"""
    MIGRATION = "db/migrations/001_notes.sql"

    def touch(self, path, content="x\n"):
        self.run_.commit(self.run_.worker, path, content, "feat: touch")

    def test_a_diff_with_nothing_sensitive_passes_on_sonnet(self):
        done = self.verify()
        self.assertRegex(done.stdout, "(?m)^PASS the diff touches nothing sensitive")

    def test_a_sensitive_path_fails_on_sonnet_and_passes_on_opus(self):
        self.touch(self.MIGRATION)
        self.assert_fails(self.verify(), "the diff is sensitive and the worker ran on 'sonnet'")
        self.assert_passes(self.verify(model="opus"))

    def test_a_recorded_review_lets_it_pass(self):
        self.touch(self.MIGRATION)
        url = f"https://github.com/acme/widgets/issues/7{HASH}issuecomment-1"
        done = self.verify("--review", url)
        self.assert_passes(done)
        self.assertIn(url, done.stdout)

    def test_each_kind_of_rule_matches(self):
        for path, content in [
            ("src/gateway.ts", "x\n"),
            ("src/app/billing/charge.ts", "x\n"),
            ("src/notes/second.ts", "q.eq('ORG_ID', id);\n"),
            ("src/jobs/sync.ts", "'use job';\nconst c = createAdminClient();\n"),
            (".claude/factory.toml", "[gate]\ncommands = ['true']\n"),
        ]:
            with self.subTest(path):
                self.touch(path, content)
                self.assert_fails(self.verify(), "the diff is sensitive")
                self.run_.git(self.run_.worker, "reset", "-q", "--hard", "HEAD~1")

    def test_a_removed_line_counts(self):
        self.run_.commit(self.run_.integration, "src/notes/scoped.ts", "q.eq('org_id', t);\n", "feat: s")
        self.run_.git(self.run_.worker, "merge", "-q", "--no-edit", "feat/spec")
        self.touch("src/notes/scoped.ts", "q;\n")
        self.assert_fails(self.verify(), "the diff is sensitive.*scoped.ts")

    def test_a_file_git_calls_binary_is_still_read(self):
        for name, attributes, content in [
            ("an attribute", "*.ts binary\n", "q.eq('org_id', t);\n"),
            ("a NUL byte", "", "q.eq('org_id', t);\x00\n"),
        ]:
            with self.subTest(name):
                self.run_.commit(self.run_.worker, ".gitattributes", attributes, "chore: attributes")
                self.touch("src/notes/second.ts", content)
                self.assert_fails(self.verify(), "the diff is sensitive.*second.ts")
                self.run_.git(self.run_.worker, "reset", "-q", "--hard", "HEAD~2")

    def test_markdown_lines_do_not_count(self):
        self.touch("docs/notes.md", "Every row carries org_id.\n")
        self.assert_passes(self.verify())

    def test_a_file_renamed_out_of_a_sensitive_path_still_counts(self):
        self.run_.commit(self.run_.integration, self.MIGRATION, "select 1;\n", "feat: migration")
        self.run_.git(self.run_.worker, "merge", "-q", "--no-edit", "feat/spec")
        self.run_.git(self.run_.worker, "mv", self.MIGRATION, "db/notes.sql")
        self.run_.git(self.run_.worker, "commit", "-q", "-m", "chore: move")
        self.assert_fails(self.verify(), "the diff is sensitive.*db/migrations")

    def test_a_worker_cannot_loosen_its_own_rules(self):
        self.touch(".claude/factory.toml", "[gate]\ncommands = ['true']\n")
        self.touch(self.MIGRATION)
        self.assert_fails(self.verify(), "the diff is sensitive.*db/migrations")


class TicketWorker(Case):
    def verify_ticket(self, *extra):
        r = self.run_
        r.gate(r.ticket)
        return r.run("factory-verify", r.ticket, "7", "--model", "sonnet", *extra)

    def test_a_finished_ticket_passes(self):
        done = self.verify_ticket()
        self.assert_passes(done)
        self.assertRegex(done.stdout, "(?m)^PASS the PR for fix/ticket-7 is at the verified commit")

    def test_no_closing_line_on_the_branch_fails(self):
        self.run_.git(self.run_.ticket, "commit", "-q", "--amend", "-m", "fix: ticket")
        self.run_.set_pr(body=f"{CLOSES_7}\n", head=self.run_.head(self.run_.ticket))
        self.assert_fails(self.verify_ticket(), f"no commit since origin/main has a 'Closes {HASH}7' line")

    def test_no_pr_fails(self):
        self.run_.set_pr()
        self.assert_fails(self.verify_ticket(), "no PR for fix/ticket-7")

    def test_a_closed_pr_fails(self):
        self.run_.set_pr(body=f"{CLOSES_7}\n", head=self.run_.head(self.run_.ticket), state="CLOSED")
        self.assert_fails(self.verify_ticket(), "the PR for fix/ticket-7 is CLOSED")

    def test_a_pr_body_without_the_closing_line_fails(self):
        self.run_.set_pr(body="A ticket.\n", head=self.run_.head(self.run_.ticket))
        self.assert_fails(self.verify_ticket(), "the PR body for fix/ticket-7 has no")

    def test_an_unpushed_commit_fails(self):
        pushed = self.run_.head(self.run_.ticket)
        self.run_.commit(self.run_.ticket, "src/notes/ticket.ts", "8\n", "fix: later")
        self.run_.set_pr(body=f"{CLOSES_7}\n", head=pushed)
        self.assert_fails(self.verify_ticket(), "the PR for fix/ticket-7 is at .*, not the verified commit")

    def test_a_pr_against_another_branch_fails(self):
        self.run_.set_pr(body=f"{CLOSES_7}\n", head=self.run_.head(self.run_.ticket),
                         base="feat/other")
        self.assert_fails(self.verify_ticket(), "the PR for fix/ticket-7 targets feat/other, not main")

    def test_a_group_worker_that_is_not_last_needs_no_pr(self):
        self.run_.set_pr()
        done = self.verify_ticket("--group")
        self.assert_passes(done)

    def test_no_ticket_needs_a_base(self):
        done = self.run_.run("factory-verify", self.run_.ticket, "-", "--model", "sonnet")
        self.assertEqual(done.returncode, 2)


class RepoChecks(Case):
    config = CONFIG + """
[verify]
ignore_dirty = ["**/.coverage"]
commands = ["test ! -e marker"]
"""

    def test_ignored_files_do_not_make_the_tree_dirty(self):
        self.run_.gate(self.run_.worker, "feat/spec")
        (self.run_.worker / ".coverage").write_text("x")
        self.assert_passes(self.verify(gate=False))

    def test_a_repo_check_that_fails_fails_the_worker(self):
        self.run_.commit(self.run_.worker, "marker", "x\n", "chore: marker")
        self.assert_fails(self.verify(), "repo check `test ! -e marker`")


if __name__ == "__main__":
    unittest.main()
