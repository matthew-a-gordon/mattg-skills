"""Judge one settled worker from its branch, its gate records, its issue and its PR."""

import json
import re
import subprocess
from datetime import datetime

from .common import changed_files, dirty_files, git, tail
from .gate import records, required_commands
from .globs import any_match

CLOSING = re.compile(
    r"(?<![A-Za-z0-9])(close[sd]?|fix(e[sd])?|resolve[sd]?)(:\s*|\s+)"
    r"([\w.-]+/[\w.-]+)?(#|GH-|https://github\.com/\S+/issues/)\d+",
    re.IGNORECASE,
)
# The result lines the brief asks for, plain or as a list item, quote or bold text. Prose that
# mentions a review or a failure is not a result.
CODE_REVIEW = re.compile(r"^[ \t>*_-]*code-review\**[ \t]*:\**[ \t]*(.*\S)", re.IGNORECASE | re.MULTILINE)
NOT_RUN = re.compile(r"(not (run|done)|skipped)\b", re.IGNORECASE)
MUTATION = re.compile(r"^[ \t>*_-]*mutation-result\**[ \t]*:\**[ \t]*(\w+)", re.IGNORECASE | re.MULTILINE)
MARKDOWN = (".md", ".mdx")


class Report:
    def __init__(self):
        self.failed = False
        self.followups = False
        self.evidence = None
        self.lines = []

    def _add(self, line):
        self.lines.append(line)
        print(line, flush=True)

    def ok(self, text):
        self._add(f"PASS {text}")

    def note(self, text):
        self._add(f"NOTE {text}")

    def fail(self, text):
        self.failed = True
        self._add(f"FAIL {text}")

    def check(self, passed, good, bad):
        self.ok(good) if passed else self.fail(bad)


def _gh(worktree, *args):
    done = subprocess.run(["gh", *args], cwd=worktree, capture_output=True, text=True)
    if done.returncode != 0:
        return None
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        return None


def verify(worktree, issue, config, default, base=None, model=None, review=None, group=False,
           routine=False):
    """Print one PASS, FAIL or NOTE line per check. `issue` is None for a worker with no ticket."""
    report = Report()
    against = base or default
    own = ["HEAD", f"^{base}", f"^{default}"] if base else [f"{default}..HEAD"]

    dirty = dirty_files(worktree, config.ignore_dirty)
    report.check(not dirty, "tree is clean",
                 f"tree has uncommitted changes: {', '.join(dirty[:3])}")

    messages = git(worktree, "log", *own, "--format=%B%x00")
    if base:
        contains = git(worktree, "merge-base", "--is-ancestor", base, "HEAD",
                       check=False).returncode == 0
        report.check(contains, f"branch contains the tip of {base}",
                     f"branch does not contain the tip of {base}: merge it, rerun the ticket's "
                     "tests and report again")
        hits = [match.group(0) for match in CLOSING.finditer(messages)]
        report.check(not hits, "no commit message closes an issue",
                     f"a commit message closes an issue: {'; '.join(hits[:3])}")
    else:
        line = re.compile(rf"^Closes #{issue}\r?$", re.MULTILINE)
        report.check(line.search(messages.replace("\0", "\n")),
                     f"a commit on the branch carries Closes #{issue}",
                     f"no commit since {default} has a 'Closes #{issue}' line")

    if base:
        ahead = git(worktree, "rev-list", "--count", f"{base}..HEAD").strip()
        report.check(ahead != "0", f"the branch has commits to land on {base}",
                     f"the branch has no commit that {base} lacks")

    changed = changed_files(worktree, against)
    head = git(worktree, "rev-parse", "HEAD").strip()

    passed = records(worktree, head)
    for command in required_commands(config, changed):
        report.check(passed.get(command, {}).get("exit") == 0,
                     f"gate record for `{command}` at {head[:12]}",
                     f"no passing gate record for `{command}` at {head[:12]}: run factory-gate "
                     "on the committed branch")

    for command in config.checks:
        done = subprocess.run(["bash", "-c", command], cwd=worktree, capture_output=True,
                              text=True, errors="replace", stdin=subprocess.DEVNULL)
        output = tail(done.stdout + done.stderr, 3).replace("\n", "; ")
        report.check(done.returncode == 0, f"repo check `{command}`",
                     f"repo check `{command}` exit {done.returncode} {output}".rstrip())

    sensitive = sensitive_files(worktree, config, against, changed)
    if issue is not None:
        # A spec run reviews the whole diff before its PR, so a ticket in it needs a review of its
        # own only when it is sensitive. A ticket with its own PR has no such later review.
        needs_review = bool(sensitive) or (
            not routine and (config.review_every_ticket or not base))
        _evidence(report, worktree, issue, config, own, changed, needs_review)
    _tier(report, config, sensitive, model, review)
    if base is None and not group:
        _pull_request(report, worktree, issue, head, default.partition("/")[2])
    return report


