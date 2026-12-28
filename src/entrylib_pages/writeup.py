"""The write-up of a claimset (design §7.4, *Write-up*): the same file as the record page, set out as a text to read.

The record page lists a claimset's objects by kind: definitions, claims, evidence. A reader who wants the argument
reads the write-up: the claims in the claimset's order (a proved claim after the claims its proof uses), each with the
terms it is the first to use, its name, its plain summary, its statement, and under the statement what supports it
(the proof in steps, or the figures and the rows it cites); beside
a claim, the other claims of the claimset that bear on it, with the observations their relation names. What the record
holds of a claim besides (its plan, its checks, its score) is one click away, and everything else is on the record
page, which the view links to.

    render(doc, record, file_url=None, ref_text=None, number=None, scores=None, claim_url=None, cited=None)
        -> {"sections": [(id, title, count, html)], "extra": html}

Nothing here decides what a field means: the view reads the fields the claimset format defines (`name`, `summary`,
`symbol`, a relation's `results`, a figure's `shows`), and a file without them is shown without them. Everything
taken from the file is escaped.
"""

import re

from .format import DIGITS, derived, study_of

from . import page as pageview
from . import score_html
from . import text as textview
from .page import esc

#: A formula, a term mark, code or an EntryLib identifier: claim IDs inside them are left alone (the C4 of
#: entrylib:2026.000013@v6#C4 is another entry's).
SEGMENT = re.compile(r"\$\$.+?\$\$|\$[^$\s][^$]*?\$|\\\(.+?\\\)|\[\[[^\]]+\]\]|`[^`]+`|"
                     + pageview.GLOBAL_ID.pattern, re.S)
CLAIM_REF = re.compile(r"\bC\d+\b")
COLUMN = re.compile(r"c[1-9]\d*")                         # a column of a table, in a reference (claimset v0.51)
#: The mark of a statement's part, (a), (b), … (claimset §8 rule 11).
PART = re.compile(r"(?:(?<=[\s:;.])|^)\(([a-h])\)\s")
#: How a claim's support was named in its heading until pages 0.12, the first of its kinds that is listed here. The
#: heading no longer names it (design §7.4, *Tags*: level 1 says what the claim rests on); kept for callers of 0.11.
SUPPORT_WORDS = (("formal_proof", "proved"), ("empirical_quant", "evidence"), ("empirical_qual", "evidence"),
                 ("empirical_obs", "evidence"), ("simulation", "simulation"), ("demonstration", "demonstration"),
                 ("argument", "argued"), ("cited", "from earlier work"), ("consensus", "established knowledge"),
                 ("expert_judgement", "judgement"))
#: The heading of the claims that a claimset with sections places in none of them.
OTHER_CLAIMS = "Other claims"

#: What the write-up calls a claim that exists to check the claimset's other claims by computation: one with
#: computed support, not a principal claim, whose relations to claims of the claimset are all `supports` (design §7.4).
NUMERICAL_CHECK = "Numerical check"
COMPUTED = {"simulation", "empirical_quant"}

#: A relation to another claim of the claimset, read from that claim's side.
INCOMING = {"supports": "Supported by", "qualifies": "Qualified by", "explains": "Explained by",
            "contradicts": "Contradicted by", "refines": "Refined by",
            "disputes_evidence": "Its evidence is disputed by"}
