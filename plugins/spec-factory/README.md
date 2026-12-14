# spec-factory

A Claude Code plugin that runs a spec's tickets through supervised Claude Code workers in the
Herdr app, one git worktree per worker. Its commands launch, gate, verify and merge each worker's
work. A person merges every pull request.

A coordinator session reads the spec and its tickets, shows you a plan, and starts a worker for
each ticket whose blockers are done. Each worker builds its ticket test-first and stops at its
commit. A ticket that touches something sensitive is reviewed and fixed by a second session with a
fresh context. The coordinator lands only what the checks pass, on one integration branch, reviews
the whole spec, and opens one pull request.

## Requirements

- Claude Code, on Linux or macOS
- The [Herdr](https://herdr.dev) app, with `hc` on your `PATH`
- `git`, the GitHub CLI `gh` signed in, and Python 3.11 or later
- The `mattpocock-skills` plugin. The workers build with its `implement` skill
- A repository on GitHub with its tickets as issues

The plugin has a `bin/` directory, so it works in Claude Code only, not in claude.ai chat or
Cowork.

## Install

Add the `mattpocock` marketplace first. Without it the install finishes, and the plugin then
fails to load for want of its dependency.

```text
/plugin marketplace add mattpocock/skills
/plugin marketplace add workandthrive-ai/mattg-skills
/plugin install spec-factory@mattg-skills
```

## Set up a repository

Run `/spec-factory:repo-setup` in it. It writes `.claude/factory.toml`, the repository's own
rules, and the settings that offer the plugin to your teammates, and opens a pull request. Each
teammate still installs the plugin once, and that install covers the repository's git worktrees.

If the repository pins its tools, for example with mise, set
[`[shell] prefix`](docs/config.md#shell) in that file. The gate, worktree setup, verify checks and
stack probes then run with the pinned tools. A worker's own Claude session is not affected.

Trust the repository in Claude Code before the first run. A worker started in one you have not
trusted stops at the trust prompt, and `factory-launch` exits 3 for you to answer it.

The [config reference](docs/config.md) lists every setting. The config is read from the default
branch, so it takes effect once you merge it.

Workers can start with fewer plugins and connectors than your own sessions. Copy
[`templates/worker-settings.json`](templates/worker-settings.json) to
`~/.claude/worker-settings.json` and edit it. `factory-launch` passes it when it exists.

## Use

| Ask for | Skill |
|---|---|
| A whole spec as one pull request | `spec-factory:implement-spec-run` |
| Several tickets as their own pull requests | `spec-factory:orchestrate-tickets` |
| The low-risk backlog, without a plan approval | `/spec-factory:backlog-sweep` |
| Workers in Herdr, for anything else | `spec-factory:herdr-orchestrate` |
| A new repository's config | `/spec-factory:repo-setup` |

### The backlog lane

`/spec-factory:backlog-sweep sort` proposes the `risk:low` and `verify:easy` labels for your open
issues. `/spec-factory:backlog-sweep 3` then builds up to three of them, one pull request each. A
ticket that fails a check, or turns out to touch something sensitive, is parked with no pull
request.

To run it nightly, start it in a Herdr terminal from your own scheduler, such as cron, on the
machine that runs Herdr. A cloud schedule cannot reach Herdr. Run the sweep by hand first. A
crontab line, with your own login shell:

```sh
0 1 * * * /bin/zsh -lic 'hc run --bg --cwd <repo> -- /bin/zsh -lic "claude --model sonnet --permission-mode auto \"/spec-factory:backlog-sweep 3\""'
```

Both shells are needed. The first finds `hc`, and the second finds `claude`, which Herdr on its
own may not. The session stays open when the sweep finishes, so close it and its workers when you
have merged.

## Commands

| Command | Does | Why it is a script |
|---|---|---|
| `factory-launch` | Makes a worktree and starts a worker in it | A dropped flag changes the model or cost with no error |
| `factory-gate` | Runs the repo's checks and records the results | A record proves a command passed; a comment does not |
| `factory-verify` | Checks a worker's branch, comment and PR | The coordinator must not take a worker's word |
| `factory-merge` | Verifies and lands a worker | The commit that lands must be the commit that was checked |
| `factory-stack` | Leases a shared local stack in order | Concurrent workers need a real lock |

[More on each command](docs/scripts.md), including what the checks do not protect against.

## Update

Auto-update is off by default for this marketplace. Turn it on under `/plugin`, Marketplaces, or
update by hand:

```sh
claude plugin marketplace update mattg-skills
claude plugin update spec-factory@mattg-skills
```

There are no version numbers. Every commit on `main` is a release.

## Remove

```sh
claude plugin uninstall spec-factory@mattg-skills
claude plugin marketplace remove mattg-skills
```

A repository keeps `.claude/factory.toml` and its settings entries until you delete them. The
commands keep their gate records and run ledgers inside each clone's git directory, and their
stack queues under `~/.local/state/spec-factory/`.

## Develop

See the repository's [contributing rules](https://github.com/workandthrive-ai/mattg-skills/blob/main/CONTRIBUTING.md)
and the [decisions](docs/decisions.md) behind the design.

## License

[Apache-2.0](LICENSE)
