"""A claim's planning in a file of claimset v0.60, which writes `confirmatory` or `exploratory` and nothing else
(claimset §3.3.3): the tags *Measurement* and *Deviations* are read from the words the format gives
(`planning_words`), as files of v0.51 and earlier gave them in `planning` itself."""
import unittest

from entrylib_pages import format as fmt_module
from entrylib_pages import page
from test_preview import StandIn


class Words(StandIn):
    """A format of claimset 0.60: the file as written, and each claim's planning in words."""

    WORDS = {"C1": "confirmatory", "C2": "confirmatory estimate", "C3": "confirmatory with deviations",
             "C4": "confirmatory estimate with deviations", "C5": "exploratory"}

    def with_derived_values(self, doc):
        import json
        return json.loads(json.dumps(doc))

    def planning_words(self, doc, claim):
        return self.WORDS.get(claim.get("id"))


def claims():
    return {"schema_version": "0.60", "claims": [
        {"id": cid, "type": "descriptive", "planning": "exploratory" if cid == "C5" else "confirmatory"}
        for cid in ("C1", "C2", "C3", "C4", "C5")]}


class TestPlanningWords(unittest.TestCase):
    def tags(self, given):
        with fmt_module.using(given):
            return {c["id"]: page.tag_of(c) for c in fmt_module.derived(claims())["claims"]}

    def test_an_estimate_and_a_deviated_test_keep_their_tags(self):
        self.assertEqual(self.tags(Words()), {"C1": "test", "C2": "measurement", "C3": "deviations",
                                              "C4": "measurement", "C5": "exploratory"})

    def test_a_format_without_the_words_is_read_as_written(self):
        class Before(Words):
            planning_words = None
        self.assertEqual(self.tags(Before()), {"C1": "test", "C2": "test", "C3": "test", "C4": "test",
                                               "C5": "exploratory"})

    def test_the_file_given_is_not_changed(self):
        doc = claims()
        with fmt_module.using(Words()):
            fmt_module.derived(doc)
        self.assertEqual({c["planning"] for c in doc["claims"]}, {"confirmatory", "exploratory"})


if __name__ == "__main__":
    unittest.main()
