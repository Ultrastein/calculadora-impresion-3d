import io
import os
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from paths import STATIC_DIR

LOGO_PATH = os.path.join(STATIC_DIR, "logo.png")

# ── Palette (charcoal + yellow) ───────────────────────────────────────────────
CHARCOAL  = colors.HexColor("#383838")
CHARCOAL2 = colors.HexColor("#2b2b2b")
YELLOW    = colors.HexColor("#f4c518")   # bright accent (website button)
GOLD      = colors.HexColor("#c79a1e")   # section labels
DARKTXT   = colors.HexColor("#2b2b2b")
GRAYTXT   = colors.HexColor("#666666")
GRAYTXT2  = colors.HexColor("#8a8a8a")
ROWGRAY   = colors.HexColor("#f0f0f0")
LINEGRAY  = colors.HexColor("#d9d9d9")
WHITE     = colors.white

COST_NAMES = {
    "material":     "Material (filamento)",
    "luz":          "Luz / Energía",
    "desgaste":     "Desgaste de máquina",
    "margen_error": "Margen de error",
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

    L = R = 1.5 * cm
    T = 1.4 * cm
    B = 1.4 * cm
    W = A4[0] - L - R   # usable width = 18 cm

    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=L, rightMargin=R, topMargin=T, bottomMargin=B,
        title="Presupuesto",
    )

    company = data.get("company") or {}
    co_name    = str(company.get("name") or "Fluidez3d")
    co_tag     = str(company.get("legal") or "Fabricación Aditiva Profesional")
    co_phone   = str(company.get("phone") or "")
    co_email   = str(company.get("email") or "")
    co_web     = str(company.get("website") or "")
    co_ig      = str(company.get("instagram") or "")
    co_account = str(company.get("account") or "")
    co_cond    = str(company.get("condiciones") or
                     "Presupuesto sujeto a disponibilidad de material. Los precios pueden "
                     "variar sin previo aviso pasada la fecha de vencimiento.")
    co_otros   = str(company.get("otros") or
                     "Se requiere una seña del 50% para iniciar el trabajo. El plazo de "
                     "entrega se confirma al aprobar el presupuesto.")
    try:
        validez = int(float(company.get("validez_dias") or 10))
    except Exception:
        validez = 10

    # ── Styles ────────────────────────────────────────────────────────────────
    co_name_s = ParagraphStyle("CoName", fontSize=15, textColor=WHITE,
        fontName="Helvetica-Bold", leading=17, letterSpacing=0.5)
    co_tag_s  = ParagraphStyle("CoTag", fontSize=7.5, textColor=colors.HexColor("#cfcfcf"),
        fontName="Helvetica", leading=10, letterSpacing=1.2)

    title_s = ParagraphStyle("Title", fontSize=27, textColor=CHARCOAL,
        fontName="Helvetica-Bold", alignment=TA_RIGHT, leading=30, letterSpacing=0)
    tnum_s  = ParagraphStyle("TNum", fontSize=13, textColor=GRAYTXT,
        fontName="Helvetica", alignment=TA_RIGHT, leading=20, letterSpacing=2)

    lbl_s = ParagraphStyle("Lbl", fontSize=9, textColor=GOLD,
        fontName="Helvetica-Bold", leading=14, letterSpacing=1.5)
    lbl_r_s = ParagraphStyle("LblR", parent=lbl_s, alignment=TA_RIGHT)

    name_s = ParagraphStyle("CliName", fontSize=17, textColor=DARKTXT,
        fontName="Helvetica-Bold", leading=20)
    sub_s  = ParagraphStyle("Sub", fontSize=10, textColor=GRAYTXT,
        fontName="Helvetica", leading=14)
    val_s  = ParagraphStyle("Val", fontSize=9.5, textColor=DARKTXT,
        fontName="Helvetica", leading=14)
    val_r_s = ParagraphStyle("ValR", parent=val_s, alignment=TA_RIGHT)
    val_rb_s = ParagraphStyle("ValRB", parent=val_r_s, fontName="Helvetica-Bold")

    th_s = ParagraphStyle("TH", fontSize=8.5, textColor=WHITE,
        fontName="Helvetica-Bold", alignment=TA_CENTER, leading=11, letterSpacing=1)
    th_l_s = ParagraphStyle("THL", parent=th_s, alignment=TA_LEFT)
    td_s = ParagraphStyle("TD", fontSize=9.5, textColor=DARKTXT,
        fontName="Helvetica", alignment=TA_CENTER, leading=13)
    td_l_s = ParagraphStyle("TDL", parent=td_s, alignment=TA_LEFT, fontName="Helvetica-Bold")
    td_r_s = ParagraphStyle("TDR", parent=td_s, alignment=TA_RIGHT)

    tot_l_s = ParagraphStyle("TotL", fontSize=10, textColor=DARKTXT,
        fontName="Helvetica", alignment=TA_RIGHT, leading=14)
    tot_v_s = ParagraphStyle("TotV", fontSize=10, textColor=DARKTXT,
        fontName="Helvetica-Bold", alignment=TA_RIGHT, leading=14)
    tot_disc_s = ParagraphStyle("TotD", fontSize=10, textColor=colors.HexColor("#c0392b"),
        fontName="Helvetica-Bold", alignment=TA_RIGHT, leading=14)
    grand_l_s = ParagraphStyle("GrL", fontSize=11.5, textColor=WHITE,
        fontName="Helvetica-Bold", alignment=TA_RIGHT, leading=15, letterSpacing=1)
    grand_v_s = ParagraphStyle("GrV", fontSize=12.5, textColor=WHITE,
        fontName="Helvetica-Bold", alignment=TA_RIGHT, leading=15)

    body_s = ParagraphStyle("Body", fontSize=8.5, textColor=GRAYTXT,
        fontName="Helvetica", leading=12)
    foot_v_s = ParagraphStyle("FootV", fontSize=10, textColor=DARKTXT,
        fontName="Helvetica", alignment=TA_RIGHT, leading=16)
    sign_s = ParagraphStyle("Sign", fontSize=9, textColor=GRAYTXT,
        fontName="Helvetica", leading=12)

    story = []

    # ── Data ──────────────────────────────────────────────────────────────────
    now       = datetime.now()
    fecha     = now.strftime("%d/%m/%Y")
    venc      = (now + timedelta(days=validez)).strftime("%d/%m/%Y")
    quote_id  = data.get("quote_id")
    num_str   = f"N° {int(quote_id):06d}" if quote_id else "N° —"
    # quote_type: "impresion" (default) usa el layout de impresión completo;
    # "servicio" arma la factura solo con los renglones genéricos (sin fila de
    # impresión ni specs de material/gramos), reusando la misma tabla de ítems.
    quote_type = str(data.get("quote_type") or "impresion").lower()
    is_service = quote_type == "servicio"
    client    = str(data.get("client_name") or "Sin especificar")
    client_rol = str(data.get("client_role") or "")
    printer   = str(data.get("printer_name") or "")
    material  = str(data.get("material") or "")
    color_mat = str(data.get("color") or "")
    brand     = str(data.get("brand") or "")
    weight    = float(data.get("w_modelo") or 0)
    t_h       = float(data.get("t_h") or 0)
    cantidad  = max(1, int(data.get("cantidad") or 1))
    descripcion = (data.get("descripcion") or "").strip()

    precio_final = float(data.get("precio_venta_seleccionado") or data.get("precio_directo") or 0)
    desc_pct     = float(data.get("descuento_pct") or 0)
    precio_lista = float(data.get("precio_lista") or precio_final)
    iva_pct      = float(data.get("iva_pct") or 0)

    subtotal   = precio_lista
    desc_monto = subtotal - precio_final
    iva_monto  = precio_final * iva_pct / 100
    total      = precio_final + iva_monto

    # ── Otros elementos (insumos / accesorios) cobrados al cliente ─────────────
    # Se muestran como renglones propios, a su precio base (sin el +30% interno).
    # El recargo del 30% queda absorbido en el renglón de impresión para que la
    # tabla siga cerrando exactamente con el TOTAL.
    extras_visibles = []
    for it in (data.get("items_extra") or []):
        if not isinstance(it, dict):
            continue
        nombre_e = str(it.get("name") or it.get("nombre") or "").strip()
        if not nombre_e:
            continue
        try:
            qty_e = max(1, int(float(it.get("qty") or it.get("cantidad") or 1)))
        except Exception:
            qty_e = 1
        try:
            price_e = float(it.get("price") or it.get("precio") or 0)
        except Exception:
            price_e = 0.0
        extras_visibles.append({
            "name": nombre_e, "qty": qty_e, "price": price_e, "total": qty_e * price_e,
        })

    sub_items_base = sum(e["total"] for e in extras_visibles)
    # Si por algún motivo los adicionales superan el subtotal, no los descontamos
    # del renglón de impresión (evita un precio de impresión negativo).
    if sub_items_base > subtotal + 0.01:
        extras_visibles = []
        sub_items_base = 0.0
    printing_subtotal = subtotal - sub_items_base

    # ── 1. HEADER (logo box + PRESUPUESTO) ─────────────────────────────────────
    logo_w = 2.1 * cm
    name_w = 6.7 * cm
    title_w = W - logo_w - name_w

    if os.path.exists(LOGO_PATH):
        try:
            logo_cell = Image(LOGO_PATH, width=1.5 * cm, height=1.5 * cm, kind="proportional")
        except Exception:
            logo_cell = _p("", co_name_s)
    else:
        logo_cell = _p("", co_name_s)

    name_block = [_p(co_name.upper(), co_name_s), _p(co_tag.upper(), co_tag_s)]
    title_block = [_p("PRESUPUESTO", title_s), _p(num_str, tnum_s)]

    hdr = Table(
        [[logo_cell, name_block, title_block]],
        colWidths=[logo_w, name_w, title_w], rowHeights=[2.6 * cm],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (1, 0), CHARCOAL),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",        (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING",  (0, 0), (0, 0), 10),
        ("LEFTPADDING",  (1, 0), (1, 0), 4),
        ("RIGHTPADDING", (2, 0), (2, 0), 4),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 0.6 * cm))

    # ── 2. INFO BLOCKS (cliente/contacto  ·  fecha/pago) ───────────────────────
    left_col = [
        _p("CLIENTE", lbl_s),
        _p(client, name_s),
    ]
    if client_rol:
        left_col.append(_p(client_rol, sub_s))
    left_col.append(Spacer(1, 0.35 * cm))
    left_col.append(_p("CONTACTO", lbl_s))
    if co_phone:
        left_col.append(_p(f"Teléfono: {co_phone}", val_s))
    if co_email:
        left_col.append(_p(f"Email: {co_email}", val_s))
    if not co_phone and not co_email:
        left_col.append(_p("—", val_s))

    right_col = [
        _p(f"Fecha: {fecha}", val_rb_s),
        _p(f"Vencimiento: {venc}", val_rb_s),
        Spacer(1, 0.35 * cm),
        _p("DATOS DE PAGO", lbl_r_s),
    ]
    if co_account:
        right_col.append(_p(f"Cuenta: {co_account}", val_r_s))
    right_col.append(_p(company.get("legal") or co_name, val_r_s))

    info = Table([[left_col, right_col]], colWidths=[W * 0.58, W * 0.42])
    info.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(info)
    story.append(Spacer(1, 0.55 * cm))

    # ── 3. ITEMS TABLE ─────────────────────────────────────────────────────────
    col_w = [1.1 * cm, 8.0 * cm, 3.0 * cm, 2.6 * cm, 3.3 * cm]
    rows = [[
        _p("#", th_s), _p("DESCRIPCIÓN", th_l_s), _p("PRECIO", th_s),
        _p("CANTIDAD", th_s), _p("TOTAL", th_s),
    ]]

    piezas = data.get("piezas_desglose") or []
    # En servicios no hay renglón de impresión ni desglose por pieza: la factura
    # se arma únicamente con los ítems genéricos del servicio (más abajo).
    if is_service:
        pass
    # Solo itemizamos por pieza si hay más de una (una sola conserva el look clásico).
    elif len(piezas) > 1:
        total_costo = sum(float(p.get("costo_total") or 0) for p in piezas) or 1.0
        acum = 0.0
        for i, p in enumerate(piezas):
            cant_p = max(1, int(p.get("cantidad") or 1))
            # Prorrateo del subtotal de impresión (sin los adicionales) según el
            # costo de cada pieza.
            if i == len(piezas) - 1:
                linea_total = printing_subtotal - acum   # la última absorbe el redondeo
            else:
                linea_total = round(printing_subtotal * float(p.get("costo_total") or 0) / total_costo, 2)
                acum += linea_total
            linea_unit = linea_total / cant_p if cant_p else linea_total

            spec = " · ".join([b for b in [p.get("material"), p.get("color"), p.get("brand")] if b])
            nombre = p.get("nombre") or f"Pieza {i + 1}"
            desc_html = nombre
            if spec:
                desc_html += f"<br/><font size='7.5' color='#888888'>{spec}</font>"

            rows.append([
                _p(str(i + 1), td_s), _p(desc_html, td_l_s), _p(_fmt(linea_unit), td_r_s),
                _p(str(cant_p), td_s), _p(_fmt(linea_total), td_r_s),
            ])
    else:
        # Cotización de una sola pieza (o formato viejo): fila única, look clásico.
        desc_lines = ["Impresión 3D"]
        spec_bits = " · ".join([b for b in [material, color_mat, brand] if b])
        if descripcion:
            desc_lines = [descripcion]
            if spec_bits:
                desc_lines.append(f"<font size='7.5' color='#888888'>{spec_bits}</font>")
        elif spec_bits:
            desc_lines = [f"Impresión 3D — {spec_bits}"]

        desc_html = "<br/>".join(desc_lines)
        precio_unit = printing_subtotal / cantidad if cantidad else printing_subtotal
        rows.append([
            _p("1", td_s), _p(desc_html, td_l_s), _p(_fmt(precio_unit), td_r_s),
            _p(str(cantidad), td_s), _p(_fmt(printing_subtotal), td_r_s),
        ])

    # ── Renglones de otros elementos (insumos / accesorios) ────────────────────
    for e in extras_visibles:
        rows.append([
            _p(str(len(rows)), td_s), _p(e["name"], td_l_s), _p(_fmt(e["price"]), td_r_s),
            _p(str(e["qty"]), td_s), _p(_fmt(e["total"]), td_r_s),
        ])

    items_t = Table(rows, colWidths=col_w)
    items_style = [
        ("BACKGROUND",   (0, 0), (-1, 0), CHARCOAL),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",   (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 10),
        ("LEFTPADDING",  (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW",    (0, 1), (-1, -1), 0.5, LINEGRAY),
    ]
    items_t.setStyle(TableStyle(items_style))
    story.append(items_t)

    # ── 4. TOTALS ──────────────────────────────────────────────────────────────
    empty_w = W - 5.9 * cm
    lbl_w   = 2.6 * cm
    val_w   = 3.3 * cm

    tot_rows = [[_p("Subtotal", tot_l_s), _p(_fmt(subtotal), tot_v_s)]]
    if desc_pct > 0:
        tot_rows.append([_p(f"Descuento ({desc_pct:.0f}%)", tot_l_s),
                         _p(f"− {_fmt(desc_monto)}", tot_disc_s)])
    if iva_pct > 0:
        tot_rows.append([_p(f"Impuestos (IVA {iva_pct:.0f}%)", tot_l_s),
                         _p(_fmt(iva_monto), tot_v_s)])
    tot_rows.append([_p("TOTAL", grand_l_s), _p(_fmt(total), grand_v_s)])

    n_tot = len(tot_rows)
    totals = Table(tot_rows, colWidths=[empty_w + lbl_w, val_w])
    totals.setStyle(TableStyle([
        ("ALIGN",        (0, 0), (-1, -1), "RIGHT"),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",   (0, 0), (-1, -2), 7),
        ("BOTTOMPADDING",(0, 0), (-1, -2), 7),
        ("LINEBELOW",    (1, 0), (1, n_tot - 2), 0.5, LINEGRAY),
        # grand total row
        ("BACKGROUND",   (0, n_tot - 1), (-1, n_tot - 1), CHARCOAL),
        ("TOPPADDING",   (0, n_tot - 1), (-1, n_tot - 1), 11),
        ("BOTTOMPADDING",(0, n_tot - 1), (-1, n_tot - 1), 11),
        ("LEFTPADDING",  (0, n_tot - 1), (-1, n_tot - 1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(KeepTogether(totals))
    story.append(Spacer(1, 0.7 * cm))

    # ── 5. SELLER BREAKDOWN (internal) ─────────────────────────────────────────
    if data.get("is_seller"):
        costs    = data.get("costs") or {}
        c_base   = float(data.get("c_base") or 0)
        c_riesgo = float(data.get("c_riesgo") or 0)
        gan_dir  = float(data.get("ganancia_directa") or 0)
        gan_ml   = float(data.get("ganancia_ml") or 0)

        sb_l = ParagraphStyle("SBL", fontSize=8.5, textColor=GRAYTXT, fontName="Helvetica", leading=12)
        sb_r = ParagraphStyle("SBR", fontSize=8.5, textColor=DARKTXT, fontName="Helvetica-Bold",
            alignment=TA_RIGHT, leading=12)
        c_rows = [[_p("DESGLOSE INTERNO DE COSTOS  ·  uso interno", lbl_s), _p("", sb_r)]]
        for key, lbl in COST_NAMES.items():
            v = float(costs.get(key) or 0)
            if v > 0:
                c_rows.append([_p(lbl, sb_l), _p(_fmt(v), sb_r)])
        c_rows += [
            [_p("Costo real operacional", sb_l), _p(_fmt(c_riesgo), sb_r)],
            [_p("Ganancia neta (Venta Directa)", sb_l), _p(_fmt(gan_dir), sb_r)],
            [_p("Ganancia neta (Mercado Libre)", sb_l), _p(_fmt(gan_ml), sb_r)],
        ]
        sb_t = Table(c_rows, colWidths=[W - 4 * cm, 4 * cm])
        sb_t.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, 0), colors.HexColor("#faf6e8")),
            ("BACKGROUND",   (0, 1), (-1, -1), colors.HexColor("#f7f7f7")),
            ("SPAN",         (0, 0), (-1, 0)),
            ("TOPPADDING",   (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
            ("LEFTPADDING",  (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("LINEABOVE",    (0, -3), (-1, -3), 0.5, LINEGRAY),
            ("BOX",          (0, 0), (-1, -1), 0.5, LINEGRAY),
        ]))
        story.append(KeepTogether(sb_t))
        story.append(Spacer(1, 0.6 * cm))

    # ── 6. CONDITIONS / FOOTER (two columns) ───────────────────────────────────
    foot_left = [
        _p("CONDICIONES DE PAGO", lbl_s),
        _p(co_cond, body_s),
        Spacer(1, 0.3 * cm),
        _p("OTROS DETALLES", lbl_s),
        _p(co_otros, body_s),
        Spacer(1, 0.5 * cm),
        _p("FIRMA", lbl_s),
        Spacer(1, 0.5 * cm),
        _p("_______________________________", sign_s),
        _p(co_name, sign_s),
    ]

    foot_right = []
    if co_email:
        foot_right.append(_p(co_email, foot_v_s))
    if co_phone:
        foot_right.append(_p(co_phone, foot_v_s))
    if co_ig:
        foot_right.append(_p(co_ig if co_ig.startswith("@") else f"@{co_ig}", foot_v_s))
    if co_web:
        foot_right.append(Spacer(1, 0.3 * cm))
        web_btn = Table([[_p(
            f"<b>{co_web}</b>",
            ParagraphStyle("Web", fontSize=11, textColor=CHARCOAL2,
                fontName="Helvetica-Bold", alignment=TA_CENTER, leading=14),
        )]], colWidths=[W * 0.42])
        web_btn.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), YELLOW),
            ("TOPPADDING",   (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 9),
        ]))
        foot_right.append(web_btn)
    if not foot_right:
        foot_right = [_p("", foot_v_s)]

    footer = Table([[foot_left, foot_right]], colWidths=[W * 0.55, W * 0.45])
    footer.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("VALIGN", (1, 0), (1, 0), "BOTTOM"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING",  (1, 0), (1, 0), 16),
    ]))
    story.append(footer)

    # ── 7. bottom rule + validity note ─────────────────────────────────────────
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=0.8, color=LINEGRAY, spaceAfter=6))
    story.append(_p(
        f"Presupuesto válido por {validez} días desde la fecha de emisión.  "
        f"Precios en pesos argentinos (ARS).  ·  {co_name}",
        ParagraphStyle("Note", fontSize=7.5, textColor=GRAYTXT2,
            fontName="Helvetica", alignment=TA_CENTER, leading=11),
    ))

    doc.build(story)
    return buffer.getvalue()
