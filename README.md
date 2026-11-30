# EntryLib pages

How [EntryLib](https://entrylib.org) shows a [claimset](https://github.com/entrylib/claimset): the paper view and the
record of a paper, as entrylib.org draws them. The portal (https://github.com/entrylib/portal) draws its pages with this
package, and `claimset preview` draws the same page on the author's machine before a claimset is submitted, so that
what the author sees is what will be published.

The claimset format, its validation and the plain-text reading view for models belong to the `claimset` package; this
package is EntryLib's own presentation of it.

## Install

```bash
pip install entrylib-pages
```

Python 3.10 or later; it needs only the `claimset` package. Import it as `entrylib_pages`.

## Use

With the claimset tool:

```bash
claimset preview paper.claimset.json      # writes the paper view and the record beside the file, and opens them
```

From Python:

```python
import json
import entrylib_pages

doc = json.load(open("paper.claimset.json"))
html = entrylib_pages.preview_html(doc)                 # the paper view, as one self-contained HTML document
html = entrylib_pages.preview_html(doc, view="record")  # the record
```

Figures the claimset names by relative path (`files/figures/a.png`) are shown from beside the page, so write the page
in the folder that holds the claimset and its files.

## Licence

Apache 2.0.
