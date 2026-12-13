"""Land one verified spec-run worker on the integration branch and record it.

Exit status: 1 a check failed, 2 usage, 3 the worker moved during the checks or does not
fast-forward, 4 the integration worktree is not usable, 5 the push failed and the integration
branch is back where it was.
"""

from .common import Refusal, common_dir, default_ref, dirty_files, git
from .verify import verify

COLUMNS = ["issue", "branch", "commit", "model", "stack", "total", "followups", "evidence",
           "review"]


def merge(integration, worker, issue, config, model, review=None, stack="-", total="-"):
    default = default_ref(integration)
    target = git(integration, "branch", "--show-current").strip()
    if target in ("", default.partition("/")[2]):
        raise Refusal(4, f"{integration} is on '{target or 'a detached head'}', not an "
                         "integration branch")
    if dirty_files(integration, config.ignore_dirty):
        raise Refusal(4, f"{integration} has uncommitted changes")

    if config.push:
        if git(integration, "fetch", "-q", "origin", check=False).returncode != 0:
            raise Refusal(4, "could not fetch origin")
        if git(integration, "merge", "-q", "--ff-only", f"origin/{target}",
               check=False).returncode != 0:
            raise Refusal(4, f"{target} has no origin/{target} to fast-forward to: push it first, "
                             "or resolve the divergence")
    before = git(integration, "rev-parse", "HEAD").strip()
    if config.push and before != git(integration, "rev-parse", f"origin/{target}").strip():
        raise Refusal(4, f"{target} holds commits that origin/{target} does not, which nothing "
                         "has verified")

    # The commit that lands is the one the checks saw: the worker's session is still open.
    commit = git(worker, "rev-parse", "HEAD").strip()
    report = verify(worker, issue, config, default, base=target, model=model, review=review)
    if report.failed:
        return 1

    branch = git(worker, "branch", "--show-current").strip()
    if commit != git(worker, "rev-parse", "HEAD").strip():
        raise Refusal(3, f"{branch} moved while it was checked: run this again once the worker "
                         "has settled")
    if git(integration, "merge-base", "--is-ancestor", target, commit, check=False).returncode != 0:
        raise Refusal(3, f"{branch} does not fast-forward {target}: send it back to its worker")
    if git(integration, "merge", "-q", "--ff-only", commit, check=False).returncode != 0:
        raise Refusal(4, f"git could not fast-forward {target} in {integration}")
    if config.push and git(integration, "push", "-q", "origin", target, check=False).returncode != 0:
        git(integration, "reset", "-q", "--keep", before)
        raise Refusal(5, f"the push of {target} failed, so it is back at {before[:12]}")

    ledger = common_dir(integration) / "spec-runs" / f"{target.replace('/', '-')}.tsv"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    row = [str(issue) if issue is not None else "-", branch, commit, model, stack, total,
           "yes" if report.followups else "no", report.evidence or "-", review or "-"]
    header = "" if ledger.exists() and ledger.stat().st_size else "\t".join(COLUMNS) + "\n"
    with open(ledger, "a") as out:
        out.write(header + "\t".join(value.replace("\t", " ") for value in row) + "\n")
    print(f"merged {branch} into {target} at {commit}, recorded in {ledger}")
    return 0
