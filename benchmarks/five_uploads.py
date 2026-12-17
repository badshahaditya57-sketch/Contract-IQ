"""Exercise five separate synthetic PDF uploads with the local API in one session."""
import json
import sys
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import RULES, app

CASES = [
    ("Design", "The client will own the final artwork upon payment.", "IP assignment"),
    ("Software", "This cap does not apply to breaches of confidentiality.", "Uncapped liability"),
    ("Advisory", "The agreement will automatically renew for one year.", "Automatic renewal"),
    ("Content", "The parties agree to protect all confidential information.", "Confidentiality"),
    ("Services", "The client may terminate for convenience on written notice.", "Early termination"),
]


def make_document(title, clause):
    buf = BytesIO()
    doc = canvas.Canvas(buf, invariant=1)
    doc.drawString(45, 750, title + " agreement (fictional)")
    doc.drawString(45, 705, "Both parties agree to the scope of services described in this document.")
    doc.showPage()
    doc.drawString(45, 750, "Special terms agreed by the supplier and client for the current engagement.")
    doc.drawString(45, 705, clause)
    doc.save()
    return buf.getvalue()


def run():
    rows = []
    with TestClient(app) as client:
        for title, clause, expected in CASES:
            response = client.post("/api/analyze", files={
                "file": (title + ".pdf", make_document(title, clause), "application/pdf")
            })
            response.raise_for_status()
            finding = next(f for f in response.json()["findings"] if f["title"] == expected)
            match = next(item for item in finding["evidence"]
                         if item.get("page") == 2 and clause in item["quote"])
            rows.append({"document": title, "rule": expected, "page": match["page"]})
    return {"files": len(rows), "rules_per_file": len(RULES), "verified_examples": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
