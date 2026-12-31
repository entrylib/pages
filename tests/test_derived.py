"""The values a file of claimset v0.48 or later writes once (claimset spec v0.48 §2.2, *Derived values*): a page reads
every file through the format's `with_derived_values` when it has one (entrylib_pages.format.derived), once per
drawing, and shows them as it shows them in files of earlier versions. Drawn with a stand-in format, as test_preview;
TestRealFormat draws with the real `claimset.pages.FORMAT` when claimset >= 0.48 is installed."""

import json
import re
import unittest

from test_preview import EXAMPLE, StandIn, split

import entrylib_pages
from entrylib_pages import entry_page, refs, writeup
from entrylib_pages import format as fmt

CORRECTION = {"kind": "misprint", "field": "C2.statement", "where": "Table 2 of the paper", "printed": "0.8",
              "recorded": "0.08", "reason": "The text and the figure both give 0.08."}
REGISTRATION = "https://osf.io/abcde"
ENTRY = {"id": "entrylib:2026.000001", "version": 1}


def published(doc):
    """`doc` as stored once published: with its entry."""
    return dict(doc, entry=dict(ENTRY))


def v048(doc=EXAMPLE):
    """`doc` as a file of v0.48 writes it: no evidence `preregistered`, no test `verdict`, the corrections of its
    published paper in `study.corrections`, an observation's unit only on its variable's definition."""
    d = split(doc)
    d["schema_version"] = "0.48"
    d["study"]["published_as"] = {"id": "10.1234/paper", "id_type": "doi"}
    d["study"]["corrections"] = [dict(CORRECTION)]
    c2 = next(c for c in d["claims"] if c["id"] == "C2")
    c2["test"] = {"framework": "frequentist", "registration": REGISTRATION, "quantities": {"p": "E1.R1"},
                  "parameters": {"alpha": 0.05}}
    e1 = d["evidence"][0]
    e1.pop("preregistered", None)
    e1["results"] = [{"id": "R1", "variable": "D1", "value": 0.08}]
    next(x for x in d["definitions"] if x["id"] == "D1")["unit"] = "MASE points"
    return d


class Deriving(StandIn):
    """A format of claimset >= 0.48: `with_derived_values`, written plainly for what these tests draw."""

    def __init__(self):
        super().__init__()
        self.derived, self.verified = [], []

    def verifiability(self, doc):
        self.verified.append(doc)
        return super().verifiability(doc)

    def with_derived_values(self, doc):
        self.derived.append(doc)
        out = json.loads(json.dumps(doc))
        if out.get("schema_version") != "0.48":
            return out
        study = out.get("study") or {}
        if isinstance(study.get("converted_from"), dict):
            study["origin"] = "converted"
        home = study.get("converted_from") or study.get("published_as")
        if study.get("corrections") and isinstance(home, dict):
            home["corrections"] = study["corrections"]
        units = {x["id"]: x["unit"] for x in out.get("definitions") or [] if x.get("unit")}
        for c in out.get("claims") or []:
            t = c.get("test")
            if isinstance(t, dict):
                t["verdict"] = "computed" if t.get("quantities") else "judged"
                for s in c.get("support") or []:
                    for e in out.get("evidence") or []:
                        if e["id"] == s.get("evidence") and t.get("registration"):
                            e["preregistered"] = True
        for e in out.get("evidence") or []:
            for r in e.get("results") or []:
                if not r.get("unit") and r.get("variable") in units:
                    r["unit"] = units[r["variable"]]
        return out


def shown(html):
    """What the record shows of the values v0.48 derives: the test's outcome, the registration, the unit, the
    correction."""
    return {"verdict": "computed from the recorded results" in html,
            "preregistered": bool(re.search(r'<div class="cs-item cs-evidence[^"]*" id="E1">.*?preregistered', html,
                                            re.S)),
            "unit": "MASE points" in html,
            "correction": 'id="corrections"' in html and "Table 2 of the paper" in html}


