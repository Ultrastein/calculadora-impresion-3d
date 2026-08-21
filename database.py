import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "printgest.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS printers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            watts REAL NOT NULL DEFAULT 150,
            cost_purchase REAL NOT NULL DEFAULT 0,
            useful_hours INTEGER NOT NULL DEFAULT 10000,
            maintenance_pct REAL NOT NULL DEFAULT 5.0,
            grams_per_hour REAL NOT NULL DEFAULT 30
        )
    """)
    # Migration: add grams_per_hour to existing DBs
    try:
        c.execute("ALTER TABLE printers ADD COLUMN grams_per_hour REAL NOT NULL DEFAULT 30")
    except Exception:
        pass

    c.execute("""
        CREATE TABLE IF NOT EXISTS filaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            material TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            color TEXT NOT NULL DEFAULT '',
            weight_total REAL NOT NULL DEFAULT 1000,
            weight_remaining REAL NOT NULL DEFAULT 1000,
            price_per_kg REAL NOT NULL DEFAULT 18000,
            notes TEXT DEFAULT ''
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            email TEXT DEFAULT '',
            address TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS quotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            client_name TEXT DEFAULT '',
            printer_id INTEGER,
            filament_id INTEGER,
            quote_data TEXT NOT NULL,
            approved INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS maintenance_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            printer_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            description TEXT NOT NULL,
            printer_hours REAL DEFAULT 0,
            entry_type TEXT DEFAULT 'mantenimiento'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS work_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quote_id INTEGER,
            client_name TEXT DEFAULT '',
            printer_name TEXT DEFAULT '',
            material TEXT DEFAULT '',
            color TEXT DEFAULT '',
            weight REAL DEFAULT 0,
            price_directo REAL DEFAULT 0,
            price_ml REAL DEFAULT 0,
            status TEXT DEFAULT 'pendiente',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # Seed printers
    c.execute("SELECT COUNT(*) FROM printers")
    if c.fetchone()[0] == 0:
        printers = [
            ("Bambu Lab A1 Mini",         180, 850000,  10000, 5.0, 40),
            ("Creality Ender 3 V3 SE",    120, 350000,  8000,  5.0, 25),
            ("Bambu Lab P1S",             350, 1500000, 12000, 5.0, 50),
            ("Anycubic Photon M3 (SLA)",  40,  650000,  5000,  8.0, 12),
        ]
        c.executemany(
            "INSERT INTO printers (name, watts, cost_purchase, useful_hours, maintenance_pct, grams_per_hour) VALUES (?,?,?,?,?,?)",
            printers,
        )

    # Seed filaments
    c.execute("SELECT COUNT(*) FROM filaments")
    if c.fetchone()[0] == 0:
        filaments = [
            ("PLA+",         "GST / Filanova", "Blanco",      1000, 920,  17500, "Prototipado y piezas de baja carga"),
            ("PLA+",         "GST / Filanova", "Negro",       1000, 850,  17500, "Prototipado y piezas de baja carga"),
            ("PETG",         "Grilon3",         "Transparente",1000, 670,  21000, "Piezas mecánicas y térmicas"),
            ("TPU 95A",      "Sakata3D",        "Negro",       800,  800,  24500, "Elástico, absorción de impacto"),
            ("Resina ABS-Like","Elegoo",        "Gris",        1000, 1000, 70300, "Alta precisión, SLA"),
        ]
        c.executemany(
            "INSERT INTO filaments (material, brand, color, weight_total, weight_remaining, price_per_kg, notes) VALUES (?,?,?,?,?,?,?)",
            filaments,
        )

    # Seed config
    c.execute("SELECT COUNT(*) FROM app_config")
    if c.fetchone()[0] == 0:
        defaults = [
            ("monotributo_cuota", "0"),
            ("horas_mensuales",   "150"),
            ("s_hora",            "7000"),
            ("p_kwh",             "102.48"),
            ("c_pack",            "1200"),
            ("falla_pct",         "10"),
            ("comision_ml_pct",   "13.5"),
            ("iibb_pct",          "3.0"),
            ("margen_base_pct",   "100"),
            ("tipo_margen",       "markup"),
        ]
        c.executemany("INSERT OR IGNORE INTO app_config (key, value) VALUES (?,?)", defaults)

    # Ensure service (maintenance / repair / upgrade) pricing keys exist.
    # Runs on every init so pre-existing databases get the new defaults too,
    # without overwriting values the user already customised.
    service_defaults = [
        # Mantenimiento preventivo
        ("svc_maint_base",          "30000"),   # base por impresora (visita suelta)
        ("svc_maint_qty_disc_step", "5"),       # % descuento por impresora adicional
        ("svc_maint_qty_disc_cap",  "25"),      # % tope de descuento por cantidad
        ("svc_disc_mensual",        "15"),      # % descuento por visita, contrato mensual
        ("svc_disc_trimestral",     "8"),       # % descuento por visita, contrato trimestral
        ("svc_disc_semestral",      "5"),       # % descuento por visita, contrato semestral
        ("svc_onsite_surcharge",    "15000"),   # traslado / servicio a domicilio
        # Diagnóstico y reparación
        ("svc_diag_fee",            "20000"),   # fee de diagnóstico (se descuenta si aprueba)
        ("svc_repair_labor",        "25000"),   # mano de obra reparación (default)
        # Mejora — mano de obra fija por tipo
        ("svc_upg_hotend",          "20000"),
        ("svc_upg_filament_sensor", "15000"),
        ("svc_upg_direct_drive",    "30000"),
        ("svc_upg_klipper",         "40000"),
        ("svc_upg_autolevel",       "25000"),
        ("svc_upg_otro",            "20000"),
    ]
    c.executemany("INSERT OR IGNORE INTO app_config (key, value) VALUES (?,?)", service_defaults)

    conn.commit()
    conn.close()


