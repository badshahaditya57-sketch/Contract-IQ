import re
from collections import Counter
from difflib import SequenceMatcher
from io import BytesIO
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from docx import Document
import fitz
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit

BASE=Path(__file__).parent
app=FastAPI(title="ContractIQ - Team Tejas",version="1.0.0")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")
RULES=[
("Uncapped liability","High","Legal",r"unlimited (?:liability|indemnity)|uncapped (?:liability|indemnity)|without limitation of liability|liability shall be unlimited","Liability may have no agreed ceiling.","Consider a proportionate liability cap."),
("Broad indemnity","High","Legal",r"indemnif\w*.{0,95}(?:any and all|all claims|all losses)|hold harmless.{0,90}(?:all|any) claims","You may assume certain other-party losses.","Check scope, exclusions and claim procedures."),
("IP assignment","High","Legal",r"assigns? all intellectual property|transfers? all (?:rights|intellectual property)|ownership.{0,35}transfers","Ownership of work or intellectual property may transfer.","Clarify pre-existing IP and when rights transfer."),
("Automatic renewal","Medium","Operational",r"automat(?:ic|ically) renew|renewed automatically|auto.renew","A renewal may occur unless you cancel.","Calendar the renewal notice deadline."),
("Payment delay","Medium","Financial",r"net[ -]?(?:45|60|90|120)\b|payment.{0,45}(?:45|60|90|120) days|within (?:45|60|90|120) days","Payment terms could affect cash flow.","Consider milestone payments or shorter terms."),
("Late fee","Medium","Financial",r"(?:late payment|late fee|penalty).{0,70}\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?% per week","Late payments may incur charges.","Review caps, grace periods and fee calculations."),
("Early termination","Medium","Operational",r"terminat\w*.{0,35}(?:without cause|at any time|for convenience)","A counterparty may terminate early.","Review notice and accrued-payment protections."),
("Exclusivity","Medium","Operational",r"\bexclusive(?:ly)?\b|\bnon.compete\b","A restriction may limit other commercial relationships.","Review duration, scope and exceptions."),
("Confidentiality","Low","Operational",r"confidential information|mutual confidentiality|non.disclosure","Confidentiality obligations appear.","Check exceptions and durations."),
("Governing law","Low","Legal",r"governed by the laws|jurisdiction of the courts","The agreement identifies a legal forum.","Confirm suitability with counsel.")]
CONTRACT_TYPES = [
    ("Non-disclosure agreement", r"\\b(?:non.disclosure agreement|NDA|confidentiality agreement)\\b"),
    ("Services agreement", r"\\b(?:services agreement|statement of work|scope of services)\\b"),
    ("Employment agreement", r"\\b(?:employment agreement|employee shall|employer shall)\\b"),
    ("Vendor agreement", r"\\b(?:vendor agreement|supplier agreement|purchase order)\\b"),
    ("Lease agreement", r"\\b(?:lease agreement|landlord|tenant)\\b"),
]
def enrichment(text, lines, findings):
    contract_type = next((name for name,pattern in CONTRACT_TYPES if re.search(pattern,text,re.I)), "Unclassified")
    obligations = []
    for i,line in enumerate(lines,1):
        if re.search(r"\\b(?:renewal|notice|payment|terminate|due|deadline|expire|within|days?)\\b",line,re.I):
            obligations.append({"segment":i,"text":line[:450],"status":"Review manually; no verified calendar date"})
        if len(obligations)>=25:break
    checklist=[{"title":f["title"],"question":f["action"],"severity":f["severity"],"checked":False} for f in findings]
    if not checklist:checklist=[{"title":"Manual legal review","question":"No rules matched. Check the complete contract with a qualified reviewer.","severity":"Low","checked":False}]
    return {"contract_type":contract_type,"obligations":obligations,"checklist":checklist,
            "document_segments":[{"segment":i,"text":line[:1800]} for i,line in enumerate(lines[:200],1)],
            "segments_truncated":len(lines)>200,
            "calculation_note":"Amounts, percentages and periods are candidates; no penalty is calculated without confirmed base, rate and duration."}