class TestDerived(unittest.TestCase):
    def setUp(self):
        self.fmt = Deriving()
        self.doc = v048()

    def test_a_file_of_v048_is_shown_with_its_derived_values(self):
        record = entrylib_pages.preview_html(self.doc, fmt=self.fmt, view="record")
        self.assertEqual(shown(record), dict.fromkeys(("verdict", "preregistered", "unit", "correction"), True))
        writeup_ = entrylib_pages.preview_html(self.doc, fmt=self.fmt)
        self.assertIn("Table 2 of the paper", writeup_)                 # the correction's pop-up, on the write-up

    def test_a_format_without_it_reads_the_file_as_written(self):
        record = entrylib_pages.preview_html(self.doc, fmt=StandIn(), view="record")
        self.assertEqual(shown(record), {"verdict": False, "preregistered": False, "unit": False, "correction": False})
        self.assertIn('id="C2"', record)

    def test_once_per_drawing(self):
        entrylib_pages.preview_page(self.doc, fmt=self.fmt)            # both views
        self.assertEqual(len(self.fmt.derived), 1)
        for view in entry_page.VIEWS:
            self.fmt.derived.clear()
            entrylib_pages.preview_html(self.doc, fmt=self.fmt, view=view)
            self.assertEqual(len(self.fmt.derived), 1, view)
        with fmt.using(self.fmt):
            for draw in (lambda d: entry_page.render(d), lambda d: entry_page.not_claimed(d),
                         lambda d: writeup.render(d, "/record"), lambda d: writeup.claim_block(d, "C2", "/record"),
                         lambda d: entrylib_pages.page.render_parts(d)):
                self.fmt.derived.clear()
                draw(published(self.doc))
                self.assertEqual(len(self.fmt.derived), 1)

    def test_a_page_drawn_in_parts_derives_once_when_given_the_derived_file(self):
        """As the portal draws an entry's page: the record's parts, the write-up's and Not claimed, from one file."""
        with fmt.using(self.fmt):
            given = published(self.doc)
            doc = entrylib_pages.derived(given)
            parts = entry_page.render(doc)
            entry_page._writeup_body(doc, parts, "/record", "")
            entry_page.not_claimed(doc)
            self.assertIs(entrylib_pages.derived(doc), doc)
        self.assertEqual(self.fmt.derived, [given])
        self.assertIn("computed from the recorded results", parts["body"])

    def test_a_claim_bundle_is_drawn_as_it_is(self):
        """claimset's claim_bundle carries the derived values, computed from the whole file; the bundle alone would
        give others (its study lists no principal claims)."""
        bundle = dict(published(self.doc), bundle_of="C2")
        with fmt.using(self.fmt):
            self.assertIs(entrylib_pages.derived(bundle), bundle)
            entry_page.render(bundle)
        self.assertEqual(self.fmt.derived, [])

    def test_the_file_given_is_left_as_it_is(self):
        before = json.dumps(self.doc, sort_keys=True)
        entrylib_pages.preview_page(self.doc, fmt=self.fmt)
        self.assertEqual(json.dumps(self.doc, sort_keys=True), before)  # no preview identifier, no derived value

    def test_the_platform_s_verifiability_is_computed_from_the_file_as_given(self):
        entrylib_pages.preview_html(self.doc, fmt=self.fmt)
        self.assertTrue(self.fmt.verified)
        for d in self.fmt.verified:
            self.assertIs(d, self.doc)

    def test_a_file_of_an_earlier_version_is_drawn_as_before(self):
        doc = split(EXAMPLE)
        self.assertEqual(entrylib_pages.preview_html(doc, fmt=self.fmt, view="record"),
                         entrylib_pages.preview_html(doc, fmt=StandIn(), view="record"))

    def test_the_source_of_a_conversion_is_a_link_to_the_paper(self):
        """The paper a claimset was converted from is linked where it is named: a DOI at doi.org, an arXiv paper at
        arxiv.org in the version converted, an address as given; an identifier with no address is text."""
        from entrylib_pages import entry_page
        self.assertEqual(refs.source_address({"source_id": "arXiv:2601.00001", "id_type": "arxiv",
                                              "source_version": "v2"}), "https://arxiv.org/abs/2601.00001v2")
        self.assertEqual(refs.source_address({"source_id": "2601.00001v3", "id_type": "arxiv",
                                              "source_version": "v2"}), "https://arxiv.org/abs/2601.00001v3")
        self.assertEqual(refs.source_address({"source_id": "math.GT/0309136", "id_type": "arxiv"}),
                         "https://arxiv.org/abs/math.GT/0309136")
        self.assertEqual(refs.source_address({"source_id": "doi:10.5555/Source"}), "https://doi.org/10.5555/source")
        self.assertEqual(refs.source_address({"source_id": "https://example.org/paper", "id_type": "url"}),
                         "https://example.org/paper")
        for cf in ({"source_id": "arXiv:not an id", "id_type": "arxiv"}, {"source_id": "12345", "id_type": "pmid"},
                   {"source_id": "javascript:alert(1)", "id_type": "url"}, {}, None):
            self.assertIsNone(refs.source_address(cf))
        doc = v048()
        del doc["study"]["published_as"], doc["study"]["corrections"]
        doc["study"]["converted_from"] = {"source_id": "arXiv:2601.00001", "id_type": "arxiv", "source_version": "v2",
                                          "source_authors": [{"name": "Ada Example"}]}
        with fmt.using(self.fmt):
            line = entry_page._origin_line(doc, "converted", None)
            record = entrylib_pages.preview_html(doc, fmt=self.fmt, view="record")
        self.assertIn('Example, <a href="https://arxiv.org/abs/2601.00001v2">arXiv:2601.00001</a>.', line)
        self.assertIn('Converted from <a href="https://arxiv.org/abs/2601.00001v2">arXiv:2601.00001</a> (v2)', record)
        doc["study"]["converted_from"] = {"source_id": "10.5555/Source", "id_type": "doi"}
        with fmt.using(self.fmt):
            self.assertIn('<a href="https://doi.org/10.5555/source">doi:10.5555/Source</a>',
                          entry_page._origin_line(doc, "converted", None))

    def test_a_conversion_no_researcher_answers_for_says_so(self):
        """A conversion whose conversion guarantor is an organisation, with no guarantor, is an automated conversion
        the authors have not checked; one a researcher answers for says what they answer for."""
        from entrylib_pages import entry_page
        doc = v048()
        del doc["study"]["published_as"], doc["study"]["corrections"]
        doc["study"]["converted_from"] = {"source_id": "arXiv:2601.00001", "id_type": "arxiv", "source_version": "v2"}
        people = doc["contributors"]
        with fmt.using(self.fmt):
            line = entry_page._origin_line(doc, "converted", None)
            self.assertIn("answers only for how faithfully it restates the paper, not for the paper's findings", line)
            doc["contributors"] = [{"id": "P1", "type": "agent", "name": "Converter", "positions": ["converter"]},
                                   {"id": "P2", "type": "organisation", "name": "EntryLib",
                                    "positions": ["conversion_guarantor"]}]
            line = entry_page._origin_line(doc, "converted", None)
            self.assertEqual(line, '<p class="origin-line">Automated conversion by EntryLib of a published paper, '
                             '<a href="https://arxiv.org/abs/2601.00001v2">arXiv:2601.00001</a>; not checked by the '
                             'authors.</p>')
            self.assertNotIn("responsible researcher", line)
            doc["contributors"] = people + doc["contributors"][1:]         # a researcher answers for it as well
            self.assertEqual("guarantor" in str(people), "responsible researcher"
                             in entry_page._origin_line(doc, "converted", None))

    def test_the_doi_of_a_converted_file_that_does_not_write_its_origin(self):
        doc = v048()
        del doc["study"]["published_as"], doc["study"]["corrections"]
        doc["study"].pop("origin", None)
        doc["study"]["converted_from"] = {"source_id": "10.5555/Source", "id_type": "doi"}
        with fmt.using(self.fmt):
            self.assertEqual(refs.doi(doc), "10.5555/source")
        with fmt.using(StandIn()):                                     # read as written: no origin, no source
            self.assertIsNone(refs.doi(doc))


