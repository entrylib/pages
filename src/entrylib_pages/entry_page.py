"""An entry's page as EntryLib shows it: the write-up and the record of a claimset, and the preview of one not yet
published (design §7.4 of the portal). Moved here from the portal's site.py so that the portal and `claimset preview`
draw the same page; the portal wraps it in its own chrome (header, footer, routes)."""

import re

from . import page as pageview
from . import writeup as writeupview
from . import format as fmt
from . import refs, score_html
from . import text as textview
from .page import esc
from .text import html as plain_html


def subfield_name(doc):
    """The name of the claimset's OpenAlex subfield (classification.subfield, `openalex:subfields/1803`), or None."""
    c = fmt.study_of(doc).get("classification")
    sub = c.get("subfield") if isinstance(c, dict) else None
    if not isinstance(sub, str):
        return None
    return fmt.subfield_name(sub)


def _split_name(name):
    """('Svetunkov', 'Ivan') from 'Ivan Svetunkov'; a name given as 'Surname, Given' is kept as it is."""
    name = (name or "").strip()
    if "," in name:
        last, first = name.split(",", 1)
        return last.strip(), first.strip()
    parts = name.split()
    return (parts[-1], " ".join(parts[:-1])) if len(parts) > 1 else (name, "")


def _source(doc):
    cf = fmt.study_of(doc).get("converted_from")
    if not isinstance(cf, dict) or not cf.get("source_id"):
        return None
    sid = str(cf["source_id"])
    return f"doi:{sid}" if cf.get("id_type", "doi") == "doi" and not sid.startswith("doi:") else sid


def _source_authors(doc):
    cf = fmt.study_of(doc).get("converted_from")
    names = [_split_name(a.get("name"))[0] for a in (cf or {}).get("source_authors") or [] if isinstance(a, dict)]
    names = [n for n in names if n]
    if len(names) > 3:
        return f"{names[0]} et al."
    return names[0] if len(names) == 1 else (", ".join(names[:-1]) + " and " + names[-1] if names else "")


def _summary(doc):
    """The authors' plain-language summary (claimset §3.1, `study.summary`; `paper.summary` before v0.47), or None."""
    text = fmt.study_of(doc).get("summary")
    return " ".join(text.split()) if isinstance(text, str) and text.strip() else None


#: The paper its authors converted into this claimset (source.own_paper).
own_paper = refs.own_paper


def _automated_by(doc):
    """The organisation that answers for a conversion no researcher answers for (a conversion guarantor that is an
    organisation, and no guarantor: EntryLib's own conversions), by name; else None."""
    people = [c for c in doc.get("contributors") or [] if isinstance(c, dict)]
    if any("guarantor" in (c.get("positions") or []) for c in people):
        return None
    return next((str(c["name"]) for c in people if "conversion_guarantor" in (c.get("positions") or [])
                 and c.get("type") == "organisation" and c.get("name")), None)


def _origin_line(doc, origin, lab):
    if origin == "lab":                                 # the record itself is in the panel's row *Lab record*
        return '<p class="origin-line">Made with <a href="/lab">claimset-lab</a>.</p>'
    if origin.startswith("lab"):
        return ('<p class="origin-line">Made with <a href="/lab">claimset-lab</a>; the record is kept for audit, '
                "not public.</p>")
    if origin == "converted":
        src, by = _source(doc), _source_authors(doc)
        href = refs.source_address(fmt.study_of(doc).get("converted_from"))
        link = f'<a href="{esc(href)}">{esc(src)}</a>' if href and src else esc(src)
        paper = f'{esc(by) + ", " if by else ""}{link}'
        by_whom = _automated_by(doc)
        if by_whom:                # no researcher answers for it (design §4.5, *From a conversion*)
            return (f'<p class="origin-line">Automated conversion by {esc(by_whom)} of a published paper, {paper}; '
                    "not checked by the authors.</p>")
        return (f'<p class="origin-line">Made from a published paper, {paper}. Its responsible researcher answers '
                "only for how faithfully it restates the paper, not for the paper's findings.</p>")
    own = own_paper(doc)
    if own:
        return f'<p class="origin-line">{own_paper_line(*own)}</p>'
    return '<p class="origin-line">Written directly as a claimset.</p>'


