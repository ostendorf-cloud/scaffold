# SPDX-License-Identifier: Apache-2.0
"""Tests of scripts/new_repo.py."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_agents_md  # noqa: E402
import new_repo  # noqa: E402

TASKFILE = """\
# SPDX-License-Identifier: Apache-2.0
tasks:
  check:
    deps:
      - check:a
      # scaffold:license begin
      - check:license-headers
      # scaffold:license end
      # scaffold:template begin
      - check:template-only
      # scaffold:template end
"""


def options(**changes):
    values = {"name": "demo"}
    values.update(changes)
    return new_repo.Options(**values)


def make_template(root: Path) -> None:
    """A small template: a base and the documents."""
    files = {
        "Taskfile.yaml": TASKFILE,
        "mise.toml": '# SPDX-License-Identifier: Apache-2.0\n[tools]\ntask = "1"\n',
        "LICENSE": "Apache License\n",
        "CHANGELOG.md": "# Changelog\n",
        "CONCEPT.md": "# Concept of the template\n",
        "scripts/new_repo.py": "# SPDX-License-Identifier: Apache-2.0\nx = 'scaffold'\n",
        "scripts/wordmark.py": (ROOT / "scripts" / "wordmark.py").read_text(encoding="utf-8"),
        "go.mod": "module github.com/ostendorf-cloud/scaffold\n",
        ".github/workflows/check.yaml": (
            "# SPDX-License-Identifier: Apache-2.0\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
        ),
        ".github/workflows/codeql.yaml": "# SPDX-License-Identifier: Apache-2.0\n",
        ".github/workflows/scorecard.yaml": "# SPDX-License-Identifier: Apache-2.0\n",
        "templates/README.md": "# @NAME@\n\n@BADGES@\n\n@LINKS@\n",
        "templates/CONTRIBUTING.md": "Contributing to @NAME@ of @OWNER@, @RUNNER@.\n",
        "templates/AGENTS.md": "Agents of @NAME@ with the license @LICENSE@.\n",
        "templates/CONCEPT.md": "# Concept of @NAME@\n",
        "templates/licenses/apache-2.0.txt": "Apache License\n",
        "templates/licenses/elastic-2.0.txt": "Elastic License 2.0\n",
        "tests/test_new_repo.py": "x\n",
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def snapshot(root: Path) -> dict[str, bytes | None]:
    """Every path below root, with the content of each file."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
    }


class Blocks(unittest.TestCase):
    def test_a_block_is_removed_with_its_lines(self):
        text = "a\n# scaffold:license begin\nb\n# scaffold:license end\nc\n"
        self.assertEqual(new_repo.strip_blocks(text, {"license"}), "a\nc\n")

    def test_a_block_that_stays_loses_only_its_markers(self):
        text = "a\n# scaffold:license begin\nb\n# scaffold:license end\nc\n"
        self.assertEqual(new_repo.strip_blocks(text, set()), "a\nb\nc\n")


class Values(unittest.TestCase):
    def test_the_values_of_the_table_are_replaced_longest_first(self):
        values = new_repo.resolved_values(options(owner="acme"))
        text = "github.com/ostendorf-cloud/scaffold scaffold"
        self.assertEqual(new_repo.replace_values(text, values), "github.com/acme/demo demo")

    def test_the_spdx_line_is_rewritten_in_the_head_only(self):
        text = (
            "# SPDX-License-Identifier: Apache-2.0\n"
            + "x\n" * 6
            + "# SPDX-License-Identifier: Apache-2.0\n"
        )
        out = new_repo.set_license(text, "Elastic-2.0")
        self.assertTrue(out.startswith("# SPDX-License-Identifier: Elastic-2.0\n"))
        self.assertTrue(out.endswith("# SPDX-License-Identifier: Apache-2.0\n"))

    def test_no_license_removes_the_spdx_line(self):
        self.assertEqual(
            new_repo.set_license("# SPDX-License-Identifier: Apache-2.0\nx\n", None), "x\n"
        )


