#!/usr/bin/env python3
"""
save_session.py — Guarda manualmente el token de LEO en el caché de sesión.

Uso:
  python3 save_session.py

Instrucciones:
  1. Inicia sesión en https://leoalumnos.udg.mx desde tu navegador normal.
  2. Abre DevTools (F12) → Console → pega esto y presiona Enter:
       copy(localStorage.getItem('userSessionData'))
  3. Ejecuta este script y pega el JSON cuando lo pida.
"""

import json
import time
from pathlib import Path

SESSION_CACHE_PATH = Path(".leo_session_cache.json")


def main():
    print("=" * 55)
    print("  Guardar sesión LEO desde navegador")
    print("=" * 55)
    print()
    print("📋 Instrucciones:")
    print("   1. Abre Chrome/Firefox y entra a https://leoalumnos.udg.mx")
    print("   2. Inicia sesión con tu código y NIP")
    print("   3. Abre DevTools → Console (F12 → Console)")
    print("   4. Pega esto en la consola y presiona Enter:")
    print()
    print("       copy(localStorage.getItem('userSessionData'))")
    print()
    print("   5. El JSON queda en tu portapapeles. Pégalo aquí abajo.")
    print()
    print("-" * 55)

    raw = input("Pega el JSON de userSessionData aquí: ").strip()

    if not raw:
        print("❌ No se ingresó ningún valor.")
        return

    try:
        session_data = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"❌ El texto pegado no es JSON válido: {e}")
        return

    # Buscar el token en diferentes rutas posibles
    token = (
        (session_data.get("session") or {}).get("info", {}).get("token")
        or session_data.get("token")
        or session_data.get("jwt")
        or session_data.get("accessToken")
    )

    if not token:
        print("⚠️  No se encontró el token en el JSON.")
        print("   Claves disponibles:", list(session_data.keys()))
        # Intentar buscar recursivamente
        token = _buscar_token(session_data)
        if token:
            print(f"   ✅ Token encontrado de forma recursiva.")
        else:
            print("   ❌ No se pudo extraer el token automáticamente.")
            token_manual = input("   Pega el token JWT directamente (o Enter para omitir): ").strip()
            if token_manual:
                token = token_manual

    # Extraer carrera, centro, sede y ciclo del JSON de sesión
    session_section = session_data.get("session", session_data)
    carrera_info = session_section.get("plan", {}).get("carrera", {})
    if not carrera_info and session_section.get("plan", {}).get("planes"):
        carrera_info = session_section["plan"]["planes"][0]
        
    carrera = carrera_info.get("idprograma") or carrera_info.get("carrera")
    centro = carrera_info.get("idcentro") or carrera_info.get("idCentro") or carrera_info.get("siglacentro")
    sede = carrera_info.get("idsede") or carrera_info.get("idSede")
    ciclo = carrera_info.get("ciclefectivo") or carrera_info.get("efectivo")
    ciclo_admision = carrera_info.get("cicladmision") or carrera_info.get("admision")

    # Pedir código de alumno
    codigo_env = _leer_env_var("CODIGO") or _leer_env_var("LEO_CODIGO") or _leer_env_var("SIIAU_CODIGO")
    if codigo_env:
        print(f"\n📋 Código detectado en .env: {codigo_env}")
        codigo = codigo_env
    else:
        codigo = session_section.get("info", {}).get("codigo") or input("Ingresa tu código de alumno: ").strip()

    # Guardar caché
    cache = {
        "token": token,
        "cookies": {},
        "usuario_id": codigo,
        "carrera": carrera,
        "centro": centro,
        "sede": sede,
        "ciclo": ciclo,
        "ciclo_admision": ciclo_admision,
        "saved_at": time.time(),
        "source": "manual_browser_export",
    }

    SESSION_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2))

    print()
    if token:
        print(f"✅ Sesión guardada en {SESSION_CACHE_PATH}")
        print(f"   Token: {token[:30]}...")
        print(f"   Usuario: {codigo}")
        print(f"   Carrera: {carrera} | Centro: {centro} | Ciclo: {ciclo}")
        print(f"\n🚀 Ahora puedes ejecutar: python3 -m src.leo_demo")
    else:
        print(f"⚠️  Caché guardado sin token. Las llamadas API pueden fallar.")


def _buscar_token(obj, depth=0):
    """Busca recursivamente un campo que parezca un JWT."""
    if depth > 5:
        return None
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key.lower() in ("token", "jwt", "accesstoken", "access", "bearer"):
                if isinstance(val, str) and len(val) > 20:
                    return val
            result = _buscar_token(val, depth + 1)
            if result:
                return result
    elif isinstance(obj, list):
        for item in obj:
            result = _buscar_token(item, depth + 1)
            if result:
                return result
    return None


def _leer_env_var(key: str):
    env_path = Path(".env")
    if not env_path.exists():
        return None
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip().strip("'\"")
    return None


if __name__ == "__main__":
    main()
