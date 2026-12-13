# Decisions

The process is the same in every repository. Only commands, paths and a few rules differ, and
those live in each repository's config.

## Backends

- Runs a person watches use the Herdr app. There is no second backend.
- The one unattended job in the plugin is the backlog lane. Your scheduler starts it in a Herdr
  terminal. Other unattended jobs run headless `claude` and are outside this plugin.

## The loop

- One worktree and one worker per ticket, launched with `/mattpocock-skills:implement #N`.
- A ticket shows test-first work, a named mutation that failed and a passing gate.
- Review follows risk. A sensitive ticket in a spec run gets a review of its own, and every spec is
  reviewed whole before its PR. A ticket with its own PR is always reviewed, except a backlog one.
  A backlog ticket that turns out sensitive is parked: an unattended run does not review its way
  past a wrong label.
- A review is a second session. In the builder's session it would run at its largest context.
- A ticket is sized to finish under about 150k tokens of context. A larger one is split.
- A spec lands verified fast-forwards on one integration branch and opens one PR.
- A person merges every PR. Every change goes through a PR, documentation included.
- Commit subjects and PR titles are Conventional Commits. This is an instruction, with no hook.
- A spec closes only when all its tickets landed. Otherwise the PR says `Part of #N`.
- A script lands each worker. No agent does it by hand.
- Small tickets share a PR, up to about 400 changed lines and 10 files.
- Fix workers run on the sensitive tier. Routine work runs on Sonnet at medium effort, and the
  coordinator needs no more than Sonnet.
- One lease command orders the use of a shared stack.
- Findings outside a ticket go in its issue comment, with the `has-followups` label.
- Branches are `fix/`, `feat/` or `chore/`.

## The plugin

- The repository is the `mattg-skills` marketplace, and each plugin has its own folder under
  `plugins/`. `bin/` puts the commands on the Bash tool's path.
- Neither manifest sets a `version`, so each commit on `main` is an update. CI on `main` is what
  protects the machines that update.
- `claude plugin validate --strict` treats a missing `version` as a failure, so
  `.github/validate.py` runs it and allows that one warning.
- Nothing is pinned: no version, ref or sha.
- The config comes from the default branch, never from a worker's worktree.
- A repository's tool environment is named in its config, as a `[shell] prefix`. The plugin does
  not detect one, so it is not tied to any tool manager.