class Build(unittest.TestCase):
    def build(self, **changes) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        make_template(root)
        new_repo.build(root, options(**changes))
        return root

    def test_a_public_repository_keeps_the_runner_and_the_workflows(self):
        root = self.build()
        check = (root / ".github/workflows/check.yaml").read_text()
        self.assertIn("runs-on: ubuntu-latest", check)
        self.assertTrue((root / ".github/workflows/codeql.yaml").exists())
        self.assertEqual(new_repo.find_leftovers(root), [])

    def test_the_blocks_and_the_values_are_applied(self):
        root = self.build()
        taskfile = (root / "Taskfile.yaml").read_text()
        self.assertIn("check:license-headers", taskfile)
        self.assertNotIn("template-only", taskfile)
        self.assertEqual((root / "go.mod").read_text(), "module github.com/ostendorf-cloud/demo\n")

    def test_the_template_is_deleted(self):
        root = self.build()
        for name in (
            "CHANGELOG.md",
            "templates",
            "scripts/new_repo.py",
            "tests/test_new_repo.py",
        ):
            self.assertFalse((root / name).exists(), name)
        self.assertIn("Agents of demo", (root / "AGENTS.md").read_text())

    def test_the_concept_comes_from_the_templates_directory(self):
        root = self.build()
        self.assertEqual((root / "CONCEPT.md").read_text(), "# Concept of demo\n")

    def test_the_next_steps_name_the_concept(self):
        for visibility in ("public", "private"):
            with self.subTest(visibility=visibility):
                steps = new_repo.follow_ups(options(visibility=visibility))
                self.assertTrue(any(step.startswith("CONCEPT.md:") for step in steps))

    def test_the_next_steps_of_a_private_repository_name_the_runner_groups(self):
        steps = "\n".join(new_repo.follow_ups(options(visibility="private")))
        self.assertIn("github/terraform.tfvars", steps)
        self.assertIn("each group in organizations.ostendorf-cloud.runner_groups", steps)

    def test_license_none_deletes_the_license_and_its_checks(self):
        root = self.build(license="none")
        self.assertFalse((root / "LICENSE").exists())
        self.assertNotIn("license", (root / "Taskfile.yaml").read_text())
        self.assertNotIn("SPDX", (root / "mise.toml").read_text())
        self.assertNotIn("License", (root / "README.md").read_text())
        self.assertEqual(new_repo.find_leftovers(root), [])

    def test_elastic_writes_its_text_and_its_identifier(self):
        root = self.build(license="elastic-2.0")
        self.assertEqual((root / "LICENSE").read_text(), "Elastic License 2.0\n")
        self.assertIn("Elastic-2.0", (root / "mise.toml").read_text())
        self.assertIn("Elastic--2.0", (root / "README.md").read_text())

    def test_a_private_repository_has_the_own_runner_and_no_public_workflows(self):
        root = self.build(visibility="private")
        self.assertIn(
            "runs-on: ostendorf-cloud\n", (root / ".github/workflows/check.yaml").read_text()
        )
        self.assertFalse((root / ".github/workflows/codeql.yaml").exists())
        self.assertFalse((root / ".github/workflows/scorecard.yaml").exists())
        self.assertNotIn("shields.io", (root / "README.md").read_text())


