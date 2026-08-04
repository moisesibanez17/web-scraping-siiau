from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime

@dataclass
class CredencialesLeo:
    codigo: str
    nip: str

@dataclass
class SesionLeo:
    token_acceso: Optional[str] = None
    token_refresco: Optional[str] = None
    cookies: Dict[str, str] = field(default_factory=dict)
    expiracion: Optional[datetime] = None
    usuario_id: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    carrera: Optional[str] = None
    centro: Optional[str] = None
    sede: Optional[str] = None
    ciclo: Optional[str] = None
    ciclo_admision: Optional[str] = None

    @property
    def esta_activa(self) -> bool:
        if not self.token_acceso and not self.cookies:
            return False
        if self.expiracion and datetime.now() >= self.expiracion:
            return False
        return True

@dataclass
class Alumno:
    codigo: str
    nombre: str
    carrera: Optional[str] = None
    centro_universitario: Optional[str] = None
    correo: Optional[str] = None

@dataclass
class HorarioMateria:
    dias: str
    hora_inicio: str
    hora_fin: str
    edificio: str
    aula: str

@dataclass
class Materia:
    nrc: str
    clave: str
    nombre: str
    seccion: str = ""
    creditos: int = 0
    cupo: int = 0
    disponibles: int = 0
    profesor: str = ""
    horarios: List[HorarioMateria] = field(default_factory=list)

@dataclass
class KardexEntrada:
    ciclo: str
    clave_materia: str
    materia: str
    calificacion: str
    tipo_evaluacion: str
    creditos: int

@dataclass
class ResultadoAccion:
    exito: bool
    mensaje: str
    codigo_estado: int = 200
    datos: Optional[Dict[str, Any]] = None