def own_paper_line(href, what):
    """The line on an entry its authors converted from their paper (design §7.4, *A leaner entry page*): "Converted from the authors'
    LaTeX draft (October 2026)", the source as the link and its full description on hover. The short name is the
    kind of source and its date in brackets, taken from the description when it has them ("LaTeX source of the draft
    '…' (October 2026)"); otherwise the description as it is."""
    what = " ".join(str(what or "").split()).rstrip(".")
    short = ""
    kind = re.match(r"(?i)(?:the\s+)?(?:(\S+)\s+source\s+of\s+the\s+|)(draft|preprint|manuscript|paper|thesis|"
                    r"report|article)\b", what)
    date = re.search(r"\(([^()]*\d{4})\)\s*$", what)
    if kind and date:                                   # shortened only when the date survives
        short = " ".join(x for x in (kind.group(1), kind.group(2).lower()) if x) + f" ({date.group(1)})"
    shown = esc(short) if short else esc(what or href)
    if not short:
        link = f'<a href="{esc(href)}">{shown}</a>' if href else shown
        return f"Converted by its authors from their paper{': ' + link if link else ''}."
    words, after = (shown.split(" (", 1) + [""])[:2]
    after = f" ({after}" if after else ""
    link = f'<a href="{esc(href)}" title="{esc(what)}">{words}</a>' if href else words
    return f"Converted from the authors&#x27; {link}{after}"


#: How much of a competing-interests statement the panel shows before "more".
INTERESTS_SHOWN = 90


def _interests_row(doc):
    """Who did the work and why, beside the score (design §7.6): the competing interests and funding the authors
    declare (claimset §3.1), shown, not scored. Only what is declared, in a line or two; a long statement opens
    in full on request."""
    dec = fmt.study_of(doc).get("declarations")
    dec = dec if isinstance(dec, dict) else {}
    interests = dec.get("competing_interests")
    interests = " ".join(interests.split()) if isinstance(interests, str) and interests.strip() else ""
    if interests.rstrip(".").lower() in ("none", "none declared", "no competing interests", "nothing to declare"):
        interests = ""
    funding = dec.get("funding")
    funders = [f"{f.get('funder')}" + (f" ({f.get('award')})" if f.get("award") else "")
               for f in (funding if isinstance(funding, list) else []) if isinstance(f, dict) and f.get("funder")]
    if not interests and not funders:
        said = "None declared" if dec else "Not declared"
        return (f'<div class="panel-row interests-row"><h2 title="{INTERESTS_NOTE}">Conflicts of interest</h2>'
                f'<p class="small">{said}.</p></div>')
    rows = []
    if interests:
        if len(interests) > INTERESTS_SHOWN:
            cut = interests[:INTERESTS_SHOWN].rsplit(" ", 1)[0].rstrip(",;:")
            rows.append(f'<details class="small interests"><summary>{esc(cut)}… <span class="more">more</span>'
                        f'</summary><p>{pageview.linked(interests)}</p></details>')
        else:
            rows.append(f'<p class="small">{pageview.linked(interests)}</p>')
    if funders:
        rows.append(f'<p class="small">Funding: {esc("; ".join(funders))}</p>')
    return (f'<div class="panel-row interests-row"><h2 title="{INTERESTS_NOTE}">Conflicts of interest</h2>'
            f'{"".join(rows)}</div>')


INTERESTS_NOTE = ("Competing interests and funding, as the authors declare them, for readers to weigh. Not part of "
                  "the score.")


def number(v):
    """How a page writes a number of the claimset: at most four decimal places, so that values that look the same are
    not different in any way that matters; trailing zeros dropped, and a value that rounds to zero written 0.0000 so
    that it does not read as exactly zero. Whole numbers as the file gives them. The published file keeps every
    digit (and a rounded table cell shows the exact value as its title)."""
    if isinstance(v, bool) or not isinstance(v, float) or v != v or v in (float("inf"), float("-inf")) \
            or v.is_integer():
        return None
    text = f"{v:.4f}"
    return "0.0000" if float(text) == 0 else text.rstrip("0").rstrip(".")


