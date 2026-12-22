# SPDX-License-Identifier: Apache-2.0
"""Tests of scripts/test_variant.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import test_variant  # noqa: E402


class Environment(unittest.TestCase):
    def test_the_variables_of_a_workflow_run_are_removed(self):
        cleaned = test_variant.clean_environment(
            {"GITHUB_TOKEN": "x", "RUNNER_OS": "Linux", "PATH": "/bin", "HOME": "/h"}
        )
        self.assertEqual(cleaned, {"PATH": "/bin", "HOME": "/h"})


class Commands(unittest.TestCase):
    def test_the_order_ends_with_setup_and_check(self):
        steps = test_variant.commands("website", Path("/tmp/x/demo"))
        names = [step[0][0] if step[0][0] != sys.executable else "new_repo" for step in steps]
        self.assertEqual(names, ["new_repo", "git", "git", "git", "mise", "mise"])
        self.assertEqual(steps[-1][0], ["mise", "exec", "--", "task", "check"])
        self.assertIn("--signoff", steps[3][0])
        self.assertEqual(steps[0][0][steps[0][0].index("--variant") + 1], "website")

    def test_each_variant_has_its_name_and_arguments(self):
        cases = {
            "go-cli": ("demo-tool", ["--homebrew", "yes"]),
            "go-library": ("demo-client-go", []),
            "website": ("demo", []),
        }
        for variant, (name, extra) in cases.items():
            with self.subTest(variant=variant):
                command = test_variant.commands(variant, Path("/tmp/x"))[0][0]
                self.assertEqual(command[command.index("--name") + 1], name)
                self.assertEqual(command[command.index("--target") + 2 :], extra)

    def test_the_wrong_number_of_arguments_is_wrong_usage(self):
        self.assertEqual(test_variant.main([]), 2)


if __name__ == "__main__":
    unittest.main()
