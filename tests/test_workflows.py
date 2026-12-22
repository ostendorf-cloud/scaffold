# SPDX-License-Identifier: Apache-2.0
"""Tests of the workflows and of the jobs that the variants add to check.yaml.

The standard library has no YAML parser, so the files are read as text.
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / ".github" / "workflows" / "check.yaml"
sys.path.insert(0, str(ROOT / "scripts"))

import affected_checks  # noqa: E402

JOB = re.compile(r"^  ([A-Za-z0-9_-]+):[ \t]*$", re.MULTILINE)
CONDITION = (
    "${{{{ !cancelled() && {event}(needs.affected.result != 'success' || "
    "contains(fromJSON(needs.affected.outputs.checks), '{name}')) }}}}"
)
EVENTS = ("", "github.event_name == 'pull_request' && ")


def jobs(text: str) -> dict[str, str]:
    """Returns the text of each job by name. A fragment has no `jobs:` line, only the jobs."""
    _, found, after = text.partition("\njobs:\n")
    parts = JOB.split(after if found else text)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def values(job: str, key: str) -> list[str]:
    """Returns the values of a key of the job itself, not of its steps."""
    return re.findall(rf"^    {key}: (.*)$", job, re.MULTILINE)


def concurrency(workflow: str) -> list[str]:
    """Returns the lines of the concurrency block of a workflow."""
    text = (ROOT / ".github" / "workflows" / f"{workflow}.yaml").read_text(encoding="utf-8")
    return text.partition("\nconcurrency:\n")[2].partition("\n\n")[0].splitlines()


class CheckJobsTest(unittest.TestCase):
    def test_every_check_job_runs_when_affected_fails(self) -> None:
        fragments = sorted(ROOT.glob("variants/*/fragments/jobs*.yaml"))
        self.assertTrue(fragments)
        for path in [CHECK, *fragments]:
            found = jobs(path.read_text(encoding="utf-8"))
            if path == CHECK:
                self.assertIn("affected", found)
                del found["affected"]
            file = path.relative_to(ROOT).as_posix()
            self.assertTrue(found, f"{file}: no job found")
            for name, job in found.items():
                with self.subTest(file=file, job=name):
                    self.assertEqual(values(job, "needs"), ["affected"])
                    conditions = values(job, "if")
                    self.assertEqual(len(conditions), 1)
                    allowed = [CONDITION.format(event=event, name=name) for event in EVENTS]
                    self.assertIn(conditions[0], allowed)

    def test_every_fragment_job_has_a_key_in_the_map_of_its_variant(self) -> None:
        fragments = sorted(ROOT.glob("variants/*/fragments/jobs*.yaml"))
        self.assertTrue(fragments)
        for path in fragments:
            file = path.relative_to(ROOT).as_posix()
            with self.subTest(file=file):
                found = set(jobs(path.read_text(encoding="utf-8")))
                self.assertTrue(found, f"{file}: no job found")
                checks = affected_checks.load_map(path.parent.parent / "files")
                self.assertEqual(found - set(checks), set())


class ConcurrencyTest(unittest.TestCase):
    def test_a_push_has_its_own_group(self) -> None:
        for name in ("check", "codeql"):
            with self.subTest(workflow=name):
                self.assertEqual(
                    concurrency(name),
                    [
                        f"  group: {name}-${{{{ github.event_name == 'push' && github.sha"
                        " || github.ref }}",
                        "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                    ],
                )

    def test_a_running_scan_is_not_canceled(self) -> None:
        self.assertIn("  cancel-in-progress: false", concurrency("scorecard"))


if __name__ == "__main__":
    unittest.main()
