"""Page-local review cues for clauses that often wrap over several lines."""
import re
from bisect import bisect_right

# Bounded gaps permit wrapped text and numbered cross-references, not new sentences.
GAP = r"(?:[^.!?]|\.(?=\d))"
LAW = (
    r"\b(?:governed (?:exclusively |solely )?by|governed (?:and |, )?construed|"
    r"construed (?:under|according to|in accordance with)|interpreted (?:under|according to|in accordance with)|"
    r"construed and enforced|governed in all respects|controlled by|governing law (?:is|shall be))\b"
    r"[^.?!]{0,120}?\blaws?\b|\blaws? of [^.?!]{1,75}?\b(?:shall |will )?(?:govern|apply to|control)\b"
    r"|\b(?:governed|construed) (?:under|by|in accordance with) (?:the )?(?:laws?|legislation) of\b"
    r"|\b(?:governing law|choice of law)\s*[:–-]\s*[A-Za-z]{3,}"
)

IP = (r"\b(?:intellectual property|IP(?:R)?s?|patents?|copyrights?|inventions?|"
      r"trademarks?|domain names?|URLs?|deliverables?|work products?|works? of authorship|"
      r"improvements?|new technolog(?:y|ies)|source code|designs?)\b")
ASSIGN = (r"\b(?:(?:hereby|shall|will|agrees? to|does|must|undertakes? to) "
          r"(?:(?:irrevocably|promptly|further|exclusively) )?(?:assign|transfer|convey)s?|"
          r"assigns|transfers|conveys|required to assign|assign all|transfer all)\b")
OWN = (r"\b(?:shall|will|must) (?:automatically |immediately |exclusively |jointly |at all times )?"
       r"(?:be (?:solely |jointly |exclusively )?(?:owned by|assigned to|transferred to)|"
       r"(?:be|become) (?:the |our |your |its )?(?:sole |exclusive |joint |sole and exclusive )?"
       r"(?:property|rights) (?:of|and)|vest in|belong to)\b")
IP_TRANSFER = (
    rf"{ASSIGN}{GAP}{{0,170}}?(?:{IP}|\bright[s]?,? title (?:and|&) interest\b)"
    rf"|{IP}{GAP}{{0,200}}?(?:{OWN}|\b(?:hereby assigns?|shall assign|will assign)\b)"
    rf"|\b(?:shall|will) (?:exclusively |solely |jointly )?own (?!and retain|its (?:own|respective)|their respective)(?:all |any )?{GAP}{{0,100}}?{IP}"
    r"|\b(?:appoints?|appointed|designates?|designated)\b[^.]{1,80}?\bcopyright holder\b"
    r"|\bworks? (?:made )?for hire\b|\bownership (?:shall |will )?transfer[s]?\b"
)

LIABLE = (r"\b(?:in no event [^.]{0,100}?(?:liable|liability|damages)|neither party [^.]{0,78}?(?:shall|will) be liable|"
          r"(?:maximum|aggregate|total) liability|(?:shall|will) (?:not be liable|have no liability))\b")
UNLIMITED = (
    r"\b(?:unlimited|uncapped) (?:liabilit(?:y|ies)|indemnity)(?! compan)|\bwithout limitation of liability\b"
    r"|\bliability (?:is|shall be|will be|remains) (?:unlimited|uncapped|not limited|not capped)\b"
    r"|\b(?:no (?:monetary )?(?:cap|limit(?:ation)?) (?:on|to)|nothing [^.]{0,65}?(?:limit|exclude)) "
    r"[^.]{0,55}?\bliability\b"
    rf"|\b(?:limitations?|exclusions?|liability caps?|caps? on liability|foregoing sentence)\b"
    rf"{GAP}{{0,90}}?\b(?:shall|will|does|do) not(?:, however,)? (?:apply to|apply with respect to|limit|restrict|extend to)\b"
    rf"{GAP}{{0,105}}?\b(?:indemnif\w*|claims?|liability|damages|obligations?|fraud|breach\w*|negligence|misconduct)\b"
    rf"|\b(?:except (?:for |under |with |in |to the extent |as (?:to |provided in (?:article|section))|\()|excluding liability for|other than (?:for |in )(?=claims|breach|fraud|liability))"
    rf"{GAP}{{0,450}}?{LIABLE}"
    rf"|\bnothing (?:in|contained in) {GAP}{{0,90}}?\b(?:limit|restrict|exclude)\b{GAP}{{0,80}}?\b(?:damages|liability)\b"
    rf"|\b(?:liability|indemnification obligations?) {GAP}{{0,90}}?\b(?:shall |will |is |are )?not (?:be )?subject to (?:the |any )?(?:cap|limit)"
)

PATTERNS = {k: re.compile(v, re.I) for k, v in (
    ("Governing law", LAW), ("IP assignment", IP_TRANSFER), ("Uncapped liability", UNLIMITED)
)}
NEGATIVE = re.compile(r"\b(?:no|not|never|neither|excluding|without|not a|not be|not constitute|not deemed|not provide for|not accept|no provision for)\s+$", re.I)


def matches(pattern, pages):
    """Keep one excerpt per matching starting segment, with original page numbering."""
    found = []
    for page, first, lines in pages:
        clean = [" ".join(line.split()) for line in lines]
        text = " ".join(clean)
        starts, pos = [], 0
        for line in clean:
            starts.append(pos)
            pos += len(line) + 1
        previous = -1
        for m in pattern.finditer(text):
            if NEGATIVE.search(text[max(0, m.start()-35):m.start()]):
                continue
            if pattern is PATTERNS["IP assignment"] and re.search(
                r"\b(?:does|will|shall|do|may) not (?:hereby |be )?(?:assign|transfer|convey|vest|own|a work)|"
                r"\b(?:no|without) (?:assignment|transfer) of\b", m.group(), re.I
            ):
                continue
            segment = bisect_right(starts, m.start()) - 1
            if segment == previous:
                continue
            last = bisect_right(starts, m.end()-1) - 1
            lo = max(starts[segment], m.start()-100)
            hi = min(starts[last]+len(clean[last]), lo+750)
            found.append({"segment": first+segment, "quote": text[lo:hi],
                          **({"page": page} if page is not None else {})})
            previous = segment
    return found
