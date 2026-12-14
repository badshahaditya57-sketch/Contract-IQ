"""Integration tests for opt-in OCR, page evidence and limited legal retrieval."""
import json
import shutil

import fitz
import pytest
from fastapi.testclient import TestClient

import ai_assist
from app import app

client = TestClient(app)


def _pdf_with_pages(*texts):
    doc = fitz.open()
    for text in texts:
        page = doc.new_page(width=595, height=842)
        page.insert_text((65, 110), text, fontsize=17)
    payload = doc.tobytes()
    doc.close()
    return payload


def test_pdf_evidence_has_real_page_number():
    raw = _pdf_with_pages("Contract summary.", "Liability shall be unlimited.")
    r = client.post("/api/analyze", files={"file": ("sample.pdf", raw, "application/pdf")})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ocr_pages"] == []
    assert data["page_citations_available"] is True
    finding = next(f for f in data["findings"] if f["title"] == "Uncapped liability")
    assert finding["evidence"][0]["page"] == 2
    assert any(s.get("page") == 2 for s in data["document_segments"])


def test_text_documents_do_not_claim_pdf_page_numbers():
    r = client.post("/api/analyze", files={"file": ("sample.txt", b"Unlimited liability.", "text/plain")})
    assert r.status_code == 200
    data = r.json()
    assert data["page_citations_available"] is False
    assert "page" not in data["findings"][0]["evidence"][0]


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract OCR binary unavailable")
def test_scanned_pdf_ocr_reads_image_and_tracks_page():
    # Render genuine raster-only PDF: no selectable text on the uploaded page.
    original = fitz.open()
    page = original.new_page(width=620, height=300)
    page.insert_text((45, 145), "Unlimited liability", fontsize=33)
    raster = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    scanned = fitz.open()
    target = scanned.new_page(width=620, height=300)
    target.insert_image(target.rect, stream=raster.tobytes("png"))
    raw = scanned.tobytes()
    assert target.get_text().strip() == ""
    r = client.post("/api/analyze", files={"file": ("scan.pdf", raw, "application/pdf")})
    original.close()
    scanned.close()
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ocr_pages"] == [1]
    assert any(f["title"] == "Uncapped liability" for f in data["findings"])
    assert any(e.get("page") == 1 for f in data["findings"] for e in f["evidence"])


def test_legal_lookup_links_real_india_code_index():
    r = client.get("/api/legal/retrieve", params={"q": "late fee penalty for breach"})
    assert r.status_code == 200, r.text
    refs = r.json()["references"]
    assert any(x["section"] == "74" for x in refs)
    assert all(x["url"].startswith("https://www.indiacode.nic.in/") for x in refs)
    assert all("heading" in x["source_scope"].lower() for x in refs)
    assert not client.get("/api/legal/retrieve", params={"q": "zzzzunknownzzzz"}).json()["references"]


def test_capabilities_and_ai_no_secret():
    r = client.get("/api/capabilities")
    assert r.status_code == 200
    assert r.json()["llm_requires_explicit_consent"] is True
    assert "OPENAI_API_KEY" not in json.dumps(r.json())
    r = client.get("/api/legal/sources")
    assert r.status_code == 200
    assert r.json()["section_count"] >= 10


def test_external_ai_requires_explicit_consent(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    payload = {"excerpt": "The vendor shall have unlimited liability."}
    response = client.post("/api/ai/explain", json=payload)
    assert response.status_code == 400
    response = client.post("/api/ai/explain", json={**payload, "consent": True})
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    too_long = client.post("/api/ai/explain", json={
        "excerpt": "a" * 1600, "consent": True})
    assert too_long.status_code == 422


def test_mock_ai_response_no_network_and_constrained_output(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder-key")
    captured = {}
    class Response:
        status_code = 200
        def json(self):
            return {"output": [{"content": [{"type": "output_text", "text": "Meaning: review liability wording.\nQuestions to verify: seek a liability cap.\nLimits: not legal advice."}]}]}
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): pass
        async def post(self, url, headers, json):
            captured.update({"url": url, "body": json, "key": headers["Authorization"]})
            return Response()
    monkeypatch.setattr(ai_assist.httpx, "AsyncClient", FakeClient)
    response = client.post("/api/ai/explain", json={
        "excerpt": "Vendor provides unlimited liability in all cases.",
        "consent": True,
        "include_legal_references": True
    })
    assert response.status_code == 200, response.text
    data = response.json()
    assert "not legal advice" in data["explanation"]
    assert captured["body"]["store"] is False
    assert len(captured["body"]["input"]) < 4000
    assert captured["url"].startswith("https://api.openai.com/")


def test_ai_and_ocr_ui_assets():
    index = client.get("/").text
    assert "/static/intelligence_ui.js" in index
    assert "ciLegalResults" in index
    assert "ciAiConsent" in index
    assert client.get("/static/intelligence_ui.js").status_code == 200
