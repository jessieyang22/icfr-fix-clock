"""Pull Item 9A (Controls and Procedures) out of a 10-K and read management's ICFR conclusion.

status() returns one of:
  "mw"     management says ICFR was not effective / a material weakness exists at year end
  "clean"  management says ICFR was effective (including "previously reported weakness remediated")
  "none"   no management ICFR conclusion found (newly public companies are exempt, or parse failed)
"""
import re

import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

HEAD9A = re.compile(r"item\s*9\s*a\s*[.:\-\u2013\u2014]?\s*\(?\s*controls\s+a\s*n\s*d\s+procedures", re.I)
ITEM9B = re.compile(r"item\s*9\s*b\b", re.I)
XREF = re.compile(r"(see|in|under|to|and|of|at)\s*[\"']?\s*(part\s+ii,?\s*)?$", re.I)


def html_to_text(html):
    # Drop inline XBRL hidden header blocks, then flatten to text.
    html = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", html)
    soup = BeautifulSoup(html, "lxml")  # noqa
    for t in soup(["script", "style"]):
        t.decompose()
    text = soup.get_text(" ")
    text = text.replace("\xa0", " ").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text)


def item9a(text):
    """The Item 9A section: the last 'Item 9A Controls and Procedures' heading that is not a
    cross-reference ('see Item 9A...') and has an 'Item 9B' heading within 60k characters after it.
    The table of contents entry is skipped because its span is tiny. When the section repeats its
    heading on each page ("Item 9A (continued)"), the longest span wins, which starts at the first page."""
    best = ""
    for m in HEAD9A.finditer(text):
        if XREF.search(text[max(0, m.start() - 25):m.start()]):
            continue
        end = ITEM9B.search(text, m.end(), m.end() + 60000)
        if not end:
            continue
        seg = text[m.start():end.start()]
        if len(seg) > 400 and len(seg) > len(best):
            best = seg
    return best


NEG = re.compile(
    r"(internal control over financial reporting|icfr)[^.]{0,200}?\b(was|were|is|are|remained|remains)\s+(not effective|ineffective)"
    r"|did not maintain effective internal control over financial reporting"
    r"|(not effective|ineffective)[^.]{0,120}?internal control over financial reporting",
    re.I)
POS = re.compile(
    r"(internal control over financial reporting|icfr)[^.]{0,200}?\b(was|were|is|are)\s+effective"
    r"|maintained,? in all material respects,? effective internal control over financial reporting"
    r"|maintained effective internal control over financial reporting",
    re.I)
HYPO = re.compile(r"\b(if|could|may|might|would|cannot assure|no assurance)\b", re.I)


def _sentences(seg):
    return re.split(r"(?<=[.;])\s+", seg)


EXISTS = re.compile(
    r"material weakness(es)?\s+(exist|exists|existed)\b"
    r"|(constitute|constitutes|constituted|represent|represents|considered to be)\s+(a\s+)?material weakness"
    r"|(not effective|ineffective)[^.]{0,200}material weakness"
    r"|(aforementioned|following) material weakness"
    r"|(?<!previously )(?<!had )identified (the following |a |two |three |certain )?material weakness(es)? (in|as of)",
    re.I)
MGMT = re.compile(r"management'?s? (annual )?report on internal control", re.I)


def _verdict(sentence):
    m = NEG.search(sentence)
    if m and not HYPO.search(sentence[:m.end()]):
        return "mw"
    m = POS.search(sentence)
    if m and not HYPO.search(sentence[:m.end()]):
        return "clean"
    return None


def status(seg):
    """First ICFR conclusion after the 'Management's Report on Internal Control' heading decides.
    If there is no such heading, any not-effective conclusion wins over an effective one."""
    if not seg:
        return "none"
    heads = [m.end() for m in MGMT.finditer(seg)]
    if heads:
        for s in _sentences(seg[heads[0]:]):
            v = _verdict(s)
            if v:
                return v
    verdicts = {_verdict(s) for s in _sentences(seg)}
    if "mw" in verdicts:
        return "mw"
    if "clean" in verdicts:
        return "clean"
    if EXISTS.search(seg):
        return "mw"
    return "none"


# Root-cause buckets for the material weakness description (multi-label keyword rules).
TAGS = {
    "itgc": r"information technology general control|\bitgcs?\b|user access|logical access|program change|change management|it general control|access to (financial|it) systems|information technology \(it\)|it environment",
    "seg_duties": r"segregation of duties|segregate (certain )?duties",
    "staffing": r"(lack|insufficient|did not have|limited|shortage)[^.]{0,80}(personnel|resources|accounting staff|expertise|complement)|technical accounting (expertise|knowledge)|sufficient complement",
    "close_process": r"financial close|period[- ]end|closing process|account reconciliation|journal entr|financial reporting process",
    "revenue": r"\brevenue\b",
    "income_tax": r"income tax",
    "inventory": r"\binventor(y|ies)\b",
    "complex_nonroutine": r"non-?routine|complex (accounting|transactions)|business combination|purchase price allocation|impairment",
    "review_precision": r"management review control|review controls?|level of precision|precise",
    "risk_assessment_coso": r"risk assessment|control environment|\bcoso\b|monitoring (activities|component)|tone at the top",
    "third_party_soc": r"service organization|soc 1|third[- ]party service provider",
}
TAGS = {k: re.compile(v, re.I) for k, v in TAGS.items()}


def mw_text(seg):
    """Sentences in Item 9A that talk about the material weakness itself."""
    out = [s for s in _sentences(seg) if re.search(r"material weakness|deficienc", s, re.I)]
    return " ".join(out)


def tags(seg):
    t = mw_text(seg)
    return sorted(k for k, rx in TAGS.items() if rx.search(t))


def remediation_claimed(seg):
    return bool(re.search(r"(has|have) been (fully )?remediated|remediation[^.]{0,60}(complete|was completed)|considered remediated", seg, re.I))
