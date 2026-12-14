<div align="center">

<img src="docs/assets/hero.svg" alt="ContractIQ robot scanning a contract with gently appearing risk highlights; Understand Before You Sign." width="1200">

# ContractIQ

### Understand Before You Sign.

**A contract intelligence workspace for preliminary risk screening, commercial term extraction and document comparison.**

[![Python](https://img.shields.io/badge/Python-3.12-786958?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-302820?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Backend tests](https://github.com/badshahaditya57-sketch/Contract-IQ/actions/workflows/tests.yml/badge.svg)](https://github.com/badshahaditya57-sketch/Contract-IQ/actions/workflows/tests.yml)
[![Browser tests](https://github.com/badshahaditya57-sketch/Contract-IQ/actions/workflows/browser-smoke.yml/badge.svg)](https://github.com/badshahaditya57-sketch/Contract-IQ/actions/workflows/browser-smoke.yml)

**Team Tejas · IIT Patna · Pitch It Up, E-Summit 2027**

[Explore features](#product-workspace) · [Architecture](#system-architecture) · [Run locally](#getting-started) · [Demo](#demonstration)

</div>

---

<img src="docs/assets/divider.svg" alt="Subtle champagne circuit divider with a moving pulse." width="1200">

## Why ContractIQ?

A contract is more than a document: it defines how a business gets paid, what it owns, and what it may be liable for. For freelancers, early-stage startups and small businesses, reviewing these obligations can be difficult without dedicated legal resources.

ContractIQ explores a practical first layer of contract review. Instead of presenting an opaque verdict, it identifies recognizable contractual patterns, surfaces the supporting text and suggests questions worth discussing before signing.

The objective is not to replace legal counsel. It is to make the initial review more structured, transparent and accessible.

<img src="docs/assets/divider.svg" alt="Subtle circuit divider between sections." width="1200">

## Product workspace

The application combines a FastAPI backend with a responsive, eight-section browser workspace. Its Espresso & Champagne visual identity uses a cinematic contract-signing homepage and right-hand navigation.

| Workspace | What it does |
| --- | --- |
| Overview | Cinematic introduction, API-grounded fictional contract preview, severity breakdown, commercial terms and guided review workflow |
| Contract Analyzer | Upload PDF, DOCX or TXT files and inspect detected patterns |
| Risk Intelligence | Expand findings to inspect evidence and suggested review points |
| Financial Obligations | Surface monetary amounts, percentages and time periods |
| Compare Drafts | Identify added, removed and replaced text |
| Reports | Export structured JSON summaries; PDF reports for uploads are available in the analyzer |
| How It Works | Explain the methodology and limitations |
| Settings | Adjust compact layout and background motion for the current session |

<img src="docs/assets/pipeline.svg" alt="Animated conveyor showing a document passing through Upload, Parse, Screen, Extract and Report, overseen by a friendly robot." width="1200">

### Advanced review tools

The existing analyzer now includes an evidence-linked document segment viewer with priority highlights and keyword search, a pre-signature checklist, an obligation/notice-term review list, session-only custom keyword alerts, and an illustrative financial scenario calculator. Draft comparison also displays changes in matched rule categories. These tools do not establish legal meaning, exact deadline dates or calibrated financial exposure.

**Scope:** The viewer displays up to 200 text segments and is not a page-accurate PDF renderer. Custom alerts and checklist selections are session-only; JSON and TXT exports are available. Contract portfolio storage, user authentication, verified calendar reminders, and legally validated alternative clause drafting are **not implemented**.

The Overview now displays a clearly labeled fictional-agreement preview until a contract is analyzed in the current session. Its overview panels show rule-category counts, priority findings, extracted terms, and navigation into the actual review tools. These are neither customer metrics nor validated legal-risk probabilities.

## System architecture

![ContractIQ system architecture: document parsing, risk screening, financial extraction, reporting and draft comparison](docs/architecture.svg)

### Technical implementation

| Layer | Technology |
| --- | --- |
| API and serving | Python, FastAPI, Uvicorn |
| PDF extraction | PyMuPDF |
| DOCX extraction | python-docx |
| Screening | Regular expressions and deterministic text segmentation |
| Draft comparison | Python difflib |
| Report generation | ReportLab |
| Frontend | HTML, CSS, vanilla JavaScript |
| Quality checks | pytest, Playwright, GitHub Actions |
| Deployment configuration | Render Blueprint |

### Screening methodology

The current engine checks ten configured pattern categories, including uncapped liability, broad indemnity, IP assignment, automatic renewal, delayed payment, late fees, early termination, exclusivity, confidentiality and governing law.

Each matched category returns a severity label, evidence snippets, a short explanation and a suggested review point. The exposure indicator is computed as:

```text
indicator = min(100, 24 × high + 11 × medium + 3 × low)
```

Here, high, medium and low count matched rule categories, not individual clause occurrences. The weights are design choices for the prototype, not empirically calibrated legal-risk estimates. A score of zero does not establish that a contract is safe.

<img src="docs/assets/divider.svg" alt="Subtle circuit divider before the demonstration." width="1200">

## Demonstration

Use **Explore sample analysis** on the homepage to review the included fictional vendor services agreement without uploading personal documents.

The sample contains a contract amount of INR 5,00,000, Net 60 payment terms, a 2% weekly penalty, broad indemnity and automatic renewal language. The workspace exposes matched patterns alongside their source text and extracted commercial terms.

For a live demonstration:

1. Open the cinematic homepage.
2. Launch the fictional sample analysis.
3. Filter findings by severity and inspect the evidence.
4. Open Financial Obligations and Reports.
5. Compare two text-based drafts to demonstrate revision tracking.

Actual browser screenshots and video verification are generated by the [browser workflow](https://github.com/badshahaditya57-sketch/Contract-IQ/actions/workflows/browser-smoke.yml) and published as the `ContractIQ-browser-preview` artifact when available.

<img src="docs/assets/divider.svg" alt="Subtle circuit divider before setup instructions." width="1200">

## Getting started

Python 3.12 is the recommended development environment.

```bash
git clone https://github.com/badshahaditya57-sketch/Contract-IQ.git
cd Contract-IQ
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install dependencies and start the server:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open [localhost:8000](http://localhost:8000). Interactive API documentation is available at [localhost:8000/docs](http://localhost:8000/docs).

No paid AI API key or database is required.

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /api/health | Service health and prototype mode |
| GET | /api/sample | Analyze the fictional sample |
| POST | /api/analyze | Analyze multipart upload (file) |
| POST | /api/compare | Compare multipart uploads (original, revised) |
| POST | /api/report | Generate PDF report from multipart upload (file) |

## Repository structure

```text
Contract-IQ/
├── app.py                      # API, parsing and screening engine
├── static/
│   ├── index.html              # Workspace layout
│   ├── style.css               # Visual theme and responsive styles
│   ├── app.js                  # Navigation and interactive analysis
│   └── contract-signing.mp4    # Homepage footage
├── samples/
│   └── demo_contract.txt       # Fictional demonstration agreement
├── tests/
│   ├── test_app.py             # API smoke tests
│   ├── browser_smoke.py        # Browser interaction checks
│   └── browser_preview.py      # Screenshots and playback checks
├── .github/workflows/          # Automated quality checks
├── requirements.txt
├── render.yaml
└── README.md
```

## Testing and reproducibility

```bash
python -m pip install pytest httpx
python -m pytest -q
```

Browser checks use Playwright with Chromium. With the application running on port 8000 in a separate terminal:

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
python tests/browser_preview.py
```

The workflows check API behavior, navigation, sample analysis, severity filtering, report interactions and video playback. See [GitHub Actions](https://github.com/badshahaditya57-sketch/Contract-IQ/actions) for current results rather than assuming that every revision passes.

## Deployment

A Render Blueprint is included in `render.yaml`, configured for a free Python web service.

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Health check: `/api/health`

Public deployment has not yet been confirmed.

<img src="docs/assets/divider.svg" alt="Subtle circuit divider before responsible use and limitations." width="1200">

## Responsible use and limitations

ContractIQ is an early-stage engineering prototype, not a validated legal AI system or a substitute for professional legal advice.

- Screening is rule-based; no LLM, OCR or jurisdiction-aware legal reasoning is implemented.
- Evidence references text segments, not verified page-level citations.
- Financial candidates require contextual interpretation.
- Uploads are limited to 8 MB, PDFs to 120 pages, and analysis text to 200,000 characters.
- The application processes uploaded documents in memory without an application database. Hosting infrastructure may retain logs; production security and privacy controls have not been independently audited.
- Use fictional or non-sensitive documents for demonstrations.

## Development roadmap

| Stage | Direction |
| --- | --- |
| Current MVP | Transparent screening, evidence, commercial terms, comparison and reports |
| Next | Clause-level evaluation dataset, precision/recall benchmarking and improved evidence locations |
| Research | OCR, contextual NLP and source-grounded legal retrieval |
| Pilot readiness | Expert review, stronger privacy controls and structured user feedback |

These are planned improvements, not claims of existing functionality or measured accuracy.

## Team and acknowledgements

**Team Tejas — IIT Patna**

Aditya Raj · AI/ML & GTM

Built for Pitch It Up, IIT Patna E-Summit 2027.

Homepage footage: [Alena Darmel / Pexels](https://www.pexels.com/video/close-up-view-of-a-person-signing-a-contract-7646698/).

---

<div align="center">

**ContractIQ** — Every clause deserves a closer look.

</div>
