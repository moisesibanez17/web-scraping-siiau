#!/usr/bin/env python3
"""
agendador_siiau_bot.py — Bot de Cupos interactivo para SIIAU Clásico.
Intenta agendar uno o varios NRCs repetidamente hasta confirmar su registro.
"""

import os
import sys
import time
import logging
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


def ejecutar_bot(nrcs_objetivo: list[str], intervalo: float = 12.0):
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
    intentos = 0

    # Copia de los NRCs que nos faltan agendar
    nrcs_pendientes = list(nrcs_objetivo)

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

            # 2. Consultar el horario actual del alumno
            print(f" 📅 Consultando horario en siiauescolar...")
            horario = acciones.obtener_horario_actual()
            
            # Verificar si algún NRC pendiente ya fue registrado con éxito
            nrcs_en_horario = {m["nrc"] for m in horario}
            
            nrcs_ya_registrados = [n for n in nrcs_pendientes if n in nrcs_en_horario]
            for nrc in nrcs_ya_registrados:
                print(f"  {GREEN}🎉 ¡Confirmado! El NRC {nrc} ya está registrado en tu horario.{RESET}")
                nrcs_pendientes.remove(nrc)

            # Si ya se registraron todos, terminar
            if not nrcs_pendientes:
                print(f"\n{GREEN}🏆 ¡Felicidades! Todos tus NRCs objetivo han sido agendados.{RESET}")
                print(f"{GREEN}Terminando ejecución con éxito.{RESET}\n")
                break

            # 3. Intentar registrar los NRCs restantes
            print(f" ⚡ Intentando inscribir NRCs faltantes: {nrcs_pendientes}")
            res = acciones.agendar_materias(nrcs_pendientes)

            if res.exito:
                print(f"  {GREEN}✓ Solicitud de registro procesada.{RESET}")
                print(f"  {CYAN}Mensaje del servidor:{RESET} {res.mensaje}")
            else:
                print(f"  {RED}⚠ Rechazado por SIIAU:{RESET} {res.mensaje}")

        except SiiauAuthenticationError as e:
            print(f"  {RED}❌ Error de autenticación:{RESET} {e}")
            print("  Verifica tus credenciales en el .env.")
            break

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

        # Esperar para el siguiente intento
        print(f" {BLUE}⏱ Esperando {intervalo}s para el siguiente intento...{RESET}")
        time.sleep(intervalo)

    client.cerrar()


def main():
    if len(sys.argv) > 1:
        # Si se pasan parámetros por CLI (ej: python3 agendador_siiau_bot.py 213477,216499)
        nrcs_arg = sys.argv[1]
        nrcs = [n.strip() for n in nrcs_arg.split(",") if n.strip()]
        ejecutar_bot(nrcs)
    else:
        # Modo interactivo
        print("=====================================================")
        print("   Auto-Inscripción de Cupos (Bot) — SIIAU Clásico")
        print("=====================================================")
        nrcs_str = input("Ingresa los NRCs a agendar (separados por comas): ").strip()
        nrcs = [n.strip() for n in nrcs_str.split(",") if n.strip()]
        
        if not nrcs:
            print("❌ No ingresaste ningún NRC.")
            return

        try:
            intervalo_str = input("Intervalo de reintento en segundos (por defecto 12): ").strip()
            intervalo = float(intervalo_str) if intervalo_str else 12.0
        except ValueError:
            print("⚠️ Valor inválido. Usando 12 segundos por defecto.")
            intervalo = 12.0

        ejecutar_bot(nrcs, intervalo)


if __name__ == "__main__":
    main()
