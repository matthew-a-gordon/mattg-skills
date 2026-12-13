---
name: implement-spec-run
description: Implement a whole spec and its tickets on one integration branch through supervised workers in the Herdr app, ending in a single PR. Use only when the human asks to implement a spec with workers. For an ad-hoc set of tickets that land as their own PRs, use orchestrate-tickets.
---

Implement a spec, a parent issue with sub-issue tickets, as one unit: workers build tickets in
parallel where the blocked-by edges allow, their work lands on one integration branch, and one PR
carries the whole spec. This is `mattpocock-skills:implement-spec` with supervised workers in place
of subagents.

Read [`rules.md`](rules.md) first and apply it throughout. Load the `herdr-orchestrate` skill and
pass its *Detect* check.

## 1. Build the task graph

Read the spec and its sub-issues. For every ticket record its blocked-by edges, stack flag, model
tier, effort and size, as `rules.md` says under *Reading the tickets*. Done when every ticket has
all five and the frontier (tickets with no open blocker) is known.

## 2. Show the plan

Print one table: ticket, edges, stack, model, effort, and the integration branch name
`feat/<spec-slug>`. Under it, list each ticket you propose to split, with its parts, and say how
many workers run at once. Wait for the human's approval before creating anything.

## 3. Create the integration branch

From the main checkout, make one worktree for the run with no worker in it, beside the workers'
worktrees:

```sh
git worktree add --no-track -b feat/<spec-slug> <dir> origin/<default>
```

With `integration.push = true`, run `git push -u origin feat/<spec-slug>` from it. Then copy the
files and run the commands under `[worktree]` in it. Done when the worktree is on the branch, ready,
and its path is recorded.

## 4. Dispatch the frontier

For each ready ticket, fill in [`brief.md`](brief.md) and launch it as `herdr-orchestrate` says,
with these values: name `ticket-<N>`, branch `feat/<spec-slug>-t<N>`, base `feat/<spec-slug>` (the
local branch), and `--prompt "/mattpocock-skills:implement #<N>"`. In the brief the review base and
integration branch are both `feat/<spec-slug>`. Mark the ticket in progress where the repo tracks
that. Done when every frontier worker's launch exited 0.

## 5. Coordinate and land

Wait as `herdr-orchestrate` says. A worker is settled when its agent is `idle` or `done` and its
final message carries the report the brief asks for.

For each settled builder, one call. A routine ticket lands on it. One that needs a review of its
own fails it, and you start the review as `rules.md` says under *Review and fix*, then call again.
`--stack` and `--total` add up the times of every session on the ticket:

```sh
factory-merge <integration-worktree> <worker-worktree> <N> --model <tier> \
  --stack <time> --total <time> [--review <url>]
```

| Exit | Meaning | Do |
|---|---|---|
| 0 | Landed and recorded | Dispatch every ticket whose blockers have now all landed, from the new tip |
| 1 | A check failed | A missing `Code-review:` line starts a review. Send other FAIL lines to the review session, or to the builder when there is none |
| 3 | The worker moved, or no longer fast-forwards | Wait for it to settle, or have the ticket's last session merge the integration tip, rerun the tests, run the gate and report again |
| 4 | The integration worktree is not usable | Fix that before anything else lands |
| 5 | The push failed | The branch is back where it was. Fix the cause and run it again |

A ticket starts when its blockers have landed, not when their workers report done. Done when every
ticket has landed or has a named blocker commented on its issue.

## 6. Review the whole

1. If the default branch has moved, launch `spec-<spec>-main` on `feat/<spec-slug>-main` with no
   `--prompt` to merge `origin/<default>`, and land it with `-` for the issue.
2. In the integration worktree, run `factory-gate` (its diff is the whole spec) and any lanes the
   repo's rules add for a whole change.
3. Run `/mattpocock-skills:code-review` against `origin/<default>`. This is the only review a
   routine ticket gets. Run it on a sensitive-tier worker when the diff touches anything
   sensitive.
4. Send every in-scope finding to one fix worker, `spec-<spec>-fix` on `feat/<spec-slug>-fix`, with
   no `--prompt`. Land it with `-`, then run the gate again.

A run worker with no ticket has no issue to comment on, so read its final message before landing
it. Done when the gate passes on the integration tip and the review has no open in-scope finding.

## 7. Open the PR

Push the integration branch if it is not on the remote yet, and open one PR to the default branch.
Write the body with `mattpocock-skills:pr`, from the whole diff and the tickets' comments. Under it
put one `Closes #N` line for each landed ticket, and `Closes #<spec>` only when every sub-issue
landed. Otherwise write `Part of #<spec>`. The human merges.

## 8. Report

From the run ledger (`<git-common-dir>/spec-runs/feat-<spec-slug>.tsv`, one line per landing) and
the issues of tickets that did not land: the PR link; per ticket its outcome, model, stack time
against total time and evidence comment; the review result; and every `has-followups` comment. List
each worker's address and worktree as `herdr-orchestrate` says under *Release*. The worktrees stay
until the human merges.
