"""A claim's two tags (design §7.4, *Tags*): level 1, what it rests on, always; level 2, how its scrutiny came out,
only where there was some; each a link whose panel holds the tag's text, one line about the claim and a link to the
record."""
import json
import re
import unittest

import entrylib_pages
from entrylib_pages import page as pageview
from test_preview import EXAMPLE, StandIn


def doc_with(version="0.50", **fields):
    """The example with its principal claim C2 given `fields`, people who check it, a deviation L9 and a proof E9."""
    doc = json.loads(json.dumps(EXAMPLE))
    doc["claimset_version"] = version
    doc["contributors"] = [c for c in doc.get("contributors") or [] if c.get("id") not in ("P7", "P8", "P9", "P10")]
    doc["contributors"] += [
        {"id": "P7", "type": "human", "name": "A. Researcher", "positions": ["guarantor", "supervisor"]},
        {"id": "P8", "type": "human", "name": "Ben Osei", "positions": ["contributor"]},
        {"id": "P9", "type": "agent", "name": "Claude Code", "positions": ["contributor"], "models": []},
        {"id": "P10", "type": "human", "name": "C. Coauthor", "positions": ["coauthor"]}]
    doc["limitations"] = (doc.get("limitations") or []) + [
        {"id": "L9", "category": "deviation", "description": "480 series, not 500.", "affects": ["C2"]},
        {"id": "L10", "category": "deviation", "description": "Another rule.", "affects": ["C2"]}]
    doc["evidence"] += [{"id": "E9", "profile": "formal", "description": "A proof.", "checker": "Lean 4",
                         "proof_artefact": "A1",
                         "steps": [{"id": "S1", "statement": "$x = x$", "by": [], "rule": "identity"}]}]
    c2 = next(c for c in doc["claims"] if c["id"] == "C2")
    c2.pop("planning", None)
    c2.update(fields)
    return doc


