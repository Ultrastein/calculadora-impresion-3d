import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DARK    = colors.HexColor("#1e2338")
ACCENT  = colors.HexColor("#6c63ff")
ACCENT2 = colors.HexColor("#a78bfa")
GREEN   = colors.HexColor("#22d3a0")
GRAY    = colors.HexColor("#64748b")
LIGHT   = colors.HexColor("#f0f2ff")
WHITE   = colors.white


def _fmt(n):
    """Format a number as ARS currency string."""
    try:
        return f"$ {n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "$ —"


def generate_quote_pdf(data: dict) -> bytes:
    """
    Generates a client-facing PDF quote.
    Internal costs are NOT shown — only material, printer, price, date.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title="Presupuesto PrintGest 3D",
    )

    styles = getSampleStyleSheet()

    title_s = ParagraphStyle(
        "PGTitle", parent=styles["Normal"],
        fontSize=24, textColor=DARK, fontName="Helvetica-Bold",
        spaceAfter=4, alignment=TA_LEFT,
    )
    sub_s = ParagraphStyle(
        "PGSub", parent=styles["Normal"],
        fontSize=10, textColor=GRAY, fontName="Helvetica",
        spaceAfter=16, alignment=TA_LEFT,
    )
    heading_s = ParagraphStyle(
        "PGHeading", parent=styles["Normal"],
        fontSize=13, textColor=DARK, fontName="Helvetica-Bold",
        spaceBefore=12, spaceAfter=8,
    )
    footer_s = ParagraphStyle(
        "PGFooter", parent=styles["Normal"],
        fontSize=8, textColor=GRAY, fontName="Helvetica",
        alignment=TA_CENTER, leading=13,
    )

    story = []

    # ── HEADER ──────────────────────────────────────────────────────────────
    story.append(Paragraph("🖨️  PrintGest 3D", title_s))
    story.append(Paragraph("Presupuesto de Fabricación Aditiva · Argentina · Marzo 2026", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=ACCENT, spaceAfter=14))

    # ── INFO TABLE ───────────────────────────────────────────────────────────
    date_str = datetime.now().strftime("%d/%m/%Y  %H:%M")
    client   = data.get("client_name") or "Sin especificar"
    printer  = data.get("printer_name") or "Sin especificar"
    quote_id = data.get("quote_id") or "—"

    info_data = [
        ["Cliente:",  client,   "Fecha:",      date_str],
        ["Impresora:", printer, "Presupuesto:", f"# {quote_id}"],
    ]
    info_table = Table(info_data, colWidths=[3 * cm, 7.5 * cm, 3 * cm, 3.5 * cm])
    info_table.setStyle(TableStyle([
        ("FONTNAME",    (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME",    (0, 0), (0, -1),  "Helvetica-Bold"),
        ("FONTNAME",    (2, 0), (2, -1),  "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 10),
        ("TEXTCOLOR",   (0, 0), (-1, -1), DARK),
        ("TOPPADDING",  (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.5 * cm))

    # ── MATERIAL SECTION ────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dde1f0"), spaceAfter=10))
    story.append(Paragraph("Especificaciones del Trabajo", heading_s))

    material = data.get("material") or "—"
    color    = data.get("color")    or "—"
    brand    = data.get("brand")    or "—"
    weight   = data.get("w_modelo") or 0

    det_data = [
        ["Material",  "Marca",  "Color",  "Peso estimado"],
        [material,    brand,    color,    f"{weight:.0f} g"],
    ]
    det_table = Table(det_data, colWidths=[4.25 * cm] * 4)
    det_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 10),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND",    (0, 1), (-1, 1), LIGHT),
        ("TOPPADDING",    (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dde1f0")),
    ]))
    story.append(det_table)
    story.append(Spacer(1, 0.7 * cm))

    # ── EXTRA ITEMS ──────────────────────────────────────────────────────────
    items_extra = data.get("items_extra", [])
    if items_extra:
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dde1f0"), spaceAfter=10))
        story.append(Paragraph("Ítems Extra / Accesorios", heading_s))
        
        extra_data = [["Ítem / Accesorio", "Cantidad", "Precio U.", "Subtotal"]]
        for item in items_extra:
            name_x = item.get("name") or "Accesorio"
            qty_x = item.get("qty", 0)
            price_x = item.get("price", 0)
            sub_x = qty_x * price_x
            extra_data.append([
                name_x, 
                str(qty_x), 
                _fmt(price_x), 
                _fmt(sub_x)
            ])
            
        extra_t = Table(extra_data, colWidths=[7 * cm, 3 * cm, 3 * cm, 4 * cm])
        extra_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), GRAY),
            ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE",      (0, 0), (-1, -1), 10),
            ("ALIGN",         (1, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND",    (0, 1), (-1, -1), LIGHT),
            ("TOPPADDING",    (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dde1f0")),
        ]))
        story.append(extra_t)
        story.append(Spacer(1, 0.7 * cm))

    # ── PRICE SECTION ───────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dde1f0"), spaceAfter=10))
    story.append(Paragraph("Precios de Venta", heading_s))

    p_directo = data.get("precio_directo") or 0
    p_ml      = data.get("precio_ml")      or 0

    price_data = [
        ["Modalidad",       "Precio Final (ARS)"],
        ["Venta Directa",   _fmt(p_directo)],
        ["Mercado Libre",   _fmt(p_ml)],
    ]
    price_table = Table(price_data, colWidths=[8.5 * cm, 8.5 * cm])
    price_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), DARK),
        ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, 0), 10),
        ("FONTSIZE",      (0, 1), (-1, -1), 15),
        ("FONTNAME",      (1, 1), (1, -1), "Helvetica-Bold"),
        ("TEXTCOLOR",     (1, 1), (1, 1), ACCENT),
        ("TEXTCOLOR",     (1, 2), (1, 2), GREEN),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND",    (0, 1), (-1, 1), LIGHT),
        ("TOPPADDING",    (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dde1f0")),
    ]))
    story.append(price_table)
    story.append(Spacer(1, 1 * cm))

    # ── INTERNAL COSTS (SELLER) ──────────────────────────────────────────────
    if data.get("is_seller"):
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dde1f0"), spaceAfter=10))
        story.append(Paragraph("Desglose Interno (Vendedor)", heading_s))

        c_base = data.get("c_base", 0)
        c_riesgo = data.get("c_riesgo", 0)
        gan_dir = data.get("ganancia_directa", 0)
        gan_ml = data.get("ganancia_ml", 0)

        seller_data = [
            ["Ítem", "Monto"],
            ["Costo Base", _fmt(c_base)],
            ["Costo con Contingencia", _fmt(c_riesgo)],
            ["Ganancia Neta (Directa)", _fmt(gan_dir)],
            ["Ganancia Neta (M.Libre)", _fmt(gan_ml)],
        ]
        seller_table = Table(seller_data, colWidths=[8.5 * cm, 8.5 * cm])
        seller_table.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), GRAY),
            ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE",      (0, 0), (-1, -1), 10),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND",    (0, 2), (-1, 2), LIGHT),
            ("BACKGROUND",    (0, 4), (-1, 4), LIGHT),
            ("TOPPADDING",    (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dde1f0")),
        ]))
        story.append(seller_table)
        story.append(Spacer(1, 1 * cm))

    # ── FOOTER ──────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#dde1f0"), spaceAfter=8))
    story.append(Paragraph(
        "Este presupuesto tiene validez de <b>7 días hábiles</b> desde la fecha de emisión.<br/>"
        "Los precios están expresados en pesos argentinos (ARS).<br/>"
        "<b>PrintGest 3D</b> · Fabricación Aditiva · Argentina 2026",
        footer_s,
    ))

    doc.build(story)
    return buffer.getvalue()
