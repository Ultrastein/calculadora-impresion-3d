"""Punto de entrada de Fluidez3d como aplicación de escritorio.

Levanta el servidor FastAPI en un hilo interno y muestra la app en una ventana
nativa de Windows (pywebview). No abre consola ni navegador; al cerrar la
ventana, el programa termina.
"""

import os

# pythonnet (usado por pywebview para la ventana nativa en Windows) intenta
# por defecto el loader clásico de .NET Framework ("netfx"), pero el
# ensamblado que se empaqueta con la app es el de .NET moderno ("coreclr").
# Sin esto, PyInstaller tira "Failed to resolve Python.Runtime.Loader.Initialize"
# al arrancar. Tiene que fijarse ANTES de que webview importe pythonnet (import clr).
os.environ.setdefault("PYTHONNET_RUNTIME", "coreclr")

import socket
import threading
import time

import uvicorn
import webview

from paths import ensure_data_dir


def _find_free_port() -> int:
    """Devuelve un puerto TCP libre en localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_until_up(port: int, timeout: float = 30.0) -> None:
    """Espera a que el servidor acepte conexiones antes de mostrar la ventana."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.15)


def _run_server(port: int) -> None:
    # Importar acá evita cargar FastAPI hasta que arranca el hilo del servidor.
    from main import app
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def main() -> None:
    ensure_data_dir()
    port = _find_free_port()

    server = threading.Thread(target=_run_server, args=(port,), daemon=True)
    server.start()

    _wait_until_up(port)

    webview.create_window(
        "Fluidez3d",
        f"http://127.0.0.1:{port}",
        width=1280,
        height=860,
        min_size=(900, 600),
    )
    webview.start()


if __name__ == "__main__":
    main()
