from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from secrets import token_hex

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .catalog import load_catalog
from .matcher import match_items
from .models import QuoteRequest, QuoteResponse
from .parser import parse_request
from .pdf import build_quote_pdf
from .pricing import calculate_totals


load_dotenv()

APP_ROOT = Path(__file__).parent
STATIC_ROOT = APP_ROOT / "static"
QUOTES: dict[str, QuoteResponse] = {}

app = FastAPI(
    title="SwissQuote — fail-closed HVAC quoting prototype",
    version="0.1.0",
    description=(
        "French request extraction, controlled supplier matching, quote calculation, "
        "and PDF generation. Unknown or unpriced products are held for review."
    ),
)
app.mount("/static", StaticFiles(directory=STATIC_ROOT), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_ROOT / "index.html")


@app.get("/api/health")
def health() -> dict[str, object]:
    return {"status": "ok", "catalog_products": len(load_catalog())}


@app.get("/api/catalog")
def catalog() -> dict[str, object]:
    return {
        "scope": "Curated public demo slice; not a complete supplier catalog.",
        "products": [product.model_dump(mode="json") for product in load_catalog()],
    }


@app.post("/api/quotes", response_model=QuoteResponse)
def create_quote(payload: QuoteRequest) -> QuoteResponse:
    parsed = parse_request(payload.request_text, payload.labor_hours)
    lines = match_items([(item.description, item.quantity) for item in parsed.items])
    totals = calculate_totals(lines, parsed.labor_hours, payload.include_travel)
    held_count = sum(line.status == "needs_review" for line in lines)
    now = datetime.now(timezone.utc)
    quote_id = f"SQ-{now:%Y%m%d}-{token_hex(2).upper()}"

    quote = QuoteResponse(
        quote_id=quote_id,
        created_at=now.isoformat(),
        request_text=payload.request_text,
        parser=parsed.parser,
        parser_note=parsed.parser_note,
        status="partial_review_required" if held_count else "complete",
        lines=lines,
        totals=totals,
        held_items_count=held_count,
        pricing_note=(
            "Seuls les articles associés sans ambiguïté à une référence et à un prix public "
            "contrôlés sont inclus dans les totaux. Les articles à vérifier sont exclus. "
            "Marge matériel 15 %, main-d’œuvre CHF 95/h, déplacement CHF 45 si sélectionné, "
            "TVA 8,1 %."
        ),
        pdf_url=f"/api/quotes/{quote_id}/pdf",
    )
    QUOTES[quote_id] = quote
    return quote


@app.get("/api/quotes/{quote_id}", response_model=QuoteResponse)
def get_quote(quote_id: str) -> QuoteResponse:
    quote = QUOTES.get(quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Devis introuvable ou expiré.")
    return quote


@app.get("/api/quotes/{quote_id}/pdf")
def get_quote_pdf(quote_id: str) -> Response:
    quote = QUOTES.get(quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Devis introuvable ou expiré.")
    pdf_bytes = build_quote_pdf(quote)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{quote_id}.pdf"'},
    )

