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

from src.leo.client import LeoClient
from src.leo.actions import LeoAcciones
from src.leo.models import CredencialesLeo

def run_test():
    load_dotenv()
    codigo = os.getenv("LEO_CODIGO") or os.getenv("CODIGO")
    nip = os.getenv("LEO_NIP") or os.getenv("NIP")
    
    if not codigo or not nip:
        print("❌ Error: No se encontraron credenciales en el .env (LEO_CODIGO/CODIGO y LEO_NIP/NIP)")
        return

    print(f"Probando login LEO con Código: {codigo}")
    
    client = LeoClient()
    
    try:
        print("\n--- Paso 1: Iniciar Sesion en LEO ---")
        creds = CredencialesLeo(codigo=codigo, nip=nip)
        # Podemos intentar iniciar_sesion. Veremos en qué paso se queda trabado.
        sesion = client.iniciar_sesion(creds)
        print("✅ Sesión iniciada con éxito.")
        print(f"Token: {sesion.token_acceso}")
        
    except Exception as e:
        logging.exception("Ocurrió un error durante la ejecución:")
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
