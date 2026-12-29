# SPDX-License-Identifier: Apache-2.0
"""Exercise Git and Task without an activated project shell."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SharedChecks(unittest.TestCase):
    def test_hook_rejects_wrong_argument_count(self) -> None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for paths in ((), ("README.md", "Taskfile.yaml")):
            with self.subTest(paths=paths):
                result = subprocess.run(
                    ["hooks/git/commit-msg", *paths],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_linked_worktree_hook_and_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory)
            linked = main / "linked checkout"
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.pop("BASE", None)
            env.pop("HEAD", None)
            env["MISE_OFFLINE"] = "1"

            def run(*args: str, fails: bool = False) -> str:
                result = subprocess.run(
                    args,
                    cwd=linked if linked.exists() else main,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode != 0, fails, output)
                return output

            run("git", "init", "-b", "main")
            run("git", "config", "user.name", "Test")
            run("git", "config", "user.email", "test@example.com")
            run("git", "config", "commit.gpgsign", "false")
            run("git", "commit", "--allow-empty", "-m", "bad first subject")
            run("git", "worktree", "add", "--detach", str(linked))
            for path in ("mise.toml", "mise.lock", "Taskfile.yaml", "checks.toml"):
                shutil.copy(ROOT / path, linked / path)
            shutil.copytree(ROOT / "hooks", linked / "hooks")
            run("mise", "trust")
            run("git", "config", "core.hooksPath", "hooks/git")
            commit = ("git", "commit", "--allow-empty")
            mise = shutil.which("mise")
            self.assertIsNotNone(mise)
            env["PATH"] = os.pathsep.join([str(Path(mise).parent), os.defpath])
            self.assertIn("Conventional Commit", run(*commit, "-s", "-m", "bad", fails=True))
            self.assertIn("Signed-off-by", run(*commit, "-m", "fix: correct input", fails=True))
            run(*commit, "-s", "-m", "fix: correct input")
            first = run("git", "rev-parse", "HEAD~").strip()
            for check in ("commit-subjects", "commit-signoff"):
                command = ("mise", "exec", "--", "task", f"check:{check}")
                self.assertIn(first[:12], run(*command, fails=True))
                run(*command, "BASE=HEAD~", "HEAD=HEAD")
                self.assertIn(first[:12], run(*command, "HEAD=HEAD~", fails=True))
                self.assertIn("cannot read the range", run(*command, "BASE=absent", fails=True))
                self.assertIn("cannot read the range", run(*command, "HEAD=absent", fails=True))
