import math
import json
import os
import re
from typing import Optional

import database as db
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from paths import DATA_DIR, STATIC_DIR, ensure_data_dir, resource_path
from pdf_gen import generate_quote_pdf
from pydantic import BaseModel

app = FastAPI(title="Fluidez3d", version="2.3.1")

# Prepara la carpeta de datos (crea/copía semillas en el primer arranque).
ensure_data_dir()

# Serve static assets (logo, etc.)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

db.init_db()


def _safe_filename(name: str) -> str:
    """Limpia caracteres inválidos para nombres de archivo en Windows."""
    cleaned = re.sub(r'[<>:"/\\|?*\r\n]', "_", str(name)).strip()
    return cleaned or "presupuesto.pdf"


def _pdf_output_dir() -> str:
    """Carpeta donde se guardan los PDF en modo escritorio (Descargas)."""
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    return downloads if os.path.isdir(downloads) else DATA_DIR


def _deliver_pdf(pdf_bytes: bytes, filename: str, open_local: bool):
    """Entrega el PDF según el entorno.

    - App de escritorio (open_local=True): WebView2 no puede descargar blobs, así
      que guardamos el archivo en Descargas y lo abrimos en el visor del sistema.
    - Navegador (open_local=False): se devuelve el PDF para descarga normal.
    """
    filename = _safe_filename(filename)
    if open_local and hasattr(os, "startfile"):
        folder = _pdf_output_dir()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, filename)
        with open(path, "wb") as f:
            f.write(pdf_bytes)
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception:
            pass
        return JSONResponse({"saved": True, "path": path, "filename": filename})
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _company_from_config() -> dict:
    """Company data for the PDF, pulled from app_config (with safe defaults)."""
    cfg = db.get_config()
    return {
        "name":         cfg.get("company_name", "Fluidez3d"),
        "legal":        cfg.get("company_legal", ""),
        "phone":        cfg.get("company_phone", ""),
        "email":        cfg.get("company_email", ""),
        "website":      cfg.get("company_website", ""),
        "instagram":    cfg.get("company_instagram", ""),
        "account":      cfg.get("company_account", ""),
        "condiciones":  cfg.get("company_condiciones", ""),
        "otros":        cfg.get("company_otros", ""),
        "validez_dias": cfg.get("company_validez_dias", "10"),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Serve Frontend
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    with open(resource_path("index.html"), "r", encoding="utf-8") as f:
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


@app.post("/api/logo")
async def upload_logo(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
        raise HTTPException(400, "Formato no soportado. Subí una imagen PNG o JPG.")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "La imagen es muy grande (máximo 5 MB).")
    dest = os.path.join(STATIC_DIR, "logo.png")
    try:
        # Normalize any format to PNG so the PDF always reads it correctly.
        from io import BytesIO
        from PIL import Image as PILImage
        img = PILImage.open(BytesIO(content)).convert("RGBA")
        img.thumbnail((600, 600))
        img.save(dest, "PNG")
    except Exception:
        with open(dest, "wb") as f:
            f.write(content)
    return {"ok": True}


@app.delete("/api/logo")
def delete_logo():
    path = os.path.join(STATIC_DIR, "logo.png")
    if os.path.exists(path):
        os.remove(path)
    return {"ok": True}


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


class PieceItem(BaseModel):
    """Una pieza dentro de la cotización (cada una con su filamento y cantidad)."""
    nombre: str = ""
    filament_id: int = 0
    precio_filamento: float = 0        # $/kg de esta pieza
    horas: float = 0
    minutos: float = 0
    gramos: float = 0
    cantidad: int = 1


class QuoteRequest(BaseModel):
    client_name: str = ""
    printer_id: int = 0
    filament_id: int = 0
    descripcion: str = ""
    # ── Datos fijos (autocompletados desde impresora/filamento/config, editables)
    precio_filamento: float = 0        # $/kg
    precio_kwh: float = 0              # $ por kWh
    consumo_w: float = 0              # Watts
    vida_util_horas: float = 1        # horas
    costo_repuestos: float = 0        # $
    margen_error_pct: float = 5.0     # %
    # ── Piezas (cada una con su filamento/cantidad). Si viene vacío, se arma
    #    una pieza única con los campos legacy de abajo (compatibilidad).
    piezas: list[PieceItem] = []
    # ── Pieza (legacy: cotizaciones de una sola pieza)
    horas: float = 0
    minutos: float = 0
    gramos: float = 0
    insumos_extra: float = 0
    items_extra: list[ExtraItem] = []
    # ── Ganancia / extras
    multiplicador: float = 3.0        # 3 mayorista · 4 minorista · 5 llaveros
    cantidad: int = 1
    iva_pct: float = 0.0


class Deduction(BaseModel):
    filament_id: int
    weight: float = 0


class ApproveRequest(BaseModel):
    quote_id: int
    # Legacy: descuento de una sola bobina.
    filament_id: int = 0
    weight_to_deduct: float = 0
    # Multi-pieza: descuento de varias bobinas a la vez.
    deductions: list[Deduction] = []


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
    precio_lista: float = 0
    descuento_pct: float = 0
    modalidad_venta: str = "Venta Directa"
    iva_pct: float = 0
    is_seller: bool = False
    c_base: float = 0
    c_riesgo: float = 0
    ganancia_directa: float = 0
    ganancia_ml: float = 0
    items_extra: list[dict] = []
    costs: dict = {}
    piezas_desglose: list[dict] = []
    open_local: bool = False   # escritorio: guardar+abrir en vez de descargar


@app.get("/api/quotes")
def list_quotes(search: str = "", limit: int = 100):
    return db.get_all_quotes(limit=limit, search=search)


@app.delete("/api/quotes/{id}")
def delete_quote(id: int):
    db.delete_quote(id)
    return {"ok": True}


@app.post("/api/quotes/{id}/pdf")
def regenerate_pdf(id: int, open_local: bool = False):
    row = db.get_quote(id)
    if not row:
        raise HTTPException(404, "Cotización no encontrada")
    try:
        qd = json.loads(row["quote_data"])
    except Exception:
        raise HTTPException(400, "Datos de cotización inválidos")

    # Service quotes reuse the same generator with quote_type="servicio".
    if qd.get("quote_type") == "servicio":
        inp = qd.get("inputs") or {}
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
            "company":      _company_from_config(),
        }
        pdf_bytes = generate_quote_pdf(data)
        client = row.get("client_name") or "cliente"
        filename = f"presupuesto_fluidez3d_{client}_#{id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    f   = qd.get("filament") or {}
    p   = qd.get("printer") or {}
    inp = qd.get("inputs") or {}
    data = {
        "quote_id":      id,
        "client_name":   row.get("client_name", ""),
        "printer_name":  p.get("name", ""),
        "material":      f.get("material", ""),
        "brand":         f.get("brand", ""),
        "color":         f.get("color", ""),
        "w_modelo":      inp.get("gramos", inp.get("w_modelo", 0)),
        "t_h":           inp.get("horas", inp.get("t_h", 0)),
        "descripcion":   inp.get("descripcion", ""),
        "cantidad":      inp.get("cantidad", 1),
        "precio_directo":              qd.get("precio_directo", 0),
        "precio_ml":                   qd.get("precio_ml", 0),
        "precio_venta_seleccionado":   qd.get("precio_directo", 0),
        "precio_lista":                qd.get("precio_directo", 0),
        "descuento_pct":               0,
        "modalidad_venta":             "Venta Directa",
        "iva_pct":       inp.get("iva_pct", 0),
        "is_seller":     False,
        "c_base":        qd.get("c_base", 0),
        "c_riesgo":      qd.get("c_riesgo", 0),
        "ganancia_directa": qd.get("ganancia_directa", 0),
        "ganancia_ml":      qd.get("ganancia_ml", 0),
        "items_extra":   inp.get("items_extra", []),
        "costs":         qd.get("costs", {}),
        "piezas_desglose": qd.get("piezas_desglose", []),
    }
    data["company"] = _company_from_config()
    pdf_bytes = generate_quote_pdf(data)
    client = row.get("client_name") or "cliente"
    filename = f"presupuesto_fluidez3d_{client}_#{id}.pdf"
    return _deliver_pdf(pdf_bytes, filename, open_local)


