# SPDX-License-Identifier: Apache-2.0
"""Turns the template into a repository.

Usage:
    python scripts/new_repo.py --name <repo>
        --variant collection|go-cli|go-library|go-service|website
        [--owner ostendorf-cloud] [--domain <host>] [--license apache-2.0|elastic-2.0|none]
        [--visibility public|private] [--homebrew yes|no] [--target <dir>]

--homebrew yes adds the job that writes the Homebrew formula. It needs the variant go-cli, a
public repository and a license. go-cli is always public, because the keyless signature of a
release writes the repository name to a public log.

Without --target the script works in place on the fresh copy of the template and deletes itself
with the rest of the template. With --target it copies the template there first and leaves the
template as it is.

Steps: the overlay of the variant goes over the base. Its fragments go in at the marker
comments. The documents of a new repository are written. The template values are replaced from
one table. The license, the visibility and the .gitignore stacks are applied. What belongs to the
template is deleted, the manifest is written and every file is scanned for what is left of the
template. Exits 0 when the repository is ready, 1 when something of the template is left, 2 for
wrong usage or a missing tool.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_template  # noqa: E402
import wordmark  # noqa: E402

TEMPLATE_URL = "https://github.com/ostendorf-cloud/scaffold"
TEMPLATE_NAME = "scaffold"
VARIANTS = ("collection", "go-cli", "go-library", "go-service", "website")
GO_KEYWORDS = frozenset(
    {
        "break",
        "case",
        "chan",
        "const",
        "continue",
        "default",
        "defer",
        "else",
        "fallthrough",
        "for",
        "func",
        "go",
        "goto",
        "if",
        "import",
        "interface",
        "map",
        "package",
        "range",
        "return",
        "select",
        "struct",
        "switch",
        "type",
        "var",
    }
)
LICENSES = {"apache-2.0": "Apache-2.0", "elastic-2.0": "Elastic-2.0"}
PUBLIC_RUNNER = "ubuntu-latest"
PRIVATE_RUNNER = "ostendorf-cloud-k3s"
DEFAULT_OWNER = "ostendorf-cloud"
NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
PLACEHOLDER_DOMAIN = "scaffold.example.com"
# A directory or file of this name takes the name of the repository, for example cmd/__NAME__.
NAME_PATH = "__NAME__"
# The documents of a new repository, written from the templates directory.
DOCUMENTS = ("README.md", "CONTRIBUTING.md", "AGENTS.md", "CONCEPT.md")
HEAD_LINES = 5

# The template values and what they become. {name}, {owner} and {domain} are the parameters,
# {package} is the Go package name that follows from the name.
# The longest value comes first, so a short one never rewrites a part of a long one.
VALUES: tuple[tuple[str, str], ...] = (
    ("github.com/ostendorf-cloud/scaffold", "github.com/{owner}/{name}"),
    ("ostendorf-cloud/scaffold", "{owner}/{name}"),
    (PLACEHOLDER_DOMAIN, "{domain}"),
    ("scaffoldpkg", "{package}"),
    ("scaffold", "{name}"),
)

# Deleted from the repository, relative to its root. The variants and the templates directory
# hold the inputs, the rest is only for the template itself.
TEMPLATE_ONLY = (
    "variants",
    "templates",
    "tests/test_new_repo.py",
    "tests/test_test_variant.py",
    "tests/test_workflows.py",
    "scripts/new_repo.py",
    "scripts/test_variant.py",
    ".github/affected-checks.template.json",
)
LICENSE_ONLY = (
    "LICENSE",
    "scripts/check_license_headers.py",
    "scripts/check_license_spdx.py",
    "scripts/license_files.py",
    "tests/test_check_license.py",
    "tests/test_license_files.py",
)
COPY_IGNORE = shutil.ignore_patterns(".git", ".tmp", "__pycache__", "node_modules", ".ruff_cache")

# Fragment files by marker. A variant may split one fragment over several files, for example
# tasks.yaml and tasks.web.yaml. They are joined in the order of their names.
FRAGMENTS = {
    "tools": "tools*.toml",
    "tasks": "tasks*.yaml",
    "check-deps": "check-deps*.yaml",
    "jobs": "jobs*.yaml",
    "codeql": "codeql*.yaml",
}
SINGLE_MARKER = re.compile(
    r"^[ \t]*(?:#|//)[ \t]*scaffold:(tools|tasks|check-deps|jobs|codeql)[ \t]*$"
)
BLOCK_MARKER = re.compile(
    r"^[ \t]*(?:#|//)[ \t]*scaffold:(license|template|homebrew) (begin|end)[ \t]*$"
)
SPDX_LINE = re.compile(r"^(.*SPDX-License-Identifier:[ \t]*)Apache-2\.0(.*)$")
TEMPLATE_WORD = re.compile(re.escape(TEMPLATE_NAME) + r"|scaffold:", re.IGNORECASE)


@dataclass(frozen=True)
class Options:
    name: str
    variant: str
    owner: str = DEFAULT_OWNER
    domain: str = ""
    license: str = "apache-2.0"
    visibility: str = "public"
    homebrew: str = "no"

    @property
    def domain_or_default(self) -> str:
        return self.domain or f"{self.name}.ostendorf.cloud"

    def parameters(self) -> dict[str, str]:
        return {
            "name": self.name,
            "owner": self.owner,
            "domain": self.domain_or_default,
            "license": self.license,
            "visibility": self.visibility,
            "homebrew": self.homebrew,
        }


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


def insert_fragments(text: str, fragments: dict[str, str]) -> str:
    """Puts each fragment at its marker comment and removes the marker line."""
    out = []
    for line in text.splitlines():
        match = SINGLE_MARKER.match(line)
        if not match:
            out.append(line)
        elif match[1] in fragments:
            out.append(fragments[match[1]].rstrip("\n"))
    return tidy("\n".join(out))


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
    return any(SINGLE_MARKER.match(line) or BLOCK_MARKER.match(line) for line in text.splitlines())


def replace_values(text: str, values: Sequence[tuple[str, str]]) -> str:
    """Replaces the values. A marker that is still there stays, so the scan can find it."""
    text = text.replace(f"{TEMPLATE_NAME}:", "\0")
    for old, new in values:
        text = text.replace(old, new)
    return text.replace("\0", f"{TEMPLATE_NAME}:")


def package_name(name: str) -> str:
    """Returns the Go package name: the repository name without -go and without hyphens."""
    return name.removesuffix("-go").replace("-", "")


def refusal(options: Options) -> str:
    """Returns why the options do not go together, or an empty string."""
    if options.homebrew == "yes":
        if options.variant != "go-cli":
            return "--homebrew yes needs --variant go-cli, the only variant with a formula"
        if options.visibility == "private":
            return "--homebrew yes needs a public repository: Homebrew downloads without a login"
        if options.license == "none":
            return "--homebrew yes needs a license: a formula names one"
    if options.variant == "go-cli" and options.visibility == "private":
        return (
            "go-cli needs a public repository: the keyless signature of a release writes the "
            "repository name to a public log for good"
        )
    package = package_name(options.name)
    if options.variant == "go-library" and (package in GO_KEYWORDS or package == "main"):
        return f"the name {options.name!r} gives the Go package {package!r}, which Go reserves"
    return ""


def resolved_values(options: Options) -> list[tuple[str, str]]:
    parameters = {
        "name": options.name,
        "owner": options.owner,
        "domain": options.domain_or_default,
        "package": package_name(options.name),
    }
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


def set_license_values(text: str, identifier: str | None) -> str:
    """Rewrites the license identifier that is left after the first lines.

    It is the value of a label, a manifest key or an API description. UNLICENSED is the npm
    word for a repository without a license.
    """
    lines = text.splitlines(keepends=True)
    head, rest = "".join(lines[:HEAD_LINES]), "".join(lines[HEAD_LINES:])
    return head + rest.replace("Apache-2.0", identifier or "UNLICENSED")


def find_leftovers(root: Path) -> list[str]:
    """Returns file:line for every line that still has the template name or a marker.

    The documents of a new repository name the template and the manifest on purpose.
    """
    accepted = (f"template `{TEMPLATE_NAME}`", f"`{sync_template.MANIFEST}`")
    found = []
    for path in text_files(root):
        relative = path.relative_to(root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            searched = line
            if relative in DOCUMENTS:
                for mention in accepted:
                    searched = searched.replace(mention, " ")
            if not TEMPLATE_WORD.search(searched):
                continue
            if relative == sync_template.MANIFEST and TEMPLATE_URL in line:
                continue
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
        "@NAME@": options.name,
        "@OWNER@": options.owner,
        "@VARIANT@": options.variant,
        "@DOMAIN@": options.domain_or_default,
        "@BADGES@": "\n".join(badges),
        "@LINKS@": " · ".join(links),
        "@LICENSE@": identifier or "none",
        "@RUNNER@": PUBLIC_RUNNER if options.visibility == "public" else PRIVATE_RUNNER,
    }
    for token, value in replacements.items():
        text = text.replace(token, value)
    return text


def fragment_text(path: Path) -> str:
    """Reads a fragment without its SPDX line. A YAML file needs the line for the license check."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    while lines and ("SPDX-License-Identifier" in lines[0] or not lines[0].strip()):
        lines.pop(0)
    return "".join(lines)


