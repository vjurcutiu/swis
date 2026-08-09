from __future__ import annotations

import os
from decimal import Decimal, ROUND_HALF_UP

from .models import QuoteLine, QuoteTotals


MONEY = Decimal("0.01")


def _decimal(value: float | str) -> Decimal:
    return Decimal(str(value))


def _money(value: Decimal) -> float:
    return float(value.quantize(MONEY, rounding=ROUND_HALF_UP))


def calculate_totals(
    lines: list[QuoteLine],
    labor_hours: float,
    include_travel: bool,
) -> QuoteTotals:
    margin_rate = _decimal(os.getenv("MATERIAL_MARGIN_RATE", "0.15"))
    labor_rate = _decimal(os.getenv("LABOR_RATE_CHF", "95"))
    travel_fee = _decimal(os.getenv("TRAVEL_FEE_CHF", "45")) if include_travel else Decimal("0")
    vat_rate = _decimal(os.getenv("VAT_RATE", "0.081"))

    materials_catalog = sum(
        (_decimal(line.line_material_cost_chf) for line in lines if line.status == "matched"),
        start=Decimal("0"),
    )
    materials_margin = materials_catalog * margin_rate
    materials_billed = materials_catalog + materials_margin
    labor_cost = _decimal(labor_hours) * labor_rate
    subtotal = materials_billed + labor_cost + travel_fee
    vat = subtotal * vat_rate
    total = subtotal + vat

    return QuoteTotals(
        materials_catalog_chf=_money(materials_catalog),
        materials_margin_rate=float(margin_rate),
        materials_margin_chf=_money(materials_margin),
        materials_billed_chf=_money(materials_billed),
        labor_hours=labor_hours,
        labor_rate_chf=float(labor_rate),
        labor_chf=_money(labor_cost),
        travel_chf=_money(travel_fee),
        subtotal_ex_vat_chf=_money(subtotal),
        vat_rate=float(vat_rate),
        vat_chf=_money(vat),
        total_inc_vat_chf=_money(total),
    )

