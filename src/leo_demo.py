"""
leo_demo.py — Demo de automatización de acciones en LEO (leoalumnos.udg.mx)

Flujo de autenticación (Opción A):
  1. Si existe .leo_session_cache.json (< 8h de antigüedad) → usa el token guardado.
  2. Si no → abre el navegador para login manual y guarda el token en caché.
  3. Las siguientes ejecuciones no necesitan abrir el navegador.

Para forzar un nuevo login, borra el archivo .leo_session_cache.json
"""

import sys
import getpass
import os
from pathlib import Path

from src.leo import LeoClient, LeoAcciones, CredencialesLeo, LeoAuthenticationError, LeoException


def cargar_env() -> dict:
    """Lee variables del archivo .env del proyecto."""
    env_path = Path(".env")
    env_vars = {}
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env_vars[k.strip()] = v.strip().strip("'\"")
    return env_vars


def main():
    print("=====================================================")
    print("   Demo de Automatización / Acciones LEO UdeG 🦁")
    print("=====================================================")
    print()

    # ── Cargar credenciales ──────────────────────────────────
    env = cargar_env()

    codigo_env = (
        env.get("LEO_CODIGO")
        or env.get("CODIGO")
        or env.get("SIIAU_CODIGO")
        or os.environ.get("LEO_CODIGO")
        or os.environ.get("CODIGO")
    )
    nip_env = (
        env.get("LEO_NIP")
        or env.get("NIP")
        or env.get("SIIAU_NIP")
        or env.get("PASSWORD")
        or os.environ.get("LEO_NIP")
        or os.environ.get("NIP")
    )

    if codigo_env:
        print(f"📋 Código detectado en .env: {codigo_env}")
        codigo = codigo_env
    else:
        codigo = input("Ingresa tu código de alumno: ").strip()

    if nip_env:
        print("🔑 NIP detectado en .env")
        nip = nip_env
    else:
        nip = getpass.getpass("Ingresa tu NIP/Contraseña: ").strip()

    if not codigo or not nip:
        print("❌ Error: Debe proporcionar código y NIP.")
        sys.exit(1)

    credenciales = CredencialesLeo(codigo=codigo, nip=nip)
    client = LeoClient()
    acciones = LeoAcciones(client)

    # ── Autenticación (Opción A: caché + login manual) ───────
    print("\n[1/3] Autenticando en LEO...")

    # Verificar si hay caché válido
    cache_path = Path(".leo_session_cache.json")
    if cache_path.exists():
        print("   📦 Encontrado caché de sesión. Intentando reutilizarlo...")
    else:
        print("   🌐 Sin caché. Se abrirá el navegador para autenticación manual.")

    try:
        client.iniciar_sesion(credenciales)

        if client.sesion.token_acceso:
            print("✅ Autenticado exitosamente.\n")
        else:
            print("⚠️  Advertencia: sesión sin token. Las llamadas API pueden fallar.")

        # ── Perfil ─────────────────────────────────────────
        print("[2/3] Consultando perfil de alumno...")
        try:
            perfil = acciones.obtener_perfil_alumno()
            print(f"  👤 Alumno: {perfil.nombre} ({perfil.codigo})")
            if perfil.carrera:
                print(f"  📚 Carrera: {perfil.carrera}")
            if perfil.centro_universitario:
                print(f"  🏛️  Centro: {perfil.centro_universitario}")
        except Exception as e:
            print(f"  ⚠️  No se pudo obtener perfil: {e}")
            print(f"  👤 Alumno: {codigo}")

        # ── Menú ───────────────────────────────────────────
        print("\n[3/3] Menú de Acciones:")
        print("  1) Consultar Horario / Agenda Activa")
        print("  2) Agendar Materia por NRC")
        print("  3) Dar de Baja Materia por NRC")
        print("  4) Consultar Kardex")
        print("  5) Forzar nuevo login (borrar caché)")
        print("  0) Salir")

        opcion = input("\nSelecciona una opción: ").strip()

        if opcion == "1":
            materias = acciones.obtener_horario_actual()
            print(f"\n📅 Materias agendadas ({len(materias)}):")
            if materias:
                for m in materias:
                    print(f"  - NRC: {m.nrc} | {m.clave} - {m.nombre} (Sec. {m.seccion})")
            else:
                print("  (sin materias agendadas)")

        elif opcion == "2":
            nrc = input("Ingresa el NRC de la materia a agendar: ").strip()
            res = acciones.agendar_materia(nrc)
            if res.exito:
                print(f"✅ Éxito: {res.mensaje}")
            else:
                print(f"❌ Error: {res.mensaje}")

        elif opcion == "3":
            nrc = input("Ingresa el NRC de la materia a dar de baja: ").strip()
            res = acciones.dar_baja_materia(nrc)
            if res.exito:
                print(f"✅ Éxito: {res.mensaje}")
            else:
                print(f"❌ Error: {res.mensaje}")

        elif opcion == "4":
            kardex = acciones.consultar_kardex()
            print(f"\n📊 Entradas en Kardex ({len(kardex)}):")
            for k in kardex:
                print(f"  - [{k.ciclo}] {k.clave_materia} {k.materia}: {k.calificacion}")

        elif opcion == "5":
            client.invalidar_cache()
            print("🗑️  Caché eliminado. La próxima ejecución pedirá login.")

        else:
            print("Saliendo...")

    except LeoAuthenticationError as e:
        print(f"\n❌ Error de autenticación: {e}")
    except LeoException as e:
        print(f"\n❌ Error en plataforma LEO: {e}")
    except Exception as e:
        print(f"\n❌ Error inesperado: {e}")
        import traceback
        traceback.print_exc()
    finally:
        client.cerrar()


if __name__ == "__main__":
    main()
