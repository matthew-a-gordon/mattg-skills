"""Create a worker's worktree and start its Claude session in a new Herdr space.

Exit status: 2 refused before anything was created, 3 the worker waits at a prompt that only a
person answers, 4 the worktree could not be made ready, 5 the worker did not start, 6 it started
but never reported a turn.
"""

import json
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from .common import Refusal, common_dir, default_ref, git, shell, tail

NAME = re.compile(r"[a-z0-9_-]{1,32}")
UNFILLED = ("[[FILL", "<!--")


def _hc(*args):
    done = subprocess.run(["hc", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Refusal(5, f"hc {args[0]} failed: {(done.stderr or done.stdout).strip()}")
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        raise Refusal(5, f"hc {args[0]} printed no JSON: {done.stdout.strip()[:200]}") from None


def read_brief(path):
    try:
        brief = Path(path).read_text()
    except OSError as error:
        raise Refusal(2, f"cannot read the brief: {error}") from None
    if not brief.strip():
        raise Refusal(2, f"the brief {path} is empty")
    for mark in UNFILLED:
        if mark in brief:
            raise Refusal(2, f"the brief {path} still holds '{mark}': fill in every placeholder "
                             "and delete the comments")
    return brief


def preflight(name):
    if not os.environ.get("HC_TERMINAL_ID"):
        raise Refusal(2, "HC_TERMINAL_ID is not set: run this from a terminal in the Herdr app")
    if not shutil.which("hc"):
        raise Refusal(2, "hc is not on PATH")
    if not NAME.fullmatch(name) or re.fullmatch(r"t\d+", name):
        raise Refusal(2, f"'{name}' is not a worker name: 1 to 32 of a-z 0-9 - _, and not shaped "
                         "like a terminal address")
    terminals = _hc("ls", "--json").get("terminals", [])
    if any(terminal.get("name") == name for terminal in terminals):
        raise Refusal(2, f"a live terminal is already named {name}")
    return terminals


def require_free(directory, terminals):
    """Two sessions editing one worktree would mix their changes."""
    for terminal in terminals:
        if terminal.get("cwd") == str(directory) and terminal.get("status") in ("working", "blocked"):
            raise Refusal(2, f"{terminal.get('name') or terminal.get('address')} is "
                             f"{terminal['status']} in {directory}: wait for it to settle")


def worktrees_root():
    """The Herdr app's checkout directory: its setting, or ~/.herdr/worktrees."""
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        settings = json.loads((config / "herdr-app" / "settings.json").read_text())
    except (OSError, ValueError):
        settings = {}
    nested = settings.get("worktrees")
    chosen = settings.get("worktrees.directory") or (
        nested.get("directory") if isinstance(nested, dict) else None)
    return Path(chosen).expanduser() if chosen else Path.home() / ".herdr" / "worktrees"


def main_checkout(cwd):
    return common_dir(cwd).parent


def add_worktree(repo, directory, branch, base):
    """Make the worktree, or take over one that a failed launch left on the same branch."""
    if git(repo, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}",
           check=False).returncode != 0:
        raise Refusal(2, f"the base {base} is not a commit here: fetch first")
    if directory.exists():
        current = git(directory, "branch", "--show-current", check=False).stdout.strip()
        if current != branch:
            raise Refusal(4, f"{directory} exists and is not a worktree on {branch}")
        if git(directory, "merge-base", "--is-ancestor", base, "HEAD", check=False).returncode != 0:
            raise Refusal(4, f"{directory} is on {branch} but does not contain {base}")
        print(f"reusing the worktree at {directory}")
        return
    directory.parent.mkdir(parents=True, exist_ok=True)
    done = git(repo, "worktree", "add", "--no-track", "-b", branch, str(directory), base,
               check=False)
    if done.returncode != 0:
        raise Refusal(4, f"git worktree add failed: {done.stderr.strip()}")


def prepare(repo, directory, config):
    for name in config.copy:
        source, target = repo / name, directory / name
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise Refusal(4, f"worktree.copy '{name}' must stay inside the repo")
        if not source.is_file():
            raise Refusal(4, f"worktree.copy: {source} does not exist")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    for command in config.setup:
        try:
            done = shell(command, config.shell_prefix, directory, capture_output=True, text=True,
                         errors="replace")
        except Refusal as refusal:
            raise Refusal(4, f"worktree setup: {refusal}") from None
        if done.returncode != 0:
            raise Refusal(4, f"worktree setup `{command}` exit {done.returncode}:\n"
                             f"{tail(done.stdout + done.stderr)}")


def stack_servers(repo, config, stack):
    """The MCP servers a stack worker is limited to, or None. Read from the default branch."""
    if stack is None:
        return None
    if stack not in config.stacks:
        raise Refusal(2, f"no stack '{stack}' in the config")
    path = config.stacks[stack].get("mcp_config")
    if path is None:
        return None
    ref = default_ref(repo)
    done = git(repo, "show", f"{ref}:{path}", check=False)
    if done.returncode != 0:
        raise Refusal(2, f"no {path} on {ref}: stacks.{stack}.mcp_config names it")
    try:
        json.loads(done.stdout)
    except json.JSONDecodeError as error:
        raise Refusal(2, f"{path} on {ref} is not JSON: {error}") from None
    return done.stdout


def claude_argv(brief, model, effort=None, prompt=None, permission_mode=None, settings=True,
                servers=None):
    argv = ["claude", "--model", model]
    if effort:
        argv += ["--effort", effort]
    if servers:
        # --mcp-config takes several values, so the flag after it ends the list.
        argv += ["--mcp-config", servers, "--strict-mcp-config"]
    file = Path.home() / ".claude" / "worker-settings.json"
    if settings and file.is_file():
        argv += ["--settings", str(file)]
    if permission_mode:
        argv += ["--permission-mode", permission_mode]
    if prompt:
        argv += ["--append-system-prompt", brief, prompt]
    elif brief.startswith("-"):
        raise Refusal(2, "a brief used as the launch prompt cannot start with '-'")
    else:
        argv.append(brief)
    return argv


def start(name, directory, argv):
    shell = os.environ.get("SHELL") or "/bin/bash"
    space, tab = f"sp{secrets.token_hex(16)}", f"tb{secrets.token_hex(16)}"
    # The login shell finds `claude` (the Herdr core's own PATH may not) and leaves a shell
    # behind when the agent exits, so the space stays.
    result = _hc("run", "--bg", "--json", "--no-parent", "--keep", "--name", name,
                 "--label", f"herdr.space={space}", "--label", f"herdr.tab={tab}",
                 "--cwd", str(directory), "--",
                 shell, "-lic", '"$@"; exec "$0" -li', shell, *argv)
    return result["address"], space


def confirm(address):
    """Wait for the agent to report a turn. Return the exit status and what was seen."""
    poll = float(os.environ.get("FACTORY_LAUNCH_POLL_SECONDS", "2"))
    deadline = time.monotonic() + float(os.environ.get("FACTORY_LAUNCH_TIMEOUT_SECONDS", "120"))
    while True:
        try:
            terminal = _hc("get", address, "--json")
        except Refusal as refusal:
            return 5, f"{address} was started, but {refusal}"
        status = terminal.get("status") or {}
        state = status.get("state")
        if terminal.get("state") != "live":
            return 5, f"{address} exited with status {terminal.get('exit_code')}"
        if state in ("working", "done"):
            return 0, state
        if state == "blocked":
            return 3, (f"{address} is blocked ({status.get('kind', 'no kind')}: "
                       f"{status.get('msg', 'no message')}). A person answers this: read it with "
                       f"`hc read {address} --lines 30`")
        if state == "error":
            return 5, f"{address} reports an error: {status.get('msg', '')}"
        if time.monotonic() >= deadline:
            return 6, (f"{address} has not reported a turn: check it with `hc get {address}` and "
                       f"`hc read {address} --lines 40` before launching again")
        time.sleep(poll)
