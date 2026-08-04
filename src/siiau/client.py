import logging
import re
import httpx
from typing import Dict, Any, Optional
from .models import CredencialesSiiau, SesionSiiau
from .exceptions import (
    SiiauAuthenticationError,
    SiiauSessionExpiredError,
    SiiauNetworkError,
    SiiauActionFailedError,
)

logger = logging.getLogger(__name__)

class SiiauClient:
    """
    Cliente HTTP nativo para conectarse a SIIAU clásico (mw.siiau.udg.mx).
    Maneja el ciclo de vida de ViewState de PrimeFaces / JavaServer Faces.
    """

    BASE_URL = "https://mw.siiau.udg.mx"
    LOGIN_URL = f"{BASE_URL}/Portal/login.xhtml"

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self.sesion = SesionSiiau()
        self._http_client: Optional[httpx.Client] = None

    def _get_http_client(self) -> httpx.Client:
        """Inicializa o retorna el cliente HTTP persistente con cookies de sesión."""
        if not self._http_client or self._http_client.is_closed:
            self._http_client = httpx.Client(
                timeout=self.timeout,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
                    ),
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "es-MX,es;q=0.9,en-US;q=0.8,en;q=0.7",
                }
            )
        return self._http_client

    def iniciar_sesion(self, credenciales: CredencialesSiiau) -> SesionSiiau:
        """
        Realiza el login interactivo por scraping en el portal clásico de SIIAU.
        1. Carga login.xhtml para obtener la cookie de sesión JSESSIONID y el ViewState.
        2. Envía el formulario de login.
        3. Verifica si la redirección fue exitosa (ingresó al panel del alumno).
        """
        client = self._get_http_client()
        logger.info("Iniciando login en SIIAU clásico...")

        try:
            # 1. Obtener página de login para inicializar cookies y ViewState
            res = client.get(self.LOGIN_URL)
            if res.status_code != 200:
                raise SiiauAuthenticationError(f"No se pudo cargar la página de login (HTTP {res.status_code})")

            # Extraer ViewState inicial
            view_state = self._extraer_view_state(res.text)
            if not view_state:
                raise SiiauAuthenticationError("No se pudo extraer el ViewState inicial del login.")

            # Buscar la cookie JSESSIONID
            jsessionid = client.cookies.get("JSESSIONID")
            
            # 2. Enviar POST de Login
            payload = {
                "loginForm": "loginForm",
                "loginForm:codigo": credenciales.codigo,
                "loginForm:password": credenciales.nip,
                "loginForm:j_idt40": "Aceptar",  # ID del botón de ingresar en PrimeFaces
                "javax.faces.ViewState": view_state
            }

            # Enviar el login
            action_url = self.LOGIN_URL
            if jsessionid:
                action_url += f";jsessionid={jsessionid}"

            res_login = client.post(action_url, data=payload)
            
            # Verificar si logueó con éxito (por ejemplo, si nos redirigió al portal interno
            # o si la página contiene el código del alumno o menú del usuario)
            html = res_login.text
            if "Código o NIP erróneo" in html or "incorrecto" in html or "loginPanel" in html:
                raise SiiauAuthenticationError("Código o NIP incorrectos en SIIAU clásico.")

            # Guardar datos en la sesión
            self.sesion.jsessionid = jsessionid or client.cookies.get("JSESSIONID", "")
            self.sesion.usuario_id = credenciales.codigo
            self.sesion.cookies = dict(client.cookies)
            
            logger.info("🎉 Inicio de sesión exitoso en SIIAU clásico.")
            return self.sesion

        except httpx.RequestError as e:
            raise SiiauNetworkError(f"Error de conexión con SIIAU clásico: {e}")

    def _extraer_view_state(self, html: str) -> Optional[str]:
        """Extrae el token javax.faces.ViewState del HTML usando expresiones regulares."""
        match = re.search(r'name="javax\.faces\.ViewState"\s+id="[^"]+"\s+value="([^"]+)"', html)
        if not match:
            match = re.search(r'value="([^"]+)"\s+name="javax\.faces\.ViewState"', html)
        return match.group(1) if match else None

    def request(self, method: str, url_path: str, data: Optional[Dict[str, Any]] = None, **kwargs) -> str:
        """Realiza una petición HTTP al portal y retorna el cuerpo HTML."""
        if not self.sesion.esta_activa:
            raise SiiauSessionExpiredError("No hay sesión activa en SIIAU clásico.")

        client = self._get_http_client()
        url = self.BASE_URL + url_path if url_path.startswith("/") else url_path
        
        try:
            if method.upper() == "POST":
                res = client.post(url, data=data, **kwargs)
            else:
                res = client.get(url, **kwargs)

            if res.status_code in (401, 403):
                raise SiiauSessionExpiredError("La sesión de SIIAU clásico ha caducado.")
            
            res.raise_for_status()
            return res.text
        except httpx.HTTPStatusError as e:
            raise SiiauActionFailedError(f"Error HTTP {e.response.status_code} al acceder a {url_path}")
        except httpx.RequestError as e:
            raise SiiauNetworkError(f"Error de red al conectar con SIIAU clásico: {e}")

    def cerrar(self) -> None:
        """Cierra la conexión HTTP."""
        if self._http_client and not self._http_client.is_closed:
            self._http_client.close()
