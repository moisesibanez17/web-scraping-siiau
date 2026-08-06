#!/usr/bin/env python3
"""
agendador_siiau_bot.py — Bot de Cupos interactivo para SIIAU Clásico.
Intenta agendar uno o varios NRCs repetidamente hasta confirmar su registro.
"""

import os
import sys
import time
import logging
import httpx
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from src.siiau.client import SiiauClient
from src.siiau.actions import SiiauAcciones
from src.siiau.models import CredencialesSiiau
from src.siiau.exceptions import (
    SiiauError,
    SiiauAuthenticationError,
    SiiauSessionExpiredError,
    SiiauNetworkError,
    SiiauActionFailedError,
    SiiauAgendaClosedError,
)

# Colores ANSI para la terminal
RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
BLUE = "\033[34m"

# Configurar logging simplificado en consola
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("siiau_bot")


def enviar_notificacion_ntfy(titulo: str, mensaje: str, tags: str = "", prioridad: str = "default"):
    """Envia una notificacion push al canal configurado en NTFY_TOPIC."""
    topic = os.getenv("NTFY_TOPIC")
    if not topic:
        return
    
    # Función para limpiar headers a ASCII puro para evitar excepciones del estándar HTTP
    def limpiar_header(texto: str) -> str:
        import unicodedata
        # Reemplazar manualmente caracteres comunes del español
        texto_limpio = (
            texto.replace("¡", "")
                 .replace("¿", "")
                 .replace("ñ", "n")
                 .replace("Ñ", "N")
                 .replace("á", "a")
                 .replace("é", "e")
                 .replace("í", "i")
                 .replace("ó", "o")
                 .replace("ú", "u")
                 .replace("Á", "A")
                 .replace("É", "E")
                 .replace("Í", "I")
                 .replace("Ó", "O")
                 .replace("Ú", "U")
        )
        normalized = unicodedata.normalize('NFKD', texto_limpio)
        return normalized.encode('ascii', 'ignore').decode('ascii')
    
    headers = {
        "Title": limpiar_header(titulo),
        "Priority": prioridad,
    }
    if tags:
        headers["Tags"] = tags
        
    try:
        # Codificamos a UTF-8 el mensaje para evitar problemas de caracteres
        httpx.post(
            f"https://ntfy.sh/{topic}",
            headers=headers,
            content=mensaje.encode("utf-8"),
            timeout=5.0
        )
    except Exception as e:
        logger.warning(f"No se pudo enviar la notificación a ntfy: {e}")


