# mattg-skills

Matt Gordon's Claude Code plugins, in one marketplace.

| Plugin | What it does |
|---|---|
| [`spec-factory`](plugins/spec-factory/README.md) | Runs a spec's tickets through supervised Claude Code workers in Herdr |

## Install

Add the `mattpocock` marketplace first. `spec-factory` depends on a plugin in it.

```text
/plugin marketplace add mattpocock/skills
/plugin marketplace add matthew-a-gordon/mattg-skills
/plugin install spec-factory@mattg-skills
```

Each plugin's README says what it needs and how to update or remove it.

## Develop

```sh
python3 -m unittest discover -s plugins/spec-factory/tests
python3 .github/validate.py
claude --plugin-dir plugins/spec-factory
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE)
