import logging
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from .client import SiiauClient
from .models import ResultadoAccionSiiau, SesionSiiau
from .exceptions import SiiauActionFailedError, SiiauSessionExpiredError

logger = logging.getLogger(__name__)

class SiiauAcciones:
    """
    Controla las operaciones del alumno en el portal clásico de SIIAU (mw.siiau.udg.mx).
    """

    def __init__(self, cliente: SiiauClient):
        self.cliente = cliente
        self._pidm: Optional[str] = None
        self._ciclop: str = "202620"  # Por defecto 2026-B
        self._majrp: str = "ICOM"
        self._cup: str = "D"
        self._levlp: str = "LI"
        self._collp: str = "U"

    def _inicializar_sesion_escolar(self) -> str:
        """
        Navega la cadena de redirecciones SSO del SIIAU clásico para poblar
        el cookie jar y obtener el PIDM único del estudiante.
        """
        if self._pidm:
            return self._pidm

        logger.info("Inicializando sesión escolar en subdominio siiauescolar...")
        # 1. Obtener ViewState del portal principal
        html_portal = self.cliente.request("GET", "/Portal/index.xhtml")
        view_state = self.cliente._extraer_view_state(html_portal)
        if not view_state:
            raise SiiauSessionExpiredError("No se pudo obtener el ViewState del portal principal. ¿Expiró la sesión?")

        # 2. POST a perfil.xhtml para disparar el SSO e inicializar las cookies de escolar
        payload_sso = {
            "sistemasForm": "sistemasForm",
            "sistemasForm:j_idt40:0:j_idt42": "sistemasForm:j_idt40:0:j_idt42",
            "javax.faces.ViewState": view_state
        }
        self.cliente.request("POST", "/Portal/perfil.xhtml", data=payload_sso)

        # 3. POST a GUPPRINCIPAL.VALIDA_INICIO en escolar
        payload_valida = {
            "p_codigo_c": "",
            "p_clave_c": "z"
        }
        res_valida = self.cliente.request("POST", "https://siiauescolar.siiau.udg.mx/wus/GUPPRINCIPAL.VALIDA_INICIO", data=payload_valida)

        # 4. Extraer el PIDM del HTML autoejecutable
        soup = BeautifulSoup(res_valida, "html.parser")
        pidm_input = soup.find("input", {"name": "p_pidm_n"})
        if not pidm_input:
            raise SiiauActionFailedError("No se pudo extraer el PIDM del formulario escolar. ¿Acceso rechazado?")

        self._pidm = pidm_input.get("value")
        logger.info(f"Sesión escolar de SIIAU vinculada con éxito. PIDM: {self._pidm}")
        return self._pidm

    def obtener_horario_actual(self) -> List[Dict[str, Any]]:
        """
        Obtiene la lista de materias agendadas y cargadas en el ciclo actual.
        """
        pidm = self._inicializar_sesion_escolar()
        url = f"https://siiauescolar.siiau.udg.mx/wal/sfpregw.inicio?pidmp={pidm}&majrp="
        html = self.cliente.request("GET", url)

        soup = BeautifulSoup(html, "html.parser")
        # En la página de registro sfpregw.inicio, las materias inscritas se muestran en una tabla.
        # Buscaremos los checkboxes 'crnp' de baja para mapear los NRCs inscritos.
        materias = []
        checkboxes = soup.find_all("input", {"name": "crnp", "type": "checkbox"})
        
        # Mapeamos también el resto de los metadatos de los inputs ocultos del form de baja
        ciclop_input = soup.find("input", {"name": "ciclop"})
        if ciclop_input:
            self._ciclop = ciclop_input.get("value", self._ciclop)
        majrp_input = soup.find("input", {"name": "majrp"})
        if majrp_input:
            self._majrp = majrp_input.get("value", self._majrp)
        cup_input = soup.find("input", {"name": "cup"})
        if cup_input:
            self._cup = cup_input.get("value", self._cup)

        # Intentemos extraer los datos de la fila de la tabla del HTML para cada checkbox
        for cb in checkboxes:
            nrc = cb.get("value")
            # En SIIAU clásico, el checkbox está dentro de un TD de una fila de tabla
            row = cb.find_parent("tr")
            materia_info = {"nrc": nrc, "clave": "", "nombre": "", "seccion": ""}
            if row:
                cells = row.find_all("td")
                # El formato de la fila en sfpregw.inicio suele ser:
                # [Checkbox/Baja, NRC, Clave, Nombre de Materia, Sección, Créditos, etc.]
                if len(cells) >= 5:
                    materia_info["clave"] = cells[2].get_text(strip=True)
                    materia_info["nombre"] = cells[3].get_text(strip=True)
                    materia_info["seccion"] = cells[4].get_text(strip=True)
            materias.append(materia_info)

        return materias

    def agendar_materias(self, nrcs: List[str]) -> ResultadoAccionSiiau:
        """
        Registra (da de alta) los NRCs proporcionados en el SIIAU clásico.
        """
        pidm = self._inicializar_sesion_escolar()
        
        # Primero consultamos la página para asegurarnos de capturar las variables del formulario
        url = f"https://siiauescolar.siiau.udg.mx/wal/sfpregw.inicio?pidmp={pidm}&majrp="
        html = self.cliente.request("GET", url)
        soup = BeautifulSoup(html, "html.parser")

        # Cargar los inputs ocultos del formulario de registro 'sfpregw.procesa_registro'
        ciclop = soup.find("input", {"name": "ciclop"}).get("value", self._ciclop)
        majrp = soup.find("input", {"name": "majrp"}).get("value", self._majrp)
        levlp = soup.find("input", {"name": "levlp"}).get("value", self._levlp)
        cup = soup.find("input", {"name": "cup"}).get("value", self._cup)
        collp = soup.find("input", {"name": "collp"}).get("value", self._collp)

        # LEO/SIIAU clásico tiene exactamente 10 inputs de tipo texto con name='crnp'
        # Los llenamos con los NRCs provistos y dejamos el resto en blanco
        crn_inputs = []
        for i in range(10):
            val = nrcs[i] if i < len(nrcs) else ""
            crn_inputs.append(val)

        # Construir el payload de alta
        payload = {
            "pidmp": pidm,
            "ciclop": ciclop,
            "majrp": majrp,
            "levlp": levlp,
            "cup": cup,
            "collp": collp,
            "crnp": crn_inputs,
        }

        logger.info(f"Enviando solicitud de registro para NRCs: {nrcs} en SIIAU clásico...")
        res_html = self.cliente.request("POST", "https://siiauescolar.siiau.udg.mx/wal/sfpregw.procesa_registro", data=payload)

        # Analizar el resultado de la respuesta
        soup_res = BeautifulSoup(res_html, "html.parser")
        
        # En SIIAU clásico, los errores de inscripción se muestran como texto resaltado en rojo o tablas de errores
        # Buscamos patrones de error comunes
        texto_pagina = soup_res.get_text()
        
        errores_detectados = []
        for line in texto_pagina.split("\n"):
            line = line.strip()
            if any(k in line for k in ["ERROR", "Error", "no tiene cupo", "traslapa", "ya inscrito", "cerrado", "debe cursar"]):
                errores_detectados.append(line)

        if errores_detectados:
            msg = " / ".join(errores_detectados[:3])
            logger.warning(f"Inscripción rechazada por SIIAU clásico: {msg}")
            return ResultadoAccionSiiau(exito=False, mensaje=f"Inscripción fallida: {msg}")

        logger.info("Procesamiento de registro completado en SIIAU clásico.")
        return ResultadoAccionSiiau(exito=True, mensaje="NRCs enviados para inscripción exitosamente.")

    def dar_baja_materias(self, nrcs: List[str]) -> ResultadoAccionSiiau:
        """
        Da de baja los NRCs proporcionados en el SIIAU clásico.
        """
        pidm = self._inicializar_sesion_escolar()
        
        # Primero consultamos la página para asegurarnos de capturar las variables del formulario de baja
        url = f"https://siiauescolar.siiau.udg.mx/wal/sfpregw.inicio?pidmp={pidm}&majrp="
        html = self.cliente.request("GET", url)
        soup = BeautifulSoup(html, "html.parser")

        ciclop = soup.find("input", {"name": "ciclop"}).get("value", self._ciclop)
        cup = soup.find("input", {"name": "cup"}).get("value", self._cup)
        majrp = soup.find("input", {"name": "majrp"}).get("value", self._majrp)

        # Construir el payload de baja
        payload = {
            "pidmp": pidm,
            "ciclop": ciclop,
            "cup": cup,
            "majrp": majrp,
            "crnp": nrcs,
        }

        logger.info(f"Enviando solicitud de baja para NRCs: {nrcs} en SIIAU clásico...")
        res_html = self.cliente.request("POST", "https://siiauescolar.siiau.udg.mx/wal/sfpregw.procesa_borrar", data=payload)

        # Analizar respuesta
        if "ERROR" in res_html or "Error" in res_html:
            soup_res = BeautifulSoup(res_html, "html.parser")
            texto_pagina = soup_res.get_text()
            errores = [line.strip() for line in texto_pagina.split("\n") if "Error" in line or "ERROR" in line]
            msg = " / ".join(errores[:3])
            return ResultadoAccionSiiau(exito=False, mensaje=f"Baja fallida: {msg}")

        logger.info("Procesamiento de baja completado en SIIAU clásico.")
        return ResultadoAccionSiiau(exito=True, mensaje="NRCs dados de baja exitosamente.")
