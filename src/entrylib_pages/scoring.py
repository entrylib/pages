"""What the score display needs of EntryLib's rubric (github.com/entrylib/rubric): its name for the score, the words
for a claim's novelty, and the rubric itself when it is installed (its groups and dots). Scores are computed by the
platform (or `claimset score`), never here."""

try:
    import rubric
except Exception:                                           # not installed, or broken: the page then shows "–"
    rubric = None

#: The score's name on EntryLib.
NAME = "Support"
LABELS = {"no_prior_found": "new", "extension": "extends earlier work", "replication": "replicates earlier work",
          "refutation": "refutes earlier work", "synthesis": "summarises earlier work"}   # claimset v0.43
CHECK = {"none": "no close match on EntryLib", "acknowledged": "close matches on EntryLib, acknowledged",
         "unacknowledged": "in question: close match on EntryLib not acknowledged"}


def label(n):
    """A claim's novelty in words: 'new, by the authors', and '· in question: …' when a close match on EntryLib is not
    acknowledged."""
    if not n or not n.get("label"):
        return ""
    words = f"{LABELS.get(n['label'], n['label'].replace('_', ' '))}, by the authors"
    # Only a close match the authors do not acknowledge says something while the library is small (UX audit).
    return words + (f" · {CHECK[n['check']]}" if n.get("checked") and n.get("check") == "unacknowledged" else "")
