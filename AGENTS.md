# Working on this repository

- This package is how EntryLib shows a claimset: the paper view, the record and the site's stylesheet and script that
  they use. The portal (github.com/entrylib/portal) and `claimset preview` both draw pages with it; a change here
  changes entrylib.org's pages. Its design is the portal's (`docs/design-v1.md`, §7): change it there first.
- The claimset format's rules (validation, the reading view for models, verifiability) belong to the `claimset`
  package: call it, never reimplement it here.
- Only the standard library and `claimset`; Python 3.10+.
- Before committing a change to Python code, run `python3 -m unittest discover -s tests`, and the portal's tests with
  this checkout installed.

## Pull requests

- Keep the description short: a bulleted list of what was done, each item one or two sentences. No other sections.
- Pull requests are reviewed and merged by a maintainer, never by the author's agent.
