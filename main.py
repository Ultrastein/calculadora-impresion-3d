import math
import json
import os
from typing import Optional

import database as db
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pdf_gen import generate_quote_pdf
from pydantic import BaseModel

app = FastAPI(title="Fluidez3d", version="2.1.0")

# Serve static assets (logo, etc.)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

db.init_db()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ─────────────────────────────────────────────────────────────────────────────
# Serve Frontend
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    with open(os.path.join(BASE_DIR, "index.html"), "r", encoding="utf-8") as f:
        return f.read()


# ─────────────────────────────────────────────────────────────────────────────
# PRINTERS
# ─────────────────────────────────────────────────────────────────────────────

class PrinterBody(BaseModel):
    name: str
    watts: float = 150
    cost_purchase: float = 0
    useful_hours: int = 10000
    maintenance_pct: float = 5.0
    grams_per_hour: float = 30.0


@app.get("/api/printers")
def list_printers():
    return db.get_all_printers()


@app.post("/api/printers", status_code=201)
def create_printer(body: PrinterBody):
    new_id = db.create_printer(body.model_dump())
    return {"id": new_id, **body.model_dump()}


@app.put("/api/printers/{id}")
def update_printer(id: int, body: PrinterBody):
    if not db.get_printer(id):
        raise HTTPException(status_code=404, detail="Impresora no encontrada")
    db.update_printer(id, body.model_dump())
    return {"id": id, **body.model_dump()}


@app.delete("/api/printers/{id}")
def delete_printer(id: int):
    db.delete_printer(id)
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
# FILAMENTS
# ─────────────────────────────────────────────────────────────────────────────

class FilamentBody(BaseModel):
    material: str
    brand: str = ""
    color: str = ""
    weight_total: float = 1000
    weight_remaining: float = 1000
    price_per_kg: float = 18000
    notes: str = ""


class FilamentPriceBody(BaseModel):
    price_per_kg: float


@app.get("/api/filaments")
def list_filaments():
    return db.get_all_filaments()


@app.post("/api/filaments", status_code=201)
def create_filament(body: FilamentBody):
    new_id = db.create_filament(body.model_dump())
    return {"id": new_id, **body.model_dump()}


@app.put("/api/filaments/{id}")
def update_filament(id: int, body: FilamentBody):
    if not db.get_filament(id):
        raise HTTPException(status_code=404, detail="Filamento no encontrado")
    db.update_filament(id, body.model_dump())
    return {"id": id, **body.model_dump()}


@app.patch("/api/filaments/{id}/price")
def update_filament_price(id: int, body: FilamentPriceBody):
    if not db.get_filament(id):
        raise HTTPException(status_code=404, detail="Filamento no encontrado")
    db.update_filament_price(id, body.price_per_kg)
    return db.get_filament(id)


@app.delete("/api/filaments/{id}")
def delete_filament(id: int):
    db.delete_filament(id)
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
# CLIENTS
# ─────────────────────────────────────────────────────────────────────────────

class ClientBody(BaseModel):
    name: str
    phone: str = ""
    email: str = ""
    address: str = ""
    notes: str = ""


@app.get("/api/clients")
def list_clients():
    return db.get_all_clients()


@app.post("/api/clients", status_code=201)
def create_client(body: ClientBody):
    new_id = db.create_client(body.model_dump())
    return {"id": new_id, **body.model_dump()}


@app.put("/api/clients/{id}")
def update_client(id: int, body: ClientBody):
    if not db.get_client(id):
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    db.update_client(id, body.model_dump())
    return {"id": id, **body.model_dump()}


@app.delete("/api/clients/{id}")
def delete_client(id: int):
    db.delete_client(id)
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/config")
def get_config():
    return db.get_config()


@app.put("/api/config")
def set_config(data: dict):
    db.set_config(data)
    return db.get_config()


# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/dashboard")
def get_dashboard():
    return db.get_dashboard_stats()


# ─────────────────────────────────────────────────────────────────────────────
# CALCULATION ENGINE
# ─────────────────────────────────────────────────────────────────────────────

