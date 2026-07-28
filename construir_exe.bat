@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Construir Fluidez3d.exe

echo ============================================================
echo    Construyendo el programa Fluidez3d
echo ============================================================
echo.

REM --- Verificar Python ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro "python". Instala Python 3 desde https://www.python.org
    pause
    exit /b 1
)

echo [1/3] Instalando dependencias (puede tardar la primera vez)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pywebview pyinstaller
if errorlevel 1 (
    echo [ERROR] Fallo la instalacion de dependencias.
    pause
    exit /b 1
)

echo.
echo [2/3] Empaquetando el programa (esto puede tardar varios minutos)...
python -m PyInstaller --noconfirm --clean --windowed --name Fluidez3d ^
  --add-data "index.html;." ^
  --add-data "printgest.db;." ^
  --add-data "static;static" ^
  --collect-all uvicorn ^
  --collect-all pywebview ^
  --collect-all reportlab ^
  desktop.py
if errorlevel 1 (
    echo [ERROR] Fallo el empaquetado.
    pause
    exit /b 1
)

echo.
echo [3/3] Creando acceso directo en el Escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acceso_directo.ps1"

echo.
echo ============================================================
echo    LISTO!
echo.
echo    El programa quedo en:  dist\Fluidez3d\Fluidez3d.exe
echo    Y tenes un acceso directo "Fluidez3d" en el Escritorio.
echo ============================================================
echo.
pause
