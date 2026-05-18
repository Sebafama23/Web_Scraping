import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import os
import subprocess
import pandas as pd
import threading
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not TOKEN or TOKEN == "AQUI_TU_TOKEN":
    print("Por favor, asigna TELEGRAM_BOT_TOKEN en el archivo .env")
    exit(1)

bot = telebot.TeleBot(TOKEN)
user_states = {} 
DIR_PROVINCIAS = "data/clean/SOCIEDADES_POR_PROVINCIA"

def obtener_provincias():
    if not os.path.exists(DIR_PROVINCIAS):
        return []
    archivos = os.listdir(DIR_PROVINCIAS)
    return [f.replace('.csv', '') for f in archivos if f.endswith('.csv')]

@bot.message_handler(commands=['cancelar'])
def cancel_operation(message):
    chat_id = message.chat.id
    if chat_id in user_states:
        del user_states[chat_id]
        bot.reply_to(message, "🛑 Operación cancelada. Puedes volver a empezar enviando /start en cualquier momento.")
    else:
        bot.reply_to(message, "No hay ninguna configuración en curso para cancelar.")

@bot.message_handler(commands=['detener'])
def stop_operation(message):
    with open("stop.flag", "w") as f:
        f.write("stop")
    bot.reply_to(message, "🛑 Solicitud de detención recibida. Frenando procesos activos de forma segura...")

@bot.message_handler(commands=['start', 'menu'])
def send_welcome(message):
    markup = InlineKeyboardMarkup(row_width=1)
    btn1 = InlineKeyboardButton("🔎 1. Correr Scraping", callback_data="flujo_scrapear")
    btn2 = InlineKeyboardButton("📊 2. Enriquecer, Consolidar y Limpiar Queue", callback_data="flujo_enriquecer")
    markup.add(btn1, btn2)
    bot.send_message(
        message.chat.id, 
        "🤖 **Panel de Control de Ciclo de Datos**\n\nElige qué acción deseas ejecutar (envía /cancelar para interrumpir):", 
        reply_markup=markup, 
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data in ["flujo_scrapear", "flujo_enriquecer"])
def handle_menu(call):
    flujo = call.data
    chat_id = call.message.chat.id
    
    bot.answer_callback_query(call.id)
    
    provincias = obtener_provincias()
    if not provincias:
        bot.send_message(chat_id, "❌ No encontré archivos procesados disponibles en `SOCIEDADES_POR_PROVINCIA`. Acaso ya consumiste la cola?", parse_mode="Markdown")
        return
        
    user_states[chat_id] = {"step": 1, "flujo": flujo}
    
    modo = "Scrapear" if flujo == "flujo_scrapear" else "Enriquecer la Provincia y Actualizar Master"
    
    if flujo == "flujo_enriquecer":
        text = f"⚙️ Has elegido el flujo: **{modo}**.\n\nEscribe \"todos\" para impactar Argentina entera iterativamente, o textualmente el nombre de la Provincia en la que deseas impactar:\n\n{', '.join(provincias)}"
    else:
        text = f"⚙️ Has elegido el flujo: **{modo}**.\n\nEscribe textualmente el nombre de la Provincia en la que deseas impactar:\n\n{', '.join(provincias)}"
        
    bot.send_message(chat_id, text, parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.chat.id in user_states and user_states[m.chat.id]["step"] == 1)
def handle_provincia(message):
    chat_id = message.chat.id
    prov = message.text.strip().upper()
    provincias = obtener_provincias()
    flujo = user_states[chat_id]["flujo"]
    
    # Manejamos el atajo para correr Argentina entera iterativamente
    if flujo == "flujo_enriquecer" and prov == "TODOS":
        user_states[chat_id]["provincia"] = "TODOS"
        user_states[chat_id]["step"] = 2
        user_states[chat_id]["localidad"] = ""
        confirmar_lanzamiento(message, chat_id, "TODOS", "", flujo)
        return
    
    if prov not in [p.upper() for p in provincias]:
        bot.reply_to(message, f"❌ Provincia '{prov}' no encontrada. Disponibles:\n{', '.join(provincias)}")
        return
        
    prov_correcta = next(p for p in provincias if p.upper() == prov)
    user_states[chat_id]["provincia"] = prov_correcta
    user_states[chat_id]["step"] = 2
    
    bot.reply_to(message, f"✅ Configurado a Provincia: {prov_correcta}.\n\n¿Quieres afectar a una localidad restringida (escribe su nombre original) o procesar/consolidar absolutamente toda la provincia (escribe `TODA`)?")

@bot.message_handler(func=lambda m: m.chat.id in user_states and user_states[m.chat.id]["step"] == 2)
def handle_localidad(message):
    chat_id = message.chat.id
    loc = message.text.strip().upper()
    prov = user_states[chat_id]["provincia"]
    flujo = user_states[chat_id]["flujo"]
    
    if loc == "TODA":
        user_states[chat_id]["localidad"] = ""
        confirmar_lanzamiento(message, chat_id, prov, "", flujo)
    else:
        archivo = os.path.join(DIR_PROVINCIAS, f"{prov}.csv")
        try:
            df = pd.read_csv(archivo, usecols=['dom_legal_localidad'])
            localidades_validas = df['dom_legal_localidad'].dropna().astype(str).str.strip().str.upper().unique()
            if loc not in localidades_validas:
                muestra = ", ".join(localidades_validas[:10])
                bot.reply_to(message, f"❌ Localidad '{loc}' no existe en la base residual de {prov}.\nEjemplos válidos: {muestra}...\nReescríbela o envía TODA.")
                return
                
            user_states[chat_id]["localidad"] = loc
            confirmar_lanzamiento(message, chat_id, prov, loc, flujo)
        except Exception as e:
            bot.reply_to(message, f"Error validando localidades: {e}")

