"""
agendador_dual.py — Consola interactiva para gestionar tu agenda en LEO y SIIAU tradicional.
"""

import sys
import getpass
import os
from pathlib import Path
from dotenv import load_dotenv

from src.leo import LeoClient, LeoAcciones, CredencialesLeo, LeoException
from src.siiau import SiiauClient, SiiauAcciones, CredencialesSiiau, SiiauError

def cargar_env() -> dict:
    """Carga variables del archivo .env."""
    load_dotenv()
    env_vars = {
        "codigo": os.getenv("LEO_CODIGO") or os.getenv("CODIGO"),
        "nip": os.getenv("LEO_NIP") or os.getenv("NIP")
    }
    return env_vars

def ejecutar_leo(codigo: str, nip: str):
    print("\n🦁 --- Conectando a LEO (Moderno) ---")
    client = LeoClient()
    acciones = LeoAcciones(client)
    try:
        client.iniciar_sesion(CredencialesLeo(codigo=codigo, nip=nip))
        print("✅ Conectado a LEO.")
        
        while True:
            print("\nAcciones LEO:")
            print("  1) Consultar Horario / Agenda")
            print("  2) Inscribir Materia (NRC)")
            print("  3) Dar de Baja Materia (NRC)")
            print("  4) Consultar Kardex")
            print("  0) Volver al menú principal")
            
            opc = input("Selecciona una opción: ").strip()
            if opc == "1":
                materias = acciones.obtener_horario_actual()
                print(f"\n📅 Materias agendadas ({len(materias)}):")
                for m in materias:
                    print(f"  - NRC: {m.nrc} | {m.clave} - {m.nombre} (Sec. {m.seccion})")
            elif opc == "2":
                nrc = input("Ingresa el NRC a agendar: ").strip()
                res = acciones.agendar_materia(nrc)
                if res.exito:
                    print(f"✅ Éxito: {res.mensaje}")
                else:
                    print(f"❌ Fallido: {res.mensaje}")
            elif opc == "3":
                nrc = input("Ingresa el NRC a dar de baja: ").strip()
                res = acciones.dar_baja_materia(nrc)
                if res.exito:
                    print(f"✅ Éxito: {res.mensaje}")
                else:
                    print(f"❌ Fallido: {res.mensaje}")
            elif opc == "4":
                kardex = acciones.consultar_kardex()
                print(f"\n📊 Kardex ({len(kardex)} entradas):")
                for k in kardex:
                    print(f"  - [{k.ciclo}] {k.clave_materia} - {k.materia}: {k.calificacion}")
            elif opc == "0":
                break
    except LeoException as e:
        print(f"❌ Error en LEO: {e}")
    finally:
        client.cerrar()