#: The contents' first entry: back to the top of the page.
TOC_TOP = '<li><a class="toc-top" href="#top">\u2191 Top</a></li>'


#: Icons for the people and agents who wrote a claimset (inline SVG: no image to load), in the text's colour, each named
#: for screen readers and on hover. Guarantors are named without one (design §7.4).
ICON = {
    "agent": ('<svg class="who-icon" viewBox="0 0 16 16" width="15" height="15" role="img" aria-label="AI agent">'
              '<title>AI agent</title><path d="M8 1.5v2.2M4.5 4.5h7a1.5 1.5 0 0 1 1.5 1.5v5.5a1.5 1.5 0 0 1-1.5 1.5'
              'h-7A1.5 1.5 0 0 1 3 11.5V6a1.5 1.5 0 0 1 1.5-1.5zM1.5 8v2M14.5 8v2M6 10.8h4" fill="none" '
              'stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><circle cx="6" cy="8" r="1" '
              'fill="currentColor"/><circle cx="10" cy="8" r="1" fill="currentColor"/><circle cx="8" cy="1.5" r="1" '
              'fill="currentColor"/></svg>'),
    "human": ('<svg class="who-icon" viewBox="0 0 16 16" width="15" height="15" role="img" aria-label="Person">'
              '<title>Person</title><circle cx="8" cy="5" r="2.8" fill="none" stroke="currentColor" '
              'stroke-width="1.4"/><path d="M2.5 14.5c.6-3 2.8-4.6 5.5-4.6s4.9 1.6 5.5 4.6" fill="none" '
              'stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>'),
}


ORCID_ID = re.compile(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]")


#: How the header marks a person an entry names, by what they said of it on the site (design §4.5, *People named*).
NAMED_TITLES = {None: "Named by the responsible researcher; not yet confirmed by this person",
                "confirmed": "Confirmed taking part", "declined": "Says they did not take part"}


def _said(c, named, shown):
    """`shown` (a person's markup) marked by what they said of the entry, when the site gives `named` ({orcid:
    {"state", "credit_roles", "note"}}): grey until they answer, a tick and their roles and note on hover once they
    confirm, and a note in words when they say they did not take part. Without `named` (claimset preview), unchanged;
    a person without an ORCID iD cannot answer and is not marked."""
    orcid = c.get("orcid") if isinstance(c.get("orcid"), str) else None
    if named is None or orcid is None or c.get("type") == "agent":
        return shown
    said = named.get(orcid) if isinstance(named.get(orcid), dict) else {}
    state = said.get("state") if said.get("state") in ("confirmed", "declined") else None
    title = NAMED_TITLES[state]
    if state == "confirmed":
        roles = [r for r in said.get("credit_roles") or [] if isinstance(r, str)]
        if roles:
            title += ", as " + ", ".join(pageview.CREDIT_NAMES.get(r, r) for r in roles)
        if isinstance(said.get("note"), str) and said["note"].strip():
            title += ". " + said["note"].strip()
    cls = {None: "named-unconfirmed", "confirmed": "named-confirmed", "declined": "named-declined"}[state]
    mark = ('<span class="named-mark" aria-hidden="true">\u2713</span>' if state == "confirmed" else
            ' <span class="cs-label">· says they did not take part</span>' if state == "declined" else "")
    return f'<span class="{cls}" title="{esc(title)}">{shown}{mark}</span>'


