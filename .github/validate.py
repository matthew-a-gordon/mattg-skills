#!/usr/bin/env python3
"""Run `claude plugin validate --strict` on the marketplace and each plugin.

Fail on anything but the missing version.

Why a script: `--strict` turns the "No version specified" warning into a failure, and each
plugin leaves `version` unset on purpose so that each commit is an update. CI needs every other
warning to fail, so the report has to be read field by field.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def problems(report):
    found = []
    for entry in [report["manifest"], *report["contents"]]:
        for error in entry["errors"]:
            found.append(f"{entry['file']}: {error['path']}: {error['message']}")
        for warning in entry["warnings"]:
            if not warning["message"].startswith("No version specified"):
                found.append(f"{entry['file']}: {warning['path']}: {warning['message']}")
    directory = report.get("directory") or {}
    for finding in directory.get("findings", []):
        if finding.get("blocking"):
            found.append(f"{finding.get('file')}: {finding.get('message')}")
    # `failure` also carries "--strict treats warnings as errors", so only `incomplete` counts.
    if directory.get("incomplete"):
        found.append(f"the plugin directory checks did not finish: {directory.get('failure')}")
    return found


def validate(path, profile):
    done = subprocess.run(
        ["claude", "plugin", "validate", str(path), "--strict", "--json", *profile],
        capture_output=True,
        text=True,
    )
    try:
        return problems(json.loads(done.stdout))
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        return [f"could not read the validator's report ({error!r}):\n{done.stdout}{done.stderr}"]


def main():
    failed = False
    plugins = sorted((ROOT / "plugins").iterdir())
    # The directory's own checks take a plugin folder, not a marketplace.
    for path, profile in [(ROOT, []), *((plugin, ["--profile", "directory"]) for plugin in plugins)]:
        name = "marketplace" if path == ROOT else path.relative_to(ROOT).as_posix()
        found = validate(path, profile)
        for problem in found:
            print(f"{name}: {problem}")
        if not found:
            print(f"{name}: validation passed")
        failed = failed or bool(found)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
