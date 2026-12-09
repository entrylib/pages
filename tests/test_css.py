"""The site's stylesheet."""
import re
import unittest

import entrylib_pages
from entrylib_pages import page_css


class Tokens(unittest.TestCase):
    def test_every_token_used_is_defined(self):
        """A colour token that is not defined falls back, the same in both themes: the home page's claim chips were
        white in the dark theme, for `var(--bg, #fff)` where the site's background is `--ground`."""
        css = entrylib_pages.static("site.css")
        css = css.decode() if isinstance(css, bytes) else css
        own = " ".join(v for v in vars(page_css).values() if isinstance(v, str))
        defined = set(re.findall(r"(--[\w-]+)\s*:", css + own))
        self.assertEqual(set(re.findall(r"var\((--[\w-]+)", css)) - defined, set())


if __name__ == "__main__":
    unittest.main()
