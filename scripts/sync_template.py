# SPDX-License-Identifier: Apache-2.0
"""Takes later changes of the template into this repository.

Usage:
    python scripts/sync_template.py [--tag vX.Y.Z] [--apply]

The manifest file (MANIFEST below), written when the repository was created, names the
template, its tag, the variant and the parameters, and holds a hash of every managed file. The
script clones the
template at the tag, renders it with the recorded parameters by running the new_repo.py of that
tag, and compares each managed file:

- the local file still has the recorded hash: it is replaced (--apply) or its diff is shown
- the local file differs from the recorded hash: it is reported as changed locally and kept
- the file is new in the template: it is added (--apply) or listed
- the file left the template: it is reported and kept

Without --tag the newest tag of the template is used. With --apply the file records the new tag
and hashes. Exits 0 when nothing is left to do or the changes were applied, 1 when a change is
waiting or a file is changed locally, 2 for wrong usage or an error.
"""

from __future__ import annotations

import argparse
import difflib
import fnmatch
import hashlib
import json
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The name is split so that new_repo.py does not rewrite it with the template name.
MANIFEST = ".scaff" + "old.json"

# The files the template keeps up to date. Globs over paths relative to the repository root.
MANAGED = (
    ".github/workflows/*.yaml",
    "hooks/git/*",
    "scripts/check_*.py",
    "scripts/commit_msg.py",
    "scripts/license_files.py",
    "scripts/affected_checks.py",
    "scripts/sync_template.py",
    # The managed release.yaml of the variant go-cli calls it, so the two move together.
    "scripts/publish_release_assets.py",
    "renovate.json",
    ".editorconfig",
    ".claude/settings.json",
)


class SyncError(Exception):
    """The sync cannot go on."""


@dataclass
class Plan:
    """What a sync finds, by file path."""

    replace: dict[str, str] = field(default_factory=dict)  # path -> new text
    add: dict[str, str] = field(default_factory=dict)
    local: list[str] = field(default_factory=list)  # changed locally, kept
    removed: list[str] = field(default_factory=list)  # left the template, kept
    record: dict[str, str] = field(default_factory=dict)  # already equal, hash to record

    @property
    def pending(self) -> bool:
        return bool(self.replace or self.add or self.local or self.removed)


def is_managed(path: str) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in MANAGED)


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def managed_hashes(root: Path) -> dict[str, str]:
    """Returns the sha256 of every managed file below root, by relative path."""
    found: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_file() and not relative.startswith(".git/") and is_managed(relative):
            found[relative] = file_hash(path.read_bytes())
    return found


def read_manifest(root: Path) -> dict:
    try:
        data = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SyncError(f"{MANIFEST}: {error}") from error
    for key in ("template", "tag", "variant", "parameters", "files"):
        if key not in data:
            raise SyncError(f"{MANIFEST}: the key {key} is missing")
    return data


def plan_sync(root: Path, recorded: dict[str, str], rendered: Path) -> Plan:
    """Compares the local files with the recorded hashes and the newly rendered files."""
    plan = Plan()
    fresh = managed_hashes(rendered)
    for path, new_hash in fresh.items():
        local = root / path
        local_hash = file_hash(local.read_bytes()) if local.is_file() else None
        text = (rendered / path).read_text(encoding="utf-8")
        if local_hash == new_hash:
            if recorded.get(path) != new_hash:
                plan.record[path] = new_hash
            continue
        if path not in recorded:
            if local_hash is None:
                plan.add[path] = text
            else:
                plan.local.append(path)
        elif local_hash == recorded[path]:
            plan.replace[path] = text
        else:
            plan.local.append(path)
    plan.removed = sorted(path for path in recorded if path not in fresh)
    return plan


def diff_of(root: Path, path: str, new_text: str) -> str:
    old = (root / path).read_text(encoding="utf-8").splitlines(keepends=True)
    lines = difflib.unified_diff(old, new_text.splitlines(keepends=True), f"a/{path}", f"b/{path}")
    return "".join(lines)


def apply_plan(root: Path, plan: Plan, manifest: dict, tag: str, rendered: Path) -> None:
    """Writes the new files and records the new tag and hashes of the files that are in sync."""
    for path, text in {**plan.replace, **plan.add}.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        if (rendered / path).stat().st_mode & 0o111:
            target.chmod(target.stat().st_mode | 0o111)
    fresh = managed_hashes(rendered)
    files = {p: h for p, h in manifest["files"].items() if p in fresh or p in plan.removed}
    for path in [*plan.replace, *plan.add, *plan.record]:
        files[path] = fresh[path]
    manifest["files"] = {p: files[p] for p in sorted(files)}
    manifest["tag"] = tag
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def run(*command: str, cwd: Path | None = None) -> str:
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SyncError(f"{' '.join(command)}: {result.stderr.strip()}")
    return result.stdout


def newest_tag(url: str) -> str:
    """Returns the newest version tag of the template repository."""
    lines = run("git", "ls-remote", "--tags", "--refs", "--sort=-v:refname", url).splitlines()
    tags = [line.split("refs/tags/", 1)[1] for line in lines if "refs/tags/" in line]
    if not tags:
        raise SyncError(f"{url} has no tag")
    return tags[0]


def render(url: str, tag: str, manifest: dict, work: Path) -> Path:
    """Clones the template at the tag and renders it with the recorded parameters."""
    source = work / "template"
    out = work / "rendered"
    run("git", "clone", "--quiet", "--depth", "1", "--branch", tag, url, str(source))
    parameters = manifest["parameters"]
    command = [
        sys.executable,
        str(source / "scripts" / "new_repo.py"),
        "--variant",
        manifest["variant"],
        "--target",
        str(out),
    ]
    for key, value in parameters.items():
        command += [f"--{key}", str(value)]
    run(*command)
    return out


def main(argv: Sequence[str], root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(prog="sync_template.py", exit_on_error=False)
    parser.add_argument("--tag", default="")
    parser.add_argument("--apply", action="store_true")
    try:
        args = parser.parse_args(argv)
    except argparse.ArgumentError, SystemExit:
        return 2
    try:
        manifest = read_manifest(root)
        url = manifest["template"]
        tag = args.tag or newest_tag(url)
        with tempfile.TemporaryDirectory() as directory:
            rendered = render(url, tag, manifest, Path(directory))
            plan = plan_sync(root, manifest["files"], rendered)
            report(root, plan, args.apply)
            if args.apply:
                apply_plan(root, plan, manifest, tag, rendered)
    except SyncError as error:
        print(f"sync template: {error}", file=sys.stderr)
        return 2
    if args.apply:
        return 1 if plan.local else 0
    return 1 if plan.pending else 0


def report(root: Path, plan: Plan, apply: bool) -> None:
    for path, text in plan.replace.items():
        print(f"{'replace' if apply else 'differs'}: {path}")
        if not apply:
            print(diff_of(root, path, text), end="")
    for path in plan.add:
        print(f"{'add' if apply else 'new'}: {path}")
    for path in plan.local:
        print(f"changed locally, kept: {path}")
    for path in plan.removed:
        print(f"no longer in the template, kept: {path}")
    if not plan.pending:
        print("up to date")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
