---
name: repo-setup
description: Set a repository up for spec-factory runs.
disable-model-invocation: true
---

Write one repository's spec-factory config and open it as a PR. Templates are in
`${CLAUDE_PLUGIN_ROOT}/templates/`, and the config reference is
`${CLAUDE_PLUGIN_ROOT}/docs/config.md`. Read the reference first.

Work on a new branch. Everything here reaches the default branch through a PR the human merges.

## 1. Learn the repo

Find, from the files and CI workflows, not from memory:

- the commands a change must pass, and which run only for some paths
- what a fresh worktree needs: untracked files to copy, dependencies to install
- whether the repo pins its tools, as with `mise.toml`, a flake or `.envrc`. If it does, propose a
  `[shell] prefix`, such as `["mise", "exec", "--"]`, and ask whether the files that pin them
  belong in `sensitive.paths`, since a branch that changes one changes what the gate runs
- the sensitive areas: auth, tenancy, data migrations, money, anything a mistake cannot undo
- local services that only one worktree can use at a time, and the MCP servers that work on each
  needs
- whether pushing a branch deploys or bills anything
- orchestration skills, scripts and rules the repo already has

Done when each has an answer or a question for the human.

## 2. Agree the config

Show the proposed `.claude/factory.toml` and the questions. A sensitive list that is too short lets
risky work land unreviewed, so ask about each area you are unsure of. Wait for the human's answers.

## 3. Write the files

- `.claude/factory.toml`, from `templates/factory.toml`. Then run
  `factory-gate --check-config .claude/factory.toml`, and `factory-gate` itself on the committed
  branch once the config is merged.
- `docs/agents/orchestration.md`: only the rules this repo alone has. The shared process is the
  plugin's.
- `CLAUDE.md`: one line saying commit subjects and PR titles are Conventional Commits. The plugin's
  skills load only when invoked, and ordinary sessions need the rule too. Where it asks for design
  approval on each ticket, propose that approving a spec and its test seams covers its tickets,
  that the backlog lane needs none, and that architecture and schema changes keep their own.
- `IMPOSSIBLE.md`, if the human wants it: tasks agents failed at, to try again on a newer model.
- `.claude/settings.json`: merge in `templates/claude-settings.json`, so a teammate is offered the
  plugin. Each person still installs it once.
- `.github/dependabot.yml`, from `templates/dependabot.yml`, if the human wants it.

Where the repo has its own copies of the orchestration skills or scripts, list them and delete them
only on the human's word, in the same PR.

## 4. Finish

Create the label the workers use: `gh label create has-followups`. When the human wants the
backlog lane, also create `risk:low` and `verify:easy`. Open the PR. After the human
merges it, the next run reads the config from the default branch.

Tell the human that `${CLAUDE_PLUGIN_ROOT}/templates/worker-settings.json` is a starting point for
`~/.claude/worker-settings.json` when they have none. That file is theirs: leave it to them.
