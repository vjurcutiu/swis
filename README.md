# SwissQuote — controlled AI quoting prototype

A first-pass prototype for the Swiss plumbing/HVAC brief: turn a French intervention request into a structured quote while refusing to invent supplier references or prices.

The key product decision is simple: **the model may interpret the request, but it never owns commercial truth**. Exact references and prices can only come from controlled catalog rows. Ambiguous, unknown, or unpriced products are marked `À VÉRIFIER` and excluded from material totals.

## What is included

- French free-text quote form with three one-click demo scenarios
- deterministic parser that works with no API key
- optional OpenAI Structured Outputs parser for intent extraction only
- fail-closed catalog matching with source, retrieval date, and price type
- business calculation from the brief:
  - 15% material margin
  - CHF 95/hour labor
  - CHF 45 travel
  - 8.1% VAT
- downloadable, structured PDF
- REST API and interactive OpenAPI documentation
- importable n8n webhook workflow
- Docker Compose setup for the API plus n8n
- contract, matching, parser, pricing, and PDF tests
- two ready-to-open sample PDFs in `output/pdf/`

## Run on Windows

From PowerShell in this folder:

```powershell
.\run.ps1
```

The script creates a virtual environment, installs dependencies, copies `.env.example` to `.env`, opens the browser, and starts the app at:

- UI: `http://127.0.0.1:8000`
- API docs: `http://127.0.0.1:8000/docs`
- health check: `http://127.0.0.1:8000/api/health`

No API key is required. To enable model-assisted extraction, set `OPENAI_API_KEY` in `.env`. The implementation uses the Responses API with a strict Pydantic output shape containing only descriptions, quantities, and labor hours. If the API is unavailable, it falls back to the deterministic parser.

To preview the output without running anything, open:

- `output/pdf/exact-match-sample.pdf`
- `output/pdf/review-gate-sample.pdf`

## Run with Docker and n8n

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Then open:

- SwissQuote: `http://localhost:8000`
- n8n: `http://localhost:5678`

In n8n, import `n8n/swiss-hvac-quote-prototype.json`, activate it, and POST to the webhook URL shown by n8n:

```json
{
  "request_text": "Remplacer un mélangeur Hansgrohe Talis E 110 noir mat. Prévoir 2 heures de travail.",
  "labor_hours": null,
  "include_travel": true
}
```

The imported workflow points to the Compose service URL `http://quote-api:8000/api/quotes`. If n8n runs in a separate Docker container, use `http://host.docker.internal:8000/api/quotes`. If n8n and the API both run directly on Windows, use `http://127.0.0.1:8000/api/quotes`.

## Three demo scenarios

### 1. Exact and priced

> Remplacer un mélangeur Hansgrohe Talis E 110 noir mat. Prévoir 2 heures de travail.

Expected: Sanitas Troesch reference `6416 948.535.000`, public indicative price CHF 282.15, complete calculation, PDF available.

### 2. Ambiguous variant

> Remplacer un mélangeur Hansgrohe Talis E 110. Prévoir 2 heures de travail.

Expected: multiple color/variant candidates, `À VÉRIFIER`, no material price included.

### 3. Known reference without a public price, plus unknown item

> Remplacer un joint HNBR Optipress 15 mm et un adoucisseur 40L. Prévoir 2 heures de travail.

Expected: Nussbaum reference `88093.42` is found but held because its public page does not expose an authoritative price. The adoucisseur is absent from the demo catalog and is also held. Neither gets a fabricated price.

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

## Tests

After dependencies are installed:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests lock down the commercial safety contract: exact matches can be priced; ambiguity, unavailable prices, and unknown products cannot.

## Architecture

```text
French request
      │
      ▼
intent extraction ── optional OpenAI parser / deterministic fallback
      │               (descriptions, quantities, labor only)
      ▼
controlled matcher ── local curated supplier rows
      │
      ├── exact + priced ───────────────► quote calculation
      │
      └── ambiguous / unknown / unpriced ► À VÉRIFIER (excluded)
                                              │
                                              ▼
                                    JSON response + PDF
```

The core quoting service is deliberately separate from n8n. n8n orchestrates triggers and downstream actions; the service owns matching invariants, arithmetic, and PDF generation so the same safety behavior applies from the UI, webhook, tests, or a future CRM integration.

## Catalog scope and provenance

This ZIP contains a **small, curated demonstration slice**, not a supplier database:

- public Sanitas Troesch product rows with public, non-binding target prices
- public Nussbaum HNBR references whose public product page does not expose a price
- no Getaz Miauton feed in this first pass

Every included row stores supplier, exact reference, product name, unit, optional price, price type, source URL, and retrieval date. Production work would replace this JSON file with approved supplier exports/APIs, customer-specific net pricing, refresh jobs, audit history, and an operator review queue.

## Deliberate prototype limits

- quotes are held in memory and disappear on restart
- catalog coverage is intentionally tiny
- matching is conservative and designed for the included scenarios, not every trade synonym
- PDFs are demonstrations, not contractually binding offers
- supplier availability, current net prices, permissions, and commercial terms still need validation
- authentication, tenant separation, CRM/email delivery, database persistence, monitoring, and deployment hardening belong in a paid pilot

## 90-second prospect walkthrough

1. Run the exact example and open the supplier source from the result.
2. Download the PDF and point out the fixed rates and provenance.
3. Run the ambiguous example to show that the system refuses to guess a color/reference.
4. Run the unpriced Nussbaum example to show the distinction between “reference found” and “safe to price.”
5. Open the n8n workflow and explain that email/CRM approval can be added after the review gate.

That sequence demonstrates the hard part of the brief: not merely generating a plausible quote, but keeping AI interpretation separate from auditable commercial data.
