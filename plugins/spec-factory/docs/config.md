# Repository config

Each repository commits `.claude/factory.toml`. Start from
[`templates/factory.toml`](../templates/factory.toml), or let the `repo-setup` skill write it.

The commands read the file from the remote default branch (`origin/HEAD`, else `origin/main`),
never from a worker's worktree or an integration branch. A worker therefore cannot loosen its own
rules, and a change takes effect once a person has merged it and the clone has fetched it.

Check a draft before it is merged with `factory-gate --check-config <file>`.

An unknown key stops the command. A misspelled table would otherwise switch a rule off without a
word.

## `[shell]`

| Key | Type | Meaning |
|---|---|---|
| `prefix` | list of strings, optional | A program and its arguments, put before every command that a script runs from this file |

The commands run with `bash -c`, so they get the tools on the caller's `PATH`. A repository that
pins its tools names the program that provides them:

```toml
[shell]
prefix = ["mise", "exec", "--"]
```

Each of `gate.commands`, `gate.when`, `worktree.setup`, `verify.commands` and a stack's `running`
then runs as `mise exec -- bash -c '<command>'`. The whole of a compound command is inside, and a
gate record still names the command alone. A stack's `down` is only printed for a person to run, and
the servers in an `mcp_config` start as written.

- The prefix must end where a program name can follow, and must print nothing to standard output:
  a stack probe would read the line as something running.
- `worktree.setup` is wrapped too, so it cannot be the step that approves the environment. With
  direnv, a new worktree is blocked until it is allowed, for example by a `[whitelist]` entry in
  `direnv.toml`, which also runs any later `.envrc` under that path without asking.
- The tool manager reads its own files, such as `mise.toml`, from the worktree, not from the
  default branch. Outside CI and paranoid mode, `mise exec` also trusts the config it loads without
  asking. To have a change to these files reviewed, list them in `sensitive.paths`.
- A tool manager that installs missing tools may also rewrite its lockfile. The gate fails a
  command that changes the tree, so commit an up-to-date lockfile.
- A prefix program that is not installed stops the gate, and stops setup and verify when they have
  commands to run. A stack then counts as unknown, never as down.
- A worker's Claude session does not get the prefix. It covers the commands in this file only.

## `[gate]`

| Key | Type | Meaning |
|---|---|---|
| `commands` | list of strings, at least one | Run by `factory-gate` on every commit, with `bash -c` in the worktree |
| `when` | array of tables | Extra commands for some diffs: `changed` (globs) and `commands` |

`factory-verify` requires a passing record, for the verified commit, of every command the diff
calls for.

## `[worktree]`

| Key | Type | Meaning |
|---|---|---|
| `copy` | list of paths | Files copied from the main checkout into a new worktree when absent there |
| `setup` | list of commands | Run in the new worktree before the worker starts |

## `[sensitive]`

A diff that matches any rule gets a review of its own. It also needs a worker that ran on `model`,
or a code review on `model` passed to `factory-verify` as `--review <url>`. A change to
`.claude/factory.toml`, or to a file a stack's `mcp_config` names, always counts.

| Key | Type | Meaning |
|---|---|---|
| `paths` | list of globs | Changed paths. A rename counts under both names |
| `path_patterns` | list of regular expressions | Changed paths, where a glob cannot say it |
| `line_patterns` | list of regular expressions | Added or removed lines, outside Markdown |
| `files_with_all` | list of lists of regular expressions | A changed file that holds every pattern of one group, before or after |
| `model` | string, default `opus` | The model tier sensitive work needs |
| `effort` | string, default `high` | The effort level the coordinator launches it with |
| `build_model` | string, default the value of `model` | The model that builds a sensitive ticket. A smaller one leaves the review to `model` |

Regular expressions are Python's, matched without regard to case. In globs, `*` and `?` stay
inside one path segment and `**` crosses them.

## `[review]`

| Key | Type | Meaning |
|---|---|---|
| `every_ticket` | boolean, default `false` | Give every ticket in a spec run a review of its own |

Without it, a ticket in a spec run is reviewed on its own only when its diff is sensitive. The
whole spec is reviewed before its PR either way. A ticket with its own PR is always reviewed,
except in the backlog lane.

## `[integration]`

| Key | Type | Meaning |
|---|---|---|
| `push` | boolean, default `false` | Push the integration branch after each landing |

## `[verify]`

| Key | Type | Meaning |
|---|---|---|
| `ignore_dirty` | list of globs | Uncommitted files that do not make a worktree dirty |
| `commands` | list of commands | Run in the worker's worktree by `factory-verify`; each must exit 0 |

## `[[evidence]]`

A ticket's issue comments must carry a `Mutation-result: red` line, and a `Code-review: <result>`
line when the ticket gets a review of its own. Each `[[evidence]]` table adds one more requirement.

| Key | Type | Meaning |
|---|---|---|
| `comment_must_include` | string | Text one of the comments must contain, without regard to case |
| `when_changed` | glob or list of globs, optional | Apply only when a changed path matches |

## `[stacks.<name>]`

A stack is a local service, such as a database in containers, that one worktree at a time can use.

| Key | Type | Meaning |
|---|---|---|
| `running` | command | Prints one line for each thing that is up, and nothing when the stack is down. A non-zero exit means unknown, which is never read as down |
| `down` | string, optional | The command to name when a release is refused |
| `mcp_config` | path, optional | A committed MCP config file. `factory-launch --stack <name>` starts the worker with its servers and no others, read from the default branch |
