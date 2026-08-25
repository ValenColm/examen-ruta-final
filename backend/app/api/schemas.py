from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime

class LoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Email del investigador")
    password: str = Field(..., min_length=6, description="Contraseña")

class LoginResponse(BaseModel):
    success: bool
    data: dict = Field(..., description="Tokens y datos del usuario")

class RefreshRequest(BaseModel):
    refreshToken: Optional[str] = Field(None, description="Token de refresco (opcional, también se lee de cookie)")

class RegisterRequest(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=100, description="Nombre completo")
    email: EmailStr = Field(..., description="Email institucional")
    password: str = Field(..., min_length=8, description="Contraseña (mínimo 8 caracteres)")
    cargo: str = Field("Investigador", min_length=2, max_length=80, description="Cargo o rol")

class AvistamientoCreate(BaseModel):
    obs_ref: str = Field(..., min_length=1, max_length=20, description="Referencia única del avistamiento")
    especie_id: int = Field(..., gt=0, description="ID de la especie")
    sitio_id: int = Field(..., gt=0, description="ID del sitio")
    clasificacion: int = Field(..., ge=1, le=3, description="Clasificación: 1=público, 2=restringido, 3=confidencial")
    latitud: float = Field(..., ge=-90, le=90, description="Latitud exacta")
    longitud: float = Field(..., ge=-180, le=180, description="Longitud exacta")
    notas_campo: Optional[str] = Field(None, description="Notas de campo")

class AvistamientoUpdate(BaseModel):
    nueva_clasificacion: Optional[int] = Field(None, ge=1, le=3, description="Nueva clasificación")
    nuevas_notas: Optional[str] = Field(None, description="Nuevas notas de campo")

class AvistamientoResponse(BaseModel):
    model_config = {"extra": "ignore"}

    id: int
    obs_ref: str
    investigador_id: int
    especie_id: int
    sitio_id: int
    clasificacion: int
    latitud_exacta: float
    longitud_exacta: float
    notas_campo: Optional[str]
    registrado_en: datetime
    editado_en: Optional[datetime] = None
    anulado: bool
    fecha_anulacion: Optional[datetime] = None

class ListResponse(BaseModel):
    success: bool
    data: list[AvistamientoResponse]
    meta: dict = Field(..., description="Metadatos de paginación")

class ErrorResponse(BaseModel):
    success: bool = False
    error: dict = Field(..., description="Código y mensaje de error")
    correlationId: Optional[str] = None

class CopilotAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="Pregunta al copiloto")

class CopilotAskResponse(BaseModel):
    answer: str
    citas: list[str]
    context: list[dict]
    negativa: Optional[str] = None
    prompt_version: str = "v1"

class HealthResponse(BaseModel):
    status: str = "ok"