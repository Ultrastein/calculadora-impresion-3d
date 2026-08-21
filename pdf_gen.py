import io
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "static", "logo.png")

# ── Palette ──────────────────────────────────────────────────────────────────
DARK      = colors.HexColor("#1e2338")
DARK2     = colors.HexColor("#252b45")
ACCENT    = colors.HexColor("#6c63ff")
ACCENT2   = colors.HexColor("#a78bfa")
GRAY      = colors.HexColor("#64748b")
GRAY2     = colors.HexColor("#94a3b8")
LIGHT     = colors.HexColor("#f0f2ff")
LIGHT2    = colors.HexColor("#f8f9ff")
BORDER    = colors.HexColor("#dde1f0")
PRICE_BG  = colors.HexColor("#f5f3ff")
HDR_SUB   = colors.HexColor("#2a3050")
WHITE     = colors.white

COST_NAMES = {
    "c_mat":         "Material (incl. soportes)",
    "c_elec":        "Energía eléctrica",
    "c_mano_obra":   "Mano de obra",
    "c_dep":         "Amortización de equipos",
    "c_monotributo": "Monotributo",
    "c_pack":        "Embalaje / Logística",
    "c_cad":         "Diseño CAD / Ingeniería",
    "c_extra":       "Costos extras",
}


def _fmt(n):
    try:
        return f"$ {float(n):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "$ —"


def _p(text, style):
    return Paragraph(str(text), style)


# ─────────────────────────────────────────────────────────────────────────────