class TestTags(unittest.TestCase):
    def setUp(self):
        self.fmt = StandIn()

    def tags(self, doc, view="write-up"):
        html = entrylib_pages.preview_html(doc, fmt=self.fmt, view=view)
        if view == "record":
            return re.search(r'id="C2"><p class="cs-claim-meta">(.*?)</p><p class="cs-statement"', html,
                             re.S).group(1)
        head = re.search(r'<article class="pv-claim" id="C2"><h3>.*?</h3>', html, re.S).group(0)
        return re.search(r'<span class="pv-tags">(.*?)</span></h3>', head, re.S).group(1)

    def words(self, tags):
        """The words of the two levels (the panels numbered 1 and 2), without key claim and the kind of support."""
        return re.findall(r'<a class="pv-how pv-tag[^"]*" href="[^"]*" data-help="tag-[^"]*-[12]"[^>]*>([^<]+)</a>', tags)

    def panel(self, tags, n):
        return re.search(r'<template id="tag-[wr]-C2-%d">(.*?)</template>' % n, tags, re.S).group(1)

    def test_a_planned_test_shows_its_outcome(self):
        for outcome, word in (("supported", "supported"), ("not_supported", "refuted"),
                              ("inconclusive", "inconclusive")):
            tags = self.tags(doc_with(planning="confirmatory", planned_at="2026-11-12T10:04:00Z",
                                      hypothesis={"outcome": outcome}))
            self.assertEqual(self.words(tags), ["confirmatory", word])
            first = self.panel(tags, 1)
            self.assertIn("<h2>Confirmatory</h2>", first)
            self.assertIn("This claim rests on a test the researchers set before seeing the results", first)
            self.assertIn("<p>Set on 12 November 2026.</p>", first)
            self.assertIn('<a href="?view=record#C2">How it was planned →</a>', first)
            self.assertIn('<a href="?view=record#C2">How it was tested →</a>', self.panel(tags, 2))
        tags = self.tags(doc_with(planning="confirmatory", hypothesis={"outcome": "not_supported"}))
        self.assertIn("The results failed the test the researchers set in advance", self.panel(tags, 2))
        self.assertNotIn("Set on", self.panel(tags, 1))                     # no time recorded: no line

    def test_a_planned_measurement_has_no_level_two(self):
        tags = self.tags(doc_with(planning="planned_estimate", planned_at="2026-11-12"))
        self.assertEqual(self.words(tags), ["confirmatory"])
        self.assertIn("rests on a measurement", tags)
        self.assertIn("<p>Planned on 12 November 2026.</p>", tags)

    def test_deviations_are_counted_and_linked(self):
        tags = self.tags(doc_with(planning="confirmatory_with_deviations", limitations=["L9", "L10"],
                                  hypothesis={"outcome": "inconclusive"}))
        self.assertEqual(self.words(tags), ["confirmatory*", "inconclusive"])
        self.assertIn('class="pv-how pv-tag pv-plan pv-plan-plan pv-plan-dev"', tags)   # the same blue, dashed
        self.assertNotIn("pv-plan-dev", self.tags(doc_with(planning="confirmatory", hypothesis={"outcome": "supported"})))
        first = self.panel(tags, 1)
        self.assertIn("<h2>Confirmatory, with deviations</h2>", first)
        self.assertIn("<p>2 deviations from the plan.</p>", first)
        self.assertIn('<a href="?view=record#L9">What changed →</a>', first)

    def test_an_exploratory_claim_shows_no_outcome(self):
        tags = self.tags(doc_with(planning="exploratory", hypothesis={"outcome": "supported"}))
        self.assertEqual(self.words(tags), ["exploratory"])
        self.assertIn("Where it was found →", tags)

    def test_unstated_for_every_claim_without_planning_but_an_assumption(self):
        self.assertEqual(self.words(self.tags(doc_with())), ["unstated"])
        self.assertNotIn("<p><a ", self.panel(self.tags(doc_with()), 1))      # nothing in the record to go to
        for role in ("principal", "secondary", "supporting"):                 # a file before v0.48 (entry 2026.000018)
            self.assertEqual(pageview.tag_of({"id": "C4", "role": role, "type": "descriptive"}), "unstated")
        self.assertEqual(self.words(self.tags(doc_with(role="secondary"))), ["unstated"])
        self.assertIsNone(pageview.tag_of({"id": "C1", "assumption_category": "data", "planning": "exploratory"}))
        self.assertIsNone(pageview.tag_of({"id": "C1", "support": [{"kind": "assumption"}]}))

    def test_a_proof_shows_its_checks_with_the_reviewers_names(self):
        checks = [{"by": "P7", "outcome": "confirmed", "extent": "full"},
                  {"by": "P9", "outcome": "confirmed", "extent": "full"},
                  {"by": "P10", "outcome": "confirmed", "extent": "partial"}]
        tags = self.tags(doc_with(type="formal", planning="confirmatory", hypothesis={"outcome": "supported"},
                                  support=[{"kind": "formal_proof", "evidence": "E9"}],
                                  verification="machine_checked", checks=checks))
        self.assertEqual(self.words(tags), ["proof", "checked"])            # whatever its planning in the file
        self.assertIn('<a href="?view=record#E9">Read the proof →</a>', self.panel(tags, 1))
        self.assertIn("<p>Confirmed by Lean 4 (proof software), A. Researcher (responsible for this entry) and "
                      "Claude Code (AI).</p>", self.panel(tags, 2))      # a partial check is not named
        self.assertIn("All checks →", self.panel(tags, 2))
        self.assertNotIn(">proved<", tags)                                  # the kind of support is not said twice

    def test_unchecked_and_disputed(self):
        tags = self.tags(doc_with(type="formal", verification="unchecked",
                                  support=[{"kind": "formal_proof", "evidence": "E9"}]))
        self.assertEqual(self.words(tags), ["proof", "unchecked"])
        self.assertNotIn("pv-attn", tags)                                   # level 2 is grey
        self.assertIn('class="pv-how pv-tag pv-plan pv-plan-plan"', tags)    # level 1 is blue, whatever its kind
        self.assertIn("No reviewer has confirmed all of it yet.", self.panel(tags, 2))
        checks = [{"by": "P8", "outcome": "disputed", "extent": "full", "notes": "Step 9."},
                  {"by": "P10", "outcome": "disputed", "extent": "full", "notes": "Old.", "resolution": "Fixed."}]
        tags = self.tags(doc_with(type="interpretive", verification="disputed", checks=checks,
                                  support=[{"kind": "argument"}]))
        self.assertEqual(self.words(tags), ["argument", "disputed"])
        self.assertIn('class="pv-how pv-tag pv-attn"', tags)                # disputed alone is amber
        self.assertIn("<p>Disputed by Ben Osei (reviewer).</p>", self.panel(tags, 2))   # a resolved one is not
        self.assertIn("Read the argument →", self.panel(tags, 1))

    def test_an_argument_without_verification_shows_no_level_two(self):
        tags = self.tags(doc_with(version="0.49", type="interpretive", planning="exploratory",
                                  support=[{"kind": "argument"}]))
        self.assertEqual(self.words(tags), ["argument"])

    def test_an_interpretive_claim_with_a_planned_test_is_confirmatory(self):
        tags = self.tags(doc_with(type="interpretive", planning="confirmatory", hypothesis={"outcome": "supported"}))
        self.assertEqual(self.words(tags), ["confirmatory", "supported"])

    def test_the_record_shows_the_same_tags_linking_in_the_page(self):
        tags = self.tags(doc_with(planning="confirmatory", hypothesis={"outcome": "supported"}), view="record")
        self.assertEqual(self.words(tags), ["confirmatory", "supported"])
        self.assertIn('href="#C2"', tags)
        self.assertIn('data-help="tag-r-C2-1" data-help-class="tag"', tags)

    def test_every_file_version(self):
        for version in ("0.39", "0.46", "0.47", "0.48", "0.49", "0.50"):
            tags = self.tags(doc_with(version=version, planning="confirmatory", hypothesis={"outcome": "supported"}))
            self.assertEqual(self.words(tags), ["confirmatory", "supported"], version)
            tags = self.tags(doc_with(version=version, type="formal",
                                      support=[{"kind": "formal_proof", "evidence": "E9"}]))
            self.assertEqual(self.words(tags)[0], "proof", version)

    def test_a_claim_drawn_alone_has_the_same_tags(self):
        from entrylib_pages.format import using
        doc = doc_with(planning="confirmatory_with_deviations", limitations=["L9"], hypothesis={"outcome": "supported"})
        with using(self.fmt):
            html = pageview.claim_tags(doc, "C2", record="/p/x/record", uid="ex-",
                                       also=("/read?view=claims&planning=test", "Claims like this"))
            self.assertEqual(pageview.claim_tags(doc, "C99"), "")
        self.assertEqual(self.words(html), ["confirmatory*", "supported"])
        self.assertIn("<p>1 deviation from the plan.</p>", html)
        self.assertIn('<a href="/p/x/record#L9">What changed →</a> · '
                      '<a href="/read?view=claims&amp;planning=test">Claims like this →</a>', html)
        self.assertNotIn("Claims like this", html.split('id="tag-ex-C2-2"')[1])   # in level 1's panel alone

    def test_key_opens_its_panel_and_the_kind_of_support_is_not_shown(self):
        doc = doc_with(planning="confirmatory", hypothesis={"outcome": "supported"},
                       support=[{"kind": "simulation", "evidence": "E1"}])
        self.assertIn("C2", doc["paper"]["highlights"])        # the example's highlights
        tags = self.tags(doc)
        self.assertIn('<a class="pv-how pv-tag pv-key" href="#C2" data-help="tag-w-C2-key" data-help-class="tag" '
                      'data-title="Key claim"', tags)
        self.assertIn(">key</a>", tags)
        self.assertIn("<h2>Key claim</h2><p>One of the findings the authors chose to highlight", tags)
        self.assertIn('<p><a href="#C2">Go to the claim →</a></p></template>', tags)      # a link to the claim
        own = pageview.key_tag("claim", "C2", href="/p/2026.000018/C2", uid="w-")      # its own page, where it has one
        self.assertIn('<p><a href="/p/2026.000018/C2">Go to the claim →</a></p>', own)
        self.assertNotIn("simulation", tags)
        self.assertEqual(re.findall(r'>([^<>]+)</a>(?=<template)', tags), ["confirmatory", "supported", "key"])

    def test_a_key_term_opens_its_panel(self):
        html = entrylib_pages.preview_html(doc_with(), fmt=self.fmt, view="write-up")
        self.assertIn('<a class="pv-how pv-tag pv-key" href="#D2" data-help="tag-w-D2-key"', html)   # D2 highlighted
        self.assertIn("<h2>Key term</h2><p>One of the terms the authors chose to highlight", html)
        self.assertIn('<p><a href="#D2">Go to the term →</a></p></template>', html)

    def test_a_claim_not_highlighted_has_no_key(self):
        doc = doc_with(planning="exploratory")
        doc["paper"]["highlights"] = ["D2"]
        self.assertNotIn("pv-key", self.tags(doc))

    def test_no_word_on_both_levels(self):
        first = {w for w, *_ in pageview.TAGS.values()}
        second = {w for w, *_ in pageview.SCRUTINY.values()}
        self.assertFalse(first & second)


if __name__ == "__main__":
    unittest.main()
