"""A diagram in the write-up (claimset v0.60 §3.6; design §7.4, *Diagrams*): a figure of function `diagram` names in
`shows` the definitions, claims and evidence it explains, and is drawn where each is shown, with its description as
the caption. A diagram that names nothing is drawn nowhere, as before."""
import json
import re
import unittest

import entrylib_pages
from test_figures import EXAMPLE
from test_preview import StandIn


def with_diagram(shows):
    doc = json.loads(json.dumps(EXAMPLE))
    a = {"id": "A82", "kind": "figure", "function": "diagram", "uri": "files/figures/explainer.png",
         "description": "How the method forms a forecast."}
    if shows is not None:
        a["shows"] = shows
    doc["artefacts"].append(a)
    return doc


def used_definitions(doc):
    """Two definitions the write-up draws (those a claim's statement names), in the order it draws them."""
    html = entrylib_pages.preview_html(doc, fmt=StandIn())
    return re.findall(r'<div class="pv-term" id="([^"]+)"', html)[:2]


class TestDiagrams(unittest.TestCase):
    def setUp(self):
        self.d1, self.d2 = used_definitions(json.loads(json.dumps(EXAMPLE)))

    def term(self, html, did):
        return re.search(rf'<div class="pv-term" id="{did}">.*?</dd></div>', html, re.S).group(0)

    def test_under_the_definition_it_explains(self):
        html = entrylib_pages.preview_html(with_diagram([self.d1]), fmt=StandIn())
        block = self.term(html, self.d1)
        self.assertIn('<img src="files/figures/explainer.png"', block)
        self.assertIn('<figcaption><span class="cs-id">A82</span> How the method forms a forecast.</figcaption>', block)
        self.assertNotIn("explainer.png", self.term(html, self.d2))

    def test_one_diagram_of_two_definitions_is_drawn_once(self):
        html = entrylib_pages.preview_html(with_diagram([self.d1, self.d2]), fmt=StandIn())
        self.assertEqual(html.count('<img src="files/figures/explainer.png"'), 1)
        self.assertIn('<img src="files/figures/explainer.png"', self.term(html, self.d1))
        second = self.term(html, self.d2)                # named there, in a line that opens it in the viewer
        self.assertIn('Figure <span class="cs-id">A82</span>: <a href="files/figures/explainer.png" data-gallery="',
                      second)
        self.assertIn('data-i="0">How the method forms a forecast.</a>', second)
        self.assertNotIn("shown above", second)

    def test_under_the_claim_it_explains(self):
        doc = with_diagram(None)
        cid = re.search(r'<article class="pv-claim" id="([^"]+)"', entrylib_pages.preview_html(doc, fmt=StandIn())).group(1)
        doc["artefacts"][-1]["shows"] = [cid]
        html = entrylib_pages.preview_html(doc, fmt=StandIn())
        block = re.search(rf'<article class="pv-claim" id="{cid}".*?</article>', html, re.S).group(0)
        self.assertIn('<img src="files/figures/explainer.png"', block)

    def test_a_diagram_that_names_nothing_is_not_drawn(self):
        self.assertNotIn('<img src="files/figures/explainer.png"',
                         entrylib_pages.preview_html(with_diagram(None), fmt=StandIn()))


if __name__ == "__main__":
    unittest.main()
