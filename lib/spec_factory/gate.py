"""Run the repo's checks on a commit and record what each one returned."""

import json
import subprocess
import time
from datetime import datetime, timezone

from .common import Refusal, changed_files, common_dir, dirty_files, git, tail
from .globs import any_match


def required_commands(config, changed):
    commands = list(config.gate)
    for patterns, extra in config.gate_when:
        if any_match(patterns, changed):
            commands += extra
    return list(dict.fromkeys(commands))


def record_path(worktree, commit):
    return common_dir(worktree) / "factory" / "gate" / f"{commit}.jsonl"


def records(worktree, commit):
    """The last record of each command run on `commit`."""
    path = record_path(worktree, commit)
    if not path.exists():
        return {}
    lines = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return {line["command"]: line for line in lines}


def _record(path, command, commit, exit_code, seconds=None):
    record = {"command": command, "exit": exit_code, "commit": commit, "seconds": seconds,
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with open(path, "a") as out:
        out.write(json.dumps(record) + "\n")


def run(worktree, against, config):
    """Run every command the diff calls for. Return 0 when all of them pass."""
    dirty = dirty_files(worktree, config.ignore_dirty)
    if dirty:
        raise Refusal(2, f"the tree has uncommitted changes ({', '.join(dirty[:3])}): "
                         "commit first, so the record names what was checked")
    commit = git(worktree, "rev-parse", "HEAD").strip()
    path = record_path(worktree, commit)
    path.parent.mkdir(parents=True, exist_ok=True)
    logs = path.parent / "logs"
    logs.mkdir(exist_ok=True)

    commands = required_commands(config, changed_files(worktree, against))
    for number, command in enumerate(commands, 1):
        log = logs / f"{commit[:12]}-{number}.log"
        # Written before the command runs, so a killed run leaves no earlier pass standing.
        _record(path, command, commit, None)
        started = time.monotonic()
        with open(log, "w") as out:
            exit_code = subprocess.run(["bash", "-c", command], cwd=worktree, stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=subprocess.STDOUT).returncode
        seconds = round(time.monotonic() - started, 1)

        if git(worktree, "rev-parse", "HEAD").strip() != commit or dirty_files(
                worktree, config.ignore_dirty):
            print(f"FAIL `{command}` moved HEAD or changed the tree, so it did not pass. Commit "
                  f"the change or ignore the output, then run the gate again.")
            return 1
        _record(path, command, commit, exit_code, seconds)

        word = "PASS" if exit_code == 0 else "FAIL"
        print(f"{word} `{command}` exit {exit_code} in {seconds}s, log {log}", flush=True)
        if exit_code != 0:
            print(tail(log.read_text(errors="replace")))
            return 1
    print(f"gate passed on {commit}")
    return 0
