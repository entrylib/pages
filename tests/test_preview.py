"""entrylib-pages: the claimset's page as EntryLib shows it, as one HTML document (preview_html)."""

import json
import unittest
from pathlib import Path

import claimset

import entrylib_pages

EXAMPLE = Path(claimset.__file__).parent / "data" / "examples" / "submission-native.json"


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_the_paper_view_as_one_document(self):
        html = entrylib_pages.preview_html(self.doc)
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("Preview, not submitted.", html)
        self.assertIn('data-view="paper"', html)
        self.assertIn('<article class="pv-claim"', html)
        self.assertIn(".pv-toc", html)                                   # the site's stylesheet, inlined
        self.assertIn("<script>", html)                                  # and its script
        self.assertNotIn('href="/site.css', html)                        # nothing fetched from the site

    def test_the_record_and_the_two_views_by_file(self):
        html = entrylib_pages.preview_html(self.doc, view="record", paper_href="p.html", record_href="r.html")
        self.assertIn('id="principal"', html)
        self.assertIn('href="p.html"', html)
        self.assertIn('href="r.html" aria-current="page"', html)

    def test_figures_by_relative_path_or_already_on_entrylib(self):
        self.assertEqual(entrylib_pages.file_url({"uri": "files/figures/a.png"}), "files/figures/a.png")
        published = "https://entrylib.org/p/2026.000009/v5/files/files/figures/a.png"
        self.assertEqual(entrylib_pages.file_url({"uri": published}), published)
        for uri in ("https://example.org/a.png", "../a.png", "/etc/a.png", "files/data.csv"):
            self.assertIsNone(entrylib_pages.file_url({"uri": uri}), uri)

    def test_a_note_under_the_bar(self):
        html = entrylib_pages.preview_html(self.doc, note="<p>Made by claimset preview.</p>")
        self.assertIn("<p>Made by claimset preview.</p>", html)


if __name__ == "__main__":
    unittest.main()
