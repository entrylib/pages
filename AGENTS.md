# Working on this repository

- This package is how EntryLib shows a claimset: the write-up, the record and the site's stylesheet and script that
  they use. The portal (github.com/entrylib/portal) and `claimset preview` both draw pages with it; a change here
  changes entrylib.org's pages. Its design is the portal's (`docs/design-v1.md`, §7): change it there first.
- The claimset format's rules (how values are written, validation, verifiability, subfield names) belong to the
  `claimset` package, which depends on this one: never import it here, and never reimplement it. What a page needs of
  the format is given by the caller as one object (`claimset.pages.FORMAT`; its interface is `format.py`).
- The version tracks the changes. Every pull request that changes the package (its Python, its stylesheet or its script) raises it, in `pyproject.toml` and in `src/entrylib_pages/__init__.py` (`__version__`), which stay equal: the minor number for a change in what a page shows, the patch number for a fix. Raise it from the version on `main` when you open the pull request, and again if another pull request raised it first. A change to text alone (README, this file) or to tests alone does not.
- Only the standard library; Python 3.10+. The tests draw with a stand-in format, so they need nothing else.
- Before committing a change to Python code, run `python3 -m unittest discover -s tests`, and the portal's tests with
  this checkout installed.

## Pull requests

- Keep the description short: a bulleted list of what was done, each item one or two sentences. No other sections.
- Pull requests are reviewed and merged by a maintainer, never by the author's agent.
