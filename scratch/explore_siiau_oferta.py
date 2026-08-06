import httpx
from bs4 import BeautifulSoup

def explore():
    url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.forma_consulta"
    print(f"Haciendo GET a {url}...")
    try:
        res = httpx.get(url, timeout=10.0)
        print(f"Código HTTP: {res.status_code}")
        soup = BeautifulSoup(res.text, "html.parser")
        
        # Encontrar formularios
        forms = soup.find_all("form")
        print(f"Formularios encontrados: {len(forms)}")
        for idx, form in enumerate(forms):
            print(f"\nFormulario #{idx}:")
            print(f"  Action: {form.get('action')}")
            print(f"  Method: {form.get('method')}")
            
            # Encontrar inputs
            inputs = form.find_all(["input", "select"])
            print("  Campos:")
            for inp in inputs:
                name = inp.get("name")
                value = inp.get("value", "")
                inp_type = inp.name if inp.name == "select" else inp.get("type", "text")
                print(f"    - name: '{name}', type: '{inp_type}', default: '{value}'")
                if inp.name == "select":
                    # Mostrar opciones del select de ciclo o centro si existen
                    options = [opt.get("value") for opt in inp.find_all("options")][:3]
                    print(f"      options: {options}")
                    
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    explore()
