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
        
        # Comprobar si la agenda está cerrada
        ciclop_input = soup.find("input", {"name": "ciclop"})
        if not ciclop_input:
            logger.warning(f"⚠️ No se encontró el input 'ciclop' en obtener_horario_actual. Contenido parcial del HTML:\n{html[:1200]}")
            if "agenda" in html.lower() or "no te permite el registro" in html.lower() or "no permite el registro" in html.lower():
                from .exceptions import SiiauAgendaClosedError
                raise SiiauAgendaClosedError("Tu agenda de inscripción en SIIAU clásico está cerrada o no permite el registro en este momento.")
            
        materias = []
        checkboxes = soup.find_all("input", {"name": "crnp", "type": "checkbox"})
        
        # Mapeamos también el resto de los metadatos de los inputs ocultos del form de baja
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
        ciclop_tag = soup.find("input", {"name": "ciclop"})
        if not ciclop_tag:
            # Registrar el HTML recibido para diagnosticar por qué no se encuentra ciclop
            logger.warning(f"⚠️ No se encontró el input 'ciclop'. Contenido parcial del HTML recibido:\n{html[:1200]}")
            if "agenda" in html.lower() or "no te permite el registro" in html.lower() or "no permite el registro" in html.lower():
                from .exceptions import SiiauAgendaClosedError
                raise SiiauAgendaClosedError("Tu agenda de inscripción en SIIAU clásico está cerrada o no permite el registro en este momento.")
            from .exceptions import SiiauSessionExpiredError
            raise SiiauSessionExpiredError("No se pudo cargar el formulario de SIIAU escolar (sesión expirada o denegada).")

        ciclop = ciclop_tag.get("value", self._ciclop)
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

    def consultar_oferta_clasica(self, ciclo: str = "202620", centro: str = "D", carrera: str = "", clave: str = "") -> List[Dict[str, Any]]:
        """
        Consulta y extrae la lista completa de materias ofertadas en la oferta académica tradicional.
        """
        url = "https://siiauescolar.siiau.udg.mx/wal/sspseca.consulta_oferta"
        payload = {
            "ciclop": ciclo,
            "cup": centro,
            "majrp": carrera,
            "majrdescp": "",
            "crsep": clave,  # Usar clave si se proporciona (Course)
            "materiap": "",
            "horaip": "",
            "horafp": "",
            "edifp": "",
            "aulap": "",
            "ordenp": "0",
            "mostrarp": "1000"  # Solicitar hasta 1000 registros para capturar toda la carrera/centro
        }
        
        logger.info(f"Haciendo consulta de oferta para ciclo {ciclo}, centro {centro}, carrera '{carrera}', clave '{clave}'...")
        try:
            html = self.cliente.request("POST", url, data=payload)
            soup = BeautifulSoup(html, "html.parser")
            tables = soup.find_all("table")
            if not tables:
                return []
                
            materias = []
            rows = tables[0].find_all("tr")
            for r in rows:
                cols = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
                if cols and len(cols) >= 7:
                    nrc = cols[0]
                    if nrc.isdigit() and len(nrc) in (5, 6):
                        try:
                            maximo = int(cols[5])
                            disponibles = int(cols[6])
                        except (ValueError, IndexError):
                            maximo = 0
                            disponibles = 0
                        
                        materia = cols[2]
                        materia_clave = cols[1]
                        sec = cols[3]
                        materias.append({
                            "nrc": nrc,
                            "clave": materia_clave,
                            "materia": materia,
                            "seccion": sec,
                            "maximo": maximo,
                            "disponibles": disponibles
                        })
            return materias
        except Exception as e:
            logger.warning(f"Error al consultar la oferta clásica: {e}")
            return []

    def consultar_cupos_nrc(self, nrc: str, ciclo: str = "202620", centro: str = "D", clave: Optional[str] = None) -> dict:
        """
        Consulta la disponibilidad de cupos de una materia por su NRC con fallback de búsqueda general.
        """
        if clave:
            # Consulta ultra específica por clave de materia
            lista_materias = self.consultar_oferta_clasica(ciclo, centro, carrera="", clave=clave)
            for m in lista_materias:
                if m["nrc"] == nrc:
                    return {
                        "nrc": nrc,
                        "materia": m["materia"],
                        "maximo": m["maximo"],
                        "disponibles": m["disponibles"]
                    }
            return {"nrc": nrc, "materia": "Desconocida", "maximo": 0, "disponibles": 0, "error": f"El NRC {nrc} con clave {clave} no se encontró en la oferta de este ciclo."}

        carrera_a_buscar = self._majrp if self._majrp else ""
        lista_materias = self.consultar_oferta_clasica(ciclo, centro, carrera_a_buscar)
        
        # 1. Buscar en la carrera del alumno
        for m in lista_materias:
            if m["nrc"] == nrc:
                return {
                    "nrc": nrc,
                    "materia": m["materia"],
                    "maximo": m["maximo"],
                    "disponibles": m["disponibles"]
                }
                
        # 2. Fallback: buscar en la oferta general de todo el centro si no se encontró en su carrera
        if carrera_a_buscar:
            logger.info(f"NRC {nrc} no hallado en la carrera '{carrera_a_buscar}'. Haciendo fallback general del centro...")
            lista_general = self.consultar_oferta_clasica(ciclo, centro, "")
            for m in lista_general:
                if m["nrc"] == nrc:
                    return {
                        "nrc": nrc,
                        "materia": m["materia"],
                        "maximo": m["maximo"],
                        "disponibles": m["disponibles"]
                    }
                    
        return {"nrc": nrc, "materia": "Desconocida", "maximo": 0, "disponibles": 0, "error": f"El NRC {nrc} no se encontró en la oferta de este ciclo."}