def apply_overlay(root: Path, options: Options) -> dict[str, str]:
    """Copies the overlay of the variant over the base and returns its fragments by marker."""
    variant = root / "variants" / options.variant
    if not variant.is_dir():
        raise NewRepoError(f"no variant {options.variant} in {root / 'variants'}")
    files = variant / "files"
    if files.is_dir():
        shutil.copytree(files, root, dirs_exist_ok=True)
    fragments = {}
    for marker, pattern in FRAGMENTS.items():
        paths = sorted((variant / "fragments").glob(pattern))
        if paths:
            fragments[marker] = "\n".join(fragment_text(p) for p in paths)
    return fragments


def write_documents(root: Path, options: Options) -> None:
    """Writes README.md, CONTRIBUTING.md, AGENTS.md and CONCEPT.md of the new repository."""
    templates = root / "templates"
    for name in DOCUMENTS:
        text = render_document((templates / name).read_text(encoding="utf-8"), options)
        notes = root / "variants" / options.variant / "fragments" / f"{name.lower()}"
        if notes.is_file():
            text = text.rstrip("\n") + "\n\n" + notes.read_text(encoding="utf-8")
        (root / name).write_text(tidy(text), encoding="utf-8")


def name_template(root: Path) -> None:
    """Fills in the template and its manifest. It runs after the values are replaced, because
    that would turn both names into the name of the repository."""
    for name in DOCUMENTS:
        path = root / name
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            text = text.replace("@TEMPLATE@", TEMPLATE_NAME)
            path.write_text(text.replace("@MANIFEST@", sync_template.MANIFEST), encoding="utf-8")


