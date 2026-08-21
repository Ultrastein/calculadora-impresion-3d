"""Punto de entrada de Fluidez3d como aplicación de escritorio.

Levanta el servidor FastAPI en un hilo interno y muestra la app en una ventana
nativa de Windows (pywebview). Si la máquina no tiene instalado un runtime de
.NET moderno (pywebview/pythonnet lo necesitan para la ventana nativa), cae
automáticamente a abrir la app en el navegador predeterminado, sin romper.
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


def _run_in_browser_fallback(url: str) -> None:
    """Camino de respaldo cuando no hay ventana nativa disponible.

    No depende de .NET/pythonnet: abre la app en el navegador predeterminado
    (webbrowser es stdlib) y mantiene el proceso vivo con un cuadro de diálogo
    nativo de Windows (ctypes + user32, siempre disponible) que el usuario
    cierra para salir de la app.
    """
    import ctypes
    import webbrowser

    webbrowser.open(url)
    MB_ICONINFORMATION = 0x40
    ctypes.windll.user32.MessageBoxW(
        0,
        "Fluidez3d se abrió en tu navegador.\n\n"
        "Dejá esta ventana abierta mientras usás la app.\n"
        "Cerrala (o hacé click en Aceptar) para salir de Fluidez3d.",
        "Fluidez3d",
        MB_ICONINFORMATION,
    )


def main() -> None:
    ensure_data_dir()
    port = _find_free_port()

    server = threading.Thread(target=_run_server, args=(port,), daemon=True)
    server.start()

    _wait_until_up(port)
    url = f"http://127.0.0.1:{port}"

    try:
        webview.create_window(
            "Fluidez3d",
            url,
            width=1280,
            height=860,
            min_size=(900, 600),
        )
        webview.start()
    except Exception:
        # No hay runtime de .NET compatible en esta máquina para la ventana
        # nativa (pythonnet/pywebview). En vez de crashear, seguimos andando
        # abriendo la app en el navegador.
        _run_in_browser_fallback(url)


if __name__ == "__main__":
    main()
