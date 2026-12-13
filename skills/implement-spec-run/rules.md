# Rules for a run

These apply to `implement-spec-run` and `orchestrate-tickets`. The repo's own rules are in
`docs/agents/orchestration.md` when it has one, and they add to these.

## Before anything

- `git fetch origin`. The commands read `.claude/factory.toml` from the remote default branch.
  With no config there, stop and offer `repo-setup`.
- Read the config, the repo's rules, and how it tracks issues (`docs/agents/issue-tracker.md`
  when present).

## Model tiers

The human approves these with the plan table. You may raise a tier for one ticket.

| Work | Model | Effort |
|---|---|---|
| A ticket whose likely diff matches nothing under `[sensitive]` | `sonnet` | default |
| A sensitive ticket, and a code review of a sensitive diff built below that tier | `[sensitive].model` | `[sensitive].effort` |
| A fix worker or a merge of the default branch | `[sensitive].model` | `[sensitive].effort` |
| Read-only checks: board status, CI, `gh` queries | `haiku` | default |

`default` means the launch passes no `--effort`.

## Reading the tickets

- Take blocked-by edges from GitHub's native issue dependencies. A dependency written only in a
  body is not enforced: say so in the plan.
- Check each premise a ticket cites against the tree as it is now.
- For a ticket that deletes or moves files, search the repo for readers of those paths (code,
  tests, comments, docs). A reader outside the ticket's scope needs its own ticket or a wider one:
  put it in the plan.
- Where a ticket records a decision from triage, quote it in the brief. The issue's words beat
  your summary.
- A ticket is stack-touching when a check it needs uses a stack listed under `[stacks]`.

## Stack

Stack-touching workers queue with `factory-stack`; the brief carries the lines. Start the next
one only when the queue or the blocked-by edges allow. Only the human runs
`factory-stack drop`.

## Questions from workers

Answer only from written sources: the ticket, its spec, the glossary, a decision record or the
repo's rules. Quote the source. A question that conflicts with a recorded decision, changes scope,
or blocks the worker with no written answer goes to the human, with a `PushNotification` when the
tool is available.

## Long tickets

When a ticket has run for 12 hours, waits included, ask the human whether to continue, cut scope
or park it.

## Review worker

When a check says the diff is sensitive and the worker ran below the sensitive tier, start a
reviewer in the same worktree:

```sh
factory-launch review-<N> --branch <worker-branch> --base <worker-branch> \
  --model <sensitive-model> --effort <sensitive-effort> --brief <file>
```

The brief: run `/mattpocock-skills:code-review` against `<review base>`, change no file, post the
findings as a comment on issue #N, and end with the comment's URL. Send real findings to the
ticket's worker. Then verify again with `--review <url>`.

## What the checks read

`factory-verify` and `factory-merge` read a `Code-review:` line and a `Mutation-result:` line from
the worker's issue comments. A worker that reports the same facts in prose is asked for the lines,
not excused from them.

## Commits, PRs and merging

- Commit subjects and PR titles are Conventional Commits: `type(scope): summary`.
- A person merges every PR. No agent merges into the default branch or pushes to it.

## Findings outside a ticket

A worker lists them under a "Follow-ups" heading in its issue comment and adds the
`has-followups` label. Your report links each one. File a separate issue only when the repo's
rules say to.
