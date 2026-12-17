"""Regression tests for page evidence, conservative negatives, and the pitch demo."""
import pytest
from fastapi.testclient import TestClient
from app import app, scan


@pytest.mark.parametrize("category,clause", [
    ("Governing law", "This agreement is governed by and construed in accordance\nwith the laws of India."),
    ("Governing law", "The laws of India shall govern this agreement."),
    ("IP assignment", "The client shall own all deliverables after payment."),
    ("IP assignment", "The designer hereby assigns\nto Buyer all right, title and interest in the work."),
    ("Uncapped liability", "The liability cap shall not apply to claims for fraud."),
    ("Uncapped liability", "Except for fraud, the total liability shall be limited to fees paid."),
])
def test_page_evidence(category, clause):
    result = scan("Intro\n" + clause, source_pages=[(1, "Intro"), (2, clause)])
    value = next(f for f in result["findings"] if f["title"] == category)
    assert value["evidence"][0] == {"page": 2, "segment": 2, "quote": clause.replace("\n", " ")}


@pytest.mark.parametrize("text", [
    "The contractor does not assign intellectual property to Client.",
    "The designer retains all copyrights and grants a licence to use the logo.",
    "The client shall not own the work product.",
    "Consultant may not transfer all rights in the designs.",
    "This draft does not provide for unlimited liability.",
    "The supplier's total liability is capped at INR 20,000.",
    "No unlimited liability is accepted.",
    "A limited liability company shall pay the fees.",
    "Only the courts of Delhi have jurisdiction.",
])
def test_no_positive_claim(text):
    assert not scan(text)["findings"]


def test_no_page_bridging():
    assert not scan("governed by the laws of India",
                    source_pages=[(1, "governed by"), (2, "the laws of India")])["findings"]


def test_pitch_example():
    client = TestClient(app)
    pdf = client.get("/static/Design_services_demo.pdf")
    assert pdf.status_code == 200
    data = client.post("/api/analyze", files={"file": ("example.pdf", pdf.content, "application/pdf")}).json()
    found = {f["title"]: f for f in data["findings"]}
    assert found["IP assignment"]["evidence"][0]["page"] == 1
    payment = found["Payment delay"]
    assert payment["evidence"][0]["page"] == 2
    assert payment["evidence"][0]["quote"] == "Payment of INR 50,000 is due within 90 days of invoice approval."
    assert "When must" in payment["action"]