def stacks_of(root: Path, variant: str) -> list[str]:
    path = root / "variants" / variant / "stacks"
    if not path.is_file():
        return []
    return [
        s.strip()
        for s in path.read_text(encoding="utf-8").replace("\n", ",").split(",")
        if s.strip()
    ]


def run_tool(command: list[str], cwd: Path) -> None:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as error:
        raise NewRepoError(f"{command[0]} is not installed, run task setup first") from error
    if result.returncode != 0:
        raise NewRepoError(f"{' '.join(command)}: {result.stderr.strip() or result.stdout.strip()}")


def template_tag(root: Path) -> str:
    """Returns the tag the template is at, or dev."""
    result = subprocess.run(
        ["git", "describe", "--tags", "--exact-match"], cwd=root, capture_output=True, text=True
    )
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else "dev"


def build(root: Path, options: Options, tag: str, tool: Callable[[list[str], Path], None]) -> None:
    """Makes the repository in root from the template that is in root."""
    fragments = apply_overlay(root, options)
    write_documents(root, options)
    remove_blocks = {"template"}
    if options.license == "none":
        remove_blocks.add("license")
    if options.homebrew != "yes":
        remove_blocks.add("homebrew")
    identifier = LICENSES.get(options.license)
    values = resolved_values(options)
    runner = PUBLIC_RUNNER if options.visibility == "public" else PRIVATE_RUNNER
    for path in text_files(root):
        if is_template_only(path.relative_to(root).as_posix()):
            continue
        original = path.read_text(encoding="utf-8")
        text = original
        if has_marker(text):
            text = strip_blocks(insert_fragments(text, fragments), remove_blocks)
        text = replace_values(text, values)
        text = set_license(text, identifier)
        if has_license_values(path.relative_to(root).as_posix()):
            text = set_license_values(text, identifier)
        if options.visibility == "private" and ".github/workflows" in path.as_posix():
            text = text.replace(f"runs-on: {PUBLIC_RUNNER}", f"runs-on: {runner}")
            # The own runners have Podman, the hosted runner has Docker.
            text = text.replace("COMPOSE: docker compose", "COMPOSE: podman compose")
        if text != original:
            path.write_text(text, encoding="utf-8")
    name_template(root)
    rename_paths(root, options.name)
    if identifier:
        shutil.copyfile(
            root / "templates" / "licenses" / f"{options.license}.txt", root / "LICENSE"
        )
    else:
        for name in LICENSE_ONLY:
            delete(root / name)
    if options.visibility == "private":
        for name in ("codeql.yaml", "scorecard.yaml"):
            delete(root / ".github" / "workflows" / name)
    stacks = stacks_of(root, options.variant)
    if stacks:
        tool(["gitignore-sync", "add", *stacks], root)
    wordmark.write(options.name, root / ".github" / "assets")
    for name in TEMPLATE_ONLY:
        delete(root / name)
    manifest = {
        "template": TEMPLATE_URL,
        "tag": tag,
        "variant": options.variant,
        "parameters": options.parameters(),
        "files": sync_template.managed_hashes(root),
    }
    (root / sync_template.MANIFEST).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def has_license_values(relative: str) -> bool:
    """True for the files that may hold an identifier as a value: not scripts, tests, lockfiles."""
    name = relative.rsplit("/", 1)[-1]
    if name in ("LICENSE", "pnpm-lock.yaml", sync_template.MANIFEST):
        return False
    return not relative.endswith(".py") and not relative.startswith("tests/")


