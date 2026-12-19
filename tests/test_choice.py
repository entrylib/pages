"""A choice of design (claimset v0.51, type `prescriptive`; design §7.4, *Tags*): level 1 *choice*, level 2
*contested* when works oppose it, and the options it was chosen over and the works that oppose it, in the write-up and
the record."""
import re
import unittest

import entrylib_pages
from entrylib_pages import page
from test_figures import doc_with
from test_preview import StandIn


def with_choice(contested=True):
    doc = doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r16"]}])
    doc.setdefault("references", []).append({"id": "B91", "target": "10.1016/j.ijforecast.2006.03.001",
                                             "id_type": "doi"})
    c = {"id": "C10", "statement": "Method M is fitted by minimising absolute error.", "type": "prescriptive",
         "role": "supporting", "support": [{"kind": "cited", "reference": "B91"}],
         "alternatives": [{"option": "squared error", "reason": "its minimiser is the mean, not the median"}]}
    if contested:
        c["ext"] = {"review": {"kind": "recommendation", "contested_by": [
            {"reference": "B91", "locator": "Section 4", "extracts": [{"text": "Squared error is the usual choice."}]}]}}
    doc["claims"].append(c)
    return doc


class TestTags(unittest.TestCase):
    def test_choice_and_contested(self):
        doc = with_choice()
        c = doc["claims"][-1]
        self.assertEqual(page.tag_of(c), "choice")
        self.assertEqual(page.scrutiny_of(c), "contested")
        self.assertEqual(page.scrutiny_of(with_choice(contested=False)["claims"][-1]), None)
        self.assertEqual(page.tag_fact(None, c, "choice"), "Chosen over 1 alternative.")
        self.assertEqual(page.tag_fact(None, c, "contested"), "Opposed by 1 work.")
        self.assertIn("choice", page.TAG_ORDER)

    def test_other_types_are_unchanged(self):
        self.assertEqual(page.tag_of({"id": "C1", "type": "descriptive", "planning": "exploratory"}), "exploratory")
        self.assertEqual(page.scrutiny_of({"id": "C1", "type": "descriptive", "planning": "exploratory"}), None)


class TestShown(unittest.TestCase):
    def test_writeup(self):
        html = entrylib_pages.preview_html(with_choice(), fmt=StandIn())
        block = re.search(r'<article class="pv-claim" id="C10".*?</article>', html, re.S).group(0)
        self.assertIn(">choice</a>", block)
        self.assertIn(">contested</a>", block)
        self.assertIn("Chosen over", block)
        self.assertIn("its minimiser is the mean, not the median", block)
        self.assertIn('id="opposed-C10"', block)
        self.assertIn('<blockquote class="pv-quote">Squared error is the usual choice.</blockquote>', block)

    def test_record(self):
        html = entrylib_pages.preview_html(with_choice(), fmt=StandIn(), view="record")
        self.assertIn('<span class="k">Chosen over:</span>', html)
        self.assertIn('<span class="k">Contested by:</span>', html)
        self.assertIn("“Squared error is the usual choice.”", html)

    def test_no_choice_no_blocks(self):
        html = entrylib_pages.preview_html(doc_with([{"kind": "empirical_quant", "evidence": "E8",
                                                      "results": ["E8.T1.r16"]}]), fmt=StandIn())
        self.assertNotIn("Chosen over", html)
        self.assertNotIn("Opposed by", html)


if __name__ == "__main__":
    unittest.main()
