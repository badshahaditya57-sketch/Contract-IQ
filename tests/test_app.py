from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_health():
    assert client.get("/api/health").json()["status"]=="ok"
def test_website():
    assert client.get("/").status_code==200
def test_demo():
    response=client.get("/api/sample")
    assert response.status_code==200
    data=response.json()
    assert data["counts"]["High"]>=1
    assert data["counts"]["Medium"]>=1
    assert len(data["findings"])>=4
def test_upload():
    response=client.post("/api/analyze",files={"file":("contract.txt",b"Payment Net 60 days. Agreement automatically renews.","text/plain")})
    assert response.status_code==200
    assert response.json()["counts"]["Medium"]>=1
def test_invalid_type():
    response=client.post("/api/analyze",files={"file":("contract.exe",b"abc","application/octet-stream")})
    assert response.status_code==415
def test_compare():
    response=client.post("/api/compare",files={
      "original":("a.txt",b"Fees are due in 15 days.","text/plain"),
      "revised":("b.txt",b"Fees are due in 60 days.","text/plain")})
    assert response.status_code==200
    assert response.json()["total_changes"]>=1
def test_report():
    response=client.post("/api/report",files={"file":("contract.txt",b"This agreement shall automatically renew.","text/plain")})
    assert response.status_code==200
    assert response.content.startswith(b"%PDF")

def test_enriched_review():
    response=client.post("/api/analyze",files={"file":("vendor.txt",b"Vendor agreement. Payment Net 60 days. The agreement automatically renews. Unlimited liability.","text/plain")})
    assert response.status_code==200
    data=response.json()
    assert data["contract_type"]=="Vendor agreement"
    assert data["obligations"]
    assert data["document_segments"]
    assert data["checklist"]
    assert any(f["title"]=="Uncapped liability" for f in data["findings"])
def test_comparison_pattern_delta():
    response=client.post("/api/compare",files={
      "original":("a.txt",b"Payment in 10 days.","text/plain"),
      "revised":("b.txt",b"Payment Net 60 days. Unlimited liability.","text/plain")})
    assert response.status_code==200
    delta=response.json()["risk_changes"]
    assert "Uncapped liability" in delta["added"]
    assert isinstance(delta["revised_indicator"],int)
def test_advanced_assets():
    assert client.get("/static/features.js").status_code==200
    assert b"featureSuite" in client.get("/").content


def test_overview_expansion_assets():
    home = client.get("/")
    assert home.status_code == 200
    assert b"ovMetricGrid" in home.content
    assert b"ovPriorityQueue" in home.content
    assert b"ovCommercialTerms" in home.content
    assert b"ov-journey" in home.content
    assert b"/static/overview.js" in home.content
    assert b"/static/overview.css" in home.content
    assert client.get("/static/overview.js").status_code == 200
    assert client.get("/static/overview.css").status_code == 200
