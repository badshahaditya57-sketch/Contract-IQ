"""Bounded, inspectable OCR pipeline for scanned Indian contracts.

Requires system Tesseract, English trained data (Hindi optional), Pillow and
pytesseract. Designed for CPU-only environments; processes one page at a time.
OCR confidence is Tesseract's heuristic, NOT validated character accuracy.
"""
from __future__ import annotations

import io
import math
import re
import shutil
from dataclasses import dataclass, asdict
from functools import lru_cache
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, UnidentifiedImageError
import fitz
import pytesseract
from pytesseract import Output

OCR_MAX_PAGES = 6
OCR_DPI = 165
OCR_MAX_PIXELS = 5_000_000
OCR_MAX_INPUT_PIXELS = 9_000_000
OCR_PAGE_TIMEOUT = 23
OCR_MIN_CONFIDENCE = 68
Image.MAX_IMAGE_PIXELS = OCR_MAX_INPUT_PIXELS


@lru_cache(maxsize=1)
def available_languages() -> tuple[str, ...]:
    if not shutil.which("tesseract"):
        return ()
    try:
        return tuple(sorted(set(pytesseract.get_languages(config=""))))
    except (OSError, RuntimeError, pytesseract.TesseractError):
        return ()


def runtime_capabilities() -> dict:
    langs = available_languages()
    return {
        "available": "eng" in langs,
        "engine": "Tesseract via pytesseract",
        "languages": [lang for lang in ("eng", "hin") if lang in langs],
        "image_formats": [".png", ".jpg", ".jpeg", ".webp"],
        "pdf_page_limit": OCR_MAX_PAGES,
        "ocr_dpi": OCR_DPI,
        "features": ["auto-rotation", "bounded deskew", "contrast enhancement",
                     "grayscale and adaptive cleanup", "confidence-rated OCR",
                     "mixed PDF text and image extraction", "PDF page evidence"],
        "confidence_note": "Engine confidence is an approximate recognizer score, not a measured accuracy percentage.",
    }


def choose_languages(requested: str = "auto") -> str:
    if requested not in {"auto", "eng", "eng+hin"}:
        raise ValueError("OCR language must be auto, eng or eng+hin.")
    langs = available_languages()
    if "eng" not in langs:
        raise RuntimeError("Tesseract OCR and English language data are not installed.")
    if requested == "eng+hin":
        if "hin" not in langs:
            raise RuntimeError("Hindi OCR was requested but the Hindi Tesseract language pack is unavailable.")
        return "eng+hin"
    if requested == "auto" and "hin" in langs:
        return "eng+hin"
    return "eng"


def needs_ocr(page: fitz.Page, native_text: str) -> bool:
    """Skip text PDF pages; OCR mixed pages with a substantial scanned image."""
    clean = re.sub(r"\s+", "", native_text).replace("\ufffd", "")
    if len(clean) > 250 and native_text.count("\ufffd") * 5 < len(native_text):
        return False
    if native_text.count("\ufffd") > max(12, len(native_text) // 10):
        return True
    images = page.get_images(full=True)
    if not images:
        return len(clean) < 10 and bool(page.get_drawings())
    if len(clean) < 30:
        return True
    if len(clean) >= 250:
        return False
    full_area = max(1, page.rect.get_area())
    for img in images[:15]:
        try:
            rects = page.get_image_rects(img[0])
            if any(rect.get_area() >= full_area * .35 for rect in rects):
                return True
        except (RuntimeError, ValueError):
            pass
    return False


def bounded_image(page: fitz.Page) -> Image.Image:
    if page.rect.is_empty or page.rect.width > 3000 or page.rect.height > 3000:
        raise ValueError("PDF page dimensions are too large for bounded OCR.")
    scale = min(OCR_DPI / 72, math.sqrt(OCR_MAX_PIXELS / max(1, page.rect.width * page.rect.height)))
    scale = max(.2, scale)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
    if pix.width * pix.height > OCR_MAX_PIXELS + 10000:
        raise ValueError("Rendered PDF page exceeds the OCR pixel limit.")
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def read_image(raw: bytes) -> Image.Image:
    try:
        with Image.open(io.BytesIO(raw)) as opened:
            if opened.width * opened.height > OCR_MAX_INPUT_PIXELS:
                raise ValueError("Image exceeds 9 megapixels; resize it before upload.")
            out = ImageOps.exif_transpose(opened).convert("RGB")
            out.load()
            return out
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Image resolution exceeds the safe OCR limit.") from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Could not decode the image. Supported image formats are PNG, JPG and WEBP.") from exc


def _projection_score(image: Image.Image) -> float:
    """Detect near-horizontal printed baselines on a small grayscale thumbnail."""
    sample = image.copy()
    sample.thumbnail((560, 760))
    black = sample.point(lambda p: 255 if p < 130 else 0)
    w, h = black.size
    if w < 80 or h < 80:
        return 0
    pixels = list(black.getdata())
    rows = [sum(pixels[i:i + w:2]) for i in range(0, len(pixels), w)]
    if not rows:
        return 0
    mean = sum(rows) / len(rows)
    return sum((v - mean) ** 2 for v in rows) / len(rows)