RELATION = {"supports": "Supports", "contradicts": "Contradicts", "extends": "Extends", "refines": "Refines",
            "replicates": "Repeats", "fails_to_replicate": "Does not repeat", "supersedes": "Supersedes",
            "addresses": "Answers", "explains": "Explains", "qualifies": "Qualifies",
            "disputes_evidence": "Disputes the evidence of"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
#: The most figures shown under a claim; the rest open in the viewer.
SHOWN_FIGURES = 4


def _dicts(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


def _strs(x):
    return [y for y in x if isinstance(y, str)] if isinstance(x, list) else []


def _number_of(cid):
    m = re.search(r"\d+", cid)
    return int(m.group(0)) if m else 0


def _day(ts):
    try:
        y, m, d = str(ts)[:10].split("-")
        return f"{int(d)} {MONTHS[int(m) - 1]} {y}"
    except (ValueError, IndexError):
        return esc(str(ts))


#: The mark of a claim or a term the authors chose as one of the claimset's highlights (spec §3.1): one word for both
#: (design §7.4, *Tags*); pageview.key_tag draws it.
KEY_CLAIM = KEY_TERM = pageview.KEY
#: The length at which an evidence's title, without a name, cuts the first sentence of its description.
EVIDENCE_TITLE = 90


def cites(cited, shown):
    """Whether a support entry that names the observation `cited` cites a figure that `shows` the observation `shown`
    (design §7.4, *Figures*): the figure lists the same reference (a result, a row, a table, the evidence object, a
    data file); or the entry names a whole table, or a data file, and the figure lists rows of it."""
    if shown == cited:
        return True
    if cited.count(".") == 1:                                    # a table (a result has no rows: never matches)
        return shown.startswith(cited + ".")
    return "." not in cited and shown.startswith(cited + "#")   # a data file, by its rows (A8#row=3-5)


class _View:
    def __init__(self, doc, record, P, scores, claim_url=None):
        # `doc` as P reads it: with the values a file of v0.48 or later writes once (format.derived)
        self.doc, self.record, self.P, self.claim_url = P.doc, record, P, claim_url
        self.claims = {c["id"]: c for c in P.claims}
        self.evidence = {e["id"]: e for e in P.evidence}
        self.defs = {d["id"]: d for d in P.defs}
        self.arts = {a["id"]: a for a in P.artefacts}
        self.refs = {b["id"]: b for b in P.refs}
        self.warrants = {w["id"]: w for w in P.warrants}
        self.cited_terms = P.cited_terms                    # cited definitions, by their markers' key (claimset v0.48)
        self.people = {c["id"]: c for c in _dicts(doc.get("contributors")) if isinstance(c.get("id"), str)}
        self.all_scores = scores
        self.scores = (scores or {}).get("claims") if isinstance(scores, dict) else None
        self.shown = [cid for cid in self.order() if not P.is_assumption(self.claims[cid])]
        # the sections the claimset is read in (claimset §3.1): theirs is then the order, and what they leave out
        # follows under a heading of its own
        self.parts = self.sections()
        if self.parts:
            self.shown = [cid for _t, cids in self.parts for cid in cids]
        self.assumed = [c["id"] for c in P.claims if P.is_assumption(c)]
        # what the page has shown so far: {a table, or a part of one: its anchor}; {a figure's ID: its anchor}
        self.galleries, self.panels, self.tables_shown, self.figures_shown = {}, [], {}, {}
        # what the authors chose as the claimset's highlights (spec §3.1): marked where it stands, not listed apart
        self.key = set(_strs(study_of(doc).get("highlights")))
        self.introduced = []                                # the definitions shown so far, each before its first use
        # what bears on a claim from the claimset's other claims: {target: [(claim, relation)]}
        self.incoming = {}
        for c in P.claims:
            for r in _dicts(c.get("relations")):
                if r.get("id_type") == "local" and r.get("target") in self.claims and r["target"] != c["id"]:
                    self.incoming.setdefault(r["target"], []).append((c, r))

    # ---------- order ----------
    def proof(self, c):
        """The evidence that holds a claim's proof in steps, or None."""
        for sp in _dicts(c.get("support")):
            e = self.evidence.get(sp.get("evidence")) if isinstance(sp.get("evidence"), str) else None
            if sp.get("kind") == "formal_proof" and e is not None and _dicts(e.get("steps")):
                return e
        return None

    def needs(self, c):
        """The claims a proved claim comes after: those it depends on and those its proof uses. A claim without a
        proof keeps its place: a finding stands before the checks it rests on, as its authors numbered them."""
        e = self.proof(c)
        if e is None:
            return []
        out = _strs(c.get("depends_on"))
        for st in _dicts(e.get("steps")):
            out += [b for b in _strs(st.get("by")) if b in self.claims]
        return sorted({x for x in out if x in self.claims and x != c["id"]}, key=_number_of)

    def order(self):
        """Reading order: the claimset's own, by ID, except that a proved claim comes after the claims its proof
        needs."""
        done, seen = [], set()

        def visit(cid):
            if cid in seen:
                return
            seen.add(cid)
            for n in self.needs(self.claims[cid]):
                visit(n)
            done.append(cid)
        for cid in sorted(self.claims, key=_number_of):
            visit(cid)
        return done

    def sections(self):
        """[(title, [claim IDs])] from `study.sections`: the claims of each that the page shows (a claim once, no
        assumption), then the claims no section holds, under OTHER_CLAIMS. [] for a claimset without sections."""
        given = study_of(self.doc).get("sections")
        out, placed = [], set()
        for sec in given if isinstance(given, list) else []:
            if not isinstance(sec, dict) or not isinstance(sec.get("title"), str) or not sec["title"].strip():
                continue
            cids = [c for c in _strs(sec.get("claims")) if c in self.shown and c not in placed]
            cids = list(dict.fromkeys(cids))
            if cids:
                placed.update(cids)
                out.append((" ".join(sec["title"].split()), cids))
        left = [c for c in self.shown if c not in placed]
        if out and left:
            out.append((OTHER_CLAIMS, left))
        return out

    # ---------- text ----------
    def name(self, cid):
        n = self.claims.get(cid, {}).get("name")
        return " ".join(n.split()) if isinstance(n, str) and n.strip() else ""

    def xref(self, cid, cap=True, bare=False):
        shown = cid if bare else ("Claim " if cap else "claim ") + cid
        title = f' title="{esc(textview.readable(self.name(cid)))}"' if self.name(cid) else ""
        return f'<a class="pv-xref" href="#{esc(cid)}"{title}>{esc(shown)}</a>'

    def step(self, s):
        """A proof step's statement: a formula written without $…$ as a formula (page.bare_formula), else as text."""
        return self.P.step(s) if pageview.bare_formula(s) else self.text(s)

    def text(self, s, foreign=None, this=None):
        """A text of the file as the record page writes it (terms, formulae, code), with each ID of a claim of this
        claimset as a link that names it: "claim C3". `foreign`: the ID, in this text, of a cited entry's claim;
        `this`: the claim the text stands under, written "this claim"."""
        if not isinstance(s, str):
            return esc(s)
        spans = [(m.start(), m.end()) for m in SEGMENT.finditer(s)]
        out, last = [], 0
        for m in CLAIM_REF.finditer(s):
            cid = m.group(0)
            if cid == foreign or cid not in self.claims or any(a <= m.start() < b for a, b in spans):
                continue
            before = s[:m.start()].rstrip()
            cap = not before or before[-1] in ".∎"
            if cid == this:
                out.append(s[last:m.start()] + ("This claim" if cap else "this claim"))
            else:
                out.append(s[last:m.start()] + f"\x00{cid}{'U' if cap else 'l'}\x00")
            last = m.end()
        out.append(s[last:])
        html = self.P.text("".join(out))
        return re.sub("\x00(C\\d+)([Ul])\x00", lambda m: self.xref(m.group(1), cap=m.group(2) == "U"), html)

    def statement(self, s):
        """A statement; its parts (a), (b), … as a list (claimset §8 rule 11)."""
        if not isinstance(s, str):
            return ""
        spans = [(m.start(), m.end()) for m in SEGMENT.finditer(s)]
        marks, want = [], "a"
        for m in PART.finditer(s):
            if m.group(1) == want and not any(a <= m.start() < b for a, b in spans):
                marks.append(m)
                want = chr(ord(want) + 1)
        if len(marks) < 2:
            return f'<p class="pv-statement">{self.text(s)}</p>'
        items = []
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(s)
            part = s[m.end():end].strip().rstrip(";")
            items.append(f'<li><span class="pv-mark">({m.group(1)})</span>'
                         f'<span class="pv-part">{self.text(part[:1].upper() + part[1:])}</span></li>')
        lead = s[:marks[0].start()].strip()
        return ((f'<p class="pv-statement">{self.text(lead)}</p>' if lead else "")
                + f'<ol class="pv-parts">{"".join(items)}</ol>')

    # ---------- figures and tables ----------
    def figures(self, e, named=None):
        """The figures of an evidence object, those without an image to show included (drawn as their caption and a
        link, `figure`); with `named` (references to its observations), those whose `shows` names one of them or its
        table."""
        figs = list(self.P.figures_of(e))
        if named:
            wanted = set(named) | {".".join(x.split(".")[:2]) for x in named if x.count(".") == 2}
            figs = [a for a in figs if wanted & set(_strs(a.get("shows")))]
        return figs

    def cited_figures(self, e, sp):
        """The figures of an evidence object that a support entry cites (design §7.4, *Figures*): those it names in
        `artefacts`, in that order; when it names none, the figures whose `shows` lists what its `results` name (cites),
        or, without `results` (it cites the whole evidence), those whose `shows` names the evidence or its
        observations, in file order. A `diagram` is never support. Never a figure it does not cite: no other figure of
        the evidence stands in for one."""
        every = [a for a in self.figures(e) if a.get("function") != "diagram"]
        named = [a for a in (self.P.by_id.get(x) for x in dict.fromkeys(_strs(sp.get("artefacts")))) if a in every]
        if named:
            return named
        cited = _strs(sp.get("results"))
        order = {id(a): i for i, a in enumerate(self.P.artefacts)}
        if cited:
            hit = [a for a in every if any(cites(x, s) for s in _strs(a.get("shows")) for x in cited)]
        else:                       # the whole evidence: each figure of what it records (claimset warning 70)
            eid = e["id"]
            hit = [a for a in every if any(s == eid or s.startswith(eid + ".") for s in _strs(a.get("shows")))]
        return sorted(hit, key=lambda a: order.get(id(a), len(order)))

    def figure_strip(self, shown, every, gid, href):
        """At most SHOWN_FIGURES figures, each opening the set `every` in the viewer; the rest behind "View all". A
        figure the page has drawn already is not drawn again (design §7.4, *Each figure once*): a line names it and
        opens it in the viewer, over the page (`figure_named`)."""
        if not shown:
            return ""
        self.gallery(gid, every)
        before = [a for a in shown if a.get("id") in self.figures_shown]
        shown = [a for a in shown if a.get("id") not in self.figures_shown][:SHOWN_FIGURES]
        out = ""
        if shown:
            many = " cs-figures-many" if len(shown) > 1 else ""
            imgs = self.images(every)
            out = (f'<div class="cs-figures{many}">'
                   + "".join(self.figure(a, gid, imgs.index(a) if a in imgs else 0) for a in shown) + "</div>")
        imgs = self.images(every)
        out += "".join(self.figure_named(a, gid, imgs) for a in before)
        if len(imgs) > len(self.images(shown)) and len(every) > len(shown):
            out += (f'<p class="pv-more"><a href="{esc(href)}" data-gallery="{esc(gid)}" '
                    f'data-i="0">View all {len(imgs)} figures</a></p>')
        return out

    def diagrams(self, oid):
        """The diagrams that say they show the object `oid`, a definition, a claim or an evidence object (claimset
        v0.60 §3.6: a figure of function `diagram` names in `shows` what it explains), in the file's order."""
        return [a for a in self.P.artefacts if isinstance(a, dict) and a.get("kind") == "figure"
                and a.get("function") == "diagram" and oid in _strs(a.get("shows"))]

    def diagram_strip(self, oid):
        """The diagrams of an object, drawn where the object is shown, each with its description as its caption
        (design §7.4, *Diagrams*); "" when it has none. A diagram that explains several objects is drawn at the first
        and named, in a line that opens it, at the others (*Each figure once*)."""
        shown = self.diagrams(oid)
        return self.figure_strip(shown, shown, f"gal-{oid}-diagrams", f"{self.record}#{oid}") if shown else ""

    def figure_named(self, a, gid, imgs):
        """The line that stands for a figure the page has drawn already (design §7.4, *Each figure once*): its ID and
        the first sentence of its description, which opens it in the viewer, so that the reader keeps their place.
        Without scripts the link opens the image's file. A figure with no image to show is named with a link to where
        the page shows its caption."""
        fid = f'<span class="cs-id">{esc(a["id"])}</span>'
        if a not in imgs:
            return (f'<p class="pv-more">Figure {fid}: <a href="#{esc(self.figures_shown[a["id"]])}">shown above</a>.'
                    f'</p>')
        said = pageview._first_sentence(a.get("description") or "") or "view the figure"
        return (f'<p class="pv-more">Figure {fid}: <a href="{esc(self.P.image_src(a))}" data-gallery="{esc(gid)}" '
                f'data-i="{imgs.index(a)}">{esc(said)}</a></p>')

    def caption(self, a):
        return (f'<span class="cs-id">{esc(a["id"])}</span> '
                f'{self.text(a.get("description") or a.get("uri") or a["id"])}')

    def gallery(self, gid, figs):
        """The figures a viewer steps through, written once in the page; the id of the set. Only those with an image
        (`images`)."""
        figs = self.images(figs)
        if gid not in self.galleries:
            self.galleries[gid] = ('<ol class="pv-gallery" id="' + esc(gid) + '" hidden>' + "".join(
                f'<li data-src="{esc(self.P.image_src(a))}">{self.caption(a)}</li>' for a in figs) + "</ol>")
        return gid

    def images(self, figs):
        """The figures among `figs` that have an image to show."""
        return [a for a in figs if self.P.image_src(a)]

    def figure(self, a, gid, i):
        """A figure with its caption, opening the viewer at `i`. Without an image to show (its file is not one the
        site can show, or not stored with the claimset), its caption, and a link to its file when it has one: never
        dropped, so a missing image is seen, not hidden."""
        src = self.P.image_src(a)
        anchor = self.figures_shown.setdefault(a["id"], f"fig-{a['id']}")
        if not src:
            uri = a.get("uri")
            link = (f' (<a href="{esc(uri)}">open the file</a>)'
                    if isinstance(uri, str) and uri.startswith(("https://", "http://")) else "")
            return (f'<figure class="cs-figure cs-figure-missing" id="{esc(anchor)}"><figcaption>'
                    f'{self.caption(a)}{link}</figcaption></figure>')
        return (f'<figure class="cs-figure" id="{esc(anchor)}"><a href="{esc(src)}" data-gallery="{esc(gid)}" '
                f'data-i="{i}">'
                f'<img src="{esc(src)}" alt="{esc(pageview._first_sentence(a.get("description") or ""))}" '
                f'loading="lazy"></a><figcaption>{self.caption(a)}</figcaption></figure>')

    def rows(self, e, t, only):
        """A table with the rows named in `only` alone, without IDs of its own (it may stand twice in a page)."""
        P, eid = self.P, e["id"]
        head = [P.term(x) for x in t.get("row_labels") or []] + pageview.column_heads(P, t)
        body = []
        for r in _dicts(t.get("rows")):
            if f"{eid}.{t.get('id')}.{r.get('id')}" in only:
                body.append("<tr>" + "".join(f'<th scope="row">{P.term(x)}</th>' for x in r.get("label") or [])
                            + "".join(pageview._cell(P, v) for v in r.get("values") or []) + "</tr>")
        return (f'<div class="cs-table"><table><caption>{esc(eid)}.{esc(t.get("id"))} · '
                f'{self.text(t.get("description", ""))}</caption><thead><tr>'
                + "".join(f'<th scope="col">{h}</th>' for h in head) + "</tr></thead><tbody>"
                + "".join(body) + "</tbody></table></div>")

    def named_rows(self, e, named, cited):
        """The rows a list of references names: a row itself; of a whole table, the rows `cited` holds of it, or all."""
        rows = set()
        for ref in named:
            parts = ref.split(".")
            if len(parts) == 3 and COLUMN.fullmatch(parts[2]):   # a column (claimset v0.51): its table's rows
                ref, parts = ".".join(parts[:2]), parts[:2]
            if len(parts) == 3:
                rows.add(ref)
            elif len(parts) == 2:
                t = next((t for t in _dicts(e.get("tables")) if t.get("id") == parts[1]), None)
                if t is not None:
                    own = [x for x in cited if x.startswith(ref + ".")]
                    rows |= set(own or [f"{ref}.{r.get('id')}" for r in _dicts(t.get("rows"))])
        return rows

    def table_part(self, e, t, cited):
        """What a support entry cites of a table (design §7.4, *What a claim cites of a table*): (row IDs, column
        indices), each None for all of them. The rows it names, and the columns it names (claimset v0.51, `E2.T1.c3`)
        with the columns that hold their parts (an interval's bounds, `n`, an uncertainty); the whole table when it
        names the table, or names nothing of it that the table has."""
        key = f"{e['id']}.{t.get('id')}"
        if key in cited:
            return None, None
        ids = [r.get("id") for r in _dicts(t.get("rows"))]
        n = len(t.get("columns") or []) if isinstance(t.get("columns"), list) else 0
        rows, cols = set(), set()
        for x in cited:
            head, _, last = x.rpartition(".")
            if head != key:
                continue
            if COLUMN.fullmatch(last) and int(last[1:]) <= n:
                cols.add(int(last[1:]) - 1)
            elif last in ids:
                rows.add(last)
        for j, (k, _field) in pageview.column_parts(t).items():
            if k in cols:
                cols.add(j)
        rows = None if not rows or len(rows) == len(ids) else rows
        cols = None if not cols or len(cols) == n else cols
        return rows, cols

    def cited_table(self, c, e, t, cited):
        """A table a support entry cites: the rows and columns it cites, with a line that leads to the whole table in
        the record, or the whole table; "shown above" where the page shows it already (whole, or that part)."""
        P, eid = self.P, e["id"]
        key = f"{eid}.{t.get('id')}"
        main = pageview.main_evidence(c) == eid       # open only when small and of the claim's main evidence (§7.4)
        in_file = not isinstance(t.get("rows"), list)
        rows, cols = (None, None) if in_file else self.table_part(e, t, cited)
        if rows is None and cols is None:
            if key in self.tables_shown:
                return f'<p class="pv-more">Table {esc(key)}: <a href="#{esc(key)}">shown above</a>.</p>'
            self.tables_shown[key] = key
            return pageview._table(P, eid, t, main=main)
        line = self.part_line(t, rows, cols)
        part = (key, frozenset(rows or ()), frozenset(cols or ()))
        if key in self.tables_shown or part in self.tables_shown:
            anchor = self.tables_shown.get(key) or self.tables_shown[part]
            return (f'<p class="pv-more">Table {esc(key)}, {line[:1].lower() + line[1:]}: '
                    f'<a href="#{esc(anchor)}">shown above</a>.</p>')
        anchor = f"{key}-part{sum(1 for k in self.tables_shown if isinstance(k, tuple) and k[0] == key) + 1}"
        self.tables_shown[part] = anchor
        ordered = None if rows is None else [r.get("id") for r in _dicts(t.get("rows")) if r.get("id") in rows]
        return (pageview._table(P, eid, t, main=main, rows=ordered, columns=cols, anchor=anchor)
                + f'<p class="pv-more">{line}: <a href="{esc(self.record)}#{esc(key)}">the whole table in the '
                  f'record</a>.</p>')

    @staticmethod
    def part_line(t, rows, cols):
        """"Rows r2–r3 of 12 and 2 columns of 9": what part of a table is shown."""
        ids = [r.get("id") for r in _dicts(t.get("rows"))]
        out = []
        if rows is not None:
            runs, run = [], []
            for i, rid in enumerate(ids):
                if rid in rows and run and run[-1][0] == i - 1:
                    run.append((i, rid))
                elif rid in rows:
                    run = [(i, rid)]
                    runs.append(run)
            shown = ", ".join(str(r[0][1]) if len(r) == 1 else f"{r[0][1]}–{r[-1][1]}" for r in runs)
            out.append(f'{"Row" if len(rows) == 1 else "Rows"} {esc(shown)} of {len(ids)}')
        if cols is not None:
            n = len(t.get("columns") or [])
            out.append(f'{len(cols)} column{"" if len(cols) == 1 else "s"} of {n}')
        line = " and ".join(out)
        return line[:1].upper() + line[1:]

    # ---------- what supports a claim ----------
    def proof_block(self, e):
        steps = _dicts(e.get("steps"))
        end = ""
        if steps[-1].get("rule") == "conclusion" and len(steps) > 1:
            end = (f'<p class="pv-qed">{self.step(steps[-1].get("statement", ""))} '
                   f'<span class="pv-end" aria-label="end of proof">∎</span></p>')
            steps = steps[:-1]
        items = []
        for st in steps:
            s = st.get("statement", "")
            by = [b for b in _strs(st.get("by")) if b in self.claims and not re.search(rf"\b{b}\b", str(s))]
            tail = f' <span class="pv-by">(by {", ".join(self.xref(b, cap=False) for b in by)})</span>' if by else ""
            items.append(f"<li>{self.step(s)}{tail}</li>")
        if not end:
            items[-1] = items[-1][:-5] + ' <span class="pv-end" aria-label="end of proof">∎</span></li>'
        n = len(_dicts(e.get("steps")))
        return (f'<details class="pv-proof"><summary><span class="pv-proof-word">Proof</span> '
                f'<span class="pv-count">{n} step{"s" if n != 1 else ""}</span></summary>'
                f'<ol class="pv-steps">{"".join(items)}</ol>{end}</details>')

    def evidence_title(self, e):
        """A support entry's title (design §7.4, *Write-up*): its evidence's ID and name (claimset §3.4, from v0.50 as
        amended on 2026-12-10), or, without a name, its ID and the first sentence of its description, cut at a word."""
        name = e.get("name")
        if isinstance(name, str) and name.strip():
            shown = self.text(" ".join(name.split()))
        else:
            first = pageview._first_sentence(pageview._s(e.get("description", "")), 10 ** 6).rstrip(".;: ")
            if len(first) > EVIDENCE_TITLE:
                first = first[:EVIDENCE_TITLE].rsplit(" ", 1)[0].rstrip(",;:") + "…"
            shown = esc(first)
        return f'<p class="pv-ev-title">{esc(e["id"])}{" · " + shown if shown else ""}</p>'

    def evidence_block(self, c, sp, e):
        """The observations a support entry cites, with the figures it cites (cited_figures: those it names, "supported
        by Figure 15", or else those that show the observations), under its title; the whole of the evidence is on the
        record page."""
        P, eid, out = self.P, e["id"], [self.evidence_title(e)]
        cited = _strs(sp.get("results"))
        strip = self.figure_strip(self.cited_figures(e, sp), self.figures(e), f"gal-{eid}", f"{self.record}#{eid}")
        if strip:
            out.append(strip)
        out.append(self.diagram_strip(eid))             # a diagram of its procedure (claimset v0.60 §3.6)
        if e.get("estimate") is not None and not cited:
            out.append(f'<p>{esc(e.get("estimand", ""))} = {esc(pageview._num(e["estimate"]))} '
                       f'{esc(pageview._uncertainty(e.get("uncertainty")))} '
                       f'{esc(pageview._interval(e.get("interval")))}</p>')
        wanted = {x.split(".")[1] for x in cited if x.startswith(eid + ".") and x.count(".") >= 1}
        results = [r for r in _dicts(e.get("results")) if r.get("id") in wanted]
        if results:
            out.append('<ul class="cs-results">' + "".join(pageview._result(P, e, r, ids=False) for r in results)
                       + "</ul>")
        for t in _dicts(e.get("tables")):
            if t.get("id") in wanted:
                out.append(self.cited_table(c, e, t, cited))
        out.append(f'<p class="pv-more">Everything recorded for this evidence: '
                   f'<a href="{esc(self.record)}#{esc(eid)}">{esc(eid)} in the record</a>.</p>')
        return '<div class="pv-ev">' + "".join(out) + "</div>"

    def support(self, c):
        """Under a statement: its proof, its evidence, its argument, the work it rests on: one line, "Rests on", with
        the claims of other entries it depends on (claimset v0.48) and the works it cites."""
        out, proof = [], self.proof(c)
        if proof is not None:
            out.append(self.proof_block(proof))
        checked, checks, figs, every, blocks = [], [], [], [], []
        cited = [t for t in _strs(c.get("depends_on")) if t in self.P.cited_claims]
        rests = [self.P.cited_link(t, name=True) + self.P.cited_mark(t) for t in dict.fromkeys(cited)]
        for sp in _dicts(c.get("support")):
            kind = sp.get("kind")
            e = self.evidence.get(sp.get("evidence")) if isinstance(sp.get("evidence"), str) else None
            if e is not None and e is not proof:
                if proof is not None:                       # beside a proof, other evidence is a check of it,
                    checked.append(f'<a href="{esc(self.record)}#{esc(e["id"])}">{esc(e["id"])}</a>')
                    checks.append(e["id"])
                    figs += [a for a in self.cited_figures(e, sp) if a not in figs]   # with the figures it cites
                    every += [a for a in self.figures(e) if a not in every]
                else:
                    if not blocks:                      # one heading for all of them, where the first stands
                        out.append(None)
                    blocks.append(self.evidence_block(c, sp, e))
            elif kind == "cited":
                rid = sp.get("reference")
                target = self.refs[rid].get("target") if rid in self.refs else sp.get("target")
                if target in cited:                         # the cited claim itself, named once
                    continue
                rests.append(self.P.ref(rid, sp.get("locator")) if rid in self.refs
                             else esc(pageview._s(sp.get("target") or "")))
            elif kind == "argument":
                w = self.warrants.get(sp.get("warrant") or c.get("warrant"))
                if w is not None:
                    out.append(f'<details class="pv-proof"><summary><span class="pv-proof-word">Argument</span>'
                               f'</summary><p>{self.text(w.get("text", ""))}</p></details>')
        if figs:                                    # after the proof, before the line that names the checks
            out.append(self.figure_strip(figs, every, f"gal-{c['id']}-checks", f"{self.record}#{checks[0]}"))
        if checked:
            out.append(f'<p class="pv-more">Its formulae were also checked on numbers: {", ".join(checked)} in the '
                       f'record.</p>')
        if rests:
            out.append(f'<p class="pv-rests"><span class="pv-label">Rests on</span> {" · ".join(rests)}</p>')
        if blocks:
            out[out.index(None)] = ('<div class="pv-evidence"><p class="pv-label">Evidence</p>' + "".join(blocks)
                                    + "</div>")
        return "".join(out)

    def beside(self, c):
        """The claimset's other claims that bear on this one: with the observations their relation names, a box with
        the figures that show them and the rows or results; otherwise a line."""
        boxes, lines = [], []
        for by, r in self.incoming.get(c["id"], []):
            word = INCOMING.get(r.get("type"), pageview._s(r.get("type")).replace("_", " "))
            note = self.text(r.get("note") or "", this=c["id"])
            named = _strs(r.get("results"))
            # the evidence the named observations are of: the claim's own, by the first one's ID (claimset rule 104)
            first = named[0].split(".")[0] if named else None
            sp = next((x for x in _dicts(by.get("support")) if first and x.get("evidence") == first), None) or next(
                (x for x in _dicts(by.get("support")) if x.get("evidence") in self.evidence), None)
            e = self.evidence.get(sp["evidence"]) if sp else None
            figs = self.images(self.figures(e, named)) if e is not None and named else []   # thumbnails
            rows = self.named_rows(e, named, _strs(sp.get("results"))) if e is not None and named else set()
            found = [x for x in _dicts(e.get("results")) if f"{e['id']}.{x.get('id')}" in named] if (
                e is not None and named) else []                       # results recorded one by one, not in a table
            if not figs and not rows and not found:
                lines.append(f'<li><span class="pv-rel">{esc(word)} {self.xref(by["id"], cap=False)}.</span> '
                             f'{note}</li>')
                continue
            links = []
            thumb = ""
            if figs:
                gid = self.gallery(f"gal-{c['id']}-{by['id']}", figs)
                src = self.P.image_src(figs[0])
                thumb = (f'<a class="pv-thumb" href="{esc(src)}" data-gallery="{esc(gid)}" data-i="0" '
                         f'aria-label="Open the figures"><img src="{esc(src)}" alt="" loading="lazy"></a>')
                links.append(f'<a href="{esc(src)}" data-gallery="{esc(gid)}" data-i="0">{len(figs)} '
                             f'figure{"s" if len(figs) != 1 else ""}</a>')
            if rows or found:
                pid = f"rows-{c['id']}-{by['id']}"
                tables = [t for t in _dicts(e.get("tables"))
                          if any(f"{e['id']}.{t.get('id')}.{x.get('id')}" in rows for x in _dicts(t.get("rows")))]
                listed = ('<ul class="cs-results">' + "".join(
                    pageview._result(self.P, e, x, ids=False) for x in found) + "</ul>") if found else ""
                self.panels.append(f'<template id="{esc(pid)}">'
                                   + "".join(self.rows(e, t, rows) for t in tables) + listed
                                   + f'<p><a href="#{esc(by["id"])}">{"The tables" if tables else "The results"} in '
                                     f'full, under claim {esc(by["id"])}</a></p></template>')
                n = len(rows) + len(found)
                what = "result" if found else "table row"
                links.append(f'<a href="#{esc(by["id"])}" data-rows="{esc(pid)}">{n} {what}'
                             f'{"s" if n != 1 else ""}</a>')
            links.append(self.xref(by["id"]))
            boxes.append(f'<div class="pv-beside{"" if thumb else " pv-beside-plain"}">{thumb}<div>'
                         f'<p class="pv-label">{esc(word)} {esc(self.called(by).lower() + " " + by["id"])}</p>'
                         f'<p>{note}</p>'
                         f'<p class="pv-links">{" · ".join(links)}</p></div></div>')
        more = (f'<div class="pv-remarks"><p class="pv-label">Elsewhere in this entry</p><ul>{"".join(lines)}</ul>'
                f'</div>') if lines else ""
        return "".join(boxes) + more

    def remarks(self, c):
        """What the claim's relations say of earlier work and of the claimset's other claims."""
        items = []
        for r in _dicts(c.get("relations")):
            word = RELATION.get(r.get("type"), pageview._s(r.get("type")).replace("_", " ").capitalize())
            note = r.get("note") or ""
            if r.get("id_type") == "local" and r.get("target") in self.claims:
                items.append(f'<li><span class="pv-rel">{esc(word)} {self.xref(r["target"], cap=False)}.</span> '
                             f'{self.text(note)}</li>')
                continue
            rid = r.get("reference")
            b = self.refs.get(rid) if isinstance(rid, str) else None
            if b is not None:
                target = b.get("target") if isinstance(b.get("target"), str) else ""
                foreign = target.split("#")[1] if b.get("id_type") == "claimset" and "#" in target else None
                where = self.P.ref(rid, r.get("locator"))
                items.append(f'<li><span class="pv-rel">{esc(word)} {where}.</span> {self.text(note, foreign)}</li>')
            else:
                shown = esc(pageview._s(r.get("target") or ""))
                items.append(f'<li><span class="pv-rel">{esc(word)} {shown}.</span> {self.text(note)}</li>')
        if not items:
            return ""
        return (f'<div class="pv-remarks"><p class="pv-label">Earlier work and other claims</p>'
                f'<ul>{"".join(items)}</ul></div>')

    # ---------- the record of a claim ----------
    def who(self, pid):
        p = self.people.get(pid, {})
        if p.get("type") == "agent":
            named = pageview.model_names(p, self.doc.get("models"))
            return " and ".join(named) if named else (
                "an AI agent" + (f" ({p['label']})" if isinstance(p.get("label"), str) else ""))
        return pageview._s(p.get("name") or pid)

    def record_fold(self, c):
        cid, line, rows = c["id"], [], []
        kinds = [sp.get("kind") for sp in _dicts(c.get("support"))]
        if self.proof(c) is not None:
            line.append("Proved")
            last = {}
            for ch in _dicts(c.get("checks")):
                if isinstance(ch.get("by"), str):
                    last[ch["by"]] = ch
            for pid, ch in last.items():
                if ch.get("outcome") == "confirmed":
                    agent = self.people.get(pid, {}).get("type") == "agent"
                    named = pageview.model_names(self.people[pid], self.doc.get("models")) if agent else []
                    line.append(f"checked independently by {esc(' and '.join(named))}" if named
                                else "checked independently by an AI agent" if agent
                                else f"confirmed by {esc(self.who(pid))}")
        plan = c.get("test") if isinstance(c.get("test"), dict) else c.get("estimate") if isinstance(
            c.get("estimate"), dict) else None
        if c.get("planning") in ("confirmatory", "confirmatory_with_deviations"):
            line.append("tested as planned" if c["planning"] == "confirmatory"
                        else "tested, with deviations from its plan")
        elif c.get("planning") == "planned_estimate":
            line.append("estimated as planned")
        elif c.get("planning") == "exploratory":
            line.append("exploratory")
        strengths = [f"{a.get('strength')} support, by its {a.get('by')}" for a in _dicts(c.get("assessments"))
                     if a.get("strength")]
        line += [esc(s) for s in strengths]
        if plan and plan.get("lab_plan"):
            what = "Test" if isinstance(c.get("test"), dict) else "Estimate"
            when = f", recorded {_day(c['planned_at'])}" if c.get("planned_at") else ""
            rows.append(("Plan", f"{what} planned in lab plan {esc(plan['lab_plan'])}{when}"))
        ev = [f'<a href="{esc(self.record)}#{esc(sp["evidence"])}">Evidence {esc(sp["evidence"])}</a>'
              for sp in _dicts(c.get("support")) if isinstance(sp.get("evidence"), str)]
        if not ev and kinds:
            rows.append(("Support", esc(", ".join(pageview._s(k).replace("_", " ") for k in kinds if k))))
        for ch in _dicts(c.get("checks")):
            res = f" <i>{self.text(ch['resolution'])}</i>" if isinstance(ch.get("resolution"), str) else ""
            rows.append((f"Check: {esc(pageview._s(ch.get('outcome')))}",
                         f"By {esc(self.who(ch.get('by')))}"
                         + (f", {esc(ch['extent'])}" if isinstance(ch.get("extent"), str) else "")
                         + f". {self.text(pageview._s(ch.get('notes') or ''))}{res}"))     # its formulae as formulae
        if isinstance(c.get("scope"), dict) and c["scope"]:
            rows.append(("Scope", pageview._scope(c["scope"], self.P.term)))      # a definition's ID as its term
        lims = [x for x in _strs(c.get("limitations")) if x in self.P.by_id]
        if lims:
            rows.append(("Limitations", ", ".join(f'<a href="#{esc(x)}">{esc(x)}</a>' for x in lims)))
        sc = self.scores.get(cid) if isinstance(self.scores, dict) else None
        if isinstance(sc, dict) and sc.get("score") is not None:
            # the number opens the claim's breakdown (the Score section's, as a pop-up)
            rows.append(("Support score", f"{score_html.badge(self.all_scores, cid, small=True)} of 100"))
        # one line of links (design §7.4, *A leaner entry page*): the claim's ID, type and role are its heading's
        # and tags', and the score's caption is the panel's
        links = [f'<a href="{esc(self.record)}#{esc(cid)}">On the record page</a>'] + ev
        own = self.claim_url(cid) if callable(self.claim_url) else None
        if isinstance(own, str) and own:
            links.append(f'<a class="cs-claim-page" href="{esc(own)}">The page of this claim</a>')
        rows.append(("Links", " · ".join(links)))
        dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
        shown = " · ".join(line) if line else "What the record holds of this claim"
        return (f'<details class="pv-record"><summary><span class="pv-record-line">{shown}</span>'
                f'<span class="pv-record-word">Record</span></summary><dl>{dl}</dl></details>')

    def called(self, c):
        """"Claim", or "Numerical check" for a claim that checks other claims of the claimset by computation."""
        own = [r for r in _dicts(c.get("relations")) if r.get("id_type") == "local" and r.get("target") in self.claims]
        kinds = {sp.get("kind") for sp in _dicts(c.get("support"))}
        if (own and all(r.get("type") == "supports" for r in own) and kinds and kinds <= COMPUTED
                and c.get("role") != "principal"):
            return NUMERICAL_CHECK
        return "Claim"

    def choice(self, c):
        """Under a choice (claimset v0.51, `prescriptive`): the options it was made over, each with why, and the works
        that oppose it, with the passages they quote (design §7.4, *Tags*: *contested* leads here)."""
        out = []
        alts = _dicts(c.get("alternatives"))
        if alts:
            items = "".join(f'<li><span class="pv-rel">{self.text(pageview._s(a.get("option")))}.</span> '
                            f'{self.text(pageview._s(a.get("reason")))}</li>' for a in alts)
            out.append(f'<div class="pv-remarks"><p class="pv-label">Chosen over</p><ul>{items}</ul></div>')
        items = []
        for x in pageview.fmt_contested_by(self.doc, c):
            rid = x.get("reference")
            where = self.P.ref(rid, x.get("locator")) if isinstance(rid, str) and rid in self.refs else ""
            note = self.text(x["note"]) if isinstance(x.get("note"), str) else ""
            quotes = "".join(f'<blockquote class="pv-quote">{esc(pageview._s(q.get("exact") or q.get("text")))}'
                             f'</blockquote>' for q in _dicts(x.get("extracts")) if q.get("exact") or q.get("text"))
            items.append(f'<li><span class="pv-rel">{where}.</span> {note}{quotes}</li>')
        if items:
            out.append(f'<div class="pv-remarks" id="opposed-{esc(c["id"])}"><p class="pv-label">Opposed by</p>'
                       f'<ul>{"".join(items)}</ul></div>')
        return "".join(out)

    # ---------- a claim ----------
    def claim(self, c):
        cid = c["id"]
        name = self.name(cid)
        # the claim's two tags (what it rests on, how its scrutiny came out), then *key* (design §7.4, *Tags*)
        first = pageview.tag_of(c)
        tags = [pageview.tags(self.P, c, self.record, uid="w-")] if first else []
        own = self.claim_url(cid) if callable(self.claim_url) else None
        # *key*'s panel leads to the claim's own page where it has one, otherwise to the claim here
        tags += [pageview.key_tag("claim", cid, href=own or None, uid="w-")] if cid in self.key else []
        # one line: "Claim C1." (a link to the claim's own page, where it has one) and the name, the tags at the
        # right (design §7.4, *A leaner entry page*)
        # the whole heading, "Claim C1." and the name, in the colour of the claim's Support band, the score and band in
        # its title, and a link to the claim's own page where it has one (design §7.4, *A leaner entry page*)
        sc = self.scores.get(cid) if isinstance(self.scores, dict) else None
        band = sc.get("band") if isinstance(sc, dict) and sc.get("band") in score_html.BANDS else None
        hint = (f' title="{esc(score_html.NAME)} {esc(sc.get("score"))}, '
                f'{esc(score_html.BANDS[band].lower())}"') if band else ""
        called = f'<span class="pv-claim-id">{self.called(c)} {esc(cid)}{"." if name else ""}</span>'
        shown = re.sub(r"</?a\b[^>]*>", "", textview.html(name)) if name else ""      # no link inside the link
        text = called + (f' <span class="pv-name">{shown}</span>' if name else "")
        if isinstance(own, str) and own:
            text = f'<a class="pv-claim-link" href="{esc(own)}" title="The page of this claim">{text}</a>'
        head = (f'<h3><span class="pv-head-text{" band-" + band if band else ""}"{hint}>{text}</span>'
                + (f'<span class="pv-tags">{"".join(tags)}</span>' if tags else "") + "</h3>")
        summary = c.get("summary")
        plain = (f'<p class="pv-summary">{self.text(summary)}</p>'
                 if isinstance(summary, str) and summary.strip() else "")
        # in order (design §7.4, *A leaner entry page*): the heading, the terms it uses, the assumptions it rests on,
        # the claim itself, its proof or evidence, earlier work, the record
        return (f'<article class="pv-claim" id="{esc(cid)}">{head}{self.terms_block(c)}{self.assumes_line(c)}'
                f'{plain}{self.statement(c.get("statement"))}{pageview._corrected(self.P, cid)}'
                f'{self.diagram_strip(cid)}'            # a diagram that explains the claim (claimset v0.60 §3.6)
                f'{self.support(c)}{self.choice(c)}{self.beside(c)}{self.remarks(c)}'
                # the earlier wordings and merged hypotheses that went into it, folded (design §7.6, *Not claimed*)
                f'{pageview.earlier_block(self.P.not_claimed, cid, self.P.text, self.P.lab_record, self.P.hypotheses)}'
                f'{self.record_fold(c)}</article>')

    def assumes(self, c):
        """The assumptions a claim rests on: those it depends on or its proof uses, and theirs, through the claims
        between (as the score counts them), in their order."""
        seen, out, todo = {c["id"]}, [], [c]
        while todo:
            x = todo.pop()
            e = self.proof(x)
            deps = _strs(x.get("depends_on")) + [
                b for st in _dicts((e or {}).get("steps")) for b in _strs(st.get("by"))]
            for d in deps:
                if d in seen or d not in self.claims:
                    continue
                seen.add(d)
                if d in self.assumed:
                    out.append(d)
                else:
                    todo.append(self.claims[d])
        return sorted(out, key=_number_of)

    def assumes_line(self, c):
        """The assumptions a claim rests on, as their IDs, each opening the assumption in a pop-up (page.js)."""
        ids_ = self.assumes(c)
        if not ids_:
            return ""
        links = " · ".join(self.xref(a, bare=True) for a in ids_)
        word = "Assumptions" if len(ids_) != 1 else "Assumption"
        return f'<p class="pv-assumes"><span class="pv-label">{word}</span> {links}</p>'

    # ---------- terms ----------
    def named(self, text):
        return [m.group(1) for m in pageview.TERM.finditer(text or "")
                if m.group(1) in self.defs or m.group(1) in self.cited_terms]

    def new_terms(self, c):
        """The definitions of this claimset a claim is the first to use (first_uses without the cited ones: the
        portal's LaTeX export sets out these)."""
        return [d for d in self.first_uses(c) if d in self.defs]

    def first_uses(self, c):
        """The definitions a claim is the first to use, in the order it names them (in its statement, in `about`,
        in the steps of its proof), each after the definitions its own text names; a cited definition (claimset
        v0.48) by its markers' key, `2026.000013@v6#D5`."""
        named = self.named(c.get("statement") if isinstance(c.get("statement"), str) else "")
        about = c.get("about") if isinstance(c.get("about"), dict) else {}
        for key in ("subject", "object", "comparator", "conditions"):
            v = about.get(key)
            named += [x if x in self.defs else pageview.cited_label(x) for x in _strs(v if isinstance(v, list) else [v])
                      if x in self.defs or x in self.P.cited_defs]    # a cited definition by its target
        e = self.proof(c)
        for st in _dicts((e or {}).get("steps")):
            named += self.named(st.get("statement") if isinstance(st.get("statement"), str) else "")
        out = []

        def add(did, depth=0):
            if did in self.introduced or did in out or depth > 20:
                return
            out.append(did)                                 # held first, so that two terms naming each other end
            mine = self.defs[did].get("definition") if did in self.defs else None    # a cited one's are its entry's
            for inner in self.named(mine if isinstance(mine, str) else ""):
                add(inner, depth + 1)
            out.remove(did)
            out.append(did)
        for did in named:
            add(did)
        self.introduced += out
        return out

    def cited_term(self, key):
        """A cited definition among the terms a claim uses (claimset v0.48): as a local term, marked by a violet rule,
        with its label linking to its page on EntryLib where a local term shows its ID."""
        d, P = self.cited_terms[key], self.P
        t = d["target"]
        sym = d.get("symbol")
        symbol = (f' <span class="pv-symbol">{P._cited_text(t, sym)}</span>'
                  if isinstance(sym, str) and sym.strip() else "")
        link = f' <a class="cited-term-link" href="{esc(pageview.cited_href(t))}" title="{esc(t)}">{esc(key)}</a>'
        return (f'<div class="pv-term cited-term"><dt>{esc(pageview._s(d.get("term")))}{symbol}{link}</dt>'
                f'<dd>{P._cited_text(t, pageview._s(d.get("definition", "")))}</dd></div>')

    def term(self, did):
        if did not in self.defs:
            return self.cited_term(did)
        d = self.defs[did]
        sym = d.get("symbol")
        symbol = f' <span class="pv-symbol">{self.text(sym)}</span>' if isinstance(sym, str) and sym.strip() else ""
        symbol += f' {pageview.key_tag("term", did, uid="w-")}' if did in self.key else ""
        # its own address, to copy and share (design §7.4, *Write-up*: every term has a link of its own)
        link = f' <a class="pv-term-link" href="#{esc(did)}" title="Link to this term">{esc(did)}</a>'
        return (f'<div class="pv-term" id="{esc(did)}"><dt>{esc(pageview._s(d.get("term")))}{symbol}{link}</dt>'
                f'<dd>{self.text(d.get("definition", ""))}{pageview._def_tables(self.text, d)}'
                f'{self.diagram_strip(did)}</dd></div>')        # a diagram that explains the term (claimset §3.6)

    def terms_block(self, c):
        new = self.first_uses(c)
        if not new:
            return ""
        return (f'<div class="pv-defs"><p class="pv-label">Term{"s" if len(new) != 1 else ""} this claim uses</p>'
                f'<dl class="pv-terms">{"".join(self.term(d) for d in new)}</dl></div>')


def render(doc, record, file_url=None, ref_text=None, number=None, scores=None, claim_url=None, cited=None):
    """The section of the write-up that is its own, [(id, title, count, html)]: *Claims*, in reading order, each
    with the terms it is the first to use before it; `extra`, what the page holds besides (the sets of figures the
    viewer steps through, the rows a pop-up shows); and `parts`, the claimset's sections the claims stand under,
    [(the heading's id, title, [claim IDs in the section's order])], [] without sections. `record`: the address of
    the record page of the same version; `number`: how numbers are written, as the record page writes them
    (`render_parts`); `claim_url(id)`: the address of a claim's own page, or None; `cited`: what the site knows of
    the entries the claimset cites claims and definitions from (`render_parts`). `extra` also holds what the pop-ups
    of the cited claims and definitions show."""
    doc = derived(doc)                                  # once for the whole view (format.derived)
    token = DIGITS.set(number if callable(number) else None)
    try:
        P = pageview._Claimset(doc, file_url=file_url, ref_text=ref_text, cited=cited)
        V = _View(doc, record, P, scores, claim_url)
        if V.parts:                                     # under the claimset's own headings
            claims = "".join(f'<h2 class="pv-sec" id="sec-{i}">{esc(title)}</h2>'
                             + "".join(V.claim(V.claims[cid]) for cid in cids)
                             for i, (title, cids) in enumerate(V.parts, 1))
        else:
            claims = "".join(V.claim(V.claims[cid]) for cid in V.shown)
        rest = len(P.defs) - len([d for d in V.introduced if d in V.defs])     # cited definitions are not counted
        other = (f'<p class="pv-more">{rest} more definition{"s" if rest != 1 else ""} that no claim names (designs, '
                 f'data, cases) {"are" if rest != 1 else "is"} on <a href="{esc(record)}#definitions">the record '
                 f'page</a>.</p>' if rest > 0 else "")
        sections = [("claims", "Claims", len(V.shown),
                     '<section class="cs-section pv-section" id="claims"><h2>Claims</h2>'
                     # what a reader needs to know of the layout; not the order of the claims (removed on
                     # 18 November 2026: design §7.4, *Write-up*)
                     # the button alone: the layout explains itself (design §7.4, *A leaner entry page*)
                     '<p class="pv-lead"><button type="button" class="button-quiet pv-open-all" hidden '
                     'data-open="Open all proofs" data-close="Close all proofs">Open all proofs</button></p>'
                     f'{claims}{other}</section>')]
        return {"sections": sections, "extra": "".join(V.galleries.values()) + "".join(V.panels) + P.cited_peeks(),
                "parts": [(f"sec-{i}", title, list(cids)) for i, (title, cids) in enumerate(V.parts, 1)]}
    finally:
        DIGITS.reset(token)


def claim_block(doc, cid, record, file_url=None, ref_text=None, number=None, scores=None, claim_url=None,
                cited=None):
    """One claim as the write-up shows it, for the claim's own page (design §7.4, *A leaner entry page*): the same
    block, made by the same code, with every term it uses before it (on its own page no term has been met yet).
    (html, extra, users): `extra` is what the block's pop-ups and viewer need, which the page appends; `users`, the
    claims of the claimset that depend on it or use it in a proof. `cited`: as for `render`."""
    doc = derived(doc)                                  # once for the whole view (format.derived)
    token = DIGITS.set(number if callable(number) else None)
    try:
        P = pageview._Claimset(doc, file_url=file_url, ref_text=ref_text, cited=cited)
        V = _View(doc, record, P, scores, claim_url)
        block = V.claim(V.claims[cid])
        users = sorted((x for x, c in V.claims.items()
                        if x != cid and (cid in _strs(c.get("depends_on")) or cid in V.needs(c))), key=_number_of)
        return block, "".join(V.galleries.values()) + "".join(V.panels) + P.cited_peeks(), users
    finally:
        DIGITS.reset(token)
