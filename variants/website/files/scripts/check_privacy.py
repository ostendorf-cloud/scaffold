# SPDX-License-Identifier: Apache-2.0
"""Checks privacy.yaml against the shape of the skill website and against the site.

Usage:
    python scripts/check_privacy.py [--root <repository>]

The shape: `hosting` (provider, country), `logs` (fields, retention_days), `forms[]` (fields,
purpose, recipient, retention), `third_parties[]` (name, purpose, data, country, legal_basis) and
`storage[]` (key, purpose, duration, necessary). An empty list is `[]`, and no key is left out.

The file is read with the small reader below, which knows the part of YAML that the file uses:
maps, lists, flow lists, comments, numbers, booleans and strings. The script keeps to the
standard library.

Against the site, the script finds:
- a cookie key in apps/site/nuxt.config.ts (`cookieKey`) and a `localStorage` key in
  apps/site/public/*.js and apps/site/app (`getItem`, `setItem`) without a `storage` entry,
- a `storage` entry for a key the site does not write,
- a CSP origin in build/site/static-server.yaml (`csp.connect`, `csp.img`) when `third_parties`
  has fewer entries than the CSP has origins.

Exits 0 when nothing is wrong, 1 when a finding was printed, 2 for wrong usage.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOP_KEYS = ("hosting", "logs", "forms", "third_parties", "storage")
SHAPES: dict[str, dict[str, type | tuple[type, ...]]] = {
    "hosting": {"provider": str, "country": str},
    "logs": {"fields": list, "retention_days": int},
    "forms": {"fields": list, "purpose": str, "recipient": str, "retention": str},
    "third_parties": {
        "name": str,
        "purpose": str,
        "data": list,
        "country": str,
        "legal_basis": str,
    },
    "storage": {"key": str, "purpose": str, "duration": str, "necessary": bool},
}


class ParseError(Exception):
    """The text is not in the part of YAML that this reader knows."""


def strip_comment(line: str) -> str:
    """Removes a comment that starts with # at the start or after a space, outside quotes."""
    quote = ""
    for index, char in enumerate(line):
        if quote:
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index].rstrip()
    return line.rstrip()


def scalar(text: str) -> Any:
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        return [scalar(part) for part in inner.split(",")] if inner else []
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def lines_of(text: str) -> list[tuple[int, str, int]]:
    """Returns (indent, content, line number) for every line that holds content."""
    result = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = strip_comment(raw)
        if line.strip():
            if "\t" in line[: len(line) - len(line.lstrip())]:
                raise ParseError(f"line {number}: a tab in the indentation")
            result.append((len(line) - len(line.lstrip(" ")), line.strip(), number))
    return result


def parse_block(lines: list[tuple[int, str, int]], start: int, indent: int) -> tuple[Any, int]:
    """Parses the map or list that starts at lines[start] with the given indent."""
    if lines[start][1].startswith("- ") or lines[start][1] == "-":
        return parse_list(lines, start, indent)
    return parse_map(lines, start, indent)


def parse_map(lines: list[tuple[int, str, int]], start: int, indent: int) -> tuple[dict, int]:
    result: dict[str, Any] = {}
    index = start
    while index < len(lines) and lines[index][0] >= indent:
        level, content, number = lines[index]
        if level != indent:
            raise ParseError(f"line {number}: unexpected indentation")
        key, separator, rest = content.partition(":")
        if not separator or content.startswith("- "):
            raise ParseError(f"line {number}: expected `key: value`")
        key = key.strip()
        if key in result:
            raise ParseError(f"line {number}: the key {key} appears twice")
        index += 1
        if rest.strip():
            result[key] = scalar(rest)
        elif index < len(lines) and (
            lines[index][0] > indent
            or (lines[index][0] == indent and lines[index][1].startswith("-"))
        ):
            result[key], index = parse_block(lines, index, lines[index][0])
        else:
            result[key] = None
    return result, index


def parse_list(lines: list[tuple[int, str, int]], start: int, indent: int) -> tuple[list, int]:
    result: list[Any] = []
    index = start
    while index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("-"):
        _, content, number = lines[index]
        body = content[1:].strip()
        if not body:
            raise ParseError(f"line {number}: an empty list item")
        if ":" in body and not body.startswith(("[", '"', "'")):
            # A map whose first key sits on the line of the dash.
            inner = indent + 2
            lines[index] = (inner, body, number)
            item, index = parse_map(lines, index, inner)
            result.append(item)
        else:
            result.append(scalar(body))
            index += 1
    return result, index


def parse(text: str) -> dict[str, Any]:
    lines = lines_of(text)
    if not lines:
        raise ParseError("the file is empty")
    data, end = parse_map(lines, 0, lines[0][0])
    if end != len(lines):
        raise ParseError(f"line {lines[end][2]}: unexpected content")
    return data


def check_type(where: str, key: str, value: Any, wanted: type | tuple[type, ...]) -> list[str]:
    if wanted is int and (isinstance(value, bool) or not isinstance(value, int)):
        return [f"{where}.{key} is not a whole number"]
    if wanted is bool and not isinstance(value, bool):
        return [f"{where}.{key} is not true or false"]
    if wanted is list:
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(v, str) and v for v in value)
        ):
            return [f"{where}.{key} is not a non-empty list of texts"]
        return []
    if wanted is str and (not isinstance(value, str) or not value.strip()):
        return [f"{where}.{key} is empty or not a text"]
    return []


def check_shape(data: dict[str, Any]) -> list[str]:
    problems = []
    for key in TOP_KEYS:
        if key not in data:
            problems.append(f"the key {key} is missing")
    for key in data:
        if key not in TOP_KEYS:
            problems.append(f"the key {key} is not in the schema")
    for key in ("hosting", "logs"):
        section = data.get(key)
        if not isinstance(section, dict):
            if key in data:
                problems.append(f"{key} is not a map")
            continue
        problems += check_fields(key, section, SHAPES[key])
    for key in ("forms", "third_parties", "storage"):
        entries = data.get(key)
        if key not in data:
            continue
        if not isinstance(entries, list):
            problems.append(f"{key} is not a list (write an empty list as [])")
            continue
        for number, entry in enumerate(entries):
            where = f"{key}[{number}]"
            if not isinstance(entry, dict):
                problems.append(f"{where} is not a map")
                continue
            problems += check_fields(where, entry, SHAPES[key])
    hosting = data.get("hosting")
    country = hosting.get("country") if isinstance(hosting, dict) else None
    if isinstance(country, str) and not re.fullmatch(r"[A-Z]{2}", country):
        problems.append("hosting.country is not a two letter country code")
    logs = data.get("logs")
    days = logs.get("retention_days") if isinstance(logs, dict) else None
    if isinstance(days, int) and not isinstance(days, bool) and days < 1:
        problems.append("logs.retention_days is below 1")
    return problems


def check_fields(where: str, section: dict[str, Any], shape: dict[str, Any]) -> list[str]:
    problems = []
    for key, wanted in shape.items():
        if key not in section:
            problems.append(f"{where}.{key} is missing")
        else:
            problems += check_type(where, key, section[key], wanted)
    for key in section:
        if key not in shape:
            problems.append(f"{where}.{key} is not in the schema")
    return problems


def written_keys(root: Path) -> set[str]:
    """The cookie keys and localStorage keys that the site writes."""
    site = root / "apps" / "site"
    keys: set[str] = set()
    config = site / "nuxt.config.ts"
    if config.is_file():
        keys.update(
            re.findall(r"cookieKey:\s*['\"]([^'\"]+)['\"]", config.read_text(encoding="utf-8"))
        )
    sources = list((site / "public").glob("*.js")) + list((site / "app").rglob("*.[tv][sv]*"))
    for path in sources:
        text = path.read_text(encoding="utf-8")
        keys.update(re.findall(r"localStorage\.(?:getItem|setItem)\(\s*['\"]([^'\"]+)['\"]", text))
    return keys


def csp_origins(root: Path) -> list[str]:
    """The origins in csp.connect and csp.img of the static-server manifest."""
    path = root / "build" / "site" / "static-server.yaml"
    if not path.is_file():
        return []
    csp = parse(path.read_text(encoding="utf-8")).get("csp")
    origins: list[str] = []
    if isinstance(csp, dict):
        for key in ("connect", "img"):
            values = csp.get(key)
            if isinstance(values, list):
                origins += [v for v in values if isinstance(v, str) and re.match(r"[a-z]+://", v)]
    return origins


def check_site(data: dict[str, Any], root: Path) -> list[str]:
    problems = []
    storage = data.get("storage")
    declared = (
        {
            entry["key"]
            for entry in storage
            if isinstance(entry, dict) and isinstance(entry.get("key"), str)
        }
        if isinstance(storage, list)
        else set()
    )
    written = written_keys(root)
    for key in sorted(written - declared):
        problems.append(f"the site writes the key {key}, and storage has no entry for it")
    for key in sorted(declared - written):
        problems.append(f"storage lists the key {key}, and the site does not write it")
    third = data.get("third_parties")
    origins = csp_origins(root)
    if origins and (not isinstance(third, list) or len(third) < len(origins)):
        problems.append(
            f"the CSP names {len(origins)} origins ({', '.join(origins)}), "
            "and third_parties has fewer entries"
        )
    return problems


def check(root: Path) -> list[str]:
    path = root / "privacy.yaml"
    if not path.is_file():
        return ["privacy.yaml does not exist"]
    try:
        data = parse(path.read_text(encoding="utf-8"))
    except ParseError as error:
        return [f"privacy.yaml: {error}"]
    return [f"privacy.yaml: {p}" for p in check_shape(data)] + check_site(data, root)


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Check privacy.yaml against its schema and the site."
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    problems = check(args.root)
    for problem in problems:
        print(f"privacy: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("privacy: privacy.yaml has the schema and lists every key the site writes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
