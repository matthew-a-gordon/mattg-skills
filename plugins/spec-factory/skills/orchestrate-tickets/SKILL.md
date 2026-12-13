---
name: orchestrate-tickets
description: Fan several ready tickets out to supervised workers in the Herdr app, serial or parallel by their blocked-by edges, combined into the fewest PRs that stay reviewable. Use only when the human asks to orchestrate, fan out or coordinate several tickets. For a whole spec landing as one PR, use implement-spec-run.
---

Coordinate a set of ready issues through supervised workers, one ticket per worker.

Read [`rules.md`](../implement-spec-run/rules.md) first and apply it throughout. Load the
`herdr-orchestrate` skill and pass its *Detect* check.

## 1. Build the graph and the groups

Take the tickets the human names. Drop one that is waiting on the human or assigned to someone
else, and say why. For each, record blocked-by edges, stack flag, model tier, effort and the files
it will likely touch.

Group two or more tickets into one PR only when all of these hold:

- They edit the same files or component, or one is blocked by the other.
- None is sensitive and none adds a migration. Each of those gets its own PR, so it can be
  accepted or reverted alone.
- Together they stay under about 400 changed lines and 10 files.

Everything else gets its own PR. Done when every ticket has edges, a stack flag, a tier, a size
and a group.

## 2. Show the plan

Print one table: ticket, edges, stack, model, effort, PR group. Give the reason for every group of
two or more, and for each ticket left alone that shares a file with another. Flag a PR certain to
conflict, such as two that regenerate one file. List each ticket you propose to split, with its
parts, and say how many workers run at once. Wait for the human's approval.

## 3. Launch

For each ready ticket, fill in [`brief.md`](../implement-spec-run/brief.md) with the review base
`origin/<default>`, and launch it as `herdr-orchestrate` says, with name `ticket-<N>` and
`--prompt "/mattpocock-skills:implement #<N>"`.

- **Its own PR:** branch `fix/<N>-<slug>`, `feat/<slug>` or `chore/<slug>`, base `origin/<default>`.
- **A group:** one branch for the group. The first worker takes base `origin/<default>`. Each later
  one starts after the one before has passed step 5, with the same branch as both `--branch` and
  `--base`, which reuses the worktree. Only the last ticket's review session pushes and opens the
  PR, with a `Closes #N` line for every ticket.

Done when every ready worker's launch exited 0.

## 4. Coordinate

Wait as `herdr-orchestrate` says. A `blocked` worker, or an `idle` one whose last message is a
question, is answered as `rules.md` says.

## 5. Review and verify each ticket

When a builder settles, start its review as `rules.md` says under *Review and fix*. When the review
session settles, verify:

```sh
factory-verify <worktree> <N> --model <tier> [--group] [--review <url>]
```

`--group` is for a ticket that is not the last on its branch. Send each FAIL line to the review
session, so files change only through workers. For the sensitive-diff line, see *Review and fix*
in `rules.md`. Read the issue comments yourself for what the command cannot judge: whether the
review found nothing open, and whether each claim has a check behind it.

After each ticket of a group, check `git diff --stat origin/<default>...HEAD` against the size
limit. A group past it splits there: its review session pushes and opens the PR, and the remaining
tickets get their own branch.

Done when every ticket has a passing verify or a named blocker.

## 6. Report

Per ticket: outcome, PR link, `gh pr checks` state, model, stack time against total time, and
links to any `has-followups` comment. A pending check is still running, not failed. When the
tickets came from a parent spec, say that it stays open until the last PR merges. List each
worker's address and worktree as `herdr-orchestrate` says under *Release*.
