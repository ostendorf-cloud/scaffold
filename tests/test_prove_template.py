# SPDX-License-Identifier: Apache-2.0
"""Tests of scripts/prove_template.py."""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import new_repo  # noqa: E402
import prove_template  # noqa: E402


class Environment(unittest.TestCase):
    def test_the_variables_of_a_workflow_run_are_removed(self):
        cleaned = prove_template.clean_environment(
            {
                "GIT_DIR": "outer",
                "CI": "true",
                "HEAD": "other",
                "BASE": "main",
                "GITHUB_TOKEN": "x",
                "RUNNER_OS": "Linux",
                "PATH": "/bin",
                "HOME": "/h",
            }
        )
        self.assertEqual(cleaned, {"PATH": "/bin", "HOME": "/h"})


class Commands(unittest.TestCase):
    def test_the_script_of_the_copy_runs_in_place(self):
        command = prove_template.commands("demo-public", Path("/tmp/x"))[0]
        self.assertEqual(command[1], str(Path("/tmp/x/scripts/new_repo.py")))
        self.assertNotIn("--target", command)

    def test_the_cases_are_a_public_and_a_private_repository(self):
        parsed = {}
        for name in prove_template.CASES:
            command = prove_template.commands(name, Path("/tmp/x"))[0]
            options, target = new_repo.parse(command[2:])
            self.assertIsNone(target)
            parsed[name] = options
        self.assertEqual(
            parsed,
            {
                "demo-public": new_repo.Options("demo-public"),
                "demo-private": new_repo.Options(
                    "demo-private", license="none", visibility="private"
                ),
            },
        )

    def test_the_order_ends_with_commit_setup_and_check(self):
        steps = prove_template.commands("demo-public", Path("/tmp/x"))
        self.assertEqual(steps[1][:2], ["git", "init"])
        self.assertIn("--signoff", steps[3])
        self.assertIn(prove_template.COMMIT_SUBJECT, steps[3])
        self.assertEqual(steps[4], ["task", "setup"])
        self.assertIn("--list-all", steps[5])
        self.assertEqual(steps[6], ["mise", "exec", "--", "task", "check"])


class Main(unittest.TestCase):
    def run_main(self, codes, *, omit_fixer=False):
        """Runs main on an empty template. codes are the exit codes of the commands in order."""
        calls = []
        remaining = iter(codes)

        def run(command, cwd, env, **kwargs):
            if command[-1] == "check":
                self.assertEqual(env["MISE_OFFLINE"], "1")
            calls.append((command, cwd))
            tasks = (
                "check:license-headers\ncheck:license-spdx\nfix:license-headers"
                if cwd.name == "demo-public"
                else ""
            )
            if omit_fixer:
                tasks = tasks.replace("fix:license-headers", "")
            return subprocess.CompletedProcess(command, next(remaining, 0), stdout=tasks)

        with (
            tempfile.TemporaryDirectory() as directory,
            mock.patch.object(prove_template.subprocess, "run", run),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = prove_template.main([], Path(directory))
        return code, calls

    def test_both_cases_run_in_their_own_copy(self):
        code, calls = self.run_main([])
        self.assertEqual(code, 0)
        self.assertEqual([cwd.name for _, cwd in calls[::7]], list(prove_template.CASES))
        for command, cwd in calls[::7]:
            self.assertEqual(Path(command[1]), cwd / "scripts" / "new_repo.py")

    def test_missing_fixer_stops_the_proof(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            code, calls = self.run_main([], omit_fixer=True)
        self.assertEqual(code, 1)
        self.assertIn("fix:license-headers", errors.getvalue())
        self.assertIn("--list-all", calls[-1][0])

    def test_a_failing_command_stops_and_gives_its_exit_code(self):
        code, calls = self.run_main([0, 0, 0, 0, 0, 3])
        self.assertEqual(code, 3)
        self.assertEqual(len(calls), 6)

    def test_an_argument_is_wrong_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(prove_template.main(["x"]), 2)


if __name__ == "__main__":
    unittest.main()
