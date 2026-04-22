import math
import os
from typing import Optional

import database as db
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from pdf_gen import generate_quote_pdf
from pydantic import BaseModel

app = FastAPI(title="PrintGest 3D", version="1.0.0")

# Initialise DB on startup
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


@app.delete("/api/filaments/{id}")
def delete_filament(id: int):
    db.delete_filament(id)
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
    w_modelo: float          # grams
    w_soporte: float = 0     # grams
    t_h: float               # hours
    t_setup: float = 0.5
    t_post: float = 0.5
    phi_pct: float = 10.0
    falla_pct: float = 10.0
    margen_base_pct: float = 100.0
    tipo_margen: str = "markup"
    # CAD / Engineering design
    t_cad: float = 0         # design hours
    rate_cad: float = 0      # hourly CAD rate (ARS)
    # Extras
    costo_extra: float = 0   # Arbitrary extra costs
    items_extra: list[ExtraItem] = []


class ApproveRequest(BaseModel):
    quote_id: int
    filament_id: int
    weight_to_deduct: float  # grams


class PdfRequest(BaseModel):
    quote_id: Optional[int] = None
    client_name: str = ""
    printer_name: str = ""
    material: str = ""
    brand: str = ""
    color: str = ""
    w_modelo: float = 0
    precio_directo: float = 0
    precio_ml: float = 0
    is_seller: bool = False
    c_base: float = 0
    c_riesgo: float = 0
    ganancia_directa: float = 0
    ganancia_ml: float = 0
    items_extra: list[dict] = []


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

    # Global config
    s_hora           = _cfg("s_hora", 7000)
    p_kwh            = _cfg("p_kwh", 102.48)
    c_pack           = _cfg("c_pack", 1200)
    comision_ml      = _cfg("comision_ml_pct", 13.5) / 100
    iibb             = _cfg("iibb_pct", 3.0) / 100
    cuota_mensual    = _cfg("monotributo_cuota", 0)
    horas_mensuales  = max(1, _cfg("horas_mensuales", 150))

    phi   = req.phi_pct    / 100
    falla = req.falla_pct  / 100
    marg  = req.margen_base_pct / 100
    tipo  = req.tipo_margen

    # Printer derived values
    w_prom  = printer["watts"]
    v_rep   = printer["cost_purchase"]
    h_vida  = max(1, printer["useful_hours"])
    maint_f = 1 + printer["maintenance_pct"] / 100   # e.g. 1.05

    # Filament price
    p_kg = filament["price_per_kg"]

    # ── COST CALCULATION ─────────────────────────────────────────────────────
    c_mat       = ((req.w_modelo + req.w_soporte) / 1000) * p_kg * (1 + phi)
    c_elec      = req.t_h * (w_prom / 1000) * p_kwh
    c_mano_obra = (req.t_setup + req.t_post) * s_hora
    d_hora      = (v_rep * maint_f) / h_vida
    c_dep       = d_hora * req.t_h
    c_mono      = (cuota_mensual / horas_mensuales) * req.t_h
    c_pack_t    = c_pack
    c_cad       = req.t_cad * req.rate_cad
    
    sub_items = sum((i.qty * i.price) for i in req.items_extra)
    c_extra     = req.costo_extra + sub_items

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

    # ── SCENARIOS ────────────────────────────────────────────────────────────
    escenarios = []
    for m in [0.20, 0.50, 1.00, 1.50, 2.00]:
        pd = _safe(_precio_directo(c_riesgo, m, tipo))
        pm = _safe(_precio_ml(c_riesgo, m, comision_ml, iibb, tipo))
        cf = _cargo_fijo_ml(pm) if pm else 0
        if pm:
            com = pm * comision_ml + pm * iibb
            liq = pm - com - cf
            gan = liq - c_riesgo
        else:
            com = liq = gan = None
        escenarios.append({
            "margen_pct": f"{m * 100:.0f}%",
            "precio_directo": pd,
            "precio_ml": pm,
            "cargo_fijo_ml": cf,
            "comisiones_ml": round(com, 2) if com is not None else None,
            "liquido_ml": round(liq, 2) if liq is not None else None,
            "ganancia": round(gan, 2) if gan is not None else None,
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
        "c_base":          round(c_base, 2),
        "c_riesgo":        round(c_riesgo, 2),
        "precio_directo":  p_dir_safe,
        "precio_ml":       p_ml_safe,
        "cf_ml":           cf_ml,
        "ganancia_directa": _safe(ganancia_directa),
        "ganancia_ml":     _safe(ganancia_ml),
        "escenarios":      escenarios,
        "inputs":          req.model_dump(),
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
    filename  = f"presupuesto_{req.client_name or 'PrintGest'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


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
