# The commands, and why they are scripts

A step becomes a script only when an instruction cannot do it reliably: it must be atomic, it
must be identical every time, it checks another agent, or it saves a large amount of context.
Everything else stays an instruction in a skill. Each script's header starts its reason with
`Why a script:`, and a test fails one that does not.

The plugin's `bin/` is on the Bash tool's `PATH` while the plugin is enabled, so sessions and
workers call these by name. Run one with `--help` for its arguments.

## What the checks protect against

They guard against mistakes: a check skipped, a claim not backed, a commit that moved, a rule
loosened in a branch. They do not guard against a hostile worker. A worker runs as the same user
and shares the clone's git directory, so it could write gate records or move remote-tracking refs
by hand. A person merges every pull request, and that review is the security boundary.

## `factory-launch`

Makes the worker's worktree, copies and sets up what the config lists, starts Claude in a new
Herdr space with the model, effort, brief and worker settings, and waits for the first turn.

Why a script: a wrong flag order or a dropped flag changes the model or the cost without any
error.

`--stack <name>` limits the worker to the MCP servers that stack's `mcp_config` names.

A brief that still holds `[[FILL` or an HTML comment is refused. A worker that sits at a prompt,
such as the folder trust question, exits 3: a person answers it.

## `factory-gate`

Runs the configured checks on the committed branch. Records each command, exit code and commit
under `<git-common-dir>/factory/gate/`, and keeps each command's output in a log there, so only
the last lines of a failure reach the session.

Why a script: a record proves a command passed on this commit. A comment saying so does not.

It runs from the worktree's root wherever it is called. It refuses a dirty tree. A command that
moves `HEAD` or changes the tree does not pass, and a run that is killed leaves no earlier pass
standing.

## `factory-verify`

Checks a worker's tree, commits, gate records, issue comments, sensitive paths and pull request,
and prints one `PASS`, `FAIL` or `NOTE` line for each.

Why a script: the coordinator must not take a worker's word, and the checks must not vary.

It reads two lines from the worker's issue comments, `Code-review: <result>` and
`Mutation-result: red` or `survived`. Prose that mentions a review or a failure does not count, and
the last mutation result is the one that counts. The review line is required of a sensitive diff,
and of a ticket with its own PR unless `--routine` says it came from the backlog lane.

## `factory-merge`

Runs the same checks against the integration tip, fast-forwards the integration branch to the
exact commit they saw, pushes it when the config says to, and appends a line to
`<git-common-dir>/spec-runs/<branch>.tsv`, which the final report reads.

Why a script: the commit that lands must be the commit that was checked.

## `factory-stack`

A first-in, first-out lease on a local stack that the config describes.

Why a script: concurrent workers need a real lock. Two sessions that each wait for the stack to
go down both start the moment its holder tears down between reruns.

Queues live under `${XDG_STATE_HOME:-~/.local/state}/spec-factory/stack/`, one directory for
each clone URL, so every clone and worktree of a repository shares them. The lock uses `flock`,
so the command needs Linux or macOS.