def person(c, where, models=None, named=None):
    """How a person or agent is shown in a claimset's header (claimset's render_parts `person`, design §7.4): a
    guarantor by name, linked to their page on EntryLib, with their ORCID link; an author with an icon, a robot for
    an agent (named with its model, pageview.agent_name, and its label) and a person for a human. Everything from
    the file is escaped."""
    orcid = c.get("orcid") if isinstance(c.get("orcid"), str) and ORCID_ID.fullmatch(c["orcid"]) else None
    name = esc(c.get("name") or ("an AI agent" if c.get("type") == "agent" else ""))
    verified = (' orcid-verified" title="ORCID verified: they signed in with this ORCID iD to publish the entry'
                if where == "guarantor" else "")
    ident = (f' <span class="orcid-wrap">(<a class="orcid{verified}" '
             f'href="https://orcid.org/{orcid}">{orcid}</a>)</span>') if orcid else ""
    if where == "guarantor":
        return (f'<a class="guarantor-link" href="/people/{orcid}">{name}</a>' if orcid else name) + ident
    if c.get("type") == "agent":
        label = c.get("label") if isinstance(c.get("label"), str) and c["label"].strip() else None
        ran = pageview.harness(c) if pageview.model_names(c, models) else None
        tip = f' title="Run in {esc(ran)}"' if ran else ""             # the header: the model; the harness on hover
        return (f'<span class="who"{tip}>{ICON["agent"]}{esc(pageview.agent_name(c, models))}'
                + (f' <span class="cs-label">· {esc(label.strip())}</span>' if label else "")
                + (f' <span class="cs-label">in {esc(ran)}</span>' if ran and where == "credit" else "")
                + "</span>")
    return _said(c, named, f'<span class="who">{ICON["human"]}{name}{ident}</span>')


def _agents(agents, models=None):
    """The agents a claimset was written with, each name once with all its labels ("Claude Opus 5.5 · drafting,
    correction"; design §7.4, *A leaner entry page*), in the order they first appear; the harness on hover."""
    groups = {}
    for c in agents:
        groups.setdefault(pageview.agent_name(c, models), []).append(c)
    out = []
    for name, group in groups.items():
        labels = []
        for c in group:
            label = c.get("label").strip() if isinstance(c.get("label"), str) and c["label"].strip() else None
            if label and label not in labels:
                labels.append(label)
        ran = next((pageview.harness(c) for c in group if pageview.model_names(c, models) and pageview.harness(c)),
                   None)
        tip = f' title="Run in {esc(ran)}"' if ran else ""
        out.append(f'<span class="who"{tip}>{ICON["agent"]}{esc(name)}'
                   + (f' <span class="cs-label">· {esc(", ".join(labels))}</span>' if labels else "") + "</span>")
    return out


def byline(role, people, models=None, named=None):
    """The header's lines of people (claimset's render_parts `byline`, design §7.4): the guarantor as the responsible
    researcher, then people as authors and AI agents as what the claimset was written with. A converted claimset's
    source authors keep the package's line."""
    if role == "guarantor":
        return "Responsible researcher: " + ", ".join(person(g, "guarantor") for g in people)
    if role == "authors":
        humans = [c for c in people if c.get("type") != "agent"]
        agents = [c for c in people if c.get("type") == "agent"]
        lines = ([f'<span class="byline-part">Authors: {", ".join(person(c, "author", models, named) for c in humans)}'
                  '</span>']
                 if humans else [])
        if agents:
            lines.append('<span class="byline-part">Written with: '
                         f'{", ".join(_agents(agents, models))}</span>')
        return " ".join(lines)
    return None


def render(doc, file_url=None, ref_text=None, scores=None, pages=(), claim=None, cited=None, named=None):
    """The claimset package's page view of `doc`, with the site's choices: how numbers are written, how people are
    shown, how references given by DOI are written out, what marks a claim (its score and dots, and its novelty,
    design §7.6) and which claims link to a page of their own (`pages`, the current version's principal claims,
    design §7.8). `claim`: the one claim a claim's page shows, whose main evidence keeps its small tables open
    (design §7.4, *Tables*). `cited`: what the site knows of the entries the claimset cites claims and definitions
    from, by target ({"latest": 7}, {"status": "retracted"}; design §7.4, *Cited claims and definitions*). `doc` is
    read with the values a file of v0.48 or later writes once (format.derived), as every entry point here reads it.
    `named`: what the people the entry names said of it on the site, {orcid: {"state", "credit_roles", "note"}}
    (design §4.5, *People named*); given, each person but the guarantor is marked by it (_said)."""
    doc = fmt.derived(doc)
    key = refs.url_key(fmt.entry_of(doc).get("id"))
    extra = {"ref_text": ref_text} if ref_text else {}
    if cited:
        extra["cited"] = cited
    if claim is not None:
        extra["claim"] = claim
    return pageview.render_parts(doc, file_url=file_url, number=number,
                                 person=lambda c, where: person(c, where, doc.get("models"), named),
                                 marker=score_html.marker(scores),
                                 claim_url=lambda cid: f"/p/{key}/{cid}" if cid in pages else None,
                                 byline=lambda role, people: byline(role, people, doc.get("models"), named),
                                 **extra)


