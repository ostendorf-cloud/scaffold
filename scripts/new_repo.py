# SPDX-License-Identifier: Apache-2.0
"""Turns the template into a repository.

Usage:
    python scripts/new_repo.py --name <repo>
        [--owner ostendorf-cloud] [--license apache-2.0|elastic-2.0|none]
        [--visibility public|private] [--target <dir>]

Without --target the script works in place on the fresh copy of the template and deletes itself
with the rest of the template. With --target it copies the template there first and leaves the
template as it is.

Steps: the documents of a new repository are written, and for a private repository
.github/actionlint.yaml. The template values are replaced from one table. The license and the
visibility are applied. What belongs to the template is deleted and every file is scanned for
what is left of the template. Exits 0 when the repository is ready, 1 when something of the
template is left, 2 for wrong usage or a target that is not empty. A name or an owner that contains
the name of the template is wrong usage.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import wordmark  # noqa: E402

TEMPLATE_NAME = "scaffold"
LICENSES = {"apache-2.0": "Apache-2.0", "elastic-2.0": "Elastic-2.0"}
PUBLIC_RUNNER = "ubuntu-latest"
PRIVATE_RUNNER = "ostendorf-cloud"
DEFAULT_OWNER = "ostendorf-cloud"
# actionlint rejects a label of an own runner that this file does not name.
ACTIONLINT_CONFIG = ".github/actionlint.yaml"
NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
# The documents of a new repository, written from the templates directory.
DOCUMENTS = ("README.md", "CONTRIBUTING.md", "AGENTS.md", "CONCEPT.md")
HEAD_LINES = 5

# The template values and what they become. {name} and {owner} are the parameters.
# The longest value comes first, so a short one never rewrites a part of a long one.
VALUES: tuple[tuple[str, str], ...] = (
    ("ostendorf-cloud/scaffold", "{owner}/{name}"),
    ("scaffold", "{name}"),
)

# Deleted from the repository, relative to its root. The templates directory holds the inputs,
# the rest is only for the template itself.
TEMPLATE_ONLY = (
    "CHANGELOG.md",
    "templates",
    "tests/test_new_repo.py",
    "tests/test_prove_template.py",
    "tests/test_workflows.py",
    "scripts/new_repo.py",
    "scripts/prove_template.py",
    ".github/affected-checks.template.json",
)
COPY_IGNORE = shutil.ignore_patterns(".git", ".tmp", "__pycache__", "node_modules", ".ruff_cache")

BLOCK_MARKER = re.compile(r"^[ \t]*(?:#|//)[ \t]*scaffold:(license|template) (begin|end)[ \t]*$")
SPDX_LINE = re.compile(r"^(.*SPDX-License-Identifier:[ \t]*)Apache-2\.0(.*)$")
TEMPLATE_WORD = re.compile(re.escape(TEMPLATE_NAME) + r"|scaffold:", re.IGNORECASE)


@dataclass(frozen=True)
class Options:
    name: str
    owner: str = DEFAULT_OWNER
    license: str = "apache-2.0"
    visibility: str = "public"


class NewRepoError(Exception):
    """The repository cannot be made."""


def text_files(root: Path) -> list[Path]:
    """Returns every file below root that reads as UTF-8 text, without .git."""
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.relative_to(root).parts:
            continue
        try:
            path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found.append(path)
    return found


def tidy(text: str) -> str:
    """Collapses runs of blank lines to one and ends the text with one newline."""
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.rstrip("\n") + "\n"


def strip_blocks(text: str, remove: set[str]) -> str:
    """Removes the marker lines, and the lines between begin and end of a block named in remove."""
    out = []
    skipping: str | None = None
    for line in text.splitlines():
        match = BLOCK_MARKER.match(line)
        if match:
            if match[2] == "begin" and match[1] in remove:
                skipping = match[1]
            elif match[2] == "end" and skipping == match[1]:
                skipping = None
            continue
        if skipping is None:
            out.append(line)
    return tidy("\n".join(out))


def has_marker(text: str) -> bool:
    return any(BLOCK_MARKER.match(line) for line in text.splitlines())


def replace_values(text: str, values: Sequence[tuple[str, str]]) -> str:
    """Replaces the values. A marker that is still there stays, so the scan can find it."""
    text = text.replace(f"{TEMPLATE_NAME}:", "\0")
    for old, new in values:
        text = text.replace(old, new)
    return text.replace("\0", f"{TEMPLATE_NAME}:")


def resolved_values(options: Options) -> list[tuple[str, str]]:
    parameters = {"name": options.name, "owner": options.owner}
    return [(old, new.format(**parameters)) for old, new in VALUES]


def set_license(text: str, identifier: str | None) -> str:
    """Rewrites the SPDX line in the first lines of the text. None removes it."""
    out = []
    for number, line in enumerate(text.splitlines()):
        match = SPDX_LINE.match(line) if number < HEAD_LINES else None
        if not match:
            out.append(line)
        elif identifier is not None:
            out.append(f"{match[1]}{identifier}{match[2]}")
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def find_leftovers(root: Path) -> list[str]:
    """Returns file:line for every line that still has the template name or a marker.

    The documents of a new repository name the template on purpose.
    """
    accepted = f"template `{TEMPLATE_NAME}`"
    found = []
    for path in text_files(root):
        relative = path.relative_to(root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            searched = line
            if relative in DOCUMENTS:
                searched = searched.replace(accepted, " ")
            if TEMPLATE_WORD.search(searched):
                found.append(f"{relative}:{number}: {line.strip()}")
    return found


def render_document(text: str, options: Options) -> str:
    identifier = LICENSES.get(options.license)
    badges = []
    if options.visibility == "public":
        slug = f"{options.owner}/{options.name}"
        style = "style=flat-square&labelColor=24292f"
        if identifier:
            shown = identifier.replace("-", "--")
            badges.append(
                f"[![License](https://img.shields.io/badge/license-{shown}-00656e?{style})](LICENSE)"
            )
        badges.append(
            f"[![CI](https://img.shields.io/github/actions/workflow/status/{slug}/check.yaml"
            f"?label=CI&{style})](https://github.com/{slug}/actions/workflows/check.yaml)"
        )
        badges.append(
            f"[![Scorecard](https://img.shields.io/ossf-scorecard/github.com/{slug}"
            f"?label=scorecard&{style}&color=00656e)](https://scorecard.dev/viewer/?uri=github.com/{slug})"
        )
    links = ["**[🤝 Contributing](CONTRIBUTING.md)**"]
    if options.visibility == "public":
        links.append("**[🔒 Security](SECURITY.md)**")
    replacements = {
        "@TEMPLATE@:": f"{TEMPLATE_NAME}:",
        "@NAME@": options.name,
        "@OWNER@": options.owner,
        "@BADGES@": "\n".join(badges),
        "@LINKS@": " · ".join(links),
        "@LICENSE@": identifier or "none",
        "@RUNNER@": PUBLIC_RUNNER if options.visibility == "public" else PRIVATE_RUNNER,
    }
    for token, value in replacements.items():
        text = text.replace(token, value)
    return text


def write_documents(root: Path, options: Options) -> None:
    """Writes README.md, CONTRIBUTING.md, AGENTS.md and CONCEPT.md of the new repository."""
    templates = root / "templates"
    for name in DOCUMENTS:
        text = render_document((templates / name).read_text(encoding="utf-8"), options)
        (root / name).write_text(tidy(text), encoding="utf-8")


def name_template(root: Path) -> None:
    """Fills in the name of the template. It runs after the values are replaced, because that
    would turn it into the name of the repository."""
    for name in DOCUMENTS:
        path = root / name
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("@TEMPLATE@", TEMPLATE_NAME), encoding="utf-8")


def write_actionlint_config(root: Path) -> None:
    """Names the label of the own runners. The license step rewrites the SPDX line."""
    (root / ACTIONLINT_CONFIG).write_text(
        "# SPDX-License-Identifier: Apache-2.0\n"
        f"self-hosted-runner:\n  labels:\n    - {PRIVATE_RUNNER}\n",
        encoding="utf-8",
    )


def build(root: Path, options: Options) -> None:
    """Makes the repository in root from the template that is in root."""
    write_documents(root, options)
    if options.visibility == "private":
        write_actionlint_config(root)
    remove_blocks = {"template"}
    if options.license == "none":
        remove_blocks.add("license")
    identifier = LICENSES.get(options.license)
    values = resolved_values(options)
    runner = PUBLIC_RUNNER if options.visibility == "public" else PRIVATE_RUNNER
    for path in text_files(root):
        if is_template_only(path.relative_to(root).as_posix()):
            continue
        original = path.read_text(encoding="utf-8")
        text = original
        if has_marker(text):
            text = strip_blocks(text, remove_blocks)
        text = replace_values(text, values)
        text = set_license(text, identifier)
        if options.visibility == "private" and ".github/workflows" in path.as_posix():
            text = text.replace(f"runs-on: {PUBLIC_RUNNER}", f"runs-on: {runner}")
        if text != original:
            path.write_text(text, encoding="utf-8")
    name_template(root)
    if identifier:
        shutil.copyfile(
            root / "templates" / "licenses" / f"{options.license}.txt", root / "LICENSE"
        )
    else:
        delete(root / "LICENSE")
        mapping = root / ".github" / "affected-checks.json"
        if mapping.exists():
            checks = json.loads(mapping.read_text(encoding="utf-8"))
            for check in ("license-headers", "license-spdx"):
                checks.pop(check, None)
            mapping.write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    if options.visibility == "private":
        for name in ("codeql.yaml", "scorecard.yaml"):
            delete(root / ".github" / "workflows" / name)
    wordmark.write(options.name, root / ".github" / "assets")
    for name in TEMPLATE_ONLY:
        delete(root / name)


def is_template_only(relative: str) -> bool:
    """True for a file of the template that the new repository does not keep."""
    return any(relative == entry or relative.startswith(entry + "/") for entry in TEMPLATE_ONLY)


def delete(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def follow_ups(options: Options) -> list[str]:
    steps = [
        "git add -A && git commit -s -m 'chore: start the repository'",
        "task setup",
        "task check",
        "CONCEPT.md: replace the text under each heading with the concept of this repository "
        "and delete the instruction below the title",
        "add what this kind of repository needs, by the skills (for example go, nuxt, "
        "container-images, helm-chart), and the matching stacks with gitignore-sync add",
    ]
    if options.visibility == "private":
        steps.append(
            f"infrastructure: add {options.name} to repositories of each group in "
            "organizations.ostendorf-cloud.runner_groups in github/terraform.tfvars, add its "
            "required_status_checks (the job names of .github/workflows/check.yaml) and remove "
            "empty"
        )
    else:
        steps.append(
            f"infrastructure: add the required_status_checks of {options.name} "
            "(the job names of .github/workflows/check.yaml) and remove empty"
        )
    return steps


def parse(argv: Sequence[str]) -> tuple[Options, Path | None]:
    parser = argparse.ArgumentParser(prog="new_repo.py", exit_on_error=False)
    parser.add_argument("--name", required=True)
    parser.add_argument("--owner", default=DEFAULT_OWNER)
    parser.add_argument("--license", default="apache-2.0", choices=[*LICENSES, "none"])
    parser.add_argument("--visibility", default="public", choices=["public", "private"])
    parser.add_argument("--target", default="")
    args = parser.parse_args(argv)
    if not NAME_PATTERN.fullmatch(args.name):
        raise argparse.ArgumentError(None, f"the name {args.name!r} is not a repository name")
    for parameter, value in (("name", args.name), ("owner", args.owner)):
        if TEMPLATE_NAME in value.lower():
            raise argparse.ArgumentError(
                None,
                f"the {parameter} {value!r} contains {TEMPLATE_NAME!r}, the name of the template, "
                "which the script replaces",
            )
    options = Options(args.name, args.owner, args.license, args.visibility)
    return options, Path(args.target) if args.target else None


def main(argv: Sequence[str], root: Path = ROOT) -> int:
    try:
        options, target = parse(argv)
    except (argparse.ArgumentError, SystemExit) as error:
        print(f"new repo: {error}", file=sys.stderr)
        return 2
    try:
        if target is not None:
            if target.exists() and any(target.iterdir()):
                raise NewRepoError(f"{target} is not empty")
            shutil.copytree(root, target, ignore=COPY_IGNORE, dirs_exist_ok=True)
            root = target
        build(root, options)
    except NewRepoError as error:
        print(f"new repo: {error}", file=sys.stderr)
        return 2
    leftovers = find_leftovers(root)
    for line in leftovers:
        print(f"new repo: left of the template: {line}", file=sys.stderr)
    if leftovers:
        return 1
    print(f"Created {options.owner}/{options.name}. Next:")
    for step in follow_ups(options):
        print(f"  - {step}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
