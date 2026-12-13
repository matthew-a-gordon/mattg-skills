import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent


def load(path):
    return json.loads(path.read_text())


MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
PLUGIN = ROOT / ".claude-plugin" / "plugin.json"


class Manifests(unittest.TestCase):
    def test_the_marketplace_lists_every_plugin_folder(self):
        entries = load(MARKETPLACE)["plugins"]
        self.assertEqual(sorted(entry["source"] for entry in entries),
                         sorted(f"./plugins/{path.name}" for path in (REPO / "plugins").iterdir()))
        for entry in entries:
            manifest = load(REPO / entry["source"] / ".claude-plugin" / "plugin.json")
            self.assertEqual(manifest["name"], entry["name"])

    def test_the_settings_template_names_this_marketplace(self):
        name = load(MARKETPLACE)["name"]
        settings = load(ROOT / "templates" / "claude-settings.json")
        plugin = load(PLUGIN)
        self.assertIn(f"{plugin['name']}@{name}", settings["enabledPlugins"])
        self.assertEqual(settings["extraKnownMarketplaces"][name]["source"]["repo"],
                         plugin["repository"].removeprefix("https://github.com/"))

    def test_neither_manifest_sets_a_version(self):
        self.assertNotIn("version", load(PLUGIN))
        for entry in load(MARKETPLACE)["plugins"]:
            self.assertNotIn("version", entry)

    def test_no_dependency_is_pinned(self):
        for dependency in load(PLUGIN)["dependencies"]:
            self.assertNotIn("version", dependency)

    def test_every_dependency_marketplace_is_allowed(self):
        allowed = load(MARKETPLACE)["allowCrossMarketplaceDependenciesOn"]
        for dependency in load(PLUGIN)["dependencies"]:
            self.assertIn(dependency["marketplace"], allowed)


if __name__ == "__main__":
    unittest.main()
