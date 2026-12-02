"""entrylib-pages: the claimset's page as EntryLib shows it, as one HTML document (preview_html), drawn with the claimset
format the caller gives (entrylib_pages.format). These tests give a stand-in format: the package needs nothing else."""

import contextvars
import html
import json
import re
import unittest
from pathlib import Path

import entrylib_pages
from entrylib_pages import format as fmt

EXAMPLE = json.loads((Path(__file__).parent / "example.json").read_text(encoding="utf-8"))


class StandIn:
    """What a page takes from the claimset format, written plainly (claimset.pages.FORMAT is the real one)."""
    DIGITS = contextvars.ContextVar("stand_in_digits", default=None)

    def __init__(self):
        self.asked = []

    def number(self, v):
        return str(v)

    def interval(self, iv):
        return f"[{iv.get('lower')}, {iv.get('upper')}]" if isinstance(iv, dict) else ""

    def uncertainty(self, unc):
        return ""

    def value(self, v):
        return str(v)

    def statistic(self, st):
        return str(st.get("value")) if isinstance(st, dict) else ""

    def statistic_note(self, obj):
        return ""

    def verifiability(self, doc):
        self.asked.append("verifiability")
        return {c["id"]: "reproducible" for c in doc.get("claims") or [] if isinstance(c, dict)}

    def subfield_name(self, sid):
        return "Statistics and Probability" if sid.endswith("/2613") else None


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.fmt = StandIn()

    def test_the_paper_view_as_one_document(self):
        html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt)
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("Preview, not submitted.", html)
        self.assertIn('data-view="paper"', html)
        self.assertIn('<article class="pv-claim"', html)
        self.assertIn(".pv-toc", html)                                   # the site's stylesheet, inlined
        self.assertIn("<script>", html)                                  # and its script
        self.assertNotIn('href="/site.css', html)                        # nothing fetched from the site

    def test_the_record_and_the_two_views_by_file(self):
        html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt, view="record", paper_href="p.html",
                                           record_href="r.html")
        self.assertIn('id="principal"', html)
        self.assertIn('href="p.html"', html)
        self.assertIn('href="r.html" aria-current="page"', html)

    def test_what_the_format_gives_is_what_the_page_shows(self):
        doc = json.loads(json.dumps(EXAMPLE))
        for c in doc["claims"]:
            c.pop("verifiability", None)                                 # a file not yet published
        doc["paper"]["classification"] = {"subfield": "openalex:subfields/2613"}
        html = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertIn("verifiability", self.fmt.asked)                   # the lights come from the format
        self.assertIn("Statistics and Probability", html)                # and the subfield's name

    def test_without_a_format_it_says_which_to_give(self):
        with self.assertRaises(entrylib_pages.FormatError) as e:
            entrylib_pages.preview_html(EXAMPLE)
        self.assertIn("claimset.pages.FORMAT", str(e.exception))
        with self.assertRaises(entrylib_pages.FormatError):
            entrylib_pages.preview_html(EXAMPLE, fmt=object())            # one that lacks what a page needs

    def test_use_sets_the_format_for_every_page(self):
        try:
            entrylib_pages.use(self.fmt)
            self.assertIn('data-view="paper"', entrylib_pages.preview_html(EXAMPLE))
        finally:
            fmt._default = None

    def test_figures_by_relative_path_or_already_on_entrylib(self):
        self.assertEqual(entrylib_pages.file_url({"uri": "files/figures/a.png"}), "files/figures/a.png")
        published = "https://entrylib.org/p/2026.000009/v5/files/files/figures/a.png"
        self.assertEqual(entrylib_pages.file_url({"uri": published}), published)
        for uri in ("https://example.org/a.png", "../a.png", "/etc/a.png", "files/data.csv"):
            self.assertIsNone(entrylib_pages.file_url({"uri": uri}), uri)

    def test_figures_from_the_caller(self):
        doc = json.loads(json.dumps(EXAMPLE))
        eid = doc["evidence"][0]["id"]
        doc["artefacts"].append({"id": "A9", "kind": "figure", "uri": "files/figures/f.png", "shows": [eid],
                                 "description": "A figure."})
        self.assertIn('src="files/figures/f.png"', entrylib_pages.preview_html(doc, fmt=self.fmt))
        html = entrylib_pages.preview_html(doc, fmt=self.fmt, file_url=lambda a: "data:image/png;base64,AAAA")
        self.assertIn('src="data:image/png;base64,AAAA"', html)
        self.assertNotIn('src="files/figures/f.png"', html)

    def test_one_file_holds_both_views_with_a_switch(self):
        doc = json.loads(json.dumps(EXAMPLE))
        eid = doc["evidence"][0]["id"]
        doc["artefacts"].append({"id": "A9", "kind": "figure", "uri": "files/figures/f.png", "shows": [eid],
                                 "description": "A figure."})
        out = entrylib_pages.preview_page(doc, fmt=self.fmt, file_url=lambda a: "data:image/png;base64,AAAA")
        self.assertIn('<iframe id="paper"', out)
        self.assertIn('<iframe id="record"', out)
        self.assertIn('srcdoc="', out)
        frames = dict(re.findall(r'<iframe id="(\w+)"[^>]* srcdoc="([^"]*)"', out))
        paper, record = (html.unescape(frames[v]) for v in ("paper", "record"))
        self.assertIn('data-view="paper"', paper)
        self.assertIn('href="#to-record"', paper)                  # the switch shows the other view
        self.assertIn('href="#to-paper"', record)
        self.assertNotIn("#to-record#to-", paper)                   # the switch's own links are left as they are
        for view in (paper, record):
            self.assertLessEqual(view.count("data:image/png;base64,AAAA"), 1)   # each figure written once per view
            self.assertNotIn('="data:', view)                     # images, links and sets take it from the table
        self.assertIn('data-embedded-src="f1"', paper)
        self.assertIn('data-embedded-href="f1"', paper)              # the pop-up opens the figure from its link
        self.assertIn(":not([data-gallery])", out)                    # "View all figures" opens them, not the record

    def test_each_claim_heading_starts_its_tags_with_its_plan(self):
        doc = json.loads(json.dumps(EXAMPLE))
        by_id = {c["id"]: c for c in doc["claims"]}
        by_id["C2"]["planning"] = "confirmatory_with_deviations"       # the principal claim: the paper view's article
        paper = entrylib_pages.preview_html(doc, fmt=self.fmt)
        first = "C2"
        head = re.search(r'<article class="pv-claim" id="%s"><h3>.*?</h3>' % first, paper, re.S).group(0)
        tags = re.search(r'<span class="pv-tags">(.*?)</span></h3>', head, re.S).group(1)
        self.assertTrue(tags.startswith('<span class="pv-how pv-plan pv-plan-conf"'))     # the plan, first
        self.assertIn('Confirmatory<a href="?view=record#%s"' % first, tags)              # * leads to the deviations
        self.assertIn('title="Confirmatory, with deviations:', tags)                       # a tooltip says what it means
        record = entrylib_pages.preview_html(doc, fmt=self.fmt, view="record")
        self.assertRegex(record, r'id="C2"><p class="cs-claim-meta">.*?C2.*?pv-plan-conf"')    # the record too
        by_id["C2"]["planning"] = "exploratory"
        paper = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertRegex(paper, r'id="C2"><h3>.*?pv-plan-expl" title="Exploratory: [^"]+">Exploratory<')
        del by_id["C2"]["planning"]
        paper = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertRegex(paper, r'id="C2"><h3>.*?pv-plan-none"[^>]*>Unstated<')              # no plan in the file
        self.assertNotIn("planned test", record)

    def test_the_support_card_counts_the_claims_by_plan_and_lists_them(self):
        doc = json.loads(json.dumps(EXAMPLE))
        for c in doc["claims"]:
            c["planning"] = "exploratory"
        doc["claims"][0]["planning"] = "planned_estimate"
        n = len(doc["claims"])
        paper = entrylib_pages.preview_html(doc, fmt=self.fmt)
        card = re.search(r'<ul class="plan-list".*?</ul><div class="cs-popup-only" hidden>.*?</div></div>', paper,
                         re.S).group(0)
        self.assertLess(paper.index("plan-list"), paper.index("<h2>Claims</h2>") if "<h2>Claims</h2>" in paper
                        else len(paper))                                                     # in the Support card
        self.assertRegex(card, r'data-popup="plans-planned-estimate">.*?Planned<.*?<span class="plan-n">1</span>')
        self.assertRegex(card, r'data-popup="plans-exploratory">.*?<span class="plan-n">%d</span>' % (n - 1))
        pop = re.search(r'<div id="plans-planned-estimate" data-name="Planned claims · 1">(.*?)</div>', card,
                        re.S).group(1)
        first = doc["claims"][0]["id"]
        self.assertIn('<a href="#%s">%s</a>' % (first, first), pop)                           # each claim, linked
        self.assertLess(card.index("plans-planned-estimate"), card.index("plans-exploratory"))  # in a fixed order
    def test_a_support_shows_the_figures_it_names_first(self):
        doc = json.loads(json.dumps(EXAMPLE))
        eid = doc["evidence"][0]["id"]
        doc["artefacts"] += [{"id": "A8", "kind": "figure", "uri": "files/figures/all.png", "shows": [eid]},
                             {"id": "A9", "kind": "figure", "uri": "files/figures/named.png"}]
        claim, sp = next((c, s) for c in doc["claims"] for s in c.get("support") or [] if s.get("evidence") == eid)
        html = entrylib_pages.preview_html(doc, fmt=self.fmt)
        block = re.search(r'<article class="pv-claim" id="%s".*?</article>' % claim["id"], html, re.S).group(0)
        self.assertIn("figures/all.png", block)                       # without a name: the figures of the evidence
        sp["artefacts"] = ["A9"]
        html = entrylib_pages.preview_html(doc, fmt=self.fmt)
        block = re.search(r'<article class="pv-claim" id="%s".*?</article>' % claim["id"], html, re.S).group(0)
        shown = re.findall(r'<figure class="cs-figure"><a href="([^"]+)"', block)
        self.assertEqual(shown, ["files/figures/named.png"])           # named in the support: that one

    def test_a_note_under_the_bar(self):
        html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt, note="<p>Made by claimset preview.</p>")
        self.assertIn("<p>Made by claimset preview.</p>", html)

    def test_no_claimset_code_is_imported(self):
        src = Path(entrylib_pages.__file__).parent
        for f in src.glob("*.py"):
            text = f.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?m)^\s*(from claimset|import claimset)", f.name)


if __name__ == "__main__":
    unittest.main()
