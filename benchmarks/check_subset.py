"""Score uninspected examples separately from the full comparison.

Use this same script in a checkout of c32f722 to reproduce the older counts.
For credit and the limitations of this split, see benchmarks/README.md.
"""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from evaluate import score, verify


def evaluate_subset(documents, excerpts):
    verify(documents, "007b6a40b0c65247f881627375c3d2e9b6aeeb5dfa89957494feed0765a1a073")
    verify(excerpts, "b72e34f44037a590ae66f57609dc74c5b20bc5d107d4c2578c8d35a7395203ee")
    seen = {d["title"].strip() for d in json.loads(documents.read_bytes())["data"]}
    samples = defaultdict(set)
    with excerpts.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            contract = row["contract_id"].strip()
            if contract not in seen:
                samples[contract, row["text"].strip()].add(row["label"].strip())
    ids = sorted({c for c, text in samples}, key=lambda c: hashlib.sha256(c.encode()).digest())
    assert len(ids) == 408
    uninspected = set(ids[136:])
    return {"source_contracts": len(uninspected),
            "excerpts": score((text, labels) for (c, text), labels in samples.items()
                              if c in uninspected)}


if __name__ == "__main__":
    print(json.dumps(evaluate_subset(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
