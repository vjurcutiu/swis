# SwissQuote

A fail-closed AI quoting prototype for Swiss plumbing and HVAC work.

SwissQuote turns a French intervention request into a structured, traceable quote while keeping commercial facts outside the language model. The model may interpret what the customer asked for; supplier references, prices, margins, taxes, and totals remain controlled and auditable.

> **Core guarantee:** if a product is ambiguous, unknown, or missing an authoritative price, SwissQuote marks it **À VÉRIFIER** and excludes it from material totals.

## Why this prototype matters

A plausible quote is easy to generate. A quote that can explain exactly where every product reference and price came from is the harder, commercially useful problem.

This prototype demonstrates:

- French free-text request extraction
- optional OpenAI Structured Outputs parsing
- deterministic fallback with no API key
- controlled supplier-catalog matching
- explicit ambiguity and missing-price review gates
- reproducible pricing rules
- downloadable A4 PDF quotes
- REST API and interactive OpenAPI documentation
- n8n webhook orchestration
- contract tests for the safety boundary

Two generated examples are available without running the application:

- [Exact-match quote](output/pdf/exact-match-sample.pdf)
- [Review-gate quote](output/pdf/review-gate-sample.pdf)

## AI boundary

| Responsibility | AI | Controlled application code |
|---|:---:|:---:|
| Extract product descriptions | Yes | Fallback available |
| Extract quantities and labor hours | Yes | Validated |
| Select supplier reference | No | Yes |
| Supply or invent a price | No | Yes |
| Apply margin, labor, travel, or VAT | No | Yes |
| Decide whether human review is required | No | Yes |
| Generate the final PDF | No | Yes |

The optional model returns only this type of structure:

```json
{
  "items": [
    {
      "description": "Hansgrohe Talis E 110 noir mat",
      "quantity": 1
    }
  ],
  "labor_hours": 2
}
```

That structured intent is passed to the controlled matcher. The model never receives authority to create catalog references or commercial values.

## Quote rules implemented

The demonstration uses the rates from the project brief:

- material margin: **15%**
- labor: **CHF 95/hour**
- travel: **CHF 45**
- VAT: **8.1%**

Only uniquely matched products with a stored authoritative price enter the material subtotal.

## Quick start on Windows

Requirements:

- Python 3.12+
- PowerShell
- internet access for the initial dependency installation

Clone the repository and enter it:

```powershell
git clone https://github.com/vjurcutiu/swis.git
cd swis
```

