# SPDX-License-Identifier: Apache-2.0
"""Proves the template: makes repositories from a copy of it and runs their checks.

Usage:
    python scripts/prove_template.py

For each case the script copies this repository to a temporary directory and runs new_repo.py
of the copy in place, as a person does after "Use this template". It then makes the one commit
that a new repository starts with and runs `task setup` and `task check` there. It stops at the
first command that fails and exits with its code, and exits 2 for wrong usage. The GitHub
variables of a workflow run are removed from the environment, so the checks of the new
repository behave as on a developer machine.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import new_repo  # noqa: E402

# The name of each repository and the extra arguments of new_repo.py. Together they cover both
# visibilities, and a license that stays and one that goes.
CASES: dict[str, tuple[str, ...]] = {
    "demo-public": (),
    "demo-private": ("--visibility", "private", "--license", "none"),
}
COMMIT_SUBJECT = "chore: start the repository"
IDENTITY = ("-c", "user.name=Template Test", "-c", "user.email=template-test@example.com")


def clean_environment(environment: Mapping[str, str]) -> dict[str, str]:
    """Returns the environment without the variables that GitHub Actions sets."""
    return {
        k: v
        for k, v in environment.items()
        if k not in {"BASE", "HEAD", "CI"} and not k.startswith(("GITHUB_", "RUNNER_", "GIT_"))
    }


def commands(name: str, copy: Path) -> list[list[str]]:
    """Returns the commands of a case in order. Each runs in the copy."""
    script = copy / "scripts" / "new_repo.py"
    git = ["git", *IDENTITY, "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    return [
        [sys.executable, str(script), "--name", name, *CASES[name]],
        ["git", "init", "--quiet", "--initial-branch", "main"],
        ["git", "add", "-A"],
        [*git, "commit", "--quiet", "--signoff", "-m", COMMIT_SUBJECT],
        ["task", "setup"],
        ["mise", "exec", "--", "task", "--list-all", "--silent"],
        ["mise", "exec", "--", "task", "check"],
    ]


def main(argv: Sequence[str], root: Path = ROOT) -> int:
    if argv:
        print("usage: prove_template.py", file=sys.stderr)
        return 2
    environment = clean_environment(os.environ)
    for name in CASES:
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / name
            shutil.copytree(root, copy, ignore=new_repo.COPY_IGNORE)
            env = environment.copy()
            for command in commands(name, copy):
                print(f"+ {' '.join(command)}", flush=True)
                inventory = "--list-all" in command
                result = subprocess.run(
                    command,
                    cwd=copy,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE if inventory else None,
                )
                if result.returncode:
                    return result.returncode
                if command == ["task", "setup"]:
                    env["MISE_OFFLINE"] = "1"
                if inventory:
                    licensed = "none" not in CASES[name]
                    tasks = set(result.stdout.splitlines())
                    for task in (
                        "check:license-headers",
                        "check:license-spdx",
                        "fix:license-headers",
                    ):
                        if (task in tasks) != licensed:
                            print(f"{name}: unexpected inventory for {task}", file=sys.stderr)
                            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
