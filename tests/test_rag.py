"""Full-text Indian statutory RAG retrieval and grounding regression tests.

All tests run locally without a live OpenAI call or user contracts.
"""
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import ai_assist
from app import app
from statutory_rag import coverage, retrieve

client = TestClient(app)


def test_packaged_full_text_corpus_is_real_and_versioned():
    stats = coverage()
    assert stats["act_count"] >= 1
    assert stats["indexed_sections"] > 140
    assert stats["passage_count"] >= stats["indexed_sections"]
    law = next(a for a in stats["indexed_acts"] if a["law_code"] == "ICA_1872")
    assert law["source_url"].startswith("https://www.indiacode.nic.in/")
    assert law["verified_current"] is False
    source = json.loads((Path(__file__).resolve().parent.parent /
                         "data/laws/indian_contract_act_1872.json").read_text())
    section74 = next(x for x in source["sections"] if x["section_number"] == "74")
    assert "sum is named" in section74["section_text"].lower()
    assert len(section74["section_text"]) > 500
    assert "secondary_transcription_url" in source


def test_explicit_section_lookup_has_verbatim_evidence():
    results = retrieve("What does section 74 say about a penalty for breach?", limit=6)
    assert results
    assert results[0]["section"] == "74"
    assert results[0]["act_code"] == "ICA_1872"
    assert results[0]["citation_id"].startswith("ICA_1872:S74:P")
    assert len(results[0]["excerpt"]) > 100
    assert results[0]["source_url"].startswith("https://www.indiacode.nic.in/")
    assert results[0]["verification_status"].lower().startswith("unverified")



def test_explicit_section_query_excludes_unrequested_sections():
    query = "What does Section 74 of the Indian Contract Act say about contractual penalties?iability"
    results = retrieve(query, limit=8)
    assert results, "Section 74 must remain retrievable"
    assert {r["section"] for r in results} == {"74"}
    assert all(r["act_code"] == "ICA_1872" for r in results)
    response = client.post("/api/rag/ask", json={"question": query})
    assert response.status_code == 200
    assert response.json()["mode"] == "extractive"
    assert {r["section"] for r in response.json()["citations"]} == {"74"}
    assert "Section 147" not in response.json()["answer"]


def test_unknown_explicit_section_abstains_instead_of_substituting():
    query = "What does section 999 say about contractual penalties?"
    assert retrieve(query, limit=8) == []
    response = client.post("/api/rag/ask", json={"question": query})
    assert response.status_code == 200
    assert response.json()["mode"] == "abstain"
    assert response.json()["citations"] == []



def test_indemnity_returns_full_statutory_text():
    results = retrieve("What is a contract of indemnity, section 124?")
    assert results
    assert results[0]["section"] == "124"
    assert "loss" in results[0]["excerpt"].lower()


def test_unknown_law_query_abstains():
    assert retrieve("quantum hyperspace intergalactic neutrinos") == []
    r = client.post("/api/rag/ask", json={"question": "How does a quantum hyperspace propulsion drive work?"})
    assert r.status_code == 200
    payload = r.json()
    assert payload["mode"] == "abstain"
    assert payload["grounded"] is False
    assert payload["citations"] == []


def test_rag_search_and_extract_citations():
    c = client.get("/api/rag/coverage")
    assert c.status_code == 200
    assert c.json()["indexed_sections"] > 140
    r = client.get("/api/rag/search", params={"q": "section 27 restraint of trade"})
    assert r.status_code == 200
    assert r.json()["results"][0]["section"] == "27"
    r = client.post("/api/rag/ask", json={"question": "What does section 74 say about contractual penalties?"})
    assert r.status_code == 200
    data = r.json()
    assert data["mode"] == "extractive"
    assert data["grounded"] is True
    assert data["citations"]
    first = data["citations"][0]
    assert "[" + first["citation_id"] + "]" in data["answer"]
    assert first["excerpt"].startswith("74.")
    assert all("source_url" in p for p in data["citations"])


def test_llm_rag_does_not_run_without_consent_or_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    params = {"question": "What does section 74 say about contractual penalties?", "use_llm": True}
    assert client.post("/api/rag/ask", json=params).status_code == 400
    response = client.post("/api/rag/ask", json={**params, "consent": True})
    assert response.status_code == 503


def test_rag_generation_rejects_fabricated_citations(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-dummy")
    calls = []
    class Response:
        status_code = 200
        def json(self):
            return {"output": [{"content": [{"type": "output_text",
                     "text": "Unsupported source [ICA_1872:S999:P1]."}]}]}
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): return False
        async def post(self, url, headers, json):
            calls.append(json)
            return Response()
    monkeypatch.setattr(ai_assist.httpx, "AsyncClient", FakeClient)
    response = client.post("/api/rag/ask", json={
        "question": "What does section 74 say about contractual penalties?",
        "use_llm": True, "consent": True
    })
    assert response.status_code == 502
    assert calls and calls[0]["store"] is False


def test_full_text_rag_ui_available():
    response = client.get("/")
    assert response.status_code == 200
    page = response.text
    assert "ciRagCoverage" in page
    assert "ciRagAsk" in page
    assert "Indian Law RAG" in page
    assert "ciAiConsent" in page
