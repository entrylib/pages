"""The figures under a claim in the write-up: only those its support cites (design §7.4, *Figures*), beside a proof
as under any claim."""
import json
import re
import unittest

import entrylib_pages
from test_preview import EXAMPLE, StandIn


def figure(aid, shows, function="data_plot"):
    return {"id": aid, "kind": "figure", "function": function, "uri": f"files/figures/{aid.lower()}.png",
            "shows": shows, "description": f"Figure {aid}."}


def row(rid):
    return {"id": rid, "label": ["D2"], "values": [1.0]}


def doc_with(support, relations=None):
    """The example with a quantitative evidence object E8 (tables T1 and T2), a proof E9, figures A40-A44 of E8 and a
    claim C9 with `support`."""
    doc = json.loads(json.dumps(EXAMPLE))
    doc["evidence"] += [
        {"id": "E8", "profile": "quant", "description": "Simulations.", "tables": [
            {"id": "T1", "description": "Targets", "row_labels": ["method"], "columns": [{"variable": "D1"}],
             "rows": [row("r15"), row("r16")]},
            {"id": "T2", "description": "Precision", "row_labels": ["method"], "columns": [{"variable": "D1"}],
             "rows": [row("r1")]}]},
        {"id": "E9", "profile": "formal", "description": "A proof.",
         "steps": [{"id": "S1", "statement": "$x = x$", "by": [], "rule": "identity"},
                   {"id": "S2", "statement": "Hence $x = x$.", "by": ["S1"], "rule": "conclusion"}]}]
    doc["artefacts"] += [figure("A40", ["E8.T2"]), figure("A41", ["E8.T1"]), figure("A42", ["E8.T1.r15"]),
                         figure("A43", ["E8.T1.r16"]), figure("A44", ["E8.T2.r1"])]
    doc["claims"].append({"id": "C9", "statement": "$x = x$.", "type": "theorem", "role": "supporting",
                          "support": support})
    if relations is not None:
        c2 = next(c for c in doc["claims"] if c["id"] == "C2")
        c2["support"] = [{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1"]}]
        c2["relations"] = relations
    return doc


class TestCitedFigures(unittest.TestCase):
    def setUp(self):
        self.fmt = StandIn()

    def block(self, doc, cid):
        html = entrylib_pages.preview_html(doc, fmt=self.fmt)
        return re.search(r'<article class="pv-claim" id="%s".*?</article>' % cid, html, re.S).group(0)

    def shown(self, block):
        return re.findall(r'<figure class="cs-figure"[^>]*><a href="files/figures/([^"]+)\.png"', block)

    def test_beside_a_proof_the_figure_its_support_names(self):
        block = self.block(doc_with([{"kind": "formal_proof", "evidence": "E9"},
                                     {"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1"],
                                      "artefacts": ["A41"]}]), "C9")
        self.assertIn('class="pv-proof"', block)
        self.assertIn("Its formulae were also checked on numbers", block)
        self.assertEqual(self.shown(block), ["a41"])                    # no other figure of E8
        self.assertLess(block.index('class="pv-proof"'), block.index('class="cs-figure"'))   # the proof first

    def test_beside_a_proof_the_figures_that_show_the_rows_it_cites(self):
        block = self.block(doc_with([{"kind": "formal_proof", "evidence": "E9"},
                                     {"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r15"]}]), "C9")
        self.assertEqual(self.shown(block), ["a42"])                    # exactly those whose shows lists the row
        self.assertIn("Its formulae were also checked on numbers", block)

    def test_a_whole_table_cites_the_figures_of_the_table_and_of_its_rows(self):
        block = self.block(doc_with([{"kind": "formal_proof", "evidence": "E9"},
                                     {"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T2"]}]), "C9")
        self.assertEqual(self.shown(block), ["a40", "a44"])            # in file order; not T1's figures

    def test_beside_a_proof_no_figure_it_does_not_cite(self):
        block = self.block(doc_with([{"kind": "formal_proof", "evidence": "E9"},
                                     {"kind": "empirical_quant", "evidence": "E8", "results": ["E8.R9"]}]), "C9")
        self.assertEqual(self.shown(block), [])                         # nothing it cites is in a figure
        self.assertIn("Its formulae were also checked on numbers", block)

    def test_the_whole_evidence_cites_its_figures(self):
        """A support entry without results cites the whole evidence, and so each figure of what it records, as the
        validator counts a figure cited (claimset warning 70)."""
        doc = doc_with([{"kind": "formal_proof", "evidence": "E9"}, {"kind": "empirical_quant", "evidence": "E8"}])
        doc["artefacts"].append(figure("A46", ["E1"]))                  # a figure of another evidence object
        self.assertEqual(self.shown(self.block(doc, "C9")), ["a40", "a41", "a42", "a43"])

    def test_an_empirical_claim_shows_no_figure_it_does_not_cite(self):
        block = self.block(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r99"]}]), "C9")
        self.assertEqual(self.shown(block), [])                         # E8 has figures: none of them cited
        block = self.block(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r16"]}]), "C9")
        self.assertEqual(self.shown(block), ["a43"])

    def test_the_named_figures_in_their_order_at_most_four(self):
        names = ["A44", "A43", "A42", "A41", "A40"]
        block = self.block(doc_with([{"kind": "formal_proof", "evidence": "E9"},
                                     {"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1"],
                                      "artefacts": names}]), "C9")
        self.assertEqual(self.shown(block), [a.lower() for a in names[:entrylib_pages.writeup.SHOWN_FIGURES]])
        self.assertIn("View all 5 figures", block)

    def test_a_diagram_is_never_support(self):
        doc = doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r15"], "artefacts": ["A45"]}])
        doc["artefacts"].append(figure("A45", ["E8.T1.r15"], function="diagram"))
        self.assertEqual(self.shown(self.block(doc, "C9")), ["a42"])     # the diagram named: as if none were

    def test_beside_is_unchanged(self):
        """A relation that names rows shows the figures of those rows and of their table, as before."""
        doc = doc_with([{"kind": "formal_proof", "evidence": "E9"}],
                       relations=[{"type": "supports", "target": "C9", "id_type": "local", "results": ["E8.T1.r16"]}])
        block = self.block(doc, "C9")
        box = re.search(r'<div class="pv-beside">.*?</div></div>', block, re.S).group(0)
        self.assertIn("2 figures", box)                                 # A41 (its table) and A43 (the row)
        self.assertIn("1 table row", box)
        gallery = re.search(r'<ol class="pv-gallery" id="gal-C9-C2" hidden>.*?</ol>',
                            entrylib_pages.preview_html(doc, fmt=self.fmt), re.S).group(0)
        self.assertEqual(re.findall(r"figures/(a\d+)\.png", gallery), ["a41", "a43"])


class TestFigureWithoutImage(unittest.TestCase):
    """A figure the site cannot show as an image (its file not stored with the claimset, or not an image) is drawn as
    its caption and a link to its file, never dropped (portal design §7.4)."""

    def test_its_caption_and_a_link(self):
        doc = doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1"], "artefacts": ["A41"]}])
        a41 = next(a for a in doc["artefacts"] if a["id"] == "A41")
        a41["uri"] = "https://example.org/p/2026.000001/v1/files/figures/a41.png"
        html = entrylib_pages.preview_html(doc, fmt=StandIn())
        block = re.search(r'<article class="pv-claim" id="C9".*?</article>', html, re.S).group(0)
        self.assertIn('class="cs-figure cs-figure-missing"', block)
        self.assertIn('<span class="cs-id">A41</span> Figure', block)
        self.assertIn(f'<a href="{a41["uri"]}">open the file</a>', block)
        self.assertNotIn("<img", block.split("cs-figure-missing")[1].split("</figure>")[0])


if __name__ == "__main__":
    unittest.main()
