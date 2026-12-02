import re
import unittest
from pathlib import Path

import tests.fakes  # noqa: F401  (puts src/ on the path)

import steinmetz_cli

ROOT = Path(__file__).resolve().parents[1]


class Cli(unittest.TestCase):
    def test_every_task_target_exists_and_is_packaged(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        listed = set(re.findall(r'"(\w+)"', text.split("py-modules", 1)[1].split("]", 1)[0]))
        for task, (_desc, target) in steinmetz_cli.TASKS.items():
            if target.endswith(".py"):
                self.assertTrue((ROOT / target).is_file(), task)
            else:
                self.assertTrue((ROOT / "src" / f"{target}.py").is_file(), task)
                self.assertIn(target, listed, f"{target} missing from py-modules")
                self.assertTrue(callable(getattr(__import__(target), "main")), task)

    def test_unknown_task(self):
        self.assertEqual(steinmetz_cli.main(["nope"]), 2)


if __name__ == "__main__":
    unittest.main()
