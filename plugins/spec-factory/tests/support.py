"""A throwaway spec run for the script tests.

`SpecRun` builds a clone whose `origin/main` is a local ref and whose `origin` URL names a path
that does not exist, so any fetch or push fails unless a test gives it a real remote. It holds an
integration worktree on `feat/spec`, a worker worktree on `feat/spec-t2` with one commit, and a
ticket worktree on `fix/ticket-7` whose commit carries the closing keyword. `gh`, `hc` and `git`
are stubs first on PATH: `gh` answers from canned JSON, `hc` records its argv, and `git` logs
remote subcommands before handing over to the real git.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"

FIRST_COMMIT_AT = "2026-03-02T12:00:00Z"
BEFORE_FIRST_COMMIT = "2026-03-01T09:00:00Z"
AFTER_FIRST_COMMIT = "2026-03-02T13:00:00Z"

GOOD_NOTES = "\n".join(
    [
        "Code-review: no findings against feat/spec.",
        "Mutation-result: red",
        "",
        "Dropped the guard, one unit test failed, then it was restored.",
    ]
)

CONFIG = """
[gate]
commands = ["true"]
"""

# Joined at runtime so no scan of this repository reads a fixture as a reference.
HASH = "#"
CLOSES_7 = f"Closes {HASH}7"


def comment(body, at=AFTER_FIRST_COMMIT, mine=True, url=None):
    out = {"body": body, "createdAt": at, "viewerDidAuthor": mine}
    if url:
        out["url"] = url
    return out


class SpecRun:
    def __init__(self, config=CONFIG):
        self.root = Path(tempfile.mkdtemp(prefix="spec-run-")).resolve()
        self.stubs = self.root / "stubs"
        (self.stubs / "bin").mkdir(parents=True)
        (self.stubs / "gitconfig").write_text("")
        self.env = {
            **os.environ,
            "HOME": str(self.root / "home"),
            "XDG_STATE_HOME": str(self.root / "state"),
            "XDG_CONFIG_HOME": str(self.root / "home" / ".config"),
            "GIT_CONFIG_GLOBAL": str(self.stubs / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Worker",
            "GIT_AUTHOR_EMAIL": "worker@example.com",
            "GIT_COMMITTER_NAME": "Worker",
            "GIT_COMMITTER_EMAIL": "worker@example.com",
            "PATH": f"{self.stubs / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "STUBS": str(self.stubs),
        }
        self.env.pop("HC_TERMINAL_ID", None)
        self._write_stubs()

        self.main = self.root / "widgets"
        self._run(["git", "init", "-q", "-b", "main", str(self.main)])
        self.git(self.main, "remote", "add", "origin", str(self.root / "no-such-remote.git"))
        files = {"README.md": "base\n"}
        if config is not None:
            files[".claude/factory.toml"] = config
        for path, content in files.items():
            (self.main / path).parent.mkdir(parents=True, exist_ok=True)
            (self.main / path).write_text(content)
        self.git(self.main, "add", "-A")
        self.git(self.main, "commit", "-q", "-m", "base")
        self.publish_main()

        self.integration = self.root / "integration"
        self.git(self.main, "worktree", "add", "-q", "--no-track", "-b", "feat/spec",
                 str(self.integration), "origin/main")
        self.commit(self.integration, "src/notes/first.ts", "export const first = 1;\n",
                    "feat: ticket one")

        self.worker = self.root / "worker"
        self.git(self.main, "worktree", "add", "-q", "-b", "feat/spec-t2", str(self.worker),
                 "feat/spec")
        self.commit(self.worker, "src/notes/second.ts", "export const second = 2;\n",
                    "feat: ticket two", at=FIRST_COMMIT_AT)

        self.ticket = self.root / "ticket"
        self.git(self.main, "worktree", "add", "-q", "-b", "fix/ticket-7", str(self.ticket),
                 "origin/main")
        self.commit(self.ticket, "src/notes/ticket.ts", "export const t = 7;\n",
                    f"fix: ticket\n\n{CLOSES_7}", at=FIRST_COMMIT_AT)

        self.issue = {"comments": [comment(GOOD_NOTES)], "labels": []}
        self._write_issue()
        self.set_pr(body=f"A ticket.\n\n{CLOSES_7}\n", head=self.head(self.ticket))

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)

    # git

    def _run(self, argv, cwd=None, env=None):
        return subprocess.run(argv, cwd=cwd, env=env or self.env, check=True,
                              capture_output=True, text=True).stdout

    def git(self, cwd, *args):
        return self._run(["git", "-C", str(cwd), *args])

    def head(self, cwd):
        return self.git(cwd, "rev-parse", "HEAD").strip()

    def commit(self, cwd, path, content, message="work", at=None):
        (Path(cwd) / path).parent.mkdir(parents=True, exist_ok=True)
        (Path(cwd) / path).write_text(content)
        self.git(cwd, "add", "-A")
        env = {**self.env, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at} if at else self.env
        self._run(["git", "-C", str(cwd), "commit", "-q", "-m", message], env=env)
        return self.head(cwd)

    def publish_main(self):
        self.git(self.main, "update-ref", "refs/remotes/origin/main", self.head(self.main))

    def set_config(self, config):
        """Commit a new factory.toml on main, as a merged pull request would."""
        self.commit(self.main, ".claude/factory.toml", config, "chore: config")
        self.publish_main()

    def add_remote(self):
        """Give the clone a real bare origin holding main and feat/spec."""
        remote = self.root / "remote.git"
        self._run(["git", "init", "-q", "--bare", "-b", "main", str(remote)])
        self.git(self.main, "remote", "set-url", "origin", str(remote))
        self.git(self.main, "push", "-q", "origin", "main", "feat/spec")
        return remote

    # stubs

    def _stub(self, name, body):
        path = self.stubs / "bin" / name
        path.write_text(body)
        path.chmod(0o755)

    def _write_stubs(self):
        real_git = shutil.which("git")
        self._stub(
            "git",
            f"""#!{sys.executable}
