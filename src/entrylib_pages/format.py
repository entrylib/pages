"""What a page takes from the claimset format, given by the caller: this package imports no claimset code.

A page writes values (numbers, intervals, uncertainties, statistics) exactly as the claimset's reading view for models
does, shows the verifiability the platform computes for a claim whose file does not carry it (a paper not yet
published), and names a paper's subfield. Those are the format's: the `claimset` package defines them, and gives them
to a page as one object, `claimset.pages.FORMAT`. Whoever draws a page passes that object:

    entrylib_pages.use(claimset.pages.FORMAT)               # once, for a process that draws many pages (the portal)
    entrylib_pages.preview_html(doc, fmt=claimset.pages.FORMAT)  # for one page (`claimset preview`)

The object has these attributes (any object with them will do, a test's stand-in included):

    number, interval, uncertainty, value, statistic, statistic_note   the reading view's value writers
    DIGITS        the context variable the writers read for the site's rounding (a callable, or None)
    verifiability(doc) -> {claim id: verifiability}   what the platform computes where the file lacks it
    subfield_name(subfield id) -> name or None          an OpenAlex subfield's name (`openalex:subfields/1803`)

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