def rename_paths(root: Path, name: str) -> None:
    """Renames every directory and file called __NAME__ to the name of the repository."""
    paths = [p for p in root.rglob(NAME_PATH) if ".git" not in p.relative_to(root).parts]
    for path in sorted(paths, key=lambda p: len(p.parts), reverse=True):
        path.rename(path.with_name(name))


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
    ]
    if options.homebrew == "yes":
        steps.append("Taskfile.yaml: fill in the description of the formula in release:formula")
    if options.visibility == "private":
        steps.append(
            f"infrastructure: add {options.name} to runner_group_repositories, add its "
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
    parser.add_argument("--variant", required=True, choices=VARIANTS)
    parser.add_argument("--owner", default=DEFAULT_OWNER)
    parser.add_argument("--domain", default="")
    parser.add_argument("--license", default="apache-2.0", choices=[*LICENSES, "none"])
    parser.add_argument("--visibility", default="public", choices=["public", "private"])
    parser.add_argument("--homebrew", default="no", choices=["yes", "no"])
    parser.add_argument("--target", default="")
    args = parser.parse_args(argv)
    if not NAME_PATTERN.fullmatch(args.name):
        raise argparse.ArgumentError(None, f"the name {args.name!r} is not a repository name")
    options = Options(
        args.name,
        args.variant,
        args.owner,
        args.domain,
        args.license,
        args.visibility,
        args.homebrew,
    )
    if reason := refusal(options):
        raise argparse.ArgumentError(None, reason)
    return options, Path(args.target) if args.target else None


def main(argv: Sequence[str], root: Path = ROOT) -> int:
    try:
        options, target = parse(argv)
    except (argparse.ArgumentError, SystemExit) as error:
        print(f"new repo: {error}", file=sys.stderr)
        return 2
    tag = template_tag(root)
    try:
        if target is not None:
            if target.exists() and any(target.iterdir()):
                raise NewRepoError(f"{target} is not empty")
            shutil.copytree(root, target, ignore=COPY_IGNORE, dirs_exist_ok=True)
            root = target
        build(root, options, tag, run_tool)
    except NewRepoError as error:
        print(f"new repo: {error}", file=sys.stderr)
        return 2
    leftovers = find_leftovers(root)
    for line in leftovers:
        print(f"new repo: left of the template: {line}", file=sys.stderr)
    if leftovers:
        return 1
    print(f"Created {options.owner}/{options.name} from the variant {options.variant}. Next:")
    for step in follow_ups(options):
        print(f"  - {step}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
