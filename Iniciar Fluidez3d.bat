@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Fluidez3d - Servidor (NO CERRAR)

echo ============================================================
echo    FLUIDEZ3D - Calculadora de Impresion 3D
echo ============================================================
echo.
echo  Iniciando el servidor...
echo  El navegador se abrira solo en unos segundos.
echo.
echo  *** NO CIERRES ESTA VENTANA mientras uses la app ***
echo  (Para cerrar la app: cerra esta ventana o presiona Ctrl+C)
echo.

REM --- Verificar que Python este instalado ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro "python" en el sistema.
    echo Instala Python 3 desde https://www.python.org y volve a intentar.
    echo.
    pause
    exit /b 1
)

REM --- Abrir el navegador a los 3 segundos, sin bloquear el servidor ---
REM (usa un navegador real: Firefox/Chrome/Edge, por si el navegador por defecto falla)
start "" /b powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0abrir_app.ps1"

REM --- Arrancar el servidor (esto deja la ventana ocupada a proposito) ---
python -m uvicorn main:app --host 127.0.0.1 --port 8000

echo.
echo El servidor se detuvo.
pause