If PowerShell blocks unsigned local scripts, allow this script for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\run.ps1
```

The launcher creates `.venv`, installs dependencies, creates `.env` from the safe example, opens the browser, and starts the API.

Open:

- application: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs
- health check: http://127.0.0.1:8000/api/health

### Manual startup

No activation script is required:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Enable AI extraction

The application works without an API key. In that mode it uses the local deterministic parser.

To enable model-assisted extraction, edit the local `.env` file:

```env
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=gpt-5.6
```

Restart the server afterward. If the model API is unavailable or returns an invalid structure, the application automatically falls back to deterministic parsing and reports that fallback in the quote response.

Never commit the real `.env` file. The repository includes only `.env.example` with an empty key.

## Demo scenarios

### Exact product and public price

```text
Remplacer un mélangeur Hansgrohe Talis E 110 noir mat.
Prévoir 2 heures de travail.
```

Expected result:

- Sanitas Troesch
- reference `6416 948.535.000`
- public indicative price CHF 282.15
- complete calculation and PDF

### Ambiguous variant

```text
Remplacer un mélangeur Hansgrohe Talis E 110.
Prévoir 2 heures de travail.
```

Expected result:

- multiple plausible variants
- `À VÉRIFIER`
- no material price included

### Known reference without an authoritative public price

```text
Remplacer un joint HNBR Optipress 15 mm et un adoucisseur 40L.
Prévoir 2 heures de travail.
```

Expected result:

- Nussbaum reference `88093.42` is identified but held because the public source does not expose a usable price
- the unknown adoucisseur is also held
- neither item receives a fabricated price

## API example

```powershell
$body = @{
    request_text = "Installer 2 mélangeurs Hansgrohe Talis S 100 chromés sans vidage. Prévoir 3 heures de travail."
    labor_hours = $null
    include_travel = $true
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8000/api/quotes" `
    -ContentType "application/json" `
    -Body $body
```

Main endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service and catalog health |
| `GET` | `/api/catalog` | Curated demonstration catalog |
| `POST` | `/api/quotes` | Parse, match, and calculate a quote |
| `GET` | `/api/quotes/{quote_id}` | Retrieve an in-memory quote |
| `GET` | `/api/quotes/{quote_id}/pdf` | Download the generated PDF |

## n8n workflow

The importable workflow is located at:

```text
n8n/swiss-hvac-quote-prototype.json
```

It accepts a webhook request, calls the controlled quote API, and returns the structured result. This keeps n8n responsible for orchestration while the service owns validation, pricing invariants, and PDF generation.

With Docker Compose:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Then open:

- SwissQuote: http://localhost:8000
- n8n: http://localhost:5678

The imported workflow targets `http://quote-api:8000/api/quotes` inside Compose. Change the HTTP Request node to `http://127.0.0.1:8000/api/quotes` when both services run directly on Windows.

## Architecture

```mermaid
flowchart LR
    A[French request] --> B{Intent extraction}
    B -->|API key configured| C[Structured AI parser]
    B -->|No key or fallback| D[Deterministic parser]
    C --> E[Controlled catalog matcher]
    D --> E
    E -->|Exact reference and price| F[Deterministic pricing]
    E -->|Ambiguous, unknown, or unpriced| G[Human review gate]
    F --> H[JSON response and PDF]
    G --> H
```

The service boundary is intentional: UI, n8n, a future CRM, or another client can all call the same API and receive the same safety behavior.

## Project structure

```text
app/
  data/catalog.json       Curated supplier rows and provenance
  parser.py               Optional structured AI extraction + fallback
  matcher.py              Fail-closed deterministic matching
  pricing.py              Reproducible CHF calculations
  pdf.py                  A4 quote generation
  main.py                 FastAPI routes
  static/                 Browser interface
n8n/                      Importable workflow
output/pdf/               Ready-to-open sample quotes
tests/                    Parser, matcher, pricing, API, and PDF contracts
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Current result: **10 tests passing**.

The tests cover:

- exact supplier matching
- ambiguous variants
- known references with unavailable prices
- unknown products
- fixed-rate and VAT calculations
- exclusion of held items from material totals
- API response contracts
- generated PDF responses

## Catalog provenance and scope

This repository contains a small demonstration slice, not a complete supplier database:

- selected public Sanitas Troesch rows with non-binding public target prices
- selected public Nussbaum HNBR references whose public page does not expose a usable price
- no Getaz Miauton feed in this first pass

Each row records the supplier, exact reference, product name, unit, optional price, price type, source URL, and retrieval date.

A production pilot would replace the static JSON with approved supplier exports or APIs, customer-specific net pricing, refresh jobs, audit history, and an operator review queue.

## Prototype limitations

- quotes are stored in memory and disappear when the server restarts
- catalog coverage is intentionally narrow
- matching is conservative and tuned to the included demonstration data
- supplier availability and current commercial terms are not refreshed automatically
- there is no authentication or tenant separation
- n8n uses a floating container tag in this first pass
- PDFs are demonstrations, not contractually binding offers
- deployment hardening, persistence, monitoring, CRM/email delivery, and review-queue UX remain pilot work

## Suggested walkthrough

1. Run the exact-match example and open its supplier source.
2. Download the PDF and show the fixed business rules.
3. Run the ambiguous example and show that no variant is guessed.
4. Run the unpriced Nussbaum example and show the difference between “reference found” and “safe to price.”
5. Open the n8n workflow and explain where CRM, approval, and email delivery would attach.

The result is intentionally small but complete enough to demonstrate the central engineering decision: AI interprets the request, while auditable application logic controls commercial truth.
