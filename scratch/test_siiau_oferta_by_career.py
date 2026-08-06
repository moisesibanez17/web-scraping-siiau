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
        
        # Obtener el PIDM y la carrera (majrp) inicializando la sesión escolar
        pidm = acciones._inicializar_sesion_escolar()
        print(f"Sesión vinculada. PIDM: {pidm}, Carrera predeterminada: {acciones._majrp}")
        
        # NRCs a buscar
        nrcs_buscar = ["122755", "166375", "249857", "56877", "104023"]
        
        # Realizar consulta de oferta clásica para la carrera del alumno
        url_post = "https://siiauescolar.siiau.udg.mx/wal/sspseca.consulta_oferta"
        payload = {
            "ciclop": "202620",  # Ciclo de Otoño 2026
            "cup": acciones._cup,  # Centro (D para CUCEI)
            "majrp": acciones._majrp,  # Filtrar por carrera del alumno (ej: ICOM o la del usuario)
            "majrdescp": "",
            "crsep": "",
            "materiap": "",
            "horaip": "",
            "horafp": "",
            "edifp": "",
            "aulap": "",
            "ordenp": "0",
            "mostrarp": "500"  # Aumentar límite para traer toda la carrera
        }
        
        print(f"Haciendo POST de consulta de oferta para la carrera '{acciones._majrp}'...")
        res = client.request("POST", url_post, data=payload)
        soup = BeautifulSoup(res, "html.parser")
        tables = soup.find_all("table")
        print(f"Tablas encontradas en la respuesta: {len(tables)}")
        
        if len(tables) >= 1:
            rows = tables[0].find_all("tr")
            print(f"Filas encontradas en la tabla principal: {len(rows)}")
            
            for nrc in nrcs_buscar:
                encontrado = False
                for r in rows:
                    cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                    if cols and cols[0] == nrc:
                        print(f"  ✅ [NRC {nrc}] Encontrado: {cols[2]} ({cols[1]}, Sec: {cols[3]}) | CupoMax: {cols[5]}, Disp: {cols[6]}")
                        encontrado = True
                        break
                if not encontrado:
                    print(f"  ❌ [NRC {nrc}] No encontrado en la oferta de la carrera '{acciones._majrp}'.")
        else:
            print("No se encontraron tablas.")
            
    except Exception as e:
        import traceback
        traceback.print_exc()
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
