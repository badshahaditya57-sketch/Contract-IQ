"""Measure OCR against HUMAN-CHECKED ground truth; never invent performance.

Manifest JSONL (one document per line):
{"file":"contracts/fictional_01.png","ground_truth":"The vendor accepts unlimited liability.","ocr_language":"eng","expected_flags":["Uncapped liability"]}

Use only fictional, public-domain, licensed or explicitly consented documents.
Ground truth must be transcribed manually and checked. Do not store client
contracts or confidential text in the public GitHub repository.

Run: python scripts/benchmark_ocr.py --manifest private/ocr_eval.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def distance(a: list[str], b: list[str]) -> int:
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i]
        for j, right in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[-1] + 1,
                               previous[j - 1] + (left != right)))
        previous = current
    return previous[-1]


def normalize(value: str) -> str:
    return " ".join(re.sub(r"\s+", " ", value.strip().lower()).split())


def run(manifest: Path) -> dict:
    if not manifest.exists():
        raise FileNotFoundError(manifest)
    samples = []
    counts = {"char_distance": 0, "char_reference": 0, "word_distance": 0,
              "word_reference": 0, "flag_tp": 0, "flag_fp": 0, "flag_fn": 0}
    for index, raw_line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not raw_line.strip():
            continue
        row = json.loads(raw_line)
        file_path = (manifest.parent / row["file"]).resolve()
        if not file_path.is_file() or not file_path.is_relative_to(manifest.parent.resolve()):
            raise ValueError(f"Entry {index} must point to a local file beneath the manifest folder.")
        reference = normalize(row["ground_truth"])
        if not reference:
            raise ValueError(f"Entry {index} has no human-reviewed transcription.")
        started = time.perf_counter()
        with file_path.open("rb") as stream:
            response = client.post("/api/analyze",
                                   files={"file": (file_path.name, stream, "application/octet-stream")},
                                   data={"ocr_language": row.get("ocr_language", "eng")})
        elapsed = time.perf_counter() - started
        if response.status_code != 200:
            samples.append({"file": row["file"], "status": response.status_code,
                            "error": str(response.json().get("detail", "failed"))[:250]})
            continue
        data = response.json()
        if data.get("segments_truncated"):
            raise ValueError("Evaluation document exceeds the 200-segment result view; refusing partial-text CER.")
        output = normalize(" ".join(segment["text"] for segment in data["document_segments"]))
        cd = distance(list(output), list(reference))
        wd = distance(output.split(), reference.split())
        counts["char_distance"] += cd
        counts["char_reference"] += len(reference)
        counts["word_distance"] += wd
        counts["word_reference"] += len(reference.split())
        expected = set(row.get("expected_flags", []))
        detected = {f["title"] for f in data["findings"]}
        if "expected_flags" in row:
            counts["flag_tp"] += len(expected & detected)
            counts["flag_fp"] += len(detected - expected)
            counts["flag_fn"] += len(expected - detected)
        samples.append({
            "file": row["file"], "status": 200, "seconds": round(elapsed, 2),
            "characters": len(reference), "character_error_rate": round(cd / len(reference), 4),
            "word_error_rate": round(wd / max(1, len(reference.split())), 4),
            "ocr_pages": data["ocr_pages"],
            "mean_engine_confidence": data["ocr_summary"]["mean_confidence"],
            "flags_detected": sorted(detected),
            "warning": "Synthetic or curated benchmark only; not a general accuracy guarantee."
        })
    success = [s for s in samples if s["status"] == 200]
    if not success:
        raise ValueError("No evaluation documents were successfully processed.")
    tp, fp, fn = (counts[k] for k in ("flag_tp", "flag_fp", "flag_fn"))
    return {
        "documents_passed": len(success), "documents_total": len(samples),
        "micro_character_error_rate": round(counts["char_distance"] / max(1, counts["char_reference"]), 4),
        "micro_word_error_rate": round(counts["word_distance"] / max(1, counts["word_reference"]), 4),
        "mean_seconds": round(sum(s["seconds"] for s in success) / len(success), 2),
        "flag_precision_if_labeled": round(tp / (tp + fp), 4) if tp + fp else None,
        "flag_recall_if_labeled": round(tp / (tp + fn), 4) if tp + fn else None,
        "method_note": "Comparison against user-supplied human-checked transcripts; numbers are not legal accuracy.",
        "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    summary = run(args.manifest.resolve())
    result = json.dumps(summary, indent=2, ensure_ascii=False)
    print(result)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
