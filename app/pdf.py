from __future__ import annotations

from html import escape
from io import BytesIO
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import QuoteResponse


NAVY = colors.HexColor("#13263D")
BLUE = colors.HexColor("#2368A2")
RED = colors.HexColor("#D94747")
GREEN = colors.HexColor("#167C62")
INK = colors.HexColor("#17212B")
MUTED = colors.HexColor("#657180")
PALE = colors.HexColor("#F3F6F8")
BORDER = colors.HexColor("#DCE3E8")

REPORTLAB_FONTS = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("SwissSans", REPORTLAB_FONTS / "Vera.ttf"))
pdfmetrics.registerFont(TTFont("SwissSans-Bold", REPORTLAB_FONTS / "VeraBd.ttf"))
pdfmetrics.registerFontFamily(
    "SwissSans",
    normal="SwissSans",
    bold="SwissSans-Bold",
    italic="SwissSans",
    boldItalic="SwissSans-Bold",
)


def chf(value: float) -> str:
    return f"CHF {value:,.2f}".replace(",", "’")


def _on_page(canvas, document) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(RED)
    canvas.rect(0, height - 5 * mm, width, 5 * mm, stroke=0, fill=1)
    canvas.setStrokeColor(BORDER)
    canvas.line(18 * mm, 15 * mm, width - 18 * mm, 15 * mm)
    canvas.setFont("SwissSans", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "SwissQuote · Prototype de démonstration")
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def build_quote_pdf(quote: QuoteResponse) -> bytes:
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"Devis {quote.quote_id}",
        author="SwissQuote prototype",
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="QuoteTitle",
            parent=styles["Title"],
            fontName="SwissSans-Bold",
            fontSize=22,
            leading=26,
            textColor=NAVY,
            spaceAfter=3 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading2"],
            fontName="SwissSans-Bold",
            fontSize=11,
            leading=14,
            textColor=NAVY,
            spaceBefore=5 * mm,
            spaceAfter=2 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontName="SwissSans",
            fontSize=8.5,
            leading=12,
            textColor=INK,
        )
    )
    styles.add(
        ParagraphStyle(
            name="MutedSmall",
            parent=styles["BodySmall"],
            textColor=MUTED,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Amount",
            parent=styles["BodyText"],
            fontName="SwissSans-Bold",
            fontSize=16,
            leading=19,
            alignment=TA_RIGHT,
            textColor=NAVY,
        )
    )

    story = []
    status_label = "PRÊT À ENVOYER" if quote.status == "complete" else "VÉRIFICATION REQUISE"
    status_color = GREEN if quote.status == "complete" else RED
    heading = Table(
        [
            [
                Paragraph("DEVIS D’INTERVENTION", styles["QuoteTitle"]),
                Paragraph(f"<b>{escape(status_label)}</b>", styles["BodySmall"]),
            ],
            [
                Paragraph(f"Référence <b>{escape(quote.quote_id)}</b>", styles["BodySmall"]),
                Paragraph(escape(quote.created_at[:10]), styles["MutedSmall"]),
            ],
        ],
        colWidths=[120 * mm, 50 * mm],
    )
    heading.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("TEXTCOLOR", (1, 0), (1, 0), status_color),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.extend([heading, Spacer(1, 5 * mm)])

    story.append(Paragraph("Demande client", styles["Section"]))
    request_box = Table(
        [[Paragraph(escape(quote.request_text), styles["BodySmall"])]],
        colWidths=[170 * mm],
    )
    request_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PALE),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(request_box)

    story.append(Paragraph("Articles chiffrés", styles["Section"]))
    priced_lines = [line for line in quote.lines if line.status == "matched"]
    if priced_lines:
        rows = [["Article / provenance", "Qté", "Prix catalogue", "Total"]]
        for line in priced_lines:
            source = (
                f"<b>{escape(line.catalog_name or '')}</b><br/>"
                f"{escape(line.supplier or '')} · réf. {escape(line.reference or '')}<br/>"
                f"<font color='#657180'>{escape(line.price_type or '')} · relevé {escape(line.retrieved_at or '')}</font>"
            )
            rows.append(
                [
                    Paragraph(source, styles["BodySmall"]),
                    str(line.quantity),
                    chf(line.unit_price_chf or 0),
                    chf(line.line_material_cost_chf or 0),
                ]
            )
        items_table = Table(rows, colWidths=[97 * mm, 13 * mm, 30 * mm, 30 * mm], repeatRows=1)
        items_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "SwissSans-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(items_table)
    else:
        story.append(Paragraph("Aucun article n’a été chiffré automatiquement.", styles["MutedSmall"]))

    held_lines = [line for line in quote.lines if line.status == "needs_review"]
    if held_lines:
        held_content = [Paragraph("À vérifier avant envoi", styles["Section"])]
        for line in held_lines:
            candidate_text = ""
            if line.candidates:
                candidate_text = "<br/><font color='#657180'>Candidats: " + escape(
                    "; ".join(f"{item.supplier} {item.reference}" for item in line.candidates)
                ) + "</font>"
            held_content.append(
                Paragraph(
                    f"<b>{line.quantity} × {escape(line.requested_description)}</b><br/>"
                    f"{escape(line.review_message or '')}{candidate_text}",
                    styles["BodySmall"],
                )
            )
            held_content.append(Spacer(1, 2 * mm))
        held_box = Table([[held_content]], colWidths=[170 * mm])
        held_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF5F3")),
                    ("BOX", (0, 0), (-1, -1), 0.8, RED),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(KeepTogether(held_box))

    totals = quote.totals
    story.append(Paragraph("Récapitulatif", styles["Section"]))
    total_rows = [
        ["Matériel (prix catalogue)", chf(totals.materials_catalog_chf)],
        [f"Marge matériel ({totals.materials_margin_rate * 100:.0f} %)", chf(totals.materials_margin_chf)],
        [
            f"Main-d’œuvre ({totals.labor_hours:g} h × {chf(totals.labor_rate_chf)})",
            chf(totals.labor_chf),
        ],
        ["Déplacement", chf(totals.travel_chf)],
        ["Sous-total HT", chf(totals.subtotal_ex_vat_chf)],
        [f"TVA ({totals.vat_rate * 100:.1f} %)", chf(totals.vat_chf)],
        [Paragraph("<b>Total TTC</b>", styles["BodySmall"]), Paragraph(chf(totals.total_inc_vat_chf), styles["Amount"])],
    ]
    totals_table = Table(total_rows, colWidths=[115 * mm, 55 * mm])
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 0), (-1, -2), "SwissSans"),
                ("FONTSIZE", (0, 0), (-1, -2), 9),
                ("LINEABOVE", (0, -3), (-1, -3), 0.7, BORDER),
                ("LINEABOVE", (0, -1), (-1, -1), 1.2, NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(totals_table)

    story.extend(
        [
            Spacer(1, 5 * mm),
            Paragraph("Hypothèses et contrôle", styles["Section"]),
            Paragraph(escape(quote.pricing_note), styles["MutedSmall"]),
            Spacer(1, 2 * mm),
            Paragraph(
                "Prototype uniquement - les disponibilités, conditions commerciales et prix nets "
                "fournisseur doivent être confirmés avant toute offre contractuelle.",
                styles["MutedSmall"],
            ),
        ]
    )

    document.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return output.getvalue()