def _precio_directo(costo: float, marg: float, tipo: str) -> float:
    if tipo == "markup":
        return costo * (1 + marg)
    if marg >= 1.0:
        return math.inf
    return costo / (1 - marg)


def _precio_ml(costo: float, marg: float, comib: float, r_iibb: float, tipo: str) -> float:
    if tipo == "markup":
        denom = 1 - comib - r_iibb
        if denom <= 0:
            return math.inf
        target = costo * (1 + marg)
    else:
        denom = 1 - comib - r_iibb - marg
        if denom <= 0:
            return math.inf
        target = costo

    p0 = target / denom
    p1 = (target + 1115) / denom
    p2 = (target + 2300) / denom
    p3 = (target + 2810) / denom

    if p1 <= 15000:
        return p1
    if 15000 < p2 <= 25000:
        return p2
    if 25000 < p3 <= 33000:
        return p3
    if p0 > 33000:
        return p0
    return max(p0, p1, p2, p3)


def _cargo_fijo_ml(p: float) -> float:
    if p <= 15000:
        return 1115
    if p <= 25000:
        return 2300
    if p <= 33000:
        return 2810
    return 0


def _safe(v: float) -> Optional[float]:
    return round(v, 2) if math.isfinite(v) else None


# ─────────────────────────────────────────────────────────────────────────────
# QUOTE
# ─────────────────────────────────────────────────────────────────────────────

class ExtraItem(BaseModel):
    name: str = ""
    qty: int = 1
    price: float = 0


class QuoteRequest(BaseModel):
    client_name: str = ""
    printer_id: int
    filament_id: int
    w_modelo: float
    w_soporte: float = 0
    t_h: float
    t_setup: float = 0.5
    t_post: float = 0.5
    phi_pct: float = 10.0
    falla_pct: float = 10.0
    margen_base_pct: float = 100.0
    tipo_margen: str = "markup"
    cantidad: int = 1
    iva_pct: float = 0.0
    t_cad: float = 0
    rate_cad: float = 0
    costo_extra: float = 0
    items_extra: list[ExtraItem] = []


class ApproveRequest(BaseModel):
    quote_id: int
    filament_id: int
    weight_to_deduct: float


class PdfRequest(BaseModel):
    quote_id: Optional[int] = None
    quote_type: str = "impresion"   # "impresion" | "servicio"
    equipo: str = ""                 # marca/modelo (service quotes)
    items_title: str = ""            # optional override for the items table title
    client_name: str = ""
    printer_name: str = ""
    material: str = ""
    brand: str = ""
    color: str = ""
    w_modelo: float = 0
    t_h: float = 0
    descripcion: str = ""
    cantidad: int = 1
    precio_directo: float = 0
    precio_ml: float = 0
    precio_directo_iva: float = 0
    precio_venta_seleccionado: float = 0
    modalidad_venta: str = "Venta Directa"
    iva_pct: float = 0
    is_seller: bool = False
    c_base: float = 0
    c_riesgo: float = 0
    ganancia_directa: float = 0
    ganancia_ml: float = 0
    items_extra: list[dict] = []
    costs: dict = {}


@app.get("/api/quotes")
def list_quotes(search: str = "", limit: int = 100):
    return db.get_all_quotes(limit=limit, search=search)


@app.delete("/api/quotes/{id}")
def delete_quote(id: int):
    db.delete_quote(id)
    return {"ok": True}


