"""Re-run the document regression and independent excerpt test. See README.md here."""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import scan

TAGS = {"Governing law": "Governing Law", "IP assignment": "Ip Ownership Assignment",
        "Uncapped liability": "Uncapped Liability"}


def verify(path, sha):
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Unexpected version of {path}")


def score(samples):
    counts = {title: dict(tp=0, fp=0, fn=0, tn=0) for title in TAGS}
    n = 0
    for text, labels in samples:
        n += 1
        detected = {f["title"] for f in scan(text)["findings"]}
        for title, tag in TAGS.items():
            pred = title in detected
            key = ("t" if pred == (tag in labels) else "f") + ("p" if pred else "n")
            counts[title][key] += 1
    for result in counts.values():
        tp, fp, fn = (result[k] for k in ("tp", "fp", "fn"))
        result["precision"] = round(tp/(tp+fp), 4) if tp+fp else None
        result["recall"] = round(tp/(tp+fn), 4) if tp+fn else None
    return {"n": n, "counts": counts}


def evaluate(docs_file, excerpts_file):
    verify(docs_file, "007b6a40b0c65247f881627375c3d2e9b6aeeb5dfa89957494feed0765a1a073")
    verify(excerpts_file, "b72e34f44037a590ae66f57609dc74c5b20bc5d107d4c2578c8d35a7395203ee")
    docs = json.loads(docs_file.read_bytes())["data"]
    seen = {d["title"].strip() for d in docs}
    regression = []
    for doc in docs[20:]:
        p = doc["paragraphs"][0]
        if len(p["context"]) <= 200000:
            regression.append((p["context"], {q["id"].split("__")[-1] for q in p["qas"] if q["answers"]}))
    assert len(regression) == 79 and len(seen) == 102
    texts = defaultdict(set)
    with excerpts_file.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            contract = row["contract_id"].strip()
            if contract not in seen:
                texts[contract, row["text"].strip()].add(row["label"].strip())
    sources = len({contract for contract, _ in texts})
    assert sources == 408
    return {"document_regression": score(regression),
            "held_out_source_contracts": sources,
            "excerpt_test": score((text, labels) for (_, text), labels in texts.items())}


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
