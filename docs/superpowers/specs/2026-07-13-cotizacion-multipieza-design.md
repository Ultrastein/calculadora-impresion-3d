# Cotización multi-pieza — Diseño

**Fecha:** 2026-07-13
**Estado:** Aprobado (Enfoque A)

## Objetivo

Permitir que una cotización incluya **varias piezas distintas**, cada una con su
propio filamento, gramos, tiempo y **cantidad**. El total combina todas las piezas
y se muestra un desglose por pieza en pantalla y en el PDF.

Hoy la cotización maneja **una sola pieza** (horas/minutos/gramos/cantidad) más
insumos globales, y todo se multiplica por la cantidad.

## Decisiones (confirmadas en brainstorming)

| Tema | Decisión |
|------|----------|
| Alcance | Varias piezas distintas en una misma cotización; el total suma todas. |
| Filamento | **Por pieza** (cada pieza elige su filamento y su $/kg). |
| Multiplicador de ganancia | **Uno solo** para toda la cotización. |
| Insumos / accesorios | **Globales** para la cotización (una sola lista). |
| Insumos y cantidad | Los insumos (+30%) se suman **una sola vez** al total (ya no ×cantidad). Cada ítem de insumo mantiene su propia cantidad. |
| Compatibilidad | Cotizaciones guardadas antiguas (una pieza) deben seguir funcionando. |

### Compartido vs. por pieza

- **Compartido (una vez por cotización):** impresora / consumo (W), precio kWh,
  vida útil de la máquina, costo de repuestos, margen de error (%), multiplicador,
  insumos/accesorios, IVA.
- **Por pieza:** nombre, filamento (`filament_id`) + precio $/kg, gramos, horas,
  minutos, cantidad.

## Modelo de cálculo

Para cada pieza *i*:

```
tiempo_i    = horas_i + minutos_i / 60
material_i  = (gramos_i / 1000) * precio_filamento_i
luz_i       = tiempo_i * (consumo_w / 1000) * precio_kwh      # consumo_w compartido
desgaste_i  = (costo_repuestos / vida_util) * tiempo_i        # compartido
error_i     = (margen_error_pct / 100) * (material_i + luz_i + desgaste_i)
costo_i     = material_i + luz_i + desgaste_i + error_i       # costo unitario de la pieza
costo_lote_i = costo_i * cantidad_i
```

Agregados de la cotización:

```
costo_total   = Σ costo_lote_i
material_total = Σ (material_i * cantidad_i)   # idem luz, desgaste, error para el gráfico
insumos_base  = insumos_extra + Σ (item.qty * item.price)
insumos_30    = insumos_base * 1.30            # se suma UNA sola vez

total_cobrar  = costo_total * multiplicador        + insumos_30
precio_ml     = costo_total * (multiplicador + 0.8) + insumos_30
```

Los escenarios (×3/×4/×5) y el IVA se calculan igual que hoy pero sobre
`costo_total` combinado.

## Componentes

### 1. Backend — `main.py`

- Nuevo modelo `PieceItem`:
  `nombre: str = ""`, `filament_id: int = 0`, `precio_filamento: float = 0`,
  `horas: float = 0`, `minutos: float = 0`, `gramos: float = 0`, `cantidad: int = 1`.
- `QuoteRequest` gana `piezas: list[PieceItem] = []`.
- **Normalización compatible:** al inicio de `calculate_quote`, si `req.piezas`
  está vacío, se construye una lista de una pieza a partir de los campos legacy
  (`gramos`, `horas`, `minutos`, `cantidad`, `precio_filamento`, `filament_id`).
  Así, tanto el frontend nuevo como cualquier request viejo funcionan.
- El motor recorre `piezas`, calcula cada una, suma agregados y arma
  `piezas_desglose` (lista con: nombre, material/color, gramos, cantidad,
  costo unitario, subtotal de costo, y datos de filamento para el descuento de stock).
- La respuesta mantiene **todas las claves actuales** (`total_cobrar`,
  `precio_ml`, `costs`, `precio_directo`, `ganancia_*`, `escenarios`, etc.) para no
  romper PDF / dashboard / historial / órdenes, y **agrega** `piezas_desglose`.

### 2. Frontend — `index.html`

- Se reemplaza la tarjeta "⚙️ Pieza" por una **lista dinámica de piezas** (patrón
  igual al de `extraItems`): estado `piezas = [...]`, funciones
  `addPieza / removePieza / updatePieza / renderPiezas`.
- Cada fila: nombre, filamento (dropdown que autocompleta $/kg como hoy), gramos,
  horas, minutos, cantidad, botón eliminar. Siempre hay al menos una pieza.
- `calcErexit()` (vista rápida) y `calcular()` recorren `piezas` y envían el array
  `piezas` en el body.
- Resultados: nueva **tabla "Desglose por pieza"** (pieza · material · cantidad ·
  gramos · costo unit · subtotal). Se mantienen el gráfico de distribución de
  costos y el detalle financiero con los totales combinados.
- `aprobarCotizacion`, `exportarPDF` y `compartirWhatsApp` se adaptan a leer del
  desglose (gramos totales = Σ gramos_i × cantidad_i; material a mostrar = el de la
  primera pieza o "Varios").

### 3. PDF — `pdf_gen.py`

- La tabla de ítems (sección 3) pasa de **1 fila fija** a **una fila por pieza**,
  usando `data["piezas_desglose"]` cuando existe. Columnas actuales
  (# · Descripción · Precio · Cantidad · Total). La descripción de cada fila
  muestra nombre + material/color de esa pieza.
- **Fallback:** si no viene `piezas_desglose` (PDF de cotización vieja), se usa la
  fila única actual. Sin regresión.
- Precio por fila: se prorratea el `precio_final` (con descuento) proporcional al
  costo de cada pieza, para que la suma de las filas cuadre con el subtotal.
- Totales, IVA, descuento y desglose interno del vendedor: sin cambios.

### 4. Aprobar / stock — `main.py` + `index.html`

- Se descuenta de **cada bobina** los `gramos_i × cantidad_i` de su pieza.
- `ApproveRequest` acepta una lista de descuentos
  (`deductions: list[{filament_id, weight}]`), manteniendo compatibilidad con el
  campo simple actual. El backend recorre y descuenta cada uno.

### 5. Encabezado — versión + ayuda (`index.html`)

Además de la multi-pieza, se agregan al extremo derecho de la barra de navegación
(`<nav>`) dos elementos, empujados a la derecha con `margin-left:auto`:

- **Badge de versión:** texto estático `v2.1.0`. La versión la mantiene el
  desarrollador en el código (constante en el HTML) y se bumpea con cada cambio.
  Se sincroniza con `app = FastAPI(version=...)` en `main.py` (pasa de 2.0.0 a 2.1.0).
- **Botón "❓ Cómo funciona"** que abre un **panel desplegable** (dropdown anclado
  al botón, `position:absolute`, con scroll interno). Contiene una **guía de toda
  la app**, con una sección corta por cada pantalla:
  Dashboard, Cotizador (incluye la nueva cotización por varias piezas),
  Mis Impresoras, Inventario, Clientes, Historial, Órdenes y Configuración.
  Se cierra al hacer clic afuera o de nuevo en el botón.

Es puramente frontend (HTML/CSS/JS en `index.html`), sin backend ni base de datos.

## Manejo de errores / bordes

- Validación: al menos una pieza con gramos > 0 u horas > 0 (igual criterio que hoy).
- Piezas sin filamento seleccionado: se permiten (no se descuenta stock de esa pieza).
- `vida_util` = 0 → se fuerza a 1 (como hoy).
- Cantidades y gramos negativos → se clampan a 0 / mínimo 1 en cantidad.

## Testing / verificación

- Cálculo backend: una cotización de 2–3 piezas con distintos filamentos; verificar
  que `total_cobrar` = Σ(costo_lote × mult) + insumos_30 y que los agregados del
  gráfico cuadran.
- Compatibilidad: request sin `piezas` (formato viejo) devuelve lo mismo que antes.
- PDF: se genera con varias filas y los subtotales suman el total.
- Aprobar: descuenta de cada bobina la cantidad correcta.
- Verificación en navegador (preview) del flujo completo: agregar piezas, calcular,
  ver desglose, exportar PDF.

## Fuera de alcance (YAGNI)

- Impresora distinta por pieza (se mantiene una sola impresora/consumo).
- Multiplicador o insumos por pieza.
- Reordenar piezas por drag & drop.
