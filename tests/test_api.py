from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_quote_contract_and_pdf(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post(
        "/api/quotes",
        json={
            "request_text": (
                "Remplacer un mélangeur Hansgrohe Talis E 110 noir mat. "
                "Prévoir 2 heures de travail."
            ),
            "include_travel": True,
        },
    )

    assert response.status_code == 200
    quote = response.json()
    assert quote["status"] == "complete"
    assert quote["parser"] == "deterministic"
    assert quote["lines"][0]["reference"] == "6416 948.535.000"
    assert quote["totals"]["total_inc_vat_chf"] == 604.79

    pdf_response = client.get(quote["pdf_url"])
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF")


def test_partial_quote_contract_marks_held_items(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post(
        "/api/quotes",
        json={
            "request_text": (
                "Remplacer un joint HNBR Optipress 15 mm et un adoucisseur 40L. "
                "Prévoir 2 heures de travail."
            ),
            "include_travel": False,
        },
    )

    assert response.status_code == 200
    quote = response.json()
    assert quote["status"] == "partial_review_required"
    assert quote["held_items_count"] == 2
    assert {line["reason_code"] for line in quote["lines"]} == {
        "price_unavailable",
        "not_found",
    }

