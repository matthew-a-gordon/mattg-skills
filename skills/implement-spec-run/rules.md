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
| A sensitive ticket | `[sensitive].model` | `[sensitive].effort` |
| The review and fix of a ticket | the ticket's tier, or `[sensitive].model` when the diff is sensitive | the matching effort |
| A fix worker or a merge of the default branch | `[sensitive].model` | `[sensitive].effort` |
| Read-only checks: board status, CI, `gh` queries | `haiku` | default |

`default` means the launch passes no `--effort`.

## Reading the tickets

- Take blocked-by edges from GitHub's native issue dependencies. A dependency written only in a
  body is not enforced: say so in the plan.
- Check each premise a ticket cites against the tree as it is now, and note the file, line and
  function or type it rests on for the brief. Use the repo's code index when it has one, then the
  `LSP` tool, then `rg`.
- Size each ticket to finish under about 150k tokens of worker context. One that touches more than
  one seam, or more than about five files, is likely to pass that: propose its parts in the plan.
  When the human approves, file them as sub-issues with their blocked-by edges, in its place.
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

## Review and fix

The session that builds a ticket stops at its commit. A second session reviews and fixes it, so
the review starts from a small context. For each builder that settles:

1. Run `factory-verify <worktree> <N> --model <tier>`, with `--base <integration branch>` in a spec
   run and `--group` otherwise. A FAIL for the missing `Code-review:` line is expected.
2. Fill in [`review-brief.md`](review-brief.md) with the other FAIL lines, and start the session in
   the same worktree. Take the sensitive tier when the check called the diff sensitive.

   ```sh
   factory-launch review-<N> --branch <worker-branch> --base <worker-branch> \
     --model <tier> [--effort <level>] --brief <file>
   ```

3. When it settles, verify or land the ticket. A sensitive diff built below the sensitive tier
   takes `--review <the URL of the review comment>`.

Later fixes go to the review session, which has the smaller context. When only its fixes made the
diff sensitive, start `review-<N>-2` on the sensitive tier.

## What the checks read

`factory-verify` and `factory-merge` read two lines from the issue comments: `Mutation-result:`
from the builder and `Code-review:` from the review session. A session that reports the same facts
in prose is asked for the line, not excused from it.

## Commits, PRs and merging

- Commit subjects and PR titles are Conventional Commits: `type(scope): summary`.
- A person merges every PR. No agent merges into the default branch or pushes to it.

## Findings outside a ticket

A worker lists them under a "Follow-ups" heading in its issue comment and adds the
`has-followups` label. Your report links each one. File a separate issue only when the repo's
rules say to.