@app.post("/api/quotes/{id}/pdf")
def regenerate_pdf(id: int):
    row = db.get_quote(id)
    if not row:
        raise HTTPException(404, "Cotización no encontrada")
    try:
        qd = json.loads(row["quote_data"])
    except Exception:
        raise HTTPException(400, "Datos de cotización inválidos")

    # Service quotes reuse the same generator with quote_type="servicio".
    if qd.get("quote_type") == "servicio":
        inp = qd.get("inputs", {})
        data = {
            "quote_id":     id,
            "quote_type":   "servicio",
            "client_name":  row.get("client_name", ""),
            "printer_name": qd.get("equipo", ""),
            "equipo":       qd.get("equipo", ""),
            "descripcion":  qd.get("descripcion_natural", ""),
            "cantidad":     1,
            "precio_venta_seleccionado": qd.get("total", 0),
            "precio_directo":            qd.get("total", 0),
            "modalidad_venta":           qd.get("subtype_label", "Servicio"),
            "iva_pct":      inp.get("iva_pct", 0),
            "is_seller":    False,
            "items_extra":  qd.get("items", inp.get("items_extra", [])),
        }
        pdf_bytes = generate_quote_pdf(data)
        client = row.get("client_name") or "cliente"
        filename = f"presupuesto_fluidez3d_{client}_#{id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    f = qd.get("filament", {})
    p = qd.get("printer", {})
    inp = qd.get("inputs", {})
    data = {
        "quote_id":      id,
        "client_name":   row.get("client_name", ""),
        "printer_name":  p.get("name", ""),
        "material":      f.get("material", ""),
        "brand":         f.get("brand", ""),
        "color":         f.get("color", ""),
        "w_modelo":      inp.get("w_modelo", 0),
        "t_h":           inp.get("t_h", 0),
        "descripcion":   inp.get("descripcion", ""),
        "cantidad":      inp.get("cantidad", 1),
        "precio_directo":              qd.get("precio_directo", 0),
        "precio_ml":                   qd.get("precio_ml", 0),
        "precio_venta_seleccionado":   qd.get("precio_directo", 0),
        "modalidad_venta":             "Venta Directa",
        "iva_pct":       inp.get("iva_pct", 0),
        "is_seller":     False,
        "c_base":        qd.get("c_base", 0),
        "c_riesgo":      qd.get("c_riesgo", 0),
        "ganancia_directa": qd.get("ganancia_directa", 0),
        "ganancia_ml":      qd.get("ganancia_ml", 0),
        "items_extra":   inp.get("items_extra", []),
        "costs":         qd.get("costs", {}),
    }
    pdf_bytes = generate_quote_pdf(data)
    client = row.get("client_name") or "cliente"
    filename = f"presupuesto_fluidez3d_{client}_#{id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/quote")
