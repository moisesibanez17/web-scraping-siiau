import httpx
from bs4 import BeautifulSoup

def find_labels():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.forma_consulta"
    res = httpx.get(url, timeout=10.0)
    soup = BeautifulSoup(res.text, "html.parser")
    
    # Encontrar todas las celdas td que contienen inputs
    inputs = soup.find_all(["input", "select"])
    for inp in inputs:
        name = inp.get("name")
        if not name:
            continue
            
        # Buscar el texto que rodea al input
        # Normalmente está en la celda anterior (previous sibling td) o en el texto del padre
        parent = inp.find_parent("td")
        label_text = "No encontrado"
        if parent:
            # Buscar un td anterior que actúe como label
            prev_td = parent.find_previous_sibling("td")
            if prev_td:
                label_text = prev_td.get_text(strip=True)
            else:
                label_text = parent.get_text(strip=True)
                
        print(f"Campo name: '{name}' | Label/Texto: '{label_text}'")

if __name__ == "__main__":
    find_labels()
