from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class QuoteRequest(BaseModel):
    request_text: str = Field(min_length=3, max_length=5_000)
    labor_hours: float | None = Field(default=None, ge=0, le=1_000)
    include_travel: bool = True


class ExtractedItem(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: int = Field(default=1, ge=1, le=1_000)


class ParsedRequest(BaseModel):
    items: list[ExtractedItem]
    labor_hours: float = Field(default=0, ge=0, le=1_000)
    parser: Literal["deterministic", "openai"]
    parser_note: str | None = None


class CatalogProduct(BaseModel):
    supplier: str
    reference: str
    name: str
    unit: str = "pièce"
    unit_price_chf: float | None = Field(default=None, ge=0)
    price_type: str
    source_url: HttpUrl
    retrieved_at: str
    aliases: list[str]


class Candidate(BaseModel):
    supplier: str
    reference: str
    name: str


class QuoteLine(BaseModel):
    requested_description: str
    quantity: int
    status: Literal["matched", "needs_review"]
    supplier: str | None = None
    reference: str | None = None
    catalog_name: str | None = None
    unit: str | None = None
    unit_price_chf: float | None = None
    line_material_cost_chf: float | None = None
    price_type: str | None = None
    source_url: str | None = None
    retrieved_at: str | None = None
    reason_code: Literal[
        "authoritative_match",
        "ambiguous_match",
        "price_unavailable",
        "not_found",
    ]
    review_message: str | None = None
    candidates: list[Candidate] = Field(default_factory=list)


class QuoteTotals(BaseModel):
    materials_catalog_chf: float
    materials_margin_rate: float
    materials_margin_chf: float
    materials_billed_chf: float
    labor_hours: float
    labor_rate_chf: float
    labor_chf: float
    travel_chf: float
    subtotal_ex_vat_chf: float
    vat_rate: float
    vat_chf: float
    total_inc_vat_chf: float


class QuoteResponse(BaseModel):
    quote_id: str
    created_at: str
    request_text: str
    parser: Literal["deterministic", "openai"]
    parser_note: str | None = None
    status: Literal["complete", "partial_review_required"]
    lines: list[QuoteLine]
    totals: QuoteTotals
    held_items_count: int
    pricing_note: str
    pdf_url: str