def calculate_quote(req: QuoteRequest):
    printer  = db.get_printer(req.printer_id)
    filament = db.get_filament(req.filament_id)

    if not printer:
        raise HTTPException(404, "Impresora no encontrada")
    if not filament:
        raise HTTPException(404, "Filamento no encontrado")

    cfg = db.get_config()

    def _cfg(key, default=0.0):
        return float(cfg.get(key, default))

    s_hora          = _cfg("s_hora", 7000)
    p_kwh           = _cfg("p_kwh", 102.48)
    c_pack          = _cfg("c_pack", 1200)
    comision_ml     = _cfg("comision_ml_pct", 13.5) / 100
    iibb            = _cfg("iibb_pct", 3.0) / 100
    cuota_mensual   = _cfg("monotributo_cuota", 0)
    horas_mensuales = max(1, _cfg("horas_mensuales", 150))

    phi   = req.phi_pct    / 100
    falla = req.falla_pct  / 100
    marg  = req.margen_base_pct / 100
    tipo  = req.tipo_margen
    qty   = max(1, req.cantidad)

    w_prom  = printer["watts"]
    v_rep   = printer["cost_purchase"]
    h_vida  = max(1, printer["useful_hours"])
    maint_f = 1 + printer["maintenance_pct"] / 100

    p_kg = filament["price_per_kg"]

    # ── COST CALCULATION (per-unit costs × qty; fixed costs stay single) ─────
    c_mat       = ((req.w_modelo + req.w_soporte) / 1000) * p_kg * (1 + phi) * qty
    c_elec      = req.t_h * (w_prom / 1000) * p_kwh * qty
    c_mano_obra = req.t_setup * s_hora + req.t_post * s_hora * qty
    d_hora      = (v_rep * maint_f) / h_vida
    c_dep       = d_hora * req.t_h * qty
    c_mono      = (cuota_mensual / horas_mensuales) * req.t_h * qty
    c_pack_t    = c_pack                         # fixed per batch
    c_cad       = req.t_cad * req.rate_cad       # fixed per design
    sub_items   = sum((i.qty * i.price) for i in req.items_extra)
    c_extra     = req.costo_extra + sub_items    # fixed extras

    c_base   = c_mat + c_elec + c_mano_obra + c_dep + c_mono + c_pack_t + c_cad + c_extra
    c_riesgo = c_base / (1 - falla) if falla < 1 else c_base

    # ── PRICES ───────────────────────────────────────────────────────────────
    p_dir = _precio_directo(c_riesgo, marg, tipo)
    p_ml  = _precio_ml(c_riesgo, marg, comision_ml, iibb, tipo)

    p_dir_safe = _safe(p_dir)
    p_ml_safe  = _safe(p_ml)
    cf_ml = _cargo_fijo_ml(p_ml) if p_ml_safe else 0

    ganancia_directa = (p_dir - c_riesgo) if p_dir_safe else 0
    ganancia_ml = (p_ml - (p_ml * comision_ml) - cf_ml - (p_ml * iibb) - c_riesgo) if p_ml_safe else 0

    # IVA
    iva_mult = 1 + req.iva_pct / 100
    p_dir_iva = _safe(p_dir * iva_mult) if p_dir_safe else None
    p_ml_iva  = _safe(p_ml  * iva_mult) if p_ml_safe  else None

    # Per-unit prices
    p_dir_unit = _safe(p_dir / qty) if p_dir_safe else None
    p_ml_unit  = _safe(p_ml  / qty) if p_ml_safe  else None

    # ── SCENARIOS ─────────────────────────────────────────────────────────────
    escenarios = []
    for m in [0.20, 0.50, 1.00, 1.50, 2.00]:
        pd  = _safe(_precio_directo(c_riesgo, m, tipo))
        pm  = _safe(_precio_ml(c_riesgo, m, comision_ml, iibb, tipo))
        cf  = _cargo_fijo_ml(pm) if pm else 0
        if pm:
            com = pm * comision_ml + pm * iibb
            liq = pm - com - cf
            gan = liq - c_riesgo
        else:
            com = liq = gan = None
        escenarios.append({
            "margen_pct":      f"{m * 100:.0f}%",
            "precio_directo":  pd,
            "precio_ml":       pm,
            "cargo_fijo_ml":   cf,
            "comisiones_ml":   round(com, 2) if com is not None else None,
            "liquido_ml":      round(liq, 2) if liq is not None else None,
            "ganancia":        round(gan, 2) if gan is not None else None,
        })

    result = {
        "printer":  printer,
        "filament": filament,
        "costs": {
            "c_mat":         round(c_mat, 2),
            "c_elec":        round(c_elec, 2),
            "c_mano_obra":   round(c_mano_obra, 2),
            "c_dep":         round(c_dep, 2),
            "c_monotributo": round(c_mono, 2),
            "c_pack":        round(c_pack_t, 2),
            "c_cad":         round(c_cad, 2),
            "c_extra":       round(c_extra, 2),
        },
        "c_base":            round(c_base, 2),
        "c_riesgo":          round(c_riesgo, 2),
        "precio_directo":    p_dir_safe,
        "precio_ml":         p_ml_safe,
        "precio_directo_iva": p_dir_iva,
        "precio_ml_iva":     p_ml_iva,
        "precio_directo_unit": p_dir_unit,
        "precio_ml_unit":    p_ml_unit,
        "cf_ml":             cf_ml,
        "ganancia_directa":  _safe(ganancia_directa),
        "ganancia_ml":       _safe(ganancia_ml),
        "escenarios":        escenarios,
        "inputs":            req.model_dump(),
    }

    quote_id = db.save_quote(req.client_name, req.printer_id, req.filament_id, result)
    result["quote_id"] = quote_id
    return result


