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
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_agents_md  # noqa: E402
import new_repo  # noqa: E402
import sync_template  # noqa: E402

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
      - check:variant-x
      # scaffold:template end
      # scaffold:check-deps

  # scaffold:tasks
"""


def options(**changes):
    values = {"name": "demo", "variant": "extra"}
    values.update(changes)
    return new_repo.Options(**values)


def no_tool(command, cwd):
    no_tool.calls.append(command)


no_tool.calls = []


def make_template(root: Path) -> None:
    """A small template: a base, a variant `extra` and the documents."""
    files = {
        "Taskfile.yaml": TASKFILE,
        "mise.toml": (
            '# SPDX-License-Identifier: Apache-2.0\n[tools]\ntask = "1"\n# scaffold:tools\n'
        ),
        "LICENSE": "Apache License\n",
        "CONCEPT.md": "# Concept of the template\n",
        "scripts/check_license_headers.py": "# SPDX-License-Identifier: Apache-2.0\n",
        "scripts/new_repo.py": "# SPDX-License-Identifier: Apache-2.0\nx = 'scaffold'\n",
        "scripts/wordmark.py": (ROOT / "scripts" / "wordmark.py").read_text(encoding="utf-8"),
        "scripts/sync_template.py": "# SPDX-License-Identifier: Apache-2.0\n",
        "go.mod": "module github.com/ostendorf-cloud/scaffold\n",
        ".github/workflows/check.yaml": (
            "# SPDX-License-Identifier: Apache-2.0\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
            "    env:\n      COMPOSE: docker compose\n"
        ),
        ".github/workflows/codeql.yaml": (
            "# SPDX-License-Identifier: Apache-2.0\ninclude:\n  - python\n  # scaffold:codeql\n"
        ),
        ".github/workflows/scorecard.yaml": "# SPDX-License-Identifier: Apache-2.0\n",
        "templates/README.md": "# @NAME@\n\n@BADGES@\n\n@LINKS@\n",
        "templates/CONTRIBUTING.md": "Contributing to @NAME@, @VARIANT@, @RUNNER@.\n",
        "templates/AGENTS.md": "Agents of @NAME@ with the license @LICENSE@.\n",
        "templates/CONCEPT.md": "# Concept of @NAME@\n",
        "templates/licenses/apache-2.0.txt": "Apache License\n",
        "templates/licenses/elastic-2.0.txt": "Elastic License 2.0\n",
        "variants/extra/files/site/index.html": '<a href="https://scaffold.example.com">x</a>\n',
        "variants/extra/fragments/tools.toml": 'go = "1"\n',
        "variants/extra/fragments/check-deps.yaml": "      - check:extra\n",
        "variants/extra/fragments/tasks.yaml": (
            "# SPDX-License-Identifier: Apache-2.0\n\n  check:extra:\n    cmds:\n      - echo\n"
        ),
        "variants/extra/fragments/codeql.yaml": (
            "# SPDX-License-Identifier: Apache-2.0\n\n  - go\n"
        ),
        "variants/extra/fragments/agents.md": "The variant has a site.\n",
        "variants/extra/fragments/tasks.more.yaml": "  check:more:\n    cmds:\n      - echo\n",
        "variants/extra/stacks": "node, go\n",
        "tests/test_new_repo.py": "x\n",
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class Fragments(unittest.TestCase):
    def test_a_fragment_goes_in_at_its_marker_and_the_marker_goes(self):
        text = new_repo.insert_fragments(
            "a\n  # scaffold:tasks\nb\n", {"tasks": "  check:x:\n    cmds: []\n"}
        )
        self.assertEqual(text, "a\n  check:x:\n    cmds: []\nb\n")

    def test_a_marker_without_a_fragment_is_removed(self):
        for marker in ("jobs", "codeql"):
            with self.subTest(marker=marker):
                text = f"a\n# scaffold:{marker}\n"
                self.assertEqual(new_repo.insert_fragments(text, {}), "a\n")

    def test_a_block_is_removed_with_its_lines(self):
        text = "a\n# scaffold:license begin\nb\n# scaffold:license end\nc\n"
        self.assertEqual(new_repo.strip_blocks(text, {"license"}), "a\nc\n")

    def test_a_block_that_stays_loses_only_its_markers(self):
        text = "a\n# scaffold:license begin\nb\n# scaffold:license end\nc\n"
        self.assertEqual(new_repo.strip_blocks(text, set()), "a\nb\nc\n")


class Values(unittest.TestCase):
    def test_the_values_of_the_table_are_replaced_longest_first(self):
        values = new_repo.resolved_values(options(owner="acme", domain="x.test"))
        text = "github.com/ostendorf-cloud/scaffold scaffold.example.com scaffold"
        self.assertEqual(new_repo.replace_values(text, values), "github.com/acme/demo x.test demo")

    def test_the_default_domain_is_made_from_the_name(self):
        self.assertEqual(options().domain_or_default, "demo.ostendorf.cloud")

    def test_the_spdx_line_is_rewritten_in_the_head_only(self):
        text = (
            "# SPDX-License-Identifier: Apache-2.0\n"
            + "x\n" * 6
            + "# SPDX-License-Identifier: Apache-2.0\n"
        )
        out = new_repo.set_license(text, "Elastic-2.0")
        self.assertTrue(out.startswith("# SPDX-License-Identifier: Elastic-2.0\n"))
        self.assertTrue(out.endswith("# SPDX-License-Identifier: Apache-2.0\n"))

    def test_a_license_value_after_the_head_is_rewritten(self):
        text = (
            "# SPDX-License-Identifier: Apache-2.0\n" + "x\n" * 5 + 'LABEL licenses="Apache-2.0"\n'
        )
        out = new_repo.set_license_values(text, "Elastic-2.0")
        self.assertIn("# SPDX-License-Identifier: Apache-2.0", out)
        self.assertIn('LABEL licenses="Elastic-2.0"', out)
        self.assertIn('licenses="UNLICENSED"', new_repo.set_license_values(text, None))

    def test_scripts_and_tests_keep_their_identifiers(self):
        self.assertFalse(new_repo.has_license_values("scripts/license_files.py"))
        self.assertFalse(new_repo.has_license_values("tests/test_x.yaml"))
        self.assertTrue(new_repo.has_license_values("build/api/Containerfile"))

    def test_no_license_removes_the_spdx_line(self):
        self.assertEqual(
            new_repo.set_license("# SPDX-License-Identifier: Apache-2.0\nx\n", None), "x\n"
        )


class PackageName(unittest.TestCase):
    def test_the_go_suffix_and_the_hyphens_go(self):
        names = {
            "enablebanking-go": "enablebanking",
            "demo-client-go": "democlient",
            "demo": "demo",
        }
        for name, package in names.items():
            with self.subTest(name=name):
                self.assertEqual(new_repo.package_name(name), package)

    def test_the_package_name_is_replaced_before_the_repository_name(self):
        values = new_repo.resolved_values(options(name="demo-client-go"))
        text = "package scaffoldpkg // scaffold"
        self.assertEqual(
            new_repo.replace_values(text, values), "package democlient // demo-client-go"
        )


class Refusals(unittest.TestCase):
    def refused(self, *arguments: str) -> str:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = new_repo.main([*arguments])
        self.assertEqual(code, 2)
        return stderr.getvalue()

    def test_each_combination_that_does_not_work_exits_two_and_says_why(self):
        cli = ("--name", "demo", "--variant", "go-cli")
        cases = {
            "needs --variant go-cli": (
                *("--name", "demo", "--variant", "go-library", "--homebrew", "yes"),
            ),
            "downloads without a login": (*cli, "--homebrew", "yes", "--visibility", "private"),
            "a formula names one": (*cli, "--homebrew", "yes", "--license", "none"),
            "public log": (*cli, "--visibility", "private"),
            "the Go package 'type'": ("--name", "type-go", "--variant", "go-library"),
            "the Go package 'main'": ("--name", "main", "--variant", "go-library"),
        }
        for reason, arguments in cases.items():
            with self.subTest(reason=reason):
                self.assertIn(reason, self.refused(*arguments))

    def test_a_reserved_name_is_fine_where_it_names_no_package(self):
        options_, _ = new_repo.parse(["--name", "type-go", "--variant", "collection"])
        self.assertEqual(options_.name, "type-go")


class Build(unittest.TestCase):
    def build(self, **changes) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        make_template(root)
        no_tool.calls.clear()
        new_repo.build(root, options(**changes), "v1.0.0", no_tool)
        return root

    def test_a_public_repository_keeps_the_runner_and_the_workflows(self):
        root = self.build()
        check = (root / ".github/workflows/check.yaml").read_text()
        self.assertIn("runs-on: ubuntu-latest", check)
        self.assertIn("COMPOSE: docker compose", check)
        self.assertTrue((root / ".github/workflows/codeql.yaml").exists())
        self.assertEqual(new_repo.find_leftovers(root), [])

    def test_the_overlay_the_fragments_and_the_replacements_are_applied(self):
        root = self.build(domain="app.test")
        self.assertIn("https://app.test", (root / "site/index.html").read_text())
        self.assertEqual(
            (root / "Taskfile.yaml").read_text(),
            TASKFILE.replace("      # scaffold:license begin\n", "")
            .replace("      # scaffold:license end\n", "")
            .replace(
                "      # scaffold:template begin\n      - check:variant-x\n"
                "      # scaffold:template end\n",
                "",
            )
            .replace("      # scaffold:check-deps\n", "      - check:extra\n")
            .replace(
                "  # scaffold:tasks\n",
                "  check:more:\n    cmds:\n      - echo\n\n"
                "  check:extra:\n    cmds:\n      - echo\n",
            ),
        )
        self.assertIn('go = "1"', (root / "mise.toml").read_text())
        self.assertEqual((root / "go.mod").read_text(), "module github.com/ostendorf-cloud/demo\n")
        self.assertEqual(no_tool.calls, [["gitignore-sync", "add", "node", "go"]])

    def test_the_codeql_fragment_goes_into_the_workflow(self):
        root = self.build()
        self.assertEqual(
            (root / ".github/workflows/codeql.yaml").read_text(),
            "# SPDX-License-Identifier: Apache-2.0\ninclude:\n  - python\n  - go\n",
        )

    def test_a_path_called_name_takes_the_name_of_the_repository(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        make_template(root)
        extra = root / "variants/extra/files/cmd/__NAME__"
        extra.mkdir(parents=True)
        (extra / "main.go").write_text("package main // scaffold\n")
        (root / "variants/extra/files/charts/__NAME__/templates").mkdir(parents=True)
        (root / "variants/extra/files/charts/__NAME__/Chart.yaml").write_text("name: scaffold\n")
        new_repo.build(root, options(), "dev", no_tool)
        self.assertEqual((root / "cmd/demo/main.go").read_text(), "package main // demo\n")
        self.assertEqual((root / "charts/demo/Chart.yaml").read_text(), "name: demo\n")
        self.assertTrue((root / "charts/demo/templates").is_dir())
        self.assertFalse((root / "cmd/__NAME__").exists())

    def test_the_template_is_deleted(self):
        root = self.build()
        for name in ("variants", "templates", "scripts/new_repo.py", "tests/test_new_repo.py"):
            self.assertFalse((root / name).exists(), name)
        self.assertIn("Agents of demo", (root / "AGENTS.md").read_text())
        self.assertIn("The variant has a site.", (root / "AGENTS.md").read_text())

    def test_the_concept_comes_from_the_templates_directory(self):
        root = self.build()
        self.assertEqual((root / "CONCEPT.md").read_text(), "# Concept of demo\n")

    def test_the_next_steps_name_the_concept(self):
        for visibility in ("public", "private"):
            with self.subTest(visibility=visibility):
                steps = new_repo.follow_ups(options(visibility=visibility))
                self.assertTrue(any(step.startswith("CONCEPT.md:") for step in steps))

    def test_the_manifest_records_the_parameters_and_the_hashes(self):
        root = self.build(owner="acme")
        manifest = json.loads((root / sync_template.MANIFEST).read_text())
        self.assertEqual(manifest["tag"], "v1.0.0")
        self.assertEqual(manifest["variant"], "extra")
        self.assertEqual(manifest["parameters"]["owner"], "acme")
        self.assertEqual(manifest["files"], sync_template.managed_hashes(root))
        self.assertIn(".github/workflows/check.yaml", manifest["files"])

    def test_the_manifest_records_the_formula_choice(self):
        for choice in ("yes", "no"):
            with self.subTest(homebrew=choice):
                root = self.build(homebrew=choice)
                manifest = json.loads((root / sync_template.MANIFEST).read_text())
                self.assertEqual(manifest["parameters"]["homebrew"], choice)

    def test_a_formula_block_stays_only_with_yes_also_inside_a_fragment(self):
        block = "# scaffold:homebrew begin\n{}\n# scaffold:homebrew end\n"
        for choice, kept in (("yes", True), ("no", False)):
            with self.subTest(homebrew=choice):
                directory = tempfile.TemporaryDirectory()
                self.addCleanup(directory.cleanup)
                root = Path(directory.name)
                make_template(root)
                (root / "variants/extra/files/note.txt").write_text(block.format("in a file"))
                (root / "variants/extra/fragments/tasks.yaml").write_text(
                    block.format("  in-a-fragment:")
                )
                new_repo.build(root, options(homebrew=choice), "dev", no_tool)
                self.assertEqual("in a file" in (root / "note.txt").read_text(), kept)
                self.assertEqual("in-a-fragment" in (root / "Taskfile.yaml").read_text(), kept)
                self.assertEqual(new_repo.find_leftovers(root), [])

    def test_the_next_steps_name_the_description_of_the_formula(self):
        self.assertIn("formula", "\n".join(new_repo.follow_ups(options(homebrew="yes"))))
        self.assertNotIn("formula", "\n".join(new_repo.follow_ups(options())))

    def test_license_none_deletes_the_license_and_its_checks(self):
        root = self.build(license="none")
        self.assertFalse((root / "LICENSE").exists())
        self.assertFalse((root / "scripts/check_license_headers.py").exists())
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
            "runs-on: ostendorf-cloud-k3s", (root / ".github/workflows/check.yaml").read_text()
        )
        self.assertIn(
            "COMPOSE: podman compose", (root / ".github/workflows/check.yaml").read_text()
        )
        self.assertFalse((root / ".github/workflows/codeql.yaml").exists())
        self.assertFalse((root / ".github/workflows/scorecard.yaml").exists())
        self.assertNotIn("shields.io", (root / "README.md").read_text())


class RealTemplate(unittest.TestCase):
    """The template of this repository. The variant checks cover one choice each."""

    def build(self, **changes) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        shutil.copytree(ROOT, root, ignore=new_repo.COPY_IGNORE, dirs_exist_ok=True)
        new_repo.build(root, options(**changes), "dev", no_tool)
        return root

    def test_go_cli_without_a_formula_has_nothing_of_it(self):
        root = self.build(name="demo-tool", variant="go-cli")
        found = [
            path.relative_to(root).as_posix()
            for path in new_repo.text_files(root)
            if path.name != sync_template.MANIFEST
            and "homebrew" in path.read_text(encoding="utf-8").lower()
        ]
        self.assertEqual(found, [])
        self.assertEqual(new_repo.find_leftovers(root), [])

    def test_every_agents_md_starts_with_the_fixed_lines_and_fits_the_limit(self):
        fixed = [
            "The skills apply and are not repeated here.",
            "Ask the user by the skill `ask-user`: through the question tool, not as text at "
            "the end of a message. A run without a person returns the question and does not guess.",
        ]

        def check(path: Path) -> None:
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.split("\n\n")[1:3], fixed)
            self.assertLessEqual(len(text.split()), check_agents_md.WORD_LIMIT)

        with self.subTest("root"):
            check(ROOT / "AGENTS.md")
        for variant in new_repo.VARIANTS:
            with self.subTest(variant):
                # With a formula is the longest go-cli file.
                homebrew = "yes" if variant == "go-cli" else "no"
                check(self.build(variant=variant, homebrew=homebrew) / "AGENTS.md")

    def test_every_variant_names_its_template_and_manifest(self):
        for variant in new_repo.VARIANTS:
            with self.subTest(variant=variant):
                root = self.build(name="demo-x", variant=variant)
                agents = (root / "AGENTS.md").read_text(encoding="utf-8")
                contributing = (root / "CONTRIBUTING.md").read_text(encoding="utf-8")
                self.assertIn(f"template `{new_repo.TEMPLATE_NAME}`", agents)
                self.assertIn(f"`{sync_template.MANIFEST}`", agents)
                self.assertIn(f"`{sync_template.MANIFEST}`", contributing)
                for path in new_repo.text_files(root):
                    text = path.read_text(encoding="utf-8")
                    self.assertNotIn(".demo-x.json", text, path)
                    self.assertNotIn("template `demo-x`", text, path)
                for name in new_repo.DOCUMENTS:
                    text = (root / name).read_text(encoding="utf-8")
                    self.assertNotRegex(text, "@[A-Z]+@")
                self.assertEqual(new_repo.find_leftovers(root), [])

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

    def test_every_variant_has_a_concept_that_its_agents_md_names(self):
        for variant in new_repo.VARIANTS:
            with self.subTest(variant=variant):
                root = self.build(name="demo-x", variant=variant)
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
    ACCEPTED = f"template `{new_repo.TEMPLATE_NAME}`, `{sync_template.MANIFEST}`"

    def found(self, name: str, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / name).write_text(text + "\n", encoding="utf-8")
            return new_repo.find_leftovers(Path(directory))

    def test_the_two_mentions_pass_in_a_root_document_only(self):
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

    def test_only_the_template_url_in_the_manifest_is_exempt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / sync_template.MANIFEST
            manifest.write_text(f'{{"template": "{new_repo.TEMPLATE_URL}",\n"x": "scaffold"}}\n')
            self.assertEqual(len(new_repo.find_leftovers(root)), 1)

    def test_a_binary_file_is_not_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.bin").write_bytes(b"\xff\xfescaffold")
            self.assertEqual(new_repo.find_leftovers(root), [])


class Main(unittest.TestCase):
    def test_a_leftover_makes_the_exit_code_one_and_names_the_line(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "template"
            make_template(root)
            shutil.move(root / "variants/extra", root / "variants/collection")
            (root / "variants/collection/files/note.txt").write_text("a\nThe Scaffold name\n")
            target = Path(directory) / "out"
            stderr = io.StringIO()
            with (
                contextlib.redirect_stderr(stderr),
                contextlib.redirect_stdout(io.StringIO()),
                mock.patch.object(new_repo, "run_tool", no_tool),
            ):
                code = new_repo.main(
                    ["--name", "demo", "--variant", "collection", "--target", str(target)], root
                )
        self.assertEqual(code, 1)
        self.assertIn("note.txt:2: The Scaffold name", stderr.getvalue())

    def test_a_clean_template_exits_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "template"
            make_template(root)
            shutil.move(root / "variants/extra", root / "variants/collection")
            out = io.StringIO()
            with (
                contextlib.redirect_stdout(out),
                mock.patch.object(new_repo, "run_tool", no_tool),
            ):
                code = new_repo.main(
                    [
                        "--name",
                        "demo",
                        "--variant",
                        "collection",
                        "--target",
                        str(Path(directory) / "out"),
                    ],
                    root,
                )
        self.assertEqual(code, 0)
        self.assertIn("task check", out.getvalue())

    def test_a_bad_name_is_wrong_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = new_repo.main(["--name", "Bad Name", "--variant", "collection"])
        self.assertEqual(code, 2)

    def test_an_unknown_variant_is_wrong_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = new_repo.main(["--name", "demo", "--variant", "nope"])
        self.assertEqual(code, 2)

    def test_a_target_that_is_not_empty_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "x").write_text("x")
            with contextlib.redirect_stderr(io.StringIO()):
                code = new_repo.main(
                    ["--name", "demo", "--variant", "collection", "--target", directory]
                )
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