def contents(sections, more="", doc=None):
    """The contents of a page: back to the top, then the package's sections (id, title, count) and `more`. With
    `doc`, Evidence counts its evidence and its arguments apart, as the entry's card does (UX audit, issue 9)."""
    def count(sid, c):
        warrants = len((doc or {}).get("warrants") or [])
        if sid == "evidence" and warrants and isinstance(c, int) and c > warrants:
            return f"{c - warrants} · {warrants} argument{'s' if warrants != 1 else ''}"
        return c
    return ('<nav class="cs-toc" aria-label="Sections of this page"><p class="cs-toc-title">On this page</p><ol>'
            + TOC_TOP + "".join(f'<li><a href="#{sid}">{esc(t)}</a>'
                                + (f' <span class="count">{esc(count(sid, c))}</span>' if c else "")
                                + "</li>" for sid, t, c in sections) + f"{more}</ol></nav>")


def not_claimed(doc):
    """The section *Not claimed* (design §7.6): the claimset's planned proofs that give no claim of their own and went into
    no claim (claimset §3.1.1, `exploration.not_claimed` without `into`), or went into a claim of another entry
    (`because: moved`), one item each; those with `into` a claim of the file are shown under their claims
    (page.earlier_block). (html, count of what it lists); ("", 0) when it lists nothing."""
    doc = fmt.derived(doc)
    entries = pageview.not_claimed_entries(doc)
    items = [x for x in entries if not x.get("into") or x.get("because") == "moved"]   # moved: into another entry
    if not items:
        return "", 0
    P = pageview._Claimset(doc)
    under = (" Earlier wordings and merged hypotheses are shown under their claims."
             if len(items) < len(entries) else "")
    return ('<section class="cs-section" id="not-claimed"><h2>Not claimed</h2><p class="small">Planned proofs that '
            f'give no claim of their own; the lab record has each with its reason.{under}</p>'
            '<ul class="cs-not-claimed">'
            + "".join(pageview.not_claimed_item(x, P.text, P.lab_record, P.hypotheses, cited=P.cited_link)
                      for x in items)
            + "</ul></section>",
            len(items))


#: The views of an entry's page: its write-up, to read the argument, and its record, to check it (design §7.4).
VIEWS = ("write-up", "record")


def view_switch(key, view, writeup_href=None, record_href=None, what="entry"):
    """The two views of an entry's current version (design §7.4, *Write-up*): the write-up, to read the argument, and
    the record, to check it. `view`: the one this page is, "write-up" or "record". A preview gives its own two
    addresses (design §4.2); a claim's page (`what` "claim") its own (§7.4, *A leaner entry page*)."""
    def one(name, value, href, tip):
        here = ' aria-current="page"' if view == value else ""
        return f'<a href="{esc(href)}"{here} title="{tip}">{name}</a>'
    claim = what == "claim"
    return (f'<nav class="view-switch" aria-label="Views of this {what}">'
            + one("Write-up", "write-up", writeup_href or f"/p/{key}", "The claim as the write-up shows it" if claim
                  else "The claims in reading order, each with its proof or evidence")
            + one("Record", "record", record_href or f"/p/{key}/record", "The claim and everything it rests on"
                  if claim else "Every object of the claimset: definitions, claims, evidence, artefacts")
            + "</nav>")


