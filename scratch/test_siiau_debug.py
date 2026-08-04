import os
import sys
import logging
from dotenv import load_dotenv

# Configurar logging detallado
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

# Añadir directorio actual al path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.siiau.client import SiiauClient
from src.siiau.actions import SiiauAcciones
from src.siiau.models import CredencialesSiiau

def run_test():
    load_dotenv()
    codigo = os.getenv("LEO_CODIGO") or os.getenv("CODIGO")
    nip = os.getenv("LEO_NIP") or os.getenv("NIP")
    
    if not codigo or not nip:
        print("❌ Error: No se encontraron credenciales en el .env (LEO_CODIGO/CODIGO y LEO_NIP/NIP)")
        return

    print(f"Probando login con Código: {codigo}")
    
    client = SiiauClient(timeout=10.0) # timeout más corto para no quedar colgados
    
    try:
        print("\n--- Paso 1: Iniciar Sesion en Portal Principal ---")
        creds = CredencialesSiiau(codigo=codigo, nip=nip)
        sesion = client.iniciar_sesion(creds)
        print("✅ Sesión iniciada con éxito.")
        print(f"JSESSIONID: {sesion.jsessionid}")
        
        print("\n--- Paso 2: Inicializar Sesion Escolar (SSO) ---")
        acciones = SiiauAcciones(client)
        pidm = acciones._inicializar_sesion_escolar()
        print(f"✅ PIDM Obtenido: {pidm}")
        
        print("\n--- Paso 3: Consultar Horario ---")
        horario = acciones.obtener_horario_actual()
        print(f"✅ Horario obtenido ({len(horario)} materias):")
        for m in horario:
            print(f"  - NRC: {m['nrc']} | {m['clave']} - {m['nombre']} (Sec. {m['seccion']})")
            
    except Exception as e:
        logging.exception("Ocurrió un error durante la ejecución:")
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
