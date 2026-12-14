# Advanced OCR validation — ContractIQ

## What is implemented

- **Input:** PNG, JPG, WEBP photos and scanned PDFs. Existing selectable-text PDFs, DOCX and TXT stay supported.
- **Recognition:** local English OCR, optional Hindi+English, orientation detection (90/180/270 degrees), conservative deskew for mildly tilted scans, adaptive contrast/denoising fallback, and basic multi-block Tesseract layout processing.
- **Hybrid extraction:** PDFs with sufficient selectable text use native extraction; image-heavy scanned PDF pages use OCR while preserving the original 1-based PDF page number.
- **Review:** per-page word count, Tesseract recognizer confidence, rotation/deskew metadata, weak-page warnings, and source-linked risk findings. Tesseract confidence is **not** measured text accuracy.
- **Limits:** 8 MB upload, 120 PDF pages, six scanned pages, maximum ~5 MP rendered images / 9 MP image upload, and 23-second limit per OCR recognition pass. Heavy or low-quality scans may exceed Render Free resources and may fail gracefully.
- **Runtime:** OCR needs the **Tesseract executable**, English language data, and Hindi/OSD language packs for respective features. The native Render Python service does not automatically include these packages. The repository's Dockerfile supplies them.

## How to demonstrate responsibly

1. On an OCR-ready deployment, open **Contract Analyzer** and upload a **fictional scanned contract**, optionally photographed on a phone.
2. Select OCR language. Show **OCR extraction quality**, including measured recognizer confidence and whether rotation correction or denoising was applied.
3. Open the detected risks, showing the same **source page numbers** the user can verify against the scan.
4. Ask a question in the **source-cited statutory search**. Keep the contract text/recognition and the legal statutory reference separate.
5. Compare the OCR transcript to the original image; openly discuss recognition uncertainty and send critical clauses to human legal review.

An ordinary text PDF may show no OCR diagnostic cards—that is expected. It does not require OCR.

## Objective benchmarking before Round 1

Use **15–20 fictional, properly licensed or explicitly consented contracts**, with manually corrected reference transcriptions. Include:
- 5 clean digital scans
- 5 photographed or mildly rotated pages
- 5 lower-contrast or noisy scans
- additional Hindi/English mixed-language documents if those are relevant to your target customers

Create a local, private `manifest.jsonl` using one line per document:

```json
{"file":"contract_scan_01.png","ground_truth":"Unlimited liability. Payment Net 60 days.","ocr_language":"eng","expected_flags":["Uncapped liability","Payment delay"]}
```

Run **from the repository root**:

```powershell
python scripts/benchmark_ocr.py --manifest private/manifest.jsonl --output private/ocr_results.json
```

Metrics include **character error rate (CER), word error rate (WER), mean seconds/document** and optional rule-flag precision/recall for manually labeled clause classes. These are OCR/transcription and rule-screening measures—not legal correctness. Keep per-condition results, number of documents, confidence intervals if possible, and failure cases; avoid making accuracy claims from synthetic smoke tests.

## Deployment instructions

`GET /api/ocr/capabilities` reports whether the live server actually has OCR dependencies and which language packs are installed.

On a local Debian or Docker runtime:

```bash
apt-get update && apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin tesseract-ocr-osd
pip install -r requirements.txt
uvicorn app:app --reload
```

Render currently hosts ContractIQ under its **native Python runtime**, which cannot gain these OS packages merely through `pip install`. Switch the Render service runtime to **Docker** using the repository's Dockerfile, then check `/api/ocr/capabilities`. The existing `render.yaml` deliberately still describes the current native service; changing the YAML alone does not imply an already-created unmanaged service has migrated.

## What is not yet demonstrated

No benchmarked OCR accuracy on real Indian contract scans, no legal expert-reviewed clause recall, no production scale guarantee, no handwriting transcription guarantee, and no reliable Hindi performance estimate. Mixed Hindi output depends on installed trained data and document quality. Future upgrades may include table reconstruction and reviewed key-value extraction, but these are **not** claimed as implemented.

Be especially careful that OCR recognition mistakes can silently change numeric amounts, due dates, and contract obligations. Before the Round 1 submission, test these cases and retain reviewer-verified evidence.
