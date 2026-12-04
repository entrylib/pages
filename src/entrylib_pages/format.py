"""What a page takes from the claimset format, given by the caller: this package imports no claimset code.

A page writes values (numbers, intervals, uncertainties, statistics) exactly as the claimset's reading view for models
does, shows the verifiability the platform computes for a claim whose file does not carry it (a claimset not yet
published as an entry), names a claimset's subfield, and reads its study and its entry (claimset spec v0.47 §3.1, which
split the `paper` object of earlier versions in two). Those are the format's: the `claimset` package defines them, and gives them
to a page as one object, `claimset.pages.FORMAT`. Whoever draws a page passes that object:

    entrylib_pages.use(claimset.pages.FORMAT)               # once, for a process that draws many pages (the portal)
    entrylib_pages.preview_html(doc, fmt=claimset.pages.FORMAT)  # for one page (`claimset preview`)

The object has these attributes (any object with them will do, a test's stand-in included):

    number, interval, uncertainty, value, statistic, statistic_note   the reading view's value writers
    DIGITS        the context variable the writers read for the site's rounding (a callable, or None)
    verifiability(doc) -> {claim id: verifiability}   what the platform computes where the file lacks it
    subfield_name(subfield id) -> name or None          an OpenAlex subfield's name (`openalex:subfields/1803`)

and, optionally (a format of claimset < 0.47 lacks them, and the page then reads the file by hand, below):

    study_of(doc) -> dict    the claimset's `study` object (what the research says: title, licence, summary, …)
    entry_of(doc) -> dict    its `entry` object (identifier, version, status, date: the entry's publication record)

both for a file of any version: a file of v0.46 or earlier has one `paper` object, which they split.

Within the page code the names below stand for the active object's, so the code reads as it did when it imported them
from `claimset.render`.
"""

import contextvars
from contextlib import contextmanager

NEEDED = ("number", "interval", "uncertainty", "value", "statistic", "statistic_note", "DIGITS", "verifiability",
          "subfield_name")

_active = contextvars.ContextVar("entrylib_pages_format", default=None)
_default = None


class FormatError(RuntimeError):
    """No format given, or one that lacks what a page needs."""


def _check(fmt):
    missing = [n for n in NEEDED if not hasattr(fmt, n)]
    if missing:
        raise FormatError(f"the format given to entrylib_pages lacks {', '.join(missing)} (see entrylib_pages.format)")
    return fmt


def use(fmt):
    """The format every page of this process is drawn with, unless one is given for a page (`using`)."""
    global _default
    _default = _check(fmt)


@contextmanager
def using(fmt):
    """Draw with `fmt` inside the block (None: the one `use` set)."""
    token = _active.set(_check(fmt) if fmt is not None else None)
    try:
        yield
    finally:
        _active.reset(token)


def current():
    fmt = _active.get() or _default
    if fmt is None:
        raise FormatError("entrylib_pages draws a page with the claimset format, which it was not given: call "
                          "entrylib_pages.use(claimset.pages.FORMAT) once, or pass fmt=claimset.pages.FORMAT")
    return fmt


# ---------- the reading view's value writers, as the page code calls them ----------

def number(*a, **k):
    return current().number(*a, **k)


def interval(*a, **k):
    return current().interval(*a, **k)


def uncertainty(*a, **k):
    return current().uncertainty(*a, **k)


def value(*a, **k):
    return current().value(*a, **k)


def statistic(*a, **k):
    return current().statistic(*a, **k)


def statistic_note(*a, **k):
    return current().statistic_note(*a, **k)


class _Digits:
    """The writers' rounding (their DIGITS context variable), reached through the active format."""

    def get(self, *a):
        return current().DIGITS.get(*a)

    def set(self, v):
        return current().DIGITS.set(v)

    def reset(self, token):
        return current().DIGITS.reset(token)


DIGITS = _Digits()


def verifiability(doc):
    return current().verifiability(doc)


def subfield_name(sid):
    return current().subfield_name(sid)


# ---------- the study and the entry of a claimset ----------

#: The fields of the `entry` object (claimset spec v0.47 §3.1): in a file of v0.46 or earlier, these were fields of
#: `paper`, and the rest of `paper` is the study. Used only when the format given lacks study_of and entry_of.
ENTRY_FIELDS = ("id", "version", "previous_version", "changes", "answers", "correction_reason", "based_on", "status",
                "status_notice", "date")


def _given():
    return _active.get() or _default


def _by_hand(doc, which):
    if not isinstance(doc, dict):
        return {}
    if "paper" not in doc:
        obj = doc.get(which)
        return obj if isinstance(obj, dict) else {}
    paper = doc.get("paper") if isinstance(doc.get("paper"), dict) else {}
    if which == "entry":
        return {k: v for k, v in paper.items() if k in ENTRY_FIELDS}
    study = {k: v for k, v in paper.items() if k not in ENTRY_FIELDS and k != "study"}
    if "study" in paper:
        study["lab_study"] = paper["study"]
    return study


def study_of(doc):
    """The claimset's study (spec v0.47 §3.1): the format's `study_of`, or else read by hand. {} when it has none."""
    f = _given()
    if f is not None and hasattr(f, "study_of"):
        s = f.study_of(doc)
        return s if isinstance(s, dict) else {}
    return _by_hand(doc, "study")


def entry_of(doc):
    """The claimset's entry (spec v0.47 §3.1): the format's `entry_of`, or else read by hand. {} when it has none."""
    f = _given()
    if f is not None and hasattr(f, "entry_of"):
        e = f.entry_of(doc)
        return e if isinstance(e, dict) else {}
    return _by_hand(doc, "entry")