#: The sections of the record page that the write-up keeps as they are, after its own.
WRITEUP_KEEPS = ("assumptions", "limitations", "questions", "references")


def _writeup_body(doc, parts, record, more, *, file_url=None, ref_text=None, scores=None, claim_url=None,
                  cited=None):
    """The paper view's own part (design §7.4, *Write-up*), for a published paper and for a preview (§4.2):
    (the opening: the Summary that stands with the header; the contents; the sections from the Summary on, in
    order, as a list of HTML; `writeup.render`'s result, whose `extra` the page appends). `parts`: the record's
    `render_parts`; `record`: the address of the record of the same version; `more`: the contents' entries after
    the sections (Score, Not claimed, Versions); `cited`: what the site knows of the cited entries (`render`)."""
    doc = fmt.derived(doc)
    view = writeupview.render(doc, record, file_url=file_url, ref_text=ref_text, number=number, scores=scores,
                            claim_url=claim_url, cited=cited)
    blocks = dict(parts.get("blocks") or {})
    titles = {sid: (title, c) for sid, title, c in parts.get("sections") or []}
    summary = _summary(doc)
    if "brief" in blocks and 'class="cs-summary"' in blocks["brief"]:
        del blocks["brief"]
    if summary and "summary" not in blocks:
        blocks["summary"] = (f'<section class="cs-section" id="summary"><h2>Summary</h2>'
                             f'<p class="cs-summary">{plain_html(summary)}</p></section>')
    body, shown = [], []

    def keep(sid):
        if sid in blocks:
            old, c = titles.get(sid, (PAGE_SECTIONS.get(sid, sid), 0))
            title = PAGE_SECTIONS.get(sid, old)
            body.append(_retitle(blocks[sid], old, title))
            shown.append((sid, title, c, ""))
    # No Highlights: the write-up marks the highlighted claims where they stand ("key claim"), and nowhere else.
    # The Summary stands with the header and the claims follow directly below it, in one column of text; the panel
    # and under it the contents are in a rail to its right (decided 18 November 2026).
    keep("summary")
    opening = "".join(body)
    body.clear()
    names = {c["id"]: " ".join(c["name"].split()) for c in doc.get("claims") or []
             if isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("name"), str)}
    def band(cid):                                       # a claim's Support band, as its heading shows it
        per = scores.get("claims") if isinstance(scores, dict) else None
        sc = per.get(cid) if isinstance(per, dict) else None
        b = sc.get("band") if isinstance(sc, dict) and sc.get("band") in score_html.BANDS else None
        if not b:
            return ""
        return (f' class="band-{b}" title="{esc(score_html.NAME)} {esc(sc.get("score"))}, '
                f'{esc(score_html.BANDS[b].lower())}"')

    def by_name(cids):              # claims in the contents: the ID, then the name, in the colour of its heading
        return '<ol class="pv-toc">' + "".join(
            f'<li><a href="#{esc(cid)}"{band(cid)}><span class="pv-toc-id">{esc(cid)}</span> '
            f'<span>{textview.html(names.get(cid, ""))}</span></a></li>' for cid in cids) + "</ol>"
    for sid, title, c, block in view["sections"]:
        body.append(block)
        inner = ""
        if sid == "claims" and view.get("parts"):
            # The claimset's sections (design §7.4, *Sections*): each an entry whose title opens the list of its claims,
            # closed until the reader opens it; the arrow beside the title leads to the section's heading. Every
            # claim is under its section, so there is no list of all the claims by name.
            inner = '<ol class="pv-toc-parts">' + "".join(
                f'<li class="pv-toc-sec"><details><summary>{esc(t)}</summary>{by_name(cids)}</details>'
                f'<a class="pv-toc-go" href="#{esc(pid)}" title="Go to this section" '
                f'aria-label="Go to the section {esc(t)}">\u2192</a></li>'
                for pid, t, cids in view["parts"]) + "</ol>"
        elif sid == "claims" and names:                  # no sections: the claims by name, in the contents
            cids = re.findall(r'<article class="pv-claim" id="(C[0-9]+)"', block)
            # folded: a claimset may have dozens of claims, and the contents would run off the screen
            inner = f'<details class="pv-toc-fold"><summary>The claims by name</summary>{by_name(cids)}</details>'
        shown.append((sid, title, c, inner))
    for sid in WRITEUP_KEEPS:
        keep(sid)
    # the corrections are not a section of the write-up: its links to them (the header's places, a claim's "Why")
    # open each in a pop-up (page.js), which shows it from here
    if "corrections" in blocks:
        body.append(_popup_only(parts, "corrections"))
    nav = ('<nav class="cs-toc" aria-label="Sections of this page"><p class="cs-toc-title">On this page</p><ol>'
           + TOC_TOP + "".join(f'<li><a href="#{sid}">{esc(t)}</a>'
                               + (f' <span class="count">{esc(c)}</span>' if c else "") + inner + "</li>"
                               for sid, t, c, inner in shown) + more + "</ol></nav>")
    return opening, nav, body, view