@app.post("/api/quote/approve")
def approve_quote(req: ApproveRequest):
    db.deduct_filament_weight(req.filament_id, req.weight_to_deduct)
    db.approve_quote(req.quote_id)
    return {"ok": True, "filament": db.get_filament(req.filament_id)}


@app.post("/api/quote/pdf")
def generate_pdf(req: PdfRequest):
    pdf_bytes = generate_quote_pdf(req.model_dump())
    filename  = f"presupuesto_fluidez3d_{req.client_name or 'cliente'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ─────────────────────────────────────────────────────────────────────────────
# SERVICE QUOTES (mantenimiento / diagnóstico / mejora)
#
# Reuse the SAME invoice generator (generate_quote_pdf via /api/quote/pdf) and
# the SAME generic line-item model (descripción, cantidad, precio unitario,
# subtotal → items_extra). This is not a second billing system: it only builds
# the line items and a natural-language description, then feeds them to the
# existing PDF flow with quote_type="servicio" so the printing-only columns
# (material / gramos / tiempo) are hidden.
# ─────────────────────────────────────────────────────────────────────────────

SERVICE_LABELS = {
    "mantenimiento": "Mantenimiento preventivo",
    "diagnostico":   "Diagnóstico y reparación",
    "mejora":        "Mejora",
}

FALLA_LABELS = {
    "no_extruye":     "no extruye",
    "no_adhiere":     "no adhiere a la cama",
    "layer_shifting": "layer shifting",
    "no_enciende":    "no enciende",
    "error_firmware": "error de firmware",
    "otro":           "otro",
}

MEJORA_LABELS = {
    "hotend":           "hotend",
    "sensor_filamento": "sensor de filamento",
    "direct_drive":     "direct drive",
    "klipper":          "pasaje a Klipper",
    "nivelado_auto":    "nivelado automático",
    "otro":             "otro",
}

MEJORA_CFG_KEY = {
    "hotend":           "svc_upg_hotend",
    "sensor_filamento": "svc_upg_filament_sensor",
    "direct_drive":     "svc_upg_direct_drive",
    "klipper":          "svc_upg_klipper",
    "nivelado_auto":    "svc_upg_autolevel",
    "otro":             "svc_upg_otro",
}

FREQ_LABELS = {
    "unica":      "visita única",
    "mensual":    "contrato mensual",
    "trimestral": "contrato trimestral",
    "semestral":  "contrato semestral",
}

FREQ_DISC_KEY = {
    "mensual":    "svc_disc_mensual",
    "trimestral": "svc_disc_trimestral",
    "semestral":  "svc_disc_semestral",
}


class ServiceQuoteRequest(BaseModel):
    client_name: str = ""
    subtype: str                       # mantenimiento | diagnostico | mejora
    equipo: str = ""                   # marca/modelo
    ubicacion: str = "taller"          # taller | domicilio
    descripcion: str = ""              # optional free-text note
    iva_pct: float = 0.0
    # ── Mantenimiento preventivo ──
    printers_qty: int = 1
    frecuencia: str = "unica"          # unica | mensual | trimestral | semestral
    # ── Diagnóstico y reparación ──
    fallas: list[str] = []
    falla_otro: str = ""
    repuestos_costo: float = 0
    mano_obra: float = 0               # 0 → usa el default de config
    reparacion_aprobada: bool = False
    # ── Mejora ──
    mejoras: list[str] = []
    mejora_otro: str = ""
    repuesto_por: str = "cliente"      # cliente | fluidez
    repuesto_desc: str = ""
    repuesto_costo_mejora: float = 0


class ServiceApproveRequest(BaseModel):
    quote_id: int
    create_order: bool = True


