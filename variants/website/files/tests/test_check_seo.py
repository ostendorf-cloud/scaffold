# SPDX-License-Identifier: Apache-2.0
"""Tests of the search engine check of the built site."""

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_seo  # noqa: E402

SITE = "https://example.org"
LOCALES = ("en-US", "de-DE")
PAGES = ("", "about")


def png(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return check_seo.PNG_SIGNATURE + chunk(b"IHDR", header) + chunk(b"IEND", b"")


def url(locale: str, page: str) -> str:
    return f"{SITE}/{locale}/{page + '/' if page else ''}"


def page_html(locale: str, page: str, **changes: str) -> str:
    values = {
        "lang": locale,
        "title": f"Title {locale} {page}",
        "description": f"Description {locale} {page}",
        "canonical": url(locale, page),
        "h1": "<h1>Heading</h1>",
        "image": f"{SITE}/og/og.png",
        "extra": "",
    }
    values.update(changes)
    alternates = "".join(
        f'<link rel="alternate" hreflang="{other}" href="{url(other, page)}">' for other in LOCALES
    )
    alternates += f'<link rel="alternate" hreflang="x-default" href="{url("en-US", page)}">'
    return (
        f'<!DOCTYPE html><html lang="{values["lang"]}"><head><title>{values["title"]}</title>'
        f'<meta name="description" content="{values["description"]}">'
        f'<link rel="canonical" href="{values["canonical"]}">{alternates}'
        f'<meta property="og:title" content="t"><meta property="og:description" content="d">'
        f'<meta property="og:url" content="{url(locale, page)}">'
        f'<meta property="og:image" content="{values["image"]}">'
        f'<meta name="twitter:card" content="summary_large_image"></head>'
        f'<body>{values["h1"]}<a href="/{locale}/about">about</a>{values["extra"]}</body></html>'
    )


def sitemap(locale: str) -> str:
    entries = ""
    for page in PAGES:
        links = "".join(
            f'<xhtml:link rel="alternate" hreflang="{o}" href="{url(o, page)}"/>' for o in LOCALES
        )
        links += f'<xhtml:link rel="alternate" hreflang="x-default" href="{url("en-US", page)}"/>'
        entries += f"<url><loc>{url(locale, page)}</loc>{links}</url>"
    return (
        '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        f'xmlns:xhtml="http://www.w3.org/1999/xhtml">{entries}</urlset>'
    )


def write(root: Path, relative: str, text: str | bytes) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")


def build_site(root: Path) -> None:
    """Writes a site that passes every check."""
    write(root, "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    index = "".join(
        f"<sitemap><loc>{SITE}/sitemap-{locale}.xml</loc></sitemap>" for locale in LOCALES
    )
    write(
        root,
        "sitemap.xml",
        '<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{index}</sitemapindex>",
    )
    for locale in LOCALES:
        write(root, f"sitemap-{locale}.xml", sitemap(locale))
        for page in PAGES:
            write(root, f"{locale}/{page + '/' if page else ''}index.html", page_html(locale, page))
    write(
        root,
        "index.html",
        '<html><head><meta name="robots" content="noindex, follow"></head></html>',
    )
    write(root, "404.html", "<html></html>")
    write(root, "og/og.png", png(1200, 630))


class CheckSiteTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        build_site(self.root)

    def problems(self) -> list[str]:
        return check_seo.check_site(self.root, SITE)

    def assertProblem(self, text: str):
        found = self.problems()
        self.assertTrue(any(text in problem for problem in found), f"{text!r} not in {found}")

    def test_a_good_site_has_no_finding(self):
        self.assertEqual(self.problems(), [])

    def test_robots_must_name_the_sitemap_and_allow_crawling(self):
        write(self.root, "robots.txt", "User-agent: *\nDisallow: /\n")
        self.assertProblem("disallows the whole site")
        self.assertProblem("does not name the sitemap")

    def test_missing_robots_and_sitemap(self):
        (self.root / "robots.txt").unlink()
        (self.root / "sitemap.xml").unlink()
        self.assertEqual(self.problems(), ["robots.txt is missing", "sitemap.xml is missing"])

    def test_a_locale_sitemap_must_exist(self):
        (self.root / "sitemap-de-DE.xml").unlink()
        self.assertProblem("sitemap-de-DE.xml is missing")

    def test_a_page_of_the_build_must_be_listed(self):
        write(self.root, "en-US/extra/index.html", page_html("en-US", "extra"))
        self.assertProblem("en-US/extra/ is a page of the build that no sitemap lists")

    def test_a_listed_page_must_exist(self):
        (self.root / "de-DE" / "about" / "index.html").unlink()
        self.assertProblem("the sitemap lists a page that the build does not have")

    def test_one_h1(self):
        write(self.root, "en-US/index.html", page_html("en-US", "", h1="<h1>a</h1><h1>b</h1>"))
        self.assertProblem("2 h1 elements")

    def test_title_and_description_are_needed_and_unique(self):
        write(self.root, "en-US/index.html", page_html("en-US", "", title="", description=""))
        self.assertProblem("no title")
        self.assertProblem("no description")
        write(self.root, "en-US/index.html", page_html("en-US", "", title="Title en-US about"))
        self.assertProblem("same title as")

    def test_canonical_must_name_the_page(self):
        write(self.root, "en-US/index.html", page_html("en-US", "", canonical=f"{SITE}/other/"))
        self.assertProblem("canonical is")

    def test_alternates_must_match_the_sitemap_and_name_every_locale(self):
        html = page_html("en-US", "").replace(
            f'<link rel="alternate" hreflang="de-DE" href="{url("de-DE", "")}">', ""
        )
        write(self.root, "en-US/index.html", html)
        self.assertProblem("alternate links differ from the sitemap entry")
        self.assertProblem("not every locale and x-default")

    def test_language_must_match_the_locale(self):
        write(self.root, "en-US/index.html", page_html("en-US", "", lang="de-DE"))
        self.assertProblem("html lang is 'de-DE'")

    def test_the_preview_picture_must_be_on_the_site_and_have_the_size(self):
        write(self.root, "og/og.png", png(100, 100))
        self.assertProblem("is not a PNG of 1200x630")
        write(
            self.root,
            "en-US/index.html",
            page_html("en-US", "", image="https://other.example/a.png"),
        )
        self.assertProblem("is not on the site origin")

    def test_an_internal_link_must_lead_to_a_file(self):
        write(
            self.root,
            "en-US/index.html",
            page_html("en-US", "", extra='<a href="/en-US/gone">x</a>'),
        )
        self.assertProblem("the link /en-US/gone leads to no file")

    def test_an_external_link_and_an_anchor_are_not_followed(self):
        extra = (
            '<a href="https://example.com/x">x</a><a href="#top">y</a><a href="mailto:a@b.c">z</a>'
        )
        write(self.root, "en-US/index.html", page_html("en-US", "", extra=extra))
        self.assertEqual(self.problems(), [])

    def test_the_root_page_needs_noindex(self):
        write(self.root, "index.html", "<html><head></head></html>")
        self.assertProblem("has no noindex")

    def test_a_site_without_pages_is_no_pass(self):
        write(
            self.root,
            "sitemap.xml",
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>',
        )
        self.assertProblem("lists no sitemap of a locale")


class HelperTest(unittest.TestCase):
    def test_site_url_of_reads_the_setting(self):
        text = "# comment\nSITE_URL=https://example.org/\nOTHER=x\n"
        self.assertEqual(check_seo.site_url_of(text), "https://example.org")

    def test_site_url_of_needs_the_setting(self):
        with self.assertRaises(ValueError):
            check_seo.site_url_of("OTHER=x\n")

    def test_file_of_maps_an_address_to_a_file(self):
        public = Path("/p")
        self.assertEqual(
            check_seo.file_of(public, SITE, f"{SITE}/en-US/"), public / "en-US/index.html"
        )
        self.assertEqual(check_seo.file_of(public, SITE, f"{SITE}/og/og.png"), public / "og/og.png")
        self.assertIsNone(check_seo.file_of(public, SITE, "https://other.example/en-US/"))

    def test_main_fails_without_a_build(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "none")
            self.assertEqual(check_seo.main(["--public", missing, "--site-url", SITE]), 2)

    def test_main_passes_on_a_good_site_and_fails_on_a_bad_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build_site(root)
            self.assertEqual(check_seo.main(["--public", str(root), "--site-url", SITE]), 0)
            (root / "robots.txt").unlink()
            self.assertEqual(check_seo.main(["--public", str(root), "--site-url", SITE]), 1)


if __name__ == "__main__":
    unittest.main()
