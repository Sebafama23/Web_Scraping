# Provokers Call Center - Web Scraping Pipeline

Este proyecto implementa un pipeline automatizado diseñado para comparar una base de datos propia con registros públicos (como el Registro Nacional de Sociedades), depurar información duplicada, extraer datos de contacto públicos a través de scraping en Google Maps y, finalmente, enriquecer la base consolidando la información resultante.

El proyecto está diseñado para funcionar como un servicio 24/7 orquestado por un bot de Telegram, lo que permite controlarlo desde cualquier dispositivo, y se encuentra empaquetado en Docker para asegurar la portabilidad y la aislación del entorno.

---

## 🏗️ Estructura y Flujo de Datos

El flujo principal se divide en 4 grandes etapas:

### 1. Limpieza (`Limpieza.py`)
- Analiza la base de datos maestra (compuesta de números de CUIT).
- Busca y elimina estos CUITs del Registro Nacional de Sociedades para evitar re-procesar empresas que ya se encuentran en nuestra base.
- Deduplica los registros para garantizar consistencia.

### 2. Transformación (`segmentacion.py`)
- **Segmentación Geográfica:** Organiza y divide la información residual (sociedades pendientes) separándola por provincias y localidades.
- **Segmentación por Tipo de Sociedad/Nicho:** Aplica filtros adicionales según el tipo de rubro o sociedad.

### 3. Extracción (`agente_scraping.py`)
- Utiliza **Playwright** (navegador asíncrono) para buscar la Razón Social y Provincia en Google Maps.
- Extrae números telefónicos expuestos de forma pública.
- Genera archivos `.xlsx` parciales con los números encontrados organizados por provincias.
- Implementa un guardado progresivo (batches de a 20) y controles Anti-Bot, funcionando de manera paralela con `asyncio`.

### 4. Enriquecimiento (`enriquecer_operadoras.py` y `consolidar_master.py`)
- Cruza los teléfonos scrapeados con registros nacionales y nomencladores geográficos para deducir la posible compañía telefónica a la que pertenecen.
- Consolida de manera automática todos los resultados exitosos en un archivo `MASTER_ENRIQUECIDOS.xlsx`.
- Aparta los datos sin resultados en un archivo `FALLIDOS.xlsx` para una posterior auditoría.

---

## 🚀 Instalación y Uso

### Opción A: Bot Orquestador (Recomendada)
La forma ideal de utilizar este proyecto es a través del bot de Telegram en modo *Always-On*.
1. Crea un archivo `.env` en la raíz del proyecto y define tu token:
   ```env
   TELEGRAM_BOT_TOKEN="TU_TOKEN_AQUI"
   ```
2. Inicia el entorno mediante Docker:
   ```bash
   docker-compose up -d
   ```
3. Desde tu aplicación de Telegram, envía los comandos:
   - `/start` o `/menu`: Despliega el panel de control interactivo para iniciar la fase de Scraping o la de Enriquecimiento/Consolidación masiva.
   - `/detener`: Emite un comando seguro (Graceful Shutdown) que ordenará a todos los procesos guardar su progreso y detenerse antes de iniciar un nuevo lote de búsquedas, evitando así corromper los archivos de Excel.
   - `/cancelar`: Para cancelar cualquier configuración del menú en curso.

### Opción B: Ejecución Manual en Terminal
Si lo prefieres, también es posible correr los flujos individualmente directamente en el contenedor Docker:

```bash
# 1- LIMPIEZA
docker-compose run --rm data-processor python src/Limpieza.py

# 2- TRANSFORMACIÓN
docker-compose run --rm data-processor python src/segmentacion.py

# 3- EXTRACCIÓN
docker-compose run --rm data-processor python src/agente_scraping.py --provincia "CORDOBA" --localidad "CAPITAL"

# 4- ENRIQUECIMIENTO
docker-compose run --rm data-processor python src/enriquecer_operadoras.py --provincia "CORDOBA"
```

---

## ⚖️ Cuestiones Legales y de Cumplimiento (Disclaimer)

- **Datos de Carácter Público:** La información extraída y procesada mediante este pipeline proviene exclusivamente de fuentes de acceso libre y público (Registro Nacional de Sociedades y fichas públicas de negocios en Google Maps). Este sistema no accede a bases de datos privadas ni vulnera mecanismos de autenticación o seguridad.
- **Términos de Servicio (ToS):** Las herramientas de web scraping deben utilizarse con responsabilidad. La ejecución reiterada de búsquedas masivas podría incumplir los Términos de Servicio de Google u otros motores. Por ello, este sistema implementa retardos (delays), concurrencia limitada y *User-Agents* aleatorios para simular el comportamiento de un usuario humano ("Tráfico Orgánico"). 
- **Privacidad y Datos Personales:** Los números telefónicos extraídos están asociados a entidades corporativas, PyMEs o profesionales en su calidad comercial. No obstante, el usuario de esta herramienta se hace totalmente responsable de utilizar los datos compilados (ej. envío de SMS, WhatsApp, o Call Center) en estricto cumplimiento con las leyes de protección de datos vigentes (ej. Ley de Protección de Datos Personales en Argentina, Registro "No Llame").

> **Aviso Importante:** Al utilizar este repositorio, asumes la responsabilidad total de sus efectos y garantizas que se empleará con un fin legítimo, respetando las leyes nacionales de telecomunicaciones.
