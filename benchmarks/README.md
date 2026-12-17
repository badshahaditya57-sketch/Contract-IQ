# ContractIQ screening checks

The three rules look for wording that deserves review. A flag can be wrong. Missing a flag does not mean the contract is safe. Results cover English CUAD examples, not Indian service agreements, uploads, OCR, or legal correctness. For the [fictional design agreement](https://contractiq-demo.onrender.com/?demo=invoice), the app flags the payment wording. A person must check the full agreement for an approval deadline.

## Unseen source contracts

We kept 408 CUAD source contracts out of rule development. We scored 4,869 labelled excerpts from those contracts, one at a time, using the production scan function. We merged identical trimmed excerpts within each contract and combined their labels. The previous version is 73d35ca. The three rules were frozen before the first run. A subsequent fix for the synthetic negative "does not provide for unlimited liability" left all reported results unchanged.

| Excerpt label | Old hits | New hits | Misses | Extra flags | Recall | Precision |
|---|---:|---:|---:|---:|---:|---:|
| Governing Law | 60/354 | 323/354 | 31 | 0 | 91.2% | 100% |
| Ip Ownership Assignment | 0/101 | 46/101 | 55 | 15 | 45.5% | 75.4% |
| Uncapped Liability | 0/98 | 47/98 | 51 | 11 | 48.0% | 81.0% |

An extra flag is a prediction without the matching dataset label. An excerpt chosen for a different label may still mention the target. This makes precision relative to the dataset. Excerpts may share boilerplate and are not independent full contracts. The rules can miss implicit transfers and exceptions to a liability cap. Always read those terms manually.

## Earlier document set, used during development

The first 20 of 102 documents were set aside in the original experiment. Three of the other 82 exceeded the 200,000-character limit. We inspected misses while revising these rules, so these 79 documents are now regression checks. A document hit means at least one flag in a document carrying the label. It does not establish that the evidence matches every annotated clause.

| Document label | Old hits | New hits | Misses | Extra flags |
|---|---:|---:|---:|---:|
| Governing Law | 21/63 | 62/63 | 1 | 0 |
| Ip Ownership Assignment | 0/18 | 17/18 | 1 | 5 |
| Uncapped Liability | 0/8 | 8/8 | 0 | 3 |

## Reproduce the counts

Install the project requirements in a Python 3.12 environment. Download the two files below into a separate directory. The script checks their SHA-256 digests. Run from the repository root.

    python benchmarks/evaluate.py /path/to/test.json /path/to/clauses.csv

Compare with [results.json](results.json). To reproduce [baseline.json](baseline.json), copy the same evaluation script to the benchmarks directory of a separate checkout at 73d35ca and run it there. Text matching uses no API key. Excerpt contracts are excluded by matching their trimmed IDs against all 102 original document titles.

Data credit goes to Hendrycks et al., [CUAD, The Atticus Project](https://www.atticusprojectai.org/cuad), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Inputs are the public [document split](https://raw.githubusercontent.com/Break-Through-Tech/Accenture-1T-contract-review-challenge/02d9a294971802dda96095974f3c3453b2f4ecfa/data/test.json) and a [derived excerpt file](https://raw.githubusercontent.com/RamiJaloudi/ai-enabled-contracts-lab/d0ffff4fe0e0ca0785f0140987d600496435aed4/datasets/clauses.csv). We publish the evaluation code and aggregate counts here.
