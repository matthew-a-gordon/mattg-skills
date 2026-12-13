import sys
import unittest

from support import ROOT

sys.path.insert(0, str(ROOT / "lib"))

from spec_factory import config  # noqa: E402


class Templates(unittest.TestCase):
    def test_the_config_template_parses(self):
        parsed = config.parse((ROOT / "templates" / "factory.toml").read_text())
        self.assertTrue(parsed.gate)
        self.assertTrue(parsed.push)

    def test_the_config_template_with_every_example_enabled_parses(self):
        lines = (ROOT / "templates" / "factory.toml").read_text().splitlines()
        enabled = []
        for line in lines:
            bare = line.removeprefix("# ")
            if line.startswith("# ") and (bare.startswith("[") or " = " in bare):
                line = bare
            enabled.append(line)
        parsed = config.parse("\n".join(enabled))
        self.assertTrue(parsed.gate_when and parsed.evidence and parsed.stacks and parsed.checks)
        self.assertTrue(parsed.shell_prefix)


if __name__ == "__main__":
    unittest.main()
