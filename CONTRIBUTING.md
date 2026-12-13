# Contributing

Claude Code does not load a plugin's root `CLAUDE.md`, so the rules for contributors are here.

The repository is the `mattg-skills` marketplace. Each plugin is a folder under `plugins/` with its
own manifest, tests, documentation and license, and `.claude-plugin/marketplace.json` lists it.

## Rules

- Every change goes through a pull request, documentation included. A person merges it.
- Commit subjects and pull request titles are Conventional Commits: `type(scope): summary`.
- This repository is public. Examples, fixtures and documentation use made-up project names,
  paths and people.
- Neither manifest sets a `version`, so each commit on `main` reaches every user who updates.
- Never pin a plugin or marketplace to a version, ref or sha.
- A step becomes a script only when an instruction cannot do it reliably. Every script's header
  says `Why a script:`, and a test fails one that does not.
- Python 3.11 or later, standard library only.

## Checks

Run both before you push. CI runs the same two.

```sh
python3 -m unittest discover -s plugins/spec-factory/tests
python3 .github/validate.py
```

`validate.py` runs `claude plugin validate --strict` on the marketplace and on each plugin, and
allows one warning, the missing `version`.
