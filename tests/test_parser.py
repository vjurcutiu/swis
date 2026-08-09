from app.parser import deterministic_parse


def test_parser_extracts_quantity_and_labor_hours():
    parsed = deterministic_parse(
        "Installer 2 mélangeurs Hansgrohe Talis S 100 chromés sans vidage. "
        "Prévoir 3 heures de travail."
    )

    assert parsed.labor_hours == 3
    assert parsed.items[0].quantity == 2
    assert "Talis S 100" in parsed.items[0].description


def test_parser_separates_two_requested_products():
    parsed = deterministic_parse(
        "Remplacer un joint HNBR Optipress 15 mm et un adoucisseur 40L, 2 heures."
    )

    assert parsed.labor_hours == 2
    assert len(parsed.items) == 2
    assert parsed.items[0].description.startswith("joint HNBR")
    assert parsed.items[1].description.startswith("adoucisseur")