# ===================== PRINTERS =====================

def get_all_printers():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM printers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_printer(id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM printers WHERE id=?", (id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_printer(data):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO printers (name, watts, cost_purchase, useful_hours, maintenance_pct, grams_per_hour) VALUES (?,?,?,?,?,?)",
        (data["name"], data["watts"], data["cost_purchase"], data["useful_hours"],
         data["maintenance_pct"], data.get("grams_per_hour", 30)),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_printer(id, data):
    conn = get_conn()
    conn.execute(
        "UPDATE printers SET name=?, watts=?, cost_purchase=?, useful_hours=?, maintenance_pct=?, grams_per_hour=? WHERE id=?",
        (data["name"], data["watts"], data["cost_purchase"], data["useful_hours"],
         data["maintenance_pct"], data.get("grams_per_hour", 30), id),
    )
    conn.commit()
    conn.close()


def delete_printer(id):
    conn = get_conn()
    conn.execute("DELETE FROM printers WHERE id=?", (id,))
    conn.commit()
    conn.close()


# ===================== FILAMENTS =====================

def get_all_filaments():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM filaments ORDER BY material, color").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_filament(id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM filaments WHERE id=?", (id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_filament(data):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO filaments (material, brand, color, weight_total, weight_remaining, price_per_kg, notes) VALUES (?,?,?,?,?,?,?)",
        (data["material"], data["brand"], data["color"], data["weight_total"],
         data["weight_remaining"], data["price_per_kg"], data.get("notes", "")),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_filament(id, data):
    conn = get_conn()
    conn.execute(
        "UPDATE filaments SET material=?, brand=?, color=?, weight_total=?, weight_remaining=?, price_per_kg=?, notes=? WHERE id=?",
        (data["material"], data["brand"], data["color"], data["weight_total"],
         data["weight_remaining"], data["price_per_kg"], data.get("notes", ""), id),
    )
    conn.commit()
    conn.close()


def update_filament_price(id, price_per_kg):
    conn = get_conn()
    conn.execute("UPDATE filaments SET price_per_kg=? WHERE id=?", (price_per_kg, id))
    conn.commit()
    conn.close()


def delete_filament(id):
    conn = get_conn()
    conn.execute("DELETE FROM filaments WHERE id=?", (id,))
    conn.commit()
    conn.close()


def deduct_filament_weight(id, weight_g):
    conn = get_conn()
    conn.execute(
        "UPDATE filaments SET weight_remaining = MAX(0, weight_remaining - ?) WHERE id=?",
        (weight_g, id),
    )
    conn.commit()
    conn.close()


# ===================== CLIENTS =====================

def get_all_clients():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM clients ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_client(id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM clients WHERE id=?", (id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_client(data):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO clients (name, phone, email, address, notes, created_at) VALUES (?,?,?,?,?,?)",
        (data["name"], data.get("phone", ""), data.get("email", ""),
         data.get("address", ""), data.get("notes", ""), datetime.now().isoformat()),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_client(id, data):
    conn = get_conn()
    conn.execute(
        "UPDATE clients SET name=?, phone=?, email=?, address=?, notes=? WHERE id=?",
        (data["name"], data.get("phone", ""), data.get("email", ""),
         data.get("address", ""), data.get("notes", ""), id),
    )
    conn.commit()
    conn.close()


def delete_client(id):
    conn = get_conn()
    conn.execute("DELETE FROM clients WHERE id=?", (id,))
    conn.commit()
    conn.close()


# ===================== CONFIG =====================

def get_config():
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM app_config").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def set_config(data: dict):
    conn = get_conn()
    for k, v in data.items():
        conn.execute("INSERT OR REPLACE INTO app_config (key, value) VALUES (?,?)", (k, str(v)))
    conn.commit()
    conn.close()


# ===================== QUOTES =====================

def save_quote(client_name, printer_id, filament_id, quote_data):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO quotes (created_at, client_name, printer_id, filament_id, quote_data, approved) VALUES (?,?,?,?,?,0)",
        (datetime.now().isoformat(), client_name, printer_id, filament_id, json.dumps(quote_data)),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def get_quote(id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM quotes WHERE id=?", (id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_quotes(limit=100, search=""):
    conn = get_conn()
    if search:
        rows = conn.execute(
            "SELECT id, created_at, client_name, approved, quote_data FROM quotes WHERE client_name LIKE ? ORDER BY created_at DESC LIMIT ?",
            (f"%{search}%", limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, created_at, client_name, approved, quote_data FROM quotes ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        try:
            qd = json.loads(d["quote_data"])
            d["precio_directo"] = qd.get("precio_directo")
            d["precio_ml"]      = qd.get("precio_ml")
            d["c_riesgo"]       = qd.get("c_riesgo")
            d["printer_name"]   = qd.get("printer", {}).get("name", "")
            d["material"]       = qd.get("filament", {}).get("material", "")
            d["cantidad"]       = qd.get("inputs", {}).get("cantidad", 1)
        except Exception:
            pass
        del d["quote_data"]
        result.append(d)
    return result


def approve_quote(id):
    conn = get_conn()
    conn.execute("UPDATE quotes SET approved=1 WHERE id=?", (id,))
    conn.commit()
    conn.close()


def delete_quote(id):
    conn = get_conn()
    conn.execute("DELETE FROM quotes WHERE id=?", (id,))
    conn.commit()
    conn.close()


# ===================== MAINTENANCE LOG =====================

def get_maintenance_log(printer_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM maintenance_log WHERE printer_id=? ORDER BY date DESC",
        (printer_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_maintenance_entry(printer_id, date, description, printer_hours, entry_type):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO maintenance_log (printer_id, date, description, printer_hours, entry_type) VALUES (?,?,?,?,?)",
        (printer_id, date, description, printer_hours, entry_type),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def delete_maintenance_entry(log_id):
    conn = get_conn()
    conn.execute("DELETE FROM maintenance_log WHERE id=?", (log_id,))
    conn.commit()
    conn.close()


# ===================== WORK ORDERS (KANBAN) =====================

def get_all_orders():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM work_orders ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_order(id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM work_orders WHERE id=?", (id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_order(data):
    now = datetime.now().isoformat()
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        """INSERT INTO work_orders
           (quote_id, client_name, printer_name, material, color, weight, price_directo, price_ml, status, notes, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            data.get("quote_id"),
            data.get("client_name", ""),
            data.get("printer_name", ""),
            data.get("material", ""),
            data.get("color", ""),
            data.get("weight", 0),
            data.get("price_directo", 0),
            data.get("price_ml", 0),
            "pendiente",
            data.get("notes", ""),
            now,
            now,
        ),
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_order(id, fields: dict):
    now = datetime.now().isoformat()
    conn = get_conn()
    for k, v in fields.items():
        if k in ("status", "notes"):
            conn.execute(f"UPDATE work_orders SET {k}=?, updated_at=? WHERE id=?", (v, now, id))
    conn.commit()
    conn.close()


def delete_order(id):
    conn = get_conn()
    conn.execute("DELETE FROM work_orders WHERE id=?", (id,))
    conn.commit()
    conn.close()


# ===================== DASHBOARD STATS =====================

def get_dashboard_stats():
    conn = get_conn()
    now = datetime.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0).isoformat()

    total_quotes = conn.execute("SELECT COUNT(*) FROM quotes").fetchone()[0]
    quotes_mes   = conn.execute("SELECT COUNT(*) FROM quotes WHERE created_at >= ?", (month_start,)).fetchone()[0]
    orders_activas = conn.execute(
        "SELECT COUNT(*) FROM work_orders WHERE status != 'listo'"
    ).fetchone()[0]

    # Revenue estimate: sum of precio_directo from approved quotes this month
    rows = conn.execute(
        "SELECT quote_data FROM quotes WHERE approved=1 AND created_at >= ?", (month_start,)
    ).fetchall()
    ingresos_mes = 0.0
    for r in rows:
        try:
            qd = json.loads(r["quote_data"])
            ingresos_mes += float(qd.get("precio_directo") or 0)
        except Exception:
            pass

    # Low stock filaments (< 20% remaining)
    filaments_low = conn.execute(
        "SELECT COUNT(*) FROM filaments WHERE weight_total > 0 AND CAST(weight_remaining AS REAL)/weight_total < 0.2"
    ).fetchone()[0]

    # Recent 5 quotes
    recent_rows = conn.execute(
        "SELECT id, created_at, client_name, approved, quote_data FROM quotes ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    recent = []
    for r in recent_rows:
        d = dict(r)
        try:
            qd = json.loads(d["quote_data"])
            d["precio_directo"] = qd.get("precio_directo")
            d["material"]       = qd.get("filament", {}).get("material", "")
        except Exception:
            pass
        del d["quote_data"]
        recent.append(d)

    conn.close()
    return {
        "total_quotes":    total_quotes,
        "quotes_mes":      quotes_mes,
        "orders_activas":  orders_activas,
        "ingresos_mes":    round(ingresos_mes, 2),
        "filaments_low":   filaments_low,
        "recent_quotes":   recent,
    }
