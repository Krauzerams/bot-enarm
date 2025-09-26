import logging
import sqlite3
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from collections import defaultdict
import statistics
import os

# Configurar logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Token (ahora con variable de entorno para seguridad)
TOKEN = os.environ.get('TOKEN', '8120650956:AAFSsjCI18IiJUHeiukIPgdGb5QE920H3Q0')

# Plazas ENARM 2024 (Mexicanas + Extranjeras)
LUGARES_ESPECIALIDAD = {
    "Anatomía Patológica": 154,
    "Anestesiología": 1867,
    "Audiología, Otoneurología y Foniatría": 39,
    "Calidad de la Atención Clínica": 125,
    "Cirugía General": 1895,
    "Epidemiología": 382,
    "Genética Médica": 51,
    "Geriatría": 350,
    "Ginecología y Obstetricia": 1534,
    "Imagenología Diagnóstica y Terapéutica": 642,
    "Medicina de la Actividad Física y Deportiva": 15,
    "Medicina de Rehabilitación": 179,
    "Medicina de Urgencias": 2332,
    "Medicina del Trabajo y Ambiental": 275,
    "Medicina Familiar": 2500,
    "Medicina Interna": 2338,
    "Medicina Nuclear e Imagenología Molecular": 29,
    "Medicina Paliativa": 4,
    "Medicina Preventiva": 15,
    "Neumología": 144,
    "Oftalmología": 301,
    "Otorrinolaringología y Cirugía de Cabeza y Cuello": 140,
    "Patología Clínica": 51,
    "Pediatría": 1702,
    "Psiquiatría": 353,
    "Radio Oncología": 51,
    "Traumatología y Ortopedia": 1160
}

# Inicializar base de datos
def init_db():
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS registros
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  puntaje REAL,
                  especialidad TEXT,
                  fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

def agregar_registro(user_id, puntaje, especialidad):
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO registros (user_id, puntaje, especialidad) VALUES (?, ?, ?)",
              (user_id, puntaje, especialidad))
    conn.commit()
    conn.close()

def usuario_puede_registrar(user_id):
    """Verifica si un usuario ya registró datos recientemente"""
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM registros WHERE user_id = ?", (user_id,))
    count = c.fetchone()[0]
    conn.close()
    return count < 2  # Máximo 1 registros por usuario

def obtener_registros():
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id, puntaje, especialidad FROM registros")
    registros = [{"user_id": row[0], "puntaje": row[1], "especialidad": row[2]} for row in c.fetchall()]
    conn.close()
    return registros

def contar_registros_especialidad(especialidad):
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM registros WHERE especialidad = ?", (especialidad,))
    count = c.fetchone()[0]
    conn.close()
    return count

# Comandos del bot
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = """
👋 ¡Hola! Soy el bot de estadísticas ENARM 2024

📊 **Comandos disponibles:**
/registrar <puntaje> <especialidad> - Registra tu puntaje
/estadisticas - Muestra promedios y número de aspirantes
/ver <especialidad> - Consulta sin afectar estadísticas
/resumen - Vista general de todas las especialidades

📝 **Ejemplos:**
/registrar 85 "Medicina Familiar"
/ver Oftalmología
/estadisticas

⚠️ **Privacidad:** Los datos son anónimos y solo se comparten estadísticas agregadas.
    """
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

async def registrar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or len(context.args) < 2:
        await update.message.reply_text("❌ Formato: /registrar <puntaje> <especialidad>")
        return

    try:
        puntaje = float(context.args[0])
        especialidad = " ".join(context.args[1:]).title()

        if puntaje < 0 or puntaje > 100:
            await update.message.reply_text("❌ Puntaje debe ser entre 0-100")
            return

        if especialidad not in LUGARES_ESPECIALIDAD:
            await update.message.reply_text("❌ Especialidad no válida. Usa /resumen para ver opciones")
            return

        # Guardar en base de datos
        agregar_registro(update.effective_user.id, puntaje, especialidad)

        await update.message.reply_text(
            f"✅ **Registro exitoso!**\n📊 Puntaje: {puntaje}\n🎯 Especialidad: {especialidad}",
            parse_mode='Markdown'
        )

    except ValueError:
        await update.message.reply_text("❌ El puntaje debe ser un número")

