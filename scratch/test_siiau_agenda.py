import os
import sys
import logging
from dotenv import load_dotenv

# Configurar logging detallado
logging.basicConfig(
    level=logging.INFO,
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
        print("❌ Error: No se encontraron credenciales en el .env")
        return

    print(f"Probando login en SIIAU Clásico con Código: {codigo}")
    
    client = SiiauClient(timeout=15.0)
    
    try:
        creds = CredencialesSiiau(codigo=codigo, nip=nip)
        client.iniciar_sesion(creds)
        print("✅ Sesión en SIIAU principal iniciada con éxito.")
        
        acciones = SiiauAcciones(client)
        
        # Consultar horario para validar que estamos dentro
        print("\n--- Paso 1: Consultando horario actual ---")
        horario = acciones.obtener_horario_actual()
        print(f"Materias actualmente agendadas: {len(horario)}")
        for m in horario:
            print(f"  - NRC: {m['nrc']} | {m['clave']} - {m['nombre']}")

        # Intentar agendar el NRC provisto (213477) para ver la respuesta del servidor
        print("\n--- Paso 2: Intentando agendar NRC '213477' ---")
        resultado = acciones.agendar_materias(["213477"])
        print(f"Resultado Éxito: {resultado.exito}")
        print(f"Mensaje del servidor: {resultado.mensaje}")
        
    except Exception as e:
        logging.exception("Ocurrió un error:")
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
