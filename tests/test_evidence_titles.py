"""A claim's evidence in the write-up (design §7.4, *Write-up*): one heading, *Evidence*, and each support entry a
block titled by its evidence's ID and name (claimset §3.4), or its ID and its description's first sentence."""
import json
import re
import unittest

import entrylib_pages
from test_preview import EXAMPLE, StandIn


def two_evidence(**names):
    """The example with C2 resting on E1 and a second evidence object, E2; `names` gives each its name."""
    doc = json.loads(json.dumps(EXAMPLE))
    e2 = {"id": "E2", "profile": "quant", "description": "The same benchmark on the 400 shortest series, with "
                                                        "horizons of 1 to 6 months and a longer burn-in period for "
                                                        "every method. More text follows here."}
    doc["evidence"].append(e2)
    for e in doc["evidence"]:
        if e["id"] in names:
            e["name"] = names[e["id"]]
    c2 = next(c for c in doc["claims"] if c["id"] == "C2")
    c2["support"].append({"kind": "empirical_quant", "evidence": "E2"})
    return doc


class TestEvidenceTitles(unittest.TestCase):
    def claim(self, doc):
        html = entrylib_pages.preview_html(doc, fmt=StandIn())
        return re.search(r'<article class="pv-claim" id="C2">.*?</article>', html, re.S).group(0)

    def test_one_heading_and_a_titled_block_per_support_entry(self):
        c2 = self.claim(two_evidence(E1="Benchmark on 1,200 retail series", E2="Benchmark on the shortest series"))
        self.assertEqual(c2.count('<p class="pv-label">Evidence</p>'), 1)
        self.assertEqual(c2.count('<div class="pv-evidence">'), 1)
        self.assertEqual(re.findall(r'<p class="pv-ev-title">(.*?)</p>', c2),
                         ["E1 · Benchmark on 1,200 retail series", "E2 · Benchmark on the shortest series"])
        self.assertEqual(c2.count('<div class="pv-ev">'), 2)
        self.assertIn('<a href="?view=record#E2">E2 in the record</a>', c2)       # each still leads to its evidence

    def test_without_a_name_the_first_sentence_cut_at_a_word(self):
        titles = re.findall(r'<p class="pv-ev-title">(.*?)</p>', self.claim(two_evidence()))
        self.assertTrue(titles[0].startswith("E1 · Benchmark of method M against the seasonal naive method"))
        self.assertEqual(titles[1], "E2 · The same benchmark on the 400 shortest series, with horizons of 1 to 6 "
                                    "months and a…")

    def test_one_evidence_object_is_titled_too(self):
        doc = json.loads(json.dumps(EXAMPLE))
        doc["evidence"][0]["name"] = "Benchmark on 1,200 retail series"
        c2 = self.claim(doc)
        self.assertEqual(c2.count('<p class="pv-label">Evidence</p>'), 1)
        self.assertIn('<p class="pv-ev-title">E1 · Benchmark on 1,200 retail series</p>', c2)


if __name__ == "__main__":
    unittest.main()
