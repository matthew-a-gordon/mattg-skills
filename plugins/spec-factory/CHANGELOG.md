# Changelog

The plugin has no version numbers. Every commit on `main` is a release.

## 2026-12-14

- The repository moved to `workandthrive-ai/mattg-skills`. The marketplace and plugin names are the
  same. On each machine, change the `mattg-skills` source in `~/.claude/settings.json` to the new
  repository, then run `claude plugin marketplace add workandthrive-ai/mattg-skills`. Change the
  same entry in each repo's `.claude/settings.json`.

## 2026-12-13

- Briefs and the coordinator's rules now search with `rg -n` first and use `LSP` only for names too
  common for it. They no longer name a code index: a repo that has one says so in its `CLAUDE.md`.
- `[shell] prefix` in `factory.toml` runs the gate, setup, verify and stack commands inside the
  repo's tool environment, such as `mise exec --`. **Update the plugin on every machine before a
  repo adds the key**: an older plugin refuses it.
- **Reinstall needed.** The repository is now `matthew-a-gordon/mattg-skills`, the marketplace is
  `mattg-skills` and the plugin is in `plugins/spec-factory/`. Remove the `spec-factory`
  marketplace, add the new one and install `spec-factory@mattg-skills`.

## 2026-12-12

- The `backlog-sweep` skill. Review by risk, a smaller build model for sensitive tickets, MCP limits
  for stack workers, and `factory-verify --routine`.
- Smaller worker context: tickets are sized and split, briefs name files and lines and say how to
  search, and a fresh session reviews and fixes each ticket.
- The five commands, the four skills, the worker brief and the templates.
