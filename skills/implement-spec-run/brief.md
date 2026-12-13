<!-- Worker brief. Copy this file, fill in every [[FILL: ...]], keep the blocks that apply and
delete the rest and every comment. factory-launch refuses a brief that still holds either. -->

Ticket #[[FILL: issue]] ([[FILL: title]]) of [[FILL: spec number, or "no spec"]], repo
[[FILL: owner/name]].

<!-- A ticket. -->
`/mattpocock-skills:implement #[[FILL: issue]]` is your first prompt. It drives test-first work and
a code review. Run it as given, not a substitute for it. This brief applies to that run.

<!-- A fix worker or a merge of the default branch: no ticket, no --prompt. Replace the two blocks
above with what to do: the findings to fix, or "merge origin/<default> into this branch and
resolve the conflicts". Skip steps 1, 2 and 6, and put the results in your final message. -->

Branch: `[[FILL: branch]]`, already checked out at the tip of `[[FILL: base]]`.

Change: what the issue says. Read also [[FILL: spec sections, decision records and earlier
tickets' comments]].

What the coordinator found in the tree, to check and complete yourself:
[[FILL: one bullet for each resolved premise, seam to reuse, trap or decision already taken]]

Ownership: [[FILL: files or areas this ticket may edit]].

<!-- Stack-touching only. -->
Stack: queue before you use the `[[FILL: stack]]` stack. Run `factory-stack -s [[FILL: stack]]
join [[FILL: name]]` now, `factory-stack -s [[FILL: stack]] wait [[FILL: name]]` in the background
before you start it, and after your last check stop the stack and run `factory-stack -s
[[FILL: stack]] release [[FILL: name]]`.

<!-- No stack. -->
Stack: none. Start no shared service. If a check needs one, ask.

## Finish

1. When the tests are green, apply the ticket's named mutation to the finished code, or pick one
   when it names none. Keep the failing run and undo the mutation.
2. Run `/mattpocock-skills:code-review` against `[[FILL: review base]]` and fix what it finds.
3. Commit with a Conventional Commits subject.
   <!-- Spec run. -->
   Use no closing keyword (`Closes`, `Fixes`, `Resolves` before an issue number) in any commit:
   the spec's one PR closes every ticket. Then merge `[[FILL: integration branch]]` into your branch
   and rerun the tests the merge touches.
   <!-- Ticket with its own PR. -->
   The commit message carries a `Closes #[[FILL: issue]]` line.
4. Run `factory-gate --base [[FILL: review base]]` on the committed branch, in the background when
   it is slow. It must end with "gate passed". Any commit after it needs another run.
5. <!-- Spec run, or a worker that is not the last on a shared branch. -->
   Do not push and do not open a PR.
   <!-- Ticket with its own PR, or the last worker on a shared branch. -->
   Push, then open a PR to the default branch with a Conventional Commits title. Write the body with
   the `mattpocock-skills:pr` skill, with a `Closes #N` line for [[FILL: each ticket on the branch]].
6. Comment on the issue with the approach, the mutation and its failing output, the gate result
   [[FILL: and whatever the repo's evidence rules require]], and out-of-scope findings under
   "Follow-ups", with the `has-followups` label on the issue when there are any. The coordinator's
   checks read two lines of that comment, each on its own line:

   ```text
   Code-review: <what it found, and what you did about it>
   Mutation-result: red
   ```

   Write `Mutation-result: survived` when no test failed. That needs a better test, not a different
   word.
7. End with a report as your final message: your branch and head commit, the PR link if you opened
   one, your time inside stack commands and your total time.

Questions: ask in your reply and end your turn, so the coordinator reads it. When blocked, comment
the blocker on the issue first. A conflict with a recorded decision goes into the issue and to the
coordinator, not into a workaround.
