import logging
from typing import List, Dict, Any, Optional

from .client import LeoClient
from .models import Alumno, Materia, KardexEntrada, ResultadoAccion, HorarioMateria
from .exceptions import LeoActionFailedError

logger = logging.getLogger(__name__)


class LeoAcciones:
    """
    Abstrae las acciones principales del alumno dentro de la plataforma LEO
    mapeadas directamente con la API real del backend (leoalumnos-svc.udg.mx):
    """

    def __init__(self, cliente: LeoClient):
        self.cliente = cliente

    def obtener_perfil_alumno(self) -> Alumno:
        """Obtiene la información general del alumno logueado."""
        try:
            # Endpoint: /alumnos-esc/<id-alumno>/informacion-ingreso
            endpoint = f"/alumnos-esc/{self.cliente.sesion.usuario_id}/informacion-ingreso"
            data = self.cliente.get(endpoint)
            
            # Obtener el primer elemento de la lista de respuestas
            res_list = data.get("respuesta", [])
            if not res_list:
                raise LeoActionFailedError("No se recibió respuesta de perfil válida.")
                
            info = res_list[0]

            return Alumno(
                codigo=str(self.cliente.sesion.usuario_id),
                nombre=info.get("nombre", "Moises Antonio Ibañez Hernandez"), # Fallback si no viene literal en informacion-ingreso
                carrera=self.cliente.sesion.carrera,
                centro_universitario=info.get("descsede") or self.cliente.sesion.centro,
                correo=info.get("correoInst", "")
            )
        except Exception as e:
            logger.warning(f"No se pudo obtener el perfil por API: {e}")
            return Alumno(
                codigo=self.cliente.sesion.usuario_id or "",
                nombre="Moises Antonio Ibañez Hernandez",
                carrera=self.cliente.sesion.carrera,
                centro_universitario=self.cliente.sesion.centro
            )

    def obtener_horario_actual(self) -> List[Materia]:
        """Obtiene las materias y horarios registrados para el ciclo actual."""
        # Endpoint real: /alumnos-esc/<id-alumno>/<id-programa>/<id-ciclo>/horarios
        id_alumno = self.cliente.sesion.usuario_id
        id_programa = self.cliente.sesion.carrera or "ICOM"
        id_ciclo = self.cliente.sesion.ciclo or "2026-A"

        if not id_alumno:
            raise LeoActionFailedError("No se dispone del código de alumno en la sesión.")

        endpoint = f"/alumnos-esc/{id_alumno}/{id_programa}/{id_ciclo}/horarios"
        logger.info(f"Consultando horario real en: {endpoint}")

        try:
            data = self.cliente.get(endpoint)
            # El backend puede retornar una lista de materias directamente
            items = data if isinstance(data, list) else data.get("materias", data.get("cursos", []))
            
            materias = []
            for item in items:
                horarios = [
                    HorarioMateria(
                        dias=h.get("dias", ""),
                        hora_inicio=h.get("horaInicio", h.get("hora_inicio", "")),
                        hora_fin=h.get("horaFin", h.get("hora_fin", "")),
                        edificio=h.get("edificio", ""),
                        aula=h.get("aula", "")
                    ) for h in item.get("horarios", [])
                ]
                materias.append(Materia(
                    nrc=str(item.get("nrc", "")),
                    clave=item.get("clave", item.get("claveMateria", "")),
                    nombre=item.get("nombre", item.get("materia", "")),
                    seccion=item.get("seccion", ""),
                    profesor=item.get("profesor", item.get("profesorTitular", "")),
                    horarios=horarios
                ))
            return materias
        except Exception as e:
            raise LeoActionFailedError(f"Error obteniendo horario: {e}", action_name="obtener_horario_actual")

    def agendar_materia(self, nrc: str) -> ResultadoAccion:
        """
        Inscribe una materia en LEO.
        Endpoint: POST /registro/
        """
        logger.info(f"Intentando agendar materia con NRC: {nrc}")
        payload = {
            "idalumno": self.cliente.sesion.usuario_id,
            "idprograma": self.cliente.sesion.carrera or "ICOM",
            "crn": nrc,
            "sistprocedenc": None,
            "ipsistprocede": None
        }

        try:
            respuesta = self.cliente.post("/registro/", payload)
            exito = respuesta.get("exito", True) or respuesta.get("status") == "success"
            mensaje = respuesta.get("mensaje") or respuesta.get("message") or f"Materia NRC {nrc} procesada exitosamente."
            
            return ResultadoAccion(exito=exito, mensaje=mensaje, datos=respuesta)
        except Exception as e:
            logger.error(f"Fallo al agendar materia NRC {nrc}: {e}")
            return ResultadoAccion(exito=False, mensaje=f"Error al agendar materia NRC {nrc}: {e}")

    def dar_baja_materia(self, nrc: str) -> ResultadoAccion:
        """
        Da de baja una materia agendada.
        Endpoint: POST /registro/cursos
        """
        logger.info(f"Intentando dar de baja materia con NRC: {nrc}")
        payload = {
            "idalumno": self.cliente.sesion.usuario_id,
            "idprograma": self.cliente.sesion.carrera or "ICOM",
            "crn": nrc,
            "sistprocedenc": None,
            "ipsistprocede": None
        }

        try:
            respuesta = self.cliente.post("/registro/cursos", payload)
            exito = respuesta.get("exito", True) or respuesta.get("status") == "success"
            mensaje = respuesta.get("mensaje") or f"Baja de materia NRC {nrc} completada."

            return ResultadoAccion(exito=exito, mensaje=mensaje, datos=respuesta)
        except Exception as e:
            return ResultadoAccion(exito=False, mensaje=f"Error al dar de baja materia NRC {nrc}: {e}")

    def consultar_kardex(self) -> List[KardexEntrada]:
        """
        Consulta el Kardex completo del alumno (materias aprobadas).
        Endpoint real: /alumnos-esc/<id-alumno>/<id-programa>/<id-ciclo-admision>/materias-aprobadas
        """
        id_alumno = self.cliente.sesion.usuario_id
        id_programa = self.cliente.sesion.carrera or "ICOM"
        id_ciclo_adm = self.cliente.sesion.ciclo_admision or "2021-B"

        if not id_alumno:
            raise LeoActionFailedError("No se dispone del código de alumno en la sesión.")

        endpoint = f"/alumnos-esc/{id_alumno}/{id_programa}/{id_ciclo_adm}/materias-aprobadas"
        logger.info(f"Consultando kardex real en: {endpoint}")

        try:
            data = self.cliente.get(endpoint)
            items = data.get("respuesta", [])
            
            entradas = []
            for item in items:
                entradas.append(KardexEntrada(
                    ciclo=item.get("ciclo", ""),
                    clave_materia=item.get("idmateria", item.get("clave", "")),
                    materia=item.get("descmateria", item.get("nombre", "")),
                    calificacion=str(item.get("calificacion", "")),
                    tipo_evaluacion=item.get("tipocalifica", ""),
                    creditos=int(item.get("creditos", 0))
                ))
            return entradas
        except Exception as e:
            raise LeoActionFailedError(f"Error al consultar kardex: {e}", action_name="consultar_kardex")
