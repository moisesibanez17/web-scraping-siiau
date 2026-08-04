"""
LeoClient — Cliente para leoalumnos.udg.mx
=========================================
Estrategia de autenticación (Opción A):
  1. Si existe .leo_session_cache.json y el token sigue válido → úsalo directamente.
  2. Si no hay caché (o expiró) → abre un navegador con un perfil persistente (.leo_browser_profile/)
     y muestra la página de login para que el usuario inicie sesión manualmente.
  3. Una vez autenticado, captura el token desde la red y lo guarda en el caché.
  4. Las siguientes ejecuciones usan el caché sin abrir el navegador.
"""

import json
import logging
import time
import subprocess
import sys
import glob
import re
import os
import shutil
from pathlib import Path
from typing import Optional, Dict, Any

import httpx

from .models import CredencialesLeo, SesionLeo, Alumno
from .exceptions import (
    LeoAuthenticationError,
    LeoSessionExpiredError,
    LeoNetworkError,
    LeoActionFailedError,
)

logger = logging.getLogger(__name__)

# Ruta del caché de sesión (en el directorio raíz del proyecto)
SESSION_CACHE_PATH = Path(".leo_session_cache.json")
# Directorio del perfil de navegador persistente (en el directorio raíz del proyecto)
BROWSER_PROFILE_DIR = Path(".leo_browser_profile")