def preview_main(doc, *, base_url, bar, statement, scores=None, title="Confirm a submission", view="write-up",
                 writeup_href="?", record_href="?view=record", file_url=None, cited=None):
    """The consent page (design §4.2): the claimset's page as it will be published, from the same parts as a published
    one, marked as a preview. As on a published entry, it opens on the write-up (`view` "write-up": the claims in
    reading order, each with its proof or evidence, §7.4) and its switch leads to the record (`view` "record": every
    object by kind, with the Score), each at its own address on the consent page (`writeup_href`, `record_href`). `bar`
    is HTML: the Confirm button, or what has to come first, kept at the top while the guarantor reads; `statement` is
    HTML: what confirming means. A preview has no identifier, version, citation or files of its own yet: it shows
    none, and links to no claim page. `file_url`: where its figures are shown from (previews.file_url). `cited`: what
    the site knows of the entries it cites claims and definitions from (`render`)."""
    d = fmt.derived(doc)
    # the renderer names claims by the entry's identifier; a preview has none yet, so it takes one that links nowhere
    # (in a file of v0.46 or earlier, the identifier is `paper.id`; from v0.47, `entry.id`), in a copy: `doc` is
    # left as it is
    where = "paper" if isinstance(d.get("paper"), dict) else "entry"
    holder = d.get(where, {})
    if isinstance(holder, dict) and "id" not in holder:
        d = fmt.replaced(d, where, dict(holder, id=PREVIEW_ID))
    parts = render(d, file_url, None, scores, (), cited=cited)
    unclaimed, n_unclaimed = not_claimed(d)
    more = (('<li><a href="#score">Score</a></li>' if scores else "")
            + (f'<li><a href="#not-claimed">Not claimed</a> <span class="count">{n_unclaimed}</span></li>'
               if n_unclaimed else ""))
    top = ["Preview: not published yet"] + ([esc(subfield_name(d))] if subfield_name(d) else [])
    panel = (f'<aside class="panel" aria-label="About this entry">'
             f'{score_html.panel_rows(scores, parts.get("lights"), d.get("claims"))}{_interests_row(d)}'
             '<div class="panel-row"><h2>Cite</h2><p class="small">The identifier and the citation are given when '
             "it is published.</p></div></aside>")
    view = "record" if view == "record" else "write-up"
    switch = view_switch("", view, writeup_href, record_href)
    header = (f'<div class="notice preview-note">{statement}</div>{switch}'
              f'<p class="entry-top">{" · ".join(top)}</p>{parts["header"]}{_origin_line(d, parts["origin"], None)}')
    bar_html = f'<div class="preview-bar" role="region" aria-label="Confirm this submission">{bar}</div>'
    if view == "record":
        body, sections = page_sections(parts, d)
        nav = contents(sections, more, d)
        main = (f'{bar_html}<div class="cs-page entry preview" data-rail><div class="cs-header entry-header">'
                f'{header}</div><div class="entry-rail">{panel}{nav}</div>'
                f'<article class="cs-body">{body}{score_html.section(scores)}{unclaimed}</article></div>')
    else:
        opening, nav, body, pv = _writeup_body(d, parts, record_href, more, scores=scores, file_url=file_url,
                                               cited=cited)
        main = (f'{bar_html}<div class="cs-page entry preview" data-view="write-up"><div class="cs-header entry-header">'
                f'{header}<div class="pv-opening">{opening}</div></div>'
                f'<div class="entry-rail">{panel}{nav}</div>'
                f'<article class="cs-body">{"".join(body)}{score_html.section(scores)}{unclaimed}{pv["extra"]}'
                f'</article></div>')
        # what only the record holds (evidence, an artefact): a link to it leads to the record of the preview
        here = set(re.findall(r'\bid="([^"]+)"', main))
        main = re.sub(r'href="#([^"]+)"',
                      lambda m: m.group(0) if m.group(1) in here or m.group(1) == "top"
                      or f"#{m.group(1)}".startswith((writeup_href, record_href))
                      else f'href="{esc(record_href)}#{m.group(1)}"', main)
    return main


