# Tablero de asteroides cercanos a la Tierra (NASA NeoWs)
# Herramientas de Visualización - Unidad III
# Yuliana Elizabeth Banda Del Angel

import requests
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import streamlit as st

st.set_page_config(page_title="Asteroides cerca de la Tierra", layout="wide")

URL = "https://api.nasa.gov/neo/rest/v1/feed"

# Paleta del curso
GRIS = "#B9C3D1"   # contexto
AZUL = "#1C4C9A"   # lo que destaco

# 6 semanas de 7 días (la API no deja pedir más de 7 días a la vez)
SEMANAS = [
    ("2026-09-27", "2026-10-03"),
    ("2026-10-04", "2026-10-10"),
    ("2026-10-11", "2026-10-17"),
    ("2026-10-18", "2026-10-24"),
    ("2026-10-25", "2026-10-31"),
    ("2026-11-01", "2026-11-07"),
]


# ---------- 1. Leer el token desde los secretos ----------
# En mi compu vive en .streamlit/secrets.toml y en Streamlit Cloud en la sección Secrets.
def leer_token():
    try:
        token = st.secrets["nasa_token"]
    except Exception:
        st.error("No encontré el token de la NASA. Agrega la línea nasa_token = \"...\" "
                 "en .streamlit/secrets.toml (en tu compu) o en la sección Secrets de Streamlit Cloud.")
        st.stop()

    token = str(token).strip()
    if token == "" or " " in token or len(token) < 30:
        st.error("El token de la NASA está vacío, incompleto o tiene espacios. Revisa que esté bien copiado.")
        st.stop()
    return token


# ---------- 2. Pedir los datos a la API (con caché) ----------
class ErrorAPI(Exception):
    pass


def pedir_semana(token, inicio, fin):
    parametros = {"start_date": inicio, "end_date": fin, "api_key": token}
    try:
        respuesta = requests.get(URL, params=parametros, timeout=30)
    except requests.exceptions.RequestException:
        raise ErrorAPI("No se pudo conectar con la API de la NASA. Revisa tu conexión a internet.")

    codigo = respuesta.status_code
    if codigo in (401, 403):
        raise ErrorAPI(f"Error {codigo}: la NASA no aceptó el token. Revisa que esté bien copiado.")
    if codigo == 429:
        raise ErrorAPI("Error 429: se pasó el límite de peticiones (1,000 por hora). Intenta en una hora.")
    if codigo != 200:
        raise ErrorAPI(f"Error {codigo}: la API respondió algo inesperado. Intenta más tarde.")
    if "json" not in (respuesta.headers.get("Content-Type") or ""):
        raise ErrorAPI("La API no regresó datos en formato JSON.")
    return respuesta.json()


# La caché guarda la respuesta por 12 horas: mover los controles NO hace peticiones nuevas
@st.cache_data(ttl=60 * 60 * 12, show_spinner="Consultando la API de la NASA...")
def obtener_datos(token):
    filas = []
    for inicio, fin in SEMANAS:
        datos = pedir_semana(token, inicio, fin)
        for fecha, asteroides in datos["near_earth_objects"].items():
            for a in asteroides:
                acercamiento = a["close_approach_data"][0]
                filas.append({
                    "nombre": a["name"],
                    "fecha": acercamiento["close_approach_date"],
                    "diametro_m": a["estimated_diameter"]["meters"]["estimated_diameter_max"],
                    "velocidad_kms": acercamiento["relative_velocity"]["kilometers_per_second"],
                    "distancia_lunar": acercamiento["miss_distance"]["lunar"],
                    "peligroso": a["is_potentially_hazardous_asteroid"],
                })
    return pd.DataFrame(filas)