def _evidence(report, worktree, issue, config, own, changed, needs_review):
    """The notes may sit in any comment this gh account posted since the first commit.

    An older comment is not evidence: a triage brief names the mutation too. The author date
    marks the first commit, since a rebase or an amend keeps it.
    """
    dates = git(worktree, "log", *own, "--format=%at").split()
    if not dates:
        report.fail("no commit of the worker's own to date the issue comments from")
        return
    since = min(map(int, dates))
    data = _gh(worktree, "issue", "view", str(issue), "--json", "comments,labels")
    if data is None:
        report.fail(f"gh could not read issue {issue}")
        return

    if any(label["name"] == "has-followups" for label in data.get("labels", [])):
        report.followups = True
        report.note(f"issue {issue} carries has-followups: list its findings in the report")
    else:
        report.note(f"issue {issue} has no has-followups label (fine when the notes list no "
                    "findings)")

    mine = [
        comment for comment in data.get("comments", [])
        if comment.get("viewerDidAuthor")
        and datetime.fromisoformat(comment["createdAt"]).timestamp() >= since
    ]
    if not mine:
        report.fail(f"issue {issue} has no comment from this gh account since the branch's first "
                    "commit")
        return
    bodies = [comment["body"] for comment in mine]
    reviews = [result for body in bodies for result in CODE_REVIEW.findall(body)]
    if needs_review:
        report.check(reviews and not NOT_RUN.match(reviews[-1]),
                     "the notes show the code review result",
                     "the notes have no 'Code-review:' line with a result")
    else:
        report.note("no review of its own: the diff touches nothing sensitive")
    results = [(word.lower(), comment) for comment in mine
               for word in MUTATION.findall(comment["body"])]
    red = bool(results) and results[-1][0] == "red"
    report.check(red, "the notes show the mutation turning a test red",
                 "the notes have no 'Mutation-result: red' line")
    if red and results[-1][1].get("url"):
        report.evidence = results[-1][1]["url"]
        report.note(f"evidence comment {report.evidence}")

    for rule in config.evidence:
        if rule.when_changed and not any_match(rule.when_changed, changed):
            continue
        word = rule.must_include.lower()
        report.check(any(word in body.lower() for body in bodies),
                     f"the notes mention '{rule.must_include}'",
                     f"the notes never mention '{rule.must_include}'")


def sensitive_files(worktree, config, against, changed):
    """Changed files that a path, a changed line or the file's content marks as sensitive.

    Each rule is broad on purpose: a false positive costs one review.
    """
    found = {
        path for path in changed
        if any_match(config.sensitive_paths, [path])
        or any(pattern.search(path) for pattern in config.sensitive_path_patterns)
    }
    merge_base = git(worktree, "merge-base", against, "HEAD").strip()
    for path in changed:
        if path in found:
            continue
        if config.sensitive_lines and not path.lower().endswith(MARKDOWN):
            patch = git(worktree, "diff", "-U0", "--no-renames", "--no-color", "--no-ext-diff",
                        "--no-textconv", "--text", f"{against}...HEAD", "--", f":(literal){path}")
            hunks = patch.partition("\n@@")[2].splitlines()
            lines = [line[1:] for line in hunks if line.startswith(("+", "-"))]
            if any(p.search(line) for p in config.sensitive_lines for line in lines):
                found.add(path)
                continue
        for rev in ("HEAD", merge_base):
            if not config.sensitive_files_with_all:
                break
            content = git(worktree, "show", f"{rev}:{path}", check=False)
            if content.returncode == 0 and any(
                    all(pattern.search(content.stdout) for pattern in group)
                    for group in config.sensitive_files_with_all):
                found.add(path)
                break
    return sorted(found)


def _tier(report, config, sensitive, model, review):
    wanted = config.sensitive_model
    if not sensitive:
        report.ok("the diff touches nothing sensitive")
    elif model == wanted:
        report.ok(f"the diff is sensitive and the worker ran on {wanted}")
    elif review:
        report.ok(f"the diff is sensitive and a {wanted} review is recorded: {review}")
    else:
        report.fail(f"the diff is sensitive and the worker ran on '{model or 'unknown'}': start a "
                    f"{wanted} code review worker ({' '.join(sensitive[:3])})")


def _pull_request(report, worktree, issue, head, default_branch):
    """What merges must be what was verified."""
    branch = git(worktree, "branch", "--show-current").strip()
    pr = _gh(worktree, "pr", "view", branch, "--json", "body,headRefOid,state,baseRefName")
    if pr is None:
        report.fail(f"no PR for {branch}: push it and open one")
        return
    if pr.get("state", "OPEN") != "OPEN":
        report.fail(f"the PR for {branch} is {pr['state']}")
        return
    target = pr.get("baseRefName")
    report.check(target == default_branch, f"the PR for {branch} targets {default_branch}",
                 f"the PR for {branch} targets {target}, not {default_branch}")
    report.check(f"Closes #{issue}" in pr["body"].splitlines(),
                 f"the PR body for {branch} carries Closes #{issue}",
                 f"the PR body for {branch} has no 'Closes #{issue}' line")
    report.check(pr["headRefOid"] == head,
                 f"the PR for {branch} is at the verified commit",
                 f"the PR for {branch} is at {pr['headRefOid'][:12]}, not the verified commit: "
                 "push the branch")
