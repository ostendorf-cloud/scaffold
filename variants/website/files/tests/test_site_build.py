# SPDX-License-Identifier: Apache-2.0
"""Tests of the site build helper."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import site_build  # noqa: E402


class SiteBuildTest(unittest.TestCase):
    def test_parse_environment_skips_comments_and_blank_lines(self):
        text = "# comment\n\nSITE_URL=https://example.org\nPRIVACY_URL = https://x.invalid/a=b\n"
        self.assertEqual(
            site_build.parse_environment(text),
            {"SITE_URL": "https://example.org", "PRIVACY_URL": "https://x.invalid/a=b"},
        )

    def test_the_build_env_of_the_image_sets_every_setting(self):
        values = site_build.parse_environment(
            (ROOT / "build" / "site" / "build.env").read_text(encoding="utf-8")
        )
        self.assertEqual(
            sorted(values), ["IMPRINT_URL", "PRIVACY_URL", "REPOSITORY_URL", "SITE_URL"]
        )
        self.assertTrue(values["SITE_URL"].startswith("https://"))
        self.assertNotIn("__ss_", values["SITE_URL"])

    def test_missing_files_names_what_the_build_lacks(self):
        with tempfile.TemporaryDirectory() as directory:
            public = Path(directory)
            self.assertEqual(site_build.missing_files(public), list(site_build.EXPECTED))
            for relative in site_build.EXPECTED:
                (public / relative).parent.mkdir(parents=True, exist_ok=True)
                (public / relative).write_text("x")
            self.assertEqual(site_build.missing_files(public), [])

    def test_source_maps_are_found(self):
        with tempfile.TemporaryDirectory() as directory:
            public = Path(directory)
            (public / "_nuxt").mkdir()
            (public / "_nuxt" / "a.js.map").write_text("{}")
            (public / "_nuxt" / "a.js").write_text("")
            self.assertEqual(site_build.source_maps(public), ["_nuxt/a.js.map"])

    def test_main_needs_a_known_command(self):
        self.assertEqual(site_build.main(["site_build.py"]), 2)
        self.assertEqual(site_build.main(["site_build.py", "deploy"]), 2)


if __name__ == "__main__":
    unittest.main()
