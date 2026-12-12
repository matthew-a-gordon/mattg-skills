import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    return json.loads((ROOT / ".claude-plugin" / name).read_text())


class Manifests(unittest.TestCase):
    def test_neither_manifest_sets_a_version(self):
        self.assertNotIn("version", load("plugin.json"))
        for entry in load("marketplace.json")["plugins"]:
            self.assertNotIn("version", entry)

    def test_no_dependency_is_pinned(self):
        for dependency in load("plugin.json")["dependencies"]:
            self.assertNotIn("version", dependency)

    def test_every_dependency_marketplace_is_allowed(self):
        allowed = load("marketplace.json")["allowCrossMarketplaceDependenciesOn"]
        for dependency in load("plugin.json")["dependencies"]:
            self.assertIn(dependency["marketplace"], allowed)


if __name__ == "__main__":
    unittest.main()
