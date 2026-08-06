import httpx
from bs4 import BeautifulSoup

def find_user_nrcs_past():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.forma_consulta"
    nrcs = ["122755", "166375", "249857", "56877", "104023"]
    ciclos = ["202610", "202520", "202510"]
    
    for ciclo in ciclos:
        print(f"\n--- Buscando NRCs en el ciclo {ciclo} en todos los centros universitarios ---")
        for nrc in nrcs:
            payload = {
                "ciclop": ciclo,
                "cup": "",
                "majrp": "",
                "majrdescp": "",
                "crsep": nrc,
                "materiap": "",
                "horaip": "",
                "horafp": "",
                "edifp": "",
                "aulap": "",
                "ordenp": "0",
                "mostrarp": "100"
            }
            
            try:
                res = httpx.post(url, data=payload, timeout=10.0)
                soup = BeautifulSoup(res.text, "html.parser")
                tables = soup.find_all("table")
                
                if len(tables) >= 2:
                    rows = tables[1].find_all("tr")
                    encontrada = False
                    for r in rows:
                        cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                        if cols and cols[0] == nrc:
                            print(f"✅ NRC {nrc} en {ciclo}: Materia={cols[2]}, Centro={cols[5]}, CupoMax={cols[5]}, Disp={cols[6]}")
                            encontrada = True
                            break
                    if not encontrada:
                        pass
                else:
                    pass
            except Exception as e:
                print(f"💥 Error al buscar {nrc} en {ciclo}: {e}")

if __name__ == "__main__":
    find_user_nrcs_past()