def ejecutar_siiau(codigo: str, nip: str):
    print("\n🏢 --- Conectando a SIIAU Clásico (Tradicional) ---")
    client = SiiauClient()
    acciones = SiiauAcciones(client)
    try:
        client.iniciar_sesion(CredencialesSiiau(codigo=codigo, nip=nip))
        print("✅ Conectado a SIIAU Tradicional.")
        
        while True:
            print("\nAcciones SIIAU Clásico:")
            print("  1) Consultar Horario / Lista de materias")
            print("  2) Inscribir Materias (Soporta múltiples NRCs separados por comas)")
            print("  3) Dar de Baja Materias (Soporta múltiples NRCs separados por comas)")
            print("  4) Lanzar Bot de Reintento de Cupos (Auto-Inscribir)")
            print("  0) Volver al menú principal")
            
            opc = input("Selecciona una opción: ").strip()
            if opc == "1":
                materias = acciones.obtener_horario_actual()
                print(f"\n📅 Materias en tu horario ({len(materias)}):")
                for m in materias:
                    print(f"  - NRC: {m['nrc']} | {m['clave']} - {m['nombre']} (Sec. {m['seccion']})")
            elif opc == "2":
                from agendador_siiau_bot import cargar_nrcs_desde_json
                nrcs = []
                nrcs_json = cargar_nrcs_desde_json("materias.json")
                if nrcs_json:
                    resp = input(f"Se detectó 'materias.json' con {len(nrcs_json)} NRCs. ¿Deseas usarlos? (S/n): ").strip().lower()
                    if resp in ("", "s", "si", "y", "yes"):
                        nrcs = nrcs_json
                
                if not nrcs:
                    nrcs_str = input("Ingresa los NRCs a agendar (ej: 216499,236322): ").strip()
                    nrcs = [n.strip() for n in nrcs_str.split(",") if n.strip()]

                if not nrcs:
                    print("❌ No se proporcionaron NRCs.")
                    continue
                res = acciones.agendar_materias(nrcs)
                if res.exito:
                    print(f"✅ Éxito: {res.mensaje}")
                else:
                    print(f"❌ Fallido: {res.mensaje}")
            elif opc == "3":
                nrcs_str = input("Ingresa los NRCs a dar de baja (ej: 216499,236322): ").strip()
                nrcs = [n.strip() for n in nrcs_str.split(",") if n.strip()]
                if not nrcs:
                    print("❌ No se proporcionaron NRCs.")
                    continue
                res = acciones.dar_baja_materias(nrcs)
                if res.exito:
                    print(f"✅ Éxito: {res.mensaje}")
                else:
                    print(f"❌ Fallido: {res.mensaje}")
            elif opc == "4":
                from agendador_siiau_bot import cargar_nrcs_desde_json, ejecutar_bot
                nrcs = []
                nrcs_json = cargar_nrcs_desde_json("materias.json")
                if nrcs_json:
                    resp = input(f"Se detectó 'materias.json' con {len(nrcs_json)} NRCs. ¿Deseas usarlos? (S/n): ").strip().lower()
                    if resp in ("", "s", "si", "y", "yes"):
                        nrcs = nrcs_json

                if not nrcs:
                    nrcs_str = input("Ingresa los NRCs a monitorear y auto-agendar (ej: 213477,216499): ").strip()
                    nrcs = [n.strip() for n in nrcs_str.split(",") if n.strip()]

                if not nrcs:
                    print("❌ No se proporcionaron NRCs.")
                    continue
                try:
                    intervalo_str = input("Intervalo de reintento en segundos (por defecto 12): ").strip()
                    intervalo = float(intervalo_str) if intervalo_str else 12.0
                except ValueError:
                    print("⚠️ Valor inválido. Usando 12 segundos.")
                    intervalo = 12.0
                
                # Cerramos el cliente actual para evitar choques de sesión
                client.cerrar()
                ejecutar_bot(nrcs, intervalo)
                
                # Volver a inicializar cliente por si desea continuar en el menú
                client = SiiauClient()
                acciones = SiiauAcciones(client)
                client.iniciar_sesion(CredencialesSiiau(codigo=codigo, nip=nip))
            elif opc == "0":
                break
    except SiiauError as e:
        print(f"❌ Error en SIIAU Clásico: {e}")
    finally:
        client.cerrar()

def main():
    print("=====================================================")
    print("      Agendador Dual UdeG: LEO 🦁  &  SIIAU 🏢")
    print("=====================================================")
    
    env = cargar_env()
    codigo = env["codigo"]
    nip = env["nip"]

    if codigo:
        print(f"📋 Código detectado: {codigo}")
    else:
        codigo = input("Ingresa tu código: ").strip()

    if nip:
        print("🔑 Contraseña/NIP cargado.")
    else:
        nip = getpass.getpass("Ingresa tu NIP: ").strip()

    if not codigo or not nip:
        print("❌ Error: Código y NIP obligatorios.")
        sys.exit(1)

    while True:
        print("\nSelecciona el motor de agendado:")
        print("  1) LEO (Moderno - API REST)")
        print("  2) SIIAU Clásico (Tradicional - Web Scraping)")
        print("  0) Salir")
        
        motor = input("Opción: ").strip()
        if motor == "1":
            ejecutar_leo(codigo, nip)
        elif motor == "2":
            ejecutar_siiau(codigo, nip)
        elif motor == "0":
            print("¡Hasta luego!")
            break
        else:
            print("Opción inválida.")

if __name__ == "__main__":
    main()