class RealTemplate(unittest.TestCase):
    """The template of this repository. scripts/prove_template.py runs the checks."""

    def build(self, **changes) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        shutil.copytree(ROOT, root, ignore=new_repo.COPY_IGNORE, dirs_exist_ok=True)
        new_repo.build(root, options(**changes))
        return root

    def test_license_variants_keep_the_locked_checks(self) -> None:
        for license_, identifier in new_repo.LICENSES.items() | {("none", None)}:
            with self.subTest(license=license_):
                root = self.build(license=license_)
                for path in ("mise.toml", "mise.lock", "checks.toml"):
                    self.assertEqual((root / path).read_bytes(), (ROOT / path).read_bytes())
                hook = (root / "hooks/git/commit-msg").read_text()
                self.assertIn("oc-checks", hook)
                self.assertEqual("SPDX-License-Identifier" in hook, bool(identifier))
                if identifier:
                    self.assertIn(f"SPDX-License-Identifier: {identifier}", hook)
                tasks = (root / "Taskfile.yaml").read_text()
                workflow = (root / ".github/workflows/check.yaml").read_text()
                mapping = json.loads((root / ".github/affected-checks.json").read_text())
                docs = (root / "CONTRIBUTING.md").read_text()
                for check in ("license-headers", "license-spdx"):
                    self.assertEqual(check in mapping, bool(identifier))
                    self.assertEqual(f"check:{check}" in tasks, bool(identifier))
                    self.assertEqual(f"task check:{check}" in workflow, bool(identifier))
                for text in (docs, tasks):
                    self.assertEqual("fix:license-headers" in text, bool(identifier))
                self.assertEqual(new_repo.find_leftovers(root), [])

    def test_every_agents_md_starts_with_the_fixed_lines_and_fits_the_limit(self):
        fixed = [
            "The skills apply and are not repeated here.",
            "Ask the user by the skill `ask-user`: through the question tool, not as text at "
            "the end of a message. A run without a person returns the question and does not guess.",
        ]
        for name, root in (("template", ROOT), ("new repository", self.build())):
            with self.subTest(name):
                text = (root / "AGENTS.md").read_text(encoding="utf-8")
                self.assertEqual(text.split("\n\n")[1:3], fixed)
                self.assertLessEqual(len(text.split()), check_agents_md.WORD_LIMIT)

    def test_agents_md_names_the_template(self):
        root = self.build(name="demo-x")
        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(f"template `{new_repo.TEMPLATE_NAME}`", agents)
        for path in new_repo.text_files(root):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("template `demo-x`", text, path)
        for name in new_repo.DOCUMENTS:
            text = (root / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, "@[A-Z]+@")
        self.assertEqual(new_repo.find_leftovers(root), [])

    def test_no_file_of_a_new_repository_speaks_of_a_variant(self):
        for visibility in ("public", "private"):
            with self.subTest(visibility=visibility):
                root = self.build(visibility=visibility)
                found = [
                    path.relative_to(root).as_posix()
                    for path in new_repo.text_files(root)
                    if "variant" in path.read_text(encoding="utf-8").lower()
                ]
                self.assertEqual(found, [])

    def test_a_private_repository_names_the_own_runner_for_actionlint(self):
        label = f"self-hosted-runner:\n  labels:\n    - {new_repo.PRIVATE_RUNNER}\n"
        cases = {
            "apache-2.0": "# SPDX-License-Identifier: Apache-2.0\n",
            "elastic-2.0": "# SPDX-License-Identifier: Elastic-2.0\n",
            "none": "",
        }
        for license_, head in cases.items():
            with self.subTest(license=license_):
                root = self.build(visibility="private", license=license_)
                text = (root / new_repo.ACTIONLINT_CONFIG).read_text(encoding="utf-8")
                self.assertEqual(text, head + label)

    def test_a_public_repository_has_no_actionlint_config(self):
        root = self.build()
        self.assertFalse((root / new_repo.ACTIONLINT_CONFIG).exists())

    def test_the_pull_request_template_links_to_the_repository(self):
        root = self.build(owner="acme")
        text = (root / ".github/pull_request_template.md").read_text(encoding="utf-8")
        self.assertIn("https://github.com/acme/demo/blob/main/CONTRIBUTING.md", text)
        self.assertNotIn("release-me", text)

    def test_a_new_repository_gets_no_sync(self):
        root = self.build(name="demo-x")
        self.assertFalse((root / ".scaffold.json").exists())
        self.assertFalse((root / "scripts/sync_template.py").exists())
        for path in new_repo.text_files(root):
            self.assertNotIn("sync_template", path.read_text(encoding="utf-8"), path)

    def test_a_new_repository_enables_both_plugins(self):
        marketplaces = {
            name: {"source": {"source": "github", "repo": repo}, "autoUpdate": True}
            for name, repo in (
                ("ostendorf-cloud-skills", "ostendorf-cloud/skills"),
                ("skills-ostendorf-cloud", "ostendorf-cloud/skills-ostendorf-cloud"),
            )
        }
        expected = {
            "extraKnownMarketplaces": marketplaces,
            "enabledPlugins": {f"{name}@{name}": True for name in marketplaces},
        }
        for changes in ({}, {"owner": "acme"}):
            with self.subTest(**changes):
                root = self.build(**changes)
                text = (root / ".claude/settings.json").read_text(encoding="utf-8")
                self.assertEqual(json.loads(text), expected)

    def test_every_agents_md_names_both_plugins(self):
        for name, root in (("template", ROOT), ("new repository", self.build())):
            with self.subTest(name):
                text = (root / "AGENTS.md").read_text(encoding="utf-8")
                self.assertIn("`ostendorf-cloud-skills`", text)
                self.assertIn("`skills-ostendorf-cloud`", text)

    SECTIONS = ["Purpose", "Users", "What it does", "What it does not do", "Basics"]
    TEMPLATE_NOTE = "This file describes the template itself."

    def test_the_root_concept_says_that_it_describes_the_template(self):
        text = (ROOT / "CONCEPT.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertEqual(lines[0], f"# Concept of {new_repo.TEMPLATE_NAME}")
        self.assertIn(self.TEMPLATE_NOTE, text.partition("\n## ")[0])
        headings = [line.removeprefix("## ") for line in lines if line.startswith("## ")]
        self.assertEqual(headings, self.SECTIONS)
        self.assertLessEqual(len(text.split()), 800)

    def test_a_new_repository_has_a_concept_that_its_agents_md_names(self):
        root = self.build(name="demo-x")
        lines = (root / "CONCEPT.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "# Concept of demo-x")
        headings = [line.removeprefix("## ") for line in lines if line.startswith("## ")]
        self.assertEqual(headings, self.SECTIONS)
        self.assertNotIn(self.TEMPLATE_NOTE, "\n".join(lines))
        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("`CONCEPT.md`", agents)

    def test_the_document_templates_use_the_placeholders(self):
        for path in sorted((ROOT / "templates").glob("*.md")):
            with self.subTest(path=path.name):
                self.assertNotIn(new_repo.TEMPLATE_NAME, path.read_text(encoding="utf-8"))


class Leftovers(unittest.TestCase):
    ACCEPTED = f"template `{new_repo.TEMPLATE_NAME}`"

    def found(self, name: str, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / name).write_text(text + "\n", encoding="utf-8")
            return new_repo.find_leftovers(Path(directory))

    def test_the_mention_passes_in_a_root_document_only(self):
        for name in new_repo.DOCUMENTS:
            with self.subTest(name=name):
                self.assertEqual(self.found(name, self.ACCEPTED), [])
        self.assertEqual(len(self.found("notes.md", self.ACCEPTED)), 1)

    def test_another_mention_on_an_accepted_line_is_found(self):
        line = f"{self.ACCEPTED} and {new_repo.TEMPLATE_NAME}"
        self.assertEqual(self.found("AGENTS.md", line), [f"AGENTS.md:1: {line}"])

    def test_a_planted_template_name_is_found_with_file_and_line(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.txt").write_text("fine\nthis is the Scaffold name\n", encoding="utf-8")
            self.assertEqual(new_repo.find_leftovers(root), ["a.txt:2: this is the Scaffold name"])

    def test_a_marker_is_found(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.yaml").write_text("# scaffold:jobs\n", encoding="utf-8")
            self.assertEqual(len(new_repo.find_leftovers(root)), 1)

    def test_a_binary_file_is_not_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.bin").write_bytes(b"\xff\xfescaffold")
            self.assertEqual(new_repo.find_leftovers(root), [])


class Main(unittest.TestCase):
    def run_main(self, directory: str, extra: str = "") -> tuple[int, str, str]:
        root = Path(directory) / "template"
        make_template(root)
        if extra:
            (root / "note.txt").write_text(extra, encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = new_repo.main(["--name", "demo", "--target", str(Path(directory) / "out")], root)
        return code, stdout.getvalue(), stderr.getvalue()

    def refused(self, *arguments: str) -> int:
        with contextlib.redirect_stderr(io.StringIO()):
            return new_repo.main([*arguments])

    def test_a_leftover_makes_the_exit_code_one_and_names_the_line(self):
        with tempfile.TemporaryDirectory() as directory:
            # The table rewrites the lower case name only, so this spelling is left.
            code, _, stderr = self.run_main(directory, "a\nThe Scaffold name\n")
        self.assertEqual(code, 1)
        self.assertIn("note.txt:2: The Scaffold name", stderr)

    def test_a_clean_template_exits_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            code, stdout, _ = self.run_main(directory)
        self.assertEqual(code, 0)
        self.assertIn("task check", stdout)
        self.assertIn("by the skills", stdout)

    def test_a_bad_name_is_wrong_usage(self):
        self.assertEqual(self.refused("--name", "Bad Name"), 2)

    def test_a_removed_option_is_wrong_usage(self):
        for option in ("--variant", "--homebrew", "--domain"):
            with self.subTest(option=option):
                self.assertEqual(self.refused("--name", "demo", option, "x"), 2)

    def test_a_value_with_the_template_name_is_refused_before_a_file_is_touched(self):
        names = ("scaffold", "scaffold-x", "my-scaffold", "scaffolding")
        owners = ("scaffold-org", "Scaffold-Org")
        cases = [(name, ["--name", name]) for name in names]
        cases += [(owner, ["--name", "demo", "--owner", owner]) for owner in owners]
        for value, arguments in cases:
            for with_target in (True, False):
                with (
                    self.subTest(value=value, target=with_target),
                    tempfile.TemporaryDirectory() as directory,
                ):
                    # A temporary root: without --target, a value that passes builds in place.
                    root = Path(directory) / "template"
                    make_template(root)
                    before = snapshot(Path(directory))
                    target = ["--target", str(Path(directory) / "out")] if with_target else []
                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr):
                        code = new_repo.main([*arguments, *target], root)
                    self.assertEqual(code, 2)
                    self.assertIn(repr(value), stderr.getvalue())
                    self.assertIn("the name of the template", stderr.getvalue())
                    self.assertEqual(snapshot(Path(directory)), before)

    def test_a_target_that_is_not_empty_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "x").write_text("x")
            self.assertEqual(self.refused("--name", "demo", "--target", directory), 2)


if __name__ == "__main__":
    unittest.main()