def generate_quote_pdf(data: dict) -> bytes:
    buffer = io.BytesIO()

    L = R = 1.8 * cm
    T = B = 1.8 * cm
    W = A4[0] - L - R   # usable width ≈ 17.4 cm

    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=L, rightMargin=R,
        topMargin=T, bottomMargin=B,
        title="Presupuesto Fluidez3d",
    )

    # ── Styles ────────────────────────────────────────────────────────────────
    co_name_s = ParagraphStyle("CoName",
        fontSize=22, textColor=WHITE, fontName="Helvetica-Bold", leading=26)
    co_tag_s  = ParagraphStyle("CoTag",
        fontSize=8, textColor=ACCENT2, fontName="Helvetica", leading=11)
    q_label_s = ParagraphStyle("QLabel",
        fontSize=7.5, textColor=ACCENT2, fontName="Helvetica-Bold",
        alignment=TA_RIGHT, leading=10, letterSpacing=1.5)
    q_num_s   = ParagraphStyle("QNum",
        fontSize=16, textColor=WHITE, fontName="Helvetica-Bold",
        alignment=TA_RIGHT, leading=20)
    q_date_s  = ParagraphStyle("QDate",
        fontSize=7.5, textColor=GRAY2, fontName="Helvetica",
        alignment=TA_RIGHT, leading=11)

    ik_s = ParagraphStyle("IK",
        fontSize=7, textColor=GRAY, fontName="Helvetica-Bold",
        leading=9, letterSpacing=0.8)
    iv_s = ParagraphStyle("IV",
        fontSize=10, textColor=DARK, fontName="Helvetica", leading=13)

    sec_s = ParagraphStyle("Sec",
        fontSize=8.5, textColor=ACCENT, fontName="Helvetica-Bold",
        leading=11, spaceBefore=14, spaceAfter=6, letterSpacing=1.2)

    sh_s = ParagraphStyle("SpecH",
        fontSize=7.5, textColor=WHITE, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=10)
    sv_s = ParagraphStyle("SpecV",
        fontSize=9.5, textColor=DARK, fontName="Helvetica",
        alignment=TA_CENTER, leading=13)

    body_s = ParagraphStyle("Body",
        fontSize=9.5, textColor=DARK, fontName="Helvetica", leading=14)

    eh_s = ParagraphStyle("ExtH",
        fontSize=7.5, textColor=WHITE, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=10)
    el_s = ParagraphStyle("ExtL",
        fontSize=9, textColor=DARK, fontName="Helvetica",
        alignment=TA_LEFT, leading=12)
    er_s = ParagraphStyle("ExtR",
        fontSize=9, textColor=DARK, fontName="Helvetica-Bold",
        alignment=TA_RIGHT, leading=12)

    pm_s = ParagraphStyle("PriceMode",
        fontSize=8, textColor=ACCENT, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=12, letterSpacing=1.5)
    pv_s = ParagraphStyle("PriceVal",
        fontSize=36, textColor=ACCENT, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=42)
    ps_s = ParagraphStyle("PriceSub",
        fontSize=9, textColor=GRAY, fontName="Helvetica",
        alignment=TA_CENTER, leading=13)
    pi_s = ParagraphStyle("PriceIva",
        fontSize=10, textColor=DARK, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=14)

    cl_s = ParagraphStyle("CostL",
        fontSize=8.5, textColor=GRAY, fontName="Helvetica",
        alignment=TA_LEFT, leading=12)
    cr_s = ParagraphStyle("CostR",
        fontSize=8.5, textColor=DARK, fontName="Helvetica-Bold",
        alignment=TA_RIGHT, leading=12)
    ctl_s = ParagraphStyle("CostTL",
        fontSize=9.5, textColor=DARK, fontName="Helvetica-Bold",
        alignment=TA_LEFT, leading=13)
    ctr_s = ParagraphStyle("CostTR",
        fontSize=10, textColor=ACCENT, fontName="Helvetica-Bold",
        alignment=TA_RIGHT, leading=14)

    ft_s = ParagraphStyle("Footer",
        fontSize=7.5, textColor=GRAY2, fontName="Helvetica",
        alignment=TA_CENTER, leading=11)

    # ── Data ──────────────────────────────────────────────────────────────────
    story = []

    # quote_type: "impresion" (default) reuses the full printing layout;
    # "servicio" hides the printing-only specs (material / gramos / tiempo)
    # and drives the invoice from the generic line-item table instead.
    quote_type = str(data.get("quote_type") or "impresion").lower()
    is_service = quote_type == "servicio"

    date_str  = datetime.now().strftime("%d/%m/%Y   %H:%M")
    quote_id  = str(data.get("quote_id") or "—")
    client    = str(data.get("client_name") or "Sin especificar")
    printer   = str(data.get("printer_name") or "Sin especificar")
    material  = str(data.get("material") or "—")
    color_mat = str(data.get("color") or "—")
    brand     = str(data.get("brand") or "—")
    weight    = float(data.get("w_modelo") or 0)
    t_h       = float(data.get("t_h") or 0)
    cantidad  = int(data.get("cantidad") or 1)

    # ── 1. HEADER BAND ────────────────────────────────────────────────────────
    logo_col = 2.2 * cm
    name_col = W - logo_col - 5.2 * cm
    numb_col = 5.2 * cm

    if os.path.exists(LOGO_PATH):
        logo_cell = Image(LOGO_PATH, width=1.75 * cm, height=1.75 * cm)
    else:
        logo_cell = _p("", co_name_s)

    hdr = Table(
        [[
            logo_cell,
            _p("Fluidez3d", co_name_s),
            _p(f"PRESUPUESTO<br/><font size='16' color='white'>#{quote_id}</font>", q_label_s),
        ]],
        colWidths=[logo_col, name_col, numb_col],
        rowHeights=[2.5 * cm],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), DARK),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING",   (0, 0), (0, 0),   12),
        ("LEFTPADDING",   (1, 0), (1, 0),   10),
        ("RIGHTPADDING",  (-1, 0), (-1, 0), 14),
    ]))
    story.append(hdr)

    # Sub-header strip: tagline + date
    sub = Table(
        [[_p("Fabricación Aditiva Profesional  ·  Argentina", co_tag_s),
          _p(date_str, q_date_s)]],
        colWidths=[logo_col + name_col, numb_col],
    )
    sub.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), HDR_SUB),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (0, 0),   12),
        ("RIGHTPADDING",  (-1, 0), (-1, 0), 14),
    ]))
    story.append(sub)
    story.append(Spacer(1, 0.45 * cm))

    # ── 2. INFO STRIP ─────────────────────────────────────────────────────────
    hf = W / 2   # half width
    info = Table(
        [
            [_p("CLIENTE", ik_s),           _p("N° PRESUPUESTO", ik_s)],
            [_p(client, iv_s),              _p(f"# {quote_id}", iv_s)],
            [_p("EQUIPO" if is_service else "IMPRESORA / EQUIPO", ik_s), _p("FECHA DE EMISIÓN", ik_s)],
            [_p(printer, iv_s),             _p(date_str, iv_s)],
        ],
        colWidths=[hf, hf],
    )
    info.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), LIGHT2),
        ("BACKGROUND",    (0, 0), (-1, 0),  colors.HexColor("#eceafc")),
        ("BACKGROUND",    (0, 2), (-1, 2),  colors.HexColor("#eceafc")),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
        ("LINEBELOW",     (0, 1), (-1, 1),  0.5, BORDER),
        ("BOX",           (0, 0), (-1, -1), 0.6, BORDER),
    ]))
    story.append(info)
    story.append(Spacer(1, 0.5 * cm))

    # ── 3. ESPECIFICACIONES ───────────────────────────────────────────────────
    # Printing-only block: material / gramos / tiempo. For service quotes these
    # columns are omitted entirely (never shown empty), per the generic model.
    if not is_service:
        story.append(_p("▸  ESPECIFICACIONES DEL TRABAJO", sec_s))

        spec_lbls = ["Material", "Marca", "Color", "Peso estimado", "Tiempo impresión"]
        spec_vals = [
            material, brand, color_mat,
            f"{weight:.0f} g",
            f"{t_h:.1f} h" if t_h else "—",
        ]
        if cantidad > 1:
            spec_lbls.append("Cantidad")
            spec_vals.append(f"{cantidad} unid.")

        n_sc = len(spec_lbls)
        sc_w = W / n_sc
        specs = Table(
            [
                [_p(l, sh_s) for l in spec_lbls],
                [_p(v, sv_s) for v in spec_vals],
            ],
            colWidths=[sc_w] * n_sc,
        )
        specs.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), ACCENT),
            ("BACKGROUND",    (0, 1), (-1, 1), LIGHT),
            ("TOPPADDING",    (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
            ("GRID",          (0, 0), (-1, -1), 0.5, BORDER),
        ]))
        story.append(specs)

    # ── 4. DESCRIPCIÓN ────────────────────────────────────────────────────────
    desc = (data.get("descripcion") or "").strip()
    if desc:
        story.append(Spacer(1, 0.4 * cm))
        story.append(_p("▸  DESCRIPCIÓN DEL TRABAJO", sec_s))
        desc_t = Table(
            [[_p(desc, body_s)]],
            colWidths=[W],
        )
        desc_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), LIGHT2),
            ("TOPPADDING",    (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING",   (0, 0), (-1, -1), 12),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 12),
            ("BOX",           (0, 0), (-1, -1), 0.5, BORDER),
        ]))
        story.append(desc_t)

    # ── 5. ÍTEMS EXTRA ────────────────────────────────────────────────────────
    items_extra = data.get("items_extra") or []
    if items_extra:
        story.append(Spacer(1, 0.4 * cm))
        items_title = data.get("items_title") or (
            "DETALLE DEL SERVICIO" if is_service else "ÍTEMS ADICIONALES / ACCESORIOS"
        )
        item_col_hdr = "Detalle" if is_service else "Ítem / Accesorio"
        story.append(_p(f"▸  {items_title}", sec_s))
        ext_rows = [[
            _p(item_col_hdr, eh_s),
            _p("Cant.", eh_s),
            _p("Precio unit.", eh_s),
            _p("Subtotal", eh_s),
        ]]
        for item in items_extra:
            qx = item.get("qty", 0)
            px = item.get("price", 0)
            ext_rows.append([
                _p(item.get("name") or "—", el_s),
                _p(str(qx), er_s),
                _p(_fmt(px), er_s),
                _p(_fmt(qx * px), er_s),
            ])
        name_w = 9.5 * cm if is_service else 8 * cm
        ext_t = Table(ext_rows, colWidths=[name_w, 1.6 * cm, 3.3 * cm, W - name_w - 4.9 * cm])
        ext_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0),  GRAY),
            ("TEXTCOLOR",     (0, 0), (-1, 0),  WHITE),
            ("BACKGROUND",    (0, 1), (-1, -1), LIGHT2),
            ("TOPPADDING",    (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
            ("GRID",          (0, 0), (-1, -1), 0.5, BORDER),
        ]))
        story.append(ext_t)

    # ── 6. PRECIO FINAL ───────────────────────────────────────────────────────
    story.append(Spacer(1, 0.5 * cm))

    precio = float(data.get("precio_venta_seleccionado") or data.get("precio_directo") or 0)
    modal  = (data.get("modalidad_venta") or "Venta Directa").upper()
    iva_p  = float(data.get("iva_pct") or 0)

    price_rows = [
        [_p(f"{'SERVICIO' if is_service else 'MODALIDAD'}: {modal}", pm_s)],
        [_p(_fmt(precio), pv_s)],
    ]
    if iva_p > 0:
        iva_amt = precio * (iva_p / 100)
        price_rows.append([
            _p(f"+ IVA ({iva_p:.0f}%): {_fmt(iva_amt)}   →   Total con IVA: <b>{_fmt(precio + iva_amt)}</b>", pi_s)
        ])
    if cantidad > 1:
        price_rows.append([_p(f"Precio por unidad: {_fmt(precio / cantidad)}", ps_s)])

    price_t = Table(price_rows, colWidths=[W])
    price_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), PRICE_BG),
        ("TOPPADDING",    (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 12),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 12),
        ("BOX",           (0, 0), (-1, -1), 2.5, ACCENT),
        ("LINEBELOW",     (0, 0), (0, 0),   0.5, BORDER),
    ]))
    story.append(price_t)

    # ── 7. DESGLOSE INTERNO (VENDEDOR) ────────────────────────────────────────
    if data.get("is_seller"):
        story.append(Spacer(1, 0.5 * cm))
        story.append(_p("▸  DESGLOSE INTERNO DE COSTOS  (solo para uso interno)", sec_s))

        costs        = data.get("costs") or {}
        c_base       = float(data.get("c_base") or 0)
        c_riesgo     = float(data.get("c_riesgo") or 0)
        gan_dir      = float(data.get("ganancia_directa") or 0)
        gan_ml       = float(data.get("ganancia_ml") or 0)
        contingencia = c_riesgo - c_base

        c_rows = []
        for key, lbl in COST_NAMES.items():
            val = float(costs.get(key) or 0)
            if val > 0:
                c_rows.append([_p(lbl, cl_s), _p(_fmt(val), cr_s)])

        c_rows += [
            [_p("", cl_s),                         _p("", cr_s)],
            [_p("Subtotal base", ctl_s),            _p(_fmt(c_base),  ctr_s)],
            [_p("Contingencia por fallos",  cl_s),  _p(_fmt(contingencia), cr_s)],
            [_p("Costo real operacional",  ctl_s),  _p(_fmt(c_riesgo), ctr_s)],
            [_p("", cl_s),                         _p("", cr_s)],
            [_p("Ganancia neta (Venta Directa)", cl_s), _p(_fmt(gan_dir), cr_s)],
            [_p("Ganancia neta (Mercado Libre)",  cl_s), _p(_fmt(gan_ml),  cr_s)],
        ]

        n = len(c_rows)
        i_sub   = n - 6   # "Subtotal base"
        i_total = n - 4   # "Costo real operacional"

        cost_t = Table(c_rows, colWidths=[11 * cm, W - 11 * cm])
        cost_t.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0),         (-1, -1),         LIGHT2),
            ("BACKGROUND",   (0, i_sub),     (-1, i_sub),      LIGHT),
            ("BACKGROUND",   (0, i_total),   (-1, i_total),    LIGHT),
            ("TOPPADDING",   (0, 0),         (-1, -1),         5),
            ("BOTTOMPADDING",(0, 0),         (-1, -1),         5),
            ("LEFTPADDING",  (0, 0),         (-1, -1),         10),
            ("RIGHTPADDING", (0, 0),         (-1, -1),         10),
            ("LINEABOVE",    (0, i_sub),     (-1, i_sub),      0.8, BORDER),
            ("LINEBELOW",    (0, i_total),   (-1, i_total),    0.8, BORDER),
            ("BOX",          (0, 0),         (-1, -1),         0.5, BORDER),
            ("GRID",         (0, 0),         (-1, -1),         0.3, colors.HexColor("#e8e9f0")),
        ]))
        story.append(cost_t)

    # ── 8. FOOTER ─────────────────────────────────────────────────────────────
    story.append(Spacer(1, 0.8 * cm))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER, spaceAfter=8))
    story.append(_p(
        "Este presupuesto tiene validez de <b>7 días hábiles</b> desde la fecha de emisión.  "
        "Los precios están expresados en pesos argentinos (ARS) e incluyen mano de obra e insumos.  "
        "<b>Fluidez3d</b> · Fabricación Aditiva Profesional · Argentina",
        ft_s,
    ))

    doc.build(story)
    return buffer.getvalue()
