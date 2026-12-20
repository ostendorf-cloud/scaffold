# SPDX-License-Identifier: Apache-2.0
"""Builds the site with the settings of its image and checks what the build holds.

The environment of the build is in `build/site/build.env`. The image build reads the same file,
so a check never tests a build that differs from the image: there is one place for the settings.

Usage:
    python scripts/site_build.py build
    python scripts/site_build.py verify
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "apps" / "site"
PACKAGE = "@scaffold/site"

# What a built site must hold, below `.output/public`.
EXPECTED = (
    "index.html",
    "404.html",
    "robots.txt",
    "sitemap.xml",
    "sitemap-en-US.xml",
    "sitemap-de-DE.xml",
    "favicon.svg",
    "en-US/index.html",
    "en-US/about/index.html",
    "de-DE/index.html",
    "de-DE/about/index.html",
    "og/og.png",
)


def parse_environment(text: str) -> dict[str, str]:
    """The `KEY=value` lines of an environment file. Blank lines and comments are skipped."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if separator and key:
            values[key.strip()] = value.strip()
    return values


def missing_files(public: Path) -> list[str]:
    """Files that the build must have written and did not."""
    return [relative for relative in EXPECTED if not (public / relative).is_file()]


def source_maps(public: Path) -> list[str]:
    """Source maps in a build. An image never ships them."""
    return sorted(path.relative_to(public).as_posix() for path in public.rglob("*.map"))


def build(env: Mapping[str, str] | None = None) -> int:
    values = parse_environment((ROOT / "build" / "site" / "build.env").read_text(encoding="utf-8"))
    shutil.rmtree(SITE / ".output", ignore_errors=True)
    merged = {**os.environ, **(env or {}), **values}
    command = ["pnpm", "--filter", PACKAGE, "exec", "nuxt", "generate"]
    return subprocess.run(command, check=False, env=merged, cwd=ROOT).returncode


def verify() -> int:
    public = SITE / ".output" / "public"
    problems = [f"{relative} is missing" for relative in missing_files(public)]
    problems += [f"{relative} is a source map" for relative in source_maps(public)]
    for problem in problems:
        print(f"site build: {problem}", file=sys.stderr)
    return 1 if problems else 0


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("build", "verify"):
        print("usage: site_build.py build|verify", file=sys.stderr)
        return 2
    return build() if argv[1] == "build" else verify()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
