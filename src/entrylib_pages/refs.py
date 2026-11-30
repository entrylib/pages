"""What a page needs to name a claimset and the paper it restates: the key of its addresses on EntryLib, and the DOI
or address of the published paper. Pure functions of the file; nothing here reads the network."""

import re
import urllib.parse

#: A claimset's identifier on EntryLib, provisional or as a DOI (claimset spec §7): what its addresses are made from.
ID_RE = re.compile(r"^(?:doi:10\.\d{4,9}/claimset\.|entrylib:)(\d{4})\.(\d{6,})$")
DOI = re.compile(r"^10\.\d{4,9}/\S+$")


def year_number(concept_id):
    """(year, number) of a claimset identifier, DOI or provisional."""
    m = ID_RE.match(concept_id or "")
    if not m:
        raise ValueError(f"not a claimset identifier: {concept_id!r}")
    return int(m.group(1)), int(m.group(2))


def url_key(concept_id):
    """The part of EntryLib's addresses that names a claimset: `2026.000001` (/p/2026.000001.json)."""
    year, number = year_number(concept_id)
    return f"{year}.{number:06d}"


def _clean(value):
    """A DOI from the forms a claimset uses: `10.x/y`, `doi:10.x/y`, `https://doi.org/10.x/y`."""
    if not isinstance(value, str):
        return None
    v = value.strip()
    v = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", v, flags=re.I)
    v = urllib.parse.unquote(v).strip().lower()
    return v if DOI.match(v) else None


def doi(doc):
    """The DOI of the published paper this claimset restates, or None."""
    paper = doc.get("paper") or {}
    if paper.get("origin") == "converted":
        cf = paper.get("converted_from") or {}
        return _clean(cf.get("source_id")) if cf.get("id_type") == "doi" else None
    pub = paper.get("published_as")
    if isinstance(pub, dict) and pub.get("id_type") in (None, "doi"):
        found = _clean(pub.get("id"))
        if found:
            return found
    for a in doc.get("artefacts") or []:
        if isinstance(a, dict) and a.get("kind") == "manuscript":
            found = _clean(a.get("uri"))
            if found:
                return found
    return None


def own_paper(doc):
    """The paper its authors converted into this claimset (a native claimset with `paper.published_as`, or, before
    that field, a `manuscript` artefact with its DOI or other address in `uri`): (address or None, description), or
    None."""
    pub = (doc.get("paper") or {}).get("published_as")
    if isinstance(pub, dict) and pub.get("id"):
        doi_ = doi({"paper": {"published_as": pub}})
        href = f"https://doi.org/{doi_}" if doi_ else (pub["id"] if str(pub["id"]).startswith("https://") else None)
        named = next((str(a.get("description")) for a in doc.get("artefacts") or []
                      if isinstance(a, dict) and a.get("kind") == "manuscript" and a.get("description")), None)
        return href, named or (f"doi:{doi_}" if doi_ else str(pub["id"]))
    for a in doc.get("artefacts") or []:
        if isinstance(a, dict) and a.get("kind") == "manuscript":
            uri = a.get("uri") if isinstance(a.get("uri"), str) else ""
            href = uri if uri.startswith(("https://", "http://")) else (
                f"https://doi.org/{uri[4:]}" if uri.startswith("doi:") else None)
            return href, str(a.get("description") or uri or "")
    return None