def _deskew(image: Image.Image) -> tuple[Image.Image, float]:
    thumb = image.copy()
    thumb.thumbnail((560, 760))
    base = _projection_score(thumb)
    if base <= 1:
        return image, 0.0
    best = (base, 0.0)
    for angle in (-3.0, -1.5, 1.5, 3.0):
        candidate = thumb.rotate(angle, expand=False, fillcolor=255)
        score = _projection_score(candidate)
        if score > best[0]:
            best = (score, angle)
    # A conservative threshold avoids rotating clean images spuriously.
    if best[1] and best[0] >= base * 1.15:
        return image.rotate(best[1], expand=True, fillcolor=255), best[1]
    return image, 0.0


def _orientation(image: Image.Image) -> tuple[Image.Image, int]:
    sample = image.copy()
    sample.thumbnail((1200, 1200))
    try:
        osd = pytesseract.image_to_osd(sample, output_type=Output.DICT, timeout=5)
        rotate = int(osd.get("rotate", 0)) % 360
        if rotate in (90, 180, 270) and float(osd.get("orientation_conf", 0)) >= 2:
            return image.rotate(-rotate, expand=True, fillcolor=255), rotate
    except (pytesseract.TesseractError, RuntimeError, ValueError):
        pass
    return image, 0


def _extract(image: Image.Image, language: str, psm: int) -> tuple[str, float, int]:
    result = pytesseract.image_to_data(
        image, lang=language, config=f"--oem 1 --psm {psm}",
        output_type=Output.DICT, timeout=OCR_PAGE_TIMEOUT)
    lines: dict[tuple[int, int, int], list[str]] = {}
    scores = []
    weights = []
    for i, token in enumerate(result.get("text", [])):
        word = str(token).strip()
        if not word:
            continue
        try:
            confidence = float(result["conf"][i])
        except (ValueError, KeyError, IndexError, TypeError):
            confidence = -1
        key = (int(result["block_num"][i]), int(result["par_num"][i]), int(result["line_num"][i]))
        lines.setdefault(key, []).append(word)
        if confidence >= 0:
            scores.append(confidence * min(len(word), 15))
            weights.append(min(len(word), 15))
    text = "\n".join(" ".join(words) for words in lines.values()).strip()
    conf = round(sum(scores) / sum(weights), 1) if weights else 0.0
    return text, conf, len(weights)


def ocr_image(image: Image.Image, *, language: str = "auto", page_number: int = 1) -> dict:
    lang = choose_languages(language)
    if image.width * image.height > OCR_MAX_INPUT_PIXELS:
        ratio = math.sqrt(OCR_MAX_PIXELS / (image.width * image.height))
        image = image.resize((max(1, int(image.width * ratio)), max(1, int(image.height * ratio))),
                             Image.Resampling.LANCZOS)
    gray = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
    gray, quarter_turn = _orientation(gray)
    gray, skew = _deskew(gray)
    # General-layout PSM for columns and mixed content. Enhance only when
    # evidence from the first pass suggests that text recognition is weak.
    try:
        plain, plain_conf, plain_count = _extract(gray, lang, 3)
        selected = (plain, plain_conf, plain_count, "grayscale")
        if plain_conf < 75 or plain_count < 10:
            enhanced = ImageEnhance.Contrast(gray.filter(ImageFilter.MedianFilter(size=3))).enhance(1.6)
            enhanced = ImageOps.autocontrast(enhanced)
            refined, refined_conf, refined_count = _extract(enhanced, lang, 6)
            # Prefer a pass with credible text and better recognition confidence.
            if (refined_count >= max(2, plain_count // 2) and
                    refined_conf > plain_conf + 2) or (plain_count < 3 and refined_count >= 3):
                selected = (refined, refined_conf, refined_count, "denoise-contrast")
    except (RuntimeError, pytesseract.TesseractError, pytesseract.TesseractNotFoundError) as exc:
        raise RuntimeError("OCR failed while processing a scanned page. Try a clearer or smaller scan.") from exc
    text, confidence, words, method = selected
    warnings = []
    if confidence < OCR_MIN_CONFIDENCE:
        warnings.append("Low OCR confidence: verify the recognized wording against the original document.")
    if words < 5:
        warnings.append("Very little text detected: this page may be blank, handwritten or unreadable.")
    return {
        "page": page_number, "text": text, "confidence": confidence,
        "word_count": words, "language": lang, "method": method,
        "rotation_corrected": quarter_turn, "deskew_degrees": skew,
        "low_confidence": confidence < OCR_MIN_CONFIDENCE,
        "warnings": warnings,
    }


def public_metadata(result: dict) -> dict:
    """Exclude private OCR text from page diagnostics; the analyzer displays it separately."""
    return {key: value for key, value in result.items() if key != "text"}
