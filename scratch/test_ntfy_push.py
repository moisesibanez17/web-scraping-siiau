import os
import sys
import httpx
from dotenv import load_dotenv

def test_push():
    load_dotenv()
    topic = os.getenv("NTFY_TOPIC")
    if not topic:
        print("❌ Error: No se ha configurado NTFY_TOPIC en el .env")
        return
        
    print(f"Enviando notificación de prueba a ntfy.sh/{topic}...")
    headers = {
        "Title": "Test de Conexion SIIAU",
        "Tags": "robot,vibration",
        "Priority": "high"
    }
    
    try:
        res = httpx.post(
            f"https://ntfy.sh/{topic}",
            headers=headers,
            content="¡Hola! Las notificaciones de tu Agendador SIIAU están listas y configuradas correctamente.".encode("utf-8")
        )
        if res.status_code == 200:
            print("🎉 ¡Notificación enviada exitosamente! Revisa tu celular.")
        else:
            print(f"❌ Error al enviar. Código HTTP: {res.status_code}, Detalle: {res.text}")
    except Exception as e:
        print(f"💥 Excepción al enviar: {e}")

if __name__ == "__main__":
    test_push()
