import pandas as pd
import os
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--provincia', type=str, required=True)
parser.add_argument('--localidad', type=str, required=False, default='')
args = parser.parse_args()

provincia = args.provincia
sufijo_loc = f"_{args.localidad}" if args.localidad else ""

dir_clean = "data/clean"
master_path = os.path.join(dir_clean, "MASTER_ENRIQUECIDOS.xlsx")
fallidos_path = os.path.join(dir_clean, "FALLIDOS.xlsx")

scraping_file = os.path.join(dir_clean, f"SOCIEDADES_SCRAPEADAS", f"RESULTADOS_SCRAPING_{provincia}{sufijo_loc}.xlsx")
enriquecido_file = os.path.join(dir_clean, f"SOCIEDADES_ENRIQUECIDAS", f"FINAL_{provincia}{sufijo_loc}_ENRIQUECIDO.xlsx")

def append_to_excel(file_path, df):
    if not os.path.isfile(file_path):
        df.to_excel(file_path, index=False)
    else:
        # Cargamos el histórico y lo concatenamos
        df_old = pd.read_excel(file_path)
        df_new = pd.concat([df_old, df], ignore_index=True)
        # Limpieza de duplicidad para seguridad:
        if 'cuit' in df_new.columns:
            df_new = df_new.drop_duplicates(subset=['cuit'], keep='last')
        df_new.to_excel(file_path, index=False)

try:
    # 1. Absorber y consolidar archivos Enriquecidos a MASTER (Exitosos)
    if os.path.exists(enriquecido_file):
        df_enri = pd.read_excel(enriquecido_file)
        print(f"Consolidando {len(df_enri)} registros enriquecidos en el Archivo MASTER...")
        append_to_excel(master_path, df_enri)
    
    # 2. Separar los FALLIDOS del log de Scraping hacia FALLIDOS.xlsx
    if os.path.exists(scraping_file):
        df_scrap = pd.read_excel(scraping_file)
        df_fallidos = df_scrap[df_scrap['Estado Telefono'] == 'FALLIDO'].copy()
        if not df_fallidos.empty:
            print(f"Aislando y consolidando {len(df_fallidos)} registros etiquetados como FALLIDOS...")
            append_to_excel(fallidos_path, df_fallidos)
            
    # 3. Eliminar los archivos temporales originarios para purgar memoria
    if os.path.exists(enriquecido_file):
        os.remove(enriquecido_file)
        print(f"🗑️ Eliminado reporte temporal: {os.path.basename(enriquecido_file)}")
    if os.path.exists(scraping_file):
        os.remove(scraping_file)
        print(f"🗑️ Eliminado reporte temporal crudo de scraping: {os.path.basename(scraping_file)}")
        
    print("✅ Consolidación terminada exitosamente.")
except Exception as e:
    print(f"❌ Error durante el cruce de consolidación a archivos maestros: {e}")
