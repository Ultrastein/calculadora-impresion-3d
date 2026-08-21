@echo off
title Fluidez3d
cd /d "%~dp0"

REM ── Verificar que Python este instalado ──────────────────────────────────
where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python en el sistema.
    echo Instalalo desde https://www.python.org/downloads/ y volve a intentar.
    echo IMPORTANTE: tildar "Add Python to PATH" durante la instalacion.
    pause
    exit /b 1
)

REM ── Instalar dependencias solo si faltan (la primera vez) ─────────────────
python -c "import fastapi, uvicorn, reportlab, multipart" 2>nul
if errorlevel 1 (
    echo Instalando dependencias por unica vez, esto puede tardar un momento...
    python -m pip install -r requirements.txt
)

REM ── Abrir el navegador cuando el servidor este listo y levantar la app ────
start "" cmd /c "timeout /t 3 >nul & start "" http://127.0.0.1:8001"
echo.
echo   Fluidez3d se esta abriendo en http://127.0.0.1:8001
echo   Para cerrar la app, cerra esta ventana.
echo.
python -m uvicorn main:app --host 127.0.0.1 --port 8001
