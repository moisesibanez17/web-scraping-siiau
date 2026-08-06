import httpx
from bs4 import BeautifulSoup

def clean_explore():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.forma_consulta"
    res = httpx.get(url, timeout=10.0)
    soup = BeautifulSoup(res.text, "html.parser")
    
    select_ciclo = soup.find("select", {"name": "ciclop"})
    if select_ciclo:
        values = [opt.get("value") for opt in select_ciclo.find_all("option")]
        print(f"Total de valores de ciclos encontrados: {len(values)}")
        print("\nValores de ciclos recientes (primeros 25):")
        for val in values[:25]:
            print(f"  - '{val}'")
            
        # Buscar si hay algún valor para 2026
        values_2026 = [v for v in values if v and "2026" in v]
        print(f"\nValores que contienen '2026': {values_2026}")
        
if __name__ == "__main__":
    clean_explore()
