"""Validate curated full-text statutory JSON files before publishing.

This checks structure and provenance, NOT legal correctness or currency.
Use qualified editorial review against official current legislation separately.

Usage:
    python scripts/validate_law_corpus.py
    python scripts/validate_law_corpus.py data/laws/my_act.json
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent.parent
ALLOWED_HOSTS = {"www.indiacode.nic.in", "indiacode.nic.in", "egazette.gov.in",
                 "www.egazette.gov.in", "legislative.gov.in", "www.legislative.gov.in"}
SECTION = re.compile(r"^\d+[A-Za-z]?$")


def validate(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for key in ("law_code", "statute_title", "source_url", "source_fetched_at", "version"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append("Missing metadata: " + key)
    if urlparse(data.get("source_url", "")).hostname not in ALLOWED_HOSTS:
        errors.append("Source URL is not on the official India Code / Gazette / Legislative Department allowlist")
    sections = data.get("sections", [])
    if not isinstance(sections, list) or len(sections) < 10:
        errors.append("At least 10 statute sections required; do not publish partial Acts as full Acts")
        sections = sections if isinstance(sections, list) else []
    seen = set()
    active = 0
    repealed = 0
    for row in sections:
        number = str(row.get("section_number", ""))
        title = str(row.get("section_title", ""))
        body = str(row.get("section_text", "")).strip()
        if not SECTION.match(number):
            errors.append("Invalid section identifier: " + number)
        if number in seen:
            errors.append("Duplicate section identifier: " + number)
        seen.add(number)
        if not title or not body:
            errors.append("Empty heading or section text: " + number)
        if title.lower() == "repealed" or "rep. by" in body.lower() and len(body) < 220:
            repealed += 1
        else:
            active += 1
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"file": str(path), "sections": len(sections), "potentially_active": active,
            "likely_repealed": repealed, "sha256": digest, "errors": errors,
            "note": "Technical validation only; an advocate or statutory editor must verify text, amendments and commencement."}


def main() -> int:
    targets = [Path(arg) for arg in sys.argv[1:]] or sorted((BASE / "data/laws").glob("*.json"))
    if not targets:
        print("No corpus files found", file=sys.stderr)
        return 1
    reports = [validate(path) for path in targets]
    print(json.dumps(reports, indent=2))
    return 1 if any(report["errors"] for report in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
