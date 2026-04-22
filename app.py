import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Calculadora 3D Argentina (Marzo 2026)", layout="wide", page_icon="🖨️")

st.title("🖨️ Calculadora Integral de Costos y Precios para Impresión 3D")
st.markdown("Basada en la estructura de costos directos, amortización técnica, carga impositiva y la dinámica del comercio electrónico para FDM/SLA en Argentina (Actualización: Marzo 2026).")

# ================================
# BARRA LATERAL - ENTRADAS
# ================================
st.sidebar.header("⚙️ Parámetros de Entrada")

# 1. Material
with st.sidebar.expander("1. Materiales", expanded=True):
    w_modelo = st.number_input("Peso del modelo (g)", min_value=0.0, value=100.0, step=5.0)
    w_soporte = st.number_input("Peso de soportes (g)", min_value=0.0, value=20.0, step=5.0)
    p_kg = st.number_input("Precio del kg de material ($)", min_value=0.0, value=18000.0, step=500.0)
    phi_pct = st.slider("Desperdicio operativo (%)", 0.0, 30.0, 10.0, step=1.0)
    phi = phi_pct / 100.0

# 2. Energía
with st.sidebar.expander("2. Energía", expanded=False):
    t_h = st.number_input("Tiempo de impresión (horas)", min_value=0.0, value=10.0, step=0.5)
    w_prom = st.number_input("Consumo eléctrico promedio (Watts)", min_value=0.0, value=150.0, step=10.0)
    p_kwh = st.number_input("Costo del kWh ($)", min_value=0.0, value=102.48, step=5.0)

# 3. Mano de Obra
with st.sidebar.expander("3. Mano de Obra", expanded=False):
    t_setup = st.number_input("Tiempo de Setup/Slicer (horas)", min_value=0.0, value=0.5, step=0.1)
    t_post = st.number_input("Tiempo de Postprocesado (horas)", min_value=0.0, value=0.5, step=0.1)
    s_hora = st.number_input("Tarifa hora técnica ($)", min_value=0.0, value=7000.0, step=500.0)

# 4. Amortización
with st.sidebar.expander("4. Amortización de Equipos", expanded=False):
    v_rep = st.number_input("Valor de reposición máquina ($)", min_value=0.0, value=1350000.0, step=50000.0)
    h_vida = st.number_input("Vida útil estimada (horas)", min_value=1, value=10000, step=1000)

# 5. Riesgo y Comercio
with st.sidebar.expander("5. Comercialización y Riesgo", expanded=True):
    # Monotributo
    st.markdown("**Impuestos: Monotributo**")
    monotributo_cat = st.selectbox("Categoría Mensual (Marzo 2026)", 
                                   ["Exento / Otro", "A - $42.386", "B - $48.250", "C - $55.227", "D - $70.661"])
    cat_valores = {"Exento / Otro": 0, "A - $42.386": 42386, "B - $48.250": 48250, "C - $55.227": 55227, "D - $70.661": 70661}
    cuota_mensual = cat_valores[monotributo_cat]
    horas_mensuales = st.number_input("Horas de impresión mensuales en el taller", min_value=1, value=150)
    
    st.markdown("---")
    # Logística y Extras
    c_pack = st.number_input("Costo de embalaje/logística ($)", min_value=0.0, value=1200.0, step=100.0)
    c_extra = st.number_input("Costos fijos extra / Otros ($)", min_value=0.0, value=0.0, step=100.0)
    
    st.markdown("**Ítems Extra / Accesorios (Llaveros, etc.)**")
    if "df_extras" not in st.session_state:
        st.session_state.df_extras = pd.DataFrame([{"Ítem": "", "Cant": 1, "Precio U": 0.0}])
    df_extras = st.data_editor(st.session_state.df_extras, num_rows="dynamic", hide_index=True)
    sub_items = sum(float(row["Cant"] or 0) * float(row["Precio U"] or 0) for _, row in df_extras.iterrows() if str(row["Ítem"]).strip() != "")
    c_extra += sub_items
    
    # Riesgo
    falla_pct = st.slider("Tasa de fallos esperada (Yield Factor %)", 0.0, 50.0, 10.0, step=1.0)
    falla = falla_pct / 100.0
    
    st.markdown("---")
    # Márgenes y Plataformas
    st.markdown("**Comercialización Digital**")
    comision_ml_pct = st.slider("Comisión Mercado Libre (%)", 0.0, 40.0, 13.5, step=0.1)
    comision_ml = comision_ml_pct / 100.0
    iibb_pct = st.slider("Retención IIBB (%)", 0.0, 10.0, 3.0, step=0.1)
    iibb = iibb_pct / 100.0
    
    st.markdown("---")
    st.markdown("**Estrategia de Precios**")
    tipo_margen = st.radio("Cálculo de Margen", ["Sobre Costo (Mark-up)", "Sobre Precio (Margen Bruto)"])
    margen_base_pct = st.number_input("Margen Seleccionado (%)", min_value=0.0, max_value=500.0, value=100.0, step=5.0)
    margen_base = margen_base_pct / 100.0