import os, sys
args = sys.argv[1:]
rest = list(args)
while rest and rest[0].startswith("-"):
    rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
if rest and rest[0] in ("fetch", "push", "pull", "ls-remote"):
    with open(os.path.join(os.environ["STUBS"], "git-remote.calls"), "a") as log:
        log.write(" ".join(args) + "\\n")
os.execv({real_git!r}, ["git", *args])
""",
        )
        self._stub(
            "gh",
            f"""#!{sys.executable}
import os, subprocess, sys
stubs = os.environ["STUBS"]
args = sys.argv[1:]
with open(os.path.join(stubs, "gh.calls"), "a") as log:
    log.write(" ".join(args) + "\\n")
hook = os.path.join(stubs, "on-gh")
if os.path.exists(hook):
    os.rename(hook, hook + ".done")
    subprocess.run(["bash", hook + ".done"], capture_output=True)

def answer(name):
    path = os.path.join(stubs, name)
    if not os.path.exists(path):
        sys.exit("nothing to return")
    sys.stdout.write(open(path).read())

if args[:3] == ["issue", "view", "7"]:
    answer("issue.json")
elif args[:3] == ["pr", "view", "fix/ticket-7"]:
    answer("pr.json")
else:
    sys.exit("gh stub: no answer for: " + " ".join(args))
""",
        )
        self._stub(
            "hc",
            f"""#!{sys.executable}
import json, os, sys
stubs = os.environ["STUBS"]
args = sys.argv[1:]
with open(os.path.join(stubs, "hc.calls"), "a") as log:
    log.write(json.dumps(args) + "\\n")

def load(name, default):
    path = os.path.join(stubs, name)
    return json.load(open(path)) if os.path.exists(path) else default

if args[0] == "ls":
    print(json.dumps({{"terminals": load("hc-ls.json", [])}}))
elif args[0] == "run":
    print(json.dumps({{"address": "t9", "state": "live"}}))
elif args[0] == "get":
    print(json.dumps(load("hc-get.json", {{"address": "t9", "state": "live",
                                           "status": {{"state": "working"}}}})))
else:
    sys.exit("hc stub: no answer for: " + " ".join(args))
""",
        )

    def _write_issue(self):
        (self.stubs / "issue.json").write_text(json.dumps(self.issue))

    def set_comments(self, *comments):
        self.issue["comments"] = list(comments)
        self._write_issue()

    def set_labels(self, *labels):
        self.issue["labels"] = [{"name": label} for label in labels]
        self._write_issue()

    def set_pr(self, body=None, head=None, state="OPEN", base="main"):
        path = self.stubs / "pr.json"
        if body is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(json.dumps(
                {"body": body, "headRefOid": head, "state": state, "baseRefName": base}))

    def on_first_gh_call(self, script):
        (self.stubs / "on-gh").write_text(script)

    def calls(self, tool):
        path = self.stubs / f"{tool}.calls"
        return path.read_text().splitlines() if path.exists() else []

    # scripts

    def run(self, command, *args, cwd=None, env=None):
        return subprocess.run(
            [sys.executable, str(BIN / command), *map(str, args)],
            cwd=cwd or self.main,
            env={**self.env, **(env or {})},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def gate(self, worktree, base=None):
        args = [worktree] + (["--base", base] if base else [])
        return self.run("factory-gate", *args)

    def ledger(self):
        path = self.main / ".git" / "spec-runs" / "feat-spec.tsv"
        return path.read_text() if path.exists() else None
