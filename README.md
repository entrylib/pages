# EntryLib pages

[![PyPI version](https://img.shields.io/pypi/v/entrylib-pages)](https://pypi.org/project/entrylib-pages/)
[![Tests](https://github.com/entrylib/pages/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/entrylib/pages/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/entrylib-pages)](https://pypistats.org/packages/entrylib-pages)
[![License](https://img.shields.io/github/license/entrylib/pages)](https://github.com/entrylib/pages/blob/main/LICENSE)
[![Python versions](https://img.shields.io/pypi/pyversions/entrylib-pages)](https://pypi.org/project/entrylib-pages/)

How [EntryLib](https://entrylib.org) shows the [claimsets](https://github.com/entrylib/claimset) it publishes: the
page of a research entry, as entrylib.org draws it. A claimset is the open format a study is written in; once it passes
validation and its guarantor confirms it, EntryLib publishes it as an entry. The portal
(https://github.com/entrylib/portal) draws its pages with this package, and `claimset preview` draws the same page on
the author's machine before a claimset is submitted, so that what the author sees is what will be published.

## What it draws

- **The write-up**: the claims in reading order under the claimset's sections, each with its evidence, proof or
  figures, the terms it uses, the assumptions it rests on and the claims of other entries it rests on.
- **The record**: every object of the claimset by kind (claims, evidence, definitions, assumptions, limitations,
  the claims and definitions it cites from other entries, references, artefacts), to check what the entry rests on.
- **The panel and the contents**: the Support score and its parts when they are given (the scores are computed by
  [EntryLib's rubric](https://github.com/entrylib/rubric), not here), the claims by kind, conflicts of interest, and
  the sections of the page.

The format, its validation and the plain-text reading view for models belong to the `claimset` package, which
depends on this one; this package is EntryLib's presentation of it, with the site's stylesheet and script, and imports
no claimset code. What a page needs of the format (how values are written, the verifiability the platform computes,
subfield names, a file's study and entry) is given by the caller as one object, `claimset.pages.FORMAT`
([format.py](https://github.com/entrylib/pages/blob/main/src/entrylib_pages/format.py) describes it).

## Install

```bash
pip install entrylib-pages
```

It needs Python 3.10 or later and nothing else; `pip install claimset` installs it too. In Python, import it as
`entrylib_pages`.

## Use

Before submitting a claimset, see it as EntryLib will show it, with the
[claimset](https://pypi.org/project/claimset/) command-line tool:

```bash
claimset preview study.claimset.json      # the write-up and the record, written beside the file, and opened
claimset preview study.zip --no-open      # a submission package: unpacked beside it, so its figures show
```

From Python:

```python
import json
import entrylib_pages
from claimset.pages import FORMAT                          # what a page needs of the claimset format

doc = json.load(open("study.claimset.json"))
html = entrylib_pages.preview_page(doc, fmt=FORMAT)                  # both views in one file, with a switch
html = entrylib_pages.preview_html(doc, fmt=FORMAT)                  # the write-up, as one self-contained page
html = entrylib_pages.preview_html(doc, fmt=FORMAT, view="record")   # the record
```

- `entrylib_pages.preview_html(doc, fmt=None, scores=None, view="write-up", note="", writeup_href=…, record_href=…,
  file_url=…, cited=None)`: the page of one view (`view` "write-up" or "record"), with the site's stylesheets and script inlined. By default, figures the claimset names by
  relative path (`files/figures/a.png`) are shown from beside the page, so write it in the folder that holds the
  claimset and its files; figures already published on EntryLib are shown from there. `file_url(artefact)` gives a
  figure's address instead (a URL or a `data:` URI, to embed it; None leaves it out). `scores`: the rubric's, if the
  caller has them. `cited`: what the caller knows of the entries the claimset cites claims and definitions from
  (claimset v0.48, `cited_claims` and `cited_definitions`), by target: `{"entrylib:2026.000013@v6#C4": {"latest": 7}}`
  when a later version of that entry is published, `{"status": "retracted"}` when it is retracted; the page then marks
  the cited claim "· v7 published" or "· retracted". Without it nothing is marked. The portal passes the same to
  `entry_page.render`, `entry_page._writeup_body`, `entry_page.preview_main`, `writeup.render` and
  `writeup.claim_block`.
- `entrylib_pages.preview_page(doc, fmt=None, scores=None, note="", file_url=…, cited=None)`: one file holding the write-up and
  the record, each drawn by `preview_html` in a frame of its own, with the switch at the top of each showing the other;
  its address keeps the view (`#write-up`, `#record`, `#record:E13`). Figures `file_url` gives as `data:` URIs are written once per
  view (`claimset preview` draws with it).
- `entrylib_pages.use(fmt)`: the format every page of the process is drawn with (the portal calls it once); `fmt`
  given to `preview_html` overrides it.
- `entrylib_pages.stylesheet()`: the page view's stylesheet (`claimset.css`).
- `entrylib_pages.__version__`: the version of the pages.

## Changing the pages

A change here changes entrylib.org's pages: it is designed in the portal's design document first
(https://github.com/entrylib/portal/blob/main/docs/design-v1.md, §7) and checked with the portal's tests
([AGENTS.md](https://github.com/entrylib/pages/blob/main/AGENTS.md)). A release raises `version` in `pyproject.toml`
and `__version__` in `src/entrylib_pages/__init__.py`; the `build` workflow drafts it on GitHub, and publishing the
draft uploads it to PyPI (`release`).

## Licence

Apache 2.0.
