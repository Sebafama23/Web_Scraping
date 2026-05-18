import asyncio
import pandas as pd
import re
import random
import os
import argparse
import logging
from playwright.async_api import async_playwright

try:
    from fake_useragent import UserAgent
    ua = UserAgent()
except ImportError:
    ua = None

# --- CONFIGURACIÓN DE PARÁMETROS ---
parser = argparse.ArgumentParser(description='Scraping de Teléfonos Asíncrono')
parser.add_argument('--provincia', type=str, required=True, help='Provincia a procesar')
parser.add_argument('--localidad', type=str, required=False, default='', help='Localidad a procesar (opcional)')
args = parser.parse_args()

PROVINCIA_A_PROCESAR = args.provincia
LOCALIDAD_A_PROCESAR = args.localidad

DIR_SCRAPEADAS = "data/clean/SOCIEDADES_SCRAPEADAS"
DIR_DOCS = "Documentation"

for d in [DIR_SCRAPEADAS, DIR_DOCS]:
    if not os.path.exists(d): 
        os.makedirs(d)

sufijo_loc = f"_{LOCALIDAD_A_PROCESAR}" if LOCALIDAD_A_PROCESAR else ""
ARCHIVO_ENTRADA = f"data/clean/SOCIEDADES_POR_PROVINCIA/{PROVINCIA_A_PROCESAR}.csv"
ARCHIVO_SALIDA = os.path.join(DIR_SCRAPEADAS, f"RESULTADOS_SCRAPING_{PROVINCIA_A_PROCESAR}{sufijo_loc}.xlsx")

log_proceso_path = os.path.join(DIR_DOCS, f"scraping_{PROVINCIA_A_PROCESAR}{sufijo_loc}.log")
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_proceso_path, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("proceso")
error_logger = logging.getLogger("errores")
error_file_handler = logging.FileHandler(os.path.join(DIR_DOCS, "logs_errores_scrapeo.txt"), encoding='utf-8')
error_logger.addHandler(error_file_handler)
error_logger.setLevel(logging.ERROR)

EXCLUSION_PREFIJO = ['0800', '0810']
TELEFONO_REGEX = r'\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{4,8}'

def limpiar_telefono(raw_telefono: str) -> str:
    if not raw_telefono: return ""
    return re.sub(r'[^\d+]', '', raw_telefono)

def validar_telefono(telefono: str) -> bool:
    telefono_limpio = limpiar_telefono(telefono)
    if telefono_limpio.startswith(tuple(EXCLUSION_PREFIJO)): return False
    return len(telefono_limpio) > 8

# --- CONFIGURACIONES DE CONCURRENCIA ---
# Aquí configuramos los límites
MAX_CONCURRENCY = 8 # Pestañas simultáneas. Evita usar demasiada memoria y simula tráfico orgánico.
BATCH_SIZE = 20     # Guardará el progreso global cada que complete 20 pestañas.
semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

async def procesar_empresa(index, row, browser, df):
    nombre_empresa = row["razon_social"]
    resultado_dict = {"telefono": "No encontrado", "nombre_maps": "No encontrado"}
    
    # El semáforo frena la ejecución si ya hay 8 pestañas activas
    async with semaphore:
        # Rotamos la identidad para que no nos bloqueen la IP rápidamente
        u_agent = ua.random if ua else "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        context = await browser.new_context(user_agent=u_agent, viewport={"width": 1280, "height": 720})
        page = await context.new_page()
        
        try:
            query = f"{nombre_empresa} {PROVINCIA_A_PROCESAR} Argentina"
            url = f"https://www.google.com.ar/maps/search/{query.replace(' ', '+')}"
            
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(random.uniform(4000, 8000)) 
            
            header_elem = await page.query_selector("h1")
            if header_elem:
                resultado_dict["nombre_maps"] = await header_elem.inner_text()
                
            elementos_potenciales = await page.query_selector_all(".Io6YTe")
            for el in elementos_potenciales:
                texto = await el.inner_text()
                if re.search(TELEFONO_REGEX, texto):
                    if validar_telefono(texto):
                        resultado_dict["telefono"] = limpiar_telefono(texto)
                        break
                        
            if resultado_dict["telefono"] == "No encontrado":
                phone_button = await page.query_selector("button[data-tooltip='Copiar el número de teléfono']")
                if phone_button:
                    raw_tel = await phone_button.get_attribute("aria-label") or await phone_button.inner_text()
                    if validar_telefono(raw_tel):
                        resultado_dict["telefono"] = limpiar_telefono(raw_tel)
                        
        except Exception as e:
            error_logger.error(f"{PROVINCIA_A_PROCESAR} | Empresa: {nombre_empresa} | Error: {str(e)}")
        finally:
            await page.close()
            await context.close()
            
        # Pandas DataFrame modification at runtime (Asyncio manages this atomically per-row, so it's thread-safe)
        df.at[index, "Telefono Validado"] = resultado_dict["telefono"]
        df.at[index, "Nombre en Maps"] = resultado_dict["nombre_maps"]
        
        if resultado_dict["telefono"] != "No encontrado":
            df.at[index, "Estado Telefono"] = "EXITOSO"
            logger.info(f"[✅ OK] {nombre_empresa[:30]} -> {resultado_dict['telefono']}")
        else:
            df.at[index, "Estado Telefono"] = "FALLIDO"
            logger.warning(f"[❌ OMITIDO] {nombre_empresa[:30]}")

