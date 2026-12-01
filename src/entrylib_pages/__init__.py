"""EntryLib's pages for a claimset: the paper view and the record, as entrylib.org shows them.

The claimset format (the `claimset` package) defines what a paper says; this package is how EntryLib shows it. The
portal draws its pages with it, and `claimset preview` draws the same page on the author's machine before
submitting, so that what the author sees is what will be published.

    preview_html(doc, fmt=…, scores=None, view="paper", …) -> a self-contained HTML page of the claimset as it will look
    use(fmt)                                         -> the claimset format every page of this process is drawn with
    stylesheet()                                     -> the page view's stylesheet (claimset.css)

It imports nothing but the standard library. What a page needs of the claimset format (how values are written, the
verifiability the platform computes, subfield names) is given by the caller: `claimset.pages.FORMAT`, see
entrylib_pages.format.
"""

import re
from importlib import resources

from . import page, paper_page
from .format import FormatError, use

__all__ = ["FormatError", "file_url", "preview_html", "stylesheet", "use"]
__version__ = "0.3.0"

#: EntryLib's address: figures already published there (a new version keeps them) are shown from it.
SITE = "https://entrylib.org"
IMAGE = re.compile(r"\.(png|jpe?g|gif|webp|svg)$", re.I)

#: A page on its own: no site header above it, so nothing sticks below one.
ALONE = ":root { --head: 0px; }"

BAR = ('<p class="preview-bar-text"><strong>Preview, not submitted.</strong> <span class="preview-more">This is how '
       'EntryLib will show this paper once published. Nothing has been sent anywhere.</span></p>')


def static(name):
    """The text of one of the site's assets this package carries: site.css, page.js."""
    return (resources.files(__package__) / "static" / name).read_text(encoding="utf-8")


def stylesheet():
    return page.stylesheet()


def file_url(a):
    """Where a preview shows a figure from: a file of the package by its relative path (beside the page), or one
    already published on EntryLib from there."""
    uri = a.get("uri")
    if not isinstance(uri, str) or not IMAGE.search(uri.split("?")[0]):
        return None
    if uri.startswith(SITE + "/p/"):
        return uri
    if "://" in uri or uri.startswith(("/", "\\")) or ".." in uri.split("/"):
        return None
    return uri


def preview_html(doc, fmt=None, scores=None, view="paper", note="", paper_href="?view=paper",
                 record_href="?view=record", file_url=file_url):
    """The claimset `doc` as EntryLib will show it, as one HTML document: its paper view (`view` "paper") or its record
    ("record"), with the site's stylesheets and script inlined; `paper_href` and `record_href` are the two views' addresses
    (two files, when the page is opened from disk). Figures the package holds are shown by their relative
    paths, so the page is written in the folder that holds the claimset and its files. `scores`: the rubric's, if
    the caller has them (`claimset score`); without them the panel shows "–". `note`: HTML under the bar. `fmt`: the
    claimset format to draw with (`claimset.pages.FORMAT`), unless `use` gave one. `file_url`: where a figure is
    shown from, given its artefact (a URL, a `data:` URI, or None to leave it out); by default by its relative path."""
    from .format import using
    with using(fmt):
        main = paper_page.preview_main(doc, base_url=SITE, bar=BAR, statement=note, scores=scores, view=view,
                                       paper_href=paper_href, record_href=record_href, file_url=file_url)
    title = page.esc((doc.get("paper") or {}).get("title") or "Preview")
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<meta name=\"robots\" content=\"noindex\"><title>Preview: {title}</title>"
            f"<style>{static('site.css')}\n{stylesheet()}\n{ALONE}</style></head>"
            f"<body id=\"top\"><main id=\"content\"><div class=\"wrap\">{main}</div></main>"
            f"<script>{static('page.js')}</script></body></html>\n")
