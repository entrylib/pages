"""EntryLib's pages for a claimset: an entry's write-up and its record, as entrylib.org shows them.

The claimset format (the `claimset` package) defines what a claimset says; this package is how EntryLib shows it once
it is an entry. The portal draws its pages with it, and `claimset preview` draws the same page on the author's machine
before submitting, so that what the author sees is what will be published.

    preview_page(doc, fmt=…, scores=None, cited=None, …)  -> one self-contained HTML file: both views, with a switch
    preview_html(doc, fmt=…, scores=None, view="write-up", cited=None, …) -> a self-contained HTML page of one view
    use(fmt)                                         -> the claimset format every page of this process is drawn with
    derived(doc)                                     -> the claimset as the pages read it (format.derived), for a
                                                        caller that draws several parts of one page from it
    stylesheet()                                     -> the page view's stylesheet (claimset.css)
    VIEWS                                            -> the views of an entry's page: "write-up", "record"

It imports nothing but the standard library. What a page needs of the claimset format (how values are written, the
verifiability the platform computes, subfield names, a file's study and entry, and the values a file of v0.48 or later
writes once, where earlier files wrote them) is given by the caller: `claimset.pages.FORMAT`, see entrylib_pages.format.
Every page reads the claimset through `derived(doc)` (entrylib_pages.format), once per drawing.
"""

import html as _html
import json
import re
from importlib import resources

from . import entry_page, page
from .entry_page import VIEWS
from .format import FormatError, derived, study_of, use, using

__all__ = ["VIEWS", "FormatError", "derived", "file_url", "preview_html", "preview_page", "stylesheet", "use"]
__version__ = "0.12.0"

#: EntryLib's address: figures already published there (a new version keeps them) are shown from it.
SITE = "https://entrylib.org"
IMAGE = re.compile(r"\.(png|jpe?g|gif|webp|svg)$", re.I)

#: A page on its own: no site header above it, so nothing sticks below one.
ALONE = ":root { --head: 0px; }"

BAR = ('<p class="preview-bar-text"><strong>Preview, not submitted.</strong> <span class="preview-more">This is how '
       'EntryLib will show this claimset once it is published as a research entry. Nothing has been sent anywhere.</span></p>')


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


def preview_html(doc, fmt=None, scores=None, view="write-up", note="", writeup_href="?view=write-up",
                 record_href="?view=record", file_url=file_url, cited=None):
    """The claimset `doc` as EntryLib will show it, as one HTML document: its write-up (`view` "write-up") or its
    record ("record"), with the site's stylesheets and script inlined; `writeup_href` and `record_href` are the two
    views' addresses
    (two files, when the page is opened from disk). Figures the package holds are shown by their relative
    paths, so the page is written in the folder that holds the claimset and its files. `scores`: the rubric's, if
    the caller has them (`claimset score`); without them the panel shows "–". `note`: HTML under the bar. `fmt`: the
    claimset format to draw with (`claimset.pages.FORMAT`), unless `use` gave one. `file_url`: where a figure is
    shown from, given its artefact (a URL, a `data:` URI, or None to leave it out); by default by its relative path.
    `cited`: what the caller knows of the entries the claimset cites claims and definitions from (claimset v0.48), by
    target: {"entrylib:2026.000013@v6#C4": {"latest": 7}} when a later version of that entry is published,
    {"status": "retracted"} (or "removed"); the page then marks the cited item ("· v7 published", "· retracted").
    Links to EntryLib's pages (an identifier, a cited claim) go to the site, since the page is opened from disk."""
    with using(fmt):
        doc = derived(doc)                              # once: what follows reads it as given (format.derived)
        main = entry_page.preview_main(doc, base_url=SITE, bar=BAR, statement=note, scores=scores, view=view,
                                       writeup_href=writeup_href, record_href=record_href, file_url=file_url,
                                       cited=cited)
        main = main.replace('href="/p/', f'href="{SITE}/p/')
        title = page.esc(study_of(doc).get("title") or "Preview")
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<meta name=\"robots\" content=\"noindex\"><title>Preview: {title}</title>"
            f"<style>{static('site.css')}\n{stylesheet()}\n{ALONE}</style></head>"
            f"<body id=\"top\"><main id=\"content\"><div class=\"wrap\">{main}</div></main>"
            f"<script>{static('page.js')}</script></body></html>\n")


# ---------- both views in one file ----------