def ejecutar_bot(nrcs_objetivo: list[str], intervalo: float = 12.0, nrc_a_clave: dict[str, str] = None):
    load_dotenv()
    codigo = os.getenv("LEO_CODIGO") or os.getenv("CODIGO")
    nip = os.getenv("LEO_NIP") or os.getenv("NIP")

    if not codigo or not nip:
        print(f"\n{RED}❌ Error: No se encontraron credenciales en el archivo .env (CODIGO y NIP){RESET}")
        return

    nrcs_objetivo = [n.strip() for n in nrcs_objetivo if n.strip()]
    if not nrcs_objetivo:
        print(f"\n{RED}❌ Error: No se proporcionaron NRCs válidos.{RESET}")
        return

    print(f"\n{BLUE}====================================================={RESET}")
    print(f"       {BOLD}🤖 BOT DE CUPOS SIIAU CLÁSICO ACTIVADO 🤖{RESET}")
    print(f"{BLUE}====================================================={RESET}")
    print(f" {CYAN}• Alumno:{RESET} {codigo}")
    print(f" {CYAN}• NRCs a registrar:{RESET} {', '.join(nrcs_objetivo)}")
    print(f" {CYAN}• Intervalo entre intentos:{RESET} {intervalo} segundos")
    print(f"{BLUE}-----------------------------------------------------{RESET}")

    client = SiiauClient(timeout=15.0)
    acciones = SiiauAcciones(client)

    # Sobreescribir variables escolares por defecto desde el .env si están definidas
    env_carrera = os.getenv("SIIAU_CARRERA") or os.getenv("CARRERA")
    if env_carrera:
        acciones._majrp = env_carrera.strip()
    env_ciclo = os.getenv("SIIAU_CICLO") or os.getenv("CICLO")
    if env_ciclo:
        acciones._ciclop = env_ciclo.strip()
    env_centro = os.getenv("SIIAU_CENTRO") or os.getenv("CENTRO")
    if env_centro:
        acciones._cup = env_centro.strip()

    if not nrc_a_clave:
        nrc_a_clave = {}

    intentos = 0

    # Copia de los NRCs que nos faltan agendar
    nrcs_pendientes = list(nrcs_objetivo)

    # Estado de notificaciones de agenda
    notif_agenda_cerrada_enviada = False
    notif_agenda_abierta_enviada = False

    # Notificar inicio del bot
    enviar_notificacion_ntfy(
        "Bot de Cupos SIIAU",
        f"Iniciando monitoreo de los NRCs: {', '.join(nrcs_objetivo)}\nIntervalo: {intervalo}s",
        tags="robot,mag"
    )

    while nrcs_pendientes:
        intentos += 1
        print(f"\n{BOLD}[Intento #{intentos}]{RESET} {YELLOW}Verificando estado...{RESET}")

        try:
            # 1. Asegurar sesión iniciada en SIIAU principal
            if not client.sesion.esta_activa:
                print(f" 🌐 Conectando e iniciando sesión en SIIAU...")
                creds = CredencialesSiiau(codigo=codigo, nip=nip)
                client.iniciar_sesion(creds)
                print(f"  {GREEN}✓ Sesión establecida con éxito.{RESET}")

            # 2. Consultar el horario actual del alumno (si la agenda está abierta)
            agenda_abierta = True
            try:
                print(f" 📅 Consultando horario en siiauescolar...")
                horario = acciones.obtener_horario_actual()
                
                # Si logramos consultar el horario, la agenda está abierta
                if not notif_agenda_abierta_enviada:
                    enviar_notificacion_ntfy(
                        "Agenda Abierta - ¡Inscripciones Activas!",
                        "¡Tu agenda de inscripción de SIIAU se ha abierto! Iniciando inscripciones de cupos libres y alertas push en tiempo real.",
                        tags="unlock,tada,fire",
                        prioridad="urgent"
                    )
                    notif_agenda_abierta_enviada = True
                    notif_agenda_cerrada_enviada = False
                
                # Verificar si algún NRC pendiente ya fue registrado con éxito
                nrcs_en_horario = {m["nrc"] for m in horario}
                
                nrcs_ya_registrados = [n for n in nrcs_pendientes if n in nrcs_en_horario]
                for nrc in nrcs_ya_registrados:
                    print(f"  {GREEN}🎉 ¡Confirmado! El NRC {nrc} ya está registrado en tu horario.{RESET}")
                    enviar_notificacion_ntfy(
                        "NRC Agendado con Exito",
                        f"La materia con NRC {nrc} ha sido confirmada en tu horario.",
                        tags="tada,books",
                        prioridad="high"
                    )
                    nrcs_pendientes.remove(nrc)
            except SiiauAgendaClosedError:
                agenda_abierta = False
                print(f"  {YELLOW}ℹ Estatus: Tu agenda de inscripción clásica está cerrada en este momento.{RESET}")
                print("  El bot continuará con el monitoreo público de cupos en segundo plano.")
                
                if not notif_agenda_cerrada_enviada:
                    enviar_notificacion_ntfy(
                        "Agenda Cerrada - Monitoreo Silencioso",
                        "Tu agenda de inscripción está cerrada. El bot está monitoreando cupos de forma silenciosa para evitar spam en tu celular.",
                        tags="sleeping,lock",
                        prioridad="default"
                    )
                    notif_agenda_cerrada_enviada = True
                    notif_agenda_abierta_enviada = False

            # Si ya se registraron todos, terminar
            if not nrcs_pendientes:
                print(f"\n{GREEN}🏆 ¡Felicidades! Todos tus NRCs objetivo han sido agendados.{RESET}")
                print(f"{GREEN}Terminando ejecución con éxito.{RESET}\n")
                enviar_notificacion_ntfy(
                    "Auto-Inscripcion Completada",
                    f"Todos tus NRCs objetivo ({', '.join(nrcs_objetivo)}) han sido agendados exitosamente.",
                    tags="trophy,mortar_board",
                    prioridad="high"
                )
                break

            # 3. Consultar cupos de los NRCs pendientes en el catálogo público (Optimizado a una sola petición)
            print(f" 🔍 Consultando cupos en catálogo de oferta clásica...")
            nrcs_con_cupo = []
            
            carrera_a_buscar = acciones._majrp if acciones._majrp else ""
            
            nrcs_con_clave = [n for n in nrcs_pendientes if n in nrc_a_clave]
            nrcs_sin_clave = [n for n in nrcs_pendientes if n not in nrc_a_clave]
            
            mapa_oferta = {}
            
            # Fase A: Consultar los NRCs que tienen clave mapeada de forma directa y ultra rápida
            for nrc in nrcs_con_clave:
                clave = nrc_a_clave[nrc]
                info = acciones.consultar_cupos_nrc(nrc, ciclo=acciones._ciclop, centro=acciones._cup, clave=clave)
                if "error" not in info:
                    mapa_oferta[nrc] = info
                else:
                    print(f"  {RED}⚠ [NRC {nrc}] Error al buscar por clave '{clave}': {info['error']}{RESET}")
            
            # Fase B: Para los NRCs sin clave, usar la optimización de listado por carrera/centro general
            if nrcs_sin_clave:
                oferta_carrera = acciones.consultar_oferta_clasica(
                    ciclo=acciones._ciclop, centro=acciones._cup, carrera=carrera_a_buscar
                )
                mapa_carrera = {m["nrc"]: m for m in oferta_carrera}
                
                # Integrar los encontrados en su carrera
                for nrc in nrcs_sin_clave:
                    if nrc in mapa_carrera:
                        mapa_oferta[nrc] = mapa_carrera[nrc]
                
                # Fallback: buscar en la oferta general de todo el centro
                nrcs_faltantes = [n for n in nrcs_sin_clave if n not in mapa_oferta]
                if nrcs_faltantes and carrera_a_buscar:
                    print(f"   ℹ Buscando {len(nrcs_faltantes)} NRCs fuera de la carrera '{carrera_a_buscar}' en la oferta general...")
                    oferta_general = acciones.consultar_oferta_clasica(
                        ciclo=acciones._ciclop, centro=acciones._cup, carrera=""
                    )
                    mapa_general = {m["nrc"]: m for m in oferta_general}
                    for nrc in nrcs_faltantes:
                        if nrc in mapa_general:
                            mapa_oferta[nrc] = mapa_general[nrc]
            
            for nrc in nrcs_pendientes:
                if nrc not in mapa_oferta:
                    print(f"  {RED}⚠ [NRC {nrc}] Error: No se encontró en la oferta de este ciclo.{RESET}")
                    continue
                    
                info = mapa_oferta[nrc]
                disp = info["disponibles"]
                maximo = info["maximo"]
                materia = info["materia"]
                
                if disp > 0:
                    print(f"  {GREEN}🔥 [NRC {nrc}] {materia}: {disp}/{maximo} cupos disponibles! (¡CUPO LIBRE!){RESET}")
                    nrcs_con_cupo.append(nrc)
                    # Enviar alerta push inmediata solo si la agenda está abierta para evitar spam al celular
                    if agenda_abierta:
                        enviar_notificacion_ntfy(
                            "Cupo Detectado",
                            f"¡Se liberó un cupo para {materia} (NRC {nrc})! Intentando inscripción inmediata...",
                            tags="bell,zap",
                            prioridad="high"
                        )
                else:
                    print(f"  {CYAN}• [NRC {nrc}] {materia}: {disp}/{maximo} cupos disponibles (Lleno){RESET}")
            
            # 4. Intentar registrar solo los que tienen cupo libre detectado
            if nrcs_con_cupo:
                if not agenda_abierta:
                    print(f"  {YELLOW}⚠ ¡Cupo libre detectado para {nrcs_con_cupo}! Sin embargo, tu agenda de inscripción está cerrada actualmente. Esperando a que abra...{RESET}")
                else:
                    print(f" ⚡ Cupos libres detectados. Solicitando registro para: {nrcs_con_cupo}")
                    res = acciones.agendar_materias(nrcs_con_cupo)
                    if res.exito:
                        print(f"  {GREEN}✓ Solicitud de registro enviada. En el siguiente ciclo validaremos si se agendó en tu horario.{RESET}")
                    else:
                        print(f"  {RED}⚠ Rechazado por el portal: {res.mensaje}{RESET}")
            else:
                print(f"  {YELLOW}ℹ No se detectaron cupos disponibles para ningún NRC. Esperando...{RESET}")


        except SiiauSessionExpiredError:
            print(f"  {YELLOW}⚠ La sesión expiró o fue cerrada por el servidor. Reconectando en la siguiente iteración...{RESET}")
            client.cerrar()
            client.sesion.jsessionid = "" # forzar reconexión
            time.sleep(2.0)
            continue

        except (SiiauNetworkError, SiiauActionFailedError) as e:
            print(f"  {RED}⚠ Error de conexión o servidor lento:{RESET} {e}")
            print(f"  Esperando {intervalo * 2} segundos antes de reintentar...")
            time.sleep(intervalo * 2)
            continue

        except Exception as e:
            print(f"  {RED}💥 Error inesperado:{RESET} {e}")
            import traceback
            traceback.print_exc()
            enviar_notificacion_ntfy(
                "Bot Detenido - Error Inesperado",
                f"Ocurrió un error grave en la ejecución del bot: {e}",
                tags="boom,warning",
                prioridad="urgent"
            )

        # Esperar para el siguiente intento
        print(f" {BLUE}⏱ Esperando {intervalo}s para el siguiente intento...{RESET}")
        time.sleep(intervalo)

    client.cerrar()


