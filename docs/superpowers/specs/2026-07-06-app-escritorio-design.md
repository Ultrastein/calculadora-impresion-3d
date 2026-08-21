# Fluidez3d como aplicación de escritorio

**Fecha:** 2026-07-06
**Objetivo:** Convertir la app web (FastAPI + SQLite servida en el navegador) en un
programa de escritorio de Windows: un `.exe` con ventana propia, sin consola ni
navegador, que se abre con doble clic y conserva los datos actuales.

## Problema

Hoy la app se usa ejecutando `Iniciar Fluidez3d.bat`, que:
- Deja abierta una ventana de consola que **no** se puede cerrar mientras se usa.
- Abre la app en el navegador por separado.
- Requiere tener Python instalado y en el PATH.

El dueño (no técnico) quiere "un programa en la computadora": un ícono, doble clic,
ventana propia.

## Solución elegida

Envolver la app FastAPI en una **ventana nativa** con `pywebview` y empaquetarla
con **PyInstaller** (modo carpeta / onedir) en `Fluidez3d.exe`, más un acceso
directo en el Escritorio.

### Componentes

1. **`paths.py`** (nuevo) — Centraliza las rutas y decide dónde viven los archivos
   según si corre como script (desarrollo) o como `.exe` (frozen):
   - `RESOURCE_DIR`: recursos de solo lectura (`index.html`, semillas). Es
     `sys._MEIPASS` cuando está empaquetado, o la carpeta del proyecto en desarrollo.
   - `DATA_DIR`: carpeta de datos escribible por usuario.
     - Empaquetado: `%LOCALAPPDATA%\Fluidez3d`
     - Desarrollo: la carpeta del proyecto (comportamiento actual, sin cambios).
   - `DB_PATH = DATA_DIR/printgest.db`, `STATIC_DIR = DATA_DIR/static`.
   - `resource_path(*parts)`: resuelve rutas dentro de `RESOURCE_DIR`.
   - `ensure_data_dir()`: crea `DATA_DIR`/`STATIC_DIR` y, **solo en el primer arranque**,
     copia la base y el logo semilla (los datos reales actuales) a `DATA_DIR`.
     Nunca sobrescribe datos existentes.

2. **`desktop.py`** (nuevo) — Punto de entrada del programa:
   - Levanta uvicorn/FastAPI en un hilo *daemon* en `127.0.0.1` con puerto libre.
   - Espera a que el servidor responda.
   - Abre una ventana `pywebview` titulada "Fluidez3d" apuntando a la URL local.
   - Al cerrar la ventana, termina todo (el hilo es daemon).

3. **Retoques mínimos** en archivos existentes (comportamiento en desarrollo idéntico):
   - `database.py`: `DB_PATH` desde `paths`.
   - `main.py`: `STATIC_DIR`, `index.html` y semilla vía `paths`; llama a
     `ensure_data_dir()` antes de `db.init_db()`.
   - `pdf_gen.py`: `LOGO_PATH` desde `paths.STATIC_DIR`.

4. **`construir_exe.bat`** (nuevo) — Se ejecuta una sola vez para generar el programa:
   instala `pywebview` + `pyinstaller`, empaqueta (incluyendo `index.html`, la base
   actual como semilla y el logo), y crea el acceso directo en el Escritorio.

### Persistencia de datos (crítico)

En un `.exe` de PyInstaller los archivos internos son de solo lectura y se
extraen a un temporal que se borra en cada arranque. Por eso la base y el logo
viven en `%LOCALAPPDATA%\Fluidez3d`. En el primer arranque se copia la
`printgest.db` actual (con impresoras, filamentos y cotizaciones reales) para no
perder nada; luego todo se guarda ahí y sobrevive a actualizaciones del programa.

## Fuera de alcance (YAGNI)

- Instalador (.msi/setup). Con la carpeta `dist\Fluidez3d` + acceso directo alcanza.
- Auto-actualización.
- Firma de código.

## Verificación

- La app sigue funcionando en modo desarrollo (`python main.py`) sin cambios de
  comportamiento.
- El build de PyInstaller genera `dist\Fluidez3d\Fluidez3d.exe`.
- Al abrir el `.exe`, la ventana carga la app y los datos actuales están presentes.
