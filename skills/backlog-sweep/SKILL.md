---
name: backlog-sweep
description: Build the labelled low-risk backlog, one PR per ticket.
disable-model-invocation: true
---

Turn open issues a person has marked safe into their own PRs, with no plan approval: the labels
`risk:low` and `verify:easy` are that approval. The argument is the most tickets to take, 3 when
none is given. With the argument `sort`, do *Sorting* and stop.

Read [`rules.md`](../implement-spec-run/rules.md) first and apply it throughout. Load the
`herdr-orchestrate` skill and pass its *Detect* check.

## 1. Pick

List the open issues carrying both labels. Drop each one that:

- is assigned, has an open blocker or an open PR, or waits on a person
- was written by someone without write access (`gh api repos/{owner}/{repo}/issues/<N> --jq
  .author_association` is not `OWNER`, `MEMBER` or `COLLABORATOR`): its author can change the text
  after it was labelled
- plainly reaches an area under `[sensitive]`

Take the oldest first, up to the cap. Print the list and start. With nothing to take, say so and
stop.

## 2. Launch

For each ticket, fill in [`brief.md`](../implement-spec-run/brief.md) with its backlog blocks and
the review base `origin/<default>`. Launch it as `herdr-orchestrate` says: name `ticket-<N>`,
branch `fix/<N>-<slug>` or `chore/<slug>`, base `origin/<default>`, `--model sonnet --effort
medium`, `--prompt "/mattpocock-skills:implement #<N>"`.

## 3. Check

```sh
factory-verify <worktree> <N> --model sonnet --routine
```

Send each FAIL line to the worker once. A ticket that still fails is parked. A sensitive-diff FAIL
means the ticket was sorted wrongly: remove its `risk:low` label, and review it as `rules.md` says
under *Review and fix*.

## Nobody is there to ask

This run may be unattended. A question, a prompt or a blocker parks the ticket: comment it on the
issue, remove `verify:easy`, send a `PushNotification` when the tool is available, and take the
next one.

## 4. Report

Per ticket: the PR link, or why it was parked. The human merges.

## Sorting

Read the open issues that lack the labels. Propose `risk:low` for a change that reaches nothing
under `[sensitive]` and is easy to revert. Propose `verify:easy` where a test or one command shows
it is done. Print a table with a reason per row, and apply the labels only after the human approves
it. Create a missing label with `gh label create`.