def cargar_nrcs_desde_json(ruta_archivo: str = "materias.json") -> tuple[list[str], dict[str, str]]:
    """Carga una lista de NRCs y su respectivo mapeo nrc-clave desde un archivo JSON."""
    import json
    if os.path.exists(ruta_archivo):
        try:
            with open(ruta_archivo, "r", encoding="utf-8") as f:
                datos = json.load(f)
                
                nrcs = []
                nrc_a_clave = {}
                
                if isinstance(datos, list):
                    for elem in datos:
                        if isinstance(elem, dict) and "nrc" in elem:
                            nrc = str(elem["nrc"]).strip()
                            nrcs.append(nrc)
                            if "clave" in elem:
                                nrc_a_clave[nrc] = str(elem["clave"]).strip()
                        elif isinstance(elem, (str, int)):
                            nrcs.append(str(elem).strip())
                            
                    return [n for n in nrcs if n], nrc_a_clave
        except Exception as e:
            logger.warning(f"No se pudo leer {ruta_archivo}: {e}")
    return [], {}



def main():
    nrcs = []
    nrc_a_clave = {}
    
    # Soporte para modo no interactivo (ej. Heroku o segundo plano sin TTY)
    es_interactivo = sys.stdin.isatty() and os.getenv("NON_INTERACTIVE") != "true"
    
    if len(sys.argv) > 1:
        # Si se pasan parámetros por CLI (ej: python3 agendador_siiau_bot.py 213477,216499)
        nrcs_arg = sys.argv[1]
        nrcs = [n.strip() for n in nrcs_arg.split(",") if n.strip()]
        
        # Intentar poblar nrc_a_clave desde materias.json para los NRCs pasados por CLI
        _, json_map = cargar_nrcs_desde_json("materias.json")
        for n in nrcs:
            if n in json_map:
                nrc_a_clave[n] = json_map[n]
    else:
        # Intentar cargar desde materias.json por defecto
        nrcs_json, nrc_a_clave_json = cargar_nrcs_desde_json("materias.json")
        
        if not es_interactivo:
            # Modo no interactivo (Heroku/Dyno)
            if nrcs_json:
                nrcs = nrcs_json
                nrc_a_clave = nrc_a_clave_json
                print(f"🤖 [No-Interactivo] Cargando {len(nrcs)} NRCs desde materias.json automáticamente...")
            else:
                print("❌ [No-Interactivo] Error: materias.json no encontrado y no se suministraron NRCs por CLI.")
                return
        else:
            # Modo interactivo (consola tradicional del usuario)
            print("=====================================================")
            print("   Auto-Inscripción de Cupos (Bot) — SIIAU Clásico")
            print("=====================================================")
            
            if nrcs_json:
                resp = input(f"Se detectó 'materias.json' con {len(nrcs_json)} NRCs: {', '.join(nrcs_json)}.\n¿Deseas usarlos? (S/n): ").strip().lower()
                if resp in ("", "s", "si", "y", "yes"):
                    nrcs = nrcs_json
                    nrc_a_clave = nrc_a_clave_json
                else:
                    nrc_a_clave = {}

            # Si no se detectó o el usuario no quiso usar materias.json
            if not nrcs:
                nrcs_str = input("Ingresa los NRCs a agendar (separados por comas): ").strip()
                nrcs = [n.strip() for n in nrcs_str.split(",") if n.strip()]
                nrc_a_clave = {}
        
    if not nrcs:
        print("❌ No ingresaste ningún NRC.")
        return

    # Determinar intervalo de reintento
    intervalo = 12.0
    env_intervalo = os.getenv("BOT_INTERVALO")
    if env_intervalo:
        try:
            intervalo = float(env_intervalo)
        except ValueError:
            pass

    if es_interactivo:
        try:
            intervalo_str = input(f"Intervalo de reintento en segundos (por defecto {intervalo}): ").strip()
            if intervalo_str:
                intervalo = float(intervalo_str)
        except ValueError:
            print(f"⚠️ Valor inválido. Usando {intervalo} segundos.")
    else:
        print(f"🤖 [No-Interactivo] Usando intervalo de reintento: {intervalo} segundos...")

    ejecutar_bot(nrcs, intervalo, nrc_a_clave)


if __name__ == "__main__":
    main()
