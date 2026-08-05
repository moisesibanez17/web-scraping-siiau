from typing import Optional
import requests

class SiiauError(Exception):
    def __init__(self, error_message: str) -> None:
        super().__init__(f"Error de SIIAU: {error_message}")

class SiiauDown(SiiauError):
    reason: str
    failed_response: requests.Response | None

    def __init__(self, reason: str, failed_response: Optional[requests.Response] = None) -> None:
        self.reason = reason
        self.failed_response = failed_response
        super().__init__(f"SIIAU parece caído ({reason}).")


class SiiauAuthenticationError(SiiauError):
    """Se lanza cuando falla el inicio de sesión."""
    pass

class SiiauSessionExpiredError(SiiauError):
    """Se lanza cuando la sesión ha expirado."""
    pass

class SiiauNetworkError(SiiauError):
    """Se lanza ante fallos de conexión."""
    pass

class SiiauActionFailedError(SiiauError):
    """Se lanza cuando una acción en el SIIAU (ej. agendar) falla."""
    def __init__(self, message: str, action_name: str = ""):
        super().__init__(message)
        self.action_name = action_name

class SiiauAgendaClosedError(SiiauError):
    """Se lanza cuando la agenda de inscripción del alumno está cerrada."""
    pass

