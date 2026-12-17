import asyncio
import time
import os
import re
import shutil
from collections import Counter
from difflib import SequenceMatcher
from io import BytesIO
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.concurrency import run_in_threadpool
from docx import Document
import fitz
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from clause_checks import PATTERNS, matches as clause_matches
from legal_context import retrieve_sections, source_metadata
from ai_assist import ExplainRequest, explain_clause, llm_configured, answer_from_rag
from statutory_rag import retrieve as rag_retrieve, coverage as rag_coverage, extractive_answer
from ocr_engine import (OCR_MAX_PAGES, available_languages, choose_languages, needs_ocr,
                        bounded_image, read_image, ocr_image, public_metadata, runtime_capabilities)

BASE=Path(__file__).parent
app=FastAPI(title="ContractIQ - Team Tejas",version="1.0.0")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")
RULES=[
("Uncapped liability","High","Legal",PATTERNS["Uncapped liability"],"A cap may be absent or some claims may fall outside it.","Which claims does the limit cover? Check any exceptions."),
("Broad indemnity","High","Legal",r"indemnif\w*.{0,95}(?:any and all|all claims|all losses)|hold harmless.{0,90}(?:all|any) claims","You may assume certain other-party losses.","Check scope, exclusions and claim procedures."),
("IP assignment","High","Legal",PATTERNS["IP assignment"],"Ownership of work or intellectual property may transfer.","Clarify pre-existing IP and when rights transfer."),
("Automatic renewal","Medium","Operational",r"automat(?:ic|ically) renew|renewed automatically|auto.renew","A renewal may occur unless you cancel.","Calendar the renewal notice deadline."),
("Payment delay","Medium","Financial",r"net[ -]?(?:45|60|90|120)\b|payment.{0,45}(?:45|60|90|120) days|within (?:45|60|90|120) days","Payment terms could affect cash flow.","Consider milestone payments or shorter terms."),
("Late fee","Medium","Financial",r"(?:late payment|late fee|penalty).{0,70}\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?% per week","Late payments may incur charges.","Review caps, grace periods and fee calculations."),
("Early termination","Medium","Operational",r"terminat\w*.{0,35}(?:without cause|at any time|for convenience)","A counterparty may terminate early.","Review notice and accrued-payment protections."),
("Exclusivity","Medium","Operational",r"\bexclusive(?:ly)?\b|\bnon.compete\b","A restriction may limit other commercial relationships.","Review duration, scope and exceptions."),
("Confidentiality","Low","Operational",r"confidential information|mutual confidentiality|non.disclosure","Confidentiality obligations appear.","Check exceptions and durations."),
("Governing law","Low","Legal",PATTERNS["Governing law"],"The agreement may specify which law applies.","Confirm suitability with counsel.")]
CONTRACT_TYPES = [
    ("Non-disclosure agreement", r"\b(?:non.disclosure agreement|NDA|confidentiality agreement)\b"),
    ("Services agreement", r"\b(?:services agreement|statement of work|scope of services)\b"),
    ("Employment agreement", r"\b(?:employment agreement|employee shall|employer shall)\b"),
    ("Vendor agreement", r"\b(?:vendor agreement|supplier agreement|purchase order)\b"),
    ("Lease agreement", r"\b(?:lease agreement|landlord|tenant)\b"),
]
def enrichment(text, lines, findings, pages=None):
    contract_type = next((name for name,pattern in CONTRACT_TYPES if re.search(pattern,text,re.I)), "Unclassified")
    obligations = []
    for i,line in enumerate(lines,1):
        if re.search(r"\b(?:renewal|notice|payment|terminate|due|deadline|expire|within|days?)\b",line,re.I):
            obligations.append({"segment":i,"text":line[:450],"status":"Review manually; no verified calendar date"})
        if len(obligations)>=25:break
    checklist=[{"title":f["title"],"question":f["action"],"severity":f["severity"],"checked":False} for f in findings]
    if not checklist:checklist=[{"title":"Manual legal review","question":"No rules matched. Check the complete contract with a qualified reviewer.","severity":"Low","checked":False}]
    return {"contract_type":contract_type,"obligations":obligations,"checklist":checklist,
            "document_segments":[{"segment":i,"text":line[:1800], **({"page":pages[i]} if pages and i in pages else {})} for i,line in enumerate(lines[:200],1)],
            "segments_truncated":len(lines)>200,
            "calculation_note":"Amounts, percentages and periods are candidates; no penalty is calculated without confirmed base, rate and duration."}
