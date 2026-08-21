"""Rutas de la aplicación.

Decide dónde viven los archivos según el modo de ejecución:

- Desarrollo (``python main.py``): todo en la carpeta del proyecto, igual que siempre.
- Empaquetado como .exe (PyInstaller): los recursos de solo lectura salen del
  bundle temporal, y los datos que se escriben (base de datos, logo) van a una
  carpeta personal y estable en ``%LOCALAPPDATA%\\Fluidez3d``.
"""

import os
import sys
import shutil

APP_NAME = "Fluidez3d"


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


# ── Recursos de solo lectura (index.html, semillas) ──────────────────────────
if _is_frozen():
    # PyInstaller extrae los datos empaquetados a esta carpeta temporal.
    RESOURCE_DIR = sys._MEIPASS  # type: ignore[attr-defined]
else:
    RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))


# ── Carpeta de datos escribible ──────────────────────────────────────────────
if _is_frozen():
    _base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    DATA_DIR = os.path.join(_base, APP_NAME)
else:
    # En desarrollo mantenemos el comportamiento actual: todo en el proyecto.
    DATA_DIR = os.path.dirname(os.path.abspath(__file__))

STATIC_DIR = os.path.join(DATA_DIR, "static")
DB_PATH = os.path.join(DATA_DIR, "printgest.db")


def resource_path(*parts: str) -> str:
    """Ruta a un recurso empaquetado (de solo lectura)."""
    return os.path.join(RESOURCE_DIR, *parts)


def ensure_data_dir() -> None:
    """Crea la carpeta de datos y, solo en el primer arranque, copia las semillas.

    Nunca sobrescribe datos que ya existan: es seguro llamarla siempre.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(STATIC_DIR, exist_ok=True)

    # Semilla de la base de datos (conserva los datos reales existentes).
    if not os.path.exists(DB_PATH):
        seed_db = resource_path("printgest.db")
        if os.path.exists(seed_db) and os.path.abspath(seed_db) != os.path.abspath(DB_PATH):
            shutil.copy2(seed_db, DB_PATH)

    # Semilla del logo para los PDF.
    dest_logo = os.path.join(STATIC_DIR, "logo.png")
    if not os.path.exists(dest_logo):
        seed_logo = resource_path("static", "logo.png")
        if os.path.exists(seed_logo) and os.path.abspath(seed_logo) != os.path.abspath(dest_logo):
            shutil.copy2(seed_logo, dest_logo)
