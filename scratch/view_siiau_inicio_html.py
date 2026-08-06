import os
import sys
import httpx
from bs4 import BeautifulSoup
from dotenv import load_dotenv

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
        
        pidm = acciones._inicializar_sesion_escolar()
        
        url = f"https://siiauescolar.siiau.udg.mx/wal/sfpregw.inicio?pidmp={pidm}&majrp="
        print(f"Haciendo GET a {url}...")
        html = client.request("GET", url)
        
        # Guardar archivo
        with open("scratch/siiau_inicio_error.html", "w", encoding="utf-8") as f:
            f.write(html)
            
        soup = BeautifulSoup(html, "html.parser")
        print("\nTexto de la respuesta (primeras 30 líneas):")
        lineas = [l.strip() for l in soup.get_text().split("\n") if l.strip()]
        for l in lineas[:35]:
            print(l)
            
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
