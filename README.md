# ContractIQ — Understand Before You Sign

A functional **rule-based contract risk screening prototype** by **Team Tejas** for Pitch It Up, IIT Patna E-Summit 2027.

## Capabilities
- PDF, DOCX and TXT upload (selectable text only)
- Risk pattern detection with supporting text, severity levels and review questions
- Financial term extraction, textual draft comparison and downloadable PDF risk report
- One-click fictional vendor agreement demo
- No paid AI API or database required

## Run
```bash
pip install -r requirements.txt
uvicorn app:app --reload
```
Open http://localhost:8000 and use **Run sample demo**. Docs at `/docs`.

## Render
Deploy as a Web Service using the provided `render.yaml` blueprint, or use `pip install -r requirements.txt` and `uvicorn app:app --host 0.0.0.0 --port $PORT`.

## Crucial limitations
This is a **heuristic prototype, not a validated legal AI system**. Risk detection uses transparent regex patterns, not an LLM. It can miss clauses and make false-positive findings. The risk indicator is arbitrary and not a probability. PDF page-accurate citations, OCR, legal accuracy validation and production security controls are not implemented. Uploaded data is processed in memory by the application but hosting infrastructure may retain logs. Do not use confidential or sensitive agreements without reviewing the hosting and data-protection setup. Obtain qualified legal review before relying on any conclusion.

Team: Aditya Raj (AI/ML & GTM), Prashant Singh (Product & Design).
