# ContractIQ screening checks

The system highlights clauses for a reader to verify. It can miss relevant terms or raise extra flags. The figures below measure English text matching on CUAD. They do not establish legal correctness or performance on Indian contracts.

## Comparison on the original 4,869 excerpts

The previous version is [c32f722](https://github.com/badshahaditya57-sketch/Contract-IQ/commit/c32f7221168243cebc1e471a7b76f4fb6357ab58). The updated rules recognise additional ownership and vesting language, exceptions before or after a cap, and references to other sections. Both versions use the same scan function and the same set of labelled excerpts. The previous and current counts are in [previous_results.json](previous_results.json) and [results.json](results.json).

| Check | Previous hits | Current hits | Recall before / after | Precision before / after | Extra flags before / after |
|---|---:|---:|---:|---:|---:|
| IP assignment | 46/101 | 72/101 | 45.5% / 71.3% | 75.4% / 84.7% | 15 / 13 |
| Uncapped liability | 47/98 | 79/98 | 48.0% / 80.6% | 81.0% / 82.3% | 11 / 17 |
| Governing law | 323/354 | 323/354 | 91.2% / 91.2% | 100% / 100% | 0 / 0 |

The two revised checks recovered 58 more labelled cases in total, with four more unmatched flags overall. Recall is the share of labelled examples found. Precision is the share of flags carrying the matching label. An unmatched flag can be wording that the dataset labelled for a different purpose. Some excerpts occur in multiple contracts.

## Check on the 272 contracts without manual error inspection

The 408 source contracts are separate from the original 102-document development set. For this release we inspected errors from the first 136 of the 408 contracts after sorting trimmed IDs by SHA-256 of their UTF-8 bytes. We had already seen aggregate results for the full set. Treat the entire 408-contract result as a comparison against the previous version, not a fresh blind test.

The other 272 contracts contain 3,294 excerpts. We did not inspect their individual errors while changing the rules. This subset shares the same dataset and may contain similar wording. See [previous_subset.json](previous_subset.json) and [subset.json](subset.json).

| Check | Previous hits | Current hits | Recall before / after | Precision before / after | Extra flags before / after |
|---|---:|---:|---:|---:|---:|
| IP assignment | 36/77 | 51/77 | 46.8% / 66.2% | 76.6% / 82.3% | 11 / 11 |
| Uncapped liability | 34/69 | 53/69 | 49.3% / 76.8% | 77.3% / 77.9% | 10 / 15 |
| Governing law | 207/233 | 207/233 | 88.8% / 88.8% | 100% / 100% | 0 / 0 |

## Document-level regression checks

The original experiment reserved 20 of 102 documents and excluded three more over the 200,000-character limit. For the remaining 79 documents, at least one flag in a document with the target label counts as a hit. This does not show whether the app found every relevant passage. The current version finds the same number of positive documents and raises more extra flags. Verify any ownership transfer, liability cap or exception against the entire agreement.

| Check | Hits in both versions | Extra flags before / after |
|---|---:|---:|
| IP assignment | 17/18 | 5 / 8 |
| Uncapped liability | 8/8 | 3 / 6 |
| Governing law | 62/63 | 0 / 0 |

## Five separate PDF uploads

[This local check](five_uploads.py) generates five fictional two-page PDFs and posts them individually to the analysis endpoint in one session. Each PDF has a different target clause. The script verifies that each response includes the target wording and the correct page number. All five passed with ten rules configured and no user prompts. See [the results](five_uploads.json). The test measures the upload workflow. It does not compare model accuracy, latency or production throughput.

## Reproduce the results

Install the repository requirements with Python 3.12. Save the two public data files linked below outside the repository. The scripts check both SHA-256 digests and exclude the 102 document IDs from the excerpt set. Each contract contributes one example per distinct trimmed passage, with all matching labels combined.

    python benchmarks/evaluate.py /path/to/test.json /path/to/clauses.csv
    python benchmarks/check_subset.py /path/to/test.json /path/to/clauses.csv
    python benchmarks/five_uploads.py

To reproduce the previous figures, copy check_subset.py into the benchmarks directory in a separate checkout at c32f722. Run the first two commands there. The earlier baseline.json belongs to version 73d35ca. The field held_out_source_contracts in evaluate.py records exclusion from the initial 102 documents only.

Data credit goes to Hendrycks et al., [CUAD, The Atticus Project](https://www.atticusprojectai.org/cuad), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Inputs are the public [document split](https://raw.githubusercontent.com/Break-Through-Tech/Accenture-1T-contract-review-challenge/02d9a294971802dda96095974f3c3453b2f4ecfa/data/test.json) and a [derived excerpt file](https://raw.githubusercontent.com/RamiJaloudi/ai-enabled-contracts-lab/d0ffff4fe0e0ca0785f0140987d600496435aed4/datasets/clauses.csv). We publish the evaluation code and aggregate counts here.
