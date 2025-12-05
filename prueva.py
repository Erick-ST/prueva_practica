import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from io import StringIO
import math

# --- CONFIGURACIÓN DE LA INTERFAZ ---
st.set_page_config(page_title="Mapa de sensores GPS", layout="wide")
st.title("📡 Mapa de sensores con GPS")
st.markdown("Visualización dinámica de datos ambientales y de señal sobre coordenadas reales capturadas por Arduino.")

# --- LECTURA DE DATOS DESDE GOOGLE SHEETS ---
url = "https://docs.google.com/spreadsheets/d/1APs7is_3FFoJcGk0sJkzvjS9-HpOe5TPEAUh3eGmOYs/export?format=csv"
resp = requests.get(url)
data = StringIO(resp.text)

try:
    df_sensores = pd.read_csv(data)
except:
    data = StringIO(resp.text)
    df_sensores = pd.read_csv(data, sep=";", on_bad_lines="skip")

# --- CONVERTIR SENSORES A NUMÉRICOS ---
for col in ["WIFI", "Temperatura", "Humedad", "SIM"]:
    if col in df_sensores.columns:
        df_sensores[col] = pd.to_numeric(df_sensores[col], errors="coerce")

# --- LECTURA DE COORDENADAS GPS DESDE ARCHIVO LOCAL ---
df_gps = pd.read_csv("gps_latlong.csv", names=["Lat", "Lon"])
df_gps["Lat"] = pd.to_numeric(df_gps["Lat"], errors="coerce")
df_gps["Lon"] = pd.to_numeric(df_gps["Lon"], errors="coerce")

# --- COMBINAR DATOS ---
df = pd.concat([df_sensores.reset_index(drop=True), df_gps.reset_index(drop=True)], axis=1)
df.columns = df.columns.str.strip()

# --- DEFINIR LUGARES CON COORDENADAS ---
lugares = {
    "Universidad del Azuay": (-2.905, -79.002),
    "Parque Calderón": (-2.900, -79.005),
    "Otra zona": (0, 0)
}

def distancia(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def lugar_mas_cercano(row):
    distancias = {nombre: distancia(row["Lat"], row["Lon"], coord[0], coord[1]) for nombre, coord in lugares.items()}
    return min(distancias, key=distancias.get)

df["Ubicacion"] = df.apply(lugar_mas_cercano, axis=1)

# --- PALETAS DE COLOR PERSONALIZADAS POR SENSOR ---
colores_por_sensor = {
    "WIFI": "Viridis",
    "Temperatura": "Hot",
    "Humedad": "Blues",
    "SIM": "YlOrRd"
}

# --- MOSTRAR TABLA DE VALORES ---
st.subheader("📋 Tabla de valores capturados")
columnas_sensores = [c for c in df.columns if c in ["WIFI", "Temperatura", "Humedad", "SIM"]]
st.dataframe(df[["Ubicacion", "Lat", "Lon"] + columnas_sensores])

# --- INTERFAZ DE SELECCIÓN ---
ubicacion_sel = st.selectbox("📍 Selecciona ubicación", df["Ubicacion"].unique())
df_filtrado = df[df["Ubicacion"] == ubicacion_sel]

# --- SENSOR SELECCIONABLE (excluye Fecha) ---
sensores_disponibles = [c for c in columnas_sensores if c in df_filtrado.columns]
sensor_sel = st.selectbox("📡 Selecciona sensor", sensores_disponibles)

# --- MAPA DE CALOR ---
if sensor_sel and sensor_sel in df_filtrado.columns:
    df_filtrado = df_filtrado.dropna(subset=["Lat", "Lon", sensor_sel])
    if df_filtrado.empty:
        st.warning("⚠️ No hay datos válidos para esta combinación de ubicación y sensor.")
    else:
        st.subheader(f"🌍 Mapa de calor de {sensor_sel} en {ubicacion_sel}")
        if df_filtrado[sensor_sel].nunique() == 1:
            df_filtrado[sensor_sel] += 0.01  # Forzar variación mínima

        fig_map = px.density_mapbox(
            df_filtrado,
            lat="Lat",
            lon="Lon",
            z=sensor_sel,
            radius=10,
            center={"lat": df_filtrado["Lat"].mean(), "lon": df_filtrado["Lon"].mean()},
            zoom=16,
            mapbox_style="open-street-map",
            color_continuous_scale=colores_por_sensor.get(sensor_sel, "Viridis")
        )
        st.plotly_chart(fig_map, use_container_width=True)

        # --- DISTRIBUCIÓN ---
        st.subheader("📊 Distribución de valores")
        col1, col2 = st.columns(2)
        with col1:
            fig_hist = px.histogram(df_filtrado, x=sensor_sel, nbins=30, color_discrete_sequence=["#636EFA"])
            st.plotly_chart(fig_hist, use_container_width=True)
        with col2:
            fig_box = px.box(df_filtrado, y=sensor_sel, color_discrete_sequence=["#EF553B"])
            st.plotly_chart(fig_box, use_container_width=True)

        # --- DESCARGA CSV ---
        st.subheader("📥 Descargar datos filtrados")
        csv = df_filtrado.to_csv(index=False).encode("utf-8")
        st.download_button("Descargar CSV", data=csv, file_name="datos_filtrados.csv", mime="text/csv")
else:
    st.warning("⚠️ Selecciona un sensor válido para visualizar los datos.")