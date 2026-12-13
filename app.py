import streamlit as st
import pandas as pd
import altair as alt

st.set_page_config(
    page_title="Inventario Ropa Orgánica",
    layout="wide",
    initial_sidebar_state="expanded"
)


def calcular_metricas_inventario(df_base: pd.DataFrame) -> pd.DataFrame:
    df = df_base.copy()

    df["categoria"] = df["categoria"].astype(str).str.strip().str.title()
    df["color"] = df["color"].astype(str).str.strip().str.title()
    df["producto"] = df["producto"].astype(str).str.strip()

    df["stock_actual"] = pd.to_numeric(df["stock_actual"], errors="coerce").fillna(0).astype(int)
    df["stock_minimo"] = pd.to_numeric(df["stock_minimo"], errors="coerce").fillna(0).astype(int)
    df["costo_unitario"] = pd.to_numeric(df["costo_unitario"], errors="coerce").fillna(0).astype(int)
    df["precio_venta"] = pd.to_numeric(df["precio_venta"], errors="coerce").fillna(0).astype(int)
    df["ultima_reposicion"] = df["ultima_reposicion"].fillna("Sin registro").astype(str)

    df["valor_costo_total"] = df["stock_actual"] * df["costo_unitario"]
    df["margen_unitario"] = df["precio_venta"] - df["costo_unitario"]
    df["estado"] = df.apply(
        lambda fila: "Crítico" if fila["stock_actual"] <= fila["stock_minimo"] else "Normal",
        axis=1
    )
    df["sugerencia_compra"] = df.apply(
        lambda fila: max(0, (fila["stock_minimo"] * 2) - fila["stock_actual"]) if fila["estado"] == "Crítico" else 0,
        axis=1
    )
    return df


@st.cache_data
def leer_csv_inicial(ruta_csv) -> pd.DataFrame:
    return pd.read_csv(ruta_csv)


st.sidebar.header("Origen de Datos")
archivo_subido = st.sidebar.file_uploader("Cargar CSV inicial (opcional)", type=["csv"])

try:
    origen_actual = archivo_subido.name if archivo_subido is not None else "inventario_ropa_organica.csv"
    if "origen_datos" not in st.session_state or st.session_state["origen_datos"] != origen_actual:
        raw_df = leer_csv_inicial(archivo_subido) if archivo_subido is not None else leer_csv_inicial("inventario_ropa_organica.csv")
        st.session_state["inventario_df"] = calcular_metricas_inventario(raw_df)
        st.session_state["origen_datos"] = origen_actual
except FileNotFoundError:
    st.error("No se encontró el archivo 'inventario_ropa_organica.csv' en el repositorio.")
    st.stop()

if "inventario_df" not in st.session_state:
    st.session_state["inventario_df"] = calcular_metricas_inventario(leer_csv_inicial("inventario_ropa_organica.csv"))

df = st.session_state["inventario_df"]

st.title("Control de Inventario · Emprendimiento de Ropa Orgánica")
st.markdown("Panel interactivo para monitorear stock, sumar ingresos de mercadería y generar órdenes de reposición.")

with st.expander("Agregar stock a un producto existente", expanded=True):
    opciones_sku = [
        f"{row['sku']} · {row['producto']} ({row['color']}, Talla {row['talla']}) — Stock: {row['stock_actual']}"
        for _, row in df.iterrows()
    ]
    seleccion_etiqueta = st.selectbox("Selecciona el producto", opciones_sku)
    indice_sku = opciones_sku.index(seleccion_etiqueta)

    col_cant, col_fecha, col_btn = st.columns([2, 2, 2])
    with col_cant:
        unidades_a_sumar = st.number_input("Unidades a agregar", min_value=1, max_value=500, value=5, step=1)
    with col_fecha:
        fecha_ingreso = st.text_input("Fecha de reposición", value="2026-12-13")
    with col_btn:
        st.write("")
        st.write("")
        if st.button("Sumar al stock", type="primary", use_container_width=True):
            idx_real = df.index[indice_sku]
            df.loc[idx_real, "stock_actual"] = int(df.loc[idx_real, "stock_actual"]) + int(unidades_a_sumar)
            df.loc[idx_real, "ultima_reposicion"] = fecha_ingreso.strip() or "2026-12-13"
            st.session_state["inventario_df"] = calcular_metricas_inventario(df)
            st.success(f"Se agregaron {unidades_a_sumar} unidades a {df.loc[idx_real, 'sku']}.")
            st.rerun()

st.sidebar.header("Filtros de Búsqueda")

categorias = ["Todas"] + sorted(df["categoria"].unique().tolist())
categoria_sel = st.sidebar.selectbox("Categoría de prenda", categorias)

tallas = ["Todas"] + sorted(df["talla"].unique().tolist())
talla_sel = st.sidebar.selectbox("Talla", tallas)

busqueda = st.sidebar.text_input("Buscar por SKU, nombre o color", placeholder="Ej: Lino, RO-005, Arena")
solo_criticos = st.sidebar.checkbox("Mostrar solo productos en estado Crítico", value=False)

df_actual = st.session_state["inventario_df"]
csv_trabajo_bytes = df_actual.to_csv(index=False).encode("utf-8")

st.sidebar.download_button(
    label="Descargar CSV de trabajo actual",
    data=csv_trabajo_bytes,
    file_name="inventario_trabajo_actual.csv",
    mime="text/csv",
    use_container_width=True
)

if st.sidebar.button("Restablecer cambios de stock", use_container_width=True):
    raw_reset = leer_csv_inicial(archivo_subido) if archivo_subido is not None else leer_csv_inicial("inventario_ropa_organica.csv")
    st.session_state["inventario_df"] = calcular_metricas_inventario(raw_reset)
    st.rerun()

df_filtrado = df_actual.copy()

if categoria_sel != "Todas":
    df_filtrado = df_filtrado[df_filtrado["categoria"] == categoria_sel]

if talla_sel != "Todas":
    df_filtrado = df_filtrado[df_filtrado["talla"] == talla_sel]

if busqueda.strip():
    termino = busqueda.strip().lower()
    df_filtrado = df_filtrado[
        df_filtrado["sku"].str.lower().str.contains(termino) |
        df_filtrado["producto"].str.lower().str.contains(termino) |
        df_filtrado["color"].str.lower().str.contains(termino)
    ]

if solo_criticos:
    df_filtrado = df_filtrado[df_filtrado["estado"] == "Crítico"]

col1, col2, col3, col4 = st.columns(4)

total_skus = len(df_filtrado)
unidades_totales = int(df_filtrado["stock_actual"].sum())
capital_inmovilizado = int(df_filtrado["valor_costo_total"].sum())
productos_criticos = int((df_filtrado["estado"] == "Crítico").sum())

col1.metric("Productos (SKU)", total_skus)
col2.metric("Unidades en Stock", f"{unidades_totales:,}".replace(",", "."))
col3.metric("Valorización (Costo)", f"${capital_inmovilizado:,}".replace(",", "."))
col4.metric(
    "Alertas de Reposición",
    productos_criticos,
    delta=f"-{productos_criticos} críticos" if productos_criticos > 0 else "OK",
    delta_color="inverse"
)

tab_tabla, tab_grafico, tab_reposicion = st.tabs([
    "Detalle de Inventario",
    "Gráfico de Stock por Categoría",
    "Orden de Reposición (WhatsApp)"
])

with tab_tabla:
    st.subheader("Listado de Productos Filtrados")
    columnas_vista = [
        "sku", "producto", "categoria", "color", "talla",
        "stock_actual", "stock_minimo", "estado", "costo_unitario", "precio_venta", "ultima_reposicion"
    ]
    st.dataframe(
        df_filtrado[columnas_vista],
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="Descargar CSV completo con cambios actuales",
        data=csv_trabajo_bytes,
        file_name="inventario_ropa_organica_actualizado.csv",
        mime="text/csv"
    )

with tab_grafico:
    st.subheader("Comparación de Stock Actual vs. Stock Mínimo por Categoría")
    if df_filtrado.empty:
        st.info("No hay datos para graficar con los filtros actuales.")
    else:
        resumen_cat = df_filtrado.groupby("categoria", as_index=False)[["stock_actual", "stock_minimo"]].sum()
        resumen_largo = resumen_cat.melt(
            id_vars="categoria",
            value_vars=["stock_actual", "stock_minimo"],
            var_name="Tipo",
            value_name="Unidades"
        )
        resumen_largo["Tipo"] = resumen_largo["Tipo"].replace({
            "stock_actual": "Stock Actual",
            "stock_minimo": "Stock Mínimo Requerido"
        })

        grafico = alt.Chart(resumen_largo).mark_bar().encode(
            x=alt.X("categoria:N", title="Categoría"),
            y=alt.Y("Unidades:Q", title="Unidades"),
            color=alt.Color("Tipo:N", scale=alt.Scale(range=["#2e7d32", "#d97706"]), title="Indicador"),
            xOffset="Tipo:N",
            tooltip=["categoria", "Tipo", "Unidades"]
        ).properties(height=380)

        st.altair_chart(grafico, use_container_width=True)

with tab_reposicion:
    st.subheader("Generador de Pedido para Taller / Proveedor")
    criticos_df = df_filtrado[df_filtrado["estado"] == "Crítico"]

    if criticos_df.empty:
        st.success("No hay prendas en estado crítico bajo los filtros seleccionados.")
    else:
        costo_reposicion_total = int((criticos_df["sugerencia_compra"] * criticos_df["costo_unitario"]).sum())
        st.write(
            f"Se detectaron **{len(criticos_df)} SKU** bajo el stock mínimo. Inversión estimada de reposición: **${costo_reposicion_total:,}**.".replace(",", ".")
        )

        lineas_mensaje = ["Hola, necesito cotizar/pedir la siguiente reposición de prendas orgánicas:"]
        for _, row in criticos_df.iterrows():
            lineas_mensaje.append(
                f"- [{row['sku']}] {row['producto']} ({row['color']}, Talla {row['talla']}): {row['sugerencia_compra']} unid."
            )
        lineas_mensaje.append(f"Total estimado al costo: ${costo_reposicion_total:,}".replace(",", "."))

        mensaje_final = "\n".join(lineas_mensaje)
        st.text_area("Mensaje listo para copiar y enviar:", value=mensaje_final, height=220)
