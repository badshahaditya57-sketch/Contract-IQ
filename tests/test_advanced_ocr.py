"""Advanced OCR checks using fictional synthetic contracts, never personal data."""
import io
import shutil

import fitz
import pytest
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient

import ocr_engine
from app import app

client = TestClient(app)


def _fake_contract_image(*, rotate=0, mode="RGB"):
    image = Image.new("RGB", (1280, 780), "white")
    d = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 37)
    except OSError:
        font = ImageFont.load_default()
    lines = [
        "VENDOR SERVICES AGREEMENT",
        "The vendor accepts unlimited liability.",
        "Payment Net 60 days.",
        "This agreement automatically renews.",
        "Please review all terms before signing.",
    ]
    for n, line in enumerate(lines):
        d.text((68, 82 + n * 110), line, fill=(25, 25, 25), font=font)
    if rotate:
        image = image.rotate(rotate, expand=True, fillcolor="white")
    out = io.BytesIO()
    image.convert(mode).save(out, format="PNG")
    return out.getvalue()


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")
def test_camera_scan_png_works_and_reports_quality():
    raw = _fake_contract_image()
    response = client.post("/api/analyze", files={
        "file": ("fictional-contract.png", raw, "image/png")}, data={"ocr_language": "eng"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["source_type"] == "image"
    assert data["ocr_pages"] == [1]
    assert len(data["ocr_details"]) == 1
    info = data["ocr_details"][0]
    assert info["word_count"] > 12
    assert info["confidence"] > 40
    assert info["language"] == "eng"
    assert "text" not in info
    assert data["ocr_summary"]["mean_confidence"] is not None
    assert any(f["title"] == "Uncapped liability" for f in data["findings"])
    assert any(e["page"] == 1 for f in data["findings"] for e in f["evidence"])


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")
def test_scanned_pdf_with_native_header_is_still_ocred():
    raster = _fake_contract_image()
    doc = fitz.open()
    page = doc.new_page(width=595, height=840)
    page.insert_text((32, 38), "Page header only")
    page.insert_image(fitz.Rect(40, 80, 555, 700), stream=raster)
    content = doc.tobytes()
    doc.close()
    response = client.post("/api/analyze", files={
        "file": ("mixed.pdf", content, "application/pdf")}, data={"ocr_language": "eng"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["ocr_pages"] == [1]
    assert result["source_type"] == "pdf"
    assert result["ocr_details"][0]["word_count"] >= 8
    assert result["page_citations_available"] is True
    assert any(f["title"] == "Uncapped liability" for f in result["findings"])


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")
def test_rotated_scanned_photo_orientation():
    response = client.post("/api/analyze", files={
        "file": ("rotated-fake.png", _fake_contract_image(rotate=90), "image/png")
    }, data={"ocr_language": "eng"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["ocr_pages"] == [1]
    assert result["ocr_details"][0]["word_count"] >= 8
    assert any(f["title"] == "Uncapped liability" for f in result["findings"])


def test_ocr_runtime_and_language_fail_closed(monkeypatch):
    monkeypatch.setattr(ocr_engine, "available_languages", lambda: ("eng",))
    assert ocr_engine.choose_languages("auto") == "eng"
    assert ocr_engine.choose_languages("eng") == "eng"
    with pytest.raises(RuntimeError, match="Hindi"):
        ocr_engine.choose_languages("eng+hin")
    monkeypatch.setattr(ocr_engine, "available_languages", lambda: ())
    with pytest.raises(RuntimeError, match="not installed"):
        ocr_engine.choose_languages("eng")


def test_ocr_orientation_metadata(monkeypatch):
    image = Image.new("L", (700, 900), 255)
    monkeypatch.setattr(ocr_engine.pytesseract, "image_to_osd",
                        lambda image, output_type, timeout: {"rotate": 90, "orientation_conf": 5.0})
    transformed, angle = ocr_engine._orientation(image)
    assert angle == 90
    assert transformed.size == (900, 700)


def test_low_confidence_is_never_called_accuracy(monkeypatch):
    monkeypatch.setattr(ocr_engine, "available_languages", lambda: ("eng",))
    monkeypatch.setattr(ocr_engine, "_orientation", lambda image: (image, 0))
    monkeypatch.setattr(ocr_engine, "_deskew", lambda image: (image, 0.0))
    monkeypatch.setattr(ocr_engine, "_extract", lambda *args: ("unreliable text", 43.4, 2))
    data = ocr_engine.ocr_image(Image.new("RGB", (600, 850), "white"), language="eng")
    assert data["low_confidence"] is True
    assert data["confidence"] == 43.4
    assert data["warnings"]
    assert "not a measured accuracy" in ocr_engine.runtime_capabilities()["confidence_note"].lower()


def test_invalid_or_oversized_image_rejected():
    response = client.post("/api/analyze", files={
        "file": ("broken.png", b"this is not an image", "image/png")})
    assert response.status_code == 422
    assert client.get("/api/ocr/capabilities").status_code == 200
    assert "languages" in client.get("/api/ocr/capabilities").json()
    assert client.post("/api/analyze", files={
        "file": ("fake.exe", b"foo", "application/octet-stream")}).status_code == 415


def test_ocr_ui_elements_without_design_changes():
    text = client.get("/").text
    assert 'id="ciOcrLanguage"' in text
    assert 'id="ciOcrQuality"' in text
    assert 'id="ciOcrPages"' in text
    assert 'id="ciLegalSearch"' in text
    assert 'class="sidebar"' in text
