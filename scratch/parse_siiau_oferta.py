from bs4 import BeautifulSoup

def parse_html():
    with open("scratch/oferta_result.html", "r", encoding="utf-8") as f:
        html = f.read()
        
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    print(f"Total de tablas: {len(tables)}")
    
    # Busquemos los headers para entender en cuál tabla están
    for idx, table in enumerate(tables):
        headers = [th.get_text(strip=True) for th in table.find_all("th")]
        # Si tiene celdas, ver algunas
        cells = [td.get_text(strip=True) for td in table.find_all("td")][:10]
        if headers or cells:
            print(f"\nTabla #{idx}:")
            if headers:
                print(f"  Headers: {headers}")
            if cells:
                print(f"  Cells (primeras 10): {cells}")
                
if __name__ == "__main__":
    parse_html()
