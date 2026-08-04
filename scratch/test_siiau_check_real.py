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

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.siiau.client import SiiauClient
from src.siiau.actions import SiiauAcciones
from src.siiau.models import CredencialesSiiau

def run_test():
    load_dotenv()
    codigo = os.getenv("LEO_CODIGO") or os.getenv("CODIGO")
    nip = os.getenv("LEO_NIP") or os.getenv("NIP")
    
    client = SiiauClient(timeout=15.0)
    try:
        creds = CredencialesSiiau(codigo=codigo, nip=nip)
        client.iniciar_sesion(creds)
        acciones = SiiauAcciones(client)
        
        # 1. Ver horario inicial
        print("\n--- Horario Inicial ---")
        horario_1 = acciones.obtener_horario_actual()
        for m in horario_1:
            print(f"  - {m['nrc']}: {m['nombre']}")
            
        # 2. Intentar agendar
        print("\n--- Intentando agendar NRC 213477 ---")
        res = acciones.agendar_materias(["213477"])
        print(f"Resultado: {res.mensaje}")
        
        # 3. Ver horario final
        print("\n--- Horario Final ---")
        horario_2 = acciones.obtener_horario_actual()
        registrada = False
        for m in horario_2:
            print(f"  - {m['nrc']}: {m['nombre']}")
            if m['nrc'] == '213477':
                registrada = True
                
        if registrada:
            print("\n🎉 ¡ÉXITO REAL! La materia con NRC 213477 se registró en tu horario del SIIAU clásico.")
        else:
            print("\n⚠️  La materia NO se registró (la agenda tradicional podría estar cerrada o rechazar la solicitud en silencio).")
            
    except Exception as e:
        logging.exception("Error:")
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
