import pandas as pd
import os

# --- CONFIGURACIÓN ---
input_csv = "data/raw/preprocessing/registro-nacional-sociedades-20260116.csv"
output_csv = "data/raw/postprocessing/sociedades_para_segmentar.csv"
resumen_path = "Documentation/resumen_ejecucion.txt"
chunk_size = 150000

master_enriquecidos_path = "data/clean/MASTER_ENRIQUECIDOS.xlsx"
fallidos_path = "data/clean/FALLIDOS.xlsx"

# Definimos las columnas funcionales (White-list)
COLUMNAS_FUNCIONALES = [
    'cuit', 'razon_social', 'tipo_societario', 
    'dom_legal_provincia', 'dom_legal_localidad', 'dom_legal_calle', 'dom_legal_numero'
]

os.makedirs(os.path.dirname(output_csv), exist_ok=True)
os.makedirs("Documentation", exist_ok=True)

cuits_conocidos = set()

def cargar_cuits(path):
    if os.path.exists(path):
        try:
            df = pd.read_excel(path, usecols=['cuit'])
            # Aseguramos formato texto sin decimales para match exacto
            cuits_validos = df['cuit'].dropna().astype(str).str.replace(r'\.0$', '', regex=True).unique()
            cuits_conocidos.update(cuits_validos)
            print(f"✔️ Cargados {len(cuits_validos)} CUITs a la lista negra desde {os.path.basename(path)}")
        except Exception as e:
            print(f"⚠️ Advertencia leyendo {path}: {e}")

print("Iniciando reconstrucción de Base Maestra de Exclusiones...")
cargar_cuits(master_enriquecidos_path)
cargar_cuits(fallidos_path)

print(f"Total global de CUITs ya descartados que van a ignorarse: {len(cuits_conocidos)}")

print(f"Filtrando y reduciendo CSV en crudo: {input_csv}...")
cuits_unicos_procesados = set()
primera_escritura = True

try:
    reader = pd.read_csv(
        input_csv, 
        chunksize=chunk_size, 
        encoding='utf-8', 
        low_memory=False,
        usecols=COLUMNAS_FUNCIONALES
    )

    for i, chunk in enumerate(reader):
        chunk['cuit'] = chunk['cuit'].astype(str).str.replace(r'\.0$', '', regex=True)
        
        # Filtros de Blacklist originadas del Master dinámico
        if cuits_conocidos:
            chunk = chunk[~chunk['cuit'].isin(cuits_conocidos)]
            
        chunk = chunk.drop_duplicates(subset=['cuit'])
        chunk = chunk[~chunk['cuit'].isin(cuits_unicos_procesados)]
        
        if not chunk.empty:
            cuits_unicos_procesados.update(chunk['cuit'].tolist())
            
            if primera_escritura:
                chunk.to_csv(output_csv, index=False, mode='w', encoding='utf-8')
                primera_escritura = False
            else:
                chunk.to_csv(output_csv, index=False, mode='a', header=False, encoding='utf-8')
        
        if (i+1) % 5 == 0:
            print(f"Procesadas {(i+1)*chunk_size} filas en este lote...")

    with open(resumen_path, "w", encoding="utf-8") as f:
        f.write("\n" + "="*40 + "\n")
        f.write("RESUMEN DE LIMPIEZA CON MASTER DINÁMICO\n")
        f.write(f"Cuit's en Master/Fallidos (Ya procesados): {len(cuits_conocidos)}\n")
        f.write(f"Sobrevivientes pasados a Segmentación (Cola Activa): {len(cuits_unicos_procesados)}\n")
        f.write("="*40 + "\n")

    print(f"\n✅ ¡Limpieza estructural finalizada! Hay {len(cuits_unicos_procesados)} empresas sobrevivientes en la cola: {output_csv}")

except Exception as e:
    print(f"Error crítico durante el procesamiento de Limpieza: {e}")