#: An embedded figure, wherever a page names it: an image's source, a figure's link, a set's member (data-src).
_DATA_ATTR = re.compile(r'(?<![\w-])(src|data-src|href)="(data:[^"]*)"')
_FILL = ("<script>(function(){var F=%s;['src','data-src','href'].forEach(function(a){"
         "document.querySelectorAll('[data-embedded-'+a+']').forEach(function(e){"
         "var v=F[e.getAttribute('data-embedded-'+a)];if(v)e.setAttribute(a,v);});});})();</script>")


#: In each view: a link to the other view (the switch, or "in the record" links) asks the file to show it; a link
#: that opens a set of figures (data-gallery) opens the set, as on the site.
_TO_OTHER = ("<script>document.addEventListener('click',function(e){var a=e.target.closest('a[href^=\"#to-\"]:not([data-gallery])');"
             "if(!a||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();e.stopPropagation();"
             "parent.postMessage({entrylibPreview:a.getAttribute('href').slice(4)},'*');},true);"
             "addEventListener('message',function(e){var id=e.data&&e.data.entrylibGo;"
             "if(typeof id==='string'&&id)location.hash=id;});</script>")

#: The file: shows one view, switches on a view's request, and keeps the view (and target) in its address.
_SWITCH = ("<script>(function(){var f={'write-up':document.getElementById('write-up'),"
           "record:document.getElementById('record')};"
           "function show(v,id){if(!f[v])return;f['write-up'].hidden=v!=='write-up';f.record.hidden=v!=='record';"
           "if(id){var go=function(){f[v].contentWindow.postMessage({entrylibGo:id},'*');};"
           "if(f[v].dataset.ready)go();else f[v].addEventListener('load',go,{once:true});}"
           "history.replaceState(null,'','#'+v+(id?':'+id:''));}"
           "f['write-up'].addEventListener('load',function(){f['write-up'].dataset.ready=1;});"
           "f.record.addEventListener('load',function(){f.record.dataset.ready=1;});"
           "addEventListener('message',function(e){var d=e.data&&e.data.entrylibPreview;if(typeof d!=='string')return;"
           "var i=d.indexOf('#');show(i<0?d:d.slice(0,i),i<0?'':decodeURIComponent(d.slice(i+1)));});"
           "var h=location.hash.slice(1),i=h.indexOf(':');show(i<0?(h||'write-up'):h.slice(0,i),i<0?'':h.slice(i+1));"
           "})();</script>")


def _once(html):
    """Each figure given as a `data:` URI written once: the page holds them in one table, and every image, figure link
    and member of a set of figures that shows one takes it from there by a line of script."""
    seen = {}

    def name(m):
        key = seen.setdefault(m.group(2), f"f{len(seen) + 1}")
        return f'data-embedded-{m.group(1)}="{key}"'
    html = _DATA_ATTR.sub(name, html)
    if not seen:
        return html
    table = json.dumps({k: v for v, k in seen.items()}).replace("</", "<\\/")
    return html.replace("</body>", (_FILL % table) + "</body>", 1)


def preview_page(doc, fmt=None, scores=None, note="", file_url=file_url, cited=None):
    """The claimset `doc` as EntryLib will show it, as one HTML file: its write-up and its record, each drawn as
    `preview_html` draws it (with its own stylesheet and script, in a frame of its own), and the switch at the top of
    each view showing the other. The file's address keeps the view shown (`#record`, `#record:E13`). Figures that
    `file_url` gives as `data:` URIs are written once per view, so the file is whole: it shows them wherever it is
    opened. `cited`: as for `preview_html`."""
    with using(fmt):
        doc = derived(doc)                              # once for both views (format.derived)
    views = {}
    for view in VIEWS:
        one = _once(preview_html(doc, fmt=fmt, scores=scores, view=view, note=note, writeup_href="#to-write-up",
                                 record_href="#to-record", file_url=file_url, cited=cited))
        views[view] = one.replace("</body>", _TO_OTHER + "</body>", 1)
    with using(fmt):
        title = page.esc(study_of(doc).get("title") or "Preview")
    frames = "".join(f'<iframe id="{v}" title="{v.capitalize()}" srcdoc="{_html.escape(h, quote=True)}"'
                     f'{" hidden" if v == "record" else ""}></iframe>' for v, h in views.items())
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<meta name=\"robots\" content=\"noindex\"><title>Preview: {title}</title>"
            "<style>html,body{margin:0;height:100%;background:#fff}iframe{display:block;border:0;width:100%;"
            "height:100%}iframe[hidden]{display:none}</style></head>"
            f"<body>{frames}{_SWITCH}</body></html>\n")
