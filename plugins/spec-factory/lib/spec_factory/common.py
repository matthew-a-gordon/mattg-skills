"""Errors, git calls and worktree facts the commands share."""

import subprocess
from pathlib import Path


class Refusal(Exception):
    """A command cannot go on. `code` is its exit status."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def git(cwd, *args, check=True):
    """Run git in `cwd`. With `check` off, return the finished process."""
    done = subprocess.run(
        ["git", "-C", str(cwd), "-c", "core.quotePath=false", *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if not check:
        return done
    if done.returncode != 0:
        raise Refusal(2, f"git {' '.join(args)} failed in {cwd}: {done.stderr.strip()}")
    return done.stdout


def shell(command, prefix, cwd, **options):
    """Run a command from the config with `bash -c`, after the `[shell] prefix` if it has one."""
    argv = [*prefix, "bash", "-c", command]
    try:
        return subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, **options)
    except OSError as error:
        hint = " (see [shell] prefix in factory.toml)" if prefix else ""
        raise Refusal(2, f"cannot run `{argv[0]}` for `{command}`{hint}: {error.strerror}") from None


def require_worktree(path):
    """The root of the worktree holding `path`: a check run lower down would see less."""
    path = Path(path)
    top = git(path, "rev-parse", "--show-toplevel", check=False) if path.is_dir() else None
    if top is None or top.returncode != 0:
        raise Refusal(2, f"worktree {path} does not exist")
    return Path(top.stdout.strip()).resolve()


def common_dir(cwd):
    """The git directory every worktree of the clone shares."""
    return Path(git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())


def default_ref(cwd):
    """The remote default branch, such as origin/main, as a local ref. Nothing is fetched."""
    head = git(cwd, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False)
    target = head.stdout.strip()
    # Only a remote-tracking ref counts: a local branch here would be somebody's own rules.
    if head.returncode == 0 and target.startswith("refs/remotes/origin/"):
        return target.removeprefix("refs/remotes/")
    if git(cwd, "rev-parse", "--verify", "--quiet", "origin/main", check=False).returncode == 0:
        return "origin/main"
    raise Refusal(2, "no origin/HEAD or origin/main here: run `git remote set-head origin --auto`")


def changed_files(worktree, against):
    """Paths the branch changed since it left `against`. A rename lists both names."""
    out = git(worktree, "diff", "--name-only", "--no-renames", "-z", f"{against}...HEAD")
    return [path for path in out.split("\0") if path]


def dirty_files(worktree, ignore=()):
    """Paths with uncommitted or untracked changes, without those `ignore` matches."""
    out = git(worktree, "status", "--porcelain", "-z", "--untracked-files=all")
    entries = [entry for entry in out.split("\0") if entry]
    paths = []
    while entries:
        entry = entries.pop(0)
        status, path = entry[:2], entry[3:]
        if status[0] in "RC" and entries:
            entries.pop(0)
        if not any(pattern.match(path) for pattern in ignore):
            paths.append(path)
    return paths


def tail(text, lines=40):
    return "\n".join(text.rstrip("\n").splitlines()[-lines:])
