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
        
        # Consultar la página de inicio para extraer los datos reales del perfil escolar
        url = f"https://siiauescolar.siiau.udg.mx/wal/sfpregw.inicio?pidmp={pidm}&majrp="
        html = client.request("GET", url)
        soup = BeautifulSoup(html, "html.parser")
        
        # Extraer campos reales
        majrp_tag = soup.find("input", {"name": "majrp"})
        ciclop_tag = soup.find("input", {"name": "ciclop"})
        cup_tag = soup.find("input", {"name": "cup"})
        levlp_tag = soup.find("input", {"name": "levlp"})
        collp_tag = soup.find("input", {"name": "collp"})
        
        majrp = majrp_tag.get("value", "") if majrp_tag else "No encontrado"
        ciclop = ciclop_tag.get("value", "") if ciclop_tag else "No encontrado"
        cup = cup_tag.get("value", "") if cup_tag else "No encontrado"
        levlp = levlp_tag.get("value", "") if levlp_tag else "No encontrado"
        collp = collp_tag.get("value", "") if collp_tag else "No encontrado"
        
        print("\n--- Datos del Perfil Escolar del Alumno en SIIAU ---")
        print(f"  • PIDM: {pidm}")
        print(f"  • Carrera (majrp): '{majrp}'")
        print(f"  • Ciclo Activo (ciclop): '{ciclop}'")
        print(f"  • Centro Universitario (cup): '{cup}'")
        print(f"  • Nivel (levlp): '{levlp}'")
        print(f"  • Colegio (collp): '{collp}'")
        print("----------------------------------------------------\n")
        
        # Ahora busquemos los NRCs usando la carrera real si es válida
        if majrp and majrp != "No encontrado":
            url_post = "https://siiauescolar.siiau.udg.mx/wal/sspseca.consulta_oferta"
            payload = {
                "ciclop": ciclop,
                "cup": cup,
                "majrp": majrp,
                "majrdescp": "",
                "crsep": "",
                "materiap": "",
                "horaip": "",
                "horafp": "",
                "edifp": "",
                "aulap": "",
                "ordenp": "0",
                "mostrarp": "500"
            }
            
            print(f"Buscando en la oferta clásica para ciclo '{ciclop}', centro '{cup}', carrera '{majrp}'...")
            res = client.request("POST", url_post, data=payload)
            soup_res = BeautifulSoup(res, "html.parser")
            tables = soup_res.find_all("table")
            print(f"Tablas encontradas: {len(tables)}")
            
            if len(tables) >= 1:
                rows = tables[0].find_all("tr")
                print(f"Filas de oferta: {len(rows)}")
                
                nrcs_buscar = ["122755", "166375", "249857", "56877", "104023"]
                for nrc in nrcs_buscar:
                    encontrado = False
                    for r in rows:
                        cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                        if cols and cols[0] == nrc:
                            print(f"  ✅ [NRC {nrc}] Encontrado: {cols[2]} ({cols[1]}) | CupoMax: {cols[5]}, Disp: {cols[6]}")
                            encontrado = True
                            break
                    if not encontrado:
                        print(f"  ❌ [NRC {nrc}] No encontrado en la carrera '{majrp}'")
        
    except Exception as e:
        import traceback
        traceback.print_exc()
    finally:
        client.cerrar()

if __name__ == "__main__":
    run_test()
