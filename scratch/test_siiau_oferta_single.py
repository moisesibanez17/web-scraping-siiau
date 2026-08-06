import httpx
from bs4 import BeautifulSoup

def test():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.consulta_oferta"
    payload = {
        "ciclop": "202620",
        "cup": "D",
        "majrp": "",
        "majrdescp": "",
        "crsep": "165896",  # Buscaremos este NRC exacto
        "materiap": "",
        "horaip": "",
        "horafp": "",
        "edifp": "",
        "aulap": "",
        "ordenp": "0",
        "mostrarp": "100"
    }
    
    res = httpx.post(url, data=payload, timeout=10.0)
    soup = BeautifulSoup(res.text, "html.parser")
    tables = soup.find_all("table")
    print(f"Tablas encontradas al buscar 165896: {len(tables)}")
    if len(tables) >= 2:
        rows = tables[1].find_all("tr")
        print(f"Filas en tables[1]: {len(rows)}")
        for idx, r in enumerate(rows[:5]):
            cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
            print(f"  Fila #{idx}: {cols}")
            
        rows_0 = tables[0].find_all("tr")
        print(f"Filas en tables[0]: {len(rows_0)}")
        for idx, r in enumerate(rows_0[:5]):
            cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
            print(f"  Fila #{idx}: {cols}")
    else:
        print("Texto completo:")
        print(soup.get_text()[:400])

if __name__ == "__main__":
    test()
