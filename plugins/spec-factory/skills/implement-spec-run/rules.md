# Rules for a run

These apply to `implement-spec-run`, `orchestrate-tickets` and `backlog-sweep`. The repo's own rules are in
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
| A ticket whose likely diff matches nothing under `[sensitive]` | `sonnet` | `medium` |
| Building a sensitive ticket | `[sensitive].build_model`, or `[sensitive].model` when unset | `[sensitive].effort` |
| The review and fix of a ticket | the ticket's tier, or `[sensitive].model` when the diff is sensitive | the matching effort |
| A fix worker or a merge of the default branch | `[sensitive].model` | `[sensitive].effort` |
| Read-only checks: board status, CI, `gh` queries | `haiku` | default |

`default` means the launch passes no `--effort`.

You, the coordinator, need no more than Sonnet. On a larger model, say so with the plan, so the
human can switch with `/model` before approving.

## Reading the tickets

- Take blocked-by edges from GitHub's native issue dependencies. A dependency written only in a
  body is not enforced: say so in the plan.
- Check each premise a ticket cites against the tree as it is now, and note the file, line and
  function or type it rests on for the brief. Find them with `rg -n`, and use the `LSP` tool's
  findReferences when a name is too common for that.
- Size each ticket to finish under about 150k tokens of worker context. One that touches more than
  one seam, or more than about five files, is likely to pass that: propose its parts in the plan.
  When the human approves, file them as sub-issues with their blocked-by edges, in its place.
- For a ticket that deletes or moves files, search the repo for readers of those paths (code,
  tests, comments, docs). A reader outside the ticket's scope needs its own ticket or a wider one:
  put it in the plan.
- Where a ticket records a decision from triage, quote it in the brief. The issue's words beat
  your summary.
- A ticket is stack-touching when a check it needs uses a stack listed under `[stacks]`.

## Width

The plan says how many workers run at once: every ready ticket, unless the human sets a lower
number.

## Stack

Stack-touching workers queue with `factory-stack`; the brief carries the lines. Launch each with
`--stack <name>`, its review session too, so it gets only the MCP servers the config names for that
stack. Start the next one only when the queue or the blocked-by edges allow. Only the human runs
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

The session that builds a ticket stops at its commit. A review is a second session, so it starts
from a small context. Which tickets get one:

| Ticket | Review of its own | Its check |
|---|---|---|
| In a spec run | Only when `factory-merge` asks: a sensitive diff, or `[review] every_ticket` | `factory-merge` |
| With its own PR | Always | `factory-verify --group` on the builder, then `factory-verify` |
| From the backlog lane | Never: a diff that turns out sensitive parks the ticket | `factory-verify --routine` |

A check asks for a review with a FAIL for the missing `Code-review:` line. To start one:

1. Fill in [`review-brief.md`](review-brief.md) with the other FAIL lines.
2. Launch it in the builder's worktree, on the sensitive tier when the check called the diff
   sensitive:

   ```sh
   factory-launch review-<N> --branch <worker-branch> --base <worker-branch> \
     --model <tier> [--effort <level>] [--stack <name>] --brief <file>
   ```

3. When it settles, check again. A sensitive diff built below the sensitive tier takes
   `--review <the URL of the review comment>`.

Later fixes go to the review session, which has the smaller context. A ticket with no review
session takes its fixes itself. When only a review's fixes made the diff sensitive, start
`review-<N>-2` on the sensitive tier.

## What the checks read

`factory-verify` and `factory-merge` read two lines from the issue comments: `Mutation-result:`
from the builder and `Code-review:` from the review session. A session that reports the same facts
in prose is asked for the line, not excused from it.

## Commits, PRs and merging

- Commit subjects and PR titles are Conventional Commits: `type(scope): summary`.
- A person merges every PR. No agent merges into the default branch or pushes to it.

## Tickets that fail

A ticket that ends blocked or abandoned gets an entry for the repo's `IMPOSSIBLE.md`, when it has
one: the prompt, the context and why it failed. In a spec run the fix worker adds it to the
integration branch. Otherwise put the entry in your report.

## Findings outside a ticket

A worker lists them under a "Follow-ups" heading in its issue comment and adds the
`has-followups` label. Your report links each one. File a separate issue only when the repo's
rules say to.
