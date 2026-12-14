# ContractIQ Indian statutory RAG — coverage and provenance

**Status:** A working, section-cited **full-text retrieval pipeline**, with a local
extractive answer mode and an optional external-LLM answer mode. This is **not**
a complete, authenticated, continuously updated corpus of all Indian laws.

## What is actually indexed

| Act | Packaged scope | Provenance | Currency |
| --- | --- | --- | --- |
| Indian Contract Act, 1872 | 266 numbered source sections, including sections marked repealed; inapplicable/repealed text is excluded from search when recognized | Full-text secondary transcription from [ClauseIQ's public statutory JSON](https://github.com/Pulkitgupta17/ClauseIQ/blob/main/data/laws/indian_contract_act_1872.json), attributed there to the [official India Code consolidated PDF](https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf) | Transcription version dated 2026-06-25; **not independently checked for current amendments, state variations or judicial construction** |

The app reads `data/laws/*.json` at startup. `GET /api/rag/coverage`
returns actual searchable section and passage counts, source versions and source links.
The system will never claim to index an Act that is not present.

### Other important Indian sources — **NOT indexed yet**

These are candidates for a manually audited expansion, not live RAG coverage:

- [Specific Relief Act, 1963 (India Code)](https://www.indiacode.nic.in/bitstream/123456789/1583/7/A1963-47.pdf)
- [Information Technology Act, 2000 (India Code)](https://www.indiacode.nic.in/bitstream/123456789/13116/1/it_act_2000_updated.pdf)
- [Digital Personal Data Protection Act, 2023 (India Code)](https://www.indiacode.nic.in/bitstream/123456789/22037/1/a2023-22.pdf)

**Caution:** An Act's enactment date is not the same as full commencement. In
particular, data-protection obligations may depend on later commencement
notifications and implementing rules. Independent verification is essential.

## Pipeline and evidence safeguards

1. Load only versioned, local statutory JSON sources from `data/laws`.
2. Split actual section text into bounded, overlapping passage chunks.
3. Build a deterministic BM25 lexical index with a bounded, transparent
   contract-topic boost and support for exact section-number queries.
4. Return passage-level citation IDs (e.g. `ICA_1872:S74:P1`), section
   number and title, exact quoted excerpt, source URL, source-version date
   and content hash. Repealed provisions are omitted when recognized.
5. Abstain on out-of-domain or insufficiently supported questions.
6. In **extractive** mode, construct the answer solely from retrieved
   passages. This mode requires no LLM or external key.
7. In **optional LLM** mode, send only the explicit user question and
   selected contract excerpt after consent, together with a small set
   of cited retrieved passages. No arbitrary URLs are fetched. Citation
   IDs not present in the provided evidence are rejected before output.
   Model explanations remain unverified.
8. Verify against official updated sources and appropriate case law
   before making actual legal decisions.

### API endpoints

| Endpoint | Role |
| --- | --- |
| `GET /api/rag/coverage` | Indexed Acts, section counts and source metadata |
| `GET /api/rag/search?q=section%2074%20penalty` | Full-text passage retrieval with section citations |
| `POST /api/rag/ask` | Deterministic extractive cited answer by default |
| `POST /api/rag/ask` with `{"question":"...","use_llm":true,"consent":true}` | Optional citation-restricted synthesis (requires secure server-side API key) |
| `GET /api/legal/retrieve?q=...` | Legacy curated section-heading research lookup |

The public UI uses **full-text /api/rag/search** and the **extractive /api/rag/ask**
by default. The existing opt-in clause explanation uses retrieved full text,
but remains disabled without the external provider key.

### Examples

```bash
curl "http://localhost:8000/api/rag/coverage"
curl "http://localhost:8000/api/rag/search?q=section%2074%20contractual%20penalties"
curl -X POST "http://localhost:8000/api/rag/ask" \
  -H "Content-Type: application/json" \
  -d '{"question":"What does section 74 say about contractual penalties?"}'
```

## Adding another Act safely

1. Download the official, consolidated PDF from India Code/Gazette and
   inspect its front matter, amendment notes and commencement provisions.
2. Generate a **draft outside the live corpus**:

   ```bash
   python scripts/draft_law_from_pdf.py --pdf official.pdf \
     --act-code SRA_1963 --title "Specific Relief Act, 1963" \
     --source-url "https://www.indiacode.nic.in/..." \
     --start-page 9 --version "manually-verified-2026-12"
   ```

   The start page is **illustrative only**; inspect the actual PDF. Automated
   extraction can confuse section headings with footnotes or contents.
3. Compare **every** section, repeal note, exception and footnote against
   the official source. Document official source date, effective dates,
   local amendments, exact provenance and an editor-reviewed version.
4. Move the audited, corrected JSON to `data/laws/<act_code>.json`.
5. Run `python scripts/validate_law_corpus.py` and
   `python -m pytest -q`. The validator checks format and allowed
   source domains, **not** legal correctness.
6. Add regression questions for the new Act. Deploy only after review.

The retrieval index rebuilds on process restart. No vector-service,
database account or additional cloud infrastructure is needed.

## Evaluation and risks

Automated tests check exact-section retrieval, quote-backed answers,
empty-result abstention, source-link structure, key secrecy, explicit
consent, and rejection of fabricated AI citations. They **do not**
constitute a scored evaluation of recall, precision, legal correctness
or hallucination rate on real Indian-law questions.

Known limitations: transcription artifacts, missed amendments, incomplete
state legislation and rules, partial/not-yet-commenced provisions,
judicial interpretation and case law, keyword retrieval errors, model
confabulation, and weakly applicable context. **Never use this prototype
as a substitute for qualified Indian legal advice.** Do not upload
sensitive contracts to an unverified publicly accessible service.
