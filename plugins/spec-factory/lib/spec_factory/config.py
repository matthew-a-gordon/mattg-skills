"""Read `.claude/factory.toml` from the default branch.

It is never read from a worker's worktree or an integration branch, so a change to the rules
takes effect only after a person has merged it. Unknown keys are refused: a misspelled
`[sensitive]` table would otherwise turn the rules off without a word.
"""

import re
import tomllib
from dataclasses import dataclass, field

from .common import Refusal, default_ref, git
from .globs import compile_glob

PATH = ".claude/factory.toml"


@dataclass
class Evidence:
    when_changed: list
    must_include: str


@dataclass
class Config:
    gate: list
    gate_when: list = field(default_factory=list)
    shell_prefix: list = field(default_factory=list)
    copy: list = field(default_factory=list)
    setup: list = field(default_factory=list)
    sensitive_paths: list = field(default_factory=list)
    sensitive_path_patterns: list = field(default_factory=list)
    sensitive_lines: list = field(default_factory=list)
    sensitive_files_with_all: list = field(default_factory=list)
    sensitive_model: str = "opus"
    sensitive_effort: str = "high"
    build_model: str = "opus"
    review_every_ticket: bool = False
    push: bool = False
    ignore_dirty: list = field(default_factory=list)
    checks: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    stacks: dict = field(default_factory=dict)


def _bad(message):
    return Refusal(2, f"{PATH}: {message}")


def _table(value, name, keys):
    if not isinstance(value, dict):
        raise _bad(f"{name} must be a table")
    for key in value:
        if key not in keys:
            raise _bad(f"unknown key '{name + '.' if name else ''}{key}'")
    return value


def _strings(value, name):
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise _bad(f"{name} must be a list of non-empty strings")
    return value


def _string(value, name):
    if not isinstance(value, str) or not value:
        raise _bad(f"{name} must be a non-empty string")
    return value


def _regex(pattern, name):
    try:
        return re.compile(pattern, re.IGNORECASE | re.MULTILINE)
    except re.error as error:
        raise _bad(f"{name}: bad pattern {pattern!r}: {error}") from None


def _globs(value, name):
    return [compile_glob(glob) for glob in _strings(value, name)]


def parse(text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise _bad(str(error)) from None
    _table(data, "", {"gate", "worktree", "sensitive", "review", "integration", "verify",
                      "evidence", "stacks",
                      "shell"})

    gate = _table(data.get("gate", {}), "gate", {"commands", "when"})
    commands = _strings(gate.get("commands", []), "gate.commands")
    if not commands:
        raise _bad("gate.commands needs at least one command")
    config = Config(gate=commands)
    for entry in gate.get("when", []):
        _table(entry, "gate.when", {"changed", "commands"})
        config.gate_when.append((
            _globs(entry.get("changed", []), "gate.when.changed"),
            _strings(entry.get("commands", []), "gate.when.commands"),
        ))

    shell = _table(data.get("shell", {}), "shell", {"prefix"})
    config.shell_prefix = _strings(shell.get("prefix", []), "shell.prefix")

    worktree = _table(data.get("worktree", {}), "worktree", {"copy", "setup"})
    config.copy = _strings(worktree.get("copy", []), "worktree.copy")
    config.setup = _strings(worktree.get("setup", []), "worktree.setup")

    sensitive = _table(data.get("sensitive", {}), "sensitive",
                       {"paths", "path_patterns", "line_patterns", "files_with_all", "model",
                        "effort", "build_model"})
    # The rules file itself is always sensitive: a change to it changes what gets reviewed.
    config.sensitive_paths = _globs(sensitive.get("paths", []), "sensitive.paths") + [
        compile_glob(PATH)]
    config.sensitive_path_patterns = [
        _regex(pattern, "sensitive.path_patterns")
        for pattern in _strings(sensitive.get("path_patterns", []), "sensitive.path_patterns")
    ]
    config.sensitive_lines = [
        _regex(pattern, "sensitive.line_patterns")
        for pattern in _strings(sensitive.get("line_patterns", []), "sensitive.line_patterns")
    ]
    for group in sensitive.get("files_with_all", []):
        config.sensitive_files_with_all.append([
            _regex(pattern, "sensitive.files_with_all")
            for pattern in _strings(group, "sensitive.files_with_all")
        ])
    config.sensitive_model = _string(sensitive.get("model", "opus"), "sensitive.model")
    config.sensitive_effort = _string(sensitive.get("effort", "high"), "sensitive.effort")
    config.build_model = _string(sensitive.get("build_model", config.sensitive_model),
                                 "sensitive.build_model")

    review = _table(data.get("review", {}), "review", {"every_ticket"})
    config.review_every_ticket = review.get("every_ticket", False)
    if not isinstance(config.review_every_ticket, bool):
        raise _bad("review.every_ticket must be true or false")

    integration = _table(data.get("integration", {}), "integration", {"push"})
    config.push = integration.get("push", False)
    if not isinstance(config.push, bool):
        raise _bad("integration.push must be true or false")

    verify = _table(data.get("verify", {}), "verify", {"ignore_dirty", "commands"})
    config.ignore_dirty = _globs(verify.get("ignore_dirty", []), "verify.ignore_dirty")
    config.checks = _strings(verify.get("commands", []), "verify.commands")

    for entry in data.get("evidence", []):
        _table(entry, "evidence", {"when_changed", "comment_must_include"})
        when = entry.get("when_changed", [])
        config.evidence.append(Evidence(
            _globs([when] if isinstance(when, str) else when, "evidence.when_changed"),
            _string(entry.get("comment_must_include"), "evidence.comment_must_include"),
        ))

    stacks = data.get("stacks", {})
    if not isinstance(stacks, dict):
        raise _bad("stacks must be a table")
    for name, entry in stacks.items():
        _table(entry, f"stacks.{name}", {"running", "down", "mcp_config"})
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise _bad(f"stacks.{name}: use letters, digits, _ and - in a stack name")
        config.stacks[name] = {
            "running": _string(entry.get("running"), f"stacks.{name}.running"),
            "down": _string(entry.get("down", "stop it"), f"stacks.{name}.down"),
        }
        if "mcp_config" in entry:
            path = _string(entry["mcp_config"], f"stacks.{name}.mcp_config")
            config.stacks[name]["mcp_config"] = path
            # It names commands a worker's session starts, so a change to it is a change to the
            # rules.
            config.sensitive_paths.append(compile_glob(path))
    return config


def load(cwd):
    ref = default_ref(cwd)
    done = git(cwd, "show", f"{ref}:{PATH}", check=False)
    if done.returncode != 0:
        raise Refusal(2, f"no {PATH} on {ref}: the repo-setup skill writes one, and it takes "
                         "effect once it is merged")
    return parse(done.stdout)
