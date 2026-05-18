import pandas as pd
import json
import os
import time
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderUnavailable

CACHE_FILE = "coordenadas_cache.json"

def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_cache(cache_data):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, indent=4, ensure_ascii=False)

def obtener_coordenadas(provincia, localidad=""):
    """
    Obtiene latitud y longitud usando geopy. Utiliza un caché local para no sobrecargar la API.
    Añade un delay para respetar políticas de Nominatim.
    """
    cache = load_cache()
    
    # Normalizar string de búsqueda
    busqueda = f"{localidad}, {provincia}, Argentina" if localidad and str(localidad).lower() != "nan" else f"{provincia}, Argentina"
    busqueda_str = busqueda.lower().strip()
    
    if busqueda_str in cache:
        return cache[busqueda_str]["lat"], cache[busqueda_str]["lon"]
    
    geolocator = Nominatim(user_agent="data_analysis_scraping_agent")
    try:
        time.sleep(1.2)  # Delay para no banear la IP en Nominatim (max 1 req/s)
        location = geolocator.geocode(busqueda, timeout=10)
        
        if location:
            cache[busqueda_str] = {"lat": location.latitude, "lon": location.longitude}
            save_cache(cache)
            print(f"✅ Encontrado: {busqueda} -> {location.latitude}, {location.longitude}")
            return location.latitude, location.longitude
        else:
            # Reintento solo con provincia si la localidad falla
            if localidad:
                print(f"⚠️ No se encontró la localidad '{localidad}'. Buscando solo la provincia '{provincia}'...")
                return obtener_coordenadas(provincia, "")
            
            print(f"❌ No se pudo encontrar: {busqueda}")
            cache[busqueda_str] = {"lat": None, "lon": None}
            save_cache(cache)
            return None, None
            
    except (GeocoderTimedOut, GeocoderUnavailable):
        print(f"⏳ Timeout de geocodificación para {busqueda}")
        return None, None

def procesar_multiples_datos(ruta_master, ruta_fallidos, col_provincia='PROVINCIA', col_localidad='LOCALIDAD'):
    """
    Lee dos Excels (Master y Master Fallidos), los concatena infiriendo el éxito de su procedencia, 
    aplica geocodificación y agrupa estadísticas para el Dashboard.
    """
    print("Cargando archivos maestros...")
    
    dfs = []
    
    # Cargar Master Exitosos
    if os.path.exists(ruta_master):
        df_master = pd.read_excel(ruta_master) if ruta_master.endswith('.xlsx') else pd.read_csv(ruta_master)
        df_master['Es_Exitosa'] = 1
        dfs.append(df_master)
        print(f"✔️ Cargado {ruta_master} ({len(df_master)} registros)")
    else:
        print(f"⚠️ Archivo master NO encontrado en: {ruta_master}")
        
    # Cargar Master Fallidos
    if os.path.exists(ruta_fallidos):
        df_fallidos = pd.read_excel(ruta_fallidos) if ruta_fallidos.endswith('.xlsx') else pd.read_csv(ruta_fallidos)
        df_fallidos['Es_Exitosa'] = 0
        dfs.append(df_fallidos)
        print(f"✔️ Cargado {ruta_fallidos} ({len(df_fallidos)} registros)")
    else:
        print(f"⚠️ Archivo master_fallidos NO encontrado en: {ruta_fallidos}")

    if not dfs:
        raise ValueError("No se encontró ninguno de los archivos para procesar.")

    df = pd.concat(dfs, ignore_index=True)
    
    # Manejar posibles columnas nulas
    if col_provincia not in df.columns:
        raise ValueError(f"La columna {col_provincia} no se encuentra en los datasets unidos. Columnas actuales: {list(df.columns)}")
        
    print("Iniciando proceso de geocodificación (esto puede tardar la primera vez)...")
    
    # Iterar valores unicos de Prov - Localidad para procesar mas rapido
    if col_localidad in df.columns:
        unicos = df[[col_provincia, col_localidad]].drop_duplicates()
    else:
        unicos = df[[col_provincia]].drop_duplicates()
        
    dict_coord = {}
    
    for _, row in unicos.iterrows():
        prov = str(row[col_provincia])
        loc = str(row[col_localidad]) if col_localidad in df.columns else ""
        lat, lon = obtener_coordenadas(prov, loc)
        dict_coord[(prov, loc)] = (lat, lon)
        
    # Mapear coordenadas al dataframe
    def get_lat(row): return dict_coord[(str(row[col_provincia]), str(row[col_localidad]) if col_localidad in df.columns else "")][0]
    def get_lon(row): return dict_coord[(str(row[col_provincia]), str(row[col_localidad]) if col_localidad in df.columns else "")][1]
    
    df['LATITUD'] = df.apply(get_lat, axis=1)
    df['LONGITUD'] = df.apply(get_lon, axis=1)
    
    df = df.dropna(subset=['LATITUD', 'LONGITUD']) # Quitamos los que no se pudieron ubicar

    # Crear agrupamiento
    print("Generando dataset agrupado para el Dashboard...")
    
    if col_localidad in df.columns:
        agrupado = df.groupby([col_provincia, col_localidad, 'LATITUD', 'LONGITUD']).agg(
            TOTAL_EMPRESAS=('Es_Exitosa', 'count'),
            TOTAL_EXITOS=('Es_Exitosa', 'sum')
        ).reset_index()
        agrupado.rename(columns={col_provincia: 'Region', col_localidad: 'Ciudad'}, inplace=True)
    else:
        agrupado = df.groupby([col_provincia, 'LATITUD', 'LONGITUD']).agg(
            TOTAL_EMPRESAS=('Es_Exitosa', 'count'),
            TOTAL_EXITOS=('Es_Exitosa', 'sum')
        ).reset_index()
        agrupado.rename(columns={col_provincia: 'Region'}, inplace=True)
        agrupado['Ciudad'] = "N/A"
    
    agrupado['PORCENTAJE_EXITO'] = (agrupado['TOTAL_EXITOS'] / agrupado['TOTAL_EMPRESAS']) * 100
    agrupado['PORCENTAJE_EXITO'] = agrupado['PORCENTAJE_EXITO'].round(2)
    
    ruta_salida = os.path.join(os.path.dirname(__file__), 'dataframe_dashboard.csv')
    agrupado.to_csv(ruta_salida, index=False)
    print(f"✅ Proceso completo. Dataset generado para el Dashboard en {os.path.abspath(ruta_salida)}")
    return agrupado

if __name__ == "__main__":
    # INSTRUCCIONES PARA PROCESAR DIRECTAMENTE AQUÍ:
    # 1. Asegurate que las rutas sean correctas o estén en la misma carpeta "Reporte"
    # 2. Modifica 'col_provincia' y 'col_localidad' por los nombres exactos en tus columnas (ej: REGION, PROVINCIA, LOCALIDAD)
    
    # Usamos os.path para que detecte la ruta dinámicamente y la vuelva "a prueba de mudanzas"
    ruta_raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    master_path = os.path.join(ruta_raiz, "data", "clean", "MASTER_ENRIQUECIDOS.xlsx")
    fallidos_path = os.path.join(ruta_raiz, "data", "clean", "FALLIDOS.xlsx")
    
    # Descomenta y configurá esto para correrlo de forma manual
    procesar_multiples_datos(master_path, fallidos_path, col_provincia="dom_legal_provincia", col_localidad="dom_legal_localidad")
    print("Módulo data_processor configurado para nutrirse de 2 masters listo para ser ejecutado.")
