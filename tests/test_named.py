"""What the people an entry names said of it (portal design §4.5, People named): grey until they answer, a tick with
their roles and note on hover once they confirm, words when they decline; nothing without the site's answers."""

import unittest

from entrylib_pages.entry_page import byline, person

KOLASSA = {"type": "human", "name": "Stephan Kolassa", "orcid": "0000-0001-9393-0765", "positions": ["contributor"]}


class Named(unittest.TestCase):
    def test_without_the_sites_answers_nothing_is_marked(self):
        self.assertNotIn("named-", person(KOLASSA, "author"))

    def test_grey_until_they_answer(self):
        shown = person(KOLASSA, "author", named={})
        self.assertIn('class="named-unconfirmed"', shown)
        self.assertIn("not yet confirmed", shown)

    def test_confirmed_with_roles_and_a_note(self):
        said = {KOLASSA["orcid"]: {"state": "confirmed", "credit_roles": ["validation"], "note": "Checked <C4>."}}
        shown = person(KOLASSA, "author", named=said)
        self.assertIn('class="named-confirmed"', shown)
        self.assertIn('title="Confirmed taking part, as Validation. Checked &lt;C4&gt;."', shown)
        self.assertIn("named-mark", shown)

    def test_declined(self):
        shown = person(KOLASSA, "author", named={KOLASSA["orcid"]: {"state": "declined"}})
        self.assertIn('class="named-declined"', shown)
        self.assertIn("says they did not take part", shown)

    def test_the_guarantor_agents_and_people_without_an_orcid_are_never_marked(self):
        self.assertNotIn("named-", person({**KOLASSA, "positions": ["guarantor"]}, "guarantor", named={}))
        self.assertNotIn("named-", person({"type": "agent", "name": "Claude Code"}, "author", named={}))
        self.assertNotIn("named-", person({**KOLASSA, "orcid": None}, "author", named={}))

    def test_the_byline_passes_them_on(self):
        self.assertIn("named-unconfirmed", byline("authors", [KOLASSA], named={}))


if __name__ == "__main__":
    unittest.main()
