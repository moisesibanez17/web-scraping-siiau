class LeoException(Exception):
    """Excepción base para todos los errores del módulo LEO."""
    pass

class LeoAuthenticationError(LeoException):
    """Lanzada cuando falla el inicio de sesión o las credenciales son inválidas."""
    pass

class LeoSessionExpiredError(LeoException):
    """Lanzada cuando el token de sesión ha expirado y requiere re-autenticación."""
    pass

class LeoActionFailedError(LeoException):
    """Lanzada cuando una acción específica dentro de la plataforma LEO no puede completarse."""
    def __init__(self, message: str, action_name: str | None = None, details: dict | None = None):
        super().__init__(message)
        self.action_name = action_name
        self.details = details or {}

class LeoNetworkError(LeoException):
    """Lanzada cuando ocurre un error de conexión con la plataforma LEO."""
    pass
