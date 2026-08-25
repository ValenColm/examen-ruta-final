from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class Avistamiento(BaseModel):
    id: int
    obs_ref: str
    investigador_id: int
    especie_id: int
    sitio_id: int
    clasificacion: int
    latitud_exacta: float
    longitud_exacta: float
    notas_campo: Optional[str] = None
    registrado_en: datetime
    editado_en: Optional[datetime] = None
    anulado: bool = False
    fecha_anulacion: Optional[datetime] = None

class Investigador(BaseModel):
    id: int
    nombre: str
    email: str
    cargo: str
    nivel_acreditacion: int

class AppError(Exception):
    def __init__(self, codigo: str, mensaje: str, status_code: int = 500):
        self.codigo = codigo
        self.mensaje = mensaje
        self.status_code = status_code
        super().__init__(mensaje)

class ValidationError(AppError):
    def __init__(self, mensajes: list[str]):
        super().__init__("VALIDATION_ERROR", ". ".join(mensajes), 400)

class PermissionError(AppError):
    def __init__(self, mensaje: str):
        super().__init__("PERMISSION_DENIED", mensaje, 403)
