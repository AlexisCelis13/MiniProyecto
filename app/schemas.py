"""Modelos de entrada de la API (Pydantic). Aquí se validan tipos, rangos y formatos."""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Tipo = Literal["mensaje", "comentario", "reaccion", "respuesta_encuesta", "rsvp_evento"]
Dispositivo = Literal["Android", "iOS", "Web", "Escritorio"]


class InteraccionCrear(BaseModel):
    """Cuerpo de POST y PUT. El id y la ubicación los pone el servidor."""
    model_config = ConfigDict(extra="forbid")

    id_usuario: str = Field(pattern=r"^U\d{6}$", examples=["U000001"])
    id_canal: int = Field(ge=1, examples=[2])
    id_tema: int = Field(ge=1, examples=[3])
    tipo: Tipo
    texto: Optional[str] = Field(default=None, max_length=255)
    sentimiento: float = Field(ge=-1, le=1, examples=[0.45])
    idioma: str = Field(default="es", pattern=r"^[a-z]{2}$")
    dispositivo: Dispositivo
    reacciones_recibidas: int = Field(default=0, ge=0)
    etiquetas: List[str] = Field(default_factory=list, max_length=7)
    fecha_hora: Optional[datetime] = Field(
        default=None, description="Si no se manda, se usa la hora actual en UTC")


class InteraccionActualizar(BaseModel):
    """Cuerpo de PATCH: solo se cambian los campos que se envían."""
    model_config = ConfigDict(extra="forbid")

    id_usuario: Optional[str] = Field(default=None, pattern=r"^U\d{6}$")
    id_canal: Optional[int] = Field(default=None, ge=1)
    id_tema: Optional[int] = Field(default=None, ge=1)
    tipo: Optional[Tipo] = None
    texto: Optional[str] = Field(default=None, max_length=255)
    sentimiento: Optional[float] = Field(default=None, ge=-1, le=1)
    idioma: Optional[str] = Field(default=None, pattern=r"^[a-z]{2}$")
    dispositivo: Optional[Dispositivo] = None
    reacciones_recibidas: Optional[int] = Field(default=None, ge=0)
    etiquetas: Optional[List[str]] = Field(default=None, max_length=7)
    fecha_hora: Optional[datetime] = None
