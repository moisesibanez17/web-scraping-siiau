import httpx
from bs4 import BeautifulSoup

def resolve():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.consulta_oferta"
    nrcs_objetivo = ["122755", "166375", "249857", "56877", "104023"]
    
    # Lista de carreras comunes de CUCEI
    carreras = ["LINA", "ICOM", "INCO", "INFO", "IBIO", "INDUS", "IME", "IQUI", "ILOG", "MAT", "FIS", "QUI"]
    
    resolved = {}
    print("Iniciando resolución automática de Claves para los NRCs del usuario...")
    
    for carrera in carreras:
        if len(resolved) == len(nrcs_objetivo):
            break
            
        payload = {
            "ciclop": "202620",
            "cup": "D",  # CUCEI
            "majrp": carrera,
            "majrdescp": "",
            "crsep": "",
            "materiap": "",
            "horaip": "",
            "horafp": "",
            "edifp": "",
            "aulap": "",
            "ordenp": "0",
            "mostrarp": "1000"
        }
        
        try:
            res = httpx.post(url, data=payload, timeout=12.0)
            soup = BeautifulSoup(res.text, "html.parser")
            tables = soup.find_all("table")
            if not tables:
                continue
                
            rows = tables[0].find_all("tr")
            for r in rows:
                cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                if cols and len(cols) >= 7:
                    nrc = cols[0]
                    if nrc in nrcs_objetivo and nrc not in resolved:
                        resolved[nrc] = {
                            "clave": cols[1],
                            "materia": cols[2],
                            "carrera": carrera
                        }
                        print(f"  ✨ Encontrado NRC {nrc}: Clave={cols[1]}, Materia={cols[2]} (Carrera: {carrera})")
        except Exception as e:
            print(f"Error consultando carrera {carrera}: {e}")
            
    # Si faltó alguno, buscar en la oferta general sin carrera (primeros 1000)
    faltantes = [n for n in nrcs_objetivo if n not in resolved]
    if faltantes:
        print(f"\nBuscando {len(faltantes)} NRCs restantes en la oferta general del centro...")
        payload = {
            "ciclop": "202620",
            "cup": "D",
            "majrp": "",
            "majrdescp": "",
            "crsep": "",
            "materiap": "",
            "horaip": "",
            "horafp": "",
            "edifp": "",
            "aulap": "",
            "ordenp": "0",
            "mostrarp": "1000"
        }
        try:
            res = httpx.post(url, data=payload, timeout=12.0)
            soup = BeautifulSoup(res.text, "html.parser")
            tables = soup.find_all("table")
            if tables:
                rows = tables[0].find_all("tr")
                for r in rows:
                    cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                    if cols and len(cols) >= 7:
                        nrc = cols[0]
                        if nrc in faltantes and nrc not in resolved:
                            resolved[nrc] = {
                                "clave": cols[1],
                                "materia": cols[2],
                                "carrera": "General/Tronco Común"
                            }
                            print(f"  ✨ Encontrado NRC {nrc} en Oferta General: Clave={cols[1]}, Materia={cols[2]}")
        except Exception as e:
            print(f"Error en consulta general: {e}")
            
    print("\n--- RESUMEN DE RESOLUCIÓN ---")
    for nrc in nrcs_objetivo:
        if nrc in resolved:
            info = resolved[nrc]
            print(f"  - NRC: {nrc} -> Clave: {info['clave']} | {info['materia']} ({info['carrera']})")
        else:
            print(f"  - NRC: {nrc} -> NO SE PUDO RESOLVER")

if __name__ == "__main__":
    resolve()
