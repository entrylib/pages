"""What the write-up shows of what a claim cites (design §7.4): each figure once, and of a table only the rows and
columns the claim cites, with the columns that hold their parts (claimset v0.51)."""
import re
import unittest

import entrylib_pages
from test_figures import doc_with
from test_preview import StandIn


def column_parts(t):
    """The stand-in's claimset `column_parts`: a column with `field` and the column with its variable and no field."""
    cols = t.get("columns") or []
    values = {c.get("variable"): i for i, c in enumerate(cols) if isinstance(c, dict) and "field" not in c}
    return {i: (values.get(c.get("variable")), c["field"]) for i, c in enumerate(cols)
            if isinstance(c, dict) and "field" in c}


class WithParts(StandIn):
    column_parts = staticmethod(column_parts)

    @staticmethod
    def part(field, value_column):
        return f"part {field}"


def wide(doc):
    """E8.T3: three rows; a mean with its lower and upper bounds, and a variance."""
    doc["evidence"][-2]["tables"].append(
        {"id": "T3", "description": "Moments", "row_labels": ["method"],
         "columns": [{"variable": "mean"}, {"variable": "mean", "field": "interval.lower"},
                     {"variable": "mean", "field": "interval.upper"}, {"variable": "variance"}],
         "rows": [{"id": f"r{i}", "label": [f"m{i}"], "values": [10 + i, 9 + i, 11 + i, 70 + i]} for i in (1, 2, 3)]})
    return doc


def claim(cid, results, evidence="E8"):
    return {"id": cid, "statement": f"Claim {cid}.", "type": "finding", "role": "supporting",
            "support": [{"kind": "empirical_quant", "evidence": evidence, "results": results}]}


class TestWhatIsShown(unittest.TestCase):
    def setUp(self):
        self.fmt = WithParts()

    def html(self, doc):
        return entrylib_pages.preview_html(doc, fmt=self.fmt)

    def block(self, html, cid):
        return re.search(r'<article class="pv-claim" id="%s".*?</article>' % cid, html, re.S).group(0)

    def test_each_figure_once(self):
        doc = doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T1.r16"]}])
        doc["claims"].append(claim("C10", ["E8.T1.r16"]))
        html = self.html(doc)
        first, later = self.block(html, "C9"), self.block(html, "C10")
        self.assertIn('<figure class="cs-figure" id="fig-A43">', first)
        self.assertNotIn("<figure", later)
        self.assertIn('Figure <span class="cs-id">A43</span>: <a href="files/figures/a43.png" data-gallery="gal-E8" '
                      'data-i="3">Figure A43.</a>', later)                     # the line opens it in the viewer
        self.assertEqual(html.count('id="fig-A43"'), 1)

    def test_cited_columns_and_their_parts(self):
        doc = wide(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T3.c1"]}]))
        block = self.block(self.html(doc), "C9")
        table = re.search(r'<table>.*?</table>', block, re.S).group(0)
        self.assertIn("mean, part interval.lower", table)               # the part column's header names its part
        self.assertIn("mean, part interval.upper", table)
        self.assertNotIn("variance", table)                             # a column it does not cite
        self.assertEqual(len(re.findall(r"<tr", table)), 4)             # the header and every row
        self.assertIn('3 columns of 4: <a href="', block)
        self.assertIn('#E8.T3">the whole table in the record</a>', block)

    def test_cited_rows_and_columns(self):
        doc = wide(doc_with([{"kind": "empirical_quant", "evidence": "E8",
                              "results": ["E8.T3.r2", "E8.T3.r3", "E8.T3.c4"]}]))
        block = self.block(self.html(doc), "C9")
        table = re.search(r'<table>.*?</table>', block, re.S).group(0)
        self.assertIn("variance", table)
        self.assertNotIn("mean", table)
        self.assertNotIn("m1", table)
        self.assertIn("m2", table)
        self.assertNotIn('id="E8.T3.r2"', table)                        # a part carries no row IDs of its own
        self.assertIn("Rows r2–r3 of 3 and 1 column of 4", block)

    def test_a_part_shown_above_and_the_whole_table(self):
        doc = wide(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T3.c4"]}]))
        doc["claims"] += [claim("C10", ["E8.T3.c4"]), claim("C11", ["E8.T3.c1"]), claim("C12", ["E8.T3"]),
                          claim("C13", ["E8.T3.r1"])]
        html = self.html(doc)
        self.assertIn('id="E8.T3-part1"', self.block(html, "C9"))
        self.assertIn('1 column of 4: <a href="#E8.T3-part1">shown above</a>', self.block(html, "C10"))
        self.assertIn('id="E8.T3-part2"', self.block(html, "C11"))       # other columns: a part of its own
        self.assertIn('id="E8.T3"', self.block(html, "C12"))             # the whole table, as cited
        self.assertIn('row r1 of 3: <a href="#E8.T3">shown above</a>', self.block(html, "C13"))

    def test_rows_alone(self):
        doc = wide(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T3.r1", "E8.T3.r3"]}]))
        block = self.block(self.html(doc), "C9")
        self.assertIn("Rows r1, r3 of 3:", block)
        self.assertIn("variance", block)                                # every column

    def test_without_column_parts_in_the_format(self):
        """A format of claimset < 0.51 has no `column_parts`: no column is a part, and headers are as before."""
        doc = wide(doc_with([{"kind": "empirical_quant", "evidence": "E8", "results": ["E8.T3.c1"]}]))
        block = self.block(entrylib_pages.preview_html(doc, fmt=StandIn()), "C9")
        self.assertIn("1 column of 4", block)
        self.assertNotIn("part interval", block)


if __name__ == "__main__":
    unittest.main()
