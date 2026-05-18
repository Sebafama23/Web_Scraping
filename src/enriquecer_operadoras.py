import pandas as pd
import os
import re
import argparse

# --- CONFIGURACIÓN DE RUTAS ---
parser = argparse.ArgumentParser()
parser.add_argument('--provincia', type=str, required=True)
parser.add_argument('--localidad', type=str, required=False, default='')
args = parser.parse_args()

path_enacom = "data/raw/preprocessing/numeracion_geografica.csv"
provincia = args.provincia
sufijo_loc = f"_{args.localidad}" if args.localidad else ""

path_resultados = f"data/clean/SOCIEDADES_SCRAPEADAS/RESULTADOS_SCRAPING_{provincia}{sufijo_loc}.xlsx"
output_final = f"data/clean/SOCIEDADES_ENRIQUECIDAS/FINAL_{provincia}{sufijo_loc}_ENRIQUECIDO.xlsx"
resumen_path = "Documentation/resumen_ejecucion.txt"

# Asegurar que existan las carpetas
os.makedirs("data/clean/SOCIEDADES_ENRIQUECIDAS", exist_ok=True)
os.makedirs("Documentation", exist_ok=True)

def normalizar_nombre_operador(nombre):
    nombre = str(nombre).upper()
    if "AMX" in nombre or "CLARO" in nombre: return "CLARO"
    if "TELECOM" in nombre or "PERSONAL" in nombre: return "PERSONAL"
    if "TELEFONICA MOVILES" in nombre or "MOVISTAR" in nombre: return "MOVISTAR"
    return nombre

def limpiar_numero_argentina(tel_raw):
    if not tel_raw or tel_raw == "No encontrado":
        return None
    tel = "".join(filter(str.isdigit, str(tel_raw)))
    if tel.startswith("549"): tel = tel[3:]
    elif tel.startswith("54"): tel = tel[2:]
    while tel.startswith("0"): tel = tel[1:]
    
    for len_area in [2, 3, 4]:
        if len(tel) > len_area + 2:
            if tel[len_area:len_area+2] == "15":
                tel = tel[:len_area] + tel[len_area+2:]
                break
    return tel

def procesar_enriquecimiento():
    print("Cargando base ENACOM...")
    df_enacom = pd.read_csv(path_enacom, encoding='utf-8')
    df_enacom['BLOQUE_CLEAN'] = df_enacom['BLOQUE'].astype(str).str.replace(r'\.0$', '', regex=True)
    df_enacom['KEY'] = df_enacom['INDICATIVO'].astype(str).str.strip() + "-" + df_enacom['BLOQUE_CLEAN'].str.strip()
    mapeo_operadores = dict(zip(df_enacom['KEY'], df_enacom['OPERADOR']))

    print(f"Cargando resultados de scraping para {provincia}...")
    df_leads = pd.read_excel(path_resultados)

    # --- MEJORA: FILTRADO DE EXITOSOS ---
    total_antes = len(df_leads)
    df_leads = df_leads[df_leads['Estado Telefono'] == 'EXITOSO'].copy()
    total_despues = len(df_leads)
    
    print(f"Filtrados {total_antes - total_despues} registros fallidos. Procesando {total_despues} exitosos...")

    # Normalización y asignación
    df_leads['Telefono Validado'] = df_leads['Telefono Validado'].apply(limpiar_numero_argentina)

    def asignar_operadora(tel_limpio):
        if not tel_limpio: return "N/A"
        for len_area in [2, 3, 4]:
            area = tel_limpio[:len_area]
            resto = tel_limpio[len_area:]
            for len_bloque in range(len(resto), 0, -1):
                bloque = resto[:len_bloque]
                llave = f"{area}-{bloque}"
                if llave in mapeo_operadores:
                    return normalizar_nombre_operador(mapeo_operadores[llave])
        return "PORTADO / NO IDENTIFICADO"

    df_leads['Empresa Telefonica'] = df_leads['Telefono Validado'].apply(asignar_operadora)

    # Guardar entregable final
    df_leads.to_excel(output_final, index=False)

    # --- BLOQUE DE AUDITORÍA (Fase 4) ---
    with open(resumen_path, "a", encoding="utf-8") as f:
        f.write("\n" + "="*40 + "\n")
        f.write(f"RESUMEN DE FASE 4: ENRIQUECIMIENTO ({provincia})\n")
        f.write("="*40 + "\n")
        f.write(f"Registros iniciales (Scrapeados): {total_antes}\n")
        f.write(f"Registros finales (Con Teléfono): {total_despues}\n")
        f.write(f"Tasa de éxito de contacto: {(total_despues/total_antes)*100:.2f}%\n")
        f.write(f"Archivo Final: {output_final}\n")
        f.write("="*40 + "\n")

    print(f"✅ Proceso finalizado. El 'Golden Dataset' está listo en: {output_final}")

if __name__ == "__main__":
    procesar_enriquecimiento()