def _compute_service_quote(req: ServiceQuoteRequest, cfg: dict) -> dict:
    """Build the generic line items + total for a service quote."""

    def _c(key, default=0.0):
        try:
            return float(cfg.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    subtype = req.subtype
    label   = SERVICE_LABELS.get(subtype)
    if not label:
        raise HTTPException(400, "Subtipo de servicio inválido")

    equipo   = (req.equipo or "").strip() or "Equipo sin especificar"
    domicilio = req.ubicacion == "domicilio"
    onsite    = _c("svc_onsite_surcharge")

    items: list[dict] = []
    natural = f"{label} — {equipo}"

    if subtype == "mantenimiento":
        base = _c("svc_maint_base")
        qty  = max(1, req.printers_qty)
        step = _c("svc_maint_qty_disc_step")
        cap  = _c("svc_maint_qty_disc_cap")
        qty_disc = min(cap, (qty - 1) * step) / 100.0
        freq = req.frecuencia if req.frecuencia in FREQ_LABELS else "unica"
        freq_disc = _c(FREQ_DISC_KEY[freq]) / 100.0 if freq in FREQ_DISC_KEY else 0.0
        unit = round(base * (1 - qty_disc) * (1 - freq_disc), 2)

        freq_note = f" · {FREQ_LABELS[freq]}"
        items.append({
            "name":  f"Mantenimiento preventivo — {equipo}{freq_note}",
            "qty":   qty,
            "price": unit,
        })
        if domicilio:
            items.append({"name": "Traslado / servicio a domicilio", "qty": 1, "price": onsite})

    elif subtype == "diagnostico":
        diag  = _c("svc_diag_fee")
        labor = req.mano_obra if req.mano_obra > 0 else _c("svc_repair_labor")

        falla_txt = _labels_join(req.fallas, FALLA_LABELS, req.falla_otro)
        natural = f"{label} — {equipo}" + (f" ({falla_txt})" if falla_txt else "")

        items.append({
            "name":  f"Diagnóstico — {equipo}" + (f" ({falla_txt})" if falla_txt else ""),
            "qty":   1,
            "price": diag,
        })
        if req.repuestos_costo and req.repuestos_costo > 0:
            items.append({"name": "Repuestos (a costo)", "qty": 1, "price": round(req.repuestos_costo, 2)})
        items.append({"name": "Mano de obra — reparación", "qty": 1, "price": round(labor, 2)})
        if domicilio:
            items.append({"name": "Traslado / servicio a domicilio", "qty": 1, "price": onsite})
        if req.reparacion_aprobada:
            items.append({
                "name":  "Descuento fee de diagnóstico (reparación aprobada)",
                "qty":   1,
                "price": -diag,
            })

    elif subtype == "mejora":
        mejora_txt = _labels_join(req.mejoras, MEJORA_LABELS, req.mejora_otro)
        natural = f"{label} — {equipo}" + (f" ({mejora_txt})" if mejora_txt else "")

        selected = [m for m in req.mejoras if m in MEJORA_CFG_KEY]
        if not selected:
            raise HTTPException(400, "Seleccioná al menos una mejora")
        for m in selected:
            m_label = MEJORA_LABELS[m]
            if m == "otro" and req.mejora_otro.strip():
                m_label = req.mejora_otro.strip()
            items.append({
                "name":  f"Mejora: {m_label} — {equipo}",
                "qty":   1,
                "price": round(_c(MEJORA_CFG_KEY[m]), 2),
            })
        if req.repuesto_por == "fluidez" and req.repuesto_costo_mejora and req.repuesto_costo_mejora > 0:
            rep_name = req.repuesto_desc.strip() or "insumo"
            items.append({
                "name":  f"Repuesto: {rep_name} (cotizado por Fluidez3d)",
                "qty":   1,
                "price": round(req.repuesto_costo_mejora, 2),
            })

    total = round(sum(i["qty"] * i["price"] for i in items), 2)

    return {
        "subtype":       subtype,
        "subtype_label": label,
        "equipo":        equipo,
        "items":         items,
        "total":         total,
        "descripcion":   natural,
    }


def _labels_join(keys: list[str], mapping: dict, otro_text: str = "") -> str:
    parts = []
    for k in keys:
        if k == "otro":
            parts.append(otro_text.strip() or mapping.get("otro", "otro"))
        elif k in mapping:
            parts.append(mapping[k])
    return ", ".join(parts)


@app.post("/api/service-quote")
def calculate_service_quote(req: ServiceQuoteRequest):
    cfg  = db.get_config()
    calc = _compute_service_quote(req, cfg)

    # Persist using the same quotes table so it appears in Historial / Dashboard.
    # printer.name / filament.material feed the existing history readers.
    result = {
        "quote_type":     "servicio",
        "service":        req.model_dump(),
        "subtype":        calc["subtype"],
        "subtype_label":  calc["subtype_label"],
        "equipo":         calc["equipo"],
        "items":          calc["items"],
        "total":          calc["total"],
        "precio_directo": calc["total"],
        "c_riesgo":       calc["total"],
        "printer":        {"name": calc["equipo"]},
        "filament":       {"material": calc["subtype_label"]},
        "descripcion_natural": calc["descripcion"],
        "inputs": {
            "cantidad":    1,
            "iva_pct":     req.iva_pct,
            "items_extra": calc["items"],
            "descripcion": calc["descripcion"],
        },
    }
    quote_id = db.save_quote(req.client_name, None, None, result)
    result["quote_id"] = quote_id
    return result


@app.post("/api/quotes/{id}/approve")
def approve_service_quote(id: int, req: ServiceApproveRequest):
    row = db.get_quote(id)
    if not row:
        raise HTTPException(404, "Cotización no encontrada")
    db.approve_quote(id)
    order_id = None
    if req.create_order:
        try:
            qd = json.loads(row["quote_data"])
        except Exception:
            qd = {}
        order_id = db.create_order({
            "quote_id":      id,
            "client_name":   row.get("client_name") or "Sin especificar",
            "printer_name":  qd.get("equipo") or qd.get("printer", {}).get("name", ""),
            "material":      qd.get("subtype_label") or qd.get("filament", {}).get("material", ""),
            "color":         "",
            "weight":        0,
            "price_directo": qd.get("total") or qd.get("precio_directo", 0),
            "price_ml":      0,
            "notes":         qd.get("descripcion_natural", ""),
        })
    return {"ok": True, "order_id": order_id}


# ─────────────────────────────────────────────────────────────────────────────
# MAINTENANCE LOG
# ─────────────────────────────────────────────────────────────────────────────

class MaintenanceBody(BaseModel):
    date: str
    description: str
    printer_hours: float = 0
    entry_type: str = "mantenimiento"


@app.get("/api/printers/{id}/maintenance")
def list_maintenance(id: int):
    return db.get_maintenance_log(id)


@app.post("/api/printers/{id}/maintenance", status_code=201)
def add_maintenance(id: int, body: MaintenanceBody):
    new_id = db.add_maintenance_entry(id, body.date, body.description, body.printer_hours, body.entry_type)
    return {"id": new_id, **body.model_dump(), "printer_id": id}


@app.delete("/api/printers/{id}/maintenance/{log_id}")
def delete_maintenance(id: int, log_id: int):
    db.delete_maintenance_entry(log_id)
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
# WORK ORDERS (KANBAN)
# ─────────────────────────────────────────────────────────────────────────────

class OrderCreate(BaseModel):
    quote_id: Optional[int] = None
    client_name: str = ""
    printer_name: str = ""
    material: str = ""
    color: str = ""
    weight: float = 0
    price_directo: float = 0
    price_ml: float = 0
    notes: str = ""


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


@app.get("/api/orders")
def list_orders():
    return db.get_all_orders()


@app.post("/api/orders", status_code=201)
def create_order(body: OrderCreate):
    new_id = db.create_order(body.model_dump())
    return {"id": new_id, **body.model_dump(), "status": "pendiente"}


@app.put("/api/orders/{id}")
def update_order(id: int, body: OrderUpdate):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    db.update_order(id, fields)
    return db.get_order(id)


@app.delete("/api/orders/{id}")
def delete_order(id: int):
    db.delete_order(id)
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
