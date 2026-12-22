# SPDX-License-Identifier: Apache-2.0
"""Proves a variant: creates a repository from it and runs its checks.

Usage:
    python scripts/test_variant.py <variant>

The script runs new_repo.py with --target in a temporary directory, makes the one commit that
a new repository starts with, runs `task setup` and `task check` there and exits with the exit
code of `task check`. The GitHub variables of a workflow run are removed from the environment,
so the checks of the new repository behave as on a developer machine.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The name and the extra arguments of new_repo.py by variant. A name with hyphens shows a
# variant that makes an invalid identifier from it, which "demo" would hide.
RUNS: dict[str, tuple[str, tuple[str, ...]]] = {
    "go-cli": ("demo-tool", ("--homebrew", "yes")),
    "go-library": ("demo-client-go", ()),
}
DEFAULT_RUN: tuple[str, tuple[str, ...]] = ("demo", ())
COMMIT_SUBJECT = "chore: start the repository"
IDENTITY = ("-c", "user.name=Template Test", "-c", "user.email=template-test@example.com")


def clean_environment(environment: Mapping[str, str]) -> dict[str, str]:
    """Returns the environment without the variables that GitHub Actions sets."""
    return {k: v for k, v in environment.items() if not k.startswith(("GITHUB_", "RUNNER_"))}


def commands(variant: str, target: Path) -> list[tuple[list[str], Path]]:
    """Returns the commands in order, each with the directory it runs in."""
    new_repo = [sys.executable, str(ROOT / "scripts" / "new_repo.py")]
    name, extra = RUNS.get(variant, DEFAULT_RUN)
    new_repo += ["--name", name, "--variant", variant, "--target", str(target), *extra]
    git = ["git", *IDENTITY, "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    return [
        (new_repo, ROOT),
        (["git", "init", "--quiet", "--initial-branch", "main"], target),
        (["git", "add", "-A"], target),
        ([*git, "commit", "--quiet", "--signoff", "-m", COMMIT_SUBJECT], target),
        # mise exec puts the tools of the new repository on the path, not those of this one.
        (["mise", "exec", "--", "task", "setup"], target),
        (["mise", "exec", "--", "task", "check"], target),
    ]


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        print("usage: test_variant.py <variant>", file=sys.stderr)
        return 2
    environment = clean_environment(os.environ)
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / RUNS.get(argv[0], DEFAULT_RUN)[0]
        for command, cwd in commands(argv[0], target):
            print(f"+ {' '.join(command)}", flush=True)
            code = subprocess.run(command, cwd=cwd, env=environment).returncode
            if code != 0:
                return code
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