@app.post("/api/quote")
def calculate_quote(req: QuoteRequest):
    printer = db.get_printer(req.printer_id) if req.printer_id else None

    vida = req.vida_util_horas if req.vida_util_horas > 0 else 1

    # ── Normalización compatible: si no vienen "piezas", se arma una sola con
    #    los campos legacy. Así el frontend nuevo y las requests viejas conviven.
    piezas = req.piezas or [PieceItem(
        nombre=req.descripcion,
        filament_id=req.filament_id,
        precio_filamento=req.precio_filamento,
        horas=req.horas,
        minutos=req.minutos,
        gramos=req.gramos,
        cantidad=req.cantidad,
    )]

    # ── Modelo Erexit 3D por pieza, acumulando los totales del lote ───────────
    material_b = luz_b = desgaste_b = error_b = costo_b = 0.0
    total_unidades = 0
    piezas_desglose = []

    for p in piezas:
        cant   = max(1, int(p.cantidad or 1))
        tiempo = p.horas + p.minutos / 60.0

        material = (p.gramos / 1000.0) * p.precio_filamento
        luz      = tiempo * (req.consumo_w / 1000.0) * req.precio_kwh
        desgaste = (req.costo_repuestos / vida) * tiempo
        error    = (req.margen_error_pct / 100.0) * (material + luz + desgaste)
        costo_u  = material + luz + desgaste + error

        material_b += material * cant
        luz_b      += luz * cant
        desgaste_b += desgaste * cant
        error_b    += error * cant
        costo_b    += costo_u * cant
        total_unidades += cant

        fil = db.get_filament(p.filament_id) if p.filament_id else None
        piezas_desglose.append({
            "nombre":       p.nombre or (fil["material"] if fil else "Pieza"),
            "filament_id":  p.filament_id,
            "material":     fil["material"] if fil else "",
            "color":        fil["color"] if fil else "",
            "brand":        fil["brand"] if fil else "",
            "gramos":       round(p.gramos, 2),
            "horas":        p.horas,
            "minutos":      p.minutos,
            "cantidad":     cant,
            "gramos_total": round(p.gramos * cant, 2),
            "costo_unit":   round(costo_u, 2),
            "costo_total":  round(costo_u * cant, 2),
        })

    # Filamento "principal" (primera pieza) para PDF / órdenes / stock legacy.
    primera_fil = piezas[0].filament_id if piezas else req.filament_id
    filament = db.get_filament(primera_fil) if primera_fil else None

    # ── Insumos: se suman UNA sola vez al total (cada ítem ya trae su cantidad).
    sub_items    = sum((i.qty * i.price) for i in req.items_extra)
    insumos_base = req.insumos_extra + sub_items
    insumos_30   = insumos_base * 1.30

    mult  = req.multiplicador
    total = costo_b * mult + insumos_30
    ml    = costo_b * (mult + 0.8) + insumos_30

    q = max(1, total_unidades)
    iva_mult = 1 + req.iva_pct / 100.0
    ganancia_directa = total - costo_b - insumos_30
    ganancia_ml      = ml - costo_b - insumos_30

    escenarios = [
        {
            "multiplicador": m,
            "total": round(costo_b * m + insumos_30, 2),
            "ml":    round(costo_b * (m + 0.8) + insumos_30, 2),
        }
        for m in [3, 4, 5]
    ]

    result = {
        "printer":  printer,
        "filament": filament,
        "piezas_desglose": piezas_desglose,
        # ── Desglose estilo Erexit (valores del lote = suma de todas las piezas) ──
        "precio_material": round(material_b, 2),
        "precio_luz":      round(luz_b, 2),
        "desgaste":        round(desgaste_b, 2),
        "margen_error":    round(error_b, 2),
        "costo_total":     round(costo_b, 2),
        "insumos_30":      round(insumos_30, 2),
        "total_cobrar":    round(total, 2),
        "precio_ml_calc":  round(ml, 2),
        "total_unit":      round(total / q, 2),
        "ml_unit":         round(ml / q, 2),
        "multiplicador":   mult,
        "total_unidades":  total_unidades,
        # ── Compatibilidad con PDF / dashboard / historial / órdenes ──
        "precio_directo":      round(total, 2),
        "precio_ml":           round(ml, 2),
        "precio_directo_iva":  round(total * iva_mult, 2) if req.iva_pct else None,
        "precio_ml_iva":       round(ml * iva_mult, 2) if req.iva_pct else None,
        "precio_directo_unit": round(total / q, 2),
        "precio_ml_unit":      round(ml / q, 2),
        "c_base":              round(costo_b, 2),
        "c_riesgo":            round(costo_b, 2),
        "cf_ml":               0,
        "ganancia_directa":    round(ganancia_directa, 2),
        "ganancia_ml":         round(ganancia_ml, 2),
        "costs": {
            "material":     round(material_b, 2),
            "luz":          round(luz_b, 2),
            "desgaste":     round(desgaste_b, 2),
            "margen_error": round(error_b, 2),
            "insumos":      round(insumos_30, 2),
        },
        "escenarios": escenarios,
        "inputs":     req.model_dump(),
    }

    quote_id = db.save_quote(req.client_name, req.printer_id or 0, primera_fil or 0, result)
    result["quote_id"] = quote_id
    return result


