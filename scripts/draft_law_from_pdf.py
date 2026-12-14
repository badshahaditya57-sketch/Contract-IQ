"""Draft an auditable section-level JSON corpus from an OFFLINE official PDF.

Drafts are deliberately written outside data/laws. An editor must review the
entire extraction, chronology, state variations, footnotes, repeals, and source
URL against the original official document before committing to data/laws.

Example:
python scripts/draft_law_from_pdf.py --pdf official.pdf \
  --act-code SRA_1963 --title "Specific Relief Act, 1963" \
  --source-url "https://www.indiacode.nic.in/..." \
  --start-page 9 --version "manual-review-2026-12-14"

This script never downloads legal material or modifies the published corpus.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import fitz

BASE = Path(__file__).resolve().parent.parent
HEADER = re.compile(
    r"(?m)^[ \t]*(?P<number>\d{1,3}[A-Za-z]?)\.[ \t]*"
    r"(?P<title>[^\n—–]{4,135}?)(?:\.[ \t]*[—–]|[—–])"
)
FOOTNOTE = re.compile(
    r"^(?:subs?\.?|see\b|vide\b|inserted\b|omitted\b|for the\b|rep\.?\b|"
    r"amended\b|footnote\b|schedule\b)", re.I
)
ALLOWED = {"www.indiacode.nic.in", "indiacode.nic.in", "egazette.gov.in",
           "www.egazette.gov.in", "legislative.gov.in", "www.legislative.gov.in"}


def parse_pdf(path: Path, start_page: int):
    sections = []
    active = None
    doc = fitz.open(path)
    try:
        if doc.needs_pass:
            raise ValueError("Password-locked source PDF")
        if not 1 <= start_page <= len(doc):
            raise ValueError("start-page is outside the source PDF")
        for page_no in range(start_page, len(doc) + 1):
            text = doc[page_no - 1].get_text("text", sort=True)
            matches = list(HEADER.finditer(text))
            # Ignore likely numbered editorial footnotes; manual review remains mandatory.
            candidates = [m for m in matches if not FOOTNOTE.match(m.group("title").strip())]
            cursor = 0
            for match in candidates:
                if active is not None:
                    active["section_text"] += "\n" + text[cursor:match.start()].strip()
                number = match.group("number")
                if active and active["section_number"] == number:
                    active["section_text"] += "\n" + text[match.start():].strip()
                    cursor = len(text)
                    break
                active = {
                    "section_number": number, "section_title": match.group("title").strip(),
                    "section_text": "", "source_pdf_start_page": page_no,
                }
                sections.append(active)
                cursor = match.start()
            if active is not None and cursor < len(text):
                active["section_text"] += "\n" + text[cursor:].strip()
    finally:
        doc.close()
    return sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--act-code", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--start-page", type=int, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    url = urlparse(args.source_url)
    if url.scheme != "https" or url.hostname not in ALLOWED:
        parser.error("source-url must point to the official India Code/Gazette/Legislative domain")
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,35}", args.act_code):
        parser.error("act-code must be stable uppercase ID e.g. SRA_1963")
    sections = parse_pdf(args.pdf, args.start_page)
    if len(sections) < 10:
        parser.error("Found fewer than 10 sections. Verify page offset and extraction: do not publish.")
    output = args.output or BASE / "docs/law_drafts" / (args.act_code.lower() + ".json")
    output = output.resolve()
    if BASE / "data/laws" in output.parents:
        parser.error("Write a draft outside data/laws; an editor must verify the extraction first")
    output.parent.mkdir(parents=True, exist_ok=True)
    raw_pdf = args.pdf.read_bytes()
    corpus = {
        "law_code": args.act_code,
        "statute_title": args.title,
        "version": args.version,
        "source_url": args.source_url,
        "source_fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source_pdf_sha256": hashlib.sha256(raw_pdf).hexdigest(),
        "provenance_note": "UNVERIFIED DRAFT: Machine-extracted from an official PDF; section boundaries, notes, repeal/amendment status, effective dates and complete transcription MUST be human-reviewed against source.",
        "scope": "DRAFT. Not approved for the live RAG index.",
        "sections": sections,
    }
    output.write_text(json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Draft saved:", output, "| section candidates:", len(sections))
    print("DO NOT move it to data/laws before manually verifying each section, amendments and legal currency.")


if __name__ == "__main__":
    main()
