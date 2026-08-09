from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .catalog import load_catalog
from .models import Candidate, CatalogProduct, QuoteLine


STOPWORDS = {
    "a",
    "au",
    "aux",
    "avec",
    "de",
    "des",
    "du",
    "en",
    "et",
    "installer",
    "installation",
    "la",
    "le",
    "les",
    "melangeur",
    "mitigeur",
    "monobloc",
    "piece",
    "pieces",
    "poser",
    "remplacer",
    "robinet",
    "un",
    "une",
}


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", ascii_text.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def token_set(value: str) -> set[str]:
    tokens: set[str] = set()
    for raw_token in normalize(value).split():
        token = raw_token
        if len(token) > 4 and token.endswith("s"):
            token = token[:-1]
        if token not in STOPWORDS:
            tokens.add(token)
    return tokens


@dataclass(frozen=True)
class ScoredProduct:
    product: CatalogProduct
    score: float
    overlap: int
    exact_alias: bool


def _score_product(description: str, product: CatalogProduct) -> ScoredProduct:
    query_tokens = token_set(description)
    best_score = 0.0
    best_overlap = 0
    exact_alias = False

    for alias in product.aliases:
        alias_tokens = token_set(alias)
        if not alias_tokens:
            continue
        overlap = len(query_tokens & alias_tokens)
        score = overlap / len(alias_tokens)
        if alias_tokens.issubset(query_tokens):
            exact_alias = True
            score = 1.0
        if (score, overlap) > (best_score, best_overlap):
            best_score = score
            best_overlap = overlap

    return ScoredProduct(product, best_score, best_overlap, exact_alias)


def _candidate(product: CatalogProduct) -> Candidate:
    return Candidate(
        supplier=product.supplier,
        reference=product.reference,
        name=product.name,
    )


def match_item(description: str, quantity: int = 1) -> QuoteLine:
    scores = sorted(
        (_score_product(description, product) for product in load_catalog()),
        key=lambda row: (row.exact_alias, row.score, row.overlap),
        reverse=True,
    )

    exact = [row for row in scores if row.exact_alias]
    if len(exact) == 1:
        product = exact[0].product
        if product.unit_price_chf is None:
            return QuoteLine(
                requested_description=description,
                quantity=quantity,
                status="needs_review",
                supplier=product.supplier,
                reference=product.reference,
                catalog_name=product.name,
                unit=product.unit,
                price_type=product.price_type,
                source_url=str(product.source_url),
                retrieved_at=product.retrieved_at,
                reason_code="price_unavailable",
                review_message=(
                    "Référence trouvée, mais aucun prix autoritatif n'est disponible "
                    "dans la source publique. Prix à confirmer auprès du fournisseur."
                ),
                candidates=[_candidate(product)],
            )

        line_cost = round(product.unit_price_chf * quantity, 2)
        return QuoteLine(
            requested_description=description,
            quantity=quantity,
            status="matched",
            supplier=product.supplier,
            reference=product.reference,
            catalog_name=product.name,
            unit=product.unit,
            unit_price_chf=product.unit_price_chf,
            line_material_cost_chf=line_cost,
            price_type=product.price_type,
            source_url=str(product.source_url),
            retrieved_at=product.retrieved_at,
            reason_code="authoritative_match",
        )

    if len(exact) > 1:
        plausible = exact
    else:
        plausible = [row for row in scores if row.score >= 0.58 and row.overlap >= 2]
        if plausible:
            best = plausible[0].score
            plausible = [row for row in plausible if row.score >= best - 0.08]

    if plausible:
        return QuoteLine(
            requested_description=description,
            quantity=quantity,
            status="needs_review",
            reason_code="ambiguous_match",
            review_message=(
                "Plusieurs variantes sont possibles ou la description n'est pas assez "
                "précise. Sélection humaine requise; aucun prix n'a été appliqué."
            ),
            candidates=[_candidate(row.product) for row in plausible[:5]],
        )

    return QuoteLine(
        requested_description=description,
        quantity=quantity,
        status="needs_review",
        reason_code="not_found",
        review_message=(
            "Produit absent du catalogue contrôlé de démonstration. "
            "Aucune référence ni aucun prix n'ont été inventés."
        ),
    )


def match_items(items: list[tuple[str, int]]) -> list[QuoteLine]:
    return [match_item(description, quantity) for description, quantity in items]

