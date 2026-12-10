"""Claims and definitions an entry cites from other entries (claimset v0.48: `cited_claims`, `cited_definitions`), as the
pages show them (portal design §7.4, *Cited claims and definitions*). Drawn with the stand-in format of test_preview."""

import json
import re
import unittest
from pathlib import Path

import entrylib_pages
from entrylib_pages import entry_page, writeup
from entrylib_pages.format import using

from test_preview import EXAMPLE, StandIn

CITED = json.loads((Path(__file__).parent / "cited.json").read_text(encoding="utf-8"))
C4, D5 = "entrylib:2026.000013@v6#C4", "entrylib:2026.000013@v6#D5"


def article(html, cid):
    return re.search(r'<article class="pv-claim" id="%s">.*?</article>' % cid, html, re.S).group(0)


def section(html, sid):
    return re.search(r'<section class="cs-section" id="%s">.*?</section>' % sid, html, re.S).group(0)


class TestCited(unittest.TestCase):
    def setUp(self):
        self.fmt = StandIn()

    def draw(self, view="write-up", doc=CITED, **kw):
        return entrylib_pages.preview_html(doc, fmt=self.fmt, view=view, **kw)

    def test_a_claim_names_the_cited_claims_it_rests_on_in_one_line(self):
        c1 = article(self.draw(), "C1")
        line = re.search(r'<p class="pv-rests">.*?</p>', c1).group(0)
        self.assertIn('<span class="pv-label">Rests on</span>', line)
        # the label and the name, one link, to the versioned page, opening the pop-up
        self.assertIn('<a class="cited-ref" href="https://entrylib.org/p/2026.000013@v6#C4" '
                      'data-popup="cited-2026.000013-v6-C4" title="entrylib:2026.000013@v6#C4">'
                      '<span class="cited-id">2026.000013@v6#C4</span> '
                      '<span class="cited-name">sMAPE targets a weighted median</span></a>', line)
        self.assertNotIn("cited-mark", line)                       # nothing known of the cited entry: no marker
        # after the proof, before the record
        self.assertLess(c1.index('class="pv-proof"'), c1.index('class="pv-rests"'))
        self.assertLess(c1.index('class="pv-rests"'), c1.index('class="pv-record"'))

    def test_cited_claims_and_cited_works_share_the_line(self):
        c2 = article(self.draw(), "C2")
        self.assertEqual(c2.count("Rests on"), 1)                  # one line, one label
        line = re.search(r'<p class="pv-rests">.*?</p>', c2).group(0)
        self.assertIn('class="cited-ref"', line)
        self.assertIn('<a class="ref" href="#R1">', line)            # the cited work
        self.assertNotIn('href="#R2"', line)                         # the reference to the cited claim: named once
        self.assertLess(line.index("cited-ref"), line.index('class="ref"'))

    def test_a_result_moved_to_another_entry_is_listed_with_its_claim(self):
        """A proved result another entry states (claimset v0.50 §3.1.1, `because: moved`) stays in Not claimed, with
        the claim it names (design §7.6)."""
        doc = json.loads(json.dumps(CITED))
        doc.setdefault("study", {}).setdefault("exploration", {})["not_claimed"] = [
            {"lab_event": "H1", "lab_plan": "PL7", "outcome": "supported", "because": "moved", "into": C4,
             "why": "Re-derived and published in another study.", "statement": "sMAPE targets a weighted median"}]
        for view in ("write-up", "record"):
            nc = section(self.draw(view, doc=doc), "not-claimed")
            self.assertIn("— proved, stated in another entry</span>: <a class=\"cited-ref\"", nc, view)
            self.assertIn('<span class="cited-name">sMAPE targets a weighted median</span>', nc)
        self.assertNotIn("Earlier wordings", self.draw(doc=doc))     # under no claim of this entry

    def test_the_pop_up_holds_the_name_the_statement_and_the_link(self):
        for view in ("write-up", "record"):
            html = self.draw(view)
            peek = re.search(r'<div class="cs-cited-peek" id="cited-2026.000013-v6-C4" '
                             r'data-name="sMAPE targets a weighted median">(.*?)</p></div>', html, re.S)
            self.assertTrue(peek, view)
            body = peek.group(1)
            self.assertIn("<math", body)                              # the statement as statements are shown
            self.assertIn('<a class="cited-out" href="https://entrylib.org/p/2026.000013@v6#C4"', body)
            self.assertIn("2026.000013@v6#C4 ↗</a>", body)
            # the cited entry's own markers lead to that entry; its own IDs are not this entry's claims
            self.assertIn('<a class="term" href="https://entrylib.org/p/2026.000013@v6#D5">weight</a>', body)
            self.assertIn("as C2 shows", body)
            self.assertNotIn("Support", body)                         # no score
            self.assertIn('<div class="cs-popup-only" hidden><div class="cs-cited-peek"', html)
            self.assertEqual(html.count('id="cited-2026.000013-v6-C4"'), 1, view)
        self.assertIn('id="cited-2026.000013-v6-D5" data-name="weight"', self.draw())

    def test_the_site_marks_a_newer_version_or_a_retraction(self):
        line = re.search(r'<p class="pv-rests">.*?</p>', article(self.draw(cited={C4: {"latest": 7}}), "C1")).group(0)
        self.assertIn('</a> <span class="cited-mark">· v7 published</span>', line)
        record = self.draw("record", cited={C4: {"status": "retracted"}})
        self.assertIn('<span class="cited-mark">· retracted</span>', section(record, "cited-claims"))
        for nothing in ({C4: {"latest": 6}}, {C4: {"latest": True}}, {C4: {"status": "published"}}, {C4: "x"}, {}):
            self.assertNotIn('class="cited-mark"', self.draw(cited=nothing), nothing)
        # through the portal's own calls too
        with using(self.fmt):
            parts = entry_page.render(CITED, cited={C4: {"latest": 9}})
            self.assertIn("· v9 published", parts["blocks"]["cited-claims"])
            view = writeup.render(CITED, "/record", cited={C4: {"latest": 9}})
            self.assertIn("· v9 published", view["sections"][0][3])
            block, extra, _users = writeup.claim_block(CITED, "C1", "/record", cited={C4: {"status": "retracted"}})
            self.assertIn("· retracted", block)
            self.assertIn('id="cited-2026.000013-v6-C4"', extra)    # a claim's page holds its pop-ups

    def test_a_cited_definition_is_among_the_terms_a_claim_uses(self):
        html = self.draw()
        c1, c2 = article(html, "C1"), article(html, "C2")
        terms = re.search(r'<div class="pv-defs">.*?</dl></div>', c1, re.S).group(0)
        self.assertIn('<div class="pv-term" id="D1">', terms)
        cited = re.search(r'<div class="pv-term cited-term">.*?</div>', terms, re.S).group(0)
        self.assertIn("<dt>weight <span class=\"pv-symbol\"><math", cited)
        self.assertIn('<a class="cited-term-link" href="https://entrylib.org/p/2026.000013@v6#D5" '
                      'title="entrylib:2026.000013@v6#D5">2026.000013@v6#D5</a>', cited)
        self.assertNotIn("data-popup", cited)                       # a plain link: the definition is here
        self.assertNotIn("cited-term", c2)                          # shown once, where it is first used
        # its marker in a text is shown as a local term's, and opens its definition
        self.assertIn('<a class="term" href="https://entrylib.org/p/2026.000013@v6#D5" '
                      'data-popup="cited-2026.000013-v6-D5" title="weight: For a positive actual', c1)
        self.assertIn(">weight</a>.</p>", c1)

    def test_a_cited_definition_named_in_about_is_a_term_the_claim_uses(self):
        doc = json.loads(json.dumps(CITED))
        c2 = doc["claims"][1]
        c2["about"] = {"subject": D5}
        doc["claims"][0]["statement"] = "A statement without the term."
        self.assertIn("cited-term", article(self.draw(doc=doc), "C2"))

    def test_every_mention_of_a_cited_target_opens_it(self):
        c1 = article(self.draw(), "C1")
        steps = re.search(r'<ol class="pv-steps">.*?</ol>', c1, re.S).group(0)
        self.assertIn('By <a class="cited-ref" href="https://entrylib.org/p/2026.000013@v6#C4" '
                      'data-popup="cited-2026.000013-v6-C4" title="entrylib:2026.000013@v6#C4">'
                      '<span class="cited-id">2026.000013@v6#C4</span></a>,', steps)
        # this entry has a claim C4 too: the cited target's C4 is still the other entry's
        doc = json.loads(json.dumps(CITED))
        doc["claims"].append({"id": "C4", "type": "formal", "role": "supporting", "statement": "A local claim.",
                              "support": [{"kind": "argument", "warrant": "W1"}]})
        steps = re.search(r'<ol class="pv-steps">.*?</ol>', article(self.draw(doc=doc), "C1"), re.S).group(0)
        self.assertNotIn('class="pv-xref" href="#C4"', steps)
        self.assertIn('data-popup="cited-2026.000013-v6-C4"', steps)

    def test_the_record_lists_the_cited_claims_and_definitions(self):
        record = self.draw("record")
        claims, defs = section(record, "cited-claims"), section(record, "cited-definitions")
        self.assertIn("<h2>Cited claims</h2>", claims)
        self.assertRegex(claims, r'<ul class="cited-list"><li><p class="cited-head"><a class="cited-ref" [^>]*>'
                                 r'<span class="cited-id">2026.000013@v6#C4</span></a> <span class="cited-name">'
                                 r'sMAPE targets a weighted median</span></p><div class="cited-statement">Let the')
        self.assertIn("<h2>Cited definitions</h2>", defs)
        self.assertIn('<span class="cited-name"><strong>weight</strong> <span class="pv-symbol"><math', defs)
        self.assertIn('<a href="#cited-claims">Cited claims</a> <span class="count">1</span>', record)
        self.assertIn('<a href="#cited-definitions">Cited definitions</a> <span class="count">1</span>', record)
        self.assertLess(record.index('id="cited-claims"'), record.index('id="cited-definitions"'))
        self.assertLess(record.index('id="cited-definitions"'), record.index('id="references"'))
        # a claim's line of links: its own claims, then the cited ones, each opening the pop-up
        c2 = re.search(r'<div class="cs-item cs-claim" id="C2">.*?</div>', record, re.S).group(0)
        self.assertIn('<span class="k">Uses:</span> <a href="#C1">C1</a>, <a class="cited-ref" '
                      'href="https://entrylib.org/p/2026.000013@v6#C4" data-popup="cited-2026.000013-v6-C4"', c2)
        self.assertNotIn("Claims cited", claims)

    def test_cited_items_are_not_this_entry_s_claims(self):
        with using(self.fmt):
            parts = entry_page.render(CITED)
        self.assertEqual([n for sid, _t, n in parts["sections"] if sid == "principal"], [2])
        self.assertEqual(sum(parts["lights"].values()), 2)
        self.assertNotIn("cited", entry_page.PAGE_SECTIONS["references"])
        self.assertEqual(list(entry_page.PAGE_SECTIONS).index("cited-claims") + 2,
                         list(entry_page.PAGE_SECTIONS).index("references"))

    def test_a_claimset_without_cited_items_is_drawn_as_before(self):
        doc = json.loads(json.dumps(EXAMPLE))
        doc["claims"][2]["statement"] += " See entrylib:2026.000008@v2#C4."
        for view in ("write-up", "record"):
            html = self.draw(view, doc=doc)
            body = html[html.index("<body"):html.index("<script>")]
            self.assertNotRegex(body, r'class="(cs-)?cited-|id="cited-|data-popup="cited-')
            self.assertNotIn('class="pv-rests"', body)
            self.assertIn('<a class="global-id" href="https://entrylib.org/p/2026.000008@v2#C4">', body)
            self.assertEqual(html, self.draw(view, doc=doc, cited={C4: {"latest": 7}}))
        with using(self.fmt):
            self.assertNotIn("cited-claims", entrylib_pages.page.render_parts(doc)["blocks"])

    def test_plain_text_names_a_cited_definition_by_its_term(self):
        """Cards, tooltips and the descriptions search engines read (text.plain and the helpers on it) show a cited
        definition's marker as its term, as they show a local one."""
        from entrylib_pages import text
        s = "Each error is multiplied by its [[2026.000013@v6#D5:weight]] and its [[D2:scale]]."
        self.assertEqual(text.plain(s), "Each error is multiplied by its weight and its scale.")
        self.assertEqual(text.one_line(s), "Each error is multiplied by its weight and its scale.")
        self.assertNotIn("[[", text.html(s) + text.readable(s))

    def test_the_site_s_script_and_palette(self):
        js, css = entrylib_pages.static("page.js"), entrylib_pages.static("site.css")
        self.assertIn("closest('a[href^=\"#\"], a[data-popup]')", js)  # a link to another entry opens its pop-up
        self.assertIn('classList.contains("cs-cited-peek")', js)
        self.assertIn('popup.dialog.classList.toggle("cited", cited)', js)
        self.assertIn(":root { --cited: #5b4b8a; --cited-bg: #f4f1fa; --cited-rule: #d9d1ec; }", css)
        dark = "{ --cited: #bcaef0; --cited-bg: #1e1b28; --cited-rule: #3a3450; }"
        self.assertIn(':root:not([data-theme="light"]) ' + dark, css)
        self.assertIn(':root[data-theme="dark"] ' + dark, css)
        self.assertIn("dialog.peek.cited { border-top: 4px solid var(--cited); }", css)


if __name__ == "__main__":
    unittest.main()