# ---------- 3. Limpiar la tabla ----------
def limpiar(df):
    df = df.copy()
    df["velocidad_kms"] = pd.to_numeric(df["velocidad_kms"], errors="coerce")
    df["distancia_lunar"] = pd.to_numeric(df["distancia_lunar"], errors="coerce")
    df["diametro_m"] = pd.to_numeric(df["diametro_m"], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df["peligroso"] = df["peligroso"].map({True: "Sí", False: "No"})
    df = df.dropna().drop_duplicates(subset=["nombre", "fecha"])
    return df


token = leer_token()
try:
    df_completo = limpiar(obtener_datos(token))
except ErrorAPI as e:
    st.error(str(e))
    st.stop()
except Exception:
    st.error("Algo salió mal al leer la respuesta de la API. Intenta recargar la página.")
    st.stop()

if df_completo.empty:
    st.error("La API no regresó asteroides. Intenta más tarde.")
    st.stop()


# ---------- 4. Controles en la barra lateral ----------
st.sidebar.header("Filtros")

fecha_min = df_completo["fecha"].min().date()
fecha_max = df_completo["fecha"].max().date()
rango = st.sidebar.date_input("Rango de fechas", (fecha_min, fecha_max),
                              min_value=fecha_min, max_value=fecha_max)

tipo = st.sidebar.radio("Tipo de asteroide", ["Todos", "Solo peligrosos", "Solo no peligrosos"])

tam_max = int(df_completo["diametro_m"].max()) + 1
tamanos = st.sidebar.slider("Diámetro (m)", 0, tam_max, (0, tam_max))

st.sidebar.caption("Fuente: NASA NeoWs (api.nasa.gov)")

# Aplicar filtros
if not isinstance(rango, (list, tuple)) or len(rango) != 2:
    st.info("Elige la fecha de inicio y la fecha final en el calendario de la izquierda.")
    st.stop()

df = df_completo[(df_completo["fecha"].dt.date >= rango[0]) & (df_completo["fecha"].dt.date <= rango[1])]
if tipo == "Solo peligrosos":
    df = df[df["peligroso"] == "Sí"]
elif tipo == "Solo no peligrosos":
    df = df[df["peligroso"] == "No"]
df = df[(df["diametro_m"] >= tamanos[0]) & (df["diametro_m"] <= tamanos[1])]


# ---------- 5. Encabezado e indicadores ----------
st.title("Asteroides que pasan cerca de la Tierra")
st.write("Datos de la API NASA NeoWs, del 27 de septiembre al 7 de noviembre de 2026. "
         "Alumna: Yuliana Elizabeth Banda Del Angel")

if len(df) < 3:
    st.warning("Con estos filtros no hay suficientes asteroides para hacer las gráficas. "
               "Amplía el rango de fechas o el diámetro.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Asteroides", len(df))
c2.metric("Potencialmente peligrosos", int((df["peligroso"] == "Sí").sum()))
c3.metric("Diámetro mediano", f"{df['diametro_m'].median():.0f} m")
c4.metric("Paso más cercano", f"{df['distancia_lunar'].min():.1f} dist. lunares")

st.divider()


# ---------- 6. Gráficas ----------
def limpiar_ejes(ax):
    ax.spines[["top", "right"]].set_visible(False)


# Gráfica 1 - DISTRIBUCIÓN
def grafica_1(df):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bordes = np.arange(0, df["diametro_m"].max() + 50, 50)
    n, bins, barras = ax.hist(df["diametro_m"], bins=bordes, color=GRIS, edgecolor="white")
    for barra, izq in zip(barras, bins[:-1]):
        if izq < 300:
            barra.set_facecolor(AZUL)
    ax.set_xlabel("Diámetro máximo estimado (m)")
    ax.set_ylabel("Número de asteroides")
    limpiar_ejes(ax)
    plt.tight_layout()
    return fig


# Gráfica 2 - COMPARACIÓN
def grafica_2(df):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    no = df[df["peligroso"] == "No"]["diametro_m"]
    si = df[df["peligroso"] == "Sí"]["diametro_m"]
    grupos, nombres, colores = [], [], []
    if len(no) > 0:
        grupos.append(no); nombres.append(f"No peligrosos\n({len(no)})"); colores.append(GRIS)
    if len(si) > 0:
        grupos.append(si); nombres.append(f"Potencialmente peligrosos\n({len(si)})"); colores.append(AZUL)
    cajas = ax.boxplot(grupos, patch_artist=True, widths=0.5, medianprops={"color": "black"})
    ax.set_xticks(range(1, len(grupos) + 1), nombres)
    for caja, color in zip(cajas["boxes"], colores):
        caja.set_facecolor(color)
    ax.set_xlabel("Clasificación de la NASA (número de asteroides)")
    ax.set_ylabel("Diámetro máximo estimado (m)")
    limpiar_ejes(ax)
    plt.tight_layout()
    return fig


# Gráfica 3 - RELACIÓN
def grafica_3(df):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x, y = df["velocidad_kms"], df["distancia_lunar"]
    ax.scatter(x, y, color=GRIS, edgecolor="#8A96A8", s=30)
    if x.nunique() > 1:
        m, b = np.polyfit(x, y, 1)
        xs = np.linspace(x.min(), x.max(), 100)
        ax.plot(xs, m * xs + b, color=AZUL, linewidth=2.5)
    ax.set_xlabel("Velocidad relativa a la Tierra (km/s)")
    ax.set_ylabel("Distancia de paso (distancias lunares)")
    limpiar_ejes(ax)
    plt.tight_layout()
    return fig


# Gráfica 4 - EVOLUCIÓN
def grafica_4(df):
    por_dia = df.groupby("fecha").size()
    promedio = por_dia.mean()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(por_dia.index, por_dia.values, color=AZUL, linewidth=2, marker="o", markersize=4)
    ax.axhline(promedio, color=GRIS, linestyle="--", linewidth=2)
    ax.text(por_dia.index[0], promedio + 0.3, f"Promedio: {promedio:.1f} por día", color="#5A6578")
    ax.set_xlabel("Fecha de máximo acercamiento (día/mes de 2026)")
    ax.set_ylabel("Asteroides por día")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.set_ylim(0, por_dia.max() + 2)
    limpiar_ejes(ax)
    plt.tight_layout()
    return fig


# Los títulos cambian con los filtros y siempre dicen el hallazgo
col1, col2 = st.columns(2)

with col1:
    pct = (df["diametro_m"] < 300).mean() * 100
    grandes = int((df["diametro_m"] > 1000).sum())
    st.subheader(f"El {pct:.0f}% mide menos de 300 m; solo {grandes} pasan de 1 km")
    st.caption("Distribución: ¿de qué tamaño son la mayoría de los asteroides? (azul: menos de 300 m)")
    st.pyplot(grafica_1(df))

with col2:
    no = df[df["peligroso"] == "No"]["diametro_m"]
    si = df[df["peligroso"] == "Sí"]["diametro_m"]
    if len(no) > 0 and len(si) > 0:
        veces = si.median() / no.median()
        st.subheader(f"Los peligrosos son {veces:.1f} veces más grandes "
                     f"({si.median():.0f} m contra {no.median():.0f} m)")
    elif len(si) > 0:
        st.subheader(f"Los peligrosos miden {si.median():.0f} m a la mitad")
    else:
        st.subheader(f"Los no peligrosos miden {no.median():.0f} m a la mitad")
    st.caption("Comparación: ¿los asteroides potencialmente peligrosos son más grandes que los demás?")
    st.pyplot(grafica_2(df))

col3, col4 = st.columns(2)

with col3:
    r = df["velocidad_kms"].corr(df["distancia_lunar"])
    if pd.isna(r) or abs(r) < 0.3:
        frase = "casi no se relacionan"
    elif abs(r) < 0.6:
        frase = "tienen una relación moderada"
    else:
        frase = "se mueven juntas"
    r_texto = "sin dato" if pd.isna(r) else f"{r:.2f}"
    st.subheader(f"Velocidad y distancia {frase} (r = {r_texto})")
    st.caption("Relación: ¿los asteroides más rápidos pasan más cerca o más lejos de la Tierra?")
    st.pyplot(grafica_3(df))

with col4:
    por_dia = df.groupby("fecha").size()
    st.subheader(f"Pasan unos {por_dia.mean():.0f} por día; el pico fue el "
                 f"{por_dia.idxmax():%d/%m} con {por_dia.max()}")
    st.caption("Evolución: ¿cuántos asteroides pasan cerca cada día? ¿hay días con muchos más?")
    st.pyplot(grafica_4(df))

st.divider()


# ---------- 7. Tabla de datos ----------
with st.expander("Ver tabla de datos"):
    tabla = df.sort_values("fecha").copy()
    tabla["fecha"] = tabla["fecha"].dt.strftime("%Y-%m-%d")
    st.dataframe(tabla, hide_index=True)
