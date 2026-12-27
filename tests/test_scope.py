"""A claim's scope in a file of claimset v0.60 (§3.3.2): two lists, `conditions` and `excludes`, whose items are
short texts or the IDs of definitions. A definition's ID is shown as its term, linked, in the record and the write-up;
a file of an earlier version, whose scope has named keys with text values, is shown as before."""
import json
import unittest

import entrylib_pages
from entrylib_pages import page
from test_figures import EXAMPLE
from test_preview import StandIn


def scoped(scope):
    doc = json.loads(json.dumps(EXAMPLE))
    did = doc["definitions"][0]["id"]
    claim = next(c for c in doc["claims"] if c.get("scope"))
    claim["scope"] = scope(did)
    return doc, did, doc["definitions"][0]["term"], claim["id"]


class TestScope(unittest.TestCase):
    def test_a_definition_is_named_by_its_term(self):
        doc, did, term, cid = scoped(lambda d: {"conditions": [d, "horizons of 1 to 12 months"], "excludes": ["daily data"]})
        for view in ("record", "write-up"):
            html = entrylib_pages.preview_html(doc, fmt=StandIn(), view=view)
            self.assertIn(f'conditions: <a class="term" href="#{did}"', html, view)
            self.assertIn(f">{page.esc(term)}</a>, horizons of 1 to 12 months; not for: daily data", html, view)

    def test_text_alone_is_text(self):
        self.assertEqual(page._scope({"conditions": ["weekly data"], "excludes": ["daily data"]}),
                         "conditions: weekly data; not for: daily data")

    def test_an_earlier_files_keys_are_shown_as_before(self):
        doc, _did, _term, _cid = scoped(lambda d: {"data_type": "M4 yearly series", "conditions": ["backcasting"]})
        html = entrylib_pages.preview_html(doc, fmt=StandIn(), view="record")
        self.assertIn("data: M4 yearly series; conditions: backcasting", html)


if __name__ == "__main__":
    unittest.main()