async def run_pipeline():
    if not os.path.exists(ARCHIVO_ENTRADA):
        logger.error(f"Archivo de entrada no encontrado: {ARCHIVO_ENTRADA}")
        return

    if os.path.exists(ARCHIVO_SALIDA):
        logger.info(f"🔄 Archivo previo detectado. Reanudando scraping desde {ARCHIVO_SALIDA}...")
        df = pd.read_excel(ARCHIVO_SALIDA)
    else:
        df = pd.read_csv(ARCHIVO_ENTRADA, low_memory=False)
        if LOCALIDAD_A_PROCESAR:
            logger.info(f"Filtro de localidad activo: {LOCALIDAD_A_PROCESAR}")
            df = df[df['dom_legal_localidad'].astype(str).str.strip().str.upper() == LOCALIDAD_A_PROCESAR.strip().upper()].copy()
            if df.empty:
                logger.error(f"No se encontraron registros para la localidad: {LOCALIDAD_A_PROCESAR}")
                return
        
        if "Telefono Validado" not in df.columns:
            df["Telefono Validado"] = None
            df["Nombre en Maps"] = None
            df["Estado Telefono"] = "PENDIENTE"

    pendientes = df[df["Estado Telefono"] == "PENDIENTE"]
    logger.info(f"🚀 Iniciando scraping en PARALELO para {PROVINCIA_A_PROCESAR} {LOCALIDAD_A_PROCESAR} ({len(pendientes)} records pend.)")

    if pendientes.empty:
        logger.info("✅ No hay registros pendientes. Proceso finalizado.")
        df.to_excel(ARCHIVO_SALIDA, index=False)
        return

    async with async_playwright() as p:
        # Iniciamos Chromium previniendo parcialmente la detección por software de bots con args
        browser = await p.chromium.launch(headless=True, args=['--disable-blink-features=AutomationControlled'])
        
        pendientes_list = list(pendientes.iterrows())
        total_p = len(pendientes_list)
        
        # Iteramos por lotes/batches. Así consolidamos los cambios físicos al Excel solo unas pocas veces.
        for i in range(0, total_p, BATCH_SIZE):
            if os.path.exists("stop.flag"):
                logger.warning("🛑 Solicitud de detención recibida. Frenando scraping de forma segura...")
                # Guardamos los últimos cambios
                df.to_excel(ARCHIVO_SALIDA, index=False)
                try:
                    os.remove("stop.flag")
                except:
                    pass
                break
                
            batch = pendientes_list[i:i+BATCH_SIZE]
            
            tasks = []
            for index, row in batch:
                tasks.append(asyncio.create_task(procesar_empresa(index, row, browser, df)))
                
            # Esto dispara todos los procesos del Batch usando el límite de 8 del Semáforo. Magia pura.
            await asyncio.gather(*tasks)
            
            # Guardado tras un batch completo.
            df.to_excel(ARCHIVO_SALIDA, index=False)
            logger.info(f"💾 Checkpoint de BATCH CERRADO: Datos consolidados ({min(i + BATCH_SIZE, total_p)} de {total_p}).")
            
        await browser.close()

if __name__ == "__main__":
    # Arranca el loop de eventos asíncrono
    asyncio.run(run_pipeline())