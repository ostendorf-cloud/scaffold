# SPDX-License-Identifier: Apache-2.0
"""Checks the search engine data of the built site, without a browser.

Usage:
    python scripts/check_seo.py [--public apps/site/.output/public] [--site-url <url>]

The script reads the files that `task build:site` wrote. The site address is SITE_URL of
build/site/build.env, which is the address that the build wrote into the files.

- robots.txt allows crawling and names the sitemap index.
- The sitemap index lists one sitemap for each locale, every sitemap exists and lists pages of
  its own locale only.
- The sitemaps list exactly the indexable pages: every page of a locale folder is listed and every
  listed page exists.
- Every listed page has the locale in its html lang attribute, one h1, a title and a description
  that no other page has, one absolute canonical link that names the page, alternate links that
  match its sitemap entry and name every locale and x-default, Open Graph and Twitter card data,
  and a picture of 1200 by 630 pixels from the own origin.
- The root page carries noindex. The page for an unknown address is a shell that the browser fills,
  and the server sends it with the status 404, so it is not indexed.
- Every internal link of every page leads to a file of the build.

Exits 0 when nothing is wrong, 1 when a finding was printed, 2 for wrong usage.
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PUBLIC = ROOT / "apps" / "site" / ".output" / "public"
BUILD_ENV = ROOT / "build" / "site" / "build.env"
OG_SIZE = (1200, 630)
SITEMAP_NS = {
    "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "x": "http://www.w3.org/1999/xhtml",
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass
class Page:
    """What a search engine reads from the head and the body of a page."""

    lang: str = ""
    title: str = ""
    h1: int = 0
    meta: dict[str, str] = field(default_factory=dict)
    canonicals: list[str] = field(default_factory=list)
    alternates: dict[str, str] = field(default_factory=dict)
    links: list[str] = field(default_factory=list)


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {key: value or "" for key, value in attrs}
        if tag == "html":
            self.page.lang = a.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "h1":
            self.page.h1 += 1
        elif tag == "meta":
            key = a.get("name") or a.get("property")
            if key and "content" in a:
                self.page.meta.setdefault(key, a["content"])
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.page.canonicals.append(a.get("href", ""))
            elif a.get("rel") == "alternate" and a.get("hreflang"):
                self.page.alternates[a["hreflang"]] = a.get("href", "")
        elif tag == "a" and a.get("href"):
            self.page.links.append(a["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.page.title += data


def read_page(text: str) -> Page:
    reader = _Reader()
    reader.feed(text)
    reader.close()
    return reader.page


def png_size(path: Path) -> tuple[int, int] | None:
    """Returns the width and height of a PNG file, or None when it is none."""
    head = path.read_bytes()[:24]
    if len(head) < 24 or not head.startswith(PNG_SIGNATURE) or head[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def site_url_of(text: str) -> str:
    """Returns the value of SITE_URL in the text of build.env, without a trailing slash."""
    for line in text.splitlines():
        key, separator, value = line.strip().partition("=")
        if separator and key.strip() == "SITE_URL":
            return value.strip().rstrip("/")
    raise ValueError("SITE_URL is not set in build/site/build.env")


def file_of(public: Path, site_url: str, url: str) -> Path | None:
    """Returns the file of the build that an address of the site is, or None for another origin."""
    if url != site_url and not url.startswith(site_url + "/"):
        return None
    relative = url[len(site_url) :].strip("/")
    target = public / relative
    if target.suffix:
        return target
    return target / "index.html"


@dataclass
class Entry:
    loc: str
    alternates: dict[str, str]


def parse_sitemap(text: str) -> list[Entry]:
    entries = []
    for url in ET.fromstring(text).findall("s:url", SITEMAP_NS):
        loc = (url.findtext("s:loc", default="", namespaces=SITEMAP_NS)).strip()
        alternates = {
            link.get("hreflang", ""): link.get("href", "")
            for link in url.findall("x:link", SITEMAP_NS)
            if link.get("rel") == "alternate"
        }
        entries.append(Entry(loc, alternates))
    return entries


def parse_index(text: str) -> list[str]:
    root = ET.fromstring(text)
    return [(el.text or "").strip() for el in root.findall("s:sitemap/s:loc", SITEMAP_NS)]


def check_robots(public: Path, site_url: str) -> list[str]:
    path = public / "robots.txt"
    if not path.is_file():
        return ["robots.txt is missing"]
    text = path.read_text(encoding="utf-8")
    problems = []
    lines = [line.strip() for line in text.splitlines()]
    if "User-agent: *" not in lines:
        problems.append("robots.txt has no User-agent: *")
    if "Disallow: /" in lines:
        problems.append("robots.txt disallows the whole site")
    if f"Sitemap: {site_url}/sitemap.xml" not in lines:
        problems.append(f"robots.txt does not name the sitemap {site_url}/sitemap.xml")
    return problems


def check_page(
    entry: Entry, public: Path, site_url: str, locales: set[str], locale: str
) -> tuple[list[str], Page | None]:
    where = entry.loc
    path = file_of(public, site_url, entry.loc)
    if path is None or not path.is_file():
        return [f"{where}: the sitemap lists a page that the build does not have"], None
    page = read_page(path.read_text(encoding="utf-8"))
    problems = []

    def need(ok: bool, message: str) -> None:
        if not ok:
            problems.append(f"{where}: {message}")

    need(page.lang == locale, f"html lang is {page.lang!r}, not {locale!r}")
    need(page.h1 == 1, f"{page.h1} h1 elements, not one")
    need(page.title.strip() != "", "no title")
    need(page.meta.get("description", "").strip() != "", "no description")
    need(page.canonicals == [entry.loc], f"canonical is {page.canonicals}, not [{entry.loc!r}]")
    need(page.alternates == entry.alternates, "alternate links differ from the sitemap entry")
    need(
        set(page.alternates) == locales | {"x-default"},
        f"alternate links name {sorted(page.alternates)}, not every locale and x-default",
    )
    need(
        all(href.startswith(site_url + "/") for href in page.alternates.values()),
        "an alternate link is not absolute on the site address",
    )
    for key in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
        need(page.meta.get(key, "") != "", f"no {key}")
    need(page.meta.get("og:url") == entry.loc, "og:url is not the address of the page")
    image = page.meta.get("og:image", "")
    image_file = file_of(public, site_url, image) if image else None
    if image:
        need(image_file is not None, f"og:image {image} is not on the site origin")
    if image_file is not None:
        size = png_size(image_file) if image_file.is_file() else None
        need(size == OG_SIZE, f"og:image {image} is not a PNG of {OG_SIZE[0]}x{OG_SIZE[1]}")
    return problems, page


def internal_target(href: str, page_dir: Path, public: Path) -> Path | None:
    """Returns the file an internal link leads to, or None for an external link or an anchor."""
    parts = urlsplit(href)
    if parts.scheme or parts.netloc or not parts.path:
        return None
    if parts.path.startswith("/"):
        target = public / parts.path.lstrip("/")
    else:
        target = page_dir / parts.path
    return target if target.suffix else target / "index.html"


def check_links(public: Path) -> list[str]:
    problems = []
    for html in sorted(public.rglob("*.html")):
        page = read_page(html.read_text(encoding="utf-8"))
        for href in page.links:
            target = internal_target(href, html.parent, public)
            if target is not None and not target.is_file():
                problems.append(f"{html.relative_to(public)}: the link {href} leads to no file")
    return problems


def check_noindex(public: Path) -> list[str]:
    path = public / "index.html"
    if not path.is_file():
        return ["index.html is missing"]
    if "noindex" not in read_page(path.read_text(encoding="utf-8")).meta.get("robots", ""):
        return ["index.html, the root page, has no noindex"]
    return []


def check_site(public: Path, site_url: str) -> list[str]:
    problems = check_robots(public, site_url)
    index = public / "sitemap.xml"
    if not index.is_file():
        return [*problems, "sitemap.xml is missing"]
    sitemap_urls = parse_index(index.read_text(encoding="utf-8"))
    locales: set[str] = set()
    for url in sitemap_urls:
        match = re.fullmatch(
            re.escape(site_url) + r"/sitemap-([A-Za-z]{2,3}-[A-Za-z]{2})\.xml", url
        )
        if not match:
            problems.append(f"sitemap.xml lists {url}, which is no sitemap of a locale")
        else:
            locales.add(match[1])
    if not locales:
        problems.append("sitemap.xml lists no sitemap of a locale")

    listed: set[str] = set()
    titles: dict[str, str] = {}
    descriptions: dict[str, str] = {}
    for locale in sorted(locales):
        path = public / f"sitemap-{locale}.xml"
        if not path.is_file():
            problems.append(f"sitemap-{locale}.xml is missing")
            continue
        for entry in parse_sitemap(path.read_text(encoding="utf-8")):
            if entry.loc in listed:
                problems.append(f"{entry.loc} is listed twice")
            listed.add(entry.loc)
            if not (entry.loc.startswith(f"{site_url}/{locale}/")):
                problems.append(f"{entry.loc}: listed in the sitemap of {locale}")
            found, page = check_page(entry, public, site_url, locales, locale)
            problems += found
            if page is not None:
                for kind, seen, value in (
                    ("title", titles, page.title.strip()),
                    ("description", descriptions, page.meta.get("description", "").strip()),
                ):
                    if value and value in seen:
                        problems.append(f"{entry.loc}: same {kind} as {seen[value]}")
                    seen.setdefault(value, entry.loc)

    if not listed:
        problems.append("the sitemaps list no page")
    for locale in sorted(locales):
        for html in sorted((public / locale).rglob("index.html")):
            relative = html.parent.relative_to(public).as_posix()
            url = f"{site_url}/{relative}/"
            if url not in listed:
                problems.append(f"{url} is a page of the build that no sitemap lists")
    problems += check_noindex(public)
    problems += check_links(public)
    return problems


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description="Check the search engine data of the built site.")
    parser.add_argument("--public", type=Path, default=DEFAULT_PUBLIC)
    parser.add_argument("--site-url", default=None)
    args = parser.parse_args(argv)
    if not args.public.is_dir():
        print(f"seo: {args.public} does not exist, run task build:site first", file=sys.stderr)
        return 2
    try:
        site_url = (args.site_url or site_url_of(BUILD_ENV.read_text(encoding="utf-8"))).rstrip("/")
    except (OSError, ValueError) as error:
        print(f"seo: {error}", file=sys.stderr)
        return 2
    problems = check_site(args.public, site_url)
    for problem in problems:
        print(f"seo: {problem}", file=sys.stderr)
    if problems:
        return 1
    count = sum(1 for _ in args.public.glob("*/index.html"))
    print(f"seo: ok, {count} locales checked for {site_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