def segments(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+",text) if s.strip()]
def scan(text,name="Agreement"):
    if not text.strip(): raise HTTPException(422,"No selectable text detected. Scanned PDFs need OCR, which this demo does not provide.")
    if len(text)>200000:raise HTTPException(413,"Contract text exceeds the prototype limit.")
    lines=segments(text);found=[]
    for title,severity,category,pattern,meaning,action in RULES:
        matches=[{"segment":i,"quote":line[:550]} for i,line in enumerate(lines,1) if re.search(pattern,line,re.I)]
        if matches:found.append(dict(title=title,severity=severity,category=category,meaning=meaning,action=action,evidence=matches[:3],occurrences=len(matches)))
    found.sort(key=lambda x:{"High":0,"Medium":1,"Low":2}[x["severity"]])
    counts=Counter(f["severity"] for f in found)
    return {**enrichment(text,lines,found),"filename":name,"score":min(100,24*counts["High"]+11*counts["Medium"]+3*counts["Low"]),"counts":dict(High=counts["High"],Medium=counts["Medium"],Low=counts["Low"]),"segments":len(lines),"findings":found,"financials":{"amounts":list(dict.fromkeys(re.findall(r"(?:₹|INR\s*|Rs\.?\s*)([\d,]+(?:\.\d+)?)",text,re.I)))[:12],"percentages":list(dict.fromkeys(re.findall(r"\d+(?:\.\d+)?\s*%",text)))[:12],"periods":list(dict.fromkeys(re.findall(r"(?:Net[ -]?)?\d+\s*days?",text,re.I)))[:12]},"disclaimer":"Rule-based demo only, not legal advice. The score is an unvalidated heuristic, not a legal-risk probability."}
async def parse(file):
    name=file.filename or "document.txt"
    ext=Path(name).suffix.lower()
    if ext not in (".pdf",".docx",".txt"):raise HTTPException(415,"Supported formats: PDF, DOCX, TXT.")
    raw=await file.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise HTTPException(413,"Maximum upload: 8 MB.")
    if not raw:raise HTTPException(422,"File is empty.")
    try:
        if ext==".pdf":
            with fitz.open(stream=raw,filetype="pdf") as doc:
                if len(doc)>120:raise HTTPException(413,"Maximum PDF length: 120 pages.")
                content="\n".join(page.get_text() for page in doc)
        elif ext==".docx":
            doc=Document(BytesIO(raw))
            content="\n".join([p.text for p in doc.paragraphs]+[cell.text for table in doc.tables for row in table.rows for cell in row.cells])
        else:content=raw.decode("utf-8-sig")
    except HTTPException:raise
    except Exception as exc:raise HTTPException(422,"Could not read document.") from exc
    if not content.strip():raise HTTPException(422,"No selectable text found; scanned-image OCR is not supported.")
    return name,content
@app.get("/")
def index():return FileResponse(BASE/"static"/"index.html")
@app.get("/api/health")
def health():return {"status":"ok","mode":"rule-based-prototype","persistent_storage":False}
@app.get("/api/sample")
def sample():return scan((BASE/"samples"/"demo_contract.txt").read_text(),"Fictional Vendor Agreement")
@app.post("/api/analyze")
async def analyze(file:UploadFile=File(...)):
    name,content=await parse(file)
    return scan(content,Path(name).name)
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
async def report(file:UploadFile=File(...)):
    name,raw=await parse(file);result=scan(raw,name)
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
        for evidence in f["evidence"][:1]:write("Evidence: "+evidence["quote"],9)
    pdf.save();output.seek(0)
    return StreamingResponse(output,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=contractiq-report.pdf","Cache-Control":"no-store"})
@app.middleware("http")
async def safety_headers(request,call_next):
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"})
    return response