def _real_format():
    try:
        from claimset.pages import FORMAT
    except ImportError:
        return None
    return FORMAT if hasattr(FORMAT, "with_derived_values") else None


@unittest.skipUnless(_real_format(), "claimset >= 0.48 is not installed")
class TestRealFormat(unittest.TestCase):
    """An example of the claimset package (v0.48 or later), drawn with `claimset.pages.FORMAT` as the portal draws a stored file."""

    def test_the_example_shows_what_v048_derives(self):
        from importlib import resources
        FORMAT = _real_format()
        path = resources.files("claimset") / "data" / "examples" / "submission-from-lab.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(map(int, doc["schema_version"].split("."))), (0, 48))
        c2 = next(c for c in doc["claims"] if c["id"] == "C2")
        plan = next((g for g in doc.get("plans") or [] if g["id"] == c2.get("plan")), c2)   # v0.48: on its plan
        self.assertNotIn("verdict", plan["test"])
        plan["test"]["registration"] = REGISTRATION                    # registered: its evidence is preregistered
        doc["study"]["published_as"] = {"id": "10.1234/paper", "id_type": "doi"}
        doc["study"]["corrections"] = [dict(CORRECTION)]
        doc["entry"] = dict(ENTRY)
        before = json.dumps(doc, sort_keys=True)
        once = FORMAT.with_derived_values(doc)
        self.assertEqual(FORMAT.with_derived_values(once), once)       # idempotent: `claimset preview` derives first
        with fmt.using(FORMAT):
            parts = entry_page.render(doc)
            record = parts["body"]
            again = entry_page.render(FORMAT.with_derived_values(doc))["body"]
        self.assertEqual(record, again)
        self.assertIn("Outcome:</span> computed from the recorded results", record)
        evidence = re.search(rf'id="{c2["support"][0]["evidence"]}">.*?</p>', record, re.S).group(0)
        self.assertIn("preregistered", evidence)
        self.assertIn('id="corrections"', record)
        self.assertIn("Table 2 of the paper", record)
        page = entrylib_pages.preview_page(doc, fmt=FORMAT)
        self.assertIn("computed from the recorded results", page)
        self.assertEqual(json.dumps(doc, sort_keys=True), before)

    def test_a_claim_bundle_keeps_what_the_whole_file_gives(self):
        from importlib import resources

        from claimset.claim import claim_bundle
        FORMAT = _real_format()
        path = resources.files("claimset") / "data" / "examples" / "submission-from-lab.json"
        doc = dict(json.loads(path.read_text(encoding="utf-8")), entry=dict(ENTRY))
        with fmt.using(FORMAT):
            body = entry_page.render(claim_bundle(doc, "C2"), claim="C2")["body"]
        principal = re.search(r'<section class="cs-section" id="principal">.*?</section>', body, re.S)
        self.assertIsNotNone(principal)                                # C2 is the principal claim, as in the file
        self.assertIn('id="C2"', principal.group(0))


if __name__ == "__main__":
    unittest.main()
