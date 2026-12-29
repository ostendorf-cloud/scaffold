# SPDX-License-Identifier: Apache-2.0
"""Tests of the workflows.

The standard library has no YAML parser, so the files are read as text.
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
CHECK = WORKFLOWS / "check.yaml"
sys.path.insert(0, str(ROOT / "scripts"))

import affected_checks  # noqa: E402

CODEQL = ROOT / ".github" / "workflows" / "codeql.yaml"
LANGUAGE = re.compile(
    r"^          - language: ([a-z-]+)\n            build-mode: ([a-z]+)$", re.MULTILINE
)
LANGUAGES = [("python", "none"), ("actions", "none")]
JOB = re.compile(r"^  ([A-Za-z0-9_-]+):[ \t]*$", re.MULTILINE)
CONDITION = (
    "${{{{ !cancelled() && {event}(needs.affected.result != 'success' || "
    "contains(fromJSON(needs.affected.outputs.checks), '{name}')) }}}}"
)
EVENTS = ("", "github.event_name == 'pull_request' && ")


def jobs(text: str) -> dict[str, str]:
    """Returns the text of each job of a workflow by name."""
    parts = JOB.split(text.partition("\njobs:\n")[2])
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def values(job: str, key: str) -> list[str]:
    """Returns the values of a key of the job itself, not of its steps."""
    return re.findall(rf"^    {key}: (.*)$", job, re.MULTILINE)


def concurrency(path: Path) -> list[str]:
    """Returns the lines of the concurrency block of a workflow."""
    text = path.read_text(encoding="utf-8")
    return text.partition("\nconcurrency:\n")[2].partition("\n\n")[0].splitlines()


class CheckJobsTest(unittest.TestCase):
    def test_commit_signatures_runs_independently(self) -> None:
        found = jobs(CHECK.read_text(encoding="utf-8"))
        self.assertIn("commit-signatures", found)
        job = found["commit-signatures"]
        self.assertNotRegex(job, r"(?m)^    (?:needs|if):")
        self.assertIn("      - run: task check:commit-signatures", job.splitlines())
        self.assertNotIn("commit-signatures", affected_checks.load_map(ROOT))

        for line in ("contents: read", "pull-requests: read", "GITHUB_TOKEN: ${{ github.token }}"):
            self.assertIn(line, job)

    def test_locked_install_and_commit_ranges(self) -> None:
        found = jobs(CHECK.read_text(encoding="utf-8"))
        for name, job in found.items():
            args = "--locked python" if name == "affected" else "--locked"
            self.assertIn(f"          install_args: {args}", job.splitlines())
        for name in ("commit-signoff", "commit-subjects"):
            job = found[name]
            self.assertIn("fetch-depth: 0", job)
            self.assertIn("BASE: ${{ github.event.pull_request.base.sha }}", job)
            self.assertIn("HEAD: ${{ github.event.pull_request.head.sha }}", job)

    def test_every_path_selected_job_runs_when_affected_fails(self) -> None:
        found = jobs(CHECK.read_text(encoding="utf-8"))
        self.assertIn("affected", found)
        del found["affected"], found["commit-signatures"]
        self.assertTrue(found)
        for name, job in found.items():
            with self.subTest(job=name):
                self.assertEqual(values(job, "needs"), ["affected"])
                conditions = values(job, "if")
                self.assertEqual(len(conditions), 1)
                allowed = [CONDITION.format(event=event, name=name) for event in EVENTS]
                self.assertIn(conditions[0], allowed)

    def test_every_path_selected_job_has_a_key_in_the_maps(self) -> None:
        found = set(jobs(CHECK.read_text(encoding="utf-8"))) - {"affected", "commit-signatures"}
        self.assertTrue(found)
        self.assertEqual(found - set(affected_checks.load_map(ROOT)), set())


class CodeqlTest(unittest.TestCase):
    def test_the_scripts_and_the_workflows_are_analyzed(self) -> None:
        self.assertEqual(LANGUAGE.findall(CODEQL.read_text(encoding="utf-8")), LANGUAGES)

    def test_the_build_mode_comes_from_the_matrix(self) -> None:
        workflow = CODEQL.read_text(encoding="utf-8")
        self.assertIn("          build-mode: ${{ matrix.build-mode }}\n", workflow)


class ConcurrencyTest(unittest.TestCase):
    def test_a_push_has_its_own_group(self) -> None:
        for name in ("check", "codeql"):
            with self.subTest(workflow=name):
                self.assertEqual(
                    concurrency(WORKFLOWS / f"{name}.yaml"),
                    [
                        f"  group: {name}-${{{{ github.event_name == 'push' && github.sha"
                        " || github.ref }}",
                        "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                    ],
                )

    def test_a_running_scan_is_not_canceled(self) -> None:
        self.assertIn("  cancel-in-progress: false", concurrency(WORKFLOWS / "scorecard.yaml"))


if __name__ == "__main__":
    unittest.main()
