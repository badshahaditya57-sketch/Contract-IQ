"""Page-local review cues for clauses that often wrap over several lines."""
import re
from bisect import bisect_right

# Bounded gaps permit wrapped text and numbered cross-references, not new sentences.
GAP = r"(?:[^.!?]|(?<=\d)\.(?=[a-z]\b|\d))"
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
      r"improvements?|artwork|logos?|illustrations?|new technolog(?:y|ies)|source code|designs?)\b")
ASSIGN = (r"\b(?:(?:hereby|shall|will|agrees? to|does|must|undertakes? to) "
          r"(?:(?:irrevocably|promptly|further|exclusively) )?(?:assign|transfer|convey)s?|"
          r"assigns|transfers|conveys|required to assign|assign all|transfer all)\b")
OWN = (r"\b(?:shall|will|must) (?:automatically |immediately |exclusively |at all times )?"
       r"(?:be (?:solely |exclusively )?(?:owned by|assigned to|transferred to)|"
       r"(?:be|become) (?:the |our |your |its )?(?:sole |exclusive |sole and exclusive )?"
       r"(?:property|rights) (?:of|and)|vest in|belong to)\b")
IP_TRANSFER = (
    rf"{ASSIGN}{GAP}{{0,170}}?(?:{IP}|\bright[s]?,? title (?:and|&) interest\b)"
    rf"|{IP}{GAP}{{0,200}}?(?:{OWN}|\b(?:hereby assigns?|shall assign|will assign)\b)"
    rf"|\b(?:shall|will) (?:exclusively |solely |jointly )?own (?!and retain|its (?:own|respective)|their respective)(?:all |any )?{GAP}{{0,100}}?{IP}"
    r"|\b(?:appoints?|appointed|designates?|designated)\b[^.]{1,80}?\bcopyright holder\b"
    r"|\bownership (?:(?:shall|will) transfer|transfers to)\b"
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

# Transfer can also be expressed through a vesting clause or a present conveyance.
# Require an asset near the verb. Do not treat a licence by itself as a transfer.
ASSET = (
    rf"(?:{IP}|\b(?:work[- ]products?|works?|developments?|creations?|discoveries|"
    r"materials?|documentation|software|know[- ]how|technology|innovations?|"
    r"derivative works?|trade secrets?|marks?|registrations?|domain[s]?|content|"
    r"logos?|artwork|modifications?|enhancements?|reports?|drawings?|specifications?|"
    r"applications?|feedback|ideas?|results?|inventions?|proprietary rights|"
    r"rights? (?:in|to) (?:the |any |all )?(?:product|program|brand|publication))\b)"
)
TITLE = r"\b(?:all (?:of )?(?:the )?rights? (?:in|to)|rights?,? title,? (?:and|&) interests?|ownership of)\b"
VEST = (
    r"\b(?:(?:shall|will|must|is to) (?:automatically |hereafter |upon creation |at all times )?"
    r"be(?:come)? |(?:is|are) (?:hereby |automatically ))"
    r"(?:(?:solely|wholly|exclusively|irrevocably|entirely) )?"
    r"(?:(?:owned|assigned|conveyed|transferred|vested) (?:solely |exclusively )?(?:by|in|to)|"
    r"(?:the |its |our |your )?(?:(?:sole|absolute|exclusive|sole and exclusive) )?property (?:of|and)|(?:your|our|its) (?:exclusive |sole )?property)\b"
)
IP_TRANSFER += (
    rf"|{ASSET}{GAP}{{0,185}}?{VEST}"
    rf"|\ball rights?\b{GAP}{{0,92}}?\b(?:publication|distribution|sale|exploitation)\b{GAP}{{0,80}}?{VEST}"
    rf"|\b(?:intellectual property|ownership|rights?)\b{GAP}{{0,83}}?\b(?:shall|will) (?:automatically |exclusively )?vest (?:exclusively |solely )?in\b"
    rf"|{ASSET}{GAP}{{0,185}}?\b(?:shall|will|automatically|hereby) (?:vest(?: exclusively)? in|belong (?:exclusively |solely )?to)\b"
    rf"|\b(?:shall|will) (?:be|become),? (?:the )?(?:sole |sole and exclusive |exclusive |joint )?owner[s]? of\b{GAP}{{0,130}}?{ASSET}"
    rf"|\b(?:shall|will) (?:solely |exclusively |jointly )?own (?!and retain|its (?:own|respective)|their respective){GAP}{{0,80}}?{TITLE}"
    rf"|\b(?:and|to|hereby|does|shall|will|must) (?:irrevocably |promptly |absolutely |immediately )?(?:assign|transfer|convey)(?! (?:this agreement|the agreement|funds|money))\b{GAP}{{0,200}}?(?:{TITLE}|{ASSET})"
    rf"|\b(?:assign,? transfer|assigns?,? (?:and )?conveys?|transfer,? convey|sell,? assign)\b{GAP}{{0,385}}?(?:{TITLE}|{IP})"
    rf"|{TITLE}{GAP}{{0,230}}?\b(?:shall|will|hereby) (?:be )?(?:assigned|transferred|vest(?:ed)?|conveyed|belong|pass) (?:in|to|with)\b"
    rf"|\b(?:all|any) (?:such )?(?:rights?|ownership)\b{GAP}{{0,88}}?{ASSET}{GAP}{{0,120}}?\b(?:belong[s]? to|vest[s]? in|(?:exclusive |sole )?property of)\b"
    rf"|{ASSET}{GAP}{{0,100}}?\b(?:shall|will) (?:be |become )?(?:considered|deemed)(?: to be)? (?:the )?(?:sole |exclusive |sole and exclusive )?property of\b"
    rf"|{IP}{GAP}{{0,95}}?\b(?:belongs to|vests? (?:solely |exclusively )?in|becomes the (?:exclusive )?property of)\b"
    rf"|\b(?:unconditionally |irrevocably )grants? to\b{GAP}{{0,48}}?\ball (?:of )?(?!licen[sc]es?)\b{ASSET}"
    r"|\b(?:hereby assigns?|will assign|shall assign) (?:the |its )?(?:investigational new drug application|patent application|IND) to\b"
    rf"|\b(?:shall|will) (?:exclusively |solely )?own (?:the |all |any )?(?:new |resulting |final )?{ASSET}"
    r"|\bworks?[- ](?:made[- ])?for[- ]hire\b"
)

# An exception can precede the cap, follow it, or refer back to a section.
# Never use a bare cap, an ordinary damages exclusion, or an indemnity alone.
EXCEPTION = (
    r"\b(?:except(?:ing)?(?: as)?|save for|apart from|excluding|"
    r"with the exception of|subject to the exceptions|but not (?:for|to))\b"
)
CAP = (
    r"\b(?:liabilit(?:y|ies)(?: [^.!?]{0,80}?)? (?:shall|will|is|are|may|can) (?:in no (?:event|case) |not |be )?(?:limited|capped|exceed|restricted)|"
    r"(?:maximum|aggregate|total|cumulative|overall) (?:aggregate |total )?liability|"
    r"(?:in no (?:event|case|circumstances)|under no circumstances|neither|no (?:party|person))"
    r"[^.!?]{0,100}?\b(?:liab(?:le|ility)|damages|entitled to recover)|"
    r"(?:shall|will|may|can) (?:in no event |not )(?:be (?:held )?liable|have any liability)|"
    r"limit(?:ation)?s? (?:of|on) (?:the )?liabilit(?:y|ies)|"
    r"(?:shall|will) (?:have no|not have) liability)\b"
)
CLAIM = (
    r"\b(?:indemnif\w*|liabilit(?:y|ies)|damages?|fraud\w*|breach\w*|"
    r"negligence|misconduct|infringement|confidentiality|grossly negligent|"
    r"wilful|willful|death|injury|intentional|misappropriation|third[- ]party claims?)\b"
)
EXEMPT = (
    r"\b(?:(?:shall|will|do|does|would|can|is|are) not(?:,? however,?)? "
    r"(?:be (?:deemed to |construed to |interpreted to )?)?(?:apply|applicable|extend|limit|exclude|restrict|affect|operate|preclude)|"
    r"(?:shall|will|do|does) (?:in no event|in no way) (?:apply|limit|exclude|restrict)|"
    r"(?:is|are|shall be|will be) (?:expressly |specifically )?(?:excluded|excepted|exempt) from)\b"
)
SCOPE = (
    r"\b(?:limitations?|exclusions? of liability|liability caps?|caps?|limits? of liability|"
    r"foregoing (?:sentence|paragraph|restriction|limit)|(?:this|the) (?:section|article) on liability)\b"
)
UNLIMITED += (
    rf"|\bcap (?:on|of) damages\b{GAP}{{0,90}}?\b(?:covers?|applies to)\b{GAP}{{0,75}}?\bbut not\b{GAP}{{0,70}}?{CLAIM}"
    rf"|{EXCEPTION}(?! as (?:otherwise|specifically) (?:stated|set forth)){GAP}{{0,400}}?{CAP}"
    rf"|\bsubject to (?:the provisions of )?(?:sections?|clauses?|articles?|paragraphs?) \d{GAP}{{0,130}}?{CAP}"
    rf"|\b(?:except (?:under|as provided in|as set forth in|for)|excluding|save for)\b{GAP}{{0,150}}?"
    rf"\b(?:will|shall|may|is|are) (?:in no (?:event|case) |not )?(?:exceed|limited to|capped at)\b"
    rf"|\b(?:except|excluding|save for)\b{GAP}{{0,98}}?\bliability\b{GAP}{{0,315}}?\b(?:exceed|limited to|capped at)\b"
    rf"|\b(?:except|excluding)\b{GAP}{{0,75}}?\b(?:indemnif\w*|damages|claims?)\b{GAP}{{0,310}}?"
    rf"\b(?:shall be barred|total liability|limitation of liability)\b"
    rf"|\b(?:no|none of) (?:the )?(?:foregoing )?limitations? of liability\b{GAP}{{0,120}}?\b(?:available|apply)\b"
    rf"|\b(?:neither party|in no event)\b{GAP}{{0,132}}?\b(?:liable|entitled to recover)\b"
    rf"{GAP}{{0,350}}?\bprovided,? (?:however,? )?that\b{GAP}{{0,90}}?\b(?:neither|not|except|limit)\b"
    rf"|{CAP}{GAP}{{0,438}}?\bprovided,? (?:however,? )?that(?:\s*:|{GAP}{{0,195}}?{CLAIM})"
    rf"|\b(?:except for|save for|other than)\b{GAP}{{0,80}}?{CLAIM}{GAP}{{0,100}}?\b(?:cap|limit) (?:is|applies|of|shall)\b"
    rf"|\b(?:cap|limit) (?:is|of|on|applies|shall)\b{GAP}{{0,110}}?{EXCEPTION}{GAP}{{0,70}}?{CLAIM}"
    rf"|\b(?:liability (?:cap|limit)|(?:aggregate|total|maximum) liability|liability is capped|liability shall not exceed)\b"
    rf"{GAP}{{0,250}}?{EXCEPTION}{GAP}{{0,105}}?{CLAIM}"
    rf"|{SCOPE}{GAP}{{0,113}}?{EXEMPT}{GAP}{{0,160}}?{CLAIM}"
    rf"|{CLAIM}{GAP}{{0,123}}?{EXEMPT}{GAP}{{0,80}}?\b(?:limitations?|exclusions?|liability caps?|caps? on liability|limits? of liability)\b"
    rf"|\b(?:nothing|no provision) (?:herein|contained|in|under){GAP}{{0,110}}?\b(?:exclude|limit|cap|restrict)\w*\b{GAP}{{0,105}}?{CLAIM}"
    rf"|\b(?:liability|damages?|obligations? to indemnify)\b{GAP}{{0,100}}?\b(?:shall|will|is|are|remain[s]?) (?:be )?(?:unlimited|uncapped|without (?:any )?(?:limit|cap)|not (?:be )?(?:limited|capped|subject to (?:any |the )?limit))\b"
    r"|\b(?:no |without (?:any )?)(?:aggregate |monetary )?(?:cap|ceiling|limit) (?:shall |will )?appl(?:y|ies) to [^.!?]{0,55}?\bliability\b"
)

PATTERNS = {k: re.compile(v, re.I) for k, v in (
    ("Governing law", LAW), ("IP assignment", IP_TRANSFER), ("Uncapped liability", UNLIMITED)
)}
NEGATIVE = re.compile(
    r"\b(?:no|not|never|neither|excluding|without|not a|not be|not constitute|not deemed|"
    r"not provide for|not accept|no provision for|not required|no obligation|not obliged|"
    r"not (?:be )?(?:considered|deemed|treated as)(?: to be)?(?: an?)?|not intended|not agreed|no requirement)\s+$", re.I,
)


# A negated conditional can precede a genuine assignment later in the same
# sentence. Keep the second trigger when it states an affirmative conveyance.
IP_DENIAL = re.compile(
    r"\b(?:does|will|shall|do|may) not (?:hereby |be )?(?:assign|transfer|convey|vest|own|a work)|"
    r"\b(?:no|without) (?:assignment|transfer) of\b|\b(?:does|do) not belong|"
    r"\b(?:not|never) (?:be )?(?:assigned|a work|a transfer|owned|transferred|conveyed)\b", re.I
)
IP_EXCLUSION = re.compile(
    r"\b(?:joint(?:ly)? (?:own(?:ed)?|property)|right[s]? (?:granted hereunder )?to use|"
    r"supplies and materials|franchised business|successors and assigns|"
    r"assigns (?:of|from|against|to the extent)|"
    r"(?:transfer|assign) (?:of )?(?:this|the) (?:agreement|contract))\b", re.I
)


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
            if pattern is PATTERNS["IP assignment"]:
                trigger = m.group()
                if IP_EXCLUSION.search(trigger) or re.search(r"\bassigns \(", trigger, re.I):
                    continue
                if IP_DENIAL.search(trigger) and not re.search(r"\bdoes not vest .{0,105}\bhereby assigns?\b", trigger, re.I):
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