def segments(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+",text) if s.strip()]
def scan(text,name="Agreement", source_pages=None, ocr_pages=None, ocr_details=None, source_type="text"):
    if not text.strip(): raise HTTPException(422,"No usable text detected. OCR may be unavailable or unable to read the scanned document.")
    if len(text)>200000:raise HTTPException(413,"Contract text exceeds the prototype limit.")
    if source_pages is not None:
        indexed=[(number, line) for number, page_text in source_pages for line in segments(page_text)]
        lines=[line for _,line in indexed]
        page_map={i:page for i,(page,_) in enumerate(indexed,1) if page is not None}
    else:
        lines=segments(text)
        page_map={}
    pages=[]
    for i,line in enumerate(lines,1):
        page=page_map.get(i)
        if not pages or pages[-1][0]!=page:
            pages.append((page,i,[]))
        pages[-1][2].append(line)
    found=[]
    for title,severity,category,pattern,meaning,action in RULES:
        if title in PATTERNS:
            matches=clause_matches(pattern,pages)
        else:
            matches=[{"segment":i,"quote":line[:550], **({"page":page_map[i]} if i in page_map else {})} for i,line in enumerate(lines,1) if re.search(pattern,line,re.I)]
        if title == "Payment delay" and any("approval" in m["quote"].lower() for m in matches):
            action="When must the client approve the invoice? Check for a deadline."
        if matches:found.append(dict(title=title,severity=severity,category=category,meaning=meaning,action=action,evidence=matches[:3],occurrences=len(matches)))
    found.sort(key=lambda x:{"High":0,"Medium":1,"Low":2}[x["severity"]])
    counts=Counter(f["severity"] for f in found)
    return {**enrichment(text,lines,found,page_map),"filename":name,"source_type":source_type,"ocr_pages":ocr_pages or [],
            "ocr_details":ocr_details or [],"ocr_summary":{
                "processed_pages":len(ocr_details or []),
                "mean_confidence":(round(sum(d["confidence"] for d in ocr_details)/len(ocr_details),1) if ocr_details else None),
                "low_confidence_pages":[d["page"] for d in (ocr_details or []) if d["low_confidence"]],
                "note":"Tesseract confidence is NOT a measured accuracy percentage; manually verify scanned text."
            },
            "page_citations_available":bool(page_map),"score":min(100,24*counts["High"]+11*counts["Medium"]+3*counts["Low"]),"counts":dict(High=counts["High"],Medium=counts["Medium"],Low=counts["Low"]),"segments":len(lines),"findings":found,"financials":{"amounts":list(dict.fromkeys(re.findall(r"(?:₹|INR\s*|Rs\.?\s*)([\d,]+(?:\.\d+)?)",text,re.I)))[:12],"percentages":list(dict.fromkeys(re.findall(r"\d+(?:\.\d+)?\s*%",text)))[:12],"periods":list(dict.fromkeys(re.findall(r"(?:Net[ -]?)?\d+\s*days?",text,re.I)))[:12]},"disclaimer":"Rule-based demo only, not legal advice. The score is an unvalidated heuristic, not a legal-risk probability."}
MAX_OCR_PAGES = OCR_MAX_PAGES
OCR_MAX_REQUEST_SECONDS = 95
OCR_GATE = asyncio.Semaphore(1)

async def parse_document(file, ocr_language: str = "auto"):
    """Safely parse text/image/PDF inputs with per-page metadata and OCR diagnostics."""
    name = Path(file.filename or "document.txt").name
    ext = Path(name).suffix.lower()
    if ext not in (".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(415, "Supported formats: PDF, DOCX, TXT, PNG, JPG, WEBP.")
    if ocr_language not in ("auto", "eng", "eng+hin"):
        raise HTTPException(422, "Invalid OCR language selection.")
    raw = await file.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, "Maximum upload size: 8 MB.")
    if not raw:
        raise HTTPException(422, "File is empty.")
    request_started = time.monotonic()
    page_texts = []
    ocr_pages = []
    ocr_details = []
    source_type = "pdf" if ext == ".pdf" else "image" if ext in (".png", ".jpg", ".jpeg", ".webp") else "text"

    async def ocr_one(image, page_number):
        if len(ocr_pages) >= MAX_OCR_PAGES:
            raise HTTPException(413, f"Maximum OCR pages per upload: {MAX_OCR_PAGES}.")
        if time.monotonic() - request_started >= OCR_MAX_REQUEST_SECONDS:
            raise HTTPException(408, "OCR time budget exceeded. Try fewer pages or a clearer image.")
        try:
            await asyncio.wait_for(OCR_GATE.acquire(), timeout=7)
        except TimeoutError as exc:
            raise HTTPException(429, "OCR engine is busy. Try again shortly.") from exc
        try:
            # Tesseract runs off the main FastAPI event loop. Only one OCR page
            # is active per instance to protect Render Free memory and CPU.
            try:
                result = await run_in_threadpool(
                    ocr_image, image, language=ocr_language, page_number=page_number)
            except ValueError as exc:
                raise HTTPException(413, str(exc)) from exc
            except RuntimeError as exc:
                if "not installed" in str(exc) or "unavailable" in str(exc):
                    raise HTTPException(503, str(exc)) from exc
                raise HTTPException(422, str(exc)) from exc
        finally:
            OCR_GATE.release()
        ocr_pages.append(page_number)
        ocr_details.append(public_metadata(result))
        return result["text"]

    try:
        if ext == ".pdf":
            with fitz.open(stream=raw, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise HTTPException(422, "Unlock the encrypted PDF before upload.")
                if len(doc) > 120:
                    raise HTTPException(413, "Maximum PDF length: 120 pages.")
                for i, page in enumerate(doc, 1):
                    native = page.get_text("text")
                    if needs_ocr(page, native):
                        try:
                            image = bounded_image(page)
                        except ValueError as exc:
                            raise HTTPException(413, str(exc)) from exc
                        recognized = await ocr_one(image, i)
                        # On hybrid pages, do not lose legitimate selectable
                        # header/footer text when OCR detects too little.
                        content = recognized if len(recognized.strip()) >= len(native.strip()) else native
                    else:
                        content = native
                    page_texts.append((i, content))
        elif ext in (".png", ".jpg", ".jpeg", ".webp"):
            try:
                image = read_image(raw)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            page_texts = [(1, await ocr_one(image, 1))]
        elif ext == ".docx":
            doc = Document(BytesIO(raw))
            content = "\n".join(
                [p.text for p in doc.paragraphs] +
                [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
            )
            page_texts = [(None, content)]
        else:
            page_texts = [(None, raw.decode("utf-8-sig"))]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Could not read document. Please use a valid file.") from exc

    text = "\n".join(p for _, p in page_texts)
    if not text.strip():
        raise HTTPException(422, "No readable text found. Try a clearer scan, higher resolution or selectable-text PDF.")
    if len(text) > 200000:
        raise HTTPException(413, "Contract text exceeds the prototype limit.")
    return name, text, page_texts, ocr_pages, ocr_details, source_type

async def parse(file):
    name, text, _, _, _, _ = await parse_document(file)
    return name, text
@app.get("/")
def index():return FileResponse(BASE/"static"/"index.html")
@app.get("/api/health")
def health():return {"status":"ok","mode":"hybrid-prototype","persistent_storage":False,"ocr_runtime_available":runtime_capabilities()["available"],"llm_configured":llm_configured()}
@app.get("/api/capabilities")
def capabilities():
    return {"ocr_runtime_available":runtime_capabilities()["available"],"ocr_page_limit":MAX_OCR_PAGES,"ocr":runtime_capabilities(),
            "full_text_rag_available":rag_coverage()["passage_count"]>0,"indexed_law_count":rag_coverage()["act_count"],
            "llm_configured":llm_configured(),"llm_requires_explicit_consent":True,
            "legal_retrieval":"curated-official-section-headings","persistent_storage":False}
@app.get("/api/ocr/capabilities")
def ocr_capabilities():
    return runtime_capabilities()

@app.get("/api/legal/sources")
def legal_sources():return source_metadata()
@app.get("/api/legal/retrieve")
def legal_retrieve(q:str=Query(min_length=3,max_length=1200)):
    return {"query":q,"references":retrieve_sections(q),"source":source_metadata(),
            "disclaimer":"These are research pointers to official section headings, not statutory excerpts or a legal conclusion."}
@app.post("/api/ai/explain")
async def ai_explain(request:ExplainRequest):
    return await explain_clause(request)
class RagAskRequest(BaseModel):
    question: str = Field(min_length=8, max_length=900)
    contract_excerpt: str = Field(default="", max_length=1500)
    use_llm: bool = False
    consent: bool = False
    act_codes: list[str] = Field(default_factory=list, max_length=5)

@app.get("/api/rag/coverage")
def rag_corpus_coverage():
    return rag_coverage()

@app.get("/api/rag/search")
def rag_search(q: str = Query(min_length=3,max_length=1200),
               limit: int = Query(default=5, ge=1, le=8),
               act_code: str | None = Query(default=None,max_length=35)):
    passages = rag_retrieve(q, limit=limit, act_codes=[act_code] if act_code else None)
    return {
        "query": q, "results": passages, "count": len(passages),
        "coverage": rag_coverage(),
        "disclaimer": "Matches come from versioned statutory transcriptions. They do not establish current legal applicability."
    }

@app.post("/api/rag/ask")
async def rag_ask(request: RagAskRequest):
    query = request.question + ((" " + request.contract_excerpt) if request.contract_excerpt else "")
    passages = rag_retrieve(query[:1200], limit=4, act_codes=request.act_codes or None)
    if not request.use_llm:
        return {**extractive_answer(request.question, passages), "coverage": rag_coverage()}
    if not request.consent:
        raise HTTPException(400,"Explicit consent is required before sending a question or excerpt to an external AI provider.")
    if not passages:
        return {**extractive_answer(request.question, []), "coverage": rag_coverage()}
    answer = await answer_from_rag(request.question, request.contract_excerpt, passages)
    return {**answer, "coverage": rag_coverage()}

@app.get("/api/sample")
def sample():return scan((BASE/"samples"/"demo_contract.txt").read_text(),"Fictional Vendor Agreement")
@app.post("/api/analyze")
async def analyze(file:UploadFile=File(...), ocr_language: str=Form("auto")):
    name,content,pages,ocr_pages,ocr_details,source_type=await parse_document(file,ocr_language)
    return scan(content,Path(name).name,source_pages=pages,ocr_pages=ocr_pages,
                ocr_details=ocr_details,source_type=source_type)
@app.post("/api/compare")
async def compare(original:UploadFile=File(...),revised:UploadFile=File(...)):
    _,a=await parse(original);_,b=await parse(revised)
    if len(a)>200000 or len(b)>200000:raise HTTPException(413,"Document too long")
    left=segments(a);right=segments(b)
    changes=[]
    for tag,i,j,k,l in SequenceMatcher(None,left,right,autojunk=False).get_opcodes():
        if tag!="equal":changes.append({"type":tag,"before":" ".join(left[i:j])[:900],"after":" ".join(right[k:l])[:900]})
    before=scan(a,"Original draft");after=scan(b,"Revised draft")
    old={f["title"] for f in before["findings"]};new={f["title"] for f in after["findings"]}
    return {"changes":changes[:30],"total_changes":len(changes),
            "risk_changes":{"added":sorted(new-old),"removed":sorted(old-new),
                            "original_indicator":before["score"],"revised_indicator":after["score"]},
            "note":"Text comparison and heuristic pattern differences only; not a legal materiality assessment."}
@app.post("/api/report")
async def report(file:UploadFile=File(...), ocr_language: str=Form("auto")):
    name,raw,pages,ocr_pages,ocr_details,source_type=await parse_document(file,ocr_language)
    result=scan(raw,name,source_pages=pages,ocr_pages=ocr_pages,ocr_details=ocr_details,source_type=source_type)
    output=BytesIO();pdf=canvas.Canvas(output,pagesize=A4);w,h=A4;y=h-50
    def write(value,size=10):
        nonlocal y
        pdf.setFont("Helvetica",size)
        safe=str(value).encode("latin-1","replace").decode("latin-1")
        for line in simpleSplit(safe,"Helvetica",size,w-90):
            if y<65:pdf.showPage();y=h-50;pdf.setFont("Helvetica",size)
            pdf.drawString(45,y,line);y-=size+6
    write("ContractIQ - Preliminary Screening",18)
    write(name);write("Heuristic indicator: "+str(result["score"])+"/100",13);write(result["disclaimer"])
    for f in result["findings"]:
        y-=10;write("["+f["severity"]+"] "+f["title"],12);write(f["meaning"]);write("Review: "+f["action"])
        for evidence in f["evidence"][:1]:write("Evidence"+(" (source page "+str(evidence["page"])+")" if "page" in evidence else "")+": "+evidence["quote"],9)
    pdf.save();output.seek(0)
    return StreamingResponse(output,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=contractiq-report.pdf","Cache-Control":"no-store"})
@app.middleware("http")
async def safety_headers(request,call_next):
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"})
    return response
