import pandas as pd
import os
import shutil

# --- CONFIGURACIÓN ---
input_path = "data/raw/postprocessing/sociedades_para_segmentar.csv" 
output_folder = "data/clean/SOCIEDADES_POR_PROVINCIA"
resumen_path = "Documentation/resumen_ejecucion.txt"
chunk_size = 150000 

print(f"Iniciando segmentación dinámica desde: {input_path}")

# LIMPIEZA TOTAL PREVIA PARA REFRESCAR LA COLA DE TRABAJO Y NO DUPLICAR ARCHIVOS
if os.path.exists(output_folder):
    print("🗑️ Vaciando carpeta de segmentaciones anteriores para refrescar la lista viva...")
    shutil.rmtree(output_folder)

os.makedirs(output_folder, exist_ok=True)
os.makedirs("Documentation", exist_ok=True)

reporte_final = {}

try:
    reader = pd.read_csv(input_path, chunksize=chunk_size, encoding='utf-8', low_memory=False)

    for i, chunk in enumerate(reader):
        grouped = chunk.groupby('dom_legal_provincia')
        for provincia, data in grouped:
            clean_name = str(provincia).replace("/", "-").strip()
            file_path = os.path.join(output_folder, f"{clean_name}.csv")
            
            cantidad = len(data)
            reporte_final[clean_name] = reporte_final.get(clean_name, 0) + cantidad
            
            if not os.path.isfile(file_path):
                data.to_csv(file_path, index=False, mode='w', encoding='utf-8')
            else:
                data.to_csv(file_path, index=False, mode='a', header=False, encoding='utf-8')
        
        print(f"Fragmento {i+1} procesado...")

    # --- ESCRITURA DEL REPORTE ---
    with open(resumen_path, "a", encoding="utf-8") as f:
        f.write("\n" + "="*40 + "\n")
        f.write("RESUMEN SEGMENTACIÓN (FRACCIONAMIENTO PARA SCRAPER)\n")
        f.write("="*40 + "\n")
        f.write(f"{'PROVINCIA':<30} | {'REGISTROS VIVOS':<15}\n")
        f.write("-" * 48 + "\n")
        
        total_general = 0
        for prov, cant in sorted(reporte_final.items(), key=lambda x: x[1], reverse=True):
            linea = f"{prov[:30]:<30} | {cant:<15}"
            f.write(linea + "\n")
            total_general += cant
            
        f.write("-" * 48 + "\n")
        f.write(f"{'TOTAL GENERAL DE LA COLA':<30} | {total_general:<15}\n")
        f.write("="*40 + "\n")

    print(f"✅ ¡Archivos temporales distribuidos y creados! Listos para ser consumidos por el bot.")

except Exception as e:
    print(f"Error volcando la segmentación: {e}")