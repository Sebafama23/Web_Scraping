import streamlit as st
import pandas as pd
import plotly.express as px
import os

# Configuración Premium de Página
st.set_page_config(
    page_title="Dashboard Scraping Analytics",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos CSS Personalizados
st.markdown("""
    <style>
    .main {
        background-color: #0E1117;
    }
    .kpi-container {
        background-color: #1E2127;
        border-radius: 10px;
        padding: 20px;
        text-align: center;
        box-shadow: 0px 4px 15px rgba(0,0,0,0.2);
    }
    .kpi-title {
        color: #A0AEC0;
        font-size: 16px;
        margin-bottom: 5px;
    }
    .kpi-value {
        color: #48BB78;
        font-size: 32px;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

@st.cache_data
def load_data():
    ruta = 'dataframe_dashboard.csv'
    if os.path.exists(ruta):
        return pd.read_csv(ruta)
    else:
        # Retornar DataFrame vacío en vez de fallar
        return pd.DataFrame()

# Título
st.title("🗺️ Analytics & Cobertura Geográfica de Scraping")
st.markdown("Analiza la penetración, tasas de éxito y foco geográfico de tus campañas de extracción a partir de tus archivos Maestros.")

df = load_data()

if df.empty:
    st.warning("⚠️ No se encontró la vista geolocalizada ('dataframe_dashboard.csv'). Por favor, ejecuta primero `data_processor.py` (asegurate de configurar correctamente las rutas a tus Masters en ese archivo).")
else:
    # ------------- SIDEBAR: FILTROS -------------
    st.sidebar.header("🔍 Filtros de Búsqueda")
    
    # Filtro Provincia
    provincias = ["Todas"] + sorted(df['Region'].dropna().unique().tolist())
    provincia_sel = st.sidebar.selectbox("Seleccionar Provincia", provincias)
    
    df_filtrado = df.copy()
    if provincia_sel != "Todas":
        df_filtrado = df_filtrado[df_filtrado['Region'] == provincia_sel]
        
    # Filtro Localidad basado en Provincia
    localidades = ["Todas"] + sorted(df_filtrado['Ciudad'].dropna().unique().tolist())
    localidad_sel = st.sidebar.selectbox("Seleccionar Localidad", localidades)
    
    if localidad_sel != "Todas":
        df_filtrado = df_filtrado[df_filtrado['Ciudad'] == localidad_sel]

    # ------------- KPIs SUPERIORES -------------
    total_empresas = df_filtrado['TOTAL_EMPRESAS'].sum()
    total_exitos = df_filtrado['TOTAL_EXITOS'].sum()
    tasa_global = (total_exitos / total_empresas * 100) if total_empresas > 0 else 0

    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(f"<div class='kpi-container'><div class='kpi-title'>Total de Empresas Intentadas</div><div class='kpi-value' style='color:#3182CE;'>{total_empresas:,}</div></div>", unsafe_allow_html=True)
    with col2:
        st.markdown(f"<div class='kpi-container'><div class='kpi-title'>Total Extraídas con Éxito</div><div class='kpi-value' style='color:#48BB78;'>{total_exitos:,}</div></div>", unsafe_allow_html=True)
    with col3:
        color_tasa = "#48BB78" if tasa_global >= 50 else ("#ECC94B" if tasa_global >= 20 else "#F56565")
        st.markdown(f"<div class='kpi-container'><div class='kpi-title'>Tasa de Éxito Global</div><div class='kpi-value' style='color:{color_tasa};'>{tasa_global:.1f}%</div></div>", unsafe_allow_html=True)

    st.markdown("---")

    # ------------- MAPA: BURBUJAS -------------
    st.subheader("📍 Mapa de Volumen y Efectividad (Burbujas)")
    st.markdown("El tamaño de cada burbuja representa la **cantidad de empresas intentadas**. El color representa la **tasa de éxito porcentual** (Verde: Alta, Rojo: Baja).")

    # Asegurarnos de que no haya NANs en porcentaje
    df_filtrado = df_filtrado.fillna(0)
    
    # Mapbox configuration
    fig_bubble = px.scatter_mapbox(
        df_filtrado, 
        lat="LATITUD", 
        lon="LONGITUD",
        color="PORCENTAJE_EXITO", 
        size="TOTAL_EMPRESAS",
        color_continuous_scale=px.colors.diverging.RdYlGn,
        size_max=50,
        zoom=4 if provincia_sel == "Todas" else 6,
        mapbox_style="carto-darkmatter", # Estilo elegante y oscuro
        hover_name="Ciudad",
        hover_data={"Region": True, "TOTAL_EMPRESAS": True, "TOTAL_EXITOS": True, "PORCENTAJE_EXITO": True, "LATITUD": False, "LONGITUD": False},
        labels={"PORCENTAJE_EXITO": "% Éxito", "TOTAL_EMPRESAS": "Total"}
    )
    fig_bubble.update_layout(margin={"r":0,"t":0,"l":0,"b":0}, height=600)
    st.plotly_chart(fig_bubble, use_container_width=True)

    st.markdown("---")

    # ------------- MAPA: HEATMAP DENSIDAD -------------
    st.subheader("🔥 Mapa de Calor (Densidad de Scraping)")
    st.markdown("Se enfoca puramente en identificar dónde se concentra la mayor cantidad de registros extraídos.")
    
    fig_density = px.density_mapbox(
        df_filtrado, 
        lat='LATITUD', 
        lon='LONGITUD', 
        z='TOTAL_EMPRESAS',
        radius=25,
        center=dict(lat=df_filtrado['LATITUD'].mean(), lon=df_filtrado['LONGITUD'].mean()) if not df_filtrado.empty else dict(lat=-34.0, lon=-64.0),
        zoom=4 if provincia_sel == "Todas" else 6,
        mapbox_style="carto-darkmatter",
        color_continuous_scale="Viridis"
    )
    fig_density.update_layout(margin={"r":0,"t":0,"l":0,"b":0}, height=500)
    st.plotly_chart(fig_density, use_container_width=True)
    
    st.markdown("---")
    st.caption("Desarrollado con Streamlit y ❤️ para gestión automatizada de Scraping remoto.")
