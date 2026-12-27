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

both for a file of any version: a file of v0.46 or earlier has one `paper` object, which they split; and, optionally
(a format of claimset < 0.48 lacks it, and the page then reads the file as it is written):

    with_derived_values(doc) -> dict    a copy of the claimset in which every value a file of v0.48 or later writes
                  once, or not at all because other fields determine it, is also where files before v0.48 wrote it
                  (a test's `verdict`, an evidence object's `preregistered`, the corrections of the source in
                  `converted_from.corrections` or `published_as.corrections`, an observation's unit, a claim's role,
                  planning and limitations, the exploration's counts); a file of an earlier version, copied as it is

and, optionally (a format of claimset < 0.60 lacks it; a claim's `planning` is then read as the file writes it):

    planning_words(doc, claim) -> str or None    a claim's planning as the reading view writes it, for a file of any
                  version: `exploratory`, or `confirmatory`, followed by `estimate` when its plan fixed an estimate
                  and not a test, and by `with deviations` when a deviation affects it. A file of v0.60 writes only
                  `confirmatory` or `exploratory` in `planning` (claimset §3.3.3), so the tags *Measurement* and
                  *Deviations* are read from these words (`derived`, below)

and, optionally (a format of claimset < 0.51 lacks them; a table then has no columns that hold parts):

    column_parts(table) -> {column index: (index of its value column or None, field)}   the columns of a table that
                  hold a part of an observation (claimset §3.4, `field`, from v0.51: an interval's bound, `n`, an
                  uncertainty), each with the column whose value it is a part of
    part(field, value column) -> str    such a column's part in words, as the reading view writes it: `95% confidence
                  interval, lower`, `n`, `se`

and, optionally (a format of claimset < 0.51 lacks it; the page then reads the claim's review block as written):

    contested_by(doc, claim) -> [{reference, note, locator, extracts}]   the works that oppose a claim (the review
                  extension's `contested_by`; `locator` and `extracts`, its quoted passages, from review 0.3)

The page code reads files as v0.47 wrote them, so every drawing reads the claimset through `derived` (below): once per
drawing, since each entry point passes its result on, and that result is never derived again. A caller that draws
several parts of one page (the portal: `entry_page.render`, `_writeup_body`, `not_claimed`) may pass `derived(doc)` to
each, so that it is derived once. The verifiability the platform computes is computed from the file as given. A claim
bundle (`claimset.claim.claim_bundle`, which carries the derived values) is drawn as it is.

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
    return current().verifiability(getattr(doc, "source", doc))     # the file as given, not the derived copy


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


# ---------- the parts of an observation in a table's columns ----------

def column_parts(t):
    """{index of a column holding a part of an observation: (index of its value column or None, field)} (claimset
    §3.4, from v0.51): the format's `column_parts`, or {} when it lacks one (claimset < 0.51, whose tables hold no
    parts)."""
    f = _given()
    fn = getattr(f, "column_parts", None) if f is not None else None
    if not callable(fn) or not isinstance(t, dict):
        return {}
    out = fn(t)
    return out if isinstance(out, dict) else {}


def part(field, value_column):
    """A part column's part in words: the format's `part`, or the field as written."""
    f = _given()
    fn = getattr(f, "part", None) if f is not None else None
    return fn(field, value_column) if callable(fn) else str(field)


# ---------- the works that oppose a claim ----------

def contested_by(doc, c):
    """The works that state the opposite of a claim or qualify it (the review extension's `contested_by`: [{reference,
    note, locator, extracts}], `locator` and `extracts` from review 0.3): the format's `contested_by`, or the claim's
    block as written when it lacks one (claimset < 0.51). Only entries that are objects; [] when there are none."""
    f = _given()
    fn = getattr(f, "contested_by", None) if f is not None else None
    if callable(fn):
        out = fn(doc, c)
    else:
        ext = c.get("ext") if isinstance(c, dict) else None
        review = ext.get("review") if isinstance(ext, dict) else None
        out = review.get("contested_by") if isinstance(review, dict) else None
    return [x for x in out if isinstance(x, dict)] if isinstance(out, list) else []


# ---------- the values a file of v0.48 or later writes once ----------

class Derived(dict):
    """A claimset as a page reads it: the format's `with_derived_values` of `source`, the file as given. A page never
    derives it again."""
    __slots__ = ("source",)


def derived(doc):
    """The claimset `doc` as the page code reads it (spec v0.48 §2.2, *Derived values*): the format's
    `with_derived_values(doc)`, in which each value a file of v0.48 or later writes once is also where files before
    v0.48 wrote it. `doc` itself when it is already that (a `Derived`), when it is a claim bundle (`bundle_of`, spec
    §2.3: the claimset package makes it from the derived file, and the values derived again from the bundle alone,
    without the rest of the file, would differ: a principal claim's role, the corrections), when the format given lacks
    `with_derived_values` (claimset < 0.48: the file is read as written) or when no format is given yet."""
    if isinstance(doc, Derived) or not isinstance(doc, dict) or "bundle_of" in doc:
        return doc
    f = _given()
    derive = getattr(f, "with_derived_values", None) if f is not None else None
    if not callable(derive):
        return doc
    out = derive(doc)
    if not isinstance(out, dict):
        return doc
    _plannings(out, f)
    shown = Derived(out)
    shown.source = doc
    return shown


def _plannings(doc, f):
    """Write each confirmatory claim's `planning` in the four values the page's tags are chosen by (`page.tag_of`):
    `planned_estimate` for a planned estimate and `confirmatory_with_deviations` for a test a deviation affects,
    from the format's `planning_words`. A file of v0.51 or earlier writes those values itself; a file of v0.60 writes
    `confirmatory` for all three (claimset §3.3.3). Nothing is changed when the format lacks `planning_words`."""
    words_of = getattr(f, "planning_words", None)
    if not callable(words_of):
        return
    for c in doc.get("claims") or []:
        if not isinstance(c, dict) or c.get("planning") != "confirmatory":
            continue
        words = words_of(doc, c)
        if not isinstance(words, str):
            continue
        if " estimate" in words:
            c["planning"] = "planned_estimate"
        elif "with deviations" in words:
            c["planning"] = "confirmatory_with_deviations"


def replaced(doc, key, value):
    """A copy of `doc`'s top level with `key` set to `value`, read as `doc` is (derived or not). `doc` is unchanged."""
    out = Derived(doc) if isinstance(doc, Derived) else dict(doc)
    if isinstance(doc, Derived):
        out.source = doc.source
    out[key] = value
    return out