def confirmar_lanzamiento(message, chat_id, prov, loc, flujo):
    if flujo == "flujo_scrapear":
        msg = f"🚀 ¡Motor Scraping despegando para {prov}"
    else:
        msg = f"🗃️ ¡Motor Backoffice de Consolidación Múltiple arrancando para {prov}"
    
    msg += f" en localidad {loc}!" if loc else "!"
    bot.reply_to(message, msg + "\n\nEl bot ejecutará estos algoritmos en segundo plano. ¡Puedes seguir interactuando o usar /detener para cancelar!")
    
    # Limpiamos el estado del usuario para que pueda lanzar otra cosa si quiere
    if chat_id in user_states:
        del user_states[chat_id]
    
    t = threading.Thread(target=ejecutar_flujo, args=(prov, loc, flujo))
    t.start()

def ejecutar_flujo(prov, loc, flujo):
    if flujo == "flujo_scrapear":
        print(f"\n[ORQUESTADOR] Iniciando Pipeline Parcial Phase 1 / Scraping - {prov} | {loc}")
        cmd = ["python", "src/agente_scraping.py", "--provincia", prov]
        if loc: cmd.extend(["--localidad", loc])
        
        print(f"-> Ejecutando: {' '.join(cmd)}")
        subprocess.run(cmd)
        print("✅ Fase de Scraping finalizada exitosamente.")
        
    elif flujo == "flujo_enriquecer":
        print(f"\n[ORQUESTADOR] Iniciando Pipeline Avanzado Recursivo - {prov} | {loc}")
        
        if prov == "TODOS":
            import glob
            archivos_scraping = glob.glob("data/clean/SOCIEDADES_SCRAPEADAS/RESULTADOS_SCRAPING_*.xlsx")
            if not archivos_scraping:
                print("❌ No hay archivos scrapeados pre-existentes para enriquecer.")
            else:
                for arch in archivos_scraping:
                    # Verificar si se pidió detener
                    if os.path.exists("stop.flag"):
                        print("🛑 Procesamiento interrumpido por solicitud del usuario.")
                        os.remove("stop.flag")
                        return

                    basename = os.path.basename(arch)
                    prov_loc = basename.replace("RESULTADOS_SCRAPING_", "").replace(".xlsx", "")
                    
                    cmd_enriquecer = ["python", "src/enriquecer_operadoras.py", "--provincia", prov_loc]
                    cmd_consolidar = ["python", "src/consolidar_master.py", "--provincia", prov_loc]
                    
                    print(f"\n---> Enriqueciendo y consolidando lote: {prov_loc} <---")
                    res = subprocess.run(cmd_enriquecer)
                    if res.returncode == 0:
                        subprocess.run(cmd_consolidar)
                    else:
                        print(f"⚠️ Atención: Falló la fase de Enriquecimiento para {prov_loc}. Saltando al siguiente...")
                        
            print("\n-> Ejecutando Limpieza.py global (Inyectando en master la lista negra)")
            subprocess.run(["python", "src/Limpieza.py"])
            
            print("-> Ejecutando segmentacion.py (Refrescando las 24 colas de trabajo provinciales)")
            subprocess.run(["python", "src/segmentacion.py"])
            
            print("\n✅ ¡Ciclo MULTIPLE y global finalizado exitosamente! Queue local y masters depurados.")
        else:
            cmd_enriquecer = ["python", "src/enriquecer_operadoras.py", "--provincia", prov]
            cmd_consolidar = ["python", "src/consolidar_master.py", "--provincia", prov]
            if loc:
                cmd_enriquecer.extend(["--localidad", loc])
                cmd_consolidar.extend(["--localidad", loc])
                
            print(f"-> 1/4: Ejecutando Enriquecimiento Operadoras: {' '.join(cmd_enriquecer)}")
            res = subprocess.run(cmd_enriquecer)
            
            if res.returncode == 0:
                print(f"-> 2/4: Consolidando a Masters y purgando excels tempranos: {' '.join(cmd_consolidar)}")
                subprocess.run(cmd_consolidar)
                
                print("-> 3/4: Ejecutando Limpieza.py para descartar los nuevos masters de la base original")
                subprocess.run(["python", "src/Limpieza.py"])
                
                print("-> 4/4: Ejecutando segmentacion.py para recrear las CSVs provinciales de trabajo en blanco")
                subprocess.run(["python", "src/segmentacion.py"])
                
                print("\n✅ ¡Ciclo completo de limpieza y consolidación finalizado exitosamente! Queue local reestablecida.")
            else:
                print("❌ Hubo un error en el enriquecimiento inicial. Se paraliza la actualización para no corromper la cola de trabajo.")

if __name__ == "__main__":
    print("Iniciando Bot Orquestador Dual. Esperando comandos en Telegram...")
    bot.infinity_polling()