# ================================
# MOTOR DE CÁLCULO
# ================================
# 1. Producción Pura
c_mat = ((w_modelo + w_soporte) / 1000) * p_kg * (1 + phi)
c_elec = t_h * (w_prom / 1000) * p_kwh
c_mano_obra = (t_setup + t_post) * s_hora

# 2. Amortización y Mantenimiento (1.05 = incluye 5% anual est. mant preventivo o desgaste)
d_hora = (v_rep * 1.05) / h_vida
c_dep = d_hora * t_h

# 3. Impuestos Fijos y Embalaje
c_monotributo = (cuota_mensual / horas_mensuales) * t_h if horas_mensuales > 0 else 0
c_pack_total = c_pack

# Costo Base sin riesgo
c_base = c_mat + c_elec + c_mano_obra + c_dep + c_monotributo + c_pack_total + c_extra

# Costo Real / Operativo con Contingencia (Mermas)
c_riesgo = c_base / (1 - falla) if falla < 1 else c_base

# Funciones de Precios
def calcular_precio_directo(costo, marg, tipo):
    if tipo == "Sobre Costo (Mark-up)":
        return costo * (1 + marg)
    else:
        if marg >= 1.0:
            return float('inf') # Inválido
        return costo / (1 - marg)

def calcular_precio_mercado_libre(costo, marg, comib, r_iibb, tipo):
    if tipo == "Sobre Costo (Mark-up)":
        denominador = 1 - comib - r_iibb
        if denominador <= 0: return float('inf')
        target = costo * (1 + marg)
    else:
        denominador = 1 - comib - r_iibb - marg
        if denominador <= 0: return float('inf')
        target = costo
        
    # Validamos las 4 escalas de Cargos Fijos ML (Marzo 2026)
    p_0 = target / denominador
    p_1 = (target + 1115) / denominador
    p_2 = (target + 2300) / denominador
    p_3 = (target + 2810) / denominador

    if p_1 <= 15000: return p_1
    if 15000 < p_2 <= 25000: return p_2
    if 25000 < p_3 <= 33000: return p_3
    if p_0 > 33000: return p_0
    
    # Fallback logico
    return max([p_0, p_1, p_2, p_3])

precio_sugerido_directo = calcular_precio_directo(c_riesgo, margen_base, tipo_margen)
precio_sugerido_ml = calcular_precio_mercado_libre(c_riesgo, margen_base, comision_ml, iibb, tipo_margen)


# ================================
# INTERFAZ DE SALIDA (DASHBOARD)
# ================================

col1, col2, col3 = st.columns(3)
col1.metric("Costo Real (con riesgo) 📉", f"${c_riesgo:,.2f}")
if precio_sugerido_directo != float('inf'):
    col2.metric("Venta Directa Sugerida 💸", f"${precio_sugerido_directo:,.2f}")
else:
    col2.metric("Venta Directa Sugerida 💸", "Error en Margen")

if precio_sugerido_ml != float('inf'):
    col3.metric("Venta Mercado Libre 🛒", f"${precio_sugerido_ml:,.2f}")
else:
    col3.metric("Venta Mercado Libre 🛒", "Comisión excedida")

st.markdown("---")

# MOSTRAR GANANCIA DEL MARGEN SELECCIONADO
col_gan1, col_gan2 = st.columns(2)
gan_dir = (precio_sugerido_directo - c_riesgo) if precio_sugerido_directo != float('inf') else 0

gan_ml = 0
if precio_sugerido_ml != float('inf'):
    cf_ml_actual = 0
    if precio_sugerido_ml <= 15000: cf_ml_actual = 1115
    elif precio_sugerido_ml <= 25000: cf_ml_actual = 2300
    elif precio_sugerido_ml <= 33000: cf_ml_actual = 2810
    gan_ml = precio_sugerido_ml - (precio_sugerido_ml * comision_ml) - (precio_sugerido_ml * iibb) - cf_ml_actual - c_riesgo

col_gan1.metric("Ganancia Neta (Directa) 💵", f"${gan_dir:,.2f}")
col_gan2.metric("Ganancia Neta (M.Libre) 🐅", f"${gan_ml:,.2f}")

st.markdown("---")

row1_col1, row1_col2 = st.columns([1, 1])

with row1_col1:
    st.subheader("Desglose de Costos Base de Producción")
    
    costos_df = pd.DataFrame({
        "Componente": ["Material (incl. purgas/soportes)", "Energía", "Mano de Obra", "Amortización", "Impuestos (Monotributo)", "Embalaje logístico", "Extras"],
        "Costo ($)": [c_mat, c_elec, c_mano_obra, c_dep, c_monotributo, c_pack_total, c_extra]
    })
    
    # Gráfico de Torta
    fig = px.pie(costos_df, values='Costo ($)', names='Componente', 
                 hole=0.4, color_discrete_sequence=px.colors.sequential.RdBu)
    fig.update_traces(textposition='inside', textinfo='percent+label')
    st.plotly_chart(fig, use_container_width=True)

with row1_col2:
    st.subheader("Detalle Financiero")
    st.dataframe(costos_df.style.format({"Costo ($)": "${:,.2f}"}), use_container_width=True)
    st.markdown(f"**Subtotal Base:** \${c_base:,.2f}")
    st.markdown(f"**Costo Asignado por Contingencia (Fallos {falla_pct}%):** \${c_riesgo - c_base:,.2f}")
    st.markdown(f"**Costo Real Operacional:** \${c_riesgo:,.2f}")
    st.info(f"💡 El costo operativo de esta pieza es **${c_riesgo / t_h if t_h > 0 else 0:,.2f}** por hora de impresión efectiva.")

st.markdown("---")
st.subheader("📊 Tabla de Escenarios: Variación de Márgenes")

escenarios_margen = [0.20, 0.50, 1.00, 1.50, 2.00] # 20%, 50%, 100%, 150%, 200%
data_escenarios = []

for m in escenarios_margen:
    p_dir = calcular_precio_directo(c_riesgo, m, tipo_margen)
    p_ml = calcular_precio_mercado_libre(c_riesgo, m, comision_ml, iibb, tipo_margen)
    
    # Calcula el costo fijo de ML aproximado
    if p_ml != float('inf'):
        if p_ml <= 15000: cf_ml = 1115
        elif p_ml <= 25000: cf_ml = 2300
        elif p_ml <= 33000: cf_ml = 2810
        else: cf_ml = 0
        liquido_ml = p_ml - (p_ml * comision_ml) - cf_ml - (p_ml * iibb)
    else:
        cf_ml = 0
        liquido_ml = 0
        
    data_escenarios.append({
        "Margen (%)": f"{m * 100:.0f}%",
        "Venta Directa ($)": p_dir if p_dir != float('inf') else 0.0,
        "Venta M.Libre ($)": p_ml if p_ml != float('inf') else 0.0,
        "Cargo Fijo ML ($)": cf_ml,
        "Comisiones/Impuestos ML ($)": (p_ml * comision_ml) + (p_ml * iibb) if p_ml != float('inf') else 0.0,
        "Neto Recibido ML ($)": liquido_ml,
        # Rentabilidad neta en pesos (por encima del costo operativo)
        "Ganancia Pura ML ($)": liquido_ml - c_riesgo
    })

sc_df = pd.DataFrame(data_escenarios)

# Aplicar estilos
st.dataframe(
    sc_df.style.format({
        "Venta Directa ($)": "${:,.2f}",
        "Venta M.Libre ($)": "${:,.2f}",
        "Cargo Fijo ML ($)": "${:,.2f}",
        "Comisiones/Impuestos ML ($)": "${:,.2f}",
        "Neto Recibido ML ($)": "${:,.2f}",
        "Ganancia Pura ML ($)": "${:,.2f}"
    }).applymap(lambda x: 'color: green' if x > 0 else 'color: red', subset=['Ganancia Pura ML ($)']),
    use_container_width=True
)

st.caption("Nota: La tabla asume la misma tarifa de retenciones y contingencia de riesgos para todos los escenarios.")
