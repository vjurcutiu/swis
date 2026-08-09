from app.matcher import match_item
from app.pricing import calculate_totals


def test_business_rates_and_vat_are_reproducible(monkeypatch):
    monkeypatch.delenv("MATERIAL_MARGIN_RATE", raising=False)
    monkeypatch.delenv("LABOR_RATE_CHF", raising=False)
    monkeypatch.delenv("TRAVEL_FEE_CHF", raising=False)
    monkeypatch.delenv("VAT_RATE", raising=False)
    line = match_item("Hansgrohe Talis E 110 noir mat")

    totals = calculate_totals([line], labor_hours=2, include_travel=True)

    assert totals.materials_catalog_chf == 282.15
    assert totals.materials_margin_chf == 42.32
    assert totals.labor_chf == 190.00
    assert totals.travel_chf == 45.00
    assert totals.subtotal_ex_vat_chf == 559.47
    assert totals.vat_chf == 45.32
    assert totals.total_inc_vat_chf == 604.79


def test_held_items_are_excluded_from_material_totals():
    held = match_item("Joint HNBR Optipress 15 mm")

    totals = calculate_totals([held], labor_hours=0, include_travel=False)

    assert totals.materials_catalog_chf == 0
    assert totals.total_inc_vat_chf == 0

