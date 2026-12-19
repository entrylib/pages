"""entrylib-pages: the claimset's page as EntryLib shows it, as one HTML document (preview_html), drawn with the claimset
format the caller gives (entrylib_pages.format). These tests give a stand-in format: the package needs nothing else."""

import contextvars
import html
import json
import re
import unittest
from pathlib import Path

import entrylib_pages
import entrylib_pages.score_html
from entrylib_pages import format as fmt

EXAMPLE = json.loads((Path(__file__).parent / "example.json").read_text(encoding="utf-8"))   # a file of v0.46 or earlier

#: The fields of the `entry` object (claimset spec v0.47 §3.1), which earlier versions held in `paper`.
ENTRY_FIELDS = ("id", "version", "previous_version", "changes", "answers", "correction_reason", "based_on", "status",
                "status_notice", "date")


def split(doc):
    """`doc` as a file of v0.47: its `paper` object split into `study` and `entry`."""
    d = json.loads(json.dumps(doc))
    paper = d.pop("paper")
    d["schema_version"] = "0.47"
    d["entry"] = {k: v for k, v in paper.items() if k in ENTRY_FIELDS}
    d["study"] = {k: v for k, v in paper.items() if k not in ENTRY_FIELDS and k != "study"}
    if "study" in paper:
        d["study"]["lab_study"] = paper["study"]
    return d


class OldStandIn:
    """What a page takes from the claimset format of claimset < 0.47, written plainly: no study_of or entry_of."""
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