@app.post("/api/quote/approve")
def approve_quote(req: ApproveRequest):
    # Descuento por pieza (varias bobinas). Si no viene, se usa el modo legacy.
    deductions = req.deductions or (
        [Deduction(filament_id=req.filament_id, weight=req.weight_to_deduct)]
        if req.filament_id else []
    )
    # Sumar gramos por bobina (una misma bobina puede aparecer en varias piezas).
    por_bobina: dict[int, float] = {}
    for d in deductions:
        if d.filament_id:
            por_bobina[d.filament_id] = por_bobina.get(d.filament_id, 0) + d.weight
    for fid, grams in por_bobina.items():
        db.deduct_filament_weight(fid, grams)

    db.approve_quote(req.quote_id)
    return {"ok": True, "filaments": [db.get_filament(fid) for fid in por_bobina]}


@app.post("/api/quote/pdf")
def generate_pdf(req: PdfRequest):
    data = req.model_dump()
    data["company"] = _company_from_config()
    pdf_bytes = generate_quote_pdf(data)
    filename  = f"presupuesto_fluidez3d_{req.client_name or 'cliente'}.pdf"
    return _deliver_pdf(pdf_bytes, filename, req.open_local)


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
    repuestos: list[dict] = []         # [{name, qty, price}, ...] — uno o varios componentes
    mano_obra: float = 0               # 0 → usa el default de config
    reparacion_aprobada: bool = False
    # ── Mejora ──
    mejoras: list[str] = []
    mejora_otro: str = ""
    repuesto_por: str = "cliente"      # cliente | fluidez
    repuesto_componentes: list[dict] = []  # [{name, qty, price}, ...] — si repuesto_por="fluidez"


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
        items.extend(_component_lines(req.repuestos, "Repuesto: {name}"))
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
        if req.repuesto_por == "fluidez":
            items.extend(_component_lines(req.repuesto_componentes, "Repuesto: {name} (cotizado por Fluidez3d)"))

    total = round(sum(i["qty"] * i["price"] for i in items), 2)

    return {
        "subtype":       subtype,
        "subtype_label": label,
        "equipo":        equipo,
        "items":         items,
        "total":         total,
        "descripcion":   natural,
    }


def _component_lines(components: list[dict], name_fmt: str = "{name}") -> list[dict]:
    """Convierte las filas de '+ Agregar componente/repuesto' del front
    ({name, qty, price}) en renglones de factura, salteando las vacías."""
    lines: list[dict] = []
    for c in components or []:
        name = str((c or {}).get("name") or "").strip()
        if not name:
            continue
        try:
            qty = max(1, int(c.get("qty") or 1))
        except (TypeError, ValueError):
            qty = 1
        try:
            price = float(c.get("price") or 0)
        except (TypeError, ValueError):
            price = 0.0
        lines.append({"name": name_fmt.format(name=name), "qty": qty, "price": round(price, 2)})
    return lines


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
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