#: The identifier a preview renders under, before it has one: it is never shown or linked.
PREVIEW_ID = "entrylib:0000.000000"


#: The entry page's sections, in EntryLib's order and under EntryLib's names (design §7.4). The package renders each
#: section (`render_parts` blocks); which ones the page shows, in what order and what they are called is the site's.
#: `brief` is the id older claimset releases (< 0.41.12) gave the highlights. A section the package adds later and
#: this table does not name is shown after these, under the package's title.
PAGE_SECTIONS = {"summary": "Summary", "highlights": "Highlights", "brief": "Highlights", "context": "Context",
                 "definitions": "Definitions", "assumptions": "Assumptions", "principal": "Principal claims",
                 "supporting": "Supporting claims", "evidence": "Evidence", "limitations": "Limitations",
                 "questions": "Open questions", "cited-claims": "Cited claims", "cited-definitions": "Cited definitions",
                 "references": "References", "artefacts": "Artefacts"}


def _retitle(block, old, new):
    """A package section under another title: only its own heading changes."""
    return block if old == new else block.replace(f"<h2>{old}</h2>", f"<h2>{esc(new)}</h2>", 1)


def page_sections(parts, doc):
    """The entry page's body and its contents' entries [(id, title, count)], from the package's blocks in
    PAGE_SECTIONS's order and names. The authors' summary comes first: from the package (claimset ≥ 0.41.12), or else
    written here from `study.summary`; an older package that put it In brief in place of the highlights loses that
    block, since the summary is already shown."""
    blocks = dict(parts.get("blocks") or {})
    titles = {sid: (title, n) for sid, title, n in parts.get("sections") or []}
    if not blocks:                                      # a package without blocks: its body, as it is
        return parts.get("body", ""), list(parts.get("sections") or [])
    summary = _summary(doc)
    if "brief" in blocks and 'class="cs-summary"' in blocks["brief"]:
        del blocks["brief"]
    if summary and "summary" not in blocks:
        blocks["summary"] = (f'<section class="cs-section" id="summary"><h2>Summary</h2>'
                             f'<p class="cs-summary">{plain_html(summary)}</p></section>')
        titles["summary"] = ("Summary", 0)
    order = [sid for sid in PAGE_SECTIONS if sid in blocks] + [sid for sid in blocks if sid not in PAGE_SECTIONS]
    out, shown = [], []
    for sid in order:
        old, n = titles.get(sid, (PAGE_SECTIONS.get(sid, sid), 0))
        title = PAGE_SECTIONS.get(sid, old)
        out.append(_retitle(blocks[sid], old, title))
        shown.append((sid, title, n))
    return "\n".join(out), shown


def _popup_only(parts, sid):
    """A section of the package's blocks held only for the pop-ups that show its items (page.js), not shown in the
    page: the corrections, on the write-up and a claim's page."""
    block = (parts.get("blocks") or {}).get(sid)
    return f'<div class="cs-popup-only" hidden>{block}</div>' if block else ""