async def estadisticas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    registros = obtener_registros()
    
    if not registros:
        await update.message.reply_text("📊 Aún no hay registros. ¡Sé el primero!")
        return

    especialidades_data = defaultdict(list)
    for registro in registros:
        especialidades_data[registro["especialidad"]].append(registro["puntaje"])

    mensaje = "📈 **ESTADÍSTICAS ENARM 2024** 📈\n\n"
    total_registros = len(registros)
    
    for especialidad, puntajes in sorted(especialidades_data.items()):
        cantidad = len(puntajes)
        promedio = sum(puntajes) / cantidad
        mediana = statistics.median(puntajes)
        lugares = LUGARES_ESPECIALIDAD.get(especialidad, 0)
        porcentaje = (cantidad / lugares * 100) if lugares > 0 else 0
        
        mensaje += f"**{especialidad}**\n"
        mensaje += f"💺 {lugares} plazas | 👥 {cantidad} registros ({porcentaje:.1f}%)\n"
        mensaje += f"📊 {promedio:.1f} | {mediana:.1f}\n"
        
        if cantidad >= lugares and lugares > 0:
            puntaje_corte = sorted(puntajes, reverse=True)[min(lugares, cantidad) - 1]
            mensaje += f"⚠️ Corte estimado: {puntaje_corte:.1f}\n"
        else:
            faltan = max(0, lugares - cantidad)
            mensaje += f"🔍 Faltan {faltan} registros\n"
        
        mensaje += "─" * 30 + "\n"

    mensaje += f"\n📋 **Total registros:** {total_registros}"
    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def ver_estadisticas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("🔍 Especifica especialidad: /ver Oftalmología")
        return

    especialidad = " ".join(context.args).title()
    
    if especialidad not in LUGARES_ESPECIALIDAD:
        await update.message.reply_text("❌ Especialidad no válida")
        return

    registros = obtener_registros()
    puntajes_especialidad = [r["puntaje"] for r in registros if r["especialidad"] == especialidad]
    
    if not puntajes_especialidad:
        await update.message.reply_text(f"📊 No hay registros para {especialidad} aún")
        return

    cantidad = len(puntajes_especialidad)
    promedio = sum(puntajes_especialidad) / cantidad
    mediana = statistics.median(puntajes_especialidad)
    lugares = LUGARES_ESPECIALIDAD[especialidad]

    mensaje = f"🔍 **Estadísticas de {especialidad}**\n\n"
    mensaje += f"👥 Aspirantes registrados: {cantidad}\n"
    mensaje += f"📊 Promedio actual: {promedio:.2f}\n"
    mensaje += f"📈 Mediana: {mediana:.2f}\n"
    
    if cantidad >= lugares:
        puntaje_corte = sorted(puntajes_especialidad, reverse=True)[lugares - 1]
        mensaje += f"⚠️ Corte estimado ({lugares} lugares): {puntaje_corte:.2f}\n"
    else:
        mensaje += f"🔍 Faltan {lugares - cantidad} registros para corte\n"
    
    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def resumen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mensaje = "🏥 **RESUMEN GENERAL - PLAZAS ENARM 2024** 🏥\n\n"
    registros = obtener_registros()
    
    for especialidad, plazas in sorted(LUGARES_ESPECIALIDAD.items(), key=lambda x: x[1], reverse=True):
        registros_especialidad = len([r for r in registros if r["especialidad"] == especialidad])
        porcentaje = (registros_especialidad / plazas * 100) if plazas > 0 else 0
        
        icono = "🔴" if porcentaje < 10 else "🟡" if porcentaje < 50 else "🟢"
        
        mensaje += f"{icono} **{especialidad}**\n"
        mensaje += f"   💺 {plazas} plazas | 👥 {registros_especialidad} registros\n"
        
        if registros_especialidad > 0:
            puntajes = [r["puntaje"] for r in registros if r["especialidad"] == especialidad]
            promedio = sum(puntajes) / len(puntajes)
            mensaje += f"   📊 Promedio: {promedio:.1f}\n"
        else:
            mensaje += "   📊 Sin registros aún\n"
        
        mensaje += "\n"

    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def limpiar_datos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando admin para limpiar datos (usar con cuidado)"""
    if update.effective_user.id != 1949285651:  
        await update.message.reply_text("❌ No autorizado")
        return
    
    conn = sqlite3.connect('enarm_bot.db')
    c = conn.cursor()
    c.execute("DELETE FROM registros")
    conn.commit()
    conn.close()
    
    await update.message.reply_text("✅ Datos limpiados")

def main():
    # Inicializar base de datos
    init_db()
    
    # Crear aplicación
    application = Application.builder().token(TOKEN).build()

    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("registrar", registrar))
    application.add_handler(CommandHandler("estadisticas", estadisticas))
    application.add_handler(CommandHandler("ver", ver_estadisticas))
    application.add_handler(CommandHandler("resumen", resumen))
    application.add_handler(CommandHandler("limpiar", limpiar_datos))

    print("🤖 Bot ENARM con base de datos iniciado...")
    application.run_polling()

if __name__ == "__main__":
    main()