class LeoClient:
    """
    Cliente principal para interactuar con la plataforma LEO (leoalumnos.udg.mx).
    Usa autenticación manual vía navegador (primera vez) + caché de sesión para
    las siguientes ejecuciones.
    """

    BASE_URL = "https://leoalumnos.udg.mx"
    API_BASE_URL = "https://leoalumnos-svc.udg.mx/alum/api"
    LOGIN_URL = f"{BASE_URL}/login"

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self.sesion = SesionLeo()
        self._http_client: Optional[httpx.Client] = None

    # ------------------------------------------------------------------
    # Caché de sesión
    # ------------------------------------------------------------------

    def _guardar_sesion_cache(self) -> None:
        """Guarda token y cookies en .leo_session_cache.json."""
        data = {
            "token": self.sesion.token_acceso,
            "cookies": self.sesion.cookies,
            "usuario_id": self.sesion.usuario_id,
            "carrera": self.sesion.carrera,
            "centro": self.sesion.centro,
            "sede": self.sesion.sede,
            "ciclo": self.sesion.ciclo,
            "ciclo_admision": self.sesion.ciclo_admision,
            "saved_at": time.time(),
        }
        SESSION_CACHE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        logger.info(f"Sesión guardada en caché: {SESSION_CACHE_PATH}")

    def _cargar_sesion_cache(self, codigo_esperado: Optional[str] = None) -> bool:
        """
        Intenta cargar la sesión desde el caché.
        Retorna True si se cargó una sesión válida (menos de 8 horas de antigüedad)
        y pertenece al código de alumno esperado (si se provee).
        """
        if not SESSION_CACHE_PATH.exists():
            return False
        try:
            data = json.loads(SESSION_CACHE_PATH.read_text())
            token = data.get("token")
            saved_at = data.get("saved_at", 0)
            usuario_id = data.get("usuario_id", "")

            if not token:
                return False

            # Si se espera un código específico, verificar que coincida
            if codigo_esperado and usuario_id != codigo_esperado:
                logger.info(f"Caché de sesión pertenece a otro usuario ({usuario_id} vs esperado {codigo_esperado}).")
                return False

            # El token de LEO dura aproximadamente 8 horas
            age_hours = (time.time() - saved_at) / 3600
            if age_hours > 8:
                logger.info(f"Caché de sesión expirado ({age_hours:.1f}h). Se requerirá nuevo login.")
                return False

            self.sesion.token_acceso = token
            self.sesion.cookies = data.get("cookies", {})
            self.sesion.usuario_id = usuario_id
            self.sesion.carrera = data.get("carrera")
            self.sesion.centro = data.get("centro")
            self.sesion.sede = data.get("sede")
            self.sesion.ciclo = data.get("ciclo")
            self.sesion.ciclo_admision = data.get("ciclo_admision")
            logger.info(
                f"✅ Sesión cargada desde caché (antigüedad: {age_hours:.1f}h) "
                f"para usuario: {self.sesion.usuario_id}"
            )
            return True
        except Exception as e:
            logger.warning(f"Error leyendo caché de sesión: {e}")
            return False

    def invalidar_cache(self) -> None:
        """Borra el caché de sesión para forzar un nuevo login."""
        if SESSION_CACHE_PATH.exists():
            SESSION_CACHE_PATH.unlink()
            logger.info("Caché de sesión eliminado.")

    # ------------------------------------------------------------------
    # HTTP Client
    # ------------------------------------------------------------------

    def _get_http_client(self) -> httpx.Client:
        """Crea (o reutiliza) el cliente HTTP con los headers de sesión actuales."""
        if self._http_client is None or self._http_client.is_closed:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
                ),
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "es-MX,es;q=0.9",
                "Origin": self.BASE_URL,
                "Referer": f"{self.BASE_URL}/",
            }
            if self.sesion.token_acceso:
                headers["Authorization"] = f"Bearer {self.sesion.token_acceso}"
            self._http_client = httpx.Client(
                base_url=self.API_BASE_URL,
                headers=headers,
                cookies=self.sesion.cookies,
                timeout=self.timeout,
                follow_redirects=True,
            )
        return self._http_client

    def _reset_http_client(self) -> None:
        """Fuerza la recreación del cliente HTTP (útil tras actualizar el token)."""
        if self._http_client and not self._http_client.is_closed:
            self._http_client.close()
        self._http_client = None

    def _generar_headers_autenticados(self) -> Dict[str, str]:
        """
        Ejecuta el script leo_headers.js vía Node.js para generar
        frescos los headers de Authorization y Authorization-Key.
        """
        if not self.sesion.token_acceso:
            return {}

        try:
            # Ruta relativa al script leo_headers.js en el directorio raíz del proyecto
            script_path = Path("leo_headers.js").resolve()
            result = subprocess.run(
                ["node", str(script_path), self.sesion.token_acceso],
                capture_output=True,
                text=True,
                check=True
            )
            data = json.loads(result.stdout)
            
            headers = {}
            if data.get("authorization"):
                headers["Authorization"] = data["authorization"]
            if data.get("authorizationKey"):
                headers["Authorization-Key"] = data["authorizationKey"]
                
            return headers
        except Exception as e:
            logger.error(f"Error generando headers dinámicos en Node.js: {e}")
            # Fallback a usar el token básico como Authorization
            return {
                "Authorization": f"Bearer {self.sesion.token_acceso}"
            }

    # ------------------------------------------------------------------
    # Autenticación
    # ------------------------------------------------------------------

    def _extraer_sesion_desde_navegador_local(self, codigo_alumno: str) -> bool:
        """
        Escanea las bases de datos de Local Storage (LevelDB) de Brave y Chrome en el sistema
        para extraer de forma transparente una sesión activa de LEO que pertenezca al código indicado.
        Retorna True si tiene éxito y carga la sesión.
        """
        dirs = [
            Path.home() / '.config' / 'BraveSoftware' / 'Brave-Browser' / 'Default' / 'Local Storage' / 'leveldb',
            Path.home() / '.config' / 'google-chrome' / 'Default' / 'Local Storage' / 'leveldb',
            Path.home() / '.config' / 'chromium' / 'Default' / 'Local Storage' / 'leveldb'
        ]

        logger.info(f"Escaneando bases de datos de Local Storage buscando sesión para el código {codigo_alumno}...")

        for db_dir in dirs:
            if not db_dir.exists():
                continue
            
            try:
                # Obtener archivos .log y .ldb
                all_files = glob.glob(str(db_dir / '*.log')) + glob.glob(str(db_dir / '*.ldb'))
                
                # Filtrar: solo archivos de menos de 5MB y modificados en las últimas 48 horas
                now = time.time()
                files = []
                for f in all_files:
                    try:
                        size = os.path.getsize(f)
                        mtime = os.path.getmtime(f)
                        # Ignorar archivos gigantescos o muy viejos para agilizar el escaneo
                        if size < 5 * 1024 * 1024 and (now - mtime) < 48 * 3600:
                            files.append(f)
                    except Exception:
                        continue
                
                # Ordenar por fecha de modificación, más recientes primero, y limitar a los 10 más recientes
                files.sort(key=os.path.getmtime, reverse=True)
                files = files[:10]
            except Exception:
                continue

            if files:
                logger.info(f"Analizando los {len(files)} archivos más recientes en {db_dir.name}...")

            for f in files:
                try:
                    # Copiar el archivo a /tmp/ para evitar bloqueos por Brave/Chrome
                    temp_f = Path("/tmp") / f"leo_temp_{os.path.basename(f)}"
                    shutil.copy2(f, temp_f)
                    
                    try:
                        content = temp_f.read_bytes()
                    finally:
                        # Limpiar el archivo temporal de inmediato
                        if temp_f.exists():
                            temp_f.unlink()

                    if b'userSessionData' in content and b'token' in content and codigo_alumno.encode() in content:
                        text = content.decode('utf-8', errors='ignore')
                        
                        # Buscar los campos por regex
                        tokens = re.findall(r'\"token\"\:\"(\d+)\"', text)
                        codigos = re.findall(r'\"codigo\"\:\"(\d+)\"', text)
                        carreras = re.findall(r'\"idprograma\"\:\"(\w+)\"', text)
                        centros = re.findall(r'\"idcentro\"\:\"(\w+)\"', text)
                        sedes = re.findall(r'\"idsede\"\:\"(\w+)\"', text)
                        ciclos = re.findall(r'\"ciclefectivo\"\:\"([^\"]+)\"', text)
                        ciclos_adm = re.findall(r'\"cicladmision\"\:\"([^\"]+)\"', text)

                        if tokens and codigos:
                            # Asegurar que el último código detectado en este archivo coincida con el solicitado
                            if codigos[-1] == codigo_alumno:
                                self.sesion.token_acceso = tokens[-1]
                                self.sesion.usuario_id = codigos[-1]
                                self.sesion.carrera = carreras[-1] if carreras else 'ICOM'
                                self.sesion.centro = centros[-1] if centros else 'D'
                                self.sesion.sede = sedes[-1] if sedes else 'D00'
                                self.sesion.ciclo = ciclos[-1] if ciclos else '2026-A'
                                self.sesion.ciclo_admision = ciclos_adm[-1] if ciclos_adm else '2021-B'
                                self.sesion.cookies = {}
                                
                                logger.info(f"🎉 Sesión de LEO del usuario {codigo_alumno} extraída del navegador local ({os.path.basename(f)}).")
                                return True
                except Exception as e:
                    logger.debug(f"Error procesando archivo {f}: {e}")
        return False

    def iniciar_sesion(self, credenciales: CredencialesLeo) -> SesionLeo:
        """
        Punto de entrada principal de autenticación.
        1. Intenta cargar sesión desde caché (.leo_session_cache.json).
        2. Si no hay caché válido → intenta extraer sesión de Brave/Chrome local para este código.
        3. Si falla → intenta login silencioso en background (headless=True).
        4. Si falla → abre ventana para login manual (headless=False).
        5. Guarda la nueva sesión renovada en el caché.
        """
        # Paso 1: intentar caché
        if self._cargar_sesion_cache(codigo_esperado=credenciales.codigo):
            self._reset_http_client()
            return self.sesion

        # Paso 2: Intentar extraer sesión del navegador Brave/Chrome local del usuario para este alumno
        if self._extraer_sesion_desde_navegador_local(codigo_alumno=credenciales.codigo):
            self._reset_http_client()
            self._guardar_sesion_cache()
            return self.sesion

        # Paso 3: Intentar login silencioso (headless) en background usando perfil persistente
        logger.info("Intentando renovación de sesión silenciosa en background (headless)...")
        try:
            self._iniciar_sesion_navegador(credenciales, headless=True)
            if self.sesion.token_acceso:
                self._reset_http_client()
                self._guardar_sesion_cache()
                return self.sesion
        except Exception as e:
            logger.debug(f"El intento de login silencioso en background falló: {e}")

        # Paso 4: Fallback a login interactivo (no-headless) para Turnstile o credenciales vencidas
        # Validar si el entorno gráfico está disponible en Linux/Unix antes de lanzar el navegador interactivo
        is_linux = sys.platform not in ("win32", "darwin")
        if is_linux and not os.environ.get("DISPLAY"):
            msg = (
                "No se detectó un entorno gráfico (variable de entorno DISPLAY no definida).\n"
                "No es posible iniciar el navegador de forma interactiva en esta terminal para resolver el Turnstile de LEO.\n"
                "Por favor, inicia sesión manualmente en tu navegador en LEO, abre DevTools y guarda el token ejecutando:\n"
                "  python3 save_session.py"
            )
            logger.error(msg)
            raise LeoAuthenticationError(msg)

        print("\n🔐 Se requiere renovación interactiva de sesión LEO.")
        print("   Se abrirá la ventana del navegador. Inicia sesión normalmente.")
        print("   Los datos se guardarán en caché para evitar abrir el navegador en el futuro.\n")

        self._iniciar_sesion_navegador(credenciales, headless=False)
        self._reset_http_client()

        # Paso 4: guardar en caché si se obtuvo token
        if self.sesion.token_acceso:
            self._guardar_sesion_cache()
        else:
            logger.warning("No se pudo capturar el token de sesión.")

        return self.sesion


    def _iniciar_sesion_navegador(self, credenciales: CredencialesLeo, headless: bool = False) -> None:
        """
        Abre un navegador con un perfil persistente dedicado para LEO.
        - Intenta autocompletar credenciales.
        - Si el Turnstile no se resuelve automáticamente, espera a que el
          usuario complete el login manualmente (hasta 5 minutos).
        - Captura el token JWT y los datos académicos del Local Storage.
        - Guarda el token y cookies en self.sesion.
        """
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise ImportError(
                "Playwright no está instalado. Ejecuta:\n"
                "  python3 -m pip install playwright\n"
                "  python3 -m playwright install chromium"
            )

        profile_dir = str(BROWSER_PROFILE_DIR.resolve())
        logger.info(f"Usando perfil de navegador en: {profile_dir} (headless={headless})")

        captured = {
            "token": None,
            "carrera": None,
            "centro": None,
            "sede": None,
            "ciclo": None,
            "ciclo_admision": None
        }

        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=headless,
                channel="chrome", # Usar Google Chrome oficial en lugar de Chromium plano
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--start-maximized",
                ],
                ignore_default_args=["--enable-automation"],
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
                ),
                viewport=None,
                locale="es-MX",
            )

            # Inyectar script anti-detección en cada página
            page = context.new_page()
            page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
            """)

            # ── Interceptar respuestas de la API de login ──────────────
            def on_response(res):
                url = res.url
                # Capturar cualquier respuesta exitosa del backend de LEO
                if "leoalumnos-svc" in url and res.status == 200:
                    try:
                        body = res.json()
                        token = (
                            body.get("token")
                            or body.get("jwt")
                            or body.get("access")
                            or body.get("accessToken")
                            or (body.get("session") or {}).get("token")
                            or (body.get("data") or {}).get("token")
                        )
                        if token and not captured["token"]:
                            captured["token"] = token
                            logger.info(f"✅ Token capturado de red: {url}")
                    except Exception:
                        pass

            page.on("response", on_response)

            # ── Navegar a la página de login ───────────────────────────
            page.goto(self.LOGIN_URL, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)

            # ── Intentar autocompletar credenciales ────────────────────
            try:
                campo_codigo = page.locator("#login-codigo")
                campo_codigo.wait_for(state="visible", timeout=8000)

                # Cerrar modales/anuncios si los hay
                page.keyboard.press("Escape")
                page.wait_for_timeout(500)

                # Limpiar y llenar los campos (fill() reemplaza el contenido)
                campo_codigo.click()
                campo_codigo.fill(credenciales.codigo)
                page.locator("#login-password").click()
                page.locator("#login-password").fill(credenciales.nip)
                logger.info("Credenciales autocompletas en el formulario.")

            except Exception as e:
                logger.warning(f"No se pudo autocompletar: {e}")
                logger.warning("Por favor, llena el formulario manualmente.")

            # ── Esperar resolución del Turnstile y envío del formulario ─
            if not headless:
                print("⏳ Esperando que se resuelva el Turnstile y se complete el login...")
                print("   (Si el formulario no se envía automáticamente, presiona el botón 'Ingresar')\n")

            # Esperar a que el usuario esté autenticado
            # Si es headless (background), el tiempo máximo de espera es corto (8s)
            max_espera = 8 if headless else 300  # segundos
            intervalo = 2      # segundos
            try:
                for i in range(max_espera // intervalo):
                    page.wait_for_timeout(intervalo * 1000)

                    # Caso 1: token capturado por interceptor de red
                    if captured["token"]:
                        logger.info("Token capturado vía respuesta de red.")
                        break

                    # Caso 2: URL cambió de /login → ya estamos autenticados
                    if "/login" not in page.url:
                        logger.info(f"Login exitoso detectado. URL actual: {page.url}")
                        # Extraer token y todos los datos académicos del Local Storage de LEO
                        storage_data = page.evaluate("""() => {
                            try {
                                return JSON.parse(localStorage.getItem('userSessionData') || '{}');
                            } catch(e) { return null; }
                        }""")
                        
                        if storage_data and storage_data.get("session"):
                            session_info = storage_data["session"]
                            captured["token"] = session_info.get("info", {}).get("token")
                            
                            carrera_info = session_info.get("plan", {}).get("carrera", {})
                            if not carrera_info and session_info.get("plan", {}).get("planes"):
                                carrera_info = session_info["plan"]["planes"][0]
                            
                            captured["carrera"] = carrera_info.get("idprograma") or carrera_info.get("carrera")
                            captured["centro"] = carrera_info.get("idcentro") or carrera_info.get("idCentro") or carrera_info.get("siglacentro")
                            captured["sede"] = carrera_info.get("idsede") or carrera_info.get("idSede")
                            captured["ciclo"] = carrera_info.get("ciclefectivo") or carrera_info.get("efectivo")
                            captured["ciclo_admision"] = carrera_info.get("cicladmision") or carrera_info.get("admision")
                        break

                    # Cada 30 segundos avisar al usuario si no es headless
                    if not headless and (i + 1) % 15 == 0:
                        elapsed = (i + 1) * intervalo
                        print(f"   ⏳ Esperando login... ({elapsed}s / {max_espera}s)")

            except Exception as e:
                # El usuario cerró el navegador antes de autenticarse
                if "closed" in str(e).lower() or "TargetClosed" in type(e).__name__:
                    logger.warning("El navegador fue cerrado antes de completar el login.")
                    if not headless:
                        print("\n⚠️  El navegador se cerró. Si ya iniciaste sesión, el caché puede haberse guardado.")
                else:
                    logger.warning(f"Error inesperado esperando login: {e}")

            # ── Extraer cookies de sesión ──────────────────────────────
            all_cookies = context.cookies()
            cookies_dict = {c["name"]: c["value"] for c in all_cookies}

            context.close()

        # Si es headless y no capturó el token, lanzar excepción para caer al modo interactivo
        if headless and not captured["token"]:
            raise LeoAuthenticationError("No se pudo auto-autenticar de forma silenciosa en background.")

        # ── Guardar en sesion ──────────────────────────────────────────
        self.sesion.token_acceso = captured["token"]
        self.sesion.cookies = cookies_dict
        self.sesion.usuario_id = credenciales.codigo
        self.sesion.carrera = captured["carrera"] or self.sesion.carrera
        self.sesion.centro = captured["centro"] or self.sesion.centro
        self.sesion.sede = captured["sede"] or self.sesion.sede
        self.sesion.ciclo = captured["ciclo"] or self.sesion.ciclo
        self.sesion.ciclo_admision = captured["ciclo_admision"] or self.sesion.ciclo_admision

        if captured["token"]:
            if not headless:
                print(f"✅ Autenticado exitosamente. Token obtenido.\n")
        else:
            if not headless:
                print("⚠️  No se pudo capturar el token de sesión.")
            logger.warning("Token no capturado. Verifica que el login fue exitoso.")

    # ------------------------------------------------------------------
    # Peticiones HTTP autenticadas
    # ------------------------------------------------------------------

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Realiza una petición GET autenticada a la API de LEO."""
        if not self.sesion.esta_activa:
            raise LeoSessionExpiredError("La sesión no está activa. Inicie sesión primero.")

        client = self._get_http_client()
        auth_headers = self._generar_headers_autenticados()
        try:
            res = client.get(endpoint, params=params, headers=auth_headers)
            res.raise_for_status()
            return res.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (401, 403):
                self.invalidar_cache()
                raise LeoSessionExpiredError("La sesión ha expirado o no tiene permisos.")
            raise LeoActionFailedError(f"Error GET {endpoint}: {e.response.status_code}")
        except httpx.RequestError as e:
            raise LeoNetworkError(f"Error de red: {e}")

    def post(self, endpoint: str, payload: Optional[Dict[str, Any]] = None) -> Any:
        """Realiza una petición POST autenticada a la API de LEO."""
        if not self.sesion.esta_activa:
            raise LeoSessionExpiredError("La sesión no está activa. Inicie sesión primero.")

        client = self._get_http_client()
        auth_headers = self._generar_headers_autenticados()
        try:
            res = client.post(endpoint, json=payload, headers=auth_headers)
            
            # Si da error de negocio (como 400 Bad Request), intentar recuperar el mensaje JSON
            if res.status_code == 400:
                try:
                    error_data = res.json()
                    # Si contiene estructura de error de negocio de LEO, la devolvemos para procesar el mensaje
                    if isinstance(error_data, dict) and ("mensaje" in error_data or "message" in error_data or "respuesta" in error_data):
                        return error_data
                except Exception:
                    pass
            
            res.raise_for_status()
            return res.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (401, 403):
                self.invalidar_cache()
                raise LeoSessionExpiredError("La sesión ha expirado o no tiene permisos.")
            raise LeoActionFailedError(f"Error POST {endpoint}: {e.response.status_code}")
        except httpx.RequestError as e:
            raise LeoNetworkError(f"Error de red: {e}")


    def cerrar(self) -> None:
        """Cierra el cliente HTTP."""
        if self._http_client and not self._http_client.is_closed:
            self._http_client.close()
