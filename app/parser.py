from __future__ import annotations

import os
import re

from pydantic import BaseModel, Field

from .models import ExtractedItem, ParsedRequest


LABOR_RE = re.compile(
    r"(?P<hours>\d+(?:[.,]\d+)?)\s*(?:h(?:eures?)?|heures?)\b",
    flags=re.IGNORECASE,
)
ITEM_SPLIT_RE = re.compile(
    r"(?:[;\n]+|,\s*(?=(?:et\s+)?(?:un|une|\d+))|\s+et\s+(?=(?:un|une|\d+)\s+))",
    flags=re.IGNORECASE,
)
LABOR_PHRASE_RE = re.compile(
    r"(?:prévoir|compter|main[- ]d['’]oeuvre|travail)?\s*"
    r"\d+(?:[.,]\d+)?\s*(?:h(?:eures?)?|heures?)"
    r"(?:\s+de\s+(?:travail|main[- ]d['’]oeuvre))?",
    flags=re.IGNORECASE,
)
LEADING_ACTION_RE = re.compile(
    r"^(?:merci\s+de\s+)?(?:installer|remplacer|poser|fournir|prévoir)\s+",
    flags=re.IGNORECASE,
)
LEADING_ARTICLE_RE = re.compile(r"^(?:un|une|des|le|la|les)\s+", flags=re.IGNORECASE)
LEADING_QUANTITY_RE = re.compile(r"^(?P<quantity>\d+)\s+(?P<rest>.+)$", flags=re.IGNORECASE)


class LLMExtraction(BaseModel):
    items: list[ExtractedItem] = Field(default_factory=list)
    labor_hours: float | None = Field(default=None, ge=0, le=1_000)


def _extract_quantity(raw_part: str) -> tuple[int, str]:
    part = LEADING_ACTION_RE.sub("", raw_part.strip())
    article_stripped = LEADING_ARTICLE_RE.sub("", part)

    quantity_match = LEADING_QUANTITY_RE.match(article_stripped)
    if quantity_match:
        return int(quantity_match.group("quantity")), quantity_match.group("rest").strip()

    action_quantity = re.match(
        r"^(?:un|une|des|le|la|les)?\s*(?P<quantity>\d+)\s+(?P<rest>.+)$",
        part,
        flags=re.IGNORECASE,
    )
    if action_quantity:
        return int(action_quantity.group("quantity")), action_quantity.group("rest").strip()

    return 1, article_stripped.strip()


def deterministic_parse(request_text: str, labor_override: float | None = None) -> ParsedRequest:
    labor_match = LABOR_RE.search(request_text)
    inferred_hours = float(labor_match.group("hours").replace(",", ".")) if labor_match else 0.0
    labor_hours = labor_override if labor_override is not None else inferred_hours

    product_text = LABOR_PHRASE_RE.sub("", request_text)
    product_text = re.sub(r"\b(?:prévoir|compter)\s*\.?\s*$", "", product_text, flags=re.IGNORECASE)
    raw_parts = [part.strip(" .,:-") for part in ITEM_SPLIT_RE.split(product_text)]

    items: list[ExtractedItem] = []
    for raw_part in raw_parts:
        if not raw_part:
            continue
        quantity, description = _extract_quantity(raw_part)
        description = description.strip(" .,:-")
        if description and not re.fullmatch(r"(?:prévoir|compter|travail)", description, re.IGNORECASE):
            items.append(ExtractedItem(description=description, quantity=quantity))

    if not items:
        items = [ExtractedItem(description=request_text.strip(), quantity=1)]

    return ParsedRequest(
        items=items,
        labor_hours=labor_hours,
        parser="deterministic",
        parser_note="Analyse locale déterministe; aucune clé API utilisée.",
    )


def _openai_parse(request_text: str, labor_override: float | None = None) -> ParsedRequest:
    from openai import OpenAI

    client = OpenAI()
    response = client.responses.parse(
        model=os.getenv("OPENAI_MODEL", "gpt-5.6"),
        input=[
            {
                "role": "system",
                "content": (
                    "Extrais uniquement les produits demandés, leur quantité, et le nombre "
                    "d'heures de travail depuis la demande française. Ne propose jamais de "
                    "référence fournisseur, de prix, de produit de remplacement ou de calcul. "
                    "Conserve les marques, modèles, dimensions, couleurs et variantes dans la "
                    "description."
                ),
            },
            {"role": "user", "content": request_text},
        ],
        text_format=LLMExtraction,
    )
    extracted = response.output_parsed
    if extracted is None or not extracted.items:
        raise ValueError("Le modèle n'a retourné aucun produit structuré.")

    labor_hours = labor_override if labor_override is not None else (extracted.labor_hours or 0.0)
    return ParsedRequest(
        items=extracted.items,
        labor_hours=labor_hours,
        parser="openai",
        parser_note=(
            "Le modèle a extrait l'intention uniquement. Les références et prix ont été "
            "résolus séparément dans le catalogue contrôlé."
        ),
    )


def parse_request(request_text: str, labor_override: float | None = None) -> ParsedRequest:
    if not os.getenv("OPENAI_API_KEY"):
        return deterministic_parse(request_text, labor_override)

    try:
        return _openai_parse(request_text, labor_override)
    except Exception as exc:
        parsed = deterministic_parse(request_text, labor_override)
        parsed.parser_note = (
            "Analyse locale de secours utilisée après indisponibilité du parseur IA "
            f"({type(exc).__name__})."
        )
        return parsed

