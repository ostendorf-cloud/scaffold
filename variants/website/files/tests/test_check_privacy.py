# SPDX-License-Identifier: Apache-2.0
"""Tests of the privacy.yaml check."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_privacy  # noqa: E402

GOOD = """\
# A comment
hosting:
  provider: Example Hosting
  country: DE
logs:
  fields: [time, path, status]  # a trailing comment
  retention_days: 7
forms: []
third_parties:
  - name: Example Maps
    purpose: Map of the office
    data: [ip_address]
    country: US
    legal_basis: consent
storage:
  - key: theme
    purpose: Remember the color mode
    duration: 1 year
    necessary: true
"""


class ParseTest(unittest.TestCase):
    def test_reads_maps_lists_flow_lists_and_scalars(self):
        data = check_privacy.parse(GOOD)
        self.assertEqual(data["hosting"], {"provider": "Example Hosting", "country": "DE"})
        self.assertEqual(data["logs"], {"fields": ["time", "path", "status"], "retention_days": 7})
        self.assertEqual(data["forms"], [])
        self.assertEqual(data["third_parties"][0]["data"], ["ip_address"])
        self.assertIs(data["storage"][0]["necessary"], True)

    def test_a_list_may_sit_at_the_indent_of_its_key(self):
        data = check_privacy.parse("storage:\n- key: a\n  purpose: b\n")
        self.assertEqual(data["storage"], [{"key": "a", "purpose": "b"}])

    def test_a_hash_inside_a_quoted_text_is_no_comment(self):
        self.assertEqual(check_privacy.parse('a: "x # y"\n'), {"a": "x # y"})

    def test_refuses_a_duplicate_key_and_a_tab(self):
        with self.assertRaises(check_privacy.ParseError):
            check_privacy.parse("a: 1\na: 2\n")
        with self.assertRaises(check_privacy.ParseError):
            check_privacy.parse("a:\n\tb: 1\n")

    def test_refuses_an_empty_file(self):
        with self.assertRaises(check_privacy.ParseError):
            check_privacy.parse("# nothing\n")


class ShapeTest(unittest.TestCase):
    def shape(self, text: str) -> list[str]:
        return check_privacy.check_shape(check_privacy.parse(text))

    def test_the_example_of_the_skill_is_valid(self):
        self.assertEqual(self.shape(GOOD), [])

    def test_a_missing_key_is_a_finding(self):
        text = GOOD.replace("forms: []\n", "")
        self.assertEqual(self.shape(text), ["the key forms is missing"])

    def test_an_unknown_key_is_a_finding(self):
        self.assertIn("the key extra is not in the schema", self.shape(GOOD + "extra: 1\n"))

    def test_a_field_of_an_entry_is_needed(self):
        text = GOOD.replace("    legal_basis: consent\n", "")
        self.assertEqual(self.shape(text), ["third_parties[0].legal_basis is missing"])

    def test_types_are_checked(self):
        self.assertIn(
            "storage[0].necessary is not true or false", self.shape(GOOD.replace("true", "yes"))
        )
        self.assertIn(
            "logs.retention_days is not a whole number", self.shape(GOOD.replace("7", "week"))
        )
        self.assertIn(
            "hosting.country is not a two letter country code",
            self.shape(GOOD.replace("DE", "Germany")),
        )

    def test_a_list_key_cannot_be_a_text(self):
        text = GOOD.replace("forms: []", "forms: none")
        self.assertIn("forms is not a list (write an empty list as [])", self.shape(text))


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        site = self.root / "apps" / "site"
        (site / "public").mkdir(parents=True)
        (site / "app").mkdir()
        (site / "nuxt.config.ts").write_text("detectBrowserLanguage: { cookieKey: 'lang' }\n")
        (site / "public" / "theme.js").write_text("window.localStorage.getItem('theme')\n")
        language = (
            "  - key: lang\n    purpose: Language\n    duration: 1 year\n    necessary: true\n"
        )
        (self.root / "privacy.yaml").write_text(GOOD.replace("storage:\n", "storage:\n" + language))

    def test_a_site_that_matches_its_report_has_no_finding(self):
        self.assertEqual(check_privacy.check(self.root), [])

    def test_a_key_the_site_writes_needs_an_entry(self):
        (self.root / "apps/site/public/more.js").write_text("localStorage.setItem('other', 1)\n")
        self.assertIn(
            "the site writes the key other, and storage has no entry for it",
            check_privacy.check_site(
                check_privacy.parse((self.root / "privacy.yaml").read_text()), self.root
            ),
        )

    def test_an_entry_for_a_key_nobody_writes_is_a_finding(self):
        (self.root / "apps/site/public/theme.js").write_text("// no storage\n")
        found = check_privacy.check(self.root)
        self.assertEqual(found, ["storage lists the key theme, and the site does not write it"])

    def test_a_csp_origin_needs_a_third_party(self):
        manifest = self.root / "build" / "site"
        manifest.mkdir(parents=True)
        (manifest / "static-server.yaml").write_text(
            "csp:\n  connect: [https://a.example, https://b.example]\n  img: [data:]\n"
        )
        found = check_privacy.check(self.root)
        self.assertEqual(len(found), 1)
        self.assertIn("the CSP names 2 origins", found[0])

    def test_a_missing_file_is_a_finding(self):
        (self.root / "privacy.yaml").unlink()
        self.assertEqual(check_privacy.check(self.root), ["privacy.yaml does not exist"])

    def test_main_returns_the_exit_code(self):
        self.assertEqual(check_privacy.main(["--root", str(self.root)]), 0)
        (self.root / "privacy.yaml").unlink()
        self.assertEqual(check_privacy.main(["--root", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