class StandIn(OldStandIn):
    """What a page takes from the claimset format (claimset.pages.FORMAT is the real one)."""

    def study_of(self, doc):
        self.asked.append("study_of")
        if "paper" in doc:
            return {k: v for k, v in doc["paper"].items() if k not in ENTRY_FIELDS}
        return doc.get("study") or {}

    def entry_of(self, doc):
        self.asked.append("entry_of")
        if "paper" in doc:
            return {k: v for k, v in doc["paper"].items() if k in ENTRY_FIELDS}
        return doc.get("entry") or {}


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.fmt = StandIn()

    def test_the_write_up_as_one_document(self):
        html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt)
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("Preview, not submitted.", html)
        self.assertIn('data-view="write-up"', html)
        self.assertIn('>Write-up</a>', html)                             # the switch names the view
        self.assertNotIn('data-view="paper"', html)
        self.assertIn('<article class="pv-claim"', html)
        self.assertIn(".pv-toc", html)                                   # the site's stylesheet, inlined
        self.assertIn("<script>", html)                                  # and its script
        self.assertNotIn('href="/site.css', html)                        # nothing fetched from the site

    def test_every_term_links_to_its_own_address_in_both_views(self):
        import re
        for view in ("write-up", "record"):
            html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt, view=view)
            terms = re.findall(r'<div class="(?:pv-term|cs-def)[^"]*" id="(D[0-9]+)">(.*?)</div>', html, re.S)
            self.assertTrue(terms, view)
            for did, body in terms:
                self.assertIn(f'href="#{did}" title="Link to this term">{did}</a>', body, (view, did))

    def test_the_record_and_the_two_views_by_file(self):
        html = entrylib_pages.preview_html(EXAMPLE, fmt=self.fmt, view="record", writeup_href="w.html",
                                           record_href="r.html")
        self.assertIn('id="principal"', html)
        self.assertIn('href="w.html"', html)
        self.assertIn('href="r.html" aria-current="page"', html)

    def test_what_the_format_gives_is_what_the_page_shows(self):
        doc = json.loads(json.dumps(EXAMPLE))
        for c in doc["claims"]:
            c.pop("verifiability", None)                                 # a file not yet published
        doc["paper"]["classification"] = {"subfield": "openalex:subfields/2613"}
        html = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertIn("verifiability", self.fmt.asked)                   # the lights come from the format
        self.assertIn("Statistics and Probability", html)                # and the subfield's name
        self.assertIn("study_of", self.fmt.asked)                        # the file is read through the format

    def test_a_file_of_v047_with_its_study_and_entry(self):
        doc = split(EXAMPLE)
        doc["study"]["classification"] = {"subfield": "openalex:subfields/2613"}
        title = EXAMPLE["paper"]["title"]
        for f in (StandIn(), OldStandIn()):                              # with the format's accessors, or without
            html = entrylib_pages.preview_html(doc, fmt=f)
            self.assertIn(f"<title>Preview: {entrylib_pages.page.esc(title)}</title>", html)
            self.assertIn("Statistics and Probability", html)
            self.assertIn('data-view="write-up"', html)
            self.assertNotIn('"paper"', json.dumps(doc))                 # the preview adds no `paper` to the file

    def test_without_the_format_s_accessors_a_file_is_read_by_hand(self):
        doc = json.loads(json.dumps(EXAMPLE))
        doc["paper"].update(id="entrylib:2026.000001", version=1, study="eigen-checker")
        with fmt.using(OldStandIn()):
            self.assertEqual(fmt.entry_of(doc)["id"], doc["paper"]["id"])
            self.assertNotIn("id", fmt.study_of(doc))
            self.assertEqual(fmt.study_of(doc)["title"], doc["paper"]["title"])
            self.assertEqual(fmt.study_of(doc)["lab_study"], "eigen-checker")
            self.assertEqual(fmt.study_of(split(doc))["lab_study"], "eigen-checker")
            self.assertEqual(fmt.entry_of({"study": {}}), {})

    def test_the_score_of_the_claimset(self):
        cids = [c["id"] for c in EXAMPLE["claims"]]
        principal = EXAMPLE["paper"]["contributions"]
        dots = {name: "green" for name, _ in entrylib_pages.score_html._groups()}
        claim = {"score": 80, "band": "high", "dots": dots, "problems": [], "costs": {}}
        scores = {"claimset": {"score": 74, "band": "medium", "dots": dots, "problems": [], "principal": principal,
                               "lowest": principal[0], "lowest_score": 70},
                  "claims": {c: dict(claim) for c in cids}, "novelty": {}, "problems": {},
                  "note": "Scored by the rubric."}
        html = entrylib_pages.score_html.section(scores, entry="entrylib:2026.000001@v1", url="https://e/p/x")
        self.assertIn('id="score-entry"', html)
        self.assertIn('data-entry="entrylib:2026.000001@v1"', html)
        self.assertIn("of the entry", html)
        self.assertIn("74/100", entrylib_pages.score_html.print_line(scores))

    def test_without_a_format_it_says_which_to_give(self):
        with self.assertRaises(entrylib_pages.FormatError) as e:
            entrylib_pages.preview_html(EXAMPLE)
        self.assertIn("claimset.pages.FORMAT", str(e.exception))
        with self.assertRaises(entrylib_pages.FormatError):
            entrylib_pages.preview_html(EXAMPLE, fmt=object())            # one that lacks what a page needs

    def test_use_sets_the_format_for_every_page(self):
        try:
            entrylib_pages.use(self.fmt)
            self.assertIn('data-view="write-up"', entrylib_pages.preview_html(EXAMPLE))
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
        self.assertIn('<iframe id="write-up" title="Write-up"', out)
        self.assertIn('<iframe id="record"', out)
        self.assertIn('srcdoc="', out)
        frames = dict(re.findall(r'<iframe id="([\w-]+)"[^>]* srcdoc="([^"]*)"', out))
        writeup, record = (html.unescape(frames[v]) for v in ("write-up", "record"))
        self.assertIn('data-view="write-up"', writeup)
        self.assertIn('href="#to-record"', writeup)                # the switch shows the other view
        self.assertIn('href="#to-write-up"', record)
        self.assertNotIn("#to-record#to-", writeup)                 # the switch's own links are left as they are
        for view in (writeup, record):
            self.assertLessEqual(view.count("data:image/png;base64,AAAA"), 1)   # each figure written once per view
            self.assertNotIn('="data:', view)                     # images, links and sets take it from the table
        self.assertIn('data-embedded-src="f1"', writeup)
        self.assertIn('data-embedded-href="f1"', writeup)              # the pop-up opens the figure from its link
        self.assertIn(":not([data-gallery])", out)                    # "View all figures" opens them, not the record

    def test_each_claim_heading_starts_its_tags_with_what_it_rests_on(self):
        doc = json.loads(json.dumps(EXAMPLE))
        by_id = {c["id"]: c for c in doc["claims"]}
        by_id["C2"]["planning"] = "confirmatory_with_deviations"       # the principal claim: the write-up's article
        writeup = entrylib_pages.preview_html(doc, fmt=self.fmt)
        head = re.search(r'<article class="pv-claim" id="C2"><h3>.*?</h3>', writeup, re.S).group(0)
        tags = re.search(r'<span class="pv-tags">(.*?)</span></h3>', head, re.S).group(1)
        self.assertTrue(tags.startswith('<a class="pv-how pv-tag pv-plan pv-plan-plan pv-plan-dev" href="?view=record#C2"'))
        self.assertIn(">confirmatory*</a>", tags)
        self.assertIn('data-title="Confirmatory, with deviations"', tags)
        record = entrylib_pages.preview_html(doc, fmt=self.fmt, view="record")
        self.assertRegex(record, r'id="C2"><p class="cs-claim-meta">.*?C2.*?pv-plan-plan pv-plan-dev"')    # the record too
        by_id["C2"]["planning"] = "exploratory"
        writeup = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertRegex(writeup, r'id="C2"><h3>.*?pv-plan-plan"[^>]*title="This claim rests on what[^"]+">'
                                  r'exploratory<')
        del by_id["C2"]["planning"]
        writeup = entrylib_pages.preview_html(doc, fmt=self.fmt)
        self.assertRegex(writeup, r'id="C2"><h3>.*?pv-plan-none"[^>]*>unstated<')              # no plan in the file

    def test_the_support_card_counts_the_claims_by_what_they_rest_on_and_lists_them(self):
        doc = json.loads(json.dumps(EXAMPLE))
        c2 = next(c for c in doc["claims"] if c["id"] == "C2")
        c2["planning"] = "planned_estimate"
        for cid in ("C5", "C6"):
            doc["claims"].append(dict(json.loads(json.dumps(c2)), id=cid, name=f"Claim {cid}", planning="exploratory",
                                      role="supporting"))
        writeup = entrylib_pages.preview_html(doc, fmt=self.fmt)
        card = re.search(r'<ul class="plan-list".*?</ul><div class="cs-popup-only" hidden>.*?</div></div>', writeup,
                         re.S).group(0)
        self.assertLess(writeup.index("plan-list"), writeup.index("<h2>Claims</h2>") if "<h2>Claims</h2>" in writeup
                        else len(writeup))                                                     # in the Support card
        self.assertRegex(card, r'data-popup="plans-confirmatory">.*?confirmatory<.*?<span class="plan-n">1</span>')
        self.assertRegex(card, r'data-popup="plans-exploratory">.*?<span class="plan-n">2</span>')
        self.assertNotIn("plans-unstated", card)                     # assumptions have no tag
        pop = re.search(r'<div id="plans-confirmatory" data-name="Confirmatory claims · 1">(.*?)</div>', card,
                        re.S).group(1)
        self.assertIn("rests on a measurement", pop)
        self.assertIn('<a href="#C2">C2</a>', pop)                                           # each claim, linked
        self.assertLess(card.index("plans-confirmatory"), card.index("plans-exploratory"))    # in a fixed order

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
        shown = re.findall(r'<figure class="cs-figure"[^>]*><a href="([^"]+)"', block)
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
