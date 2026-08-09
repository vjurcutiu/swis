from app.matcher import match_item


def test_exact_public_product_is_priced_from_catalog():
    line = match_item("Hansgrohe Talis E 110 noir mat", quantity=2)

    assert line.status == "matched"
    assert line.reference == "6416 948.535.000"
    assert line.unit_price_chf == 282.15
    assert line.line_material_cost_chf == 564.30
    assert line.reason_code == "authoritative_match"


def test_unspecified_variant_is_held_instead_of_guessed():
    line = match_item("Hansgrohe Talis E 110")

    assert line.status == "needs_review"
    assert line.reason_code == "ambiguous_match"
    assert line.unit_price_chf is None
    assert len(line.candidates) >= 2


def test_known_reference_without_public_price_is_held():
    line = match_item("Joint HNBR Optipress 15 mm")

    assert line.status == "needs_review"
    assert line.reason_code == "price_unavailable"
    assert line.reference == "88093.42"
    assert line.unit_price_chf is None


def test_unknown_product_does_not_receive_a_reference_or_price():
    line = match_item("Adoucisseur 40L modèle inconnu")

    assert line.status == "needs_review"
    assert line.reason_code == "not_found"
    assert line.reference is None
    assert line.unit_price_chf is